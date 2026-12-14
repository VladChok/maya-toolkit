"""Protocol tests. No network, GUI or inference."""
import json
import shutil
from pathlib import Path
import sys
import tempfile
import types
import unittest
import uuid

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'tools')]
from forge_t3 import LocalModelEndpoint, TOOL_NAMES, decode_calls
from forge_t3_mcp import EXTENDED, View, editing_slot
from forge_ollama_native import native_request,openai_response
from forge_owner import check_runtime, runtime_digest, BASE_RUNTIME_SHA
from maya_toolkit.code_mode.v1.contract import API,Registry
from maya_toolkit.code_mode.v1.client import SessionClient
from maya_toolkit.code_mode.p031.reconciliation import Baseline,Principal
from maya_toolkit.code_mode.core import Fault


class FixtureClient:
    def __init__(self,folder):
        self.ledger=folder
        self.principal=types.SimpleNamespace(client_id=str(uuid.uuid4()))
        self.revision,self.submits=1,[]
        self.unknown=False
        self.results={}
        self.ident=str(uuid.uuid4())

    def context(self):
        return types.SimpleNamespace(wire=lambda:dict(revision=self.revision))

    def action(self,op,args,rid):
        Registry().validate(op,args,API)
        if rid in self.results:
            return self.results[rid]
        self.submits.append((op,args,rid))
        if self.unknown:
            row=dict(state='UNKNOWN',reason='TEST_UNCONFIRMED')
        elif op=='model.preview':
            row=dict(state='COMPLETED',result=dict(dry_run=True,edit=args))
        elif op=='model.apply':
            row=dict(state='COMPLETED',result=dict(verified=True,object=self.ident,
                     observed=dict(name='Forge_T3Cube',xyz=[0,0,0],groups=['initialShadingGroup'])))
            self.revision+=1
        else:
            row=dict(state='COMPLETED',result={})
        self.results[rid]=row
        return row
    def stored(self,rid):
        return rid
    def observe(self,rid):
        return self.results[rid]


class ModelViewTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.client=FixtureClient(Path(tmp.name))
        self.view=View(self.client)
        (self.view.aliases/'plan').write_text(json.dumps(dict(steps=['create_cube','move','assign_material','validate'])))

    def test_aliases_and_duplicate_commit_survive_restart(self):
        p=self.view.dispatch('preview_create',{'name':'Forge_T3Cube'})
        r=self.view.dispatch('apply',{'preview':p['preview']})
        self.assertTrue(r['verified'])
        other=View(self.client)
        self.assertEqual(other.dispatch('apply',{'preview':p['preview']}),r)
        self.assertEqual(len(self.client.submits),2)
        self.assertEqual(other.resolve(r['object'],'object'),self.client.ident)

    def test_unknown_status_or_retry_never_sends_new_edit(self):
        p=self.view.dispatch('preview_create',{'name':'Forge_T3Cube'})
        self.client.unknown=True
        lost=self.view.dispatch('apply',{'preview':p['preview']})
        self.assertEqual(lost['state'],'UNKNOWN')
        self.client.revision+=1
        other=View(self.client)
        self.assertEqual(other.dispatch('status',{'handle':lost['receipt']}),lost)
        self.assertEqual(other.dispatch('apply',{'preview':p['preview']}),lost)
        self.assertEqual(len(self.client.submits),2)

    def test_denies_unscoped_names_files_code_and_foreign_aliases(self):
        for name,args in [('exec',{}),('preview_create',dict(name='Other')),
                          ('preview_move',dict(object='../fixture',xyz=[2,0,0])),
                          ('apply',dict(preview='preview_1234567812345678')),
                          ('inspect',dict(path='outside'))]:
            with self.subTest(name=name),self.assertRaises(ValueError):
                self.view.dispatch(name,args)
        self.assertEqual(self.client.submits,[])

    def test_sse_tool_call_fragments_and_usage(self):
        a=dict(choices=[dict(index=0,delta={'tool_calls':[dict(index=0,id='call_x',function=dict(name='maya_apply',arguments='{'))]})])
        b=dict(choices=[dict(index=0,delta={'tool_calls':[dict(index=0,function=dict(arguments='"preview":"a"}'))]})])
        c=dict(choices=[],usage=dict(prompt_tokens=23,completion_tokens=3))
        raw=b''.join(b'data: '+json.dumps(v).encode()+b'\n\n' for v in (a,b,c))+b'data: [DONE]\n\n'
        calls,usage,txt=decode_calls(raw)
        self.assertEqual(calls,[dict(id='call_x',name='maya_apply',arguments='{"preview":"a"}')])
        self.assertEqual((usage['prompt_tokens'],txt),(23,''))

    def test_no_model_route_or_ambient_tool_when_catalog_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            endpoint=object.__new__(LocalModelEndpoint)
            endpoint.model='devstral:24b'
            endpoint.tools=TOOL_NAMES
            endpoint.progressive=False
            endpoint.error=lambda msg:None
            for data in (dict(model='other',messages=[]),dict(model=endpoint.model,messages=[],tools=[
                    dict(type='function',function=dict(name='shell'))])):
                with self.assertRaises(RuntimeError):
                    endpoint.forward(data)

    def test_plan_requires_current_inspection_and_cannot_register_new_capabilities(self):
        (self.view.aliases/'plan').unlink()
        self.client.health=lambda:dict(operations=['model.preview','model.apply'],context={'revision':1})
        with self.assertRaisesRegex(ValueError,'INSPECT_SCENE'):
            self.view.dispatch('plan',dict(steps=['validate']))
        (self.view.aliases/'inspection').write_text('{"revision":1}')
        with self.assertRaisesRegex(ValueError,'INVALID_PLAN'):
            self.view.dispatch('plan',dict(steps=['delete','validate']))
        result=self.view.dispatch('plan',dict(steps=['move','validate']))
        self.assertFalse(result['executed'])
        with self.assertRaisesRegex(ValueError,'RECORD_PLAN_FIRST'):
            self.view.dispatch('preview_create',dict(name='Forge_T3Cube'))
        self.assertFalse(self.client.submits)

    def test_model_inventory_contains_no_operator_control(self):
        self.assertEqual(TOOL_NAMES,{'maya_'+n for n in ('health','inspect','plan','preview_create','preview_move',
                             'preview_material','apply','validate','status')})

    def test_owner_launcher_exact_reviewed_source_closure(self):
        # The production owner must refuse this opt-in candidate. Reconstruct the
        # reviewed tree separately, so any change outside the addition still fails.
        self.assertEqual(runtime_digest(ROOT),
                         'ec6ea284e1a05aea73a6bce8cdf9d9215a6f69c79048588b1d07fad41f9f0b20')
        with self.assertRaisesRegex(RuntimeError, 'differs from pinned candidate'):
            check_runtime(ROOT)
        addition = ROOT/'scripts/maya_toolkit/code_mode/v1/b1'
        def exclude(folder, names):
            return ['b1'] if Path(folder) == addition.parent else []
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            for name in ('scripts', 'tools'):
                shutil.copytree(ROOT/name, base/name, ignore=exclude)
            self.assertEqual(check_runtime(base), BASE_RUNTIME_SHA)

    def test_native_model_calls_and_usage_survive_transport_conversion(self):
        real=dict(model='devstral:24b',done=True,prompt_eval_count=45,eval_count=12,
                  message=dict(role='assistant',content='',tool_calls=[dict(function=dict(name='maya_health',arguments={}))]))
        req=dict(model=real['model'],stream=True,messages=[dict(role='user',content='Сцена')],tools=[])
        raw,ctype=openai_response(req,real)
        calls,usage,_=decode_calls(raw)
        self.assertEqual([(c['name'],json.loads(c['arguments'])) for c in calls],[('maya_health',{})])
        self.assertEqual(usage,dict(prompt_tokens=45,completion_tokens=12,total_tokens=57))
        self.assertEqual(ctype,'text/event-stream')
        req['messages'].extend([dict(role='assistant',tool_calls=[dict(id=calls[0]['id'],function=dict(
            name='maya_health',arguments='{}'))]),dict(role='tool',tool_call_id=calls[0]['id'],content='fixture')])
        native=native_request(req)
        self.assertEqual(native['messages'][-1]['tool_name'],'maya_health')
        self.assertEqual(native['options']['num_ctx'],16384)
        self.assertEqual(native['options']['num_gpu'],20)
        real['message']=dict(role='assistant',content='Done')
        self.assertEqual(decode_calls(openai_response(req,real)[0])[0],[])

    def test_expanded_view_requires_health_and_uses_existing_host_operations(self):
        view=View(self.client,extended=True)
        with self.assertRaisesRegex(ValueError,'CALL_HEALTH_FIRST'):
            view.dispatch('inspect',{})
        (view.aliases/'plan').write_text(json.dumps(dict(steps=['create_plane','rename','translate_uv','validate'])))
        obj=view.handle(self.client.ident,'object')
        for tool,args,edit in (
            ('preview_create',dict(name='Forge_DPlane',shape='plane'),dict(kind='primitive.create',shape='plane',name='Forge_DPlane')),
            ('preview_rename',dict(object=obj,name='Forge_Renamed'),dict(kind='object.rename',object=self.client.ident,name='Forge_Renamed')),
            ('preview_uv',dict(object=obj,duv=[.25,-.125]),dict(kind='uv.translate',object=self.client.ident,duv=[.25,-.125])),
        ):
            value=view.dispatch(tool,args)
            self.assertTrue(value['dry_run'])
            self.assertEqual(self.client.submits[-1][:2],('model.preview',edit))
            if tool=='preview_create':
                blocked=view.dispatch('preview_rename',dict(object=obj,name='Forge_Other'))
                self.assertEqual(blocked['stage'],'PREVIEW_NOT_ADMITTED')
                self.assertEqual(blocked['pending_preview'],value['preview'])
            (view.aliases/'pending-preview').unlink()
        self.client.results.clear()
        pending=view.compact(dict(state='COMPLETED',result=dict(verified=True,object=self.client.ident,
                    observed=dict(name='Forge_DPlane',xyz=[0,0,0],groups=['initialShadingGroup'],uv_bounds=[[0,1],[0,1]]))),
                    str(uuid.uuid4()))
        self.assertTrue(pending['validation_pending'])
        self.assertEqual(pending['validation_call']['arguments']['object'],pending['object'])
        self.assertNotIn('undo',EXTENDED)
        self.assertNotIn('revoke',EXTENDED)
        self.assertNotIn('exec',EXTENDED)

    def test_new_tools_deny_invalid_names_foreign_objects_and_large_uv_shifts(self):
        view=View(self.client,extended=True)
        with editing_slot(view.aliases):
            with self.assertRaisesRegex(ValueError,'EDIT_SLOT_BUSY'):
                view.dispatch('preview_create',dict(name='Forge_X',shape='plane'))
        (view.aliases/'plan').write_text(json.dumps(dict(steps=['create_plane','rename','translate_uv','validate'])))
        obj=view.handle(self.client.ident,'object')
        for name,args in (('preview_create',dict(name='../plane',shape='plane')),('preview_create',dict(name='Forge_X',shape='torus')),
                          ('preview_rename',dict(name='image',object=obj)),
                          ('preview_uv',dict(object=obj,duv=[2,0])),('preview_uv',dict(object='other',duv=[0,0]))):
            with self.assertRaises((ValueError,RuntimeError)):
                view.dispatch(name,args)
        self.assertFalse(self.client.submits)
        (view.aliases/'verify-only').write_text('{}')
        with self.assertRaisesRegex(ValueError,'VERIFICATION_ONLY'):
            view.dispatch('preview_create',dict(name='Forge_Plane',shape='plane'))
        with self.assertRaisesRegex(ValueError,'VERIFICATION_ONLY'):
            view.dispatch('apply',dict(preview='preview_0123456789abcdef'))

    def test_real_client_persists_intent_before_lost_ack_and_reconnect_only_reads_status(self):
        who=Principal(str(uuid.uuid4()),str(uuid.uuid4()))
        baseline=Baseline(who.session_id,str(uuid.uuid4()),1,str(uuid.uuid4()),'a'*64)
        preview=str(uuid.uuid4())
        count=[]
        class Lost(SessionClient):
            def __init__(client):
                client.principal=who
                client.ledger=self.client.ledger
                client.registry=Registry()
            def context(client):
                return baseline
            def receipt(client,route,req):
                count.append((route,req['request_id']))
                if route=='submit':
                    raise Fault('RPC_TRANSPORT_UNCONFIRMED')
                raise Fault('HOLD_REQUEST_NOT_FOUND_NO_REPLAY_AUTHORITY')
        first=View(Lost())
        handle=first.handle(preview,'preview')
        lost=first.dispatch('apply',dict(preview=handle))
        self.assertEqual(lost['state'],'UNKNOWN')
        second=View(Lost())
        self.assertEqual(second.dispatch('status',dict(handle=lost['receipt'])),lost)
        self.assertEqual(second.dispatch('apply',dict(preview=handle)),lost)
        self.assertEqual([r for r,_ in count],['submit','status','status','status'])
        self.assertEqual(len({rid for _,rid in count}),1)
