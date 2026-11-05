"""Repackage a verified MAYA-027 pivot result from a portable CLEAN job."""
from copy import deepcopy
import os
from pathlib import Path
import tempfile

from . import clean_handoff, portable_clean, shared_asset
from .agent_inspector import general_repair, policy
from .agent_inspector.inspection import scan_scene
from .asset_paths import local_file_path
from .mirror_texture_transfer.files import read_bound_json, sha256


CONTRACT = "Repair_Contract.json"
SCENE = "Repaired.mb"
EXECUTION = "Execution_Report.json"
SCHEMA = "forge-clean-pivot-delivery/1"
IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
require = shared_asset.require
artifact = shared_asset.artifact


def _expected(source, source_pin, report, approved):
    require(source.get("schema") == portable_clean.SCHEMA, "HOLD_REPAIR_PROFILE")
    plan = report["plan"]
    require(report.get("planner") == "MAYA-027" and report.get("originals_unchanged") is True
            and report.get("technical_validation") == "VERIFIED_THIS_RUN"
            and report.get("status") == "TECHNICALLY_VERIFIED"
            and report["inputs"].get("portable_contract_sha256") == source_pin
            and report["inputs"]["model"] == source["scene_sha256"]
            and plan["id"] == approved and plan["status"] == "PLANNED"
            and plan["requires_confirmation"] is True and not plan["refusals"]
            and set(report["verified_outputs"]) == {SCENE}, "HOLD_APPROVAL_OR_RESULT")
    ops = plan["operations"]
    require(ops and plan["steps"] == [general_repair.PIVOT] * len(ops)
            and len(report["actions"]) == len(ops)
            and len({op["subject"] for op in ops}) == len(ops), "HOLD_PIVOT_SCOPE")
    baseline = deepcopy(source["baseline"])
    coords = {mesh["coordinates"]["node"]: mesh["coordinates"] for mesh in baseline["meshes"].values()}
    contract = policy.registry()[general_repair.PIVOT]
    for op, action in zip(ops, report["actions"]):
        node = op["subject"]
        require(op["tool"] == action["tool"] == general_repair.PIVOT and node == action["subject"]
                and action["verification"] == "VERIFIED_THIS_RUN"
                and node in coords and coords[node]["world_matrix"] == IDENTITY, "HOLD_PIVOT_SCOPE")
        policy.verify_contract(contract, action["checks"])
        for local, world in (("rotatePivot", "rotate"), ("scalePivot", "scale")):
            coords[node]["local_pivots"][local] = op["value"]
            coords[node]["world_pivots"][world] = op["value"]
    return baseline


def _files(source, source_pin):
    files = {portable_clean.SEAL: source_pin, portable_clean.SCENE: source["scene_sha256"]}
    files.update({"provenance/" + name: value for name, value in source["source_files"].items()})
    for path, _ in portable_clean.bindings(source["baseline"]).values():
        files[path] = Path(path).stem
    return files


def _open_product(cmds, path):
    cmds.file(str(path), open=True, force=True, type="mayaBinary",
              executeScriptNodes=False, loadReferenceDepth="none")
    require(not cmds.file(q=True, reference=True), "HOLD_REFERENCE")


def _verify_live(folder, expected):
    portable_clean.equivalent(expected, portable_clean.snapshot(folder))
    issues = scan_scene(folder)["issues"]
    require(not issues, "HOLD_REPAIRED_ISSUES")


