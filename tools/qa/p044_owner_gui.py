"""Owner smoke inside an explicitly launched disposable interactive Maya."""
import json
import os
from pathlib import Path
import secrets
import sys


def start(room):
    import maya.cmds as cmds
    from maya import OpenMayaUI
    from PySide6 import QtCore,QtWidgets
    from shiboken6 import wrapInstance
    assert not cmds.about(batch=True) and room.name.startswith("FORGE-P042-compat-")
    profile=Path(cmds.internalVar(userAppDir=True)).resolve()
    assert profile==room/"profile"==Path(os.environ["MAYA_APP_DIR"]) and not cmds.file(query=True,sceneName=True)
    info=json.loads((room/"run.json").read_bytes())
    root=Path(info["live_install"])
    assert root.parts[-3:]==("FORGE-Pilot-Stage","apps","FORGE")
    edition=root/"releases"/json.loads((root/"state.json").read_bytes())["active"]["version"]
    sys.path[:0]=[str(room/"profile/scripts"),str(room/"runtime"),str(edition/"tools")]
    import mesh_scout_maya as bridge
    import mesh_scout_recovery
    import adapter
    from runner import PinnedForge
    from forge_installation import sha,write
    from forge_live.extension import enable,disable
    assert Path(bridge.__file__).resolve()==room/"profile/scripts/mesh_scout_maya.py"
    assert Path(adapter.__file__).resolve()==room/"runtime/adapter.py"
    for folder,key in ((room/"profile/scripts","receiver_pins"),(room/"runtime","runtime_pins")):
        assert all(sha(folder/name)==pin for name,pin in info[key].items())
    cfg=json.loads((room/"host.json").read_bytes())
    assert Path(cfg["dependencies"]) in [Path(p) for p in os.environ["PYTHONPATH"].split(os.pathsep) if p]
    bridge.PORT,bridge.PAIR,bridge.ORIGINALS=0,room/"owner-pair.private",room/"imports"
    write(bridge.PAIR,dict(origin="chrome-extension://"+"a"*32,token=secrets.token_hex(32)))
    bridge.start(show_ui=False)
    rec=bridge._STATE["receiver"]
    runner=PinnedForge(release_root=room/"rc02",import_root=room/"imports",config=room/"host.json",
        config_sha256=info["host_pin"],python=info["python"],python_sha256=info["python_pin"],qa_output=room/"forge")
    service=adapter.attach(rec,runner,port=0)
    original=bridge._tick,service.server.RequestHandlerClass,rec.server.socket
    cmds.workspace(str(room/"workspace"),openWorkspace=True)
    cube=cmds.polyCube(name="FORGE_owner_test")[0]
    cmds.select(cube)
    scene=room/"workspace/FORGE-owner-smoke.ma"
    cmds.file(rename=str(scene))
    cmds.file(save=True,type="mayaAscii")
    saved=sha(scene)
    ext=enable(root)
    from PIL import ImageGrab
    assert Path(ImageGrab.__file__).parent==Path(cfg["dependencies"])/"PIL"
    owner=wrapInstance(int(OpenMayaUI.MQtUtil.findWindow(ext.window)),QtWidgets.QWidget)
    hwnd=int(owner.winId())
    def photo(label):
        img=ImageGrab.grab(window=hwnd)
        if img.width>80 and img.height>50:
            img.save(room/("owner-"+label+".png"))
    write(room/"interactive-ready.json",dict(pid=os.getpid(),epoch=ext.epoch,scene_sha256=saved,hwnd=hwnd))
    timer=QtCore.QTimer(owner)
    seen=set()
    def observe():
        state=ext.host.metadata()
        phase=state["state"]
        if phase not in seen and phase in ("CONFIRM_IN_MAYA","READ_ONLY"):
            seen.add(phase)
            photo(phase)
            write(room/(phase+".json"),dict(pair=state["pair"],label=cmds.text(ext.label,query=True,label=True)))
        if (room/"abort").is_file():
            timer.stop()
            disable()
        elif ext.host.closed and ext.host.closed[-1][1]=="MAYA_REVOKE" and (room/"owner-read.json").is_file():
            pair=json.loads((room/"owner-read.json").read_bytes())["pair"]
            if not (root/"sessions"/("live-"+pair)/"result.json").is_file():
                return
            timer.stop()
            photo("revoked")
            label=cmds.text(ext.label,query=True,label=True)
            disable()
            mesh_scout_recovery._verify_loaded_code(bridge._STATE,rec)
            assert original==(bridge._tick,service.server.RequestHandlerClass,rec.server.socket)
            assert cmds.objExists(cube) and Path(cmds.file(query=True,sceneName=True))==scene and sha(scene)==saved
            write(room/"owner-finished.json",dict(pid=os.getpid(),reason="MAYA_REVOKE",scene_sha256=saved,
                unregistered=True,bridge_preserved=True,scene_open=True,label=label))
    timer.timeout.connect(observe)
    timer.start(150)


def deferred():
    import traceback
    room=Path(os.environ["FORGE_P044_OWNER_ROOM"])
    try:
        start(room)
    except Exception:
        (room/"owner-error.txt").write_text(traceback.format_exc(),encoding="utf-8")
        raise
