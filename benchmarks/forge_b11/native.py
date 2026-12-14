"""B1 native checks around a transactional write. Reads and all other edits are inherited unchanged."""
from maya_toolkit.code_mode.p031.reconciliation import digest
from maya_toolkit.code_mode.p031.registry import Denied
from maya_toolkit.code_mode.v1.b1.contract import ASSEMBLY, is_assembly, normalized, plan_digest
from maya_toolkit.code_mode.v1.b1.native import NativeB1, check_delta
from maya_toolkit.code_mode.v1.contract import require
from . import EDITION, transaction


def history(c):
    """Everything Maya reports about both queues without changing them. It has no Redo depth, and names may be empty."""
    return dict(undo_depth=c.undoInfo(q=True), undo_empty=bool(c.undoInfo(q=True, undoQueueEmpty=True)),
                undo_name=c.undoInfo(q=True, undoName=True),
                redo_empty=bool(c.undoInfo(q=True, redoQueueEmpty=True)), redo_name=c.undoInfo(q=True, redoName=True))


class NativeB11(NativeB1):
    def read(self, operation, args, owner):
        value = super().read(operation, args, owner)
        if operation == 'model.preview' and is_assembly(args):
            value['edition'] = EDITION
        return value

    def check_assembly(self, args):
        super().check_assembly(args)
        c = self.commands()
        require(transaction.ready(c), 'TRANSACTION_PLUGIN')
        # In a full bounded queue the depth cannot grow, so a registration could not be proven afterwards.
        require(c.undoInfo(q=True, infinity=True) or c.undoInfo(q=True) < c.undoInfo(q=True, length=True),
                'UNDO_QUEUE_FULL')

    def apply(self, args, rid, owner):
        if not is_assembly(args):
            return super().apply(args, rid, owner)
        c = self.commands()
        self.check_assembly(args)
        plan, group = normalized(args), self.groups['default']
        before = self.snapshot()
        start = digest(before)
        # Same last gate as B1. Nothing has reached Maya's command engine as a write yet.
        self.before_write(rid, start)
        dirty, queues = bool(c.file(q=True, modified=True)), history(c)

        def accept(work):
            """Runs inside doIt. Any exception here reverses the edit before Maya asks whether to record it."""
            for uid in work.uids:
                self.owned[uid] = owner
            transaction.touch()
            items = [self.verify_item(i, uid, owner) for i, uid in zip(plan['items'], work.uids, strict=True)]
            after = self.snapshot()
            check_delta(before, after, items, group)
            require(history(c) == queues, 'HISTORY_CHANGED')
            return dict(verified=True, edition=EDITION, kind=ASSEMBLY, plan_sha256=plan_digest(args), created=len(items),
                        objects=[dict(object=i['uid'], shape=i['shape'], observed=i['observed']) for i in items],
                        before=start, after=digest(after))

        work = transaction.Assembly(plan['items'], group, accept)
        try:
            transaction.run(c, work)
            if work.error:
                raise work.error
            now = history(c)
            # A scene change Maya cannot undo is not a success, and it is not safe to reverse behind its back.
            require(work.state == 'APPLIED' and work.retained and now['undo_depth'] == queues['undo_depth']+1,
                    'UNDO_NOT_REGISTERED')
        except BaseException as error:  # an interrupt inside doIt is reported the same way
            restored = work.state in ('NEW', 'REVERSED') and self.restored(c, work, start, dirty, queues)
            for uid in work.uids:
                self.owned.pop(uid, None)
            raise Denied('EDIT_REJECTED_ROLLED_BACK' if restored else 'ROLLBACK_UNCONFIRMED') from error
        self.undo_names.append(now['undo_name'])
        return dict(work.result, undo_chunk=now['undo_name'])

    def restored(self, c, work, start, dirty, queues):
        """Prove the original scene and both original queues. Any doubt returns False."""
        try:
            if bool(c.file(q=True, modified=True)) != dirty:
                c.file(modified=dirty)
            return (not any(c.ls(uid.upper()) for uid in work.uids) and digest(self.snapshot()) == start
                    and history(c) == queues)
        except Exception:
            return False
