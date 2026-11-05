"""Repackage a verified MAYA-027 pivot result from a portable CLEAN job."""
from copy import deepcopy
import json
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
PENDING_PREFIX = ".forge-repair-pending-"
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


def _source_check(cmds, package, source, actual):
    origins = source["source_files"]
    weld = read_bound_json(artifact(package, "provenance/Weld.json"), origins["Weld.json"])
    if not any("forge_weld_policy" in row for row in weld["meshes"]):
        return {"profile": "HISTORICAL_CLEAN", "no_weld_proof": "NOT_APPLICABLE"}
    require(all(row.get("forge_weld_policy") == "IDENTITY_ONLY" and row["merges"] == 0
                for row in weld["meshes"]), "HOLD_CONVERTER_WELD_POLICY")
    from mesh_scout_forge import clean_source, match_clean, verify_clean_materials
    receipt = read_bound_json(artifact(package, "provenance/Receipt.json"), origins["Receipt.json"])
    inputs = clean_source(artifact(package, "provenance/Source.glb"), origins["Source.glb"])
    rows = match_clean(inputs, {"baseline": actual}, receipt)
    verify_clean_materials(cmds, rows)
    return {"profile": "FORGE_CLEAN_IDENTITY_ONLY", "no_weld_proof": "VERIFIED_THIS_PROCESS", "meshes": rows}


def _same_issues(first, second):
    """Order can differ across native processes. Every field and multiplicity must agree."""
    def ordered(items):
        return sorted(json.dumps(item, sort_keys=True, allow_nan=False) for item in items)
    require(isinstance(first, list) and isinstance(second, list) and ordered(first) == ordered(second),
            "HOLD_REINSPECTION_MISMATCH")


def _residual_findings(report, live_before):
    """Subtract only the original live pivot findings owned by the verified operations."""
    _same_issues(live_before, report["issues_before"])
    require(all(issue["severity"] != "blocker" for issue in live_before), "HOLD_BLOCKING_FINDING")
    residual = list(live_before)
    for op in report["plan"]["operations"]:
        approved = op["issues"]
        require(op["tool"] == general_repair.PIVOT and approved
                and all(issue["code"] == "EXTERNAL_PIVOT" and issue["domain"] == "pivots_transforms"
                        and issue["severity"] == "review" and issue["origin"] == "live"
                        and issue["subject"] == op["subject"]
                        and issue["evidence"].get("kind") in ("rotate", "scale") for issue in approved),
                "HOLD_REPAIR_ISSUE_SCOPE")
        affected = [issue for issue in residual if issue["subject"] == op["subject"] and issue["code"] == "EXTERNAL_PIVOT"]
        _same_issues(affected, approved)
        for issue in affected:
            residual.remove(issue)
    _same_issues(residual, report["issues_after"])
    return residual


def _verify_live(cmds, package, source, expected, residual):
    actual = portable_clean.snapshot(package)
    portable_clean.equivalent(expected, actual)
    issues = scan_scene(package)["issues"]
    _same_issues(residual, issues)
    return _source_check(cmds, package, source, actual)


def _inventory(folder, source, source_pin):
    files = {"source/" + name for name in _files(source, source_pin)}
    files.update({CONTRACT, EXECUTION, SCENE})
    dirs = {p.as_posix() for name in files for p in Path(name).parents if p != Path(".")}
    pending = [folder]
    observed = set()
    while pending:
        for p in pending.pop().iterdir():
            require(local_file_path(str(p.absolute()), literal=True) is not None, "HOLD_PACKAGE_LINK")
            key = p.relative_to(folder).as_posix()
            observed.add(key)
            if key in dirs and p.is_dir():
                pending.append(p)
            else:
                require(key in files and p.is_file(), "HOLD_PACKAGE_INVENTORY")
    require(observed == files | dirs, "HOLD_PACKAGE_INVENTORY")


def validate_repair(package, seal, execution, report_pin, approved, out, qa):
    """In a fresh QA host, replan from the source and check the executor's product.

    Writes out/package only after constructing its complete sealed contents.
    Independent reopened delivery validation is a separate process and gate.
    """
    from maya import cmds

    package, execution, out, qa = map(Path, (package, execution, out, qa))
    require(local_file_path(str(out.absolute()), literal=True) is not None, "HOLD_OUTPUT_PATH")
    target = out / "package"
    require(not any(target.resolve().is_relative_to(p.resolve()) for p in (package, execution, qa)),
            "HOLD_OUTPUT_OVERLAPS_INPUT")
    require(not target.exists(), "HOLD_OUTPUT_EXISTS")
    source, host = portable_clean.custody(package, seal)
    clean_handoff.qa_host(qa, host)
    report_file = artifact(execution, "Agent_Report.json")
    report = read_bound_json(report_file, report_pin)
    expected = _expected(source, seal, report, approved)
    staged_source = qa / "workspace" / "forge-source.mb"
    portable_clean.copy_checked(artifact(package, portable_clean.SCENE), staged_source, source["scene_sha256"])
    portable_clean.open_verified(package / portable_clean.SCENE, staged_source, seal, qa)
    _source_check(cmds, package, source, source["baseline"])
    before = scan_scene(package)["issues"]
    residual = _residual_findings(report, before)
    plan = general_repair.build(report["inputs"], before, "bounds-center", None,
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
    proof = _verify_live(cmds, package, source, expected, residual)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=PENDING_PREFIX,dir=out) as scratch:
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
    return dict(status="SEALED_PENDING_REOPEN", contract_sha256=pin, scene=SCENE, source_check=proof,
                remaining_issues=residual)


