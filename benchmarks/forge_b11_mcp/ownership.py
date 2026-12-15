"""Which Undo entries belong to this session, and the only place where shutdown may reverse them.

Operation names prove nothing: the reviewed native run returned empty ones. Position does. In an unbounded queue a
registered entry keeps its depth until it is undone or the whole history is cleared, so "still applied, history not
released, depth unchanged" means that it is the top entry. The scene fingerprint is an independent second witness.
"""
from types import SimpleNamespace
import weakref

from forge_b11 import transaction
from forge_b11.native import history
from maya_toolkit.code_mode.p031.reconciliation import digest
from maya_toolkit.code_mode.v1.contract import require


class Ownership:
    def __init__(self, engine):
        self.engine, self.native = engine, engine.native
        self.entries, self.undone = [], 0

    def record(self, c, work, dirty):
        """Right after Maya kept the command, in the same main-thread call."""
        now = history(c)
        # Only the history keeps the transaction alive. A dead reference means that Maya released the entry.
        self.entries.append(SimpleNamespace(work=weakref.ref(work), applied=True, depth=now['undo_depth'],
                                            name=now['undo_name'], dirty=dirty, before=work.result['before'],
                                            after=work.result['after']))

    def moved(self, work, applied):
        """An Undo or Redo finished. False for a transaction this session never recorded."""
        for entry in self.entries:
            if entry.work() is work:
                entry.applied = applied
                return True
        return False

    def proven(self, c):
        """Return the applied entries, oldest first, or refuse. Nothing is changed here.

        All of them must lie directly on each other at the top, so a foreign entry in between stops the first Undo too.
        """
        require(not self.engine.held and len(self.entries) == len(self.native.undo_names), 'HISTORY_UNPROVEN')
        applied = [e for e in self.entries if e.applied]
        if not applied:
            return applied
        require(transaction.ready(c), 'TRANSACTION_PLUGIN')
        # A bounded queue drops old entries, then the same depth can belong to somebody else.
        require(c.undoInfo(q=True, infinity=True), 'UNDO_QUEUE_BOUNDED')
        works, now = [e.work() for e in applied], history(c)
        require(all(w is not None and w.state == 'APPLIED' for w in works)
                and [e.depth for e in reversed(applied)] == [now['undo_depth']-i for i in range(len(applied))]
                and applied[-1].name == now['undo_name']
                and all(old.after == new.before for old, new in zip(applied, applied[1:]))
                and applied[-1].after == digest(self.native.snapshot()), 'HISTORY_NOT_OWNED')
        return applied

    def unwind(self, c):
        """Undo the owned entries. The complete proof is repeated before every step, the effect is checked after it."""
        try:
            while applied := self.proven(c):
                entry = applied[-1]
                c.undo()
                self.undone += 1
                require(not self.engine.held and not entry.applied and history(c)['undo_depth'] == entry.depth-1
                        and digest(dict(self.native.snapshot(), modified=entry.dirty)) == entry.before,
                        'UNDO_RESULT_UNPROVEN')
        except BaseException:
            self.engine.held = True
            raise
