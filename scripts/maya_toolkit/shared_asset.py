"""Read-only boundary for a single static Mesh Scout Clean GLB job (P01)."""
from pathlib import Path, PureWindowsPath
import argparse
import json
import os
import re
import sys
import tempfile
from uuid import UUID

from .asset_paths import local_file_path
from .agent_inspector.policy import digest, registry
from .mirror_texture_transfer.files import read_bound_json, read_png, sha256
from .mirror_texture_transfer.geometry import Diagnostic


FORMAT = "unified-3d-asset/0.1"
BRIDGE = "maya-fbx-bridge-v2"
ADAPTER = "maya-adapter/"
FIXED = ("receipt.json", "payload.glb", ADAPTER + "material_manifest.json",
         ADAPTER + "clean_working.glb", ADAPTER + "import.fbx", ADAPTER + "mesh_scout_weld_report.json")


def require(condition, code):
    if not condition:
        raise ValueError(code)


def artifact(root, relative):
    """Untrusted references must be relative, under the job root and free of links."""
    require(isinstance(relative, str) and relative and not PureWindowsPath(relative).anchor
            and not set(relative).intersection("\\:$%") and ".." not in relative.split("/"),
            "HOLD_ARTIFACT_PATH")
    path = local_file_path(relative, Path(root))
    require(path is not None and path.is_file(), "HOLD_ARTIFACT_PATH")
    return path


def verify_binary_fbx(path):
    with path.open("rb") as fbx:
        require(fbx.read(23) == b"Kaydara FBX Binary  \x00\x1a\x00", "HOLD_FBX_HEADER")
        require(path.stat().st_size >= 192, "HOLD_FBX_TRUNCATED")
        fbx.seek(-16, os.SEEK_END)
        require(fbx.read() == bytes.fromhex("f85a8c6adef5d97eece90ce3758f290b"), "HOLD_FBX_FOOTER")


def verify_qa(executable, approved_executable, profile, qa_root, *, batch, api, autosave, workspace):
    """Arguments from the local host probe, never from browser or receipt fields."""
    root = Path(qa_root).resolve(strict=True)
    exe = Path(executable).resolve(strict=True)
    require(exe.name.lower() == "mayapy.exe" and exe == Path(approved_executable).resolve(strict=True)
            and batch is True and api == 20260300 and not autosave, "HOLD_MAYA_IDENTITY")
    require(Path(profile).resolve(strict=True) == root / "profile"
            and Path(workspace).resolve(strict=True) == root / "workspace", "HOLD_WORKING_MAYA")


def verify_bridge(health):
    require(health.get("running") is True and health.get("protocol") == "mesh-scout/v1"
            and health.get("version") == "0.6.0", "HOLD_BRIDGE_VERSION")


