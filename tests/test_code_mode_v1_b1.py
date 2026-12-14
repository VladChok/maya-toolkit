"""Offline B1 checks. The real contract, queue, journal, admission, client, MCP loop and native code run on a Maya imitation."""
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
import uuid
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'scripts'),str(ROOT/'tests')]
from maya_toolkit.code_mode.core import Fault
from maya_toolkit.code_mode.maya_adapter import MayaBridge
from maya_toolkit.code_mode.p031.reconciliation import Baseline, canonical, digest
from maya_toolkit.code_mode.p031.registry import Denied
from maya_toolkit.code_mode.p032.ui_qa import HostQA
from maya_toolkit.code_mode.p036.identity import ClientDirectory
from maya_toolkit.code_mode.p037.journal import RecoverableJournal
from maya_toolkit.code_mode.v1 import mcp as b0_mcp
from maya_toolkit.code_mode.v1.client import SessionClient
from maya_toolkit.code_mode.v1.contract import API, OPERATIONS, Registry as RegistryB0
from maya_toolkit.code_mode.v1.native import NativeFixture
from maya_toolkit.code_mode.v1.b1 import EDITION, mcp, owner as owner_commands
from maya_toolkit.code_mode.v1.b1.client import PlansB1, SessionB1
from maya_toolkit.code_mode.v1.b1.contract import (ASSEMBLY_GRANT, CAPABILITIES, Registry, normalized, plan_digest)
from maya_toolkit.code_mode.v1.b1.host import AuthorityB1, ControlB1, ExecutorB1
from maya_toolkit.code_mode.v1.b1.native import NativeB1, check_delta
from test_code_mode_v1_b1_scene import fixture, install


def uid():
    return str(uuid.uuid4())


def cube(name, *xyz):
    return dict(shape='cube',name=name,xyz=list(xyz) or [0,0,0])


def plane(name, *xyz):
    return dict(cube(name,*xyz),shape='plane')


def assembly(*items):
    return dict(kind='assembly.create',items=list(items))


S03 = assembly(cube('Forge_BenchCube',2,0,0),plane('Forge_BenchPlane',-2,0,1))
FOUR = assembly(cube('Forge_A',1,0,0),plane('Forge_B',2,0,0),cube('Forge_C',3,0,0),plane('Forge_D',4,0,0))


class Rig(unittest.TestCase):
    """One disposable B1 session without Maya, HTTP or a model."""
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root/'fixture-main.ma').write_bytes(b'fixture')
        self.scene = fixture(self.root)
        self.cmds = install(self,self.scene)
        for name in ('P032_texture','P032_missing'):
            self.scene.add(name,'file').attrs['fileTextureName'] = str(self.root/(name+'.ppm'))
        self.ids = dict(session_id=uid(),scene_id=uid(),bridge_generation=uid())
        self.revision, self.frozen = 1, None
        self.native = NativeB1(self.root/'fixture-main.ma',self.root,MayaBridge(self.root),self.oracle)
        self.journal = self.open_journal()
        self.directory = ClientDirectory(self.root)
        self.addCleanup(self.directory.close)
        self.start_engine()
        self.baseline()
        self.lose = []      # routes whose next reply is lost after the host handled the request
        self.drop = []      # routes whose next request never reaches the host
        self.wire_log = []
        self.paused = False

    def open_journal(self):
        journal = RecoverableJournal(self.root/'request-audit.jsonl')
        self.addCleanup(journal.close)
        return journal

    def start_engine(self):
        self.engine = ExecutorB1(self.journal,self.baseline,self.native)
        self.authority = AuthorityB1(self.engine,lambda:self.cached,CAPABILITIES,directory=self.directory)
        self.engine.authorize_dispatch = self.authority.dispatch_allowed
        self.api = ControlB1(self.authority)

    def oracle(self):
        # The real P031 snapshot and P032 additions, executed against the imitation.
        return HostQA.oracle(SimpleNamespace(plugin_node=None,texture='P032_texture',missing='P032_missing'))

    def baseline(self):
        mark = digest(self.oracle())
        if self.frozen not in (None,mark):
            self.revision += 1
        self.frozen = mark
        self.cached = Baseline(revision=self.revision,fingerprint=mark,**self.ids)
        return self.cached

    def client(self, capabilities=CAPABILITIES, cls=SessionB1):
        key, proof = self.directory.enroll()
        ticket, who = self.authority.issue(key,capabilities,ttl=600,credential=proof)
        (self.root/'codex-grant.private').write_bytes(canonical(dict(origin='o',token='t',ticket=ticket,port=20000,pid=1,
            principal=vars(who),binding={k:self.cached.wire()[k] for k in self.ids})))
        rig = self

        class Local(cls):
            def wire(self, route, body):
                raw = canonical(dict(ticket=self.ticket,body=body))
                if len(raw) > 1024:
                    raise Fault('REQUEST_LIMIT')
                rig.wire_log.append(route)
                if route in rig.drop:
                    rig.drop.remove(route)
                    raise Fault('RPC_TRANSPORT_UNCONFIRMED')
                try:
                    reply = json.loads(canonical(rig.api.handle(route,json.loads(raw))))
                except Denied as exc:
                    raise Fault(str(exc)) from None
                if not rig.paused:
                    while rig.engine.queue and not rig.engine.held:
                        rig.engine.run_next()
                if route in rig.lose:
                    rig.lose.remove(route)
                    raise Fault('RPC_TRANSPORT_UNCONFIRMED')
                return reply
        return Local(self.root)

    def tool(self, client, name, **args):
        if name not in ('health','disconnect') and 'request_id' not in args:
            args['request_id'] = uid()
        return b0_mcp.call(client,'forge_'+name,args)

    def preview(self, client, edit=S03):
        row = self.tool(client,'preview',edit=edit)
        self.assertEqual(row['state'],'COMPLETED',row['reason'])
        return row['request_id']

    def refused(self, client, edit, reason):
        before, undos = self.oracle(), len(self.scene.undos)
        row = self.tool(client,'preview',edit=edit)
        self.assertEqual((row['state'],row['reason']),('FAILED',reason))
        self.assertEqual((self.oracle(),len(self.scene.undos)),(before,undos))


