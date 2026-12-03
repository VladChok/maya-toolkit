"""Drive the installed Operator widgets, stock lifecycle commands and offline Codex client."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
import tkinter as tk
import tomllib
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--stage",type=Path,required=True)
parser.add_argument("--trial",type=Path,required=True)
parser.add_argument("--previous-kit",type=Path,required=True)
parser.add_argument("--crash",action="store_true",help=argparse.SUPPRESS)
args=parser.parse_args()
out=args.trial.resolve()
stage=json.loads(args.stage.read_bytes())
verifier=Path(__file__).resolve().parents[1]/"forge_verify_kit.py"
root=Path(stage["root"])
assert root.parts[-3:]==("FORGE-Pilot-Stage","apps","FORGE")
arena=Path((out/"private-path.txt").read_text())
edition=root/"releases"/stage["active"]["version"]
sys.path[:0]=[str(edition/"tools"),str(edition/"scripts"),str(root)]
import forge_installation as base
from forge_live.operator import Connection,peers,detach
from forge_live.client import Reader,send
from forge_live.authority import Refused,ARGS,digest
from forge_client_builds import STABILITY,builds
from maya_toolkit.code_mode.p039.client import CodexClient
from forge_operator import Operator,overview
from forge_pilot_setup import site_lock
from PIL import ImageGrab

def read(p):return json.loads(p.read_bytes())
def check(cmd):
    p=subprocess.run(cmd,capture_output=True,timeout=35)
    err=json.loads(p.stdout)
    assert p.returncode and err["state"]=="HOLD",err
    return err["reason"]

def gates(folder):
    py=[sys.executable,"-I","-B"]
    cli=py+[str(root/"forge_installation.py"),"--root",str(root)]
    setup=py+[str(root/"forge_pilot_setup.py"),"--root",str(root)]
    old=args.previous_kit.resolve()
    a=["--kit",str(old),"--sha256",base.sha(old)]
    ext=py+[str(verifier)]
    state=base.read(root/"state.json")
    registry=base.site_record(root)
    answers={}
    for name,cmd in {
        "original_direct_rollback":cli+["rollback"],
        "original_cmd_rollback":[str(root/"FORGE.cmd"),"rollback"],
        "raw_install":cli+["install"],"raw_update":cli+["update"],
        "installed_kit_install":setup+["install",*a],
        "installed_uninstall":setup+["uninstall"],
        "old_external_install":ext+["install","--root",str(root),*a],
        "old_external_uninstall":ext+["uninstall","--root",str(root),*a],
        "old_external_restore":ext+["restore","--root",str(root),*a,"--receipt",str(root.parent/"absent"),"--receipt-sha256","0"*64],
        "old_recover_cannot_seal":cli+["recover","--session",folder.name],
        "old_stop_cannot_adopt":cli+["stop","--session",folder.name],
    }.items():
        answers[name]=check(cmd)
    assert answers["original_direct_rollback"]=="PILOT_BUSY" and answers["old_external_install"]=="PILOT_BUSY",answers
    assert base.read(root/"state.json")==state and base.site_record(root)==registry and not (folder/"result.json").exists()
    return answers

def codex(profile,cfg):
    job=out/"codex"
    job.mkdir()
    client=CodexClient(job,Path(profile["args"][-2]),build=builds(STABILITY)["codex"],stdio_args=profile["args"])
    try:
        names=client.connect(job,required_tools=("forge_inspect",))
        assert [d["name"] for d in names]==["forge_inspect"]
        rid=str(uuid4())
        reply=json.loads(client.call(dict(name="forge_inspect",arguments={**ARGS,"request_id":rid})))
        assert reply["state"]=="DELIVERED" and reply["id"]==rid and reply["summary"]["selection_count"]==read(arena/"registered.json")["count"]
        assert read(cfg.parent/("read-"+rid+".json"))["state"]=="DELIVERED"
        peer=read(cfg)
        wrong={**peer["peer"],"target":{**peer["peer"]["target"],"epoch":str(uuid4())}}
        try:send(wrong,"client",peer["secret"],dict(action="status",id=rid,pair=peer["pair"],grant=peer["grant"]))
        except Refused as e:assert str(e)=="BINDING"
        else:raise AssertionError("wrong epoch accepted")
        return dict(tool=names[0]["name"],state=reply["state"],count=reply["summary"]["selection_count"],
                    request_id=rid,version=client.version,wrong_epoch="BINDING",installed_entry=True)
    finally:client.close()

def snap(window,name):
    import ctypes
    for _ in range(35):
        window.update()
        hwnd=ctypes.windll.user32.GetParent(window.winfo_id())
        image=ImageGrab.grab(window=hwnd)
        if image.width>300 and image.height>120 and len(image.getcolors(2000000) or [])>80:
            image.save(out/(name+".png"))
            return
        time.sleep(.1)
    raise RuntimeError("QA_WINDOW_NOT_RENDERED")

def run():
    assert base.edition(root,base.read(root/"state.json")["active"])==edition
    window=tk.Tk()
    app=Operator(window,root)
    window.update()
    def until(predicate,timeout=35):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            window.update()
            if predicate():return
            time.sleep(.06)
        raise TimeoutError(getattr(predicate,"__name__","ui"))
    pool=ThreadPoolExecutor(1)
    def future(fn,*args):
        task=pool.submit(fn,*args)
        until(task.done,90)
        return task.result()
    report={}
    try:
        until(lambda:(arena/"registered.json").exists(),190)
        app.btn["live"].invoke()
        ui=app.live_panel
        assert len(ui.targets)==1 and ui.target.current()==0
        ui.connect.invoke()
        assert ui.connection and "Подтвердите" in ui.status.get(),ui.status.get()
        cli=[sys.executable,"-I","-B",str(root/"forge_installation.py"),"--root",str(root),"rollback"]
        report["reserved_before_confirmation"]=check(cli)
        assert report["reserved_before_confirmation"]=="SESSION_ACTIVE_OR_HELD"
        (arena/("approve-"+ui.pair)).touch()
        until(lambda:ui.copy.instate(["!disabled"]))
        ui.copy.invoke()
        profile=tomllib.loads(window.clipboard_get())["mcp_servers"]["forge_live"]
        assert Path(profile["args"][-2]).is_relative_to(edition)
        cfg=Path(profile["args"][-1])
        app.received(overview(root,base.read(root/"state.json")))
        assert all(app.btn[k].instate(["disabled"]) for k in ("update","rollback"))
        snap(ui.window,"live-read")
        report["cli_active"]=future(gates,ui.connection.folder)
        report["gui_update_rollback_disabled"]=True
        report["codex"]=future(codex,profile,cfg)
        previous=ui.connection
        ui.stop.invoke()
        assert not cfg.exists() and not ui.pair,ui.status.get()
        window.update()
        snap(ui.window,"live-detached")
        report["detached"]=read(cfg.parent/"result.json")["reason"]
        from forge_live.operator import wire
        try:wire(root,previous.meta,"select",client="codex",client_hash=digest(previous.secret))
        except Refused as exc:report["late_select_after_detach"]=str(exc)
        assert report["late_select_after_detach"]=="FENCED"
        ui.close()
        # A separately started test controller exits without running any cleanup.
        child=subprocess.Popen([sys.executable,"-I","-B",__file__,*sys.argv[1:],"--crash"],creationflags=subprocess.CREATE_NO_WINDOW)
        until(lambda:child.poll() is not None,45)
        assert child.returncode==19,child.returncode
        pair=read(out/"crash.json")["pair"]
        folder=root/"sessions"/("live-"+pair)
        cli=[sys.executable,"-I","-B",str(root/"forge_installation.py"),"--root",str(root),"rollback"]
        report["immediately_after_loss"]=check(cli)
        assert report["immediately_after_loss"]=="PILOT_BUSY"
        until(lambda:(folder/"host-closed.json").exists(),24)
        report["after_proven_expiry_before_reconcile"]=check(cli)
        assert report["after_proven_expiry_before_reconcile"]=="SESSION_ACTIVE_OR_HELD"
        app.btn["live"].invoke()
        recovery=app.live_panel
        assert recovery.pair==pair and "неизвестен" in recovery.status.get()
        snap(recovery.window,"live-recovery")
        recovery.stop.invoke()
        assert not recovery.pair and read(folder/"result.json")["reason"]=="HEARTBEAT_LOST"
        lost=read(out/"crash.json")["request_id"]
        assert read(folder/("read-"+lost+".json"))["state"]=="UNKNOWN" and not (folder/"reader.private.json").exists()
        report["crash_recovery"]="HEARTBEAT_LOST"
        recovery.refresh()
        recovery.connect.invoke()
        pair=recovery.pair
        (arena/("approve-"+pair)).touch()
        until(lambda:recovery.copy.instate(["!disabled"]))
        old=read(recovery.connection.folder/"reader.private.json")
        (arena/"replace-document").touch()
        until(lambda:(arena/"document-replaced.json").exists() and recovery.pair is None)
        try:Reader(old).wire("status",str(uuid4()))
        except Refused as e:report["previous_document"]=str(e)
        assert report["previous_document"]=="CLIENT_AUTH"
        until(lambda:(root/"sessions"/("live-"+pair)/"host-closed.json").is_file())
        rollback=subprocess.run(cli,capture_output=True,check=True)
        assert json.loads(rollback.stdout)["active"]==stage["previous"]
        reinstall=subprocess.run([sys.executable,"-I","-B",str(verifier),"install","--root",str(root),
                            "--kit",stage["kit"],"--sha256",stage["kit_sha256"]],capture_output=True,check=True)
        assert json.loads(reinstall.stdout)["active"]==stage["active"]
        assert peers(root)==[],"STALE_REGISTRATION_AFTER_REACTIVATION"
        assert read(folder/("read-"+lost+".json"))["state"]=="UNKNOWN"
        report["rollback_reactivate"]=dict(restored=stage["previous"],reactivated=stage["active"],
               stale_registration_refused=True,unknown_receipt_preserved=True)
        (arena/"reregister").touch()
        until(lambda:(arena/"reregistered.json").is_file())
        recovery.refresh()
        recovery.connect.invoke()
        pair=recovery.pair
        active_folder=recovery.connection.folder
        (arena/("approve-"+pair)).touch()
        until(lambda:recovery.copy.instate(["!disabled"]))
        assert (active_folder/"reader.private.json").exists()
        (arena/"fresh-import-active").touch()
        until(lambda:(arena/"fresh-import-done.json").exists(),180)
        with site_lock(active_folder):
            (arena/"remove-active").touch()
            # Model the real controller mutex held across an HTTP call. Do
            # not run the GUI timer until the native owner has finished.
            limit=time.monotonic()+8
            while not (arena/"removed-active.json").exists() and time.monotonic()<limit:
                time.sleep(.04)
            assert read(arena/"removed-active.json")==dict(pair=pair,hooks_restored=True)
            assert read(active_folder/"host-closed.json")["reason"]=="EXTENSION_REMOVED"
            assert not (active_folder/"reader.private.json").exists()
        until(lambda:recovery.pair is None)
        assert read(active_folder/"result.json")["reason"]=="EXTENSION_REMOVED" and not peers(root)
        report["remove_during_controller_lock"]=dict(reason="EXTENSION_REMOVED",hooks_restored=True,
            credential_removed=True,closed_in_operator=True)
        (arena/"finish").touch()
        (out/"operator-result.json").write_text(json.dumps(report,indent=2))
    finally:
        app.close()
        pool.shutdown(wait=False)

if args.crash:
    conn=Connection(root,peers(root)[0]["target"]["epoch"])
    (arena/("approve-"+conn.pair)).touch()
    for _ in range(50):
        if conn.heartbeat()=="READ_ONLY":break
        time.sleep(.12)
    else:raise TimeoutError("crash setup")
    # The real host accepts this real read, then the separate controller dies
    # before collecting a result. The installed writer has reserved its ID.
    from forge_live.mcp_entry import LoggedReader
    class Interrupted(LoggedReader):
        def wire(self,action,rid,**fields):
            result=super().wire(action,rid,**fields)
            if action=="submit":
                import os
                os._exit(19)
            return result
    rid=str(uuid4())
    base.write(out/"crash.json",dict(pair=conn.pair,request_id=rid))
    Interrupted(read(conn.folder/"reader.private.json"),conn.folder).action("scene.inspect",ARGS,rid)
else:
    try:run()
    except BaseException:
        (arena/"abort").touch()
        raise
