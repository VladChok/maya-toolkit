"""Opt-in compatibility worker. The local operator supplies all paths and SHA pins."""
import hashlib
import json
import os
from pathlib import Path
from queue import Queue
import shutil
import struct
import sys
from uuid import uuid4

from maya_toolkit import clean_handoff as native, shared_asset
from maya_toolkit.mirror_texture_transfer.files import read_bound_json, sha256
from mesh_scout_pilot import COHORT, submit_owned_asset

require = shared_asset.require
write = shared_asset.write_new


def produce(cmds, qa, out, bridge_dir, source, pin, label, host, *, cohort=None):
    require(not cmds.file(q=True,sceneName=True) and not cmds.ls(type="mesh")
            and not cmds.file(q=True,reference=True), "HOLD_NONEMPTY_PRODUCER")
    require(sha256(source) == pin, "HOLD_SOURCE_DIGEST")
    data = source.read_bytes()
    size, kind = struct.unpack_from("<II", data, 12)
    require(data[:4] == b"glTF" and kind == 0x4E4F534A, "HOLD_GLB")
    gltf = json.loads(data[20:20+size])
    require(not any("uri" in item for item in gltf["buffers"] + gltf.get("images", []))
            and not gltf.get("extensionsRequired") and not gltf.get("skins") and not gltf.get("animations"),
            "HOLD_EMBEDDED_STATIC_GLB_REQUIRED")
    bridge = qa/"bridge"
    bridge.mkdir()
    for name, checksum in (COHORT if cohort is None else cohort).items():
        script = (bridge_dir/name).read_bytes().replace(b"\r\n", b"\n")
        require(hashlib.sha256(script).hexdigest() == checksum, "HOLD_BRIDGE_COHORT")
        (bridge/name).write_bytes(script)
    sys.path.insert(0,str(bridge))
    import mesh_scout_maya as scout
    import mesh_scout_clean_maya as clean
    from mesh_scout_receiver import Receiver
    require(sha256(scout.blender_executable()) == "e546b2a0d81ae19bd5b306b668733102d91d23db2e2be02d68b7ecbe548af0a1",
            "HOLD_BLENDER_BINARY")
    out.mkdir(parents=True, exist_ok=False)
    intake = qa/"intake"
    intake.mkdir()
    shutil.copyfile(source,intake/"payload.glb")
    receiver = Receiver("chrome-extension://"+"a"*32, uuid4().hex, port=0, import_root=qa/"imports")
    scout._STATE["receiver"] = receiver
    try:
        job, health = submit_owned_asset(receiver, intake, dict(clean_root=label,asset_id=pin))
        queue = Queue()
        scout._convert_in_worker(job.name, job/"payload.glb", job/"maya-adapter", queue, clean_maya=True)
        _, model, sidecar, failure = queue.get(timeout=5)
        require(not failure, "HOLD_CONVERSION "+str(failure))
        cmds.loadPlugin("fbxmaya",quiet=True)
        before = {cmds.ls(n,uuid=True)[0] for n in cmds.ls(long=True)}
        scout._import_maya(job.name, model, sidecar)
        receipt = json.loads((job/"receipt.json").read_bytes())
        shutil.copyfile(job/"receipt.json", out/"Clean_Receipt.json")
        require(receipt["clean_status"]=="CLEAN_PASS" and receipt["clean_delivered"] is True,
                "HOLD_CLEAN "+receipt.get("clean_reason",""))
        rows = receipt["clean_maya_receipt"]["meshes"]
        for row in rows:
            measured = clean.mesh_snapshot(row["name"])
            require(hashlib.sha256(json.dumps(measured,sort_keys=True).encode()).hexdigest()==row["face_corner_data_sha256"],
                    "HOLD_CLEAN_GEOMETRY_RECEIPT")
        from maya_toolkit import portable_clean
        package = out/"export"
        portable_clean.export(package, job, before, qa, host, pin)
        require(sha256(source)==sha256(job/"payload.glb")==pin,"HOLD_CHANGED_SOURCE")
        write(out/"Export.json",dict(status="PASS",pid=os.getpid(),job_id=job.name,source_sha256=pin,
              bridge=health["version"],contract_sha256=sha256(package/portable_clean.SEAL)))
    finally:
        receiver.close()


if __name__=="__main__":
    phase, case, qa, out, host, host_pin, bridge, source, source_pin, *extra = sys.argv[1:]
    qa,out=Path(qa),Path(out)
    HOST=read_bound_json(Path(host),host_pin)
    native.qa_host(qa,HOST,initialized=False)
    import maya.standalone
    maya.standalone.initialize(name="python")
    try:
        import maya.cmds as cmds
        cmds.workspace(str(qa/"workspace"),openWorkspace=True)
        native.qa_host(qa,HOST)
        if phase=="export":
            produce(cmds,qa,out,Path(bridge),Path(source),source_pin,case,HOST)
        else:
            from portable_pilot_read import consume
            consume(phase,qa,out,extra)
    except Exception as error:
        out.mkdir(parents=True,exist_ok=True)
        write(out/(phase+"-HOLD-"+str(os.getpid())+".json"),dict(status="HOLD",phase=phase,reason=str(error)))
        raise
    finally:
        maya.standalone.uninitialize()
