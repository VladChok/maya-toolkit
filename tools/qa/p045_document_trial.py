"""One disposable Maya GUI, actual callbacks and stock loopback routes. Consent is simulated here only."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
from types import SimpleNamespace
import secrets
import statistics
import subprocess
import sys
import time
from unittest.mock import Mock,patch
from uuid import uuid4


def gui_worker():
    import maya.cmds as cmds
    import faulthandler
    import traceback
    room=Path(os.environ["FORGE_PRIVATE_DOCUMENT_TRIAL"])
    assert room.name.startswith("FORGE-P042-compat-") and Path(cmds.internalVar(userAppDir=True))==room/"profile"
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from p042_bridge import worker,write
    try:
        with (room/"python-fault.log").open("w") as diag:
            faulthandler.enable(diag)
            try:worker(room,document_trial=True)
            finally:faulthandler.disable()
    except BaseException as exc:
        (room/"trial-error.txt").write_text(traceback.format_exc(),encoding="utf-8")
        write(room/"result.json",dict(status="HOLD",reason=str(exc)[:180]))
    finally:
        cmds.evalDeferred(lambda:cmds.quit(force=True))


def exercise(arena,install,stock,bridge,service,fresh_import):
    import maya.cmds as cmds
    from maya.api import OpenMaya as om
    from PySide6 import QtCore
    import mesh_scout_recovery
    from forge_installation import read
    from forge_live import extension
    from forge_live.authority import ARGS,OP,Refused,digest
    from forge_live.client import send
    from forge_live.operator import wire,seal_host_closure

    assert Path(cmds.internalVar(userAppDir=True))==arena/"profile" and not cmds.about(batch=True)
    def safe():
        if (arena/"abort").exists():raise RuntimeError("PROTECTED_ENVIRONMENT_HOLD")
    def mark(name):
        with (arena/"trial-progress.txt").open("a",encoding="utf8") as f:f.write(name+"\n")
    def pump(seconds):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            safe()
            QtCore.QCoreApplication.processEvents()
            time.sleep(.008)
    def saved(path):
        safe()
        mark("rename "+path.name)
        cmds.file(rename=str(path))
        mark("save "+path.name)
        cmds.file(save=True,type="mayaAscii",force=True)
    scene=arena/"workspace/approved.ma"
    cmds.file(new=True,force=True)
    item=cmds.polyCube(name="FORGE_P045_fixture")[0]
    cmds.select(item)
    saved(scene)
    cfg=read(arena/"run.json")
    tools=install/"releases"/read(install/"state.json")["active"]["version"]/"tools"
    rec=bridge._STATE["receiver"]
    def receiver_identity():
        return (bridge._STATE["timer"],bridge._STATE["timer_callback"],bridge._tick,
                bridge._STATE["receiver"],rec.server.socket,service.server.socket)
    original=receiver_identity()
    original_handler=service.server.RequestHandlerClass
    expected_routes=dict(receiver="done",companion="PASS")
    assert stock()==expected_routes
    def grant(ext):
        safe()
        # Use the original installer interpreter and the normal atomic Operator publication.
        code=("import sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);"
              "from forge_live.operator import publish;print(publish(Path(sys.argv[2]),sys.argv[3]).name)")
        name=subprocess.check_output([cfg["python"],"-I","-B","-c",code,str(tools),str(install),ext.epoch],text=True).strip()
        folder=install/"sessions"/name
        meta=read(folder/"live.json")
        secret=secrets.token_hex(32)
        from maya.OpenMaya import MFileIO
        mark(f"select {Path(MFileIO.currentFile()).name}, tracked {Path(ext.path).name if ext.path else None}")
        assert wire(install,meta,"select",client="codex",client_hash=digest(secret))["state"]=="CONFIRM_IN_MAYA"
        try:ext.confirm(meta["pair"])
        except Refused:
            mark(f"refused: {ext.host.metadata()['state']}, reason {list(ext.host.closed)[-1:]}, tracked {ext.path}, current {MFileIO.currentFile()}")
            raise
        g=wire(install,meta,"heartbeat")
        assert g["state"]=="READ_ONLY"
        return folder,meta,secret,g["grant"]
    def command(ctx,action,rid):
        _,meta,secret,g=ctx
        msg=dict(action=action,id=rid,pair=meta["pair"],grant=g)
        if action=="submit":msg.update(op=OP,args=ARGS)
        return send(meta["peer"],"client",secret,msg)
    def closure(ext,ctx,reason):
        ext.tick()
        folder,meta,_,_=ctx
        assert seal_host_closure(folder,meta) and read(folder/"result.json")["reason"]==reason
        assert ext.host.metadata()["state"]=="DISCONNECTED" and ext.host.rows=={} and ext.host.pending is None
        try:command(ctx,"status",str(uuid4()))
        except Refused:pass
        else:raise AssertionError("Old grant still active")
    timers,removed,added_timers,measurements={},[],[],{}
    add=om.MTimerMessage.addTimerCallback
    remove=om.MMessage.removeCallback
    def track_timer(interval,callback):
        samples=[]
        def measured(*args):
            start=time.perf_counter()
            try:return callback(*args)
            finally:samples.append((time.perf_counter()-start)*1000)
        token=add(interval,measured)
        added_timers.append(token)
        timers[token]=samples
        return token
    def track_removal(token):
        remove(token)
        removed.append(token)
    cases=[]
    timer_api=Mock(wraps=om.MTimerMessage)
    timer_api.addTimerCallback=track_timer
    message_api=Mock(wraps=om.MMessage)
    message_api.removeCallback=track_removal
    native_api=SimpleNamespace(MTimerMessage=timer_api,MMessage=message_api,MSceneMessage=om.MSceneMessage,MEventMessage=om.MEventMessage)
    with patch.object(extension.Extension,"callback_api",return_value=native_api):
        # Partial registration after real timer/scene callbacks have been installed.
        with patch.object(extension.Extension,"show",side_effect=RuntimeError("fixture initialization interruption")):
            try:extension.enable(install)
            except RuntimeError as exc:assert str(exc)=="fixture initialization interruption"
            else:raise AssertionError("partial initialization expected")
        failed_timer=list(timers)[-1]
        assert removed.count(failed_timer)==1 and receiver_identity()==original and service.server.RequestHandlerClass is original_handler
        removed_before=len(removed)
        ext=extension.enable(install)
        assert extension.enable(install) is ext and ext.enabled
        ids=list(ext.callbacks)
        timer=ext.timer_id
        pump(1.3)
        assert len(timers[timer])>=3,("real Maya timer",len(timers[timer]))
        idle=list(timers[timer])
        assert statistics.median(idle)<15 and max(idle)<150
        measurements.update(idle_callbacks=len(idle),idle_median_ms=round(statistics.median(idle),3),idle_max_ms=round(max(idle),3))
        with ThreadPoolExecutor(1) as pool:
            ctx=grant(ext)
            document=ext.host.document
            cmds.file(save=True,type="mayaAscii")
            assert ext.host.grant==ctx[3] and ext.host.document==document
            rid=str(uuid4())
            assert command(ctx,"submit",rid)["state"]=="QUEUED"
            ext.tick()
            assert command(ctx,"status",rid)["state"]=="READY"
            reply=pool.submit(command,ctx,"take",rid)
            until=time.monotonic()+2
            while not reply.done() and time.monotonic()<until:pump(.02)
            assert reply.result(timeout=.5)==dict(state="DELIVERED",id=rid,summary=dict(selection_count=1))
            assert command(ctx,"take",rid)==dict(state="DELIVERED",id=rid)
            assert stock()==expected_routes
            ext.host.revoke_in_maya()
            closure(ext,ctx,"MAYA_REVOKE")
            cases.extend(["same_path_save","bounded_publication_once","owner_revoke"])
            for name,phase in (("rename_without_save","QUEUED"),("same_folder_save_as","READY"),
                               ("outside_save_as","READY"),("same_path_reopen","QUEUED"),("new_unsaved","QUEUED")):
                mark(name)
                if Path(cmds.file(q=True,sceneName=True))!=scene:cmds.file(str(scene),open=True,force=True,executeScriptNodes=False)
                ctx=grant(ext)
                rid=str(uuid4())
                assert command(ctx,"submit",rid)["state"]=="QUEUED"
                if phase=="READY":
                    ext.tick()
                    assert command(ctx,"status",rid)["state"]=="READY"
                if name=="same_folder_save_as":
                    pending=pool.submit(command,ctx,"take",rid)
                    until=time.monotonic()+1
                    while ext.host.publication is None and time.monotonic()<until:time.sleep(.005)
                    assert ext.host.publication is not None
                if name=="rename_without_save":
                    cmds.file(rename=str(arena/"workspace/renamed.ma"))
                    cmds.file(rename=str(scene))
                elif name=="same_folder_save_as":saved(arena/"workspace/saved-as.ma")
                elif name=="outside_save_as":saved(arena/"imports/outside.ma")
                elif name=="same_path_reopen":cmds.file(str(scene),open=True,force=True,executeScriptNodes=False)
                else:cmds.file(new=True,force=True)
                closure(ext,ctx,"DOCUMENT_REPLACED")
                if name=="same_folder_save_as":
                    try:pending.result(timeout=1)
                    except Refused:pass
                    else:raise AssertionError("unpublished take survived Save As")
                cases.append(name)
        mark("UI dismissal with pending read")
        cmds.file(str(scene),open=True,force=True,executeScriptNodes=False)
        ctx=grant(ext)
        nreads=[]
        with patch.object(ext,"read_count",side_effect=lambda:nreads.append(True)):
            assert command(ctx,"submit",str(uuid4()))["state"]=="QUEUED"
            cmds.deleteUI(ext.window,window=True)
            pump(.6)
            assert not ext.enabled and not nreads,("UI close",ext.enabled,ext.dismissing,len(nreads))
            ext.timer_hook(.15,0,None)
            assert not nreads
        closure(ext,ctx,"EXTENSION_REMOVED")
        assert Counter(removed[removed_before:])==Counter(ids) and not ext.callbacks,(ids,removed[removed_before:],ext.callbacks)
        ticks=len(timers[timer])
        measurements.update(total_timer_calls=ticks,trial_max_ms=round(max(timers[timer]),3))
        pump(.45)
        assert len(timers[timer])==ticks
        second=extension.enable(install,show=False)
        assert second.epoch!=ext.epoch
        removed_before=len(removed)
        second_ids=list(second.callbacks)
        extension.disable()
        extension.disable()
        assert Counter(removed[removed_before:])==Counter(second_ids)
        assert all(removed.count(key)>=added_timers.count(key) for key in timers) and receiver_identity()==original
        assert service.server.RequestHandlerClass is original_handler and stock()==expected_routes
        mesh_scout_recovery._verify_loaded_code(bridge._STATE,rec)
        _,fresh=fresh_import()
        assert fresh["status"]=="READY" and stock()==expected_routes
        assert not list((install/"settings/live-instances").glob("*/peer.json"))
    assert Path(cmds.file(q=True,sceneName=True))==scene
    return dict(cases=cases,approval="simulated in disposable GUI only",real_timer=measurements,
                timer_ids=list(timers),removed_once=True,partial_init_removed=True,ui_close_pending_reads=0,
                post_detach_timer_calls=0,repeated_disable=True,receiver_identity_preserved=True,
                stock_after_detach=stock(),fresh_import_after_detach=fresh["import_status"],maya_pid=os.getpid())