class References(Rig):
    def rows(self, client=None):
        page = self.tool(client or self.client(('scene.inspect',)),'inspect',section='hierarchy',offset=0,limit=16)
        self.assertEqual(page['state'],'COMPLETED',page['reason'])
        return {r['path']:r for r in page['result']['rows']},page['result']['provenance']

    def test_s01_transform_and_shape_are_authoritative_and_read_only(self):
        before, undos = self.oracle(), len(self.scene.undos)
        rows, meta = self.rows()
        for path in ('|P032_cube','|P032_cube|P032_cubeShape'):
            self.assertIs(rows[path]['isReferenced'],False)
        for path in ('|qaRef:referenceMesh','|qaRef:referenceMesh|qaRef:referenceMeshShape'):
            self.assertIs(rows[path]['isReferenced'],True)
            self.assertEqual((rows[path]['source'],rows[path]['status'],rows[path]['reason']),
                             ('maya.referenceQuery','OK',None))
        self.assertEqual(meta['version'],EDITION)
        self.assertTrue(meta['references']['complete'])
        self.assertEqual((self.oracle(),len(self.scene.undos)),(before,undos))

    def test_names_and_parents_prove_nothing(self):
        s = self.scene
        s.primitive('local:lookalike','cube')
        top, _ = s.primitive('plainReferenced','cube',referenced=True)
        s.primitive('nested:inner:mesh','cube',referenced=True)
        s.primitive('localChild','plane',top)
        rows, _ = self.rows(self.after_edit())
        flags = {p.rsplit('|',1)[-1]:r['isReferenced'] for p,r in self.all_rows().items()}
        self.assertIs(flags['local:lookalike'],False)
        self.assertIs(flags['plainReferenced'],True)
        self.assertIs(flags['nested:inner:mesh'],True)
        self.assertIs(flags['localChild'],False)

    def after_edit(self):
        self.baseline()
        return self.client(('scene.inspect',))

    def all_rows(self):
        plans = PlansB1(self.client(('scene.inspect',)))
        try:
            return {r['path']:r for r in plans.read('hierarchy',{})}
        finally:
            plans.close()

    def test_instances_keep_every_dag_path(self):
        s = self.scene
        _, shape = s.primitive('first','cube')
        shape.parents.append(s.add('second','transform',referenced=True).uuid)
        self.baseline()
        rows = self.all_rows()
        self.assertIs(rows['|first|firstShape']['isReferenced'],False)
        self.assertIs(rows['|second|firstShape']['isReferenced'],False)
        self.assertIs(rows['|second']['isReferenced'],True)
        self.assertIs(rows['|first']['isReferenced'],False)

    def test_failed_or_odd_answer_is_unknown_per_node(self):
        def fault(n, real, args, kw):
            if args[0] == '|qaRef:referenceMesh':
                raise RuntimeError('D:/private/path.ma')
            return 'yes' if args[0] == '|P032_cube' else NotImplemented
        self.scene.faults['referenceQuery'] = fault
        rows, _ = self.rows()
        self.assertEqual([rows['|qaRef:referenceMesh'][k] for k in ('isReferenced','status','reason')],
                         [None,'UNKNOWN','REFERENCE_QUERY_FAILED'])
        self.assertEqual(rows['|P032_cube']['reason'],'REFERENCE_QUERY_UNEXPECTED')
        self.assertIs(rows['|qaRef:referenceMesh|qaRef:referenceMeshShape']['isReferenced'],True)
        self.assertNotIn('private',json.dumps(rows))

    def test_unloaded_reference_is_a_declared_gap_without_a_path(self):
        self.scene.add('goneRN','reference')
        self.scene.references['goneRN'] = dict(self.scene.references['qaRefRN'],loaded=False)
        self.baseline()
        _, meta = self.rows()
        self.assertEqual((meta['references']['unloaded'],meta['references']['complete']),(['goneRN'],False))
        self.assertNotIn('.ma',json.dumps(meta))

    def test_plan_and_details_keep_provenance_and_unknown_coverage(self):
        for i in range(12):  # more than one 16-row page
            self.scene.primitive(f'extra{i}','plane')
        self.baseline()
        client = self.client(('scene.inspect',))
        plans = PlansB1(client)
        self.addCleanup(plans.close)
        program = dict(version=2,returns=['names'],steps=[
            dict(id='all',op='read',tool='hierarchy'),
            dict(id='refs',op='filter',inputs=['all'],spec=dict(field='isReferenced',predicate='eq',value=True)),
            dict(id='names',op='select',inputs=['refs'],spec=dict(fields=['path','isReferenced']))])
        result = b0_mcp.call(client,'forge_plan',dict(program=program),plans)
        self.assertEqual({r['path'] for r in result['results']['names']},
                         {'|qaRef:referenceMesh','|qaRef:referenceMesh|qaRef:referenceMeshShape'})
        self.assertEqual((result['status'],result['reference_provenance']['version']),('OK',EDITION))
        page = b0_mcp.call(client,'forge_details',dict(ref=result['details']['all']['ref'],offset=0,limit=16),plans)
        self.assertEqual(page['total_rows'],30)
        self.assertTrue(all('isReferenced' in r for r in page['rows']))
        # An unknown that the filter drops still makes the whole plan PARTIAL.
        self.scene.faults['referenceQuery'] = lambda n,real,args,kw: (
            None if args[0] == '|P032_cube' and 'isNodeReferenced' in kw else NotImplemented)
        result = b0_mcp.call(client,'forge_plan',dict(program=program),plans)
        self.assertEqual((result['status'],result['coverage']['unavailable_checks']),('PARTIAL',{'status:UNKNOWN':1}))

    def test_revision_drift_between_pages_never_returns_mixed_rows(self):
        for i in range(12):
            self.scene.primitive(f'extra{i}','plane')
        self.baseline()
        client = self.client(('scene.inspect',))
        plans = PlansB1(client)
        self.addCleanup(plans.close)
        real, seen = client.action, []

        def action(op, args, rid):
            row = real(op,args,rid)
            if not seen:
                self.scene.one('P032_sphere').attrs['translateX'] = 9.
                self.baseline()
            seen.append(args['offset'])
            return row
        client.action = action
        with self.assertRaisesRegex(Fault,'STALE_SESSION_SCENE'):
            plans.execute(dict(version=2,returns=['all'],steps=[dict(id='all',op='read',tool='hierarchy')]))
        self.assertEqual(seen,[0,16])

    def test_b0_native_and_shared_reader_are_unchanged(self):
        b0 = NativeFixture(self.root/'fixture-main.ma',self.root,MayaBridge(self.root),self.oracle)
        page = b0.inspect(dict(section='hierarchy',offset=0,limit=16))
        self.assertEqual(set(page),{'section','total','offset','rows','next_offset'})
        self.assertTrue(all(set(r) == {'path','type'} for r in page['rows']))
        self.assertEqual(MayaBridge(self.root)('scene.nodes',{}),page['rows'])