def validate_repair(package, seal, execution, report_pin, approved, out, qa):
    """In a fresh QA host, replan from the source and check the executor's product.

    Writes out/package only after constructing its complete sealed contents.
    Independent reopened delivery validation is a separate process and gate.
    """
    from maya import cmds

    package, execution, out, qa = map(Path, (package, execution, out, qa))
    require(local_file_path(str(out.absolute()), literal=True) is not None, "HOLD_OUTPUT_PATH")
    target = out / "package"
    require(not target.exists(), "HOLD_OUTPUT_EXISTS")
    source, host = portable_clean.custody(package, seal)
    clean_handoff.qa_host(qa, host)
    report_file = artifact(execution, "Agent_Report.json")
    report = read_bound_json(report_file, report_pin)
    expected = _expected(source, seal, report, approved)
    staged_source = qa / "workspace" / "forge-source.mb"
    portable_clean.copy_checked(artifact(package, portable_clean.SCENE), staged_source, source["scene_sha256"])
    portable_clean.open_verified(package / portable_clean.SCENE, staged_source, seal, qa)
    plan = general_repair.build(report["inputs"], scan_scene(package)["issues"], "bounds-center", None,
                                asset_dir=package)
    require(plan == report["plan"], "HOLD_STALE_OR_CHANGED_PLAN")
    staged_product = qa / "workspace" / "forge-applied.mb"
    product = artifact(execution, "work_products/" + SCENE)
    product_pin = report["verified_outputs"][SCENE]
    portable_clean.copy_checked(product, staged_product, product_pin)
    _open_product(cmds, staged_product)
    slots = portable_clean.bindings(expected)
    require(set(cmds.ls(type="file") or []) == set(slots), "HOLD_FILE_INVENTORY")
    for name, (relative, _) in slots.items():
        require(Path(cmds.getAttr(name + ".fileTextureName")) == artifact(package, relative), "HOLD_REPAIRED_TEXTURE")
    _verify_live(package, expected)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as scratch:
        pending = Path(scratch) / "package"
        nested = pending / "source"
        nested.mkdir(parents=True)
        for relative, file_pin in _files(source, seal).items():
            dest = nested / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            portable_clean.copy_checked(artifact(package, relative), dest, file_pin)
        portable_clean.custody(nested, seal)
        portable_clean.copy_checked(report_file, pending / EXECUTION, report_pin)
        for name, (_, space) in slots.items():
            cmds.setAttr(name + ".fileTextureName", "", type="string")
            cmds.setAttr(name + ".colorSpace", space, type="string")
            require(not cmds.getAttr(name + ".fileTextureName"), "HOLD_DETACH")
        cmds.file(rename=str(pending / SCENE))
        cmds.file(save=True, type="mayaBinary")
        portable_clean.custody(package, seal)
        require(sha256(product) == product_pin and sha256(report_file) == report_pin, "HOLD_CHANGED_EXECUTION")
        shared_asset.write_new(pending / CONTRACT, dict(schema=SCHEMA, state="SEALED", producer_pid=os.getpid(),
                               source_contract_sha256=seal, execution_report_sha256=report_pin,
                               approved_plan=approved, scene_sha256=sha256(pending / SCENE)))
        pin = sha256(pending / CONTRACT)
        pending.rename(target)
    return dict(status="SEALED_PENDING_REOPEN", contract_sha256=pin, scene=SCENE)


def reopen_repair(folder, pin, qa):
    """Open the detached copy in another QA process and resolve only sealed PNGs."""
    from maya import cmds

    folder, qa = Path(folder), Path(qa)
    record = read_bound_json(artifact(folder, CONTRACT), pin)
    require(record["schema"] == SCHEMA and record["state"] == "SEALED", "HOLD_DELIVERY_CONTRACT")
    source, host = portable_clean.custody(folder / "source", record["source_contract_sha256"])
    clean_handoff.qa_host(qa, host)
    require(record["producer_pid"] != os.getpid() and not cmds.file(q=True, sceneName=True)
            and not cmds.ls(type="mesh"), "HOLD_FRESH_READER")
    report = read_bound_json(artifact(folder, EXECUTION), record["execution_report_sha256"])
    expected = _expected(source, record["source_contract_sha256"], report, record["approved_plan"])
    files = {"source/" + name for name in _files(source, record["source_contract_sha256"])}
    files.update({CONTRACT, EXECUTION, SCENE})
    require({p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()} == files,
            "HOLD_PACKAGE_INVENTORY")
    staged = qa / "workspace" / "forge-delivery.mb"
    portable_clean.copy_checked(artifact(folder, SCENE), staged, record["scene_sha256"])
    _open_product(cmds, staged)
    slots = portable_clean.bindings(expected)
    require(set(cmds.ls(type="file") or []) == set(slots), "HOLD_FILE_INVENTORY")
    for name, (relative, space) in slots.items():
        require(not cmds.getAttr(name + ".fileTextureName") and cmds.getAttr(name + ".colorSpace") == space,
                "HOLD_EMBEDDED_PATH_OR_COLOR_SPACE")
        path = artifact(folder / "source", relative)
        cmds.setAttr(name + ".fileTextureName", path.as_posix(), type="string")
        cmds.setAttr(name + ".colorSpace", space, type="string")
    _verify_live(folder, expected)
    portable_clean.custody(folder / "source", record["source_contract_sha256"])
    require(sha256(artifact(folder, SCENE)) == record["scene_sha256"]
            and sha256(artifact(folder, EXECUTION)) == record["execution_report_sha256"]
            and sha256(artifact(folder, CONTRACT)) == pin, "HOLD_CHANGED_DELIVERY")
    return dict(status="VERIFIED_THIS_PROCESS", contract_sha256=pin, scene=SCENE,
                scene_sha256=record["scene_sha256"], approved_plan=record["approved_plan"],
                meshes=len(expected["meshes"]), materials=len(expected["materials"]),
                faces=sum(len(mesh["face_groups"]) for mesh in expected["meshes"].values()),
                snapshot_sha256=policy.digest(expected), pid=os.getpid())
