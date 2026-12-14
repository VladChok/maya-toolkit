"""Opt-in B1.1 host for a manual `v1-session` in a disposable profile."""
from maya_toolkit.code_mode.p033.ui import schedule
from maya_toolkit.code_mode.v1.b1.ui import HostB1
from maya_toolkit.code_mode.v1.contract import require
from maya_toolkit.code_mode.v1.install import save_new
from . import EDITION, transaction
from .host import ControlB11, ExecutorB11
from .native import NativeB11

MARKER = 'b11-session.json'


class HostB11(HostB1):
    def setup_plugin(self, cmds):
        super().setup_plugin(cmds)
        transaction.load(cmds)  # before the fixture is saved and before any preservation interval

    def make_engine(self, handlers):
        require(self.cfg['v1_mode'] == 'v1-session', 'MANUAL_SESSION_REQUIRED')
        self.native_fixture = NativeB11(self.scene_file, self.out, self.reader_bridge, self.oracle)
        # Same witnesses as B0 and B1.
        self.before_native = self.native_fixture.read
        self.apply_native = self.native_fixture.apply
        self.native_fixture.read = self.read_witness
        self.native_fixture.apply = self.write_witness
        return ExecutorB11(self.journal, self.baseline, self.native_fixture)

    def configure_host(self, before_bind, bound_port):
        super().configure_host(before_bind, bound_port)
        # The worker that issues grants starts later, so no request can reach the B1 routes being replaced.
        self.routes.api = ControlB11(self.authority)
        pending = self.out/(MARKER+'.tmp')
        save_new(pending, dict(edition=EDITION))
        pending.replace(self.out/MARKER)


def start(request):
    schedule(request, HostB11)
