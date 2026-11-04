"""Opt-in QA worker. Each invocation requires a newly isolated mayapy profile/workspace.

Arguments: phase package trusted-seal-sha qa-root [control-record-sha [approved-plan | terminal-report-sha]].
A control is a second native file with only the QA transform's name changed.
"""
from copy import deepcopy
import os
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace

from maya_toolkit import clean_handoff as hand
from maya_toolkit import shared_asset
from maya_toolkit.agent_inspector import general_repair, scene_proof
from maya_toolkit.agent_inspector.inspection import scan_scene
from maya_toolkit.agent_inspector.policy import digest
from maya_toolkit.mirror_texture_transfer.files import sha256, read_bound_json

CONTROL = "Naming_Control.mb"
CONTROL_NODE = "|pCube27"
FIXED_NODE = "|mesh_cube_27"


def renamed(baseline, new):
    expected = deepcopy(baseline)
    coordinates = expected["coordinates"]
    coordinates["shape"] = new + "|" + coordinates["shape"].rsplit("|",1)[1]
    coordinates["node"] = new
    return expected


def staged_open(cmds, model, pin, stage):
    target = stage/model.name
    shutil.copyfile(model,target)
    hand.require(sha256(target) == pin, "HOLD_STAGED_MB")
    cmds.file(str(target),open=True,force=True,type="mayaBinary",executeScriptNodes=False,loadReferenceDepth="none")
    return target