class Contract(Rig):
    def test_closed_schema(self):
        good = cube('Forge_A',1,2,3)
        bad = [assembly(),assembly(*[cube('Forge_N'+c) for c in 'abcde']),dict(S03,extra=1),dict(kind='assembly.create'),
               dict(S03,items=tuple(S03['items'])),assembly('cube'),assembly(dict(good,size=2)),
               assembly({k:v for k,v in good.items() if k != 'xyz'}),assembly(dict(good,shape='sphere')),
               assembly(dict(good,shape=['cube'])),assembly(dict(good,name='P032_cube')),
               assembly(dict(good,name='Forge_A\n')),assembly(dict(good,name='|Forge_A')),
               assembly(dict(good,name='ns:Forge_A')),assembly(dict(good,name='Forge_'+'a'*41))]
        bad += [assembly(dict(good,xyz=xyz)) for xyz in ([0,0],[0,0,0,0],[0,0,True],[0,0,'1'],[0,0,float('nan')],
                                                        [float('inf'),0,0],[1000.01,0,0],(0,0,0))]
        for edit in bad:
            with self.subTest(edit=edit),self.assertRaises(Denied):
                Registry().validate('model.preview',edit,EDITION)
        Registry().validate('model.preview',FOUR,EDITION)

    def test_plan_names_collide_with_each_other_and_with_automatic_shapes(self):
        for pair in (('Forge_A','Forge_A'),('Forge_A','Forge_AShape'),('Forge_B1','Forge_BShape1')):
            with self.subTest(pair=pair),self.assertRaisesRegex(Denied,'ASSEMBLY_NAME_COLLISION'):
                Registry().validate('model.preview',assembly(*map(cube,pair)),EDITION)

    def test_versions_do_not_mix(self):
        for registry, edit, version in ((RegistryB0(),S03,API),(Registry(),S03,API),(RegistryB0(),S03,EDITION)):
            with self.assertRaises(Denied):
                registry.validate('model.preview',edit,version)
        with self.assertRaisesRegex(Denied,'RPC_CONTEXT'):
            self.client(OPERATIONS,cls=SessionClient).health()
        self.assertEqual(self.client().health()['registry_version'],EDITION)

    def test_normalized_plan_hash(self):
        self.assertEqual(plan_digest(assembly(cube('Forge_A',2,-0.0,0))),plan_digest(assembly(cube('Forge_A',2.0,0,0))))
        self.assertNotEqual(plan_digest(S03),plan_digest(assembly(*reversed(S03['items']))))

    def test_catalog_adds_only_the_assembly(self):
        old = b0_mcp.DEFINITIONS['forge_preview']['inputSchema']['properties']['edit']['oneOf']
        new = mcp.DEFINITIONS['forge_preview']['inputSchema']['properties']['edit']['oneOf']
        self.assertEqual(new[:-1],old)
        self.assertEqual(new[-1]['properties']['kind'],{'const':'assembly.create'})
        self.assertFalse(new[-1]['properties']['items']['items']['additionalProperties'])
        self.assertEqual(set(mcp.DEFINITIONS),set(b0_mcp.DEFINITIONS))
        self.assertNotIn('assembly',json.dumps(b0_mcp.DEFINITIONS))

    def test_wire_limit_is_checked_before_the_request_id_is_used(self):
        client, rid = self.client(), uid()
        self.assertEqual(self.tool(client,'preview',edit=FOUR,request_id=uid())['state'],'COMPLETED')
        large = assembly(*[cube('Forge_'+c*40,-999.123456789012,-999.123456789012,-999.123456789012) for c in 'abcd'])
        self.wire_log.clear()
        with self.assertRaisesRegex(Fault,'REQUEST_LIMIT'):
            self.tool(client,'preview',edit=large,request_id=rid)
        self.assertEqual(self.wire_log,['context'])
        self.assertEqual(self.tool(client,'preview',edit=S03,request_id=rid)['state'],'COMPLETED')