def bind(job, pins):
    """pins is an independent operator inventory of path -> SHA256, never receipt-supplied."""
    job = Path(job).absolute()
    require(len(pins) == len(FIXED) + 1 and set(FIXED) <= pins.keys(), "HOLD_INCOMPLETE_PINS")
    extra = next(iter(pins.keys() - set(FIXED)))
    require(re.fullmatch(r"maya-adapter/textures/[a-f0-9]{24}\.png", extra), "HOLD_TEXTURE_NAME")
    files = {}
    for name, expected in pins.items():
        path = artifact(job, name)
        require(sha256(path) == expected, "HOLD_CHANGED_INPUT " + name)
        files[name] = {"path": name, "sha256": expected, "bytes": path.stat().st_size}

    def doc(name):
        return read_bound_json(artifact(job, name), pins[name])

    receipt = doc("receipt.json")
    meta = doc(ADAPTER + "material_manifest.json")
    weld = doc(ADAPTER + "mesh_scout_weld_report.json")
    job_id = str(UUID(receipt["job_id"]))
    require(job.name == job_id == receipt["transaction_journal"]["job_id"], "HOLD_JOB_ID")
    require(meta["format"] == BRIDGE, "HOLD_BRIDGE_VERSION")
    clean = receipt["clean_maya_receipt"]
    require(receipt.get("status") == "done" and receipt.get("clean_status") == "CLEAN_PASS"
            and receipt.get("clean_delivered") is True and clean.get("status") == "SOURCE_QA_PASS"
            and clean.get("old_uuid_matrix_preserved") is True and receipt["rollback"]["status"] == "NOT_REQUIRED"
            and not receipt["missing_assets"] and not receipt["transaction_journal"]["outside_dependencies"]
            and meta["clean_maya"]["status"] == weld["status"] == "PASS", "HOLD_CLEAN_IMPORT")
    source = pins["payload.glb"]
    require(len(receipt["files"]) == 1, "HOLD_SOURCE_INVENTORY")
    require(receipt["files"][0] == {"path":"payload.glb", "size":files["payload.glb"]["bytes"], "sha256":source}
            and receipt["payload_sha256"] == clean["source_glb_sha256"] == clean["source_asset_sha256"]
            == meta["source_sha256"] == weld["source_glb_sha256"] == weld["source_asset_sha256"] == source
            and meta["source"] == "payload.glb" and meta["source_format"] == ".glb"
            and meta["generated_fbx"] == "import.fbx" and meta["weld_report"] == "mesh_scout_weld_report.json",
            "HOLD_SOURCE_BINDING")
    require(meta["working_glb_sha256"] == clean["working_glb_sha256"] == weld["working_glb_sha256"]
            == pins[ADAPTER + "clean_working.glb"], "HOLD_WORKING_GLB")
    require(len(clean["meshes"]) == len(clean["materials"]) == len(meta["materials"]) == len(meta["images"]) == 1,
            "HOLD_OUTSIDE_SINGLE_MESH_BASECOLOR_SCOPE")
    material, image, graph = meta["materials"][0], meta["images"][0], clean["materials"][0]
    require(re.fullmatch(r"[a-f0-9]{24}\.png", image["name"]) and
            material["textures"].get("baseColor") == image["name"], "HOLD_TEXTURE_NAME")
    texture = ADAPTER + "textures/" + image["name"]
    require(set(pins) == {*FIXED, texture} and pins[texture] == image["sha256"] == graph["png_sha256"]
            and image["size"] == files[texture]["bytes"] and graph["source_material"] == material["name"]
            and graph["png_exists"] is True and graph["color_space"] == "sRGB", "HOLD_TEXTURE_BINDING")
    read_png(artifact(job, texture))
    mesh = clean["meshes"][0]
    require(clean["normalization_mode"] == "bottom_center_static_cm_Y_up" and
            all(mesh.get(k) == v for k,v in weld["meshes"][0]["after"].items()) and
            re.fullmatch(r"[0-9a-f]{64}", mesh["face_corner_data_sha256"]), "HOLD_MESH_BINDING")
    verify_binary_fbx(artifact(job, ADAPTER + "import.fbx"))
    return dict(schema=FORMAT, asset_id=source, job_id=job_id, files=files, bridge_format=BRIDGE,
                clean_root=clean["root"], geometry=mesh, material=graph, source_material=material["name"],
                converted_material=material["fbx_name"], source_coordinates="not measured",
                maya_coordinates=dict(up="Y", unit="cm", normalization=clean["normalization_mode"],
                                      bounds=clean["resulting_bbox"], trs=clean["TRS"]),
                import_status=receipt["clean_status"], rollback=receipt["rollback"]["status"],
                limitations=receipt["warnings"], status="READY_FOR_INSPECTION")


def compare(contract, measured):
    """A single-mesh job must match the clean corners, face coverage, BaseColor and placement."""
    mesh = contract["geometry"]
    checks = {
        "clean_corner_fingerprint": measured["corner_sha256"] == mesh["face_corner_data_sha256"],
        "vertices": measured["vertices"] == mesh["vertices"],
        "faces": measured["faces"] == mesh["faces"],
        "uv_sets": measured["uv_sets"] == mesh["uv_sets"],
        "placement": measured["bounds"] == contract["maya_coordinates"]["bounds"],
        "basecolor_per_face": measured["face_basecolor_sha256"] == [contract["material"]["png_sha256"]] * mesh["faces"],
        "units": (measured["up_axis"], measured["linear_unit"]) == ("y", "cm"),
        "static_single_mesh": measured["static_single_mesh"] is True,
    }
    return {"checks": checks, "status": "MATCH" if all(checks.values()) else "HOLD_REPRESENTATION_MISMATCH"}


def link_reports(job, pins, contract, scan_path, visual_report_path, package_dir):
    """Read terminal diagnostics, verify their contents and reopen every frame before linking."""
    from .visual_inspector.analysis import open_package

    require(bind(job, pins) == contract, "HOLD_STALE_CONTRACT")
    expected = {"model": pins[ADAPTER + "import.fbx"], "source": None, "target": None}
    reports = []
    for path in (scan_path, visual_report_path):
        digest = sha256(path)
        report = read_bound_json(path, digest)
        require(report.get("tool_id") == "MAYA-026" and report["inputs"] == expected and
                report["status"] == "INSPECTION_ONLY" and report["originals_unchanged"] is True and
                not report["actions"] and not report.get("failure"), "HOLD_TOOLKIT_REPORT")
        reports.append((report, digest))
    (scan, scan_hash), (visual, visual_hash) = reports
    package, images = open_package(package_dir)
    require("INSPECT" in scan["phases"] and "CAPTURE" not in scan["phases"]
            and visual.get("planner") == "MAYA-028" and "VALIDATE" in visual["phases"]
            and visual["visual_package"]["package_id"] == package["package_id"]
            and package["inputs"] == {"model":expected["model"]}
            and scan["model_scan"] == visual["model_scan"] == package["inspector"], "HOLD_VISUAL_BINDING")
    return {"technical_report_sha256":scan_hash, "visual_report_sha256":visual_hash,
            "package_id":package["package_id"], "frame_count":len(images), "art_review":"NOT_VERIFIED"}


