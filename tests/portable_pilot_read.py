"""Independent relocated-package and approved pivot readbacks in an isolated QA host."""
from copy import deepcopy
import os
from pathlib import Path

from maya_toolkit import portable_clean as package, shared_asset
from maya_toolkit.agent_inspector.inspection import scan_scene
from maya_toolkit.agent_inspector.scene_proof import delta
from maya_toolkit.mirror_texture_transfer.files import read_bound_json, sha256

require = shared_asset.require


def consume(phase, qa, out, args):
    import maya.cmds as cmds
    require(phase in {"readback","repaired"}, "HOLD_UNKNOWN_PHASE")
    folder = out/"relocated"
    require(not (out/"export").exists(),"HOLD_OLD_LOCATION_STILL_AVAILABLE")
    pin = args[0]
    seal, _ = package.custody(folder,pin)
    expected = deepcopy(seal["baseline"])
    staged = qa/"workspace"/"staged.mb"
    if phase == "readback":
        package.copy_checked(shared_asset.artifact(folder,package.SCENE),staged,seal["scene_sha256"])
        package.open_verified(folder/package.SCENE,staged,pin,qa)
    else:
        report = read_bound_json(shared_asset.artifact(out,"apply/Agent_Report.json"),args[2])
        require(report["status"]=="TECHNICALLY_VERIFIED" and report["inputs"]["portable_contract_sha256"]==pin
                and report["inputs"]["model"]==seal["scene_sha256"] and report["plan"]["id"]==args[1],
                "HOLD_APPROVAL_OR_RESULT")
        for op in report["plan"]["operations"]:
            require(op["tool"]=="MAYA-027-PIVOT","HOLD_UNEXPECTED_ACTION")
            coords, = [m["coordinates"] for m in expected["meshes"].values() if m["coordinates"]["node"]==op["subject"]]
            # These fixtures have identity matrices. Thus local and world pivot goals agree.
            require(coords["world_matrix"]==[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1],"HOLD_CONTROL_WORLD_SPACE")
            for slot,world in (("rotatePivot","rotate"),("scalePivot","scale")):
                coords["local_pivots"][slot]=op["value"]
                coords["world_pivots"][world]=op["value"]
        product=shared_asset.artifact(out,"apply/work_products/Repaired.mb")
        package.copy_checked(product,staged,report["verified_outputs"]["Repaired.mb"])
        cmds.file(str(staged),open=True,force=True,type="mayaBinary",executeScriptNodes=False,loadReferenceDepth="none")
        for node,(relative,_) in package.bindings(expected).items():
            require(Path(cmds.getAttr(node+".fileTextureName"))==shared_asset.artifact(folder,relative),"HOLD_REPAIRED_TEXTURE")
    actual=package.snapshot(folder)
    package.equivalent(expected,actual)
    issues=scan_scene(folder)["issues"]
    if phase=="repaired":
        require(not issues,"HOLD_REPAIRED_ISSUES")
    package.custody(folder,pin)
    rows={}
    for uid, mesh in actual["meshes"].items():
        rows[mesh["coordinates"]["shape"]] = dict(faces=len(mesh["face_groups"]),face_groups=mesh["face_groups"],
              uv_sets=list(mesh["uv"]),normals=len(mesh["normals"]),world_bounds=mesh["coordinates"]["bounds"],
              world_pivots=mesh["coordinates"]["world_pivots"],
              max_normal_error=delta(mesh["normals"],expected["meshes"][uid]["normals"]))
    shared_asset.write_new(out/(phase+".json"),dict(status="PASS",process=os.getpid(),producer=seal["producer_pid"],
        scene_sha256=sha256(staged),seal_sha256=pin,materials=actual["materials"],meshes=rows,issues=issues))