class Admission(Rig):
    def test_model_grant_does_not_include_assembly(self):
        client = self.client(OPERATIONS)
        with self.assertRaisesRegex(Fault,'HOLD_CAPABILITY'):
            self.tool(client,'preview',edit=S03)
        # The old kind still works for the same grant.
        row = self.tool(client,'apply',preview=self.preview(client,dict(kind='primitive.create',shape='cube',name='Forge_Old')))
        self.assertEqual(row['state'],'COMPLETED')

    def test_foreign_preview_and_capability_as_operation(self):
        first = self.client()
        preview = self.preview(first)
        with self.assertRaisesRegex(Fault,'HOLD_REQUEST_OWNER_MISMATCH'):
            self.tool(self.client(),'apply',preview=preview)
        with self.assertRaisesRegex(Fault,'HOLD_CAPABILITY'):
            self.tool(self.client(OPERATIONS),'apply',preview=preview)
        body = dict(self.cached.wire(),client_id=first.principal.client_id,request_id=uid(),registry_version=EDITION,
                    operation=ASSEMBLY_GRANT,arguments={},timeout_seconds=10)
        with self.assertRaisesRegex(Fault,'HOLD_UNSUPPORTED_CAPABILITY_OR_SCHEMA'):
            first.wire('submit',body)
        self.assertFalse(self.scene.undos)

    def test_unbound_executor_and_native_fail_closed(self):
        client = self.client()
        self.engine.authorize_dispatch = None
        with self.assertRaisesRegex(Fault,'HOLD_CAPABILITY'):
            self.tool(client,'preview',edit=S03)
        native = NativeB1(self.root/'fixture-main.ma',self.root,None,self.oracle)
        with self.assertRaisesRegex(Denied,'WRITE_GUARD_REQUIRED'):
            native.apply(S03,uid(),uid())
        self.assertFalse(self.scene.undos)

    def test_scene_preconditions_write_nothing(self):
        client = self.client()
        s = self.scene
        s.add('Forge_BenchCubeShape','transform')
        self.baseline()
        self.refused(client,S03,'NAME_IN_USE')
        s.add('Forge_BoxShape7','transform')
        self.baseline()
        self.refused(client,assembly(cube('Forge_Box7')),'NAME_IN_USE')
        s.units = 'm'
        self.baseline()
        self.refused(client,FOUR,'LINEAR_UNIT_UNSUPPORTED')
        s.units, s.namespace = 'cm', ':other'
        self.baseline()
        self.refused(client,FOUR,'ROOT_NAMESPACE_REQUIRED')
        s.namespace, s.undo_enabled = ':', False
        self.refused(client,FOUR,'UNDO_REQUIRED')
        s.undo_enabled = True
        self.native.owned = {uid():'x' for _ in range(13)}
        self.refused(client,FOUR,'CREATED_OBJECT_LIMIT')
        del self.native.owned[next(iter(self.native.owned))]
        self.assertEqual(self.tool(client,'preview',edit=FOUR)['result']['remaining_after'],0)

    def test_revoked_while_queued(self):
        client = self.client()
        preview = self.preview(client)
        self.paused = True
        req = self.raw_apply(client,preview)
        self.assertEqual(client.wire('submit',req)['state'],'QUEUED')
        self.authority.revoke_client(client.principal.client_id)
        row = self.engine.run_next()
        self.assertEqual((row['state'],row['reason']),('FAILED','GRANT_NO_LONGER_VALID'))
        self.assertFalse(self.scene.undos)
        with self.assertRaisesRegex(Fault,'HOLD_AUTH'):
            client.wire('context',{})

    def raw_apply(self, client, preview, rid=None):
        return dict(client.context().wire(),client_id=client.principal.client_id,request_id=rid or uid(),
                    registry_version=EDITION,operation='model.apply',arguments=dict(preview=preview),timeout_seconds=20)

    def test_last_gate_stops_revoked_cancelled_timed_out_and_drifted_writes(self):
        cases = {
            'GRANT_NO_LONGER_VALID': lambda c,rid: self.authority.revoke_client(c.principal.client_id),
            'STOPPED_BEFORE_WRITE': lambda c,rid: self.engine.cancel(rid,c.principal),
            'BASELINE_CHANGED_BEFORE_WRITE': lambda c,rid: self.scene.one('P032_sphere').attrs.update(translateY=3.),
        }
        for reason, action in cases.items():
            with self.subTest(reason=reason):
                client = self.client()
                preview = self.preview(client)
                req = self.raw_apply(client,preview)
                real = self.native.check_assembly

                def check(args):
                    real(args)
                    action(client,req['request_id'])
                self.paused = True
                client.wire('submit',req)
                before = self.oracle()
                with patch.object(self.native,'check_assembly',check):
                    row = self.engine.run_next()
                self.paused = False
                self.assertFalse(self.scene.undos)
                if reason.startswith('BASELINE'):
                    # The scene moved under a running write request, so the host cannot call it a clean failure.
                    self.assertEqual((row['state'],row['observed']['error']),('UNKNOWN',reason))
                    self.assertTrue(self.engine.held)
                else:
                    self.assertEqual((row['state'],row['reason'],row['preservation']),('FAILED',reason,'PASS'))
                    self.assertEqual(self.oracle(),before)

    def test_timeout_before_the_write_never_mutates(self):
        client = self.client()
        req = self.raw_apply(client,self.preview(client))
        self.paused = True
        client.wire('submit',req)
        real = self.native.check_assembly
        with patch.object(self.native,'check_assembly',
                          lambda args:(real(args),self.engine.timeout(req['request_id'],client.principal))):
            row = self.engine.run_next()
        self.assertEqual((row['state'],row['reason']),('FAILED','STOPPED_BEFORE_WRITE'))
        self.assertTrue(self.engine.held)
        self.assertFalse(self.scene.undos)

    def test_stale_revision_after_preview_and_while_queued(self):
        client = self.client()
        preview = self.preview(client)
        self.scene.one('P032_sphere').attrs['translateX'] = 1.
        self.baseline()
        with self.assertRaisesRegex(Fault,'HOLD_PREVIEW_BASELINE_CHANGED'):
            self.tool(client,'apply',preview=preview)
        preview = self.preview(client)
        self.paused = True
        req = self.raw_apply(client,preview)
        client.wire('submit',req)
        self.scene.one('P032_sphere').attrs['translateX'] = 2.
        row = self.engine.run_next()
        self.assertEqual((row['state'],row['reason']),('FAILED','BASELINE_CHANGED_BEFORE_DISPATCH'))
        self.assertFalse(self.scene.undos)

    def test_recorded_plan_hash_is_checked_at_dispatch(self):
        client = self.client()
        preview = self.preview(client)
        self.engine.rows[preview]['result']['plan_sha256'] = '0'*64
        row = self.tool(client,'apply',preview=preview)
        self.assertEqual((row['state'],row['reason']),('FAILED','PREVIEW_PLAN_CHANGED'))
        self.assertFalse(self.scene.undos)


