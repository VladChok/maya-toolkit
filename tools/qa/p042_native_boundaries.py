"""Native timing qualification in a separate disposable Maya interpreter with one guarded socket."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time
from uuid import uuid4

REPO=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(REPO/"tools"),str(REPO/"scripts")]
from forge_live.authority import ARGS, HARD, HEARTBEAT, LOSS, OP, LiveRead, Refused, digest
from forge_live.client import send
from forge_live.windows import process_identity


def save(file, obj):
    pending=file.with_suffix(".pending")
    pending.write_text(json.dumps(obj,indent=2))
    pending.replace(file)


def start(stage,out):
    from code_mode_p032b_stage import private_environment,validate
    from forge_installation import local_pilot,plain
    from forge_pilot_setup import private_directory
    from forge_live.private_copy import copied_sources
    validate(stage)
    root=local_pilot().parent/("FORGE-P042-timing-"+uuid4().hex)
    private_directory(root)
    for d in ("profile","temp","workspace","imports"):(root/d).mkdir()
    copied_sources(Path.home()/"Documents/maya/2026/scripts",local_pilot().parent/"MeshScout/forge-p04/p04",root/"vendor")
    exe=plain(stage/"bin/mayapy.exe")
    out.mkdir(exist_ok=False,parents=True)
    (out/"private-path.txt").write_text(str(root))
    env=private_environment(stage,root)
    with (root/"log.txt").open("wb") as log:
        proc=subprocess.run([str(exe),"-B",str(Path(__file__).resolve()),"worker",str(root)],
                 env=env,cwd=root/"workspace",stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    report=json.loads((root/"report.json").read_bytes())
    save(out/"result.json",report)
    if proc.returncode or report["state"]!="PASS":raise RuntimeError(report.get("reason","NATIVE_BOUNDARY_HOLD"))


def native(root, report):
    import sitecustomize
    import maya.standalone
    assert sitecustomize.FORGE_BIND_GUARD and root.name.startswith("FORGE-P042-timing-")
    assert Path(os.environ["MAYA_APP_DIR"]).resolve()==root/"profile"
    maya.standalone.initialize(name="python")
    import maya.api.OpenMaya as om
    import maya.cmds as cmds
    assert cmds.about(batch=True) and Path(cmds.internalVar(userAppDir=True)).resolve()==root/"profile"
    sys.path.insert(0,str(root/"vendor"))
    import adapter
    from mesh_scout_receiver import Receiver
    rec=Receiver("chrome-extension://"+"a"*32,secrets.token_hex(32),port=0,import_root=root/"imports")
    identity=process_identity(os.getpid())
    peer=dict(target=identity,port=rec.server.server_port)
    panel_key=secrets.token_hex(32)
    host=LiveRead(identity,panel_key,lambda:rec.thread.is_alive())
    svc=adapter.attach(rec,None,port=0,live=host)
    assert svc.server is rec.server
    callbacks=[om.MEventMessage.addEventCallback("SelectionChanged",lambda *_:host.selection_changed())]
    for event,ready in ((om.MSceneMessage.kBeforeOpen,False),(om.MSceneMessage.kAfterOpen,True)):
        callbacks.append(om.MSceneMessage.addCallback(event,lambda *_,ready=ready:host.replace_document(ready)))
    pause_reply=threading.Event()
    published=threading.Event()
    release=threading.Event()
    old=rec.server.RequestHandlerClass
    class TimedReply(old):
        def reply(self,code,value):
            if pause_reply.is_set() and "summary" in value:
                published.set()              # live.client returned under the grant lock
                if not release.wait(2):raise TimeoutError("TEST_GATE_TIMEOUT")
            return super().reply(code,value)
    rec.server.RequestHandlerClass=TimedReply
    started=time.monotonic()
    def checkpoint(key,**values):
        report["checks"][key]=dict(at_ms=round((time.monotonic()-started)*1000,2),**values)
        save(root/"report.json",report)
    def arm():
        pair,key=str(uuid4()),secrets.token_hex(32)
        def panel(action,**extra):
            return send(peer,"panel",panel_key,dict(action=action,pair=pair,**extra))
        panel("select",client="codex",client_hash=digest(key))
        # Local owner surrogate only in this batch process. No call into either GUI Maya.
        host.confirm_in_maya(pair)
        grant=host.metadata()["grant"]
        def wire(action,rid,**extra):
            return send(peer,"client",key,dict(action=action,grant=grant,pair=pair,id=rid,**extra))
        return panel,wire
    def queued(wire):
        rid=str(uuid4())
        assert wire("submit",rid,op=OP,args=ARGS)["state"]=="QUEUED"
        return rid
    def tick():
        assert threading.current_thread() is threading.main_thread()
        return om.MGlobal.getActiveSelectionList().length()
    def ready(wire):
        rid=queued(wire)
        host.tick(tick)
        assert wire("status",rid)["state"]=="READY"
        return rid
    def denied(wire,rid):
        states={}
        for op in ("status","take"):
            try:wire(op,rid)
            except Refused as exc:states[op]=str(exc)
        assert states==dict(status="CLIENT_AUTH",take="CLIENT_AUTH")
        return states
    def boundary(wire,trigger,label):
        rid=ready(wire)
        out=[]
        published.clear(); release.clear(); pause_reply.set()
        reader=threading.Thread(target=lambda:out.append(wire("take",rid)))
        reader.start()
        try:
            assert published.wait(1)
            linearized=time.monotonic_ns()
            trigger()
            ended=time.monotonic_ns()
            assert denied(wire,rid)
        finally:
            release.set()
            reader.join(3)
            pause_reply.clear()
        assert len(out)==1 and out[0]["state"]=="DELIVERED" and "summary" in out[0]
        checkpoint(label,request_id=rid,publication_observed_ns=linearized,revocation_observed_ns=ended,
                   client_received_ns=time.monotonic_ns(),published_reply_received=True,new_take_refused=True,reason=host.closed[-1][1])
    panel,wire=arm()
    rid=queued(wire)
    time.sleep(2.04)
    host.tick(lambda: (_ for _ in ()).throw(AssertionError("EXPIRED_READ_EXECUTED")))
    assert wire("status",rid)["state"]=="EXPIRED"
    checkpoint("delayed_main_thread",request_id=rid,result="EXPIRED")
    rid=queued(wire)
    panel("detach")
    checkpoint("detach_with_outstanding_request",request_id=rid,denials=denied(wire,rid))
    panel,wire=arm()
    rid=ready(wire)
    revision=host.revision
    # Ordinary creation in this standalone fixture changes Maya's active list.
    # A/B and the reading client have no such command.
    cmds.createNode("transform",name="P042Fixture")
    assert host.revision!=revision and wire("take",rid)["state"]=="STALE","NATIVE_SELECTION_EVENT"
    checkpoint("stale_selection_before_take",request_id=rid,result="STALE")
    scene=root/"workspace/Same.ma"
    cmds.file(rename=str(scene))
    cmds.file(save=True,type="mayaAscii")
    assert not cmds.file(query=True,modified=True)
    rid=ready(wire)
    document=host.document
    cmds.file(str(scene),open=True,prompt=False)
    assert host.document!=document and Path(cmds.file(query=True,sceneName=True)).resolve()==scene
    checkpoint("same_name_reopened",request_id=rid,denials=denied(wire,rid),reason=host.closed[-1][1])
    panel,wire=arm()
    boundary(wire,host.revoke_in_maya,"revoke_between_take_and_http_reply")
    panel,wire=arm()
    rid=ready(wire)
    lost_at=time.monotonic()
    time.sleep(LOSS+.08)
    checkpoint("heartbeat_lost",request_id=rid,denials=denied(wire,rid),elapsed_s=round(time.monotonic()-lost_at,3),reason=host.closed[-1][1])
    panel,wire=arm()
    absolute=host.hard
    count=0
    while time.monotonic()<absolute-0.7:
        panel("heartbeat")
        count+=1
        time.sleep(max(0,min(HEARTBEAT,absolute-.7-time.monotonic())))
    def expire():
        time.sleep(max(0,absolute+.04-time.monotonic()))
        assert host.metadata()["state"]=="DISCONNECTED" and host.closed[-1][1]=="ABSOLUTE_EXPIRY"
    boundary(wire,expire,"hard_expiry_between_take_and_http_reply")
    checkpoint("absolute_lease",configured_s=HARD,renewals=count)
    for callback in callbacks:om.MMessage.removeCallback(callback)
    rec.server.RequestHandlerClass=old
    svc.close();rec.close()
    maya.standalone.uninitialize()
    report["state"]="PASS"
    save(root/"report.json",report)


if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="worker":
        root=Path(sys.argv[2]).resolve()
        report=dict(state="RUNNING",host="private native Maya standalone",scope="controlled main-thread dispatch and local owner surrogate",checks={})
        try:native(root,report)
        except Exception as exc:
            report.update(state="HOLD",reason=str(exc)[:128],error=type(exc).__name__)
            save(root/"report.json",report)
            raise
    else:
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument("stage",type=Path)
        parser.add_argument("output",type=Path)
        args=parser.parse_args()
        start(args.stage.resolve(),args.output.resolve())
