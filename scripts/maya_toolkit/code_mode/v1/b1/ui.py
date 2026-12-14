"""Opt-in B1 host. Only a manual `v1-session` in a disposable profile can start it."""
import time

from ...p033.ui import schedule
from ..contract import require
from ..install import save_new
from ..operator import acknowledge
from ..ui import FixtureHost
from . import EDITION
from .contract import CAPABILITIES
from .host import AuthorityB1, ControlB1, ExecutorB1
from .native import NativeB1
from .owner import GRANTS, MARKER, consume


class HostB1(FixtureHost):
    def make_engine(self, handlers):
        require(self.cfg['v1_mode'] == 'v1-session', 'MANUAL_SESSION_REQUIRED')
        self.native_fixture = NativeB1(self.scene_file, self.out, self.reader_bridge, self.oracle)
        # Same witnesses as B0: the original dispatcher, read snapshots and write exceptions.
        self.before_native = self.native_fixture.read
        self.apply_native = self.native_fixture.apply
        self.native_fixture.read = self.read_witness
        self.native_fixture.apply = self.write_witness
        return ExecutorB1(self.journal, self.baseline, self.native_fixture)

    def configure_host(self, before_bind, bound_port):
        super().configure_host(before_bind, bound_port)
        # A manual session has issued no ticket yet, so no request can reach the B0 authority being replaced.
        require(not self.clients and not self.authority.grants, 'PRISTINE_HOST_REQUIRED')
        self.authority = AuthorityB1(self.engine, self.cached_context, CAPABILITIES, directory=self.directory)
        self.routes.api = ControlB1(self.authority)
        pending = self.out/(MARKER+'.tmp')
        save_new(pending, dict(edition=EDITION))
        pending.replace(self.out/MARKER)
        self.log('b1_service_ready', edition=EDITION)

    def drop(self, client):
        self.authority.revoke_client(client.principal.client_id)
        (self.out/'codex-grant.private').unlink(missing_ok=True)

    def operator_loop(self):
        client = None
        while True:
            if client:
                with self.engine.lock:
                    if not self.authority.active(self.authority.grants.get(client.principal.client_id),
                                                 self.cached_context()):
                        self.drop(client)
                        client = None
            command = consume(self.out)
            if command:
                action, rid = command
                outcome = 'DONE'
                if action in GRANTS:
                    if client:
                        outcome = 'ACTIVE_GRANT'
                    else:
                        client = self.issue(GRANTS[action])
                        self.clients.append(client)
                        self.publish_grant(client)
                        self.log('b1_grant', action=action, client_id=client.principal.client_id)
                elif client:
                    self.drop(client)
                    client = None
                acknowledge(self.out, rid, outcome)
                if action == 'stop':
                    self.checks['session_closed'] = True
                    return
            time.sleep(.1)


def start(request):
    schedule(request, HostB1)