class Commit(Rig):
    def test_s03_two_external_calls_one_undo_through_the_mcp_loop(self):
        client = self.client()
        before = self.oracle()
        preview, commit = uid(), uid()
        calls = [dict(name='forge_preview',arguments=dict(request_id=preview,edit=S03)),
                 dict(name='forge_apply',arguments=dict(request_id=commit,preview=preview))]
        lines = b''.join(canonical(dict(jsonrpc='2.0',id=i,method='tools/call',params=p))+b'\n' for i,p in enumerate(calls))
        out = io.BytesIO()
        with patch.object(sys,'stdin',SimpleNamespace(buffer=io.BytesIO(lines))), \
                patch.object(sys,'stdout',SimpleNamespace(buffer=out)):
            b0_mcp.messages(client,None,definitions=mcp.DEFINITIONS)
        replies = [json.loads(line)['result'] for line in out.getvalue().splitlines()]
        self.assertEqual([r['isError'] for r in replies],[False,False])
        row = json.loads(replies[1]['content'][0]['text'])
        self.assertEqual((row['state'],row['checks'],row['preservation']),('COMPLETED','COMPLETE','SCOPED_DELTA'))
        self.assertEqual([(o['observed']['name'],o['observed']['xyz'],o['observed']['faces']) for o in row['result']['objects']],
                         [('Forge_BenchCube',[2,0,0],6),('Forge_BenchPlane',[-2,0,1],1)])
        self.assertEqual([u[0] for u in self.scene.undos],['ForgeB1_'+commit])
        self.assertEqual(self.native.undo_names,['ForgeB1_'+commit])
        after = self.oracle()
        self.assertEqual((after['selection'],len(after['nodes'])),(before['selection'],len(before['nodes'])+4))
        self.assertEqual((row['result']['before'],row['result']['after']),(digest(before),digest(after)))
        self.cmds.undo()
        self.scene.modified = before['modified']
        self.assertEqual(self.oracle(),before)

    def test_created_objects_are_owned_and_old_kinds_continue(self):
        client = self.client()
        objects = self.tool(client,'apply',preview=self.preview(client,FOUR))['result']['objects']
        self.assertEqual(len(objects),4)
        edit = dict(kind='repair.material',object=objects[0]['object'])
        row = self.tool(client,'apply',preview=self.preview(client,edit))
        self.assertEqual(row['result']['observed']['groups'],['P032_SG'])
        self.assertEqual(self.tool(self.client(),'validate',object=objects[0]['object'])['reason'],'OBJECT_OUTSIDE_GRANT')
        self.assertEqual(len(self.scene.undos),2)

    def test_empty_selection_stays_empty_and_numbered_names_work(self):
        self.scene.selection = []
        self.baseline()
        client = self.client()
        row = self.tool(client,'apply',preview=self.preview(client,assembly(cube('Forge_Box1'),cube('Forge_Box2',3,0,0))))
        self.assertEqual(row['state'],'COMPLETED',row['reason'])
        self.assertEqual(self.oracle()['selection'],[])

    def test_s08_reply_lost_after_commit_resolves_by_id_without_a_second_write(self):
        client = self.client()
        edit = assembly(cube('Forge_BenchRecovery'))
        preview, rid = self.preview(client,edit), uid()
        # The commit happens, then both the submit reply and the first status reply are lost.
        self.lose = ['submit','status']
        row = self.tool(client,'apply',preview=preview,request_id=rid)
        self.assertEqual((row['state'],row['reason']),('UNKNOWN','STATUS_UNCONFIRMED'))
        self.assertEqual(len(self.scene.undos),1)
        self.wire_log.clear()
        found = self.tool(client,'status',request_id=rid)
        self.assertEqual((found['state'],found['result']['objects'][0]['observed']['name']),('COMPLETED','Forge_BenchRecovery'))
        self.assertEqual(self.tool(client,'apply',preview=preview,request_id=rid),found)
        self.assertNotIn('submit',self.wire_log)
        with self.assertRaisesRegex(Denied,'REQUEST_ID_COLLISION'):
            self.tool(client,'apply',preview=uid(),request_id=rid)
        with self.assertRaisesRegex(Denied,'REQUEST_ID_COLLISION'):
            self.tool(client,'preview',edit=S03,request_id=rid)
        with self.assertRaisesRegex(Fault,'HOLD_PREVIEW_BASELINE_CHANGED'):
            self.tool(client,'apply',preview=preview)
        with self.assertRaisesRegex(Fault,'HOLD_REQUEST_OWNER_MISMATCH'):
            self.client().wire('status',dict(request_id=rid))
        self.assertEqual((len(self.scene.undos),self.cmds.s.calls.count('polyCube')),(1,1))

    def test_host_replays_the_same_body_and_rejects_a_changed_one(self):
        client = self.client()
        preview = self.preview(client)
        rid = uid()
        done = self.tool(client,'apply',preview=preview,request_id=rid)
        req = client.stored(rid)
        self.assertEqual(client.wire('submit',req)['result'],done['result'])
        with self.assertRaisesRegex(Fault,'HOLD_DUPLICATE_ID_DIFFERENT_PAYLOAD'):
            client.wire('submit',dict(req,timeout_seconds=19))
        with self.assertRaisesRegex(Fault,'HOLD_PREVIEW_ALREADY_USED'):
            client.wire('submit',dict(req,request_id=uid()))
        self.assertEqual(len(self.scene.undos),1)

    def test_request_lost_before_the_host_is_unknown_and_not_resent(self):
        client = self.client()
        preview, rid = self.preview(client), uid()
        self.drop = ['submit']
        for _ in range(2):
            self.assertEqual(self.tool(client,'apply',preview=preview,request_id=rid)['state'],'UNKNOWN')
        self.assertFalse(self.scene.undos)

    def test_restart_after_commit_keeps_the_receipt_and_never_replays(self):
        client = self.client()
        rid = uid()
        done = self.tool(client,'apply',preview=self.preview(client),request_id=rid)
        self.journal.close()
        self.journal = self.open_journal()
        self.start_engine()
        self.assertFalse(self.engine.held)
        self.assertEqual(self.engine.status(rid,client.principal)['result'],done['result'])
        self.assertFalse(self.engine.queue)
        self.assertEqual(len(self.scene.undos),1)

    def test_death_after_commit_before_the_receipt_is_unknown_and_held(self):
        client = self.client()
        preview, rid = self.preview(client), uid()

        class Death(BaseException):
            pass
        with patch.object(self.engine,'_finish',side_effect=Death()),self.assertRaises(Death):
            self.tool(client,'apply',preview=preview,request_id=rid)
        self.assertEqual(len(self.scene.undos),1)
        self.journal.close()
        self.journal = self.open_journal()
        self.start_engine()
        row = self.engine.status(rid,client.principal)
        self.assertEqual((row['state'],row['reason'],self.engine.held),('UNKNOWN','EXECUTOR_RESTART_UNCONFIRMED',True))
        self.assertIsNone(self.engine.run_next())
        with self.assertRaisesRegex(Denied,'EXECUTOR_HELD'):
            self.engine.submit(dict(row['request'],request_id=uid(),operation='scene.inspect',
                                    arguments=dict(section='hierarchy',offset=0,limit=1)),client.principal)
        self.assertEqual(len(self.scene.undos),1)


