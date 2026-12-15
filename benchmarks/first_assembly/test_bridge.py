"""Replay the exact model boundary on an isolated P04 loopback and the existing Maya imitation."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0,str(Path(__file__).resolve().parent))
import run as r
import qa_guard
from forge_b11_mcp import test_mcp as t
from bridge import measure

setUpModule=t.setUpModule


class Tape:
    serial=0
    def __init__(self, malformed=False):
        self.malformed=malformed
        self.results=[]

    def write(self,msg):
        if msg.get('method')=='turn/start':
            self.events=self.script(msg['id'])
        elif 'result' in msg:
            self.results.append(msg['result']['structuredContent'])

    def get(self,end):
        return next(self.events)

    def script(self,rpc):
        yield dict(id=rpc,result=dict(turn=dict(id='turn')))
        ctx=dict(threadId='thread',turnId='turn')
        for i,name in enumerate(r.TOOLS):
            args=dict(edit=copy.deepcopy(r.scenario.PLAN)) if not i else dict(preview=self.results[0]['request_id'])
            yield dict(id=100+i,method='item/tool/call',params=dict(ctx,tool=name,arguments=args,
                       callId='test-'+str(i),supportedResultFormat='structuredContent'))
        total=dict(inputTokens=2,outputTokens=1,cachedInputTokens=0,reasoningOutputTokens=0,totalTokens=3)
        yield dict(method='thread/tokenUsage/updated',params=dict(ctx,tokenUsage=dict(total=total)))
        text='{' if self.malformed else json.dumps(dict(status='COMPLETED',names=['Forge_BenchCube','Forge_BenchPlane']))
        yield dict(method='item/completed',params=dict(ctx,item=dict(type='agentMessage',phase='final_answer',text=text)))
        yield dict(method='turn/completed',params=dict(threadId='thread',turn=dict(id='turn',status='completed')))


class Checks(t.Rig):
    def setUp(self):
        super().setUp()
        self.assertEqual(t.wire.kind,'pinned P04')
        self.addCleanup(setattr,t.Routes,'handle',t.Routes.handle)
        qa_guard.observe(self.root,t.Routes)
        self.mcp=self.connect()
        self.bridge=r.OneAssembly(self.root,self.root,self.mcp.tool)

    def test_guarded_history(self):
        from types import SimpleNamespace
        from maya_toolkit.code_mode.p031.reconciliation import digest
        from forge_b11 import native_hook
        from forge_b11_mcp import host
        self.scene.plugin_entry_name=''
        initial=self.oracle()
        gate=t.Stop.gate(SimpleNamespace(engine=self.engine,ownership=self.ownership,oracle=self.oracle,initial=initial))
        with patch.object(host.HostB11Mcp,'configure_host',lambda *args: None), \
             patch.object(host.HostB11Mcp,'verify_work',host.HostB11Mcp.verify_work), \
             patch.object(native_hook.Controls,'call',native_hook.Controls.call),patch.object(qa_guard,'observe'):
            qa_guard.attach(self.root)
            gate.configure_host()
            controls=self.controls()
            start=controls.call('observe')
            self.bridge.health()
            r.model_step(Tape(),dict(threadId='thread'),self.bridge,{})
            done=controls.call('observe')
            self.assertEqual(self.bridge.applied['result']['before'],digest(start['full']))
            self.assertEqual(self.bridge.applied['result']['after'],digest(done['full']))
            self.assertEqual(r.scenario.scene(start),r.scenario.scene(controls.call('undo')))
            self.assertEqual(r.scenario.scene(done),r.scenario.scene(controls.call('redo')))
            r.persist(self.root/'verified-redo.json',dict(after=self.bridge.applied['result']['after']))
            gate.verify_work()
            self.assertEqual(self.ownership.undone,1)

    def test_no_unwind_on_uncertainty(self):
        from types import SimpleNamespace
        from forge_b11 import native_hook
        from forge_b11_mcp import host
        gate=t.Stop.gate(SimpleNamespace(engine=self.engine,ownership=self.ownership,oracle=self.oracle,initial=self.oracle()))
        with patch.object(host.HostB11Mcp,'configure_host',lambda *args: None), \
             patch.object(host.HostB11Mcp,'verify_work',host.HostB11Mcp.verify_work), \
             patch.object(native_hook.Controls,'call',native_hook.Controls.call),patch.object(qa_guard,'observe'):
            qa_guard.attach(self.root)
            gate.configure_host()
            r.model_step(Tape(),dict(threadId='thread'),self.bridge,{})
            with self.assertRaisesRegex(t.Denied,'HISTORY_UNPROVEN'):
                gate.verify_work()
            self.assertTrue(self.engine.held)
            self.assertEqual(self.ownership.undone,0)

    def test_mutated_envelope_or_session(self):
        do=self.bridge.bind('a','b')
        do('forge_preview',dict(edit=r.scenario.PLAN),'p',{})
        self.bridge.expected[0]['revision']+=1
        with self.assertRaisesRegex(ValueError,'SCENE_OR_CLIENT_DRIFT'):
            do('forge_apply',dict(preview=self.bridge.preview),'a',{})
        self.assertEqual(self.writes(),0)

    def test_wire_inventory(self):
        adapter=r.CheckedAdapter(self.root)
        self.addCleanup(adapter.close)
        self.assertEqual(adapter.inventory(),r.O.digest(r.mcp.DEFINITIONS))
        self.assertEqual(adapter.tool('health')['registry_version'],'forge-b11/1')

    def test_two_real_mcp_calls(self):
        self.bridge.health()
        metrics={}
        r.model_step(Tape(),dict(threadId='thread'),self.bridge,metrics)
        sizes=[tool['received_bytes'] for tool in metrics['tools']]
        print('P04 accepted sizes',sizes)
        self.assertTrue(all(0<n<=1024 for n in sizes))
        self.assertEqual([x['name'] for x in metrics['tools']],list(r.TOOLS))
        self.assertEqual(self.writes(),1)
        self.assertEqual(len(self.bridge.requests),2)
        self.assertEqual(len(set(self.bridge.requests)),2)
        self.assertEqual(t.wire.routes.log.count('submit'),2)
        self.assertEqual(len(list(self.root.glob('receipt-*.json'))),2)
        with self.assertRaisesRegex(ValueError,'CALL_ORDER'):
            self.bridge.dispatch('forge_apply',dict(preview=self.bridge.preview),'3',{})
        self.assertEqual(self.writes(),1)

    def test_foreign_calls(self):
        do=self.bridge.bind('th','turn')
        for invalid in (dict(preview=str(uuid4())),dict(edit=r.scenario.PLAN,request_id=str(uuid4()))):
            with self.assertRaises(ValueError):
                do('forge_preview',invalid,str(uuid4()),{})
        for kind in ('forge_apply','forge_inspect','forge_status'):
            with self.assertRaisesRegex(ValueError,'CALL_ORDER'):
                do(kind,{},kind,{})
        self.assertEqual(self.writes(),0)

    def test_task_and_order(self):
        do=self.bridge.bind('a','b')
        for bad in ('move','name','shape','swap','size'):
            edit=copy.deepcopy(r.scenario.PLAN)
            if bad=='move':
                edit['items'][0]['xyz'][1]=0.1
            elif bad=='swap':
                edit['items'].reverse()
            elif bad=='size':
                edit['items'].pop()
            else:
                edit['items'][0][bad]='plane' if bad=='shape' else 'Forge_Anything'
            with self.assertRaises(ValueError):
                do('forge_preview',dict(edit=edit),bad,{})
        self.assertNotIn('submit',t.wire.routes.log)

    def test_preview_identity(self):
        do=self.bridge.bind('a','b')
        do('forge_preview',dict(edit=r.scenario.PLAN),'p',{})
        with self.assertRaisesRegex(ValueError,'PREVIEW_BINDING'):
            do('forge_apply',dict(preview=str(uuid4())),'a',{})
        with self.assertRaisesRegex(ValueError,'CALL_ORDER'):
            do('forge_apply',dict(preview=self.bridge.preview),'p',{})
        self.assertEqual(self.writes(),0)

    def test_lost_receipt(self):
        def drop(tool,**args):
            row=self.mcp.tool(tool,**args)
            if tool=='apply':
                return dict(state='UNKNOWN',request_id=args['request_id'],next=r.mcp.STATUS)
            return row
        self.bridge.tool=drop
        r.model_step(Tape(),dict(threadId='thread'),self.bridge,{})
        self.assertEqual(self.writes(),1)
        self.assertEqual([x['tool'] for x in self.bridge.controller].count('forge_status'),1)

    def test_unknown_without_permission(self):
        def uncertain(tool,**args):
            if tool=='apply':
                return dict(state='UNKNOWN',request_id=args['request_id'],next=r.mcp.CLOSE)
            return self.mcp.tool(tool,**args)
        self.bridge.tool=uncertain
        with self.assertRaisesRegex(ValueError,'NONFINAL'):
            r.model_step(Tape(),dict(threadId='thread'),self.bridge,{})
        self.assertNotIn('forge_status',[x['tool'] for x in self.bridge.controller])
        self.assertEqual(self.writes(),0)
        self.assertFalse((self.root/'verified-redo.json').exists())

    def test_invalid_final_retained(self):
        with self.assertRaises(json.JSONDecodeError):
            r.model_step(Tape(True),dict(threadId='thread'),self.bridge,{})
        self.assertEqual(r.O.load(self.root/'final-text.json'),dict(text='{'))
        self.assertEqual(self.writes(),1)

    def test_oversize(self):
        with self.assertRaisesRegex(ValueError,'REQUEST_LIMIT'):
            measure({},'id',str(uuid4()),'model.preview',dict(name='x'*1024))

    def test_bootstrap_without_launch(self):
        import tempfile
        with tempfile.TemporaryDirectory(dir=r.HOME/'temp') as temp:
            dest=Path(temp)
            def fake(host):
                text=r.smoke.bootstrap("import sys; sys.path.insert(0,'x'); from maya_toolkit.code_mode.v1.ui import start; start('r')",host)
                compile(text,'bootstrap','exec')
                self.assertIn("qa_guard.py",text)
                self.assertLess(text.index('qa_guard.py'),text.index('from forge_b11_mcp.host import start'))
                self.assertNotIn('SafeModeAllowedlistPaths',text)
                return 0
            with patch.object(r,'OUT',dest),patch.object(r,'frozen'),patch.object(r,'LEASE',dest/'lease'), \
                 patch.object(r,'PLAN',dest/'plan'),patch.object(r.smoke,'launch',side_effect=fake):
                r.persist(r.PLAN,{})
                r.persist(r.LEASE,dict(plan=r.O.sha(r.PLAN)))
                self.assertEqual(r.child(),0)
                with self.assertRaises(FileExistsError):
                    r.child()

    def test_no_client_on_unapproved(self):
        with patch.object(r,'check'),patch.object(r.smoke,'control') as launch,patch.object(r,'client') as client, \
                patch.object(r.O,'sha',return_value='real'):
            with self.assertRaisesRegex(ValueError,'NO_APPROVAL'):
                r.execute('wrong')
            launch.assert_not_called()
            client.assert_not_called()


if __name__=='__main__':
    unittest.main()