def run(phase, folder, checksum, qa, extra):
    import maya.cmds as cmds
    seal, _ = hand.custody(folder,checksum)
    baseline = seal["baseline"]
    scene = folder/hand.SCENE
    write = shared_asset.write_new
    if phase == "file-refusals":
        file_refusals(folder,checksum,qa)
        return
    if phase in ("readback","control","negative"):
        private_scene = qa/scene.name
        shutil.copyfile(scene,private_scene)
        verified = hand.open_verified(scene,private_scene,checksum,qa)
        opened = hand.snapshot(folder)
        if phase == "readback":
            write(folder/"MATERIAL_BINDING_VALIDATION.json",dict(status="PASS",**{
                "reader":verified,"clean":baseline["material"],"opened":opened["material"],
                "uv_match":opened["uv"] == baseline["uv"],"uv":opened["uv"]}))
            write(folder/"COORDINATE_VALIDATION.json",dict(status="PASS",reader=verified,
                  clean=baseline["coordinates"],opened=opened["coordinates"],faces=opened["faces"],
                  normal_counts=opened["normal_counts"],normal_ids=opened["normal_ids"],normals_clean=baseline["normals"],
                  normals_opened=opened["normals"],normal_locks=opened["normal_locks"],smooth_edges=opened["smooth_edges"],
                  max_normal_component_error=scene_proof.delta(baseline["normals"],opened["normals"])))
        elif phase == "control":
            before = baseline["coordinates"]["node"]
            cmds.rename(before,CONTROL_NODE[1:],ignoreShape=True)
            hand.assert_equal(renamed(baseline,CONTROL_NODE),hand.snapshot(folder))
            target = folder/CONTROL
            hand.require(not target.exists(), "HOLD_EXISTING_CONTROL")
            cmds.file(rename=str(target))
            cmds.file(save=True,type="mayaBinary")
            write(folder/"Naming_Control.json",dict(kind="QA_NAME_ONLY",parent=checksum,
                  scene_sha256=sha256(target),node_before=before,node_after=CONTROL_NODE))
        else:
            negative_scene_tests(cmds,folder,baseline,private_scene,seal["scene_sha256"])
            from unittest.mock import patch
            with patch.dict(os.environ,{"MAYA_APP_DIR":str(Path.home()/"Documents"/"maya")}):
                try:
                    hand.qa_host(qa,hand.custody(folder,checksum)[1],initialized=False)
                except ValueError as error:
                    hand.require(str(error)=="HOLD_WORKING_MAYA","HOLD_UNEXPECTED_REFUSAL")
                    write(folder/"NEGATIVE_QA_IDENTITY.json",dict(status="PASS",refusal=str(error),
                          working_maya_accessed=False))
                else:
                    raise AssertionError("Accepted primary profile")
        return
    case = read_bound_json(shared_asset.artifact(folder,"Naming_Control.json"),extra[0])
    hand.require(case["kind"]=="QA_NAME_ONLY" and case["parent"]==checksum
                 and case["node_after"]==CONTROL_NODE, "HOLD_CONTROL_CONTEXT")
    model = shared_asset.artifact(folder,CONTROL)
    hand.require(sha256(model)==case["scene_sha256"], "HOLD_CONTROL_DIGEST")
    if phase=="reopen":
        apply = folder/"control-apply"
        terminal = read_bound_json(shared_asset.artifact(apply,"Agent_Report.json"),extra[1])
        hand.require(terminal["status"]=="TECHNICALLY_VERIFIED" and terminal["inputs"]["control"]==extra[0]
                     and terminal["inputs"]["handoff"]==checksum and terminal["inputs"]["model"]==case["scene_sha256"]
                     and terminal["plan"]["steps"]==["MAYA-027-NAME"], "HOLD_UNVERIFIED_REPAIR")
        product = shared_asset.artifact(apply,"work_products/Repaired.mb")
        staged_open(cmds,product,terminal["verified_outputs"]["Repaired.mb"],qa)
        final = hand.snapshot(folder)
        hand.assert_equal(renamed(baseline,FIXED_NODE),final)
        issues = scan_scene(folder)["issues"]
        hand.require(not any(i["code"]=="DEFAULT_OBJECT_NAME" or i["severity"]=="blocker" for i in issues),
                     "HOLD_POST_REPAIR_ISSUES")
        write(folder/"REPAIRED_READBACK.json",dict(status="TECHNICALLY_VERIFIED",reader_pid=os.getpid(),
              repair_sha256=sha256(product),plan_id=terminal["plan"]["id"],confirmed_name=FIXED_NODE,issues=issues,
              approved_delta="transform name only",world_bounds=final["coordinates"]["bounds"],
              material_digest=digest(final["material"]),uv_digest=digest(final["uv"]),
              max_normal_component_error=scene_proof.delta(baseline["normals"],final["normals"])))
        return
    staged = staged_open(cmds,model,case["scene_sha256"],qa)
    hand.assert_equal(renamed(baseline,CONTROL_NODE),hand.snapshot(folder))
    intent_inputs = dict(model=case["scene_sha256"],handoff=checksum,control=extra[0])
    out = folder/("control-"+phase)
    out.mkdir(exist_ok=False)
    approval = extra[1] if len(extra)>1 else None
    args = SimpleNamespace(model=model,pivot_strategy="keep",apply=phase in ("apply","deny"),approve_plan=approval)
    findings = scan_scene(folder)["issues"]
    preview = general_repair.build(intent_inputs,list(findings),"keep",None,asset_dir=folder)
    hand.require(preview["steps"]==["MAYA-027-NAME"] and len(preview["operations"])==1 and
                 preview["operations"][0]["subject"]==CONTROL_NODE and preview["operations"][0]["value"]==FIXED_NODE[1:],
                 "HOLD_UNEXPECTED_PLAN")
    report = dict(schema_version=1,tool_id="MAYA-026",mode="apply" if args.apply else "dry_run",inputs=intent_inputs,
                  phases=["MODEL","INSPECT","ISSUE","PLAN"],actions=[],verified_outputs={},technical_validation="NOT_VERIFIED",
                  visual_qa="NOT_VERIFIED",production="NOT_READY")
    general_repair.execute(args,out,qa,report,intent_inputs,staged,None,None,findings)
    hand.require(report["plan"]["id"]==preview["id"],"HOLD_PLAN_DRIFT")
    hand.custody(folder,checksum)
    hand.require(sha256(model)==case["scene_sha256"], "HOLD_CONTROL_CHANGED")
    write(out/"Agent_Report.json",report)