class Rollback(Rig):
    def fails(self, client, edit=FOUR):
        before = self.oracle()
        rid = uid()
        row = self.tool(client,'apply',preview=self.preview(client,edit),request_id=rid)
        return before, row

    def check_restored(self, before, row):
        self.assertEqual((row['state'],row['reason'],row['preservation']),('FAILED','EDIT_REJECTED_ROLLED_BACK','PASS'))
        self.assertIsNone(row['result'])
        self.assertEqual(self.oracle(),before)
        self.assertEqual((self.native.owned,self.native.undo_names,self.scene.undos,self.engine.held),({},[],[],False))

    def test_every_item_and_stage_rolls_back_completely(self):
        client = self.client()
        real_create, real_verify = self.native.create_item, self.native.verify_item
        for stage in ('before_create','after_create','verify'):
            for index in range(4):
                with self.subTest(stage=stage,index=index):
                    name = FOUR['items'][index]['name']

                    def create(c, item, owner, created):
                        if item['name'] == name and stage == 'before_create':
                            raise RuntimeError('INJECTED')
                        real_create(c,item,owner,created)
                        if item['name'] == name and stage == 'after_create':
                            raise RuntimeError('INJECTED')

                    def verify(item, uid_, owner):
                        if item['name'] == name and stage == 'verify':
                            raise RuntimeError('INJECTED')
                        return real_verify(item,uid_,owner)
                    with patch.object(self.native,'create_item',create),patch.object(self.native,'verify_item',verify):
                        self.check_restored(*self.fails(client))
        # A clean failure consumes its preview but leaves the host usable.
        self.assertEqual(self.tool(client,'apply',preview=self.preview(client,FOUR))['state'],'COMPLETED')

    def test_maya_command_failures_and_lost_uuid(self):
        client = self.client()

        def second(n, real, args, kw):
            raise RuntimeError('MAYA')
        for command in ('polyPlane','setAttr'):
            with self.subTest(command=command):
                self.scene.faults = {command:second}
                self.check_restored(*self.fails(client))
        # The primitive exists but its UUID cannot be read. Undo must still remove it.
        self.scene.faults = {'ls':lambda n,real,args,kw: [] if kw.get('uuid') and args == ('Forge_B',) else NotImplemented}
        self.check_restored(*self.fails(client))

    def test_side_effects_on_other_objects_are_rejected(self):
        client = self.client()
        s = self.scene

        def poly(effect):
            def fault(n, real, args, kw):
                result = real(*args,**kw)
                effect(kw['name'])
                return result
            return fault
        effects = dict(
            moved_other=lambda n: s.one('P032_sphere').attrs.update(translateX=7.),
            extra_node=lambda n: s.add(n+'_extra','polyCube'),
            wrong_size=lambda n: s.one(n+'Shape').mesh['points'][0].__setitem__(0,-.6),
            wrong_group=lambda n: s.assign(s.one(n+'Shape'),'P032_SG'),
            stolen_member=lambda n: s.assign(s.one('P032_cubeShape'),'initialShadingGroup'),
            rotated=lambda n: s.one(n).attrs.update(rotateY=15.),
            hidden=lambda n: s.one(n).attrs.update(visibility=False))
        for name, effect in effects.items():
            with self.subTest(effect=name):
                s.faults = {'polyPlane':poly(effect)}
                self.check_restored(*self.fails(client,S03))

    def test_failure_before_the_first_write_keeps_the_users_undo(self):
        client = self.client()
        self.cmds.setAttr('|P032_sphere.translate',1,1,1)
        self.baseline()
        self.scene.faults = {'polyCube':lambda *a:(_ for _ in ()).throw(RuntimeError('MAYA'))}
        before, row = self.fails(client)
        self.assertEqual((row['state'],row['reason']),('FAILED','EDIT_REJECTED_ROLLED_BACK'))
        self.assertEqual(([u[0] for u in self.scene.undos],self.oracle()),(['setAttr'],before))

    def unknown(self, client, row):
        self.assertEqual((row['state'],row['reason'],row['preservation']),
                         ('UNKNOWN','WRITE_OUTCOME_UNCONFIRMED','UNCONFIRMED'))
        self.assertIsNone(row['result'])
        self.assertTrue(self.engine.held)
        self.assertEqual((self.native.owned,self.native.undo_names),({},[]))
        with self.assertRaisesRegex(Fault,'HOLD_EXECUTOR_HELD'):
            self.tool(client,'inspect',section='summary',offset=0,limit=1)
        self.assertEqual(self.tool(client,'status',request_id=row['request_id'])['state'],'UNKNOWN')

    def test_unproven_rollback_is_unknown_and_holds(self):
        def broken(n, real, args, kw):
            raise RuntimeError('UNDO_FAILED')

        def incomplete(n, real, args, kw):
            real()
            self.scene.add('leftover','transform')
            return None
        self.scene.faults['polyPlane'] = broken
        self.scene.faults['undo'] = incomplete
        client = self.client()
        _, row = self.fails(client,S03)
        self.unknown(client,row)

    def test_failing_undo_command_is_unknown(self):
        def broken(n, real, args, kw):
            raise RuntimeError('FAILED')
        self.scene.faults.update(polyPlane=broken,undo=broken)
        client = self.client()
        _, row = self.fails(client,S03)
        self.unknown(client,row)
        self.assertTrue(self.cmds.objExists('Forge_BenchCube'))

    def test_foreign_undo_on_top_is_never_undone(self):
        client = self.client()
        real = self.native.verify_item

        def verify(item, uid_, owner):
            self.cmds.setAttr('|P032_sphere.translate',5,5,5)
            return real(item,uid_,owner)
        with patch.object(self.native,'verify_item',verify):
            _, row = self.fails(client,S03)
        self.unknown(client,row)
        self.assertEqual(self.scene.undos[-1][0],'setAttr')
        self.assertNotIn('undo',self.scene.calls)

    def test_foreign_undo_without_a_scene_change_still_blocks_success(self):
        client = self.client()
        real = self.native.verify_item

        def verify(item, uid_, owner):
            self.cmds.setAttr('|P032_sphere.translate',0,0,0)  # same value, new entry on top of the queue
            return real(item,uid_,owner)
        with patch.object(self.native,'verify_item',verify):
            _, row = self.fails(client,S03)
        self.unknown(client,row)

    def test_error_claiming_restoration_is_unknown_even_if_the_scene_matches(self):
        # A rollback check that cannot finish is doubt, whatever a later snapshot shows.
        client = self.client()
        self.scene.faults['polyPlane'] = lambda *a:(_ for _ in ()).throw(RuntimeError('MAYA'))
        real, state = self.native.snapshot, dict(n=0)

        def snapshot():
            state['n'] += 1
            if state['n'] == 2:
                raise RuntimeError('SNAPSHOT')
            return real()
        with patch.object(self.native,'snapshot',snapshot):
            before, row = self.fails(client,S03)
        self.assertEqual(self.oracle(),before)
        self.unknown(client,row)

    def test_incomplete_native_receipt_is_never_completed(self):
        client = self.client()
        real = self.native.apply

        def partial(args, rid, owner):
            result = real(args,rid,owner)
            return dict(result,objects=result['objects'][:1])
        with patch.object(self.native,'apply',partial):
            _, row = self.fails(client,S03)
        self.assertEqual((row['state'],self.engine.held),('UNKNOWN',True))


