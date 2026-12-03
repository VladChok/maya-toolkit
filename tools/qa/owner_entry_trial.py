"""Run only on the private GUI main thread after the established two stock services start."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from uuid import uuid4


def exercise(room, install, bridge, service):
    import maya.cmds as cmds
    import maya.mel as mel
    from maya.api import OpenMaya as om
    from maya import OpenMayaUI
    from PySide6 import QtCore, QtWidgets
    from shiboken6 import wrapInstance
    from forge_live import extension
    from forge_live.windows import process_identity
    import mesh_scout_recovery
    from p042_bridge import hash_file
    harness = Path(__file__).resolve().parents[1] / "harness"
    sys.path.insert(0, str(harness))
    try:
        from owner_source import render
    finally:
        sys.path.remove(str(harness))
    assert Path(cmds.internalVar(userAppDir=True)).resolve() == room / "profile" and not cmds.about(batch=True)
    assert install.parts[-3:] == ("FORGE-Pilot-Stage", "apps", "FORGE")
    scene = room / "workspace/character-entry.ma"
    cmds.select(cmds.polyCube(name="PrivateOwnerFixture", ch=False)[0])
    cmds.file(rename=str(scene))
    cmds.file(save=True, type="mayaAscii")
    receiver = bridge._STATE["receiver"]
    identity = process_identity(os.getpid())
    parent = wrapInstance(int(OpenMayaUI.MQtUtil.mainWindow()), QtWidgets.QWidget)
    entry = harness / "owner_preview.py"

    def witness():
        return dict(path=cmds.file(q=True, sceneName=True), saved_hash=hash_file(scene),
                    dirty=cmds.file(q=True, modified=True), selection=tuple(om.MGlobal.getActiveSelectionList().getSelectionStrings()),
                    objects=tuple(cmds.ls(dag=True, long=True)), undo=tuple(cmds.undoInfo(q=True, **{k:True}) for k in
                    ("undoName", "redoName", "undoQueueEmpty", "redoQueueEmpty", "state", "length", "infinity")))

    def stock():
        return (receiver, bridge._STATE["generation"], bridge._tick, bridge._STATE["timer"], bridge._STATE["timer_callback"],
                receiver.server.socket, receiver.server.RequestHandlerClass, receiver.write_receipt, receiver._p04_companion,
                service.server.socket, service.server.RequestHandlerClass)

    def ticket(label, **overrides):
        facts = dict(site=str(install), scene=str(scene), scene_sha256=hash_file(scene), identity=identity,
                     expires=time.time()+180, nonce=str(uuid4()))
        facts.update(overrides)
        file = room / (label + ".mel")
        pin = render(entry, facts, file)
        return file, pin

    def source(file):
        # Maya's native MEL source dispatcher. No OS input, focus changes or emulated button clicks.
        mel.eval("source " + json.dumps(file.as_posix()) + ";")
        return parent.findChild(QtWidgets.QWidget, "forgeReviewedLivePreview")

    def dismiss(panel):
        panel.close()
        QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
        assert parent.findChild(QtWidgets.QWidget, "forgeReviewedLivePreview") is None

    original = witness()
    saved_stock = stock()
    old_sessions = set((install / "sessions").glob("live-*"))
    def preserved():
        after = witness()
        assert after == original, [k for k in after if after[k] != original[k]]
        assert stock() == saved_stock and receiver.thread.is_alive()
        assert set((install / "sessions").glob("live-*")) == old_sessions
        mesh_scout_recovery._verify_loaded_code(bridge._STATE, receiver)

    hashes = {}
    for label, invalid in (("wrong-target", dict(identity=dict(identity, pid=-1))), ("wrong-scene", dict(scene_sha256="0"*64)),
                           ("expired", dict(expires=0))):
        file, hashes[label] = ticket(label, **invalid)
        try:
            source(file)
        except RuntimeError:
            pass
        else:
            raise AssertionError(label)
        assert extension._installed is None and parent.findChild(QtWidgets.QWidget, "forgeReviewedLivePreview") is None
        preserved()
    file, hashes["cancel"] = ticket("cancel")
    panel = source(file)
    assert panel and extension._installed is None
    dismiss(panel)
    preserved()
    try:
        source(file)
    except RuntimeError:
        pass
    else:
        raise AssertionError("Cancelled invitation replayed")
    preserved()
    file, hashes["activate"] = ticket("activate")
    panel = source(file)
    assert panel and extension._installed is None
    facts = panel.findChildren(QtWidgets.QLabel)[0].text()
    assert str(os.getpid()) in facts and str(scene) in facts
    # Call the same controller method as the owner button, solely in this disposable process.
    panel.activate()
    ext = panel.owned
    assert ext is extension._installed and ext.path == str(scene) and ext.callbacks and ext.enabled
    assert not ext.host.rows and ext.host.pending is None and ext.host.grant is None and not ext.host.pair
    callbacks = len(ext.callbacks)
    dismiss(panel)
    assert extension._installed is None and not ext.enabled and not ext.callbacks and not ext.host.rows
    assert not (ext.folder/"peer.json").exists() and not (ext.folder/"panel.private").exists()
    preserved()
    return dict(status="PASS", maya_api=cmds.about(apiVersion=True), private_pid=os.getpid(), entry_sha256=hash_file(entry),
                owner_source_sha256=hash_file(harness / "owner_source.py"), target_bound_source_sha256=hashes,
                preview=facts, denied=["wrong-target","wrong-scene","expired","cancelled-replay"],
                cancel_before_activation=True, activate_then_abort=True, callbacks_installed=callbacks, callbacks_remaining=0,
                sessions_created=0, grants=0, reads=0, in_memory_preserved=sorted(original), stock_receiver_companion_preserved=True,
                saved_scene_sha256=original["saved_hash"])
