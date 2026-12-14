"""QA-only controls inside the disposable B1.1 Maya: user edits, Undo and Redo, two injected faults, observations."""
import json
from pathlib import Path

from . import transaction
from .native import history

FAULTS = ('second', 'verify')


class Controls:
    """Runs on the Maya main thread. `oracle` is the full host snapshot, `refresh` re-reads the scene revision."""
    def __init__(self, c, native, oracle, refresh):
        self.c, self.native, self.oracle, self.refresh = c, native, oracle, refresh
        self.fault, self.fired = None, 0
        self.floor = None
        place = transaction.Assembly.place
        controls = self

        def faulty(work, item):
            if controls.fault == 'second' and len(work.rows) == 1:
                controls.fired += 1
                raise RuntimeError('QA_INJECT_SECOND')
            place(work, item)
            if controls.fault == 'verify' and len(work.rows) == len(work.items):
                # Every object exists, then one is damaged, so the real verification has to reject it.
                controls.fired += 1
                om = transaction.api()
                om.MFnTransform(work.rows[0]['top']).setTranslation(om.MVector(9, 9, 9), om.MSpace.kTransform)
        self.original, transaction.Assembly.place = place, faulty

    def close(self):
        transaction.Assembly.place = self.original

    def observe(self):
        return dict(full=self.oracle(), history=history(self.c), fired=self.fired,
                    dispatched=list(self.native.undo_names))

    def seed(self):
        """Three user edits, two of them undone: both queues hold real user entries."""
        self.floor = dict(history(self.c), modified=bool(self.c.file(q=True, modified=True)))
        for axis, value in zip('XYZ', (1, 2, 3)):
            self.c.setAttr('P032_sphere.translate'+axis, value)
        self.c.undo()
        self.c.undo()

    def set_fault(self, value):
        if value not in (None, *FAULTS):
            raise ValueError('FAULT')
        self.fault = value

    def bare(self):
        """The command without a prepared transaction is a no-op and must leave no trace."""
        getattr(self.c, transaction.COMMAND)()

    def release(self):
        """Return to the fixture start through ordinary Undo only."""
        for _ in range(8):
            if history(self.c)['undo_depth'] == self.floor['undo_depth']:
                break
            self.c.undo()
        if bool(self.c.file(q=True, modified=True)) != self.floor['modified']:
            self.c.file(modified=self.floor['modified'])
        self.native.undo_names.clear()

    def call(self, name, value=None):
        if name == 'fault':
            self.set_fault(value)
        elif name in ('undo', 'redo'):
            getattr(self.c, name)()
        elif name in ('seed', 'bare', 'release'):
            getattr(self, name)()
        elif name != 'observe':
            raise ValueError('CONTROL')
        self.refresh()
        return self.observe()


def install(out):
    import maya.cmds as c
    from .ui import HostB11
    folder = Path(out)/'b11-qa'
    folder.mkdir()
    poll = HostB11.poll

    def controlled(self):
        request = folder/'request.json'
        if self.phase == 'WIRE' and self.worker.is_alive() and request.exists():
            data = json.loads(request.read_bytes())
            request.unlink()
            if not hasattr(self, 'b11_controls'):
                self.b11_controls = Controls(c, self.native_fixture, self.oracle, self.baseline)
            try:
                value = self.b11_controls.call(data['name'], data['value'])
            except Exception as error:
                value = dict(error=type(error).__name__+': '+str(error)[:300])
            pending = folder/('reply-'+data['id']+'.tmp')
            pending.write_text(json.dumps(value, sort_keys=True), encoding='utf8')
            pending.replace(folder/('reply-'+data['id']+'.json'))
        return poll(self)

    HostB11.poll = controlled
