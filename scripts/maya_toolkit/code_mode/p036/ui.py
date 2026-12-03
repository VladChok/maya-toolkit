"""Admission and revocation in the owned licensed Maya UI."""
import time
from types import SimpleNamespace

from ..core import Fault
from ..p031.registry import OPERATIONS
from ..p033.service import start_owned
from ..p033.ui import WireHost, schedule
from ..p033.wire_fault import lose_submit_response
from .admission import API, Authority, HostClient, HostReadAPI
from .identity import ClientDirectory


class FaultWindow:
    """QA observer on a single returned receipt. No host execution privilege."""
    api_version = API

    def __init__(self, api):
        from threading import Event
        self.api = api
        self.request_id = None
        self.durable, self.released = Event(), Event()

    def handle(self, name, envelope):
        reply = self.api.handle(name, envelope)
        if name == 'submit' and reply.get('request_id') == self.request_id:
            if reply['state'] != 'QUEUED':
                raise RuntimeError('EXPECTED_DURABLE_QUEUE')
            self.durable.set()
            if not self.released.wait(2):
                raise RuntimeError('FAULT_WINDOW_TIMEOUT')
        return reply


class RegisteredHost(WireHost):
    def open_journal(self):
        from ..p037.journal import RecoverableJournal
        return RecoverableJournal(self.out / 'request-audit.jsonl')

    def configure_host(self, before_bind, bound_port):
        self.directory = ClientDirectory(self.out)
        self.authority = Authority(self.engine, self.cached_context, OPERATIONS, directory=self.directory)
        self.engine.authorize_dispatch = self.authority.dispatch_allowed
        self.bridge.register_read_queue(API, self.engine)
        self.owned_routes = FaultWindow(HostReadAPI(self.authority))
        self.service, origin, token = start_owned(self.out/'p04-copy', self.owned_routes, registered=True,
            bind_observer=SimpleNamespace(before_bind=before_bind, bound=bound_port))
        self.clients = []
        for scopes in (OPERATIONS, ('diagnostics.snapshot',)):
            key, proof = self.directory.enroll()
            secret, principal = self.authority.issue(key, scopes, credential=proof)
            self.clients.append(HostClient(self.service, origin, token, secret, principal))
        self.log('host_read_registered', version=API, source=self.cfg['source_pins'])

    def client_work(self):
        full, limited = self.clients
        self.checks['geometry'] = full.read('geometry.inspect')
        def denied(action, reason):
            try:
                action()
            except Fault as exc:
                if str(exc) == reason:
                    return reason
                raise
            raise RuntimeError('UNEXPECTED_ADMISSION')
        self.checks['scope'] = denied(lambda:limited.read('geometry.inspect'), 'HOLD_CAPABILITY')
        req = full.request('diagnostics.snapshot')
        loss = lose_submit_response(full, req, self.owned_routes)
        until = time.monotonic()+10
        while full.receipt('status', req)['state'] != 'COMPLETED':
            if time.monotonic() > until:
                raise RuntimeError('STATUS_DEADLINE')
            time.sleep(.04)
        self.checks['lost_ack'] = dict(loss, resolved='COMPLETED')
        self.checks['foreign_receipt'] = denied(lambda:limited.wire('status', {'request_id':req['request_id']}),
                                               'HOLD_REQUEST_OWNER_MISMATCH')
        self.checks['limited_read'] = limited.read('diagnostics.snapshot')
        pending = full.request('diagnostics.snapshot')
        self.checks['pending_cancel'] = self.cancel_in_window(full, pending)
        self.authority.revoke_client(limited.principal.client_id)
        self.checks['revoked'] = denied(limited.context, 'HOLD_AUTH')
        self.checks['unknown_op'] = denied(lambda:full.read('geometry.edit'), 'HOLD_CAPABILITY')

    def cancel_in_window(self, client, pending):
        # The main thread may already have dispatched a read between two HTTP
        # calls. Confirm the queue state under a local host transaction instead.
        with self.engine.lock:
            req = self.engine.submit(pending, client.principal)
            final = self.engine.cancel(pending['request_id'], client.principal)
        observed = client.receipt('status', pending)['state']
        if (req['state'], final['state'], observed) != ('QUEUED','CANCELLED','CANCELLED'):
            raise RuntimeError('CANCEL_BEFORE_DISPATCH_UNCONFIRMED')
        return dict(request_id=pending['request_id'], state=observed, scope='HOST_ATOMIC_QUEUE_AND_HTTP_STATUS')

    def verify_work(self):
        actual = {r['path']:r['polygons'] for r in self.checks['geometry']['scene.topology']}
        expected = {k:len(v['topology'][0]) for k,v in self.initial['meshes'].items()}
        if actual != expected or len(self.native_calls) != 3 or self.bridge._tick is not self.original_tick:
            raise RuntimeError('HOST_ADMISSION_NOT_VERIFIED')

    def on_exit(self, *args):
        if hasattr(self, 'authority'):
            for client in self.clients:
                self.authority.revoke(client.principal.client_id)
            self.bridge.unregister_read_queue(self.engine)
        super().on_exit(*args)
        if hasattr(self,'directory'):
            self.directory.close()


def start(request):
    schedule(request, RegisteredHost)
