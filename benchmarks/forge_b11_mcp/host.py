"""Gate around the reviewed B1.1 host, for one disposable `v1-session`.

It checks pins before and after the plug-in load, admits only assembly requests, holds the session when Undo or Redo of
an assembly fails, and lets shutdown undo only what ownership.py proves. It never unloads the plug-in, trusts a folder or clears history.
"""
from pathlib import Path

import maya_toolkit.code_mode as code_mode
from . import ADAPTER, MARKER, pins

RUNTIME = Path(code_mode.__file__).resolve().parent
BUNDLE = pins.verify(RUNTIME)  # before the first import of the code it covers

import forge_b11
pins.located(forge_b11)
from forge_b11 import EDITION, transaction
from forge_b11.ui import HostB11
from maya_toolkit.code_mode.p033.ui import schedule
from maya_toolkit.code_mode.v1.contract import require
from maya_toolkit.code_mode.v1.install import save_new
from .ownership import Ownership

MAYA_API = 20260300


def guard(engine):
    """Close the inherited operations for every client of this session, stop after a failed history step, and return the
    record of this session's own Undo entries."""
    submit, own, run = engine.submit, Ownership(engine), transaction.run

    def assembly_only(request, principal):
        with engine.lock:
            require(type(request) is dict and request.get('operation') in ('model.preview','model.apply')
                    and engine.assembly_request(request), 'ASSEMBLY_ONLY')
            return submit(request, principal)
    engine.submit = assembly_only

    def recorded(c, work):
        dirty = bool(c.file(q=True, modified=True))
        run(c, work)
        if work.state == 'APPLIED' and work.retained:
            own.record(c, work, dirty)
    transaction.run = recorded

    for name in ('undo','redo'):
        def step(work, real=getattr(transaction.Assembly, name), applied=name == 'redo'):
            try:
                real(work)
                if not own.moved(work, applied):
                    engine.held = True  # raising inside Maya's own Undo would only make it worse
            except BaseException:
                # Maya's queues are undefined from here on. Receipts stay readable, nothing else is admitted.
                engine.held = True
                raise
        setattr(transaction.Assembly, name, step)
    return own


def content(snapshot):
    return {k:v for k, v in snapshot.items() if k != 'modified'}


class HostB11Mcp(HostB11):
    def setup_plugin(self, cmds):
        require(cmds.about(apiVersion=True) == MAYA_API, 'MAYA_VERSION')
        pins.require(pins.verify(RUNTIME) == BUNDLE, 'adapter')
        super().setup_plugin(cmds)
        pins.require(pins.verify(RUNTIME) == BUNDLE, 'adapter')  # the plug-in file was read in between

    def make_engine(self, handlers):
        engine = super().make_engine(handlers)
        self.ownership = guard(engine)
        return engine

    def configure_host(self, before_bind, bound_port):
        super().configure_host(before_bind, bound_port)
        pending = self.out/(MARKER+'.tmp')
        save_new(pending, dict(adapter=ADAPTER, edition=EDITION, bundle=BUNDLE))
        pending.replace(self.out/MARKER)

    def verify_work(self):
        """Replaces the B0 shutdown, which trusts operation names. Any refusal closes Maya with HOLD and no further Undo."""
        import maya.cmds as c
        own = self.ownership
        try:
            require(not self.engine.held, 'HISTORY_UNPROVEN')
            self.save('modeling-after.json', self.oracle())
            require(self.bridge._tick is self.original_tick, 'ORIGINAL_TICK')
            own.unwind(c)
            # A foreign edit stays visible in the result, also when nothing of ours was left to undo.
            require(content(self.oracle()) == content(self.initial), 'SCENE_CHANGED')
        except BaseException as error:
            self.log('shutdown_hold', undone=own.undone, reason=str(error)[:200])
            raise
        if c.file(q=True, modified=True) != self.initial['modified']:
            c.file(modified=self.initial['modified'])
        self.log('verified_undo_sequence', chunks=own.undone)


def start(request):
    schedule(request, HostB11Mcp)
