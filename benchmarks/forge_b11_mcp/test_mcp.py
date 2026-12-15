"""Offline adapter checks. Each case starts the real server.py as a child process, speaks MCP over its pipes and lets it
reach the real B1.1 executor through loopback HTTP. The HTTP side is the pinned P04 server with the reviewed patches when
the installed source is present, otherwise a small stand-in. Maya is the B1.1 imitation: this proves no native behavior.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent/'forge_b11')]
import test_b11 as b11
from forge_b11 import EDITION, native_check, transaction
from forge_b11.client import SessionB11
from forge_b11_mcp import ADAPTER, MARKER, host, native_smoke, pins, server
from maya_toolkit.code_mode.core import Fault
from maya_toolkit.code_mode.p031.reconciliation import canonical, digest
from maya_toolkit.code_mode.p031.registry import Denied
from maya_toolkit.code_mode.p033 import service as p04
from maya_toolkit.code_mode.p036 import stage
from maya_toolkit.code_mode.v1 import install
from maya_toolkit.code_mode.v1.b1.contract import CAPABILITIES
from maya_toolkit.code_mode.v1.b1.host import ControlB1
from maya_toolkit.code_mode.v1.contract import API, OPERATIONS

S03, FOUR, uid = b11.b1.S03, b11.b1.FOUR, b11.b1.uid
CODE_MODE = b11.ROOT/'scripts/maya_toolkit/code_mode'
CUBE = dict(kind='primitive.create', shape='cube', name='Forge_Old')
wire = None


class Routes:
    """`lose` drops the reply after the host handled the request, `drop` cuts the connection before it."""
    api_version = API

    def __init__(self):
        self.api, self.lose, self.drop, self.log = None, [], [], []

    def handle(self, name, envelope):
        self.log.append(name)
        if name in self.drop:
            self.drop.remove(name)
            raise SystemExit  # ends this connection thread: the client sees a closed socket
        reply = self.api.handle(name, envelope)
        if self.lose[:1] == [name]:  # in order, so reads before the submit stay intact
            self.lose.pop(0)
            raise SystemExit
        return reply


def stand_in(routes):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            raw = self.rfile.read(int(self.headers['Content-Length']))
            try:
                if self.headers['Authorization'] != 'Bearer token' or not self.path.startswith('/v1/forge/fixture/'):
                    raise Denied('HOLD_AUTH')
                code, value = 200, routes.handle(self.path.rsplit('/',1)[1], json.loads(raw))
            except Exception as error:
                code, value = 409, dict(status='HOLD', reason=str(error))
            raw = canonical(value)
            self.send_response(code)
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
    httpd = ThreadingHTTPServer(('127.0.0.1',0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    def close():
        httpd.shutdown()
        httpd.server_close()
    return SimpleNamespace(port=httpd.server_port, origin='o', token='token', kind='stand-in', close=close)


def pinned_p04(routes, folder):
    """A patched temporary copy, built with the same pins and patches as the disposable installer."""
    source = Path(os.environ['LOCALAPPDATA'])/'MeshScout/forge-p04/p04'
    if not all((source/n).is_file() and pins.sha(source/n) == pin for n, pin in p04.P04_PINS.items()):
        return None
    copy = folder/'p04-copy'
    copy.mkdir()
    for name in p04.P04_PINS:
        shutil.copyfile(source/name, copy/name)
    for version, flags in (('p036',[]), ('v1',['--recount'])):
        subprocess.run(['git','-c','core.autocrlf=false','apply',*flags,'--whitespace=nowarn',
                        str(CODE_MODE/version/'patches/server.py.patch')], cwd=copy, check=True, capture_output=True)
        pins.require(pins.sha(copy/'server.py') == (stage.PINS['server.py'][1] if version == 'p036'
                                                   else install.PINS['server.py']), 'p04')
    quiet = SimpleNamespace(before_bind=lambda s:None, bound=lambda s:None)
    service, origin, token = p04.start_owned(copy, routes, registered=True, control=True, bind_observer=quiet)
    return SimpleNamespace(port=service.server.server_port, origin=origin, token=token, kind='pinned P04',
                           close=service.close)


def setUpModule():
    global wire
    folder = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(folder.cleanup)
    routes = Routes()
    wire = pinned_p04(routes, Path(folder.name).resolve()) or stand_in(routes)
    wire.routes = routes
    unittest.addModuleCleanup(wire.close)
    print('HTTP side: '+wire.kind, file=sys.stderr)


class Mcp:
    """One real adapter process."""
    def __init__(self, rig, script=HERE/'server.py'):
        self.rig, self.count, self.lines = rig, 0, queue.Queue()
        self.proc = subprocess.Popen([sys.executable,'-I','-B',str(script),str(rig.root),'serve'], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        reader = threading.Thread(target=lambda:[self.lines.put(line) for line in self.proc.stdout], daemon=True)
        reader.start()

    def close(self):
        self.proc.stdin.close()
        self.proc.wait(10)
        self.proc.stdout.close()
        self.proc.stderr.close()

    def rpc(self, method, params=None):
        self.count += 1
        self.proc.stdin.write(canonical(dict(jsonrpc='2.0', id=self.count, method=method, params=params or {}))+b'\n')
        self.proc.stdin.flush()
        end = time.monotonic()+30
        while True:
            try:
                reply = json.loads(self.lines.get(timeout=.01))
                break
            except queue.Empty:
                if self.proc.poll() is not None or time.monotonic() > end:
                    raise AssertionError('ADAPTER_GONE') from None
                if self.rig.engine.queue and not self.rig.paused:
                    self.rig.engine.run_next()  # the main thread is the Maya thread
        assert reply['id'] == self.count
        return reply

    def tool(self, name, **args):
        if name in ('preview','apply'):
            args.setdefault('request_id', uid())
        result = self.rpc('tools/call', dict(name='forge_'+name, arguments=args))['result']
        value = json.loads(result['content'][0]['text'])
        return value['error'] if result['isError'] else value


class Rig(b11.Rig):
    def setUp(self):
        super().setUp()
        for name in ('undo','redo'):  # host.guard replaces these, restore them afterwards
            self.addCleanup(setattr, transaction.Assembly, name, getattr(transaction.Assembly, name))
        self.addCleanup(setattr, transaction, 'run', transaction.run)
        self.ownership = host.guard(self.engine)
        wire.routes.api, wire.routes.lose, wire.routes.drop, wire.routes.log = self.api, [], [], []
        self.mark()

    def baseline(self):
        # As in the real host: only the Maya thread reads the scene, HTTP threads see the cached context.
        return super().baseline() if threading.current_thread() is threading.main_thread() else self.cached

    def mark(self, **changes):
        (self.root/MARKER).write_bytes(canonical(dict(dict(adapter=ADAPTER, edition=EDITION, bundle=host.BUNDLE),
                                                      **changes)))

    def grant(self, capabilities=CAPABILITIES):
        key, proof = self.directory.enroll()
        ticket, who = self.authority.issue(key, capabilities, ttl=600, credential=proof)
        context = self.cached.wire()
        (self.root/'codex-grant.private').write_bytes(canonical(dict(origin=wire.origin, token=wire.token, ticket=ticket,
            port=wire.port, pid=1, principal=vars(who), binding={k:context[k] for k in self.ids})))
        (self.root/'GO.json').write_text('{"child_pid":1}')
        (self.root/'p04-port.json').write_text(json.dumps(dict(pid=1, port=wire.port)))
        return self.root/'client-intents'/who.client_id

    def start(self, **kw):
        mcp = Mcp(self, **kw)
        self.addCleanup(mcp.close)
        return mcp

    def connect(self, capabilities=CAPABILITIES):
        self.ledger = self.grant(capabilities)
        return self.start()

    def ready(self, mcp, edit=S03):
        row = mcp.tool('preview', edit=edit)
        self.assertEqual(row['state'], 'COMPLETED', row)
        return row['request_id']

    def writes(self):
        return self.scene.calls.count('forgeB11Assembly')


class Transport(Rig):
    def test_catalog_and_version(self):
        mcp = self.connect()
        self.assertIn('result', mcp.rpc('initialize'))
        tools = {t['name']:t for t in mcp.rpc('tools/list')['result']['tools']}
        self.assertEqual(tools, server.DEFINITIONS)
        self.assertEqual(set(tools), {'forge_health','forge_preview','forge_apply','forge_status'})
        self.assertEqual(tools['forge_preview']['inputSchema']['properties']['edit']['properties']['kind'],
                         {'const':'assembly.create'})
        health = mcp.tool('health')
        self.assertEqual((health['registry_version'],health['held']), (EDITION,False))

    def test_clean_scene_one_write_repeats_undo_redo(self):
        self.assertFalse(self.scene.modified)
        mcp = self.connect()
        preview, rid = self.ready(mcp), uid()
        row = mcp.tool('apply', preview=preview, request_id=rid)
        self.assertEqual((row['state'],row['preservation'],row['scene_current']), ('COMPLETED','SCOPED_DELTA',True))
        self.assertTrue(self.scene.modified)
        self.assertEqual(mcp.tool('apply', preview=preview, request_id=rid), row)
        self.assertEqual(mcp.tool('status', request_id=rid), row)
        self.assertEqual(mcp.tool('apply', preview=preview), 'PREVIEW_ALREADY_USED')
        self.assertEqual(mcp.tool('apply', preview=uid(), request_id=rid), 'REQUEST_ID_COLLISION')
        self.assertEqual(mcp.tool('preview', edit=S03)['reason'], 'NAME_IN_USE')
        self.assertEqual((self.writes(),len(self.scene.undos)), (1,1))
        for command, current in (('undo',False),('redo',True),('undo',False)):
            getattr(self.cmds, command)()
            self.baseline()
            again = mcp.tool('status', request_id=rid)
            self.assertEqual((again['result'],again['scene_current']), (row['result'],current))
        self.assertEqual(mcp.tool('apply', preview=preview), 'PREVIEW_ALREADY_USED')
        self.assertEqual(self.writes(), 1)

    def test_rejected_write_keeps_a_clean_scene_and_both_queues(self):
        self.user_history()
        self.scene.modified = False
        self.baseline()
        mcp = self.connect()
        preview = self.ready(mcp)
        before, queues = self.oracle(), self.queues()
        self.scene.api_faults['createMesh'] = 1
        rid = uid()
        row = mcp.tool('apply', preview=preview, request_id=rid)
        self.scene.api_faults.clear()
        self.assertEqual((row['state'],row['reason'],row['preservation']), b11.scenario.ROLLED_BACK)
        self.assertEqual((self.oracle(),self.queues()), (before,queues))
        self.assertFalse(self.scene.modified)
        self.assertEqual(mcp.tool('apply', preview=preview, request_id=rid), row)
        self.assertEqual(mcp.tool('apply', preview=preview), 'PREVIEW_ALREADY_USED')
        self.assertEqual(mcp.tool('apply', preview=self.ready(mcp))['state'], 'COMPLETED')
        self.assertEqual(self.writes(), 2)

    def test_lost_reply_blocks_new_work_until_status_resolves_it(self):
        mcp = self.connect()
        preview, rid = self.ready(mcp), uid()
        wire.routes.lose = ['submit','status','status']
        row = mcp.tool('apply', preview=preview, request_id=rid)
        self.assertEqual((row['state'],row['next']), ('UNKNOWN',server.STATUS))
        self.assertEqual(mcp.tool('preview', edit=FOUR), 'HOLD_UNRESOLVED_APPLY')
        row = mcp.tool('status', request_id=rid)
        self.assertEqual((row['state'],self.writes()), ('COMPLETED',1))
        self.assertEqual(mcp.tool('apply', preview=preview, request_id=rid), row)
        self.ready(mcp, FOUR)
        self.assertEqual((self.writes(),wire.routes.log.count('submit')), (1,3))

    def test_request_that_never_arrived_stays_unknown_across_a_restart(self):
        mcp = self.connect()
        preview, rid = self.ready(mcp), uid()
        wire.routes.drop = ['submit']
        for client in (mcp, self.start()):
            row = client.tool('apply', preview=preview, request_id=rid)
            self.assertEqual((row['state'],row['next']), ('UNKNOWN',server.STATUS))
            self.assertEqual(client.tool('preview', edit=S03), 'HOLD_UNRESOLVED_APPLY')
        self.assertEqual((self.writes(),wire.routes.log.count('submit')), (0,2))


class Admission(Rig):
    def test_generic_operations_are_closed_in_the_adapter(self):
        mcp = self.connect()
        wire.routes.log.clear()
        self.assertEqual(mcp.tool('preview', edit=CUBE), 'ASSEMBLY_ONLY')
        for name in ('inspect','validate','plan','details','cancel','disconnect'):
            self.assertEqual(mcp.tool(name), 'CAPABILITY')
        self.assertEqual(wire.routes.log, [])

    def test_foreign_preview_and_copied_records(self):
        first = self.connect()
        preview, ledger = self.ready(first), self.ledger
        second = self.connect()
        self.assertEqual(second.tool('apply', preview=preview), 'NO_LOCAL_INTENT')
        self.assertEqual(second.tool('status', request_id=preview), 'NO_LOCAL_INTENT')
        record = json.loads((ledger/preview).read_bytes())
        # The unwrapped reviewed client cannot cross the host boundary either.
        with self.assertRaisesRegex(Fault, 'HOLD_REQUEST_OWNER_MISMATCH'):
            SessionB11(self.root).action('model.apply', dict(preview=preview), uid())
        for path in self.ledger.iterdir():
            path.unlink()
        for client_id, reason in ((record['client_id'],'INTENT_BINDING'),
                                  (self.ledger.name,'HOLD_REQUEST_OWNER_MISMATCH')):
            (self.ledger/preview).write_bytes(canonical(dict(record, client_id=client_id)))
            self.assertEqual(second.tool('apply', preview=preview), reason)
        self.assertEqual((self.writes(),self.scene.undos), (0,[]))

    def test_edited_record_does_not_match_the_host_receipt(self):
        mcp = self.connect()
        path = self.ledger/self.ready(mcp)
        path.write_bytes(canonical(dict(json.loads(path.read_bytes()), arguments=FOUR)))
        self.assertEqual(mcp.tool('apply', preview=path.name), 'RPC_RECEIPT_BINDING')

    def test_unfinished_or_failed_preview(self):
        mcp = self.connect()
        self.scene.undo_limit = 0
        failed = mcp.tool('preview', edit=S03)
        self.assertEqual((failed['state'],failed['reason']), ('FAILED','UNDO_QUEUE_FULL'))
        self.assertEqual(mcp.tool('apply', preview=failed['request_id']), 'COMPLETED_PREVIEW_REQUIRED')
        self.assertEqual(self.writes(), 0)

    def test_inherited_client_is_refused_by_host_and_adapter(self):
        mcp = self.connect()
        inherited = SessionB11(self.root)
        for op, args in (('model.preview',CUBE), ('scene.inspect',dict(section='summary',offset=0,limit=1))):
            with self.assertRaisesRegex(Fault, 'HOLD_ASSEMBLY_ONLY'):
                inherited.action(op, args, uid())
        self.assertEqual(mcp.tool('preview', edit=S03), 'INTENT_OUTSIDE_ADAPTER')

    def test_inherited_completed_preview_is_not_applicable(self):
        del self.engine.submit  # an unguarded host
        mcp, rid = self.connect(), uid()
        wire.routes.lose = ['submit','status']
        SessionB11(self.root).action('model.preview', CUBE, rid)
        self.engine.run_next()
        self.assertEqual(self.engine.rows[rid]['state'], 'COMPLETED')
        for name, args in (('apply',dict(preview=rid)), ('status',dict(request_id=rid))):
            self.assertEqual(mcp.tool(name, **args), 'INTENT_OUTSIDE_ADAPTER')
        self.assertEqual(self.scene.undos, [])

    def test_missing_grant_scope_and_revocation(self):
        mcp = self.connect(OPERATIONS)
        self.assertEqual(mcp.tool('preview', edit=S03), 'HOLD_CAPABILITY')
        mcp = self.connect()
        preview = self.ready(mcp)
        self.authority.revoke_client(self.ledger.name)
        for name, args in (('apply',dict(preview=preview)), ('status',dict(request_id=preview)), ('health',{})):
            self.assertEqual(mcp.tool(name, **args), 'HOLD_AUTH')
        self.assertEqual(self.writes(), 0)

    def test_stale_scene_is_refused_before_and_after_the_host_notices(self):
        mcp = self.connect()
        preview = self.ready(mcp)
        self.cmds.setAttr('P032_sphere.translateX', 4)  # the cached context still shows the old scene
        row = mcp.tool('apply', preview=preview)
        self.assertEqual((row['state'],row['reason']), ('FAILED','BASELINE_CHANGED_BEFORE_DISPATCH'))
        preview = self.ready(mcp)
        self.cmds.setAttr('P032_sphere.translateX', 5)
        self.baseline()
        self.assertEqual(mcp.tool('apply', preview=preview), 'PREVIEW_BASELINE_CHANGED')
        self.ids['session_id'] = uid()
        self.baseline()
        self.assertEqual(mcp.tool('health'), 'HOLD_AUTH')
        self.assertEqual(self.writes(), 0)

    def test_full_queues(self):
        mcp = self.connect()
        preview = self.ready(mcp)
        self.engine.queue = [(uid(),0)]*16
        self.paused = True
        rid = uid()
        self.assertEqual(mcp.tool('apply', preview=preview, request_id=rid), 'HOLD_EXECUTOR_LIMIT')
        self.engine.queue, self.paused = [], False
        self.assertEqual(mcp.tool('status', request_id=rid), 'HOLD_EXECUTOR_LIMIT')
        self.scene.undo_limit = 0  # filled after the preview
        row = mcp.tool('apply', preview=preview)
        self.assertEqual((row['state'],row['reason'],row['preservation']), ('FAILED','UNDO_QUEUE_FULL','PASS'))
        self.assertEqual(self.writes(), 0)

    def test_plugin_unloaded_by_the_user(self):
        mcp = self.connect()
        preview = self.ready(mcp)
        self.scene.plugins.clear()
        self.assertEqual(mcp.tool('apply', preview=preview)['reason'], 'TRANSACTION_PLUGIN')
        self.assertEqual(mcp.tool('preview', edit=S03)['reason'], 'TRANSACTION_PLUGIN')


class Hold(Rig):
    def stopped(self, mcp):
        """Every path to a write is closed, also after a restart and for a new grant. Nothing is cleaned up."""
        calls = self.writes()
        state = self.oracle(), self.queues()
        for client in (mcp, self.start(), self.connect()):
            self.assertIs(client.tool('health')['held'], True)
            self.assertEqual(client.tool('preview', edit=FOUR), 'HOLD_'+server.CLOSE)
        self.assertEqual(self.writes(), calls)
        self.assertEqual((self.oracle(),self.queues()), state)
        self.assertNotIn('flushUndo', self.scene.calls)

    def test_unproven_write(self):
        for fault in ('foreign delta','not registered'):
            with self.subTest(fault):
                self.doCleanups()
                self.setUp()
                mcp = self.connect()
                preview, rid, real = self.ready(mcp), uid(), self.native.verify_item

                def moved(item, uid, owner):
                    self.scene.one('P032_sphere').attrs['translateY'] = 5.
                    return real(item, uid, owner)
                with (patch.object(self.native, 'verify_item', moved) if fault == 'foreign delta' else
                      patch.object(transaction.Assembly, 'retain', lambda work:False)):
                    row = mcp.tool('apply', preview=preview, request_id=rid)
                self.assertEqual((row['state'],row['reason'],row['next']),
                                 ('UNKNOWN','WRITE_OUTCOME_UNCONFIRMED',server.CLOSE))
                self.assertEqual(mcp.tool('status', request_id=rid), row)
                self.stopped(mcp)

    def test_failed_undo_redo_or_identity(self):
        for fault in ('undo','redo','identity'):
            with self.subTest(fault):
                self.doCleanups()
                self.setUp()
                mcp, rid = self.connect(), uid()
                row = mcp.tool('apply', preview=self.ready(mcp), request_id=rid)
                self.assertEqual(row['state'], 'COMPLETED')
                work = self.scene.undos[-1].command.work
                step = self.cmds.undo
                if fault == 'undo':
                    self.scene.api_faults['deleteDoIt'] = 0
                else:
                    self.cmds.undo()
                    step = self.cmds.redo
                    if fault == 'redo':
                        self.scene.api_faults['addMember'] = 1
                    else:
                        work.rows[0]['uid'] = uid()  # Redo would return another node than the receipt names
                with self.assertRaises(RuntimeError):
                    step()
                self.scene.api_faults.clear()
                self.baseline()
                again = mcp.tool('status', request_id=rid)
                self.assertEqual((again['result'],again['scene_current']), (row['result'],False))
                self.stopped(mcp)


class Pins(Rig):
    def rejected(self, reason, **kw):
        self.grant()
        mcp = self.start(**kw)
        out, err = mcp.proc.communicate(timeout=20)
        self.assertNotEqual(mcp.proc.returncode, 0)
        self.assertEqual(out, b'')
        self.assertTrue(mcp.lines.empty())
        self.assertIn(reason, err.decode())
        self.assertNotIn('Traceback', err.decode())

    def test_session_of_another_host(self):
        self.mark(bundle='0'*64)
        self.rejected('PIN_MISMATCH host')
        (self.root/MARKER).unlink()
        self.rejected('GUARDED_HOST_REQUIRED')

    def test_changed_plugin_dependency_or_runtime(self):
        copy = self.root/'copy'
        ignore = shutil.ignore_patterns('__pycache__')
        for name in ('benchmarks/forge_b11','benchmarks/forge_b11_mcp','scripts/maya_toolkit'):
            shutil.copytree(b11.ROOT/name, copy/name, ignore=ignore)
        script = copy/'benchmarks/forge_b11_mcp/server.py'
        for name, label in (('benchmarks/forge_b11/forge_b11_plugin.py','forge_b11/forge_b11_plugin.py'),
                            ('benchmarks/forge_b11/transaction.py','forge_b11/transaction.py'),
                            ('scripts/maya_toolkit/code_mode/v1/b1/native.py','code_mode')):
            raw = (copy/name).read_bytes()
            (copy/name).write_bytes(raw+b'#')
            self.rejected('PIN_MISMATCH '+label, script=script)
            (copy/name).write_bytes(raw)
        with script.open('ab') as fp:  # the adapter itself differs from the one the host loaded
            fp.write(b'#')
        self.rejected('PIN_MISMATCH host', script=script)

    def test_other_editions_do_not_mix(self):
        wire.routes.api = ControlB1(self.authority)
        mcp = self.connect()
        self.assertEqual(mcp.tool('health'), 'RPC_CONTEXT')
        self.assertEqual(mcp.tool('preview', edit=S03), 'RPC_CONTEXT')

    def test_host_checks_version_and_pins_around_the_plugin_load(self):
        gate, cmds = object.__new__(host.HostB11Mcp), Mock()
        cmds.about.return_value = 20250300
        with patch.object(host.HostB11, 'setup_plugin') as load:
            with self.assertRaisesRegex(Denied, 'MAYA_VERSION'):
                gate.setup_plugin(cmds)
            cmds.about.return_value = host.MAYA_API
            with patch.object(pins, 'verify', side_effect=pins.PinMismatch('PIN_MISMATCH x')), \
                    self.assertRaises(pins.PinMismatch):
                gate.setup_plugin(cmds)
            load.assert_not_called()
            with patch.object(pins, 'verify', side_effect=[host.BUNDLE,'changed']), self.assertRaises(pins.PinMismatch):
                gate.setup_plugin(cmds)
            gate.setup_plugin(cmds)
            self.assertEqual(load.call_count, 2)

    def test_host_publishes_its_bundle_after_the_reviewed_setup(self):
        (self.root/MARKER).unlink()
        gate = object.__new__(host.HostB11Mcp)
        gate.out = self.root
        with patch.object(host.HostB11, 'configure_host') as configure:
            configure.side_effect = lambda *args:self.assertFalse((self.root/MARKER).exists())
            gate.configure_host(None, None)
        self.assertEqual(json.loads((self.root/MARKER).read_bytes())['bundle'], server.BUNDLE)
        with patch.object(host.HostB11, 'make_engine', return_value=self.engine), patch.object(host, 'guard') as guard:
            self.assertIs(gate.make_engine({}), self.engine)
            guard.assert_called_once_with(self.engine)
            self.assertIs(gate.ownership, guard.return_value)

    def test_pins_match_the_reviewed_native_run(self):
        recorded = json.loads((pins.B11/'evidence.json').read_bytes())[-1]
        self.assertEqual(recorded['status'], 'PASS')
        self.assertEqual(json.loads((HERE/'pins.json').read_bytes())['sources'], recorded['sources_at_start'])
        from forge_owner import runtime_digest
        self.assertEqual(runtime_digest(b11.ROOT), native_check.PIN)
        for name in (*pins.OWN,'native_smoke.py'):
            text = (HERE/name).read_text(encoding='utf8').replace('undoInfo(q=True','')  # queries only
            for word in ('unloadPlugin','flushUndo','SafeMode','optionVar','newFile','undoInfo'):
                self.assertNotIn(word, text)


class Stop(Rig):
    """The real shutdown code. Operation names are empty, as the native run reported."""
    def setUp(self):
        super().setUp()
        self.scene.plugin_entry_name = ''
        real = self.cmds.undo

        def undo():
            self.steps.append(self.scene.undos[-1])
            real()
        self.steps, self.cmds.undo = [], undo

    def gate(self):
        """The host as `poll` sees it when the owner has sent `stop`."""
        gate = object.__new__(host.HostB11Mcp)
        tick = object()
        gate.engine, gate.ownership, gate.oracle, gate.initial = self.engine, self.ownership, self.oracle, self.initial
        gate.bridge, gate.original_tick = SimpleNamespace(_tick=tick), tick
        gate.events = []
        gate.save = lambda name, value:None
        gate.log = lambda event, **fields:gate.events.append((event,fields))
        return gate

    def write(self, *edits):
        self.initial = self.oracle()
        mcp = self.connect()
        for edit in edits or (S03,):
            row = mcp.tool('apply', preview=self.ready(mcp, edit))
            self.assertEqual((row['state'],row['result']['undo_chunk']), ('COMPLETED',''))
        return mcp

    def foreign(self, value=4.):
        """A foreign entry with an empty name, so the name check alone would accept it."""
        self.cmds.setAttr('P032_sphere.translateX', value)
        self.scene.undos[-1].name = ''
        return self.scene.undos[-1]

    def stops(self, undone, history=()):
        self.steps.clear()
        gate = self.gate()
        gate.verify_work()
        self.assertEqual(gate.events, [('verified_undo_sequence',dict(chunks=undone))])
        self.assertEqual((len(self.steps),self.oracle(),list(self.scene.undos)), (undone,self.initial,list(history)))

    def holds(self, reason, undone=0):
        self.steps.clear()
        gate, queues, scene = self.gate(), (list(self.scene.undos),list(self.scene.redos)), self.oracle()
        with self.assertRaisesRegex(Denied, reason):
            gate.verify_work()
        self.assertEqual((gate.events[0][0],gate.events[0][1]['undone'],len(gate.events)), ('shutdown_hold',undone,1))
        self.assertEqual(len(self.steps), undone)
        if not undone:
            self.assertEqual((list(self.scene.undos),list(self.scene.redos),self.oracle()), (*queues,scene))
        return gate

    def test_stop_undoes_only_its_own_writes(self):
        self.user_history()
        user = list(self.scene.undos)
        self.write(S03, dict(S03, items=[dict(S03['items'][0], name='Forge_Second', xyz=[0,0,5])]))
        self.stops(2, user)

    def test_stop_after_undo_without_redo(self):
        self.user_history()
        user = list(self.scene.undos)
        self.assertTrue(user)
        user[-1].name = ''
        self.write()
        self.cmds.undo()
        self.stops(0, user)

    def test_stop_after_undo_and_redo(self):
        self.write()
        for _ in range(2):
            self.cmds.undo()
            self.cmds.redo()
        self.stops(1)

    def test_stop_after_a_foreign_edit_on_top(self):
        self.write()
        self.foreign()
        self.holds('HISTORY_NOT_OWNED')

    def test_foreign_edit_took_the_depth_of_an_undone_write(self):
        self.write()
        depth = len(self.scene.undos)
        self.cmds.undo()
        self.foreign()
        self.assertEqual(len(self.scene.undos), depth)
        self.holds('SCENE_CHANGED')

    def test_foreign_edit_that_the_scene_snapshot_cannot_see(self):
        self.write()
        self.foreign(self.scene.one('P032_sphere').attrs['translateX'])
        self.assertEqual(self.ownership.entries[0].after, digest(self.oracle()))
        self.holds('HISTORY_NOT_OWNED')

    def test_foreign_edit_between_two_writes_stops_the_first_undo(self):
        self.initial = self.oracle()
        mcp = self.connect()
        self.assertEqual(mcp.tool('apply', preview=self.ready(mcp))['state'], 'COMPLETED')
        self.foreign()
        self.baseline()
        second = dict(S03, items=[dict(S03['items'][0], name='Forge_Second', xyz=[0,0,5])])
        self.assertEqual(mcp.tool('apply', preview=self.ready(mcp, second))['state'], 'COMPLETED')
        self.holds('HISTORY_NOT_OWNED')

    def test_undone_foreign_edit_leaves_the_write_on_top(self):
        self.write()
        self.foreign()
        self.cmds.undo()
        self.stops(1)

    def test_scene_changed_without_history(self):
        self.write()
        self.scene.one('P032_sphere').attrs['translateY'] = 5.
        self.holds('HISTORY_NOT_OWNED')

    def test_released_history_with_the_same_depth(self):
        self.write()
        self.scene.undos[:] = []
        self.foreign(self.scene.one('P032_sphere').attrs['translateX'])
        self.assertEqual(len(self.scene.undos), self.ownership.entries[0].depth)
        self.assertIsNone(self.ownership.entries[0].work())
        self.holds('HISTORY_NOT_OWNED')

    def test_bounded_queue_or_unloaded_plugin(self):
        self.write()
        self.scene.undo_limit = 50
        self.holds('UNDO_QUEUE_BOUNDED')
        self.assertTrue(self.engine.held)
        self.engine.held, self.scene.undo_limit = False, None
        self.scene.plugins.clear()
        self.holds('TRANSACTION_PLUGIN')

    def test_held_session_or_unrecorded_write(self):
        self.write()
        self.engine.held = True
        self.holds('HISTORY_UNPROVEN')
        self.engine.held = False
        self.ownership.entries.clear()
        self.holds('HISTORY_UNPROVEN')

    def test_every_undo_is_verified_before_the_next(self):
        self.write(S03, dict(S03, items=[dict(S03['items'][0], name='Forge_Second', xyz=[0,0,5])]))
        real = self.cmds.undo

        def disturbed():
            real()
            self.scene.one('P032_sphere').attrs['translateY'] = 5.
        self.cmds.undo = disturbed
        self.holds('UNDO_RESULT_UNPROVEN', undone=1)
        self.assertEqual(len(self.scene.undos), 1)
        self.assertTrue(self.engine.held)

    def test_undo_of_an_unknown_transaction_holds(self):
        self.write()
        self.ownership.entries.clear()
        self.cmds.undo()
        self.assertTrue(self.engine.held)


class Smoke(Rig):
    """The owner script against the imitation. Nothing here starts Maya."""
    def test_walk_and_the_expected_shutdown(self):
        for stop, (_, status, reason, undone) in native_smoke.STOPS.items():
            with self.subTest(stop):
                self.doCleanups()
                self.setUp()
                self.scene.plugin_entry_name = ''
                controls, mcp, checks, notes = self.controls(), self.connect(), {}, {}
                from forge_b11_mcp import smoke_probe
                initial = self.oracle()
                gate = Stop.gate(SimpleNamespace(engine=self.engine, ownership=self.ownership, oracle=self.oracle,
                                                 initial=initial))
                smoke_probe.sample(gate,self.cmds,'initial')
                native_smoke.walk(mcp.tool, lambda name:json.loads(json.dumps(controls.call(name))), stop, checks, notes)
                self.assertTrue(all(checks.values()))
                smoke_probe.sample(gate,self.cmds,'before_stop')
                if reason:
                    with self.assertRaisesRegex(Denied, '^'+reason+'$'):
                        gate.verify_work()
                else:
                    gate.verify_work()
                launched = dict(status=status, reason=reason, child_gone=True, peers_preserved=True,
                                peer_listeners_preserved=True, pins_preserved=True)
                events = [dict(fields, event=event) for event, fields in gate.events]
                smoke_probe.sample(gate,self.cmds,'after_stop')
                rows=[dict(fields,main_thread=True) for name,fields in gate.events if name=='smoke_queue']
                self.assertTrue(smoke_probe.matches(rows,stop),rows)
                args = stop, None, True, False, launched, events, checks
                self.assertEqual(native_smoke.verdict(*args), ('PASS',None))
                for change in (dict(pins_preserved=False), dict(status='HOLD',reason='PRESERVATION_FAILED')):
                    self.assertEqual(native_smoke.verdict(*args[:4], dict(launched,**change), *args[5:])[0], 'HOLD')
                events[-1].update(chunks=undone+1)
                self.assertEqual(native_smoke.verdict(*args), ('HOLD','UNDO_COUNT'))

    def test_bootstrap_checks_pins_first_and_adds_no_trust(self):
        code = "import sys; sys.path.insert(0,'x'); from maya_toolkit.code_mode.v1.ui import start; start('r')"
        text = native_smoke.bootstrap(code, Path('D:/out'))
        compile(text, 'bootstrap', 'exec')
        self.assertLess(text.index('forge_b11_mcp.host'), text.index('forge_b11.native_hook'))
        self.assertTrue(text.endswith("; from forge_b11_mcp.host import start; start('r')"))
        with self.assertRaisesRegex(ValueError, 'BOOTSTRAP'):
            native_smoke.bootstrap('import sys', Path('D:/out'))

    def control(self, reason, title='Untrusted Plugin Loading - Security Warning'):
        """The real controller around a stand-in for the launcher process."""
        out = self.root/uid()
        stub = """import json, pathlib, sys