def reopen_repair(folder, pin, qa):
    """Open the detached copy in another QA process and resolve only sealed PNGs."""
    from maya import cmds

    folder, qa = Path(folder), Path(qa)
    require(not any(part.startswith(PENDING_PREFIX) for part in folder.parts), "HOLD_PENDING_DELIVERY")
    record = read_bound_json(artifact(folder, CONTRACT), pin)
    require(record["schema"] == SCHEMA and record["state"] == "SEALED", "HOLD_DELIVERY_CONTRACT")
    source, host = portable_clean.custody(folder / "source", record["source_contract_sha256"])
    clean_handoff.qa_host(qa, host)
    require(record["producer_pid"] != os.getpid() and not cmds.file(q=True, sceneName=True)
            and not cmds.ls(type="mesh"), "HOLD_FRESH_READER")
    report = read_bound_json(artifact(folder, EXECUTION), record["execution_report_sha256"])
    expected = _expected(source, record["source_contract_sha256"], report, record["approved_plan"])
    _inventory(folder, source, record["source_contract_sha256"])
    original = folder / "source"
    reference = qa / "workspace" / "forge-delivery-source.mb"
    portable_clean.copy_checked(artifact(original, portable_clean.SCENE), reference, source["scene_sha256"])
    portable_clean.open_verified(original / portable_clean.SCENE, reference, record["source_contract_sha256"], qa)
    _source_check(cmds, original, source, source["baseline"])
    residual = _residual_findings(report, scan_scene(original)["issues"])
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
    proof = _verify_live(cmds, original, source, expected, residual)
    portable_clean.custody(folder / "source", record["source_contract_sha256"])
    require(sha256(artifact(folder, SCENE)) == record["scene_sha256"]
            and sha256(artifact(folder, EXECUTION)) == record["execution_report_sha256"]
            and sha256(artifact(folder, CONTRACT)) == pin, "HOLD_CHANGED_DELIVERY")
    return dict(status="VERIFIED_THIS_PROCESS", contract_sha256=pin, scene=SCENE,
                scene_sha256=record["scene_sha256"], approved_plan=record["approved_plan"],
                meshes=len(expected["meshes"]), materials=len(expected["materials"]),
                faces=sum(len(mesh["face_groups"]) for mesh in expected["meshes"].values()),
                snapshot_sha256=policy.digest(expected), source_check=proof, remaining_issues=residual, pid=os.getpid())


REVIEW = "Review.mb"
REVIEW_KINDS = {"CLEAN": "CLEAN_STRICT", "CLEAN_STRICT": "CLEAN_STRICT",
                "PRESERVE": "PRESERVE_VERIFIED", "PRESERVE_VERIFIED": "PRESERVE_VERIFIED",
                "REPAIRED": "REPAIRED"}


def _review_source(folder, pin, kind, qa):
    """Load only trusted sealed inputs and derive the expected result from their evidence."""
    from . import preserve_scene

    require(kind in REVIEW_KINDS, "HOLD_REVIEW_PROFILE")
    kind = REVIEW_KINDS[kind]
    if kind == "REPAIRED":
        repair = reopen_repair(folder, pin, qa)
        record = read_bound_json(artifact(folder, CONTRACT), pin)
        package = folder / "source"
        source, _ = portable_clean.custody(package, record["source_contract_sha256"])
        execution = read_bound_json(artifact(folder, EXECUTION), record["execution_report_sha256"])
        expected = _expected(source, record["source_contract_sha256"], execution, record["approved_plan"])
        return kind, package, source, expected, repair["source_check"], repair["remaining_issues"]
    source, host = portable_clean.custody(folder, pin)
    expected_schema = portable_clean.SCHEMA if kind == "CLEAN_STRICT" else preserve_scene.SCHEMA
    require(source.get("schema") == expected_schema, "HOLD_REVIEW_PROFILE")
    clean_handoff.qa_host(qa, host)
    staged = qa / "workspace" / "forge-review-source.mb"
    portable_clean.copy_checked(artifact(folder, portable_clean.SCENE), staged, source["scene_sha256"])
    original = portable_clean.open_verified(folder / portable_clean.SCENE, staged, pin, qa)
    if kind == "PRESERVE_VERIFIED":
        src = preserve_scene.original(folder, source["source_sha256"])
        proof = dict(profile=kind, geometry=original["readback"]["geometry"],
                     faces_assigned=original["readback"]["faces_assigned"])
        return kind, folder, source, src, proof, None
    from maya import cmds
    source_proof = _source_check(cmds, folder, source, source["baseline"])
    return kind, folder, source, source["baseline"], source_proof, None


