"""Disposable licensed host and integration driver. All Maya APIs run on its original dispatcher."""
import hashlib
import inspect
import json
import os
from pathlib import Path
import subprocess
import threading
import time
from types import SimpleNamespace
import uuid

from ..core import Fault
from ..p031.reconciliation import canonical, digest
from ..p033.service import start_owned
from ..p033.ui import WireHost, schedule
from ..p033.wire_fault import lose_submit_response
from ..p035.stdio_ui import PYTHON, PYTHON_PIN
from ..p036.identity import ClientDirectory
from ..p036.ui import FaultWindow
from ..p037.journal import RecoverableJournal
from .client import ControlClient
from .contract import API, OPERATIONS, require
from .host import ControlAPI, FixtureAuthority, FixtureExecutor
from .install import exclusive, save_new, verify
from .native import NativeFixture


class FixtureHost(WireHost):
    def poll(self):
        if (self.out/'launcher-hold.json').is_file():
            self.monitor.stop()
            self.result.update(status='HOLD',error='LAUNCHER_HOLD')
            self.save('ui-result.json',self.result)
            self.quit_host(2)
            return
        return super().poll()

    def dispatch_allowed(self, request):
        return not (self.out/'launcher-hold.json').is_file() and self.authority.dispatch_allowed(request)

    def save(self,name,value):
        super().save(name,value)
        if name in ('preservation-before.json','modeling-after.json','preservation-after.json'):
            self.log('snapshot_saved',file=name,utc_ns=time.time_ns(),phase=self.phase)

    def save_read_snapshot(self,phase,rid):
        name='inspect-'+rid+'-'+phase+'.json'
        self.save(name,self.previous_oracle)
        self.log('read_snapshot',phase=phase,request_id=rid,file=name,utc_ns=time.time_ns())

    def baseline(self):
        result=super().baseline()
        pending=getattr(self,'pending_read_snapshot',None)
        if pending and threading.current_thread() is threading.main_thread() and self.engine.active==pending:
            self.save_read_snapshot('after',pending)
            self.pending_read_snapshot=None
        return result

    def open_journal(self):
        return RecoverableJournal(self.out/'request-audit.jsonl')

    def make_engine(self, handlers):
        self.native_fixture = NativeFixture(self.scene_file, self.out, self.reader_bridge, self.oracle)
        self.before_native = self.native_fixture.read
        self.apply_native = self.native_fixture.apply
        self.native_fixture.read = self.read_witness
        self.regular_verify = self.native_fixture.verify_edit
        self.native_fixture.verify_edit = self.verify_or_fault
        self.native_fixture.apply = self.write_witness
        return FixtureExecutor(self.journal,self.baseline,self.native_fixture)

    def dispatch_witness(self, operation):
        require(threading.current_thread() is threading.main_thread() and any(
            f.function == 'dispatch' and Path(f.filename).resolve()==Path(self.bridge.__file__).resolve()
            for f in inspect.stack(context=0)), 'ORIGINAL_DISPATCH_REQUIRED')
        self.native_calls.append(operation)
        self.log('v1_dispatch',operation=operation,request_id=self.engine.active)

    def read_witness(self, op, args, owner):
        # apply revalidates its preview internally on the same native stack.
        if not (op == 'model.preview' and self.engine.rows[self.engine.active]['request']['operation']=='model.apply'):
            self.dispatch_witness(op)
        if op=='scene.inspect':
            rid=self.engine.active
            self.save_read_snapshot('before',rid)
            # The executor already takes another full baseline after invocation.
            self.pending_read_snapshot=rid
        return self.before_native(op,args,owner)

    def write_witness(self, args, rid, owner):
        self.dispatch_witness('model.apply')
        is_fault = rid == getattr(self,'verification_fault',None)
        if is_fault:
            self.save('rollback-before.json',self.oracle())
        try:
            result = self.apply_native(args, rid, owner)
        except Exception as exc:
            if is_fault:
                self.save('rollback-after.json',self.oracle())
            self.log('write_exception',request_id=rid,reason=str(exc),cause=str(exc.__cause__ or ''))
            raise
        if self.cfg['v1_mode']=='v1-crash':
            row = self.journal.records[rid]
            require(row['state']=='RUNNING' and result['verified'], 'CRASH_BARRIER')
            self.save('client-intent.json',row['request'])
            self.save('before-process-death.json',self.oracle())
            tmp = self.out/'dispatch-crash.tmp'
            save_new(tmp, dict(request_id=rid,owner_id=self.journal.owner_id,pid=os.getpid(),state=row['state'],
                               computed=result,file_pins={Path(p).name:h for p,h in self.file_pins.items()}))
            tmp.replace(self.out/'dispatch-crash.json')
            threading.Event().wait(40)
            raise RuntimeError('CRASH_CONTROLLER_DEADLINE')
        return result

    def verify_or_fault(self,args,previous,value):
        self.regular_verify(args,previous,value)
        if self.engine.active == getattr(self,'verification_fault',None):
            # One preselected fixture fault after the Maya command and its readback.
            raise RuntimeError('QA_VERIFY_FAILURE')

    def configure_host(self, before_bind, bound_port):
        self.save('initial-file-pins.json',self.file_pins)
        self.lifecycle = exclusive(self.out/'profile')
        root = self.lifecycle.__enter__()
        release = verify(root,json.loads((root/'active.json').read_bytes()))
        require(release == Path(self.cfg['release']) and Path(self.bridge.__file__).resolve().parent == release/'bridge-copy'
                and Path(__file__).resolve().is_relative_to(release/'scripts'), 'INSTALLED_PAYLOAD_REQUIRED')
        self.directory = ClientDirectory(self.out)
        self.authority = FixtureAuthority(self.engine,self.cached_context,OPERATIONS,directory=self.directory)
        self.engine.authorize_dispatch = self.dispatch_allowed
        self.bridge.register_fixture_queue(API,self.engine)
        routes = FaultWindow(ControlAPI(self.authority))
        routes.api_version = API
        self.routes = routes
        self.service, self.origin, self.token = start_owned(release/'p04-copy',routes,registered=True,control=True,
            bind_observer=SimpleNamespace(before_bind=before_bind,bound=bound_port))
        self.clients = []
        operator = self.cfg['v1_mode']=='v1-session'
        scopes = () if operator else (OPERATIONS,OPERATIONS,('scene.inspect',))
        for ops in scopes:
            self.clients.append(self.issue(ops))
        if not operator:
            self.publish_grant(self.clients[0])
        self.log('v1_service_ready',api=API,operator=operator)

    def issue(self, ops):
        key, proof = self.directory.enroll()
        ticket, owner = self.authority.issue(key,ops,ttl=600,credential=proof)
        return ControlClient(self.service,self.origin,self.token,ticket,owner)

    def publish_grant(self,client):
        binding = self.cached_context().wire()
        cfg = dict(token=client.token,ticket=client.ticket,origin=client.origin,port=client.port,pid=os.getpid(),
                   principal=vars(client.principal),binding={k:binding[k] for k in ('session_id','scene_id','bridge_generation')})
        pending = self.out/('grant-'+str(uuid.uuid4())+'.private')
        save_new(pending,cfg)
        pending.replace(self.out/'codex-grant.private')
        self.log('v1_grant_issued',api=API,client_id=client.principal.client_id,production='HOLD')

    def start_requests(self):
        super().start_requests()
        if self.phase=='WIRE':
            self.deadline = float('inf') if self.cfg['v1_mode']=='v1-session' else time.monotonic()+220

    def request(self, client, op, args):
        return dict(client.context().wire(),client_id=client.principal.client_id,request_id=str(uuid.uuid4()),
                    registry_version=API,operation=op,arguments=args,timeout_seconds=20)

    def completed(self, client, req):
        end = time.monotonic()+20
        while True:
            row = client.receipt('status',req)
            if row['state']=='COMPLETED':
                return row
            require(row['state'] in ('QUEUED','RUNNING','ACCEPTED') and time.monotonic()<end, 'NATIVE_STEP_FAILED')
            time.sleep(.05)

    def operator_loop(self):
        from .operator import consume, acknowledge
        client = None
        while True:
            if client:
                with self.engine.lock:
                    grant = self.authority.grants.get(client.principal.client_id)
                    if not self.authority.active(grant,self.cached_context()):
                        self.authority.revoke_client(client.principal.client_id)
                        (self.out/'codex-grant.private').unlink(missing_ok=True)
                        client = None
            command = consume(self.out)
            if command:
                action, rid = command
                if action in ('stop','revoke') and client:
                    self.authority.revoke_client(client.principal.client_id)
                    (self.out/'codex-grant.private').unlink(missing_ok=True)
                    client = None
                outcome = 'DONE'
                if action in ('grant-inspect','grant-model'):
                    if client:
                        outcome = 'ACTIVE_GRANT'
                    else:
                        ops = OPERATIONS if action=='grant-model' else ('scene.inspect',)
                        client = self.issue(ops)
                        self.clients.append(client)
                        self.publish_grant(client)
                acknowledge(self.out,rid,outcome)
                if action=='stop':
                    self.checks['session_closed'] = True
                    return
            time.sleep(.1)

    def client_work(self):
        mode = self.cfg['v1_mode']
        if mode == 'v1-session':
            return self.operator_loop()
        client = self.clients[0]
        second, limited = self.clients[1:]
        preview = self.request(second,'model.preview',dict(kind='primitive.create',shape='cube',name='Forge_LinkProof'))
        second.receipt('submit',preview)
        self.completed(second,preview)
        commit = self.request(second,'model.apply',dict(preview=preview['request_id']))
        if mode == 'v1-crash':
            second.receipt('submit',commit)
            threading.Event().wait(45)
            return
        self.checks['loss'] = lose_submit_response(second,commit,self.routes)
        row = self.completed(second,commit)
        self.checks['reconciled'] = dict(state=row['state'],preservation=row['preservation'],object=row['result']['object'])
        require(row['result']['verified'], 'RECONNECT_VERIFY')
        try:
            limited.wire('status',{'request_id':commit['request_id']})
        except Fault as exc:
            require(str(exc)=='HOLD_REQUEST_OWNER_MISMATCH','WRONG_DENIAL')
        else:
            raise RuntimeError('FOREIGN_RECEIPT')
        try:
            limited.receipt('submit',self.request(limited,'model.preview',preview['arguments']))
        except Fault as exc:
            require(str(exc)=='HOLD_CAPABILITY','WRONG_DENIAL')
        else:
            raise RuntimeError('SCOPE_VIOLATION')
        self.checks['foreign_receipt_and_write_scope']='DENIED'
        faulty = self.request(second,'model.preview',dict(kind='transform.set',object=row['result']['object'],
                                                         xyz=[7,8,9]))
        second.receipt('submit',faulty)
        self.completed(second,faulty)
        failed = self.request(second,'model.apply',dict(preview=faulty['request_id']))
        self.verification_fault = failed['request_id']
        second.receipt('submit',failed)
        end = time.monotonic()+15
        while time.monotonic()<end:
            terminal = second.receipt('status',failed)
            if terminal['state'] in ('UNKNOWN','FAILED','COMPLETED'):
                break
            time.sleep(.05)
        require(terminal['state']=='FAILED' and terminal['reason']=='EDIT_REJECTED_ROLLED_BACK'
                and terminal['preservation']=='PASS','NATIVE_ROLLBACK_UNCONFIRMED')
        self.checks['failed_write_rollback']=dict(request_id=failed['request_id'],state=terminal['state'],
                                                  reason=terminal['reason'])
        denied_target = self.request(client,'object.validate',{'object':row['result']['object']})
        client.receipt('submit',denied_target)
        end = time.monotonic()+10
        while time.monotonic()<end:
            probe = client.receipt('status',denied_target)
            if probe['state']=='FAILED':
                break
            time.sleep(.05)
        require(probe['reason']=='OBJECT_OUTSIDE_GRANT','CROSS_CLIENT_OBJECT')
        req = self.request(limited,'scene.inspect',dict(section='summary',offset=0,limit=1))
        with self.engine.lock:
            self.engine.submit(req, limited.principal)
            self.engine.cancel(req['request_id'],limited.principal)
        require(limited.receipt('status',req)['state']=='CANCELLED','CANCEL')
        self.checks['cancel']='CANCELLED'
        require(hashlib.sha256(PYTHON.read_bytes()).hexdigest()==PYTHON_PIN,'RUNTIME_PIN')
        env = dict(os.environ)
        env.pop('PYTHONHOME',None)
        env.pop('PYTHONPATH',None)
        with (self.out/'codex-driver.log').open('xb') as diag:
            rc = subprocess.run([str(PYTHON),'-I','-B',str(Path(__file__).with_name('workflow.py')),str(self.out)],
                                cwd=self.out/'workspace',env=env,stderr=diag,stdout=diag,timeout=165,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        require(rc.returncode==0,'CODEX_WORKFLOW_FAILED')
        self.checks['workflow'] = json.loads((self.out/'workflow-result.json').read_bytes())
        try:
            client.health()
        except Fault as exc:
            require(str(exc)=='HOLD_AUTH','REVOKE_UNCONFIRMED')
        else:
            raise RuntimeError('REVOKED_CLIENT_ACTIVE')
        self.checks['revoked']='HOLD_AUTH'

    def verify_work(self):
        import maya.cmds as c
        self.save('modeling-after.json',self.oracle())
        require(self.bridge._tick is self.original_tick,'ORIGINAL_TICK')
        for name in reversed(self.native_fixture.undo_names):
            require(c.undoInfo(q=True,undoName=True)==name,'UNDO_STACK_CHANGED')
            c.undo()
        if c.file(q=True,modified=True) != self.initial['modified']:
            c.file(modified=self.initial['modified'])
        self.log('verified_undo_sequence',chunks=len(self.native_fixture.undo_names))

    def on_exit(self,*args):
        try:
            if hasattr(self,'authority'):
                for client in self.clients:
                    self.authority.revoke_client(client.principal.client_id)
                self.bridge.unregister_read_queue(self.engine)
                (self.out/'codex-grant.private').unlink(missing_ok=True)
        finally:
            super().on_exit(*args)
            if hasattr(self,'directory'):
                self.directory.close()
            if hasattr(self,'lifecycle'):
                self.lifecycle.__exit__(None,None,None)


def start(request):
    schedule(request,FixtureHost)