class Delta(Rig):
    """Each protected snapshot section is checked on its own, so one weak comparison cannot hide behind another."""
    def test_single_deviation_is_rejected(self):
        before = self.oracle()
        captured = {}
        client = self.client()
        with patch('maya_toolkit.code_mode.v1.b1.native.check_delta',
                   lambda *a:(captured.update(args=copy.deepcopy(a)),check_delta(*a))):
            self.assertEqual(self.tool(client,'apply',preview=self.preview(client))['state'],'COMPLETED')
        old, after, items, group = captured['args']
        self.assertEqual(old,before)
        check_delta(old,after,items,group)
        shape = '|Forge_BenchCube|Forge_BenchCubeShape'
        changes = [
            lambda a: a['references']['qaRefRN'].update(edits=['x']), lambda a: a['selection'].append('|P032_sphere'),
            lambda a: a['units'].__setitem__(0,'m'), lambda a: a.update(time=6.), lambda a: a.update(modified=False),
            lambda a: a.update(extra=1), lambda a: a['animation'].update(c={}),
            lambda a: a['nodes'].append(('|x','transform',[uid()])), lambda a: a['nodes'].pop(0),
            lambda a: a['nodes'].append(a['nodes'][-1]),
            lambda a: a['meshes']['|P032_cube|P032_cubeShape']['uv'].clear(),
            lambda a: a['meshes'][shape]['points'].pop(), lambda a: a['meshes'][shape]['topology'][1].reverse(),
            lambda a: a['attributes']['|P032_cube'].update(rotateX=[1.,False]),
            lambda a: a['attributes']['|Forge_BenchCube'].update(translateX=[2.,True]),
            lambda a: a['attributes'].pop('P032_texture'),
            lambda a: a['connections'][shape].append('polyCube1.output'),
            lambda a: a['connections']['|Forge_BenchCube'].append('layer1.drawInfo'),
            lambda a: a['connections']['P032_SG'].pop(), lambda a: a['connections'][group].append('x.message'),
            lambda a: a['set_members'][group].pop(0), lambda a: a['set_members']['P032_SG'].append('Forge_BenchCubeShape'),
        ]
        for i, change in enumerate(changes):
            with self.subTest(i=i):
                bad = copy.deepcopy(after)
                change(bad)
                if bad['meshes'][shape]['topology'][1] == after['meshes'][shape]['topology'][1][::-1]:
                    check_delta(old,bad,items,group)   # same surface listed in another order is not a deviation
                    continue
                with self.assertRaises(Denied):
                    check_delta(old,bad,items,group)