host = pathlib.Path(sys.argv[1]); host.mkdir()
(host/'ui-events.jsonl').write_text(json.dumps(dict(event='owned_dialog_shown', title=sys.argv[2]))+'\\n')
(host/'launch.json').write_text(json.dumps(dict(status='HOLD', reason=sys.argv[3], returncode=2)))
sys.exit(2)"""
        with patch('builtins.print'):
            code = native_smoke.control(out, 'redo', [sys.executable,'-I','-c',stub,str(out/'maya'),title,reason])
        self.assertEqual(code, 2)
        result = json.loads((out/'result.json').read_bytes())
        self.assertEqual((result['status'],result['checks'],result['trusted_plugin_path']), ('HOLD',{},False))
        return result['reason']

    def test_refused_or_unanswered_plugin_dialog_is_an_exact_hold(self):
        for reason in ('TRANSACTION_PLUGIN','GUI_DEADLINE'):
            self.assertEqual(self.control(reason), native_smoke.APPROVAL)
        self.assertEqual(self.control('TRANSACTION_PLUGIN', 'Other'), 'PLUGIN_LOAD_FAILED')
        self.assertEqual(self.control('MAYA_VERSION'), 'MAYA_VERSION')

    def test_nothing_starts_without_the_run_flag(self):
        with patch.dict(os.environ), patch('builtins.print') as shown, patch.object(native_smoke, 'control') as control, \
                patch.object(native_smoke, 'launch') as launch, patch.object(native_smoke, 'preflight') as preflight, \
                patch.object(native_smoke.pc, 'HOME', Path('D:/smoke-test')):
            self.assertEqual(native_smoke.main(['fresh']), 0)
            self.assertIn('"started": false', shown.call_args.args[0])
            with self.assertRaisesRegex(ValueError, 'RUN_FLAG'):
                native_smoke.main(['fresh','--child'])
            preflight.side_effect = RuntimeError('STAGE')
            self.assertEqual(native_smoke.main(['fresh','--run']), 2)
            control.assert_not_called()
            launch.assert_not_called()


def load_tests(loader, tests, pattern):
    # The imported B1.1 cases have their own runner.
    suite = unittest.TestSuite()
    for case in (Transport, Admission, Hold, Stop, Smoke, Pins):
        suite.addTests(loader.loadTestsFromTestCase(case))
    return suite


if __name__ == '__main__':
    unittest.main()
