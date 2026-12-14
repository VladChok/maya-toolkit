"""Extra QA observer for the disposable B1 Maya. Runs after the P01.1 native_hook, which stays in place."""
import json
from pathlib import Path
import sys


def queue(c):
    """Read-only. Maya exposes the Undo depth and the top names, but no Redo depth."""
    def ask(**flag):
        return c.undoInfo(q=True, **flag)
    return dict(enabled=ask(state=True), undo_empty=ask(undoQueueEmpty=True), undo_name=ask(undoName=True),
                undo_depth=c.undoInfo(q=True), redo_empty=ask(redoQueueEmpty=True),
                redo_name=ask(redoName=True), redo_depth=None)


def replay(c, state, save, chunk, rolled_back):
    """Redo and undo only the exact chunk of the failed request, and only on the unchanged rolled back scene."""
    q = rolled_back["queue"]
    if q["redo_empty"] or q["redo_name"] != chunk:
        return dict(status="NOT_REDOABLE")
    start = state()
    save("replay-before", start)
    if start != rolled_back:
        return dict(status="SKIPPED", reason="STATE_CHANGED_SINCE_ROLLBACK")
    c.redo()
    try:
        save("replay-redone", state())
    finally:
        if c.undoInfo(q=True, undoName=True) != chunk:
            raise RuntimeError("REPLAY_TOP_NOT_OWNED")
        c.undo()
        if c.file(q=True, modified=True) != start["full"]["modified"]:
            c.file(modified=start["full"]["modified"])
    undone = state()
    save("replay-undone", undone)
    return dict(status="REPLAYED" if undone == start else "NOT_RESTORED")


def block_input():
    """Consume physical input in this private Maya. Programmatic Qt events pass."""
    from PySide6 import QtCore, QtWidgets
    names = ("KeyPress", "KeyRelease", "ShortcutOverride", "Shortcut", "MouseButtonPress", "MouseButtonRelease",
             "MouseButtonDblClick", "MouseMove", "Wheel", "ContextMenu", "TabletPress", "TabletMove", "TabletRelease",
             "TouchBegin", "TouchUpdate", "TouchEnd", "NativeGesture", "DragEnter", "DragMove", "Drop")
    kinds = {getattr(QtCore.QEvent.Type, n): n for n in names}

    class InputFilter(QtCore.QObject):
        counts = {}

        def eventFilter(self, watched, event):
            name = kinds.get(event.type())
            if name is None or not event.spontaneous():
                return False
            self.counts[name] = self.counts.get(name, 0)+1
            event.accept()
            return True

    app = QtWidgets.QApplication.instance()
    blocker = InputFilter(app)
    app.installEventFilter(blocker)
    return blocker


def install(out):
    import maya.cmds as c
    from maya_toolkit.code_mode.p031.reconciliation import canonical
    from maya_toolkit.code_mode.v1.b1.contract import is_assembly
    from maya_toolkit.code_mode.v1.b1.host import ControlB1
    from maya_toolkit.code_mode.v1.b1.native import NativeB1
    from maya_toolkit.code_mode.v1.ui import FixtureHost

    folder = Path(out)/"probe"
    folder.mkdir()
    blocker = block_input()
    failed, submits = {}, []
    apply, handle, verify = NativeB1.apply, ControlB1.handle, FixtureHost.verify_work

    def save(name, value):
        with (folder/(name+".json")).open("x", encoding="utf8") as f:
            json.dump(value, f, sort_keys=True)

    def observed_apply(self, args, rid, owner):
        if not is_assembly(args):
            return apply(self, args, rid, owner)
        def state():
            return dict(queue=queue(c), full=self.snapshot())
        save("before", state())
        try:
            return apply(self, args, rid, owner)
        except Exception:
            after = state()
            save("after-rollback", after)
            failed.update(chunk="ForgeB1_"+rid, after=after, state=state)
            raise

    def observed_handle(self, name, envelope):
        reply = handle(self, name, envelope)
        if name == "submit":
            # Length of the body P04 read from the socket. Neither the body nor the ticket is kept.
            frame = sys._getframe(1)
            while frame and not (frame.f_code.co_name == "do_POST" and "raw" in frame.f_locals):
                frame = frame.f_back
            submits.append(dict(request_id=envelope["body"]["request_id"], operation=envelope["body"]["operation"],
                                received_bytes=len(frame.f_locals["raw"]) if frame else None,
                                canonical_bytes=len(canonical(envelope))))
        return reply

    def observed_verify(self):
        # The worker has ended and the grant is revoked. The stock hook then records final and after-undo.
        save("submits", submits)
        if failed:
            save("replay", replay(c, failed["state"], save, failed["chunk"], failed["after"]))
        verify(self)
        save("input", blocker.counts)

    NativeB1.apply, ControlB1.handle, FixtureHost.verify_work = observed_apply, observed_handle, observed_verify
