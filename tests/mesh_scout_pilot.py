"""Owned-fixture pilot. Parent creates isolated processes; no live Maya endpoint or apply mode."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from uuid import uuid4
from http.client import HTTPConnection

from maya_toolkit.shared_asset import ADAPTER, bind, compare, require, verify_bridge, verify_qa
from maya_toolkit.mirror_texture_transfer.files import sha256

# Git content digests of the six Mesh Scout P09 bridge files (LF, not user installations).
COHORT = {
    "maya_convert.py": "812a218812a2bb282a13ce161488b60f9664f8c303f14cd2847d43222c2ffcef",
    "mesh_scout_clean_blender.py": "d5f1199540fe55e976705980da39d1eb9103c2d49ff2ea034096548b9b9e6099",
    "mesh_scout_clean_maya.py": "a84f87629539e4df55b7c36d2cc7290bf60e600609353e6e849dba5cbd63b2ef",
    "mesh_scout_clean_topology.py": "a6ecc5e45cc62be7e58d9c709c992247d29fc6f3678fb9eb3e41f5e02f049e59",
    "mesh_scout_maya.py": "4f7ee111995010e2be608482d22ec33c78a34e95723cbf50d50df5e6ff15a5a5",
    "mesh_scout_receiver.py": "0975c9b47c34cc5ff88a6ba80c1535cf1a5493e43116f0fc295d294d804107b1",
}


def save(path, data):
    with path.open("x", encoding="utf-8") as out:
        json.dump(data, out, indent=2, allow_nan=False)


def submit_owned_asset(receiver, job, baseline, *, clean_maya=True):
    """Use the real authenticated receiver on its own ephemeral loopback port."""
    port = receiver.server.server_port
    require(port != 17556, "HOLD_SHARED_PORT")
    jid = str(uuid4())
    def request(method, route, payload, **headers):
        connection = HTTPConnection("127.0.0.1", port, timeout=8)
        try:
            body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
            connection.request(method, "/v1/"+route, body, {"Origin":receiver.origin,
                               "Authorization":"Bearer "+receiver.token, **headers})
            response = connection.getresponse()
            result = json.loads(response.read())
            require(200 <= response.status < 300, "HOLD_RECEIVER " + route.split("/")[0])
            return result
        finally:
            connection.close()
    health = request("POST", "health", {})
    verify_bridge(health)
    request("POST", "uploads/"+jid, dict(kind="glb",source_host="127.0.0.1",clean_maya=clean_maya,
            asset_name=baseline["clean_root"].split("|")[-1].removesuffix("_GEO")))
    from mesh_scout_receiver import CHUNK
    with (job/"payload.glb").open("rb") as stream:
        offset = 0
        while block := stream.read(CHUNK):
            request("PUT", "uploads/"+jid, block, **{"X-Offset":str(offset)})
            offset += len(block)
    request("POST", "commit/"+jid, {"sha256":baseline["asset_id"]})
    queued, source, _ = receiver.queue.get(timeout=5)
    require(queued == jid and sha256(source) == baseline["asset_id"], "HOLD_RECEIVER_RECEIPT")
    return source.parent, health


def measure(folder):
    import mesh_scout_clean_maya as clean
    import maya.cmds as cmds
    import maya.api.OpenMaya as om
    from maya_toolkit.visual_inspector.inventory import collect
    from maya_toolkit.agent_inspector.scene_proof import static_risks

    records, materials, _, _ = collect(folder)
    require(len(records) == 1, "HOLD_MESH_COUNT")
    shape, record = next(iter(records.items()))
    snapshot = clean.mesh_snapshot(shape)
    fn = clean._fn(shape)
    groups, indices = fn.getConnectedShaders(0)
    names = [om.MFnDependencyNode(group).name() for group in groups]
    return dict(shape=shape, vertices=record["vertices"], faces=record["polygons"], uv_sets=list(snapshot["uvs"]),
                corner_sha256=hashlib.sha256(json.dumps(snapshot,sort_keys=True).encode()).hexdigest(),
                uv_sha256=hashlib.sha256(json.dumps(snapshot["uvs"],sort_keys=True).encode()).hexdigest(),
                bounds=cmds.exactWorldBoundingBox(shape), up_axis=cmds.upAxis(q=True,axis=True),
                linear_unit=cmds.currentUnit(q=True,linear=True), material_faces=record["material_faces"],
                face_basecolor_sha256=[materials[names[i]].get("sha256") if i >= 0 else None for i in indices],
                static_single_mesh=not static_risks(cmds,shape.rsplit("|",1)[0]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("job","manifest","bridge","mayapy","output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--phase",choices=("clean","scan","visual","plan","rollback","crash"))
    parser.add_argument("--export-normalized", action="store_true",help="Seal a native P02 package in a new output root")
    parser.add_argument("--manifest-sha256",help="Independent inventory pin required for native export")
    parser.add_argument("--qa-deps",type=Path,help="Trusted private copy of the mayapy-compatible PIL package")
    args = parser.parse_args()
    job, output = args.job.resolve(), args.output.resolve()
    if args.export_normalized:
        from maya_toolkit.mirror_texture_transfer.files import read_bound_json
        manifest = read_bound_json(args.manifest,args.manifest_sha256)
    else:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    require(job.name == manifest["job_id"], "HOLD_JOB_ID")
    pins = manifest["pins"]
    # The optional host harness runs only known, owned, converter-produced bytes.
    # Other job folders can be inspected with the read-only adapter without loading native files.
    require(pins.get("payload.glb") == "1f1a09502adf836c56c8e29011036dedfaff84a653310bec5f374f7ecf3be4ab"
            and pins.get(ADAPTER + "import.fbx") == "bc16ca4c584b1136188b787310073286b5be495c90a87f470d6e130ff224b22e",
            "HOLD_UNAPPROVED_NATIVE_FIXTURE")
    baseline = bind(job,pins)
    for name, digest in COHORT.items():
        data = (args.bridge/name).read_bytes().replace(b"\r\n", b"\n")
        require(hashlib.sha256(data).hexdigest() == digest, "HOLD_BRIDGE_COHORT " + name)
    exe = args.mayapy.resolve(strict=True)
    require(exe.name.lower() == "mayapy.exe" and sha256(exe) == manifest["mayapy_sha256"]
            and sha256(exe.with_name("maya.exe")) == manifest["maya_exe_sha256"], "HOLD_MAYA_BINARY")
    if args.phase is None:
        output.mkdir(parents=True,exist_ok=False)
        if args.export_normalized:
            shutil.copyfile(args.manifest,output/"PILOT_INPUT_MANIFEST.json")
            for name in pins:
                target = output/"intake"/job.name/name
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(job/name,target)
        for phase in (("clean",) if args.export_normalized else ("clean","rollback","crash","scan","visual","plan")):
            scratch = Path(tempfile.mkdtemp(prefix=phase+"-",dir=output))
            for name in ("profile","workspace","local","temp"):
                (scratch/name).mkdir()
            env = {k:v for k,v in os.environ.items() if not k.upper().startswith(("MAYA","PYTHON","MESHSCOUT","QT_"))}
            env.update(MAYA_APP_DIR=str(scratch/"profile"), MAYA_SKIP_USERSETUP_PY="1",
                       PYTHONPATH=str(Path(__file__).resolve().parents[1]/"scripts"), PYTHONNOUSERSITE="1",
                       PYTHONDONTWRITEBYTECODE="1", MAYA_DISABLE_CIP="1", MAYA_DISABLE_CER="1",
                       LOCALAPPDATA=str(scratch/"local"), TMP=str(scratch/"temp"), TEMP=str(scratch/"temp"),
                       UNIFIED_QA_ROOT=str(scratch), MESHSCOUT_MAYA_IMPORT_ROOT=str(scratch/"imports"))
            if args.qa_deps:
                deps = args.qa_deps.resolve(strict=True)
                require({p.name for p in deps.iterdir()} == {"PIL"}, "HOLD_QA_DEPS")
                env["PYTHONPATH"] += os.pathsep + str(deps)
            command = [str(exe),str(Path(__file__).resolve()),"--job",str(job),"--manifest",str(args.manifest.resolve()),
                       "--bridge",str(args.bridge.resolve()),"--output",str(output),"--mayapy",str(exe),"--phase",phase]
            if args.export_normalized:
                command.extend(["--export-normalized","--manifest-sha256",args.manifest_sha256])
            with (output/(phase+".log")).open("x") as log:
                result = subprocess.run(command,env=env,cwd=scratch/"workspace",stdout=log,stderr=log,timeout=200)
            require(result.returncode == (77 if phase == "crash" else 0), "HOLD_WORKER " + phase)
            if phase == "crash":
                require(not (output/"crash/Agent_Report.json").exists(), "HOLD_CRASH_TERMINAL")
                save(output/"crash-check.json",dict(exit_code=result.returncode,terminal_report=False))
        return

    phase = args.phase
    scratch = Path(os.environ["UNIFIED_QA_ROOT"]).resolve()
    require(scratch.parent == output and Path(sys.executable).resolve() == exe
            and Path(os.environ["MAYA_APP_DIR"]).resolve() == scratch/"profile"
            and Path.cwd().resolve() == scratch/"workspace" and os.environ.get("MAYA_SKIP_USERSETUP_PY") == "1",
            "HOLD_WORKING_MAYA")
    private_bridge = scratch/"bridge"
    private_bridge.mkdir()
    for name, checksum in COHORT.items():
        data = (args.bridge/name).read_bytes().replace(b"\r\n", b"\n")
        require(hashlib.sha256(data).hexdigest() == checksum, "HOLD_BRIDGE_COHORT")
        (private_bridge/name).write_bytes(data)
    sys.path.insert(0,str(private_bridge))
    import maya.standalone
    maya.standalone.initialize(name="python")
    try:
        import maya.cmds as cmds
        cmds.workspace(str(scratch/"workspace"),openWorkspace=True)
        verify_qa(sys.executable,exe,cmds.internalVar(userAppDir=True),scratch,batch=cmds.about(batch=True),
                  api=cmds.about(apiVersion=True),autosave=cmds.autoSave(q=True,enable=True),
                  workspace=cmds.workspace(q=True,rootDirectory=True))
        cmds.loadPlugin("fbxmaya",quiet=True)
        save(output/(phase+"-environment.json"),dict(pid=os.getpid(), api=cmds.about(apiVersion=True),
             python=sys.version, maya=cmds.about(version=True),batch=cmds.about(batch=True),auto_save=False,
             profile=scratch.name+"/profile",workspace=scratch.name+"/workspace",
             plugins=sorted(cmds.pluginInfo(q=True,listPlugins=True) or []),cohort=COHORT))
        model = job/ADAPTER/"import.fbx"
        binding = dict(job_id=job.name, receipt_sha256=pins["receipt.json"],
                       fbx_sha256=pins[ADAPTER + "import.fbx"], pid=os.getpid())
        if phase == "crash":
            # Hard stop after binding and before terminal evidence. No asset is modified.
            (output/"crash").mkdir()
            save(output/"crash/.Agent_Report.pending",binding)
            os._exit(77)
        if phase in ("clean","rollback"):
            import mesh_scout_maya as bridge
            from mesh_scout_receiver import Receiver
            receiver = Receiver("chrome-extension://"+"a"*32,uuid4().hex,port=0,import_root=scratch/"imports")
            bridge._STATE["receiver"] = receiver
            try:
                folder, health = submit_owned_asset(receiver,job,baseline)
                for name, checksum in pins.items():
                    if not name.startswith(ADAPTER) or (phase == "rollback" and name.endswith(".png")):
                        continue
                    target = folder/name
                    target.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copyfile(job/name,target)
                    require(sha256(target) == checksum, "HOLD_REPLAY_DERIVATIVE")
                model = folder/ADAPTER/"import.fbx"
                sidecar = model.with_name("material_manifest.json")
                before = set(cmds.ls(uuid=True))
                if args.export_normalized:
                    before = {cmds.ls(n,uuid=True)[0] for n in cmds.ls(long=True)}
                bridge._import_maya(folder.name,model,sidecar)
                result = json.loads((folder/"receipt.json").read_text(encoding="utf-8"))
                if phase == "rollback":
                    require(result["clean_status"] == "CLEAN_HOLD" and result["rollback"]["status"] == "PASS"
                            and before == set(cmds.ls(uuid=True)), "HOLD_ROLLBACK_FAILED")
                    save(output/"rollback-check.json",dict(status="PASS",reason=result["clean_reason"],scene_restored=True))
                else:
                    require(result["clean_status"] == "CLEAN_PASS" and result["clean_delivered"],"HOLD_CLEAN_IMPORT")
                    readback = measure(model.parent)
                    parity = compare(baseline,readback)
                    shutil.copyfile(folder/"receipt.json",output/"fresh-clean-receipt.json")
                    save(output/"clean-check.json",dict(**binding,readback=readback,comparison=parity,bridge=health,
                         fresh_receipt_sha256=sha256(folder/"receipt.json"),fresh_job=folder.name))
                    require(parity["status"] == "MATCH", "HOLD_FRESH_CLEAN_MISMATCH")
                    if args.export_normalized:
                        from maya_toolkit.clean_handoff import export_clean
                        export_clean(output,manifest,folder/"receipt.json",readback,before,scratch)
            finally:
                receiver.close()
        else:
            from maya_toolkit.agent_inspector.worker import run
            opts = SimpleNamespace(model=model,output=output/phase,texture=None,source=None,target=None,history=None,
                asset_profile=None,visual_capture=phase=="visual",general_repair=phase=="plan",
                dry_run=phase!="visual",apply=False,approve_plan=None,pivot_strategy="keep")
            report = run(opts)
            require("failure" not in report and not report["actions"], "HOLD_TOOLKIT_RUNTIME")
            if phase == "scan":
                readback = measure(model.parent)
                save(output/"fbx-check.json",dict(**binding,readback=readback,comparison=compare(baseline,readback),
                     agent_report_sha256=sha256(opts.output/"Agent_Report.json")))
    finally:
        maya.standalone.uninitialize()
    require(bind(job,pins) == baseline, "HOLD_CHANGED_INPUT")


if __name__ == "__main__":
    main()