class Host(Rig):
    def host(self, mode='v1-session'):
        from maya_toolkit.code_mode.v1.b1.ui import HostB1
        host = object.__new__(HostB1)
        host.out, host.events = self.root, self.root/'events.jsonl'
        host.cfg = dict(v1_mode=mode,release=str(ROOT))
        host.scene_file, host.reader_bridge = self.root/'fixture-main.ma', MayaBridge(self.root)
        host.oracle, host.baseline, host.cached_context = self.oracle, self.baseline, lambda:self.cached
        host.journal, host.file_pins, host.checks, host.phase = self.journal, {}, {}, 'WIRE'
        host.bridge = Mock(__file__=str(ROOT/'bridge-copy/mesh_scout_maya.py'))
        return host

    def test_only_a_manual_session_can_be_b1(self):
        for mode in ('v1','v1-crash'):
            with self.assertRaisesRegex(Denied,'MANUAL_SESSION_REQUIRED'):
                self.host(mode).make_engine({})

    def test_owner_grants_and_authority_swap(self):
        host = self.host()
        host.engine = host.make_engine({})
        self.assertIsInstance(host.engine,ExecutorB1)
        (self.root/'request.json').write_text(json.dumps(dict(v1_mode='v1-session')))
        profile = self.root/'profile/forge-v1'
        profile.mkdir(parents=True)
        (profile/'active.json').write_text('{}')
        lifecycle = Mock()
        lifecycle.__enter__ = Mock(return_value=profile)
        lifecycle.__exit__ = Mock()
        service = SimpleNamespace(server=SimpleNamespace(server_port=20001,server_address=('127.0.0.1',20001)))
        with self.assertRaisesRegex(Denied,'LIVE_ASSEMBLY_SESSION_REQUIRED'):
            owner_commands.submit(self.root,'grant-assembly')
        base = 'maya_toolkit.code_mode.v1.ui.'
        with patch(base+'exclusive',return_value=lifecycle),patch(base+'verify',return_value=ROOT), \
                patch(base+'start_owned',return_value=(service,'o','t')) as started, \
                patch(base+'ClientDirectory',return_value=self.directory):
            host.configure_host(None,None)
        routes = started.call_args.args[1]
        self.assertIsInstance(routes.api,ControlB1)
        self.assertIs(routes.api.auth,host.authority)
        self.assertFalse(host.authority.grants)
        worker = threading.Thread(target=host.operator_loop,daemon=True)
        worker.start()
        for action, expected in (('grant-inspect',{'scene.inspect'}),('grant-model',set(OPERATIONS)),
                                 ('grant-assembly',set(CAPABILITIES))):
            self.assertEqual(owner_commands.submit(self.root,action)['state'],'DONE')
            grant, = host.authority.grants.values()
            self.assertEqual(set(grant.operations),expected)
            self.assertEqual(owner_commands.submit(self.root,'grant-assembly')['state'],'ACTIVE_GRANT')
            self.assertEqual(owner_commands.submit(self.root,'revoke')['state'],'DONE')
            self.assertFalse(host.authority.grants)
            self.assertFalse((self.root/'codex-grant.private').exists())
        self.assertEqual(owner_commands.submit(self.root,'stop')['state'],'DONE')
        worker.join(5)
        self.assertFalse(worker.is_alive())
        with self.assertRaises(Denied):
            owner_commands.submit(self.root,'exec')

    def test_owner_waits_for_a_half_written_acknowledgement(self):
        (self.root/owner_commands.MARKER).write_text(json.dumps(dict(edition=EDITION)))

        def slow_host():
            while not (command := owner_commands.consume(self.root)):
                time.sleep(.01)
            ack = self.root/('owner-'+command[1]+'.json')
            ack.write_bytes(b'{"id":')
            time.sleep(.2)
            ack.write_text(json.dumps(dict(id=command[1],state='DONE')))
        worker = threading.Thread(target=slow_host)
        worker.start()
        self.assertEqual(owner_commands.submit(self.root,'stop')['state'],'DONE')
        worker.join()

    def test_host_witness_wrappers_keep_the_assembly_path(self):
        host = self.host()
        host.engine = host.make_engine({})
        host.dispatch_witness = Mock()
        self.engine = host.engine
        self.native = host.native_fixture
        self.authority = AuthorityB1(self.engine,lambda:self.cached,CAPABILITIES,directory=self.directory)
        self.engine.authorize_dispatch = self.authority.dispatch_allowed
        self.api = ControlB1(self.authority)
        client = self.client()
        row = self.tool(client,'apply',preview=self.preview(client))
        self.assertEqual(row['state'],'COMPLETED',row['reason'])
        self.assertEqual([c.args[0] for c in host.dispatch_witness.call_args_list],['model.preview','model.apply'])


if __name__ == '__main__':
    unittest.main()
