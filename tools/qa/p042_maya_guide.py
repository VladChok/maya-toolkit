"""Owner-loaded Maya QA panel. It observes private fixtures and never sets selection."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time


def read(path):
    return json.loads(path.read_bytes())


def pin(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def onMayaDroppedPythonFile(*_):
    import maya.cmds as cmds
    import maya.OpenMayaUI as omui
    from PySide6 import QtCore, QtWidgets
    from shiboken6 import wrapInstance

    run = Path(__file__).resolve().parent
    arena = run.parent
    room = Path(os.environ["MAYA_APP_DIR"]).resolve().parent
    if (room.parent != arena or room.name not in ("A","B") or not arena.name.startswith("FORGE-P041-QA-")
            or not run.name.startswith("P042-") or hashlib.sha256(Path(__file__).read_bytes()).hexdigest()!=read(run/"session.json")["guide"]):
        raise RuntimeError("PRIVATE_FIXTURE_ONLY")
    peer = read(room/"target.json")
    if (peer != read(run/"session.json")["peers"][room.name] or os.getpid()!=peer["target"]["pid"]
            or Path(cmds.internalVar(userAppDir=True)).resolve()!=room/"profile"
            or Path(sys.modules["forge_live.native"].__file__).resolve().parent!=room/"vendor"):
        raise RuntimeError("PRIVATE_INSTANCE_CHANGED")
    window_id = "forgeP042OwnerGuide"
    if cmds.window(window_id,exists=True):
        cmds.showWindow(window_id)
        return
    folder = run/room.name
    def receipt(name, **values):
        path=folder/(name+".json")
        if path.exists():
            return
        temp=path.with_suffix(".pending")
        temp.write_text(json.dumps(dict(t_ns=time.monotonic_ns(),**values)),encoding="utf-8")
        temp.replace(path)
    def find_control(kind,method,label):
        items=[c for c in (cmds.lsUI(type=kind,long=True) or []) if method(c,query=True,label=True).startswith(label)]
        if len(items)!=1:raise RuntimeError("PRIVATE_PANEL_CONTROLS")
        return items[0]
    revoke=find_control("button",cmds.button,"Отозвать доступ")
    audit=find_control("checkBox",cmds.checkBox,"Сверить сохранность")
    state_label=next(c for c in cmds.lsUI(type="text",long=True) if c.startswith(revoke.rsplit("|",1)[0]+"|") and
                     cmds.text(c,query=True,label=True).startswith(("Доступ закрыт","Сверьте код","Чтение разрешено")))
    click=wrapInstance(int(omui.MQtUtil.findControl(revoke)),QtWidgets.QPushButton)
    win=cmds.window(window_id,title="FORGE P04.2 · "+room.name,sizeable=True,widthHeight=(510,170))
    cmds.columnLayout(adjustableColumn=True,rowSpacing=8)
    text=cmds.text(label="Для начала нажмите кнопку ниже.",align="left",wordWrap=True,height=74)
    note=cmds.text(label="",align="left",wordWrap=True,height=36)
    context={"stage":None,"last_view":None,"current":None,"base":None}
    def stage():
        return read(folder/"step.json") if (folder/"step.json").exists() else {}
    def granted(step):
        line=cmds.text(state_label,query=True,label=True)
        return bool(step.get("code") and line.startswith("Чтение разрешено") and line.strip().endswith(step["code"]))
    def observed():
        # The native oracle is independent of the reader's MGlobal API. Only
        # known fixture transform names are compared. No names leave this UI.
        return cmds.ls(selection=True,long=True) or []
    def saved_hash():
        file=room/"workspace/Test.ma"
        if Path(cmds.file(query=True,sceneName=True)).resolve()!=file:
            raise RuntimeError("PRIVATE_DOCUMENT_CHANGED")
        return hashlib.sha256(file.read_bytes()).hexdigest()
    def camera_pin():
        shapes=cmds.ls(type="camera",long=True) or []
        transforms=cmds.listRelatives(shapes,parent=True,fullPath=True) or []
        return pin({p:cmds.xform(p,query=True,worldSpace=True,matrix=True) for p in transforms})
    def moved_pin():
        return pin(cmds.xform("|pCube1",query=True,worldSpace=True,matrix=True))
    def verify(*_):
        s=stage()
        if not s or s["id"]=="start":
            receipt("owner-start")
            return
        if s["id"]=="after":
            if cmds.text(state_label,query=True,label=True).startswith("Доступ закрыт") and context.get("saved") and saved_hash()!=context["saved"]:
                receipt("after",saved_changed=True)
            else:cmds.text(note,edit=True,label="Передвиньте куб и сохраните тот же Test.ma клавишами Ctrl+S.")
            return
        if s["id"] not in ("b3","a0","a1","a2","a_clear","b_final") or not granted(s):
            return
        selected=observed()
        if set(selected)!=set(s["expected"]) or len(selected)!=len(s["expected"]):
            cmds.text(note,edit=True,label="Сейчас выделено записей: "+str(len(selected))+". Проверьте выделение в Outliner.")
            return
        facts={}
        if s["id"]=="a0":
            context["base"]=(saved_hash(),moved_pin(),camera_pin())
        if s["id"]=="a1":
            now=(saved_hash(),moved_pin(),camera_pin())
            if not context["base"]:
                return
            checks=[a!=b for a,b in zip(context["base"],now)]
            facts=dict(save_changed=checks[0],transform_changed=checks[1],camera_changed=checks[2],
                       clean_after_save=not cmds.file(query=True,modified=True))
            if not all(facts.values()):
                missing=[label for label,test in zip(("Ctrl+S","перемещение куба","поворот вида","сохранение последних правок"),facts.values()) if not test]
                cmds.text(note,edit=True,label="Осталось: "+", ".join(missing))
                return
        if s["id"]=="a_clear":context["saved"]=saved_hash()
        cmds.checkBox(audit,edit=True,value=True)
        receipt("observe-"+s["id"],count=len(selected),selection_sha256=pin(selected),**facts)
        cmds.text(note,edit=True,label="Проверка идёт. Подождите следующей подсказки.")
    action=cmds.button(label="Начать проверку",command=verify,height=30)
    def revoked(*_):
        s=stage()
        if s.get("id")=="revoke":
            receipt("owner-revoke-click",stage="revoke")
    click.clicked.connect(revoked)
    def render():
        if not cmds.window(window_id,exists=True):
            timer.stop()
            try:click.clicked.disconnect(revoked)
            except RuntimeError:pass
            return
        s=stage()
        if not s:return
        if s!=context["last_view"]:
            context["last_view"]=s
            cmds.text(text,edit=True,label=s["text"])
            cmds.text(note,edit=True,label="")
            enabled=s["id"] in ("start","a0","a1","a2","a_clear","b3","b_final","after")
            cmds.button(action,edit=True,enable=enabled,label="Начать проверку" if s["id"]=="start" else "Сверить шаг")
        if (folder/"owner-start.json").exists() and s["id"]=="start":
            cmds.text(note,edit=True,label="Запрос принят. Ожидайте код.")
    timer=QtCore.QTimer(wrapInstance(int(omui.MQtUtil.findWindow(win)),QtWidgets.QWidget))
    timer.setInterval(250)
    timer.timeout.connect(render)
    timer.start()
    cmds.showWindow(win)
    render()
