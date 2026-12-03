"""Reproduce one end-to-end job on a private two-address Receiver/Companion."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import struct
import subprocess
import sys
import time
from uuid import uuid4

REPO = Path(__file__).resolve().parents[2]
OPERATOR_PIN = "f125ab0a64bcd1ec1e8e2a467523e9309babc8e26bda849866434081b4007c66"


def hash_file(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def load(path):
    return json.loads(Path(path).read_bytes())


def prepare(sources, fixture_repo, output, blender=None, dependencies=None, live_install=None, current_receiver=False, document_trial=False, owner_entry_trial=False):
    sys.path.insert(0, str(REPO/"tools"))
    from forge_installation import local_pilot, plain
    from forge_pilot_setup import private_directory
    installed = local_pilot().parent/"MeshScout/forge-p04"
    assert hash_file(installed/"operator.json") == OPERATOR_PIN
    cfg = load(installed/"operator.json")
    assert hash_file(cfg["forge_config"]) == cfg["forge_config_sha256"]
    contract = None
    if current_receiver:
        from p044_companion_contract import config_bytes
        contract = load(REPO/"tools/forge_live/cohort.json")
        assert cfg["runtime_code"] == dict(contract["companion"], **{"operator_host/config.py":contract["previous_companion_config"]})
        cfg.update(receiver_code=contract["receiver"], receiver_cohort=contract["name"], blender_sha256=contract["blender"])
    configured_blender_matches = hash_file(cfg["blender"]) == cfg["blender_sha256"]
    if blender is not None:
        cfg["blender"] = str(plain(blender))
    cfg["dependencies"] = str(plain(dependencies or cfg["dependencies"]))
    dependency_files={p.relative_to(cfg["dependencies"]).as_posix():hash_file(plain(p))
                      for p in Path(cfg["dependencies"]).rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    assert "PIL/__init__.py" in dependency_files
    for key in ("python", "mayapy", "maya_exe", "blender"):
        assert hash_file(cfg[key]) == cfg[key+"_sha256"], "EXECUTABLE_PIN_"+key
    root = local_pilot().parent/("FORGE-P042-compat-"+uuid4().hex)
    private_directory(root)
    for name in ("profile/scripts","temp","local","roaming","workspace","imports","blender","forge/jobs","runtime"):
        (root/name).mkdir(parents=True)
    source_files = load(sources)
    drift = []
    for name, pin in cfg["receiver_code"].items():
        if hash_file(Path(cfg["scripts_root"])/name) != pin:
            drift.append(name)
        raw = plain(source_files[name]).read_bytes()
        if not current_receiver and hashlib.sha256(raw).hexdigest() != pin:
            raw = raw.replace(b"\r\n", b"\n")
        assert hashlib.sha256(raw).hexdigest() == pin, name
        (root/"profile/scripts"/name).write_bytes(raw)
    for name,pin in cfg["runtime_code"].items():
        original = Path(cfg["runtime_root"])/name
        assert hash_file(original) == pin, name
        dest = root/"runtime"/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        if contract and name=="operator_host/config.py":
            dest.write_bytes(config_bytes(original.read_bytes(),contract))
        else:
            shutil.copyfile(original,dest)
    if contract:
        assert not drift
        cfg["runtime_code"]=contract["companion"]
    shutil.copytree(cfg["release_root"],root/"rc02")
    sys.path.insert(0,str(root/"runtime"))
    from pins import verify_release
    from operator_host.config import RECEIVER_COHORTS
    verify_release(root/"rc02")
    cohort = RECEIVER_COHORTS[cfg["receiver_cohort"]]
    assert {name:hashlib.sha256((root/"profile/scripts"/name).read_bytes().replace(b"\r\n",b"\n")).hexdigest()
            for name in cfg["receiver_code"]} == cohort
    # Generate the same owned diagnostic-profile cube as Mesh Scout's native_driver.
    generator = fixture_repo/"p04/qa/fixture.cjs"
    subprocess.run(["node",str(generator),str(root/"base.glb")],check=True,cwd=root)
    raw = (root/"base.glb").read_bytes()
    size = struct.unpack_from("<I",raw,12)[0]
    doc = json.loads(raw[20:20+size])
    binary = raw[28+size:]
    doc.pop("extras",None)
    doc["materials"][0]["alphaMode"]="OPAQUE"
    doc["samplers"]=[dict(magFilter=9729,minFilter=9987,wrapS=10497,wrapT=10497)]
    doc["textures"][0]["sampler"]=0
    desc=json.dumps(doc,separators=(",",":")).encode()
    desc+=b" "*(-len(desc)%4)
    fixture=struct.pack("<4sIII4s",b"glTF",2,28+len(desc)+len(binary),len(desc),b"JSON")+desc+struct.pack("<I4s",len(binary),b"BIN\0")+binary
    (root/"test.glb").write_bytes(fixture)
    host = load(cfg["forge_config"])
    host.update(mesh_scout=str(root/"rc02/mesh-scout"),jobs=str(root/"forge/jobs"),
                blender=cfg["blender"],blender_sha256=cfg["blender_sha256"],dependencies=cfg["dependencies"])
    write(root/"host.json",host)
    write(root/"run.json",dict(python=cfg["python"],python_pin=cfg["python_sha256"],host_pin=hash_file(root/"host.json"),live_install=str(live_install) if live_install else None,
                                drift=drift,cohort=cfg["receiver_cohort"],receiver_pins=cfg["receiver_code"],
                                runtime_pins=cfg["runtime_code"],generator_pin=hash_file(generator),
                                configured_blender_matches=configured_blender_matches,
                                dependencies_sha256=hashlib.sha256(json.dumps(dependency_files,sort_keys=True).encode()).hexdigest()))
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith(("MAYA","PYTHON","MTOA","ARNOLD","OCIO","BLENDER","MESHSCOUT","QT_"))}
    env.update(MAYA_APP_DIR=str(root/"profile"),MAYA_SKIP_USERSETUP_PY="1",PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1",
               MAYA_DISABLE_CIP="1",MAYA_DISABLE_CER="1",LOCALAPPDATA=str(root/"local"),APPDATA=str(root/"roaming"),
               TEMP=str(root/"temp"),TMP=str(root/"temp"),BLENDER_USER_RESOURCES=str(root/"blender"),
               PYTHONPATH=cfg["dependencies"],MESHSCOUT_BLENDER_EXE=cfg["blender"],MESHSCOUT_MAYA_IMPORT_ROOT=str(root/"imports"))
    output.mkdir(exist_ok=False,parents=True)
    (output/"private-path.txt").write_text(str(root))
    command=[cfg["mayapy"],"-B",str(Path(__file__).resolve()),"worker",str(root)]
    if document_trial or owner_entry_trial:
        assert current_receiver and live_install
        gui=Path(__file__).with_name("p045_document_trial.py").resolve()
        if owner_entry_trial:
            env["FORGE_PRIVATE_OWNER_ENTRY_TRIAL"]=str(root)
        snippet="import runpy,maya.utils; maya.utils.executeDeferred(runpy.run_path("+repr(str(gui))+")['gui_worker'])"
        env["FORGE_PRIVATE_DOCUMENT_TRIAL"]=str(root)
        env.update(MAYA_DISABLE_CLIC_IPM="1",MAYA_DISABLE_ADP="1")
        command=[cfg["maya_exe"],"-noAutoloadPlugins","-log",str(root/"maya.log"),"-command","python("+json.dumps(snippet)+")"]
    with (root/"worker.log").open("wb") as log:
        proc=subprocess.Popen(command,cwd=root/"workspace",env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        if document_trial or owner_entry_trial:
            from forge_live.windows import process_identity
            write(output/"owned-gui.json",process_identity(proc.pid))
        proc.wait()
    result=load(root/"result.json")
    write(output/"result.json",result)
    if proc.returncode or result["status"] != "PASS":
        raise RuntimeError(result.get("reason","COMPATIBILITY_HOLD"))


def worker(root,document_trial=False):
    assert root.name.startswith("FORGE-P042-compat-") and Path(os.environ["MAYA_APP_DIR"]).resolve()==root/"profile"
    cfg=load(root/"run.json")
    def check_trial():
        if cfg.get("live_install") and (root/"abort").exists():
            raise RuntimeError("ENVIRONMENT_OR_DRIVER_HOLD")
    check_trial()
    assert hash_file(root/"host.json")==cfg["host_pin"]
    scripts, runtime = root/"profile/scripts", root/"runtime"
    for base,pins in ((scripts,cfg["receiver_pins"]),(runtime,cfg["runtime_pins"])):
        assert all(hash_file(base/name)==pin for name,pin in pins.items())
    tools=REPO/"tools"
    if cfg.get("live_install"):
        install=Path(cfg["live_install"])
        assert install.parts[-3:]==("FORGE-Pilot-Stage","apps","FORGE") and install.is_relative_to(Path.home())
        edition=load(install/"state.json")["active"]
        tools=install/"releases"/edition["version"]/"tools"
    sys.path[:0]=[str(scripts),str(runtime),str(tools)]
    # Authorize only the two standard constructors' own exclusive loopback binds.
    allowed={str(scripts/"mesh_scout_receiver.py"),str(runtime/"server.py")}
    bound=set()
    def audit(event,args):
        if event!="socket.bind":
            return
        sock,address=args
        frame=sys._getframe(1)
        while frame:
            source=frame.f_code.co_filename
            if frame.f_code.co_name=="server_bind" and source in allowed and source not in bound and address==("127.0.0.1",0):
                if frame.f_locals["self"].socket is sock:
                    bound.add(source)
                    return
            frame=frame.f_back
        raise PermissionError("PRIVATE_QA_BIND")
    sys.addaudithook(audit)
    import maya.standalone
    if not document_trial:maya.standalone.initialize(name="python")
    import maya.cmds as cmds
    import mesh_scout_maya as bridge
    import adapter
    from runner import PinnedForge
    from forge_live.authority import LiveRead, digest as key_hash
    from forge_live.windows import process_identity
    from forge_live.client import connected,send
    from forge_live.transport import PREFIX,dispatch
    assert cmds.about(batch=True)==(not document_trial) and cmds.about(apiVersion=True)==20260300
    assert Path(cmds.internalVar(userAppDir=True)).resolve()==root/"profile"
    cmds.workspace(str(root/"workspace"),openWorkspace=True)
    origin="chrome-extension://"+"a"*32
    token=secrets.token_hex(32)
    bridge.PORT,bridge.PAIR,bridge.ORIGINALS=0,root/"pair.private",root/"imports"
    write(bridge.PAIR,dict(origin=origin,token=token))
    bridge.start(show_ui=False)
    rec=bridge._STATE["receiver"]
    assert rec and bridge._STATE["timer"] is not None
    runner=PinnedForge(release_root=root/"rc02",import_root=root/"imports",config=root/"host.json",config_sha256=cfg["host_pin"],
                       python=cfg["python"],python_sha256=cfg["python_pin"],qa_output=root/"forge",timeout=900)
    service=adapter.attach(rec,runner,port=0)
    ports=(rec.server.server_port,service.server.server_port)
    assert len(set(ports))==2 and bound==allowed and not set(ports)&{17556,17557,45000,50007}
    if document_trial and os.environ.get("FORGE_PRIVATE_OWNER_ENTRY_TRIAL")==str(root):
        from owner_entry_trial import exercise
        try:
            report=exercise(root,install,bridge,service)
        finally:
            service.close()
            bridge.stop(show_ui=False)
        write(root/"result.json",report)
        return
    identity=process_identity(os.getpid())
    receiver_peer=dict(target=identity,port=ports[0])
    companion_peer=dict(target=identity,port=ports[1])
    panel_key=secrets.token_hex(32)
    live=LiveRead(identity,panel_key,lambda:bridge._STATE["receiver"] is rec)
    # A reversible test seam on the existing Companion server class. Both stock
    # listeners, original authorization, ledger, import and runner remain active.
    previous=service.server.RequestHandlerClass
    class WithLive(previous):
        def do_POST(self):
            if self.path.startswith(PREFIX):
                return dispatch(self,live,ports[1],adapter.strict_json)
            return super().do_POST()
    if not cfg.get("live_install"):service.server.RequestHandlerClass=WithLive
    pair=str(uuid4())
    def panel(action,**kw):
        return send(companion_peer,"panel",panel_key,dict(action=action,pair=pair,**kw))
    if not cfg.get("live_install"):
        assert panel("select",client="codex",client_hash=key_hash(secrets.token_hex(32)))["state"]=="CONFIRM_IN_MAYA"
        assert panel("detach")["state"]=="DISCONNECTED"
    def call(peer,verb,path,body):
        conn=connected(peer)
        binary=isinstance(body,bytes)
        headers={"Origin":origin,"Authorization":"Bearer "+token,"Content-Type":"application/octet-stream" if binary else "application/json"}
        if binary:headers["X-Offset"]="0"
        try:
            conn.request(verb,path,body if binary else json.dumps(body),headers)
            res=conn.getresponse()
            data=json.loads(res.read(131072))
            if res.status not in (200,201,202):raise ValueError(data.get("reason","PRIVATE_JOB_HTTP"))
            return data
        finally:
            conn.close()
    def diagnostic(op,body):
        return call(companion_peer,"POST","/v1/forge/"+op,body)
    def intake(jid,op,body,verb="POST"):
        return call(receiver_peer,verb,"/v1/"+op+"/"+jid,body)
    def fresh_import():
        jid,sid=str(uuid4()),str(uuid4())
        wire=dict(session_id=sid,job_uuid=jid,source_glb_sha256=hash_file(root/"test.glb"))
        provenance=dict(schema="mesh-scout-review/v1",session_id=sid,engine="webglripper-1.3.2",selected_indices=[0],
                        selected_names=["P04OwnedCube"],selected_count=1,triangles=12,texture_count=1)
        intake(jid,"uploads",dict(kind="glb",source_host="qa",clean_maya=True,review_provenance=provenance))
        payload=(root/"test.glb").read_bytes()
        assert intake(jid,"uploads",payload,"PUT")["received"]==len(payload)
        intake(jid,"commit",dict(sha256=wire["source_glb_sha256"]))
        until=time.monotonic()+180
        while time.monotonic()<until:
            check_trial()
            bridge._STATE["timer_callback"](0.4,0,None)
            job=intake(jid,"jobs",{})
            if job["status"] in ("done","error"):
                break
            time.sleep(0.08)
        assert job["status"]=="done",job.get("clean_reason",job["status"])
        ready=diagnostic("status",wire)
        assert ready["status"]=="READY"
        return wire,ready
    wire,ready=fresh_import()
    jid=wire["job_uuid"]
    assert diagnostic("inspect",dict(**wire,receipt_sha256=ready["receipt_sha256"]))["status"]=="RUNNING"
    until=time.monotonic()+935
    while time.monotonic()<until:
        check_trial()
        result=diagnostic("status",wire)
        if result["status"]!="RUNNING":break
        time.sleep(0.8)
    assert result["status"]=="PASS",result.get("reason","DIAGNOSTIC_TIMEOUT")
    assert result["diagnostic_status"]=="DIAGNOSTIC_VERIFIED" and result["images"] in (30,31)
    assert hash_file(root/"imports"/jid/"receipt.json")==ready["receipt_sha256"]
    assert hash_file(root/"imports"/jid/"payload.glb")==wire["source_glb_sha256"]
    integration={}
    if cfg.get("live_install"):
        if document_trial:
            from p045_document_trial import exercise
        else:
            from p043_host_trial import exercise
        def stock():
            return dict(receiver=intake(jid,"jobs",{})["status"],companion=diagnostic("status",wire)["status"])
        integration=exercise(root,install,stock,bridge,service,fresh_import)
    else:service.server.RequestHandlerClass=previous
    assert diagnostic("status",wire)["status"]=="PASS"
    report=dict(status="PASS",maya_api=cmds.about(apiVersion=True),addresses=2,profile="private GUI Maya" if document_trial else "standalone private native Maya",
                configured_cohort=cfg["cohort"],raw_receiver_pins=cfg["receiver_pins"],in_place_mismatch=cfg["drift"],
                configured_blender_matches=cfg["configured_blender_matches"],tested_blender_pin=load(root/"host.json")["blender_sha256"],
                dependencies_sha256=cfg["dependencies_sha256"],
                live_detach_before_legacy_import=not cfg.get("live_install"),integration=integration,legacy_import=ready["import_status"],source_sha256=wire["source_glb_sha256"],
                receipt_sha256=ready["receipt_sha256"],diagnostic=result["diagnostic_status"],images=result["images"],
                **{k:result[k] for k in ("inspection_sha256","diagnostic_sha256","manifest_sha256")},stock_status_after_hook_removal="PASS")
    write(root/"result.json",report)
    service.close()
    bridge.stop(show_ui=False)
    if not document_trial:maya.standalone.uninitialize()


if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="worker":
        root=Path(sys.argv[2]).resolve()
        try:worker(root)
        except Exception as exc:
            write(root/"result.json",dict(status="HOLD",error=type(exc).__name__,reason=str(exc)[:120]))
            raise
    else:
        parser=argparse.ArgumentParser(description=__doc__)
        for arg in ("sources","fixture_repo","output"):
            parser.add_argument(arg,type=Path)
        parser.add_argument("--blender",type=Path,help="Private portable copy matching the configured executable SHA-256")
        parser.add_argument("--dependencies",type=Path,help="Verified plain private directory containing the QA Python libraries")
        parser.add_argument("--live-install",type=Path,help="Installed private integration candidate")
        parser.add_argument("--current-receiver",action="store_true",help="Qualify the versioned seven-file Receiver contract")
        gui_trial=parser.add_mutually_exclusive_group()
        gui_trial.add_argument("--document-trial",action="store_true",help="Run the focused P04.5 trial in a fresh private Maya GUI")
        gui_trial.add_argument("--owner-entry-trial",action="store_true",help="Run only the reviewed Source Script preview/abort trial")
        args=parser.parse_args()
        prepare(args.sources,args.fixture_repo.resolve(),args.output.resolve(),args.blender,args.dependencies,args.live_install,args.current_receiver,args.document_trial,args.owner_entry_trial)