def save_review(package, seal, kind, qa, dest):
    """Create a native scene bound to the operator's current package location, without replacement."""
    from maya import cmds

    package, qa, dest = map(Path, (package, qa, dest))
    require(dest.name == REVIEW and local_file_path(str(dest.absolute()), literal=True) is not None
            and dest.parent.is_dir() and not dest.exists() and not dest.resolve().is_relative_to(package.resolve()),
            "HOLD_REVIEW_OUTPUT")
    kind, _, _, _, source_proof, residual = _review_source(package, seal, kind, qa)
    with tempfile.TemporaryDirectory(prefix=PENDING_PREFIX, dir=dest.parent) as scratch:
        proj = Path(scratch) / REVIEW
        cmds.file(rename=str(proj))
        cmds.file(save=True, type="mayaBinary")
        pin = sha256(proj)
        # The new name appears only after persistence. A concurrent existing name causes a safe refusal.
        os.link(proj, dest)
    return dict(status="SAVED_AWAITING_REOPEN", scene=REVIEW, scene_sha256=pin, kind=kind,
                contract_sha256=seal, source_check=source_proof, remaining_issues=residual, pid=os.getpid())


def verify_review(package, seal, kind, qa, model, model_pin):
    """Fresh reader compares the saved artist-facing native scene with the sealed source."""
    from maya import cmds
    from . import preserve_scene, preserve_material

    package, qa, model = map(Path, (package, qa, model))
    require(model.name == REVIEW and local_file_path(str(model.absolute()), literal=True) is not None
            and not model.resolve().is_relative_to(package.resolve()), "HOLD_REVIEW_INPUT")
    kind, binding_root, source, expected, source_proof, residual = _review_source(package, seal, kind, qa)
    staged = qa / "workspace" / "forge-local-review.mb"
    portable_clean.copy_checked(model, staged, model_pin)
    _open_product(cmds, staged)
    if kind == "PRESERVE_VERIFIED":
        slots = {n for n, _ in preserve_material.SLOTS.values()}
        require(set(cmds.ls(type="file") or []) == slots, "HOLD_FILE_INVENTORY")
        require(cmds.getAttr("defaultRenderGlobals.currentRenderer") == "arnold"
                and not cmds.getAttr("defaultArnoldRenderOptions.autotx")
                and not cmds.getAttr("defaultArnoldRenderOptions.use_existing_tiled_textures"), "HOLD_REVIEW_RENDERER")
        live = preserve_scene.validate(binding_root, expected)
        require(source_proof["geometry"] == live["geometry"]
                and source_proof["faces_assigned"] == live["faces_assigned"], "HOLD_REVIEW_PRESERVE_READBACK")
    else:
        slots = portable_clean.bindings(expected)
        require(set(cmds.ls(type="file") or []) == set(slots), "HOLD_FILE_INVENTORY")
        for name, (relative, space) in slots.items():
            require(Path(cmds.getAttr(name + ".fileTextureName")) == artifact(binding_root, relative)
                    and cmds.getAttr(name + ".colorSpace") == space, "HOLD_REVIEW_TEXTURE")
        actual = portable_clean.snapshot(binding_root)
        portable_clean.equivalent(expected, actual)
        source_proof = _source_check(cmds, binding_root, source, actual)
        if kind == "REPAIRED":
            _same_issues(residual, scan_scene(binding_root)["issues"])
    if kind == "REPAIRED":
        record = read_bound_json(artifact(package, CONTRACT), seal)
        portable_clean.custody(binding_root, record["source_contract_sha256"])
        require(sha256(artifact(package, EXECUTION)) == record["execution_report_sha256"]
                and sha256(artifact(package, SCENE)) == record["scene_sha256"], "HOLD_CHANGED_DELIVERY")
    else:
        portable_clean.custody(package, seal)
    require(sha256(model) == model_pin, "HOLD_CHANGED_REVIEW")
    return dict(status="VERIFIED_THIS_PROCESS", kind=kind, scene=REVIEW, scene_sha256=model_pin,
                contract_sha256=seal, source_check=source_proof, remaining_issues=residual, pid=os.getpid())