def build_record(job, manifest_path, manifest_sha256, run):
    """Join private, locally produced observations. This record never authorizes a fix."""
    manifest = read_bound_json(manifest_path, manifest_sha256)
    run = Path(run).resolve(strict=True)
    require(Path(job).resolve(strict=True) == run.parent / "intake" / manifest["job_id"], "HOLD_JOB_ROOT")
    pins = manifest["pins"]
    contract = bind(job, pins)
    require(contract["job_id"] == manifest["job_id"], "HOLD_WRONG_JOB")
    links = link_reports(job, pins, contract, artifact(run, "scan/Agent_Report.json"),
                         artifact(run, "visual/Agent_Report.json"), artifact(run, "visual/Visual/Package.json").parent)
    references = {}

    def evidence(name):
        path = artifact(run, name)
        checksum = sha256(path)
        references[name] = checksum
        return read_bound_json(path, checksum)

    observations = {}
    for phase, name in (("clean", "clean-check.json"), ("scan", "fbx-check.json")):
        host = evidence(phase + "-environment.json")
        measurement = evidence(name)
        require(host["api"] == 20260300 and host["batch"] is True and host["auto_save"] is False
                and measurement["pid"] == host["pid"] and measurement["job_id"] == contract["job_id"]
                and measurement["receipt_sha256"] == pins["receipt.json"]
                and measurement["fbx_sha256"] == pins[ADAPTER + "import.fbx"], "HOLD_MEASUREMENT_CONTEXT")
        observations[phase] = compare(contract, measurement["readback"])
        if phase == "clean":
            verify_bridge(measurement["bridge"])
            fresh = evidence("fresh-clean-receipt.json")
            require(references["fresh-clean-receipt.json"] == measurement["fresh_receipt_sha256"]
                    and fresh["job_id"] == measurement["fresh_job"] and fresh["clean_status"] == "CLEAN_PASS"
                    and fresh["payload_sha256"] == fresh["clean_maya_receipt"]["source_glb_sha256"] == contract["asset_id"]
                    and observations[phase]["status"] == "MATCH", "HOLD_CLEAN_ATTESTATION")
        else:
            require(measurement["agent_report_sha256"] == links["technical_report_sha256"], "HOLD_SCAN_BINDING")

    plan = evidence("plan/Agent_Report.json")
    require(plan["planner"] == "MAYA-027" and plan["mode"] == "dry_run" and not plan["actions"]
            and plan["inputs"] == {"model":pins[ADAPTER + "import.fbx"], "source":None, "target":None}
            and plan["originals_unchanged"] is True and not plan.get("failure"), "HOLD_PLAN_BINDING")
    tools = registry()
    require(all(tool in tools and tools[tool]["role"] == "fix" for tool in plan["plan"]["steps"]),
            "HOLD_UNKNOWN_TOOL")
    state = observations["scan"]["status"]
    if state == "MATCH":
        state = {"DRY_RUN":"REVIEW_PLAN", "INSPECTION_ONLY":"INSPECTION_ONLY",
                 "BLOCKED":"HOLD_PLANNER"}.get(plan["status"], "HOLD_PLAN_STATUS")
    require(bind(job, pins) == contract and sha256(manifest_path) == manifest_sha256, "HOLD_CHANGED_INPUT")
    contract.update(status=state, observations=observations, inspector=links, evidence_sha256=references,
                    manifest_sha256=manifest_sha256, provenance=manifest["source_provenance"],
                    source_revision=manifest["bridge_source"], toolkit_base=manifest["toolkit_base"],
                    asset_root="intake/" + contract["job_id"], evidence_root=Path(run).name,
                    plan={"id":plan["plan"]["id"], "status":plan["status"], "steps":plan["plan"]["steps"]},
                    approval="NOT_GRANTED", repaired_scene=None)
    contract["contract_id"] = digest(contract)
    return contract


def write_new(path, record):
    """Create a complete new record or leave the destination absent (local hard-link capable FS)."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        staging = Path(temporary.name)
    try:
        with staging.open("w", encoding="utf-8") as stream:
            json.dump(record, stream, indent=2, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(staging, path)
    finally:
        staging.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("job", "manifest", "run", "output"):
        parser.add_argument("--" + argument, required=True, type=Path)
    parser.add_argument("--manifest-sha256", required=True, help="Independent operator pin")
    args = parser.parse_args()
    try:
        require(args.output.parent.resolve(strict=True) == args.run.resolve(strict=True).parent, "HOLD_OUTPUT_ROOT")
        record = build_record(args.job, args.manifest, args.manifest_sha256, args.run.resolve(strict=True))
        write_new(args.output, record)
        print(record["status"], record["contract_id"])
        return 2 if record["status"].startswith("HOLD") else 0
    except (ValueError, OSError, TypeError, KeyError, IndexError, RuntimeError, Diagnostic) as error:
        print("HOLD:", error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