def negative_scene_tests(cmds, folder, baseline, private_scene, pin):
    """Exercise live Maya graph/transform changes in memory and discard the process."""
    from maya_toolkit.agent_inspector.policy import digest
    shape = baseline["coordinates"]["shape"]
    node = baseline["coordinates"]["node"]
    mat = baseline["material"]
    checks = {}
    def refused(name):
        try:
            hand.assert_equal(baseline,hand.snapshot(folder))
        except (ValueError, RuntimeError, KeyError) as exc:
            checks[name] = str(exc)
            return
        raise AssertionError("Accepted "+name)
    cmds.setAttr(node+".translateY",3)
    refused("world_matrix_changed")
    cmds.setAttr(node+".translateY",0)
    sg = mat["sg"]["name"]
    cmds.sets(shape+".f[0]",edit=True,forceElement="initialShadingGroup")
    refused("one_face_reassigned")
    hand.require(sha256(private_scene)==pin,"HOLD_STAGED_MB")
    cmds.file(str(private_scene),open=True,force=True,type="mayaBinary",executeScriptNodes=False,loadReferenceDepth="none")
    hand.assert_equal(baseline,hand.snapshot(folder))
    cmds.disconnectAttr(mat["shader"]["name"]+".outColor",sg+".surfaceShader")
    refused("lost_surface_shader")
    cmds.delete(sg)
    refused("lost_shading_group")
    shared_asset.write_new(folder/"NEGATIVE_LIVE.json",dict(status="PASS",checks=checks,baseline_digest=digest(baseline)))


def file_refusals(folder, checksum, qa):
    clone = qa/"negative-package"
    clone.mkdir()
    shutil.copytree(folder/"intake",clone/"intake")
    shutil.copytree(folder/"textures",clone/"textures")
    for name in (hand.SEAL,hand.SCENE,"Clean_Receipt.json","PILOT_INPUT_MANIFEST.json"):
        shutil.copyfile(folder/name,clone/name)
    results = {}
    for label, name, remove, reason in (
        ("missing_png",hand.PNG,True,"HOLD_ARTIFACT_PATH"),
        ("changed_png",hand.PNG,False,"HOLD_TEXTURE_DIGEST"),
        ("stale_receipt","Clean_Receipt.json",False,"JSON input changed"),
        ("changed_mb",hand.SCENE,False,"HOLD_MB_DIGEST"),
        ("interrupted_before_seal",hand.SEAL,True,"HOLD_ARTIFACT_PATH"),
    ):
        path = clone/name
        if remove:
            path.unlink()
        elif label == "stale_receipt":
            # A syntactically valid original receipt from a different execution.
            original = next((clone/"intake").glob("*/receipt.json"))
            shutil.copyfile(original,path)
        else:
            with path.open("ab") as dest:
                dest.write(b"substitution")
        try:
            hand.custody(clone,checksum)
        except ValueError as error:
            hand.require(reason in str(error),"HOLD_UNEXPECTED_REFUSAL "+str(error))
            results[label] = str(error)
        else:
            raise AssertionError("Accepted "+label)
        shutil.copyfile(folder/name,path)
    shared_asset.write_new(folder/"NEGATIVE_FILES.json",dict(status="PASS",checks=results,native_opens=0))


def main():
    phase, raw, checksum, raw_qa, *extra = sys.argv[1:]
    hand.require(phase in ("readback","control","plan","apply","deny","reopen","negative","file-refusals"),
                 "HOLD_UNKNOWN_PHASE")
    folder,qa = Path(raw).absolute(),Path(raw_qa).absolute()
    _, manifest = hand.custody(folder,checksum)
    hand.qa_host(qa,manifest,initialized=False)
    import maya.standalone
    maya.standalone.initialize(name="python")
    try:
        import maya.cmds as cmds
        cmds.workspace(str(qa/"workspace"),openWorkspace=True)
        hand.qa_host(qa,manifest)
        run(phase,folder,checksum,qa,extra)
    finally:
        maya.standalone.uninitialize()


if __name__=="__main__":
    main()
