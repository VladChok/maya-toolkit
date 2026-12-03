"""Independent contract, queue, recovery, MCP and isolated installer checks."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
import uuid
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from maya_toolkit.code_mode.p031.reconciliation import Baseline, Principal
from maya_toolkit.code_mode.p031.registry import Denied
from maya_toolkit.code_mode.p036.identity import ClientDirectory
from maya_toolkit.code_mode.p037.journal import RecoverableJournal
from maya_toolkit.code_mode.v1 import install
from maya_toolkit.code_mode.v1.contract import API, OPERATIONS, Registry
from maya_toolkit.code_mode.v1.host import ControlAPI, FixtureAuthority, FixtureExecutor
from maya_toolkit.code_mode.v1.mcp import call
from maya_toolkit.code_mode.v1.client import SessionClient


def uid():
    return str(uuid.uuid4())


class FakeNative:
    def __init__(self):
        self.baseline = Baseline(uid(),uid(),1,uid(),'a'*64)
        self.calls = []
        self.fail = False

    def read(self,operation,args,owner):
        return dict(dry_run=True,edit=args)

    def apply(self,edit,rid,owner):
        before = self.baseline
        self.calls.append(rid)
        self.baseline = Baseline(before.session_id,before.scene_id,2,before.bridge_generation,'b'*64)
        if self.fail:
            raise Denied('ROLLBACK_UNCONFIRMED')
        return dict(verified=True,before=before.fingerprint,after=self.baseline.fingerprint)


class HostContract(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/'audit'
        self.native = FakeNative()
        self.journal = RecoverableJournal(self.path)
        self.addCleanup(self.journal.close)
        self.engine = FixtureExecutor(self.journal,lambda:self.native.baseline,self.native)
        self.who = Principal(self.native.baseline.session_id,uid())
        self.edit = dict(kind='primitive.create',name='Forge_Block',shape='cube')

    def req(self, op, args, principal=None):
        return dict(self.native.baseline.wire(),client_id=(principal or self.who).client_id,
                    request_id=uid(),registry_version=API,operation=op,arguments=args,timeout_seconds=10)

    def preview(self):
        req = self.req('model.preview',self.edit)
        self.engine.submit(req,self.who)
        self.assertEqual(self.engine.run_next()['state'],'COMPLETED')
        return req['request_id']

    def test_read_detects_change_in_unlocked_camera_transform(self):
        from maya_toolkit.code_mode.p031.reconciliation import digest
        camera={'attributes':{'|persp':{'translateX':[28.0,False]}}}
        binding=self.native.baseline.wire()
        def capture():
            return Baseline(**dict(binding,fingerprint=digest(camera)))
        self.native.baseline=capture()
        self.engine.baseline=capture
        def read(operation,args,owner):
            camera['attributes']['|persp']['translateX'][0]=19.447914053225375
            return {'polygons':108}
        self.native.read=read
        req=self.req('scene.inspect',dict(section='summary',offset=0,limit=1))
        self.engine.submit(req,self.who)
        receipt=self.engine.run_next()
        self.assertEqual((receipt['state'],receipt['reason'],receipt['preservation']),
                         ('FAILED','PRESERVATION_OR_BASELINE_CHANGED','FAILED'))

    def test_late_camera_drift_holds_even_after_read_completed(self):
        from maya_toolkit.code_mode.p033.ui import WireHost
        req=self.req('scene.inspect',dict(section='summary',offset=0,limit=1))
        self.engine.submit(req,self.who)
        self.assertEqual(self.engine.run_next()['preservation'],'PASS')
        baseline={'attributes':{'|persp|perspShape':{'centerOfInterest':[44.82186966202994,False]}},
                  'modified':True}
        final={'attributes':{'|persp|perspShape':{'centerOfInterest':[31.131852460429563,False]}},
               'modified':True}
        missing=str(self.path.parent/'absent.ma')
        monitor=Mock(phase='WIRE',last_context_refresh=float('inf'),worker_error=None,checks={},
                     initial=baseline,result={},file_pins={missing:'initial hash'})
        monitor.worker.is_alive.return_value=False
        monitor.oracle.return_value=final
        WireHost.poll(monitor)
        monitor.save.assert_any_call('preservation-after.json',final)
        monitor.save.assert_any_call('final-file-pins.json',{missing:{'error':'FileNotFoundError'}})
        self.assertEqual(monitor.result['error'],'PRESERVATION_FAILED')
        monitor.quit_host.assert_called_once_with(2)

    def test_read_witness_archives_existing_snapshots_by_request(self):
        from maya_toolkit.code_mode.v1.ui import FixtureHost, WireHost
        from types import SimpleNamespace
        rid=uid()
        host=object.__new__(FixtureHost)
        host.out=self.path.parent
        host.events=host.out/'events.jsonl'
        host.engine=SimpleNamespace(active=rid)
        host.previous_oracle={'attributes':{'|persp':{'translateX':[28,False]}}}
        host.dispatch_witness=Mock()
        host.before_native=Mock(return_value={'polygons':108})
        self.assertEqual(host.read_witness('scene.inspect',{},None),{'polygons':108})
        before=json.loads((host.out/('inspect-'+rid+'-before.json')).read_bytes())
        self.assertEqual(before,host.previous_oracle)
        def capture(_host):
            _host.previous_oracle={'attributes':{'|persp':{'translateX':[19.44,False]}}}
            return 'post-read binding'
        with patch.object(WireHost,'baseline',capture):
            self.assertEqual(host.baseline(),'post-read binding')
        after=json.loads((host.out/('inspect-'+rid+'-after.json')).read_bytes())
        self.assertNotEqual(before,after)
        self.assertEqual(after,host.previous_oracle)
        self.assertIsNone(host.pending_read_snapshot)

    def test_launcher_hold_stops_fixture_and_revokes_dispatch_admission(self):
        from maya_toolkit.code_mode.v1.ui import FixtureHost
        host=object.__new__(FixtureHost)
        host.out=self.path.parent
        host.authority=Mock()
        host.authority.dispatch_allowed.return_value=True
        self.assertTrue(host.dispatch_allowed({'operation':'scene.inspect'}))
        (host.out/'launcher-hold.json').write_text('{}')
        self.assertFalse(host.dispatch_allowed({'operation':'scene.inspect'}))
        self.assertEqual(host.authority.dispatch_allowed.call_count,1)
        host.monitor,host.quit_host=Mock(),Mock()
        host.result={}
        host.poll()
        host.quit_host.assert_called_once_with(2)
        self.assertEqual(json.loads((host.out/'ui-result.json').read_bytes())['status'],'HOLD')

    def test_opt_in_guard_consumes_only_a_wheel_on_the_maya_gl_widget(self):
        from maya_toolkit.code_mode.p032b import viewport
        viewport.install(Mock(cfg={}))
        event,widget=Mock(),Mock()
        event.type.return_value='Wheel'
        widget.inherits.return_value=True
        self.assertTrue(viewport.consume(widget,event,'Wheel'))
        widget.inherits.assert_called_once_with('QmayaGLWidget')
        event.type.return_value='Resize'
        self.assertFalse(viewport.consume(widget,event,'Wheel'))
        event.type.return_value='Wheel'
        widget.inherits.return_value=False
        self.assertFalse(viewport.consume(widget,event,'Wheel'))
        event.accept.assert_called_once_with()

    def test_preview_once_replay_returns_original_effect(self):
        preview = self.preview()
        req = self.req('model.apply',dict(preview=preview))
        self.engine.submit(req,self.who)
        done = self.engine.run_next()
        self.assertEqual(done['preservation'],'SCOPED_DELTA')
        self.assertEqual(self.engine.submit(req,self.who),done)
        self.assertEqual(self.native.calls,[req['request_id']])
        other = dict(req,request_id=uid())
        with self.assertRaisesRegex(Denied,'ALREADY_USED'):
            self.engine.submit(other,self.who)

    def test_other_principal_and_stale_scene(self):
        preview = self.preview()
        other = Principal(self.who.session_id,uid())
        with self.assertRaisesRegex(Denied,'OWNER_MISMATCH'):
            self.engine.submit(self.req('model.apply',dict(preview=preview),other),other)
        self.native.baseline = Baseline(self.who.session_id,uid(),1,uid(),'c'*64)
        with self.assertRaisesRegex(Denied,'PREVIEW_BASELINE_CHANGED'):
            self.engine.submit(self.req('model.apply',dict(preview=preview)),self.who)

    def test_recovery_never_requeues_durable_commit(self):
        req = self.req('model.apply',dict(preview=self.preview()))
        self.engine.submit(req,self.who)
        self.journal.close()
        journal = RecoverableJournal(self.path)
        self.addCleanup(journal.close)
        engine = FixtureExecutor(journal,lambda:self.native.baseline,self.native)
        self.assertEqual(engine.status(req['request_id'],self.who)['state'],'UNKNOWN')
        with self.assertRaisesRegex(Denied,'EXECUTOR_HELD'):
            engine.submit(req,self.who)
        self.assertIsNone(engine.run_next())
        self.assertFalse(self.native.calls)

    def test_unverified_delta_holds_all_following_work(self):
        req = self.req('model.apply',dict(preview=self.preview()))
        self.engine.submit(req,self.who)
        self.native.fail = True
        self.assertEqual(self.engine.run_next()['state'],'UNKNOWN')
        self.assertTrue(self.engine.held)

    def test_queued_cancellation_consumes_preview(self):
        p = self.preview()
        req = self.req('model.apply',dict(preview=p))
        self.engine.submit(req,self.who)
        self.assertEqual(self.engine.cancel(req['request_id'],self.who)['state'],'CANCELLED')
        self.assertIsNone(self.engine.run_next())
        with self.assertRaisesRegex(Denied,'ALREADY_USED'):
            self.engine.submit(self.req('model.apply',dict(preview=p)),self.who)

    def test_running_timeout_only_original_invocation_can_complete(self):
        req = self.req('model.apply',dict(preview=self.preview()))
        apply = self.native.apply
        def observe_timeout(edit,rid,owner):
            self.assertEqual(self.engine.timeout(rid,self.who)['state'],'UNKNOWN')
            with self.assertRaisesRegex(Denied,'EXECUTOR_HELD'):
                self.engine.submit(req,self.who)
            return apply(edit,rid,owner)
        self.native.apply = observe_timeout
        self.engine.submit(req,self.who)
        self.assertEqual(self.engine.run_next()['state'],'COMPLETED')
        self.assertEqual(self.native.calls,[req['request_id']])
        self.assertTrue(self.engine.held)

    def test_duplicate_payload_changed_and_changed_epoch_before_dispatch(self):
        req = self.req('model.preview',self.edit)
        self.engine.submit(req,self.who)
        with self.assertRaisesRegex(Denied,'DIFFERENT_PAYLOAD'):
            self.engine.submit(dict(req,arguments=dict(self.edit,shape='plane')),self.who)
        self.native.baseline = Baseline(self.who.session_id,uid(),2,uid(),'b'*64)
        self.assertEqual(self.engine.run_next()['reason'],'BASELINE_CHANGED_BEFORE_DISPATCH')
        self.assertEqual(self.native.calls,[])

    def test_offline_recovery_revokes_unused_enrollment_and_preserves_unknown(self):
        from maya_toolkit.code_mode.v1.recovery import inspect_offline
        folder = self.path.parent
        install.initialize(folder/'profile')
        req = self.req('model.apply',dict(preview=self.preview()))
        self.engine.submit(req,self.who)
        self.journal.close()
        for suffix in ('','.lease'):
            Path(str(self.path)+suffix).rename(folder/('request-audit.jsonl'+suffix))
        directory = ClientDirectory(folder)
        key,secret = directory.enroll()
        directory.close()
        self.assertEqual(inspect_offline(folder)['unknown'],[req['request_id']])
        self.assertIsNone(inspect_offline(folder)['recovered_owner'])
        directory = ClientDirectory(folder)
        self.addCleanup(directory.close)
        with self.assertRaisesRegex(Denied,'CLIENT_AUTH'):
            directory.authenticate(key,secret)

    def test_host_only_enrollment_and_disconnect_with_queued_commit(self):
        directory = ClientDirectory(self.path.parent)
        self.addCleanup(directory.close)
        auth = FixtureAuthority(self.engine,lambda:self.native.baseline,OPERATIONS,directory=directory)
        self.engine.authorize_dispatch = auth.dispatch_allowed
        key,proof = directory.enroll()
        ticket,self.who = auth.issue(key,OPERATIONS,credential=proof)
        wire = ControlAPI(auth)
        def rpc(name,body):
            return wire.handle(name,dict(ticket=ticket,body=body))
        p = self.preview()
        req = self.req('model.apply',dict(preview=p))
        self.assertEqual(rpc('submit',req)['state'],'QUEUED')
        self.assertTrue(rpc('disconnect',{})['disconnected'])
        self.assertEqual(self.engine.run_next()['reason'],'GRANT_NO_LONGER_VALID')
        with self.assertRaisesRegex(Denied,'HOLD_AUTH'):
            rpc('context',{})
        with self.assertRaisesRegex(Denied,'CLIENT_AUTH'):
            directory.authenticate(key,proof)

    def test_contract_limits(self):
        registry = Registry()
        for edit in [dict(kind='exec',code='x'),dict(self.edit,name='|workingScene'),
                     dict(kind='transform.set',object=uid(),xyz=[0,0,True]),
                     dict(kind='uv.translate',object=uid(),duv=[float('nan'),2]),
                     dict(kind='material.assign',object=uid(),group='unscoped'),
                     dict(self.edit,file='source')]:
            with self.subTest(edit=edit),self.assertRaises(Denied):
                registry.validate('model.preview',edit,API)
        with self.assertRaises(Denied):
            registry.validate('scene.inspect',dict(section='uv',offset=1,limit=4096),API)
        with self.assertRaises(Denied):
            call(None,'forge_grant',{})

    def test_disconnected_client_reopens_local_intent_only_for_status(self):
        from maya_toolkit.code_mode.core import Fault
        class Local(SessionClient):
            def __init__(client):
                client.ledger = self.path.parent
                client.registry = Registry()
                client.principal = self.who
                client.count = 0
            def context(client):
                return self.native.baseline
            def receipt(client,route,request):
                if route=='submit':
                    client.count+=1
                    raise Fault('RPC_TRANSPORT_UNCONFIRMED')
                raise Fault('HOLD_REQUEST_NOT_FOUND_NO_REPLAY_AUTHORITY')
        req_id=uid()
        client=Local()
        self.assertEqual(client.action('model.preview',self.edit,req_id)['state'],'UNKNOWN')
        reconnected=Local()
        self.assertEqual(reconnected.action('model.preview',self.edit,req_id)['state'],'UNKNOWN')
        self.assertEqual((client.count,reconnected.count),(1,0))
        with self.assertRaisesRegex(Denied,'COLLISION'):
            reconnected.action('model.preview',dict(self.edit,shape='plane'),req_id)


class Installer(unittest.TestCase):
    def test_fresh_profile_exclusive_owner_and_manifest_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp)/'profile'
            root = install.initialize(profile)
            with self.assertRaises(Denied):
                install.initialize(profile)
            with install.exclusive(profile):
                with self.assertRaisesRegex(Denied,'QUEUE_OWNER_PRESENT'),install.exclusive(profile):
                    pass
            empty = json.loads((root/'active.json').read_bytes())
            release = root/'releases'/install.VERSION
            release.mkdir()
            (release/'payload').write_bytes(b'fixture')
            install.save_new(release/'manifest.json',dict(version=install.VERSION,files=install.file_map(release)))
            candidate = dict(version=install.VERSION,manifest=install.file_sha(release/'manifest.json'))
            change=install.switch(root,empty,candidate)
            self.assertEqual(install.rollback(profile,change['history'])['active'],empty)
            self.assertEqual((release/'payload').read_bytes(),b'fixture')
            (release/'payload').write_bytes(b'drift')
            with self.assertRaisesRegex(Denied,'PAYLOAD_DRIFT'):
                install.switch(root,empty,candidate)
