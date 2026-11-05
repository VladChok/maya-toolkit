"""Closed dispatch in a fresh mayapy process. No reports or contracts supply Python callables."""
import json
from collections import Counter
from pathlib import Path
import shutil
import tempfile

from ..mirror_texture_transfer import Settings, maya
from ..mirror_texture_transfer.files import sha256, read_png, read_bound_json
from ..mirror_texture_transfer.geometry import Diagnostic
from ..uv_conflict_inspector import inspect_scene
from . import policy
from .inspection import scan_scene
from .squid_recipe import repair_copy


def write_json(path, payload):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2, allow_nan=False)


def uv_check(inputs, texture, opts, *, candidate=None):
    request = "CHECK_CANDIDATE" if candidate else "MIRROR_REQUEST"
    tool = policy.select(policy.registry(), "inspect", [request], policy.facts(inputs, None))
    if not tool or tool["id"] != "MAYA-025":
        raise ValueError("No registered UV inspector for this request")
    result = inspect_scene(inputs["source"], inputs["target"], texture, settings=opts, candidate_path=candidate)
    if result.get("status") != "DIAGNOSTIC":
        policy.verify_contract(tool, dict(scene_readback=result.get("scene_readback_unchanged"),
                                          input_sha256=result.get("texture_sha256") == inputs["texture"]))
    return result


def uv_issues(uv, target, origin):
    if not uv:
        return []
    pairs = [dict(triangles=p["triangles"], area_uv2=p["area_uv2"], shared_centers=p["shared_centers"],
                  witnesses=p.get("witnesses", [])[:1]) for p in uv.get("overlaps", [])
             if p["scope"] != "source_read_only"]
    return [policy.issue(v["code"], "uv", target, v.get("message", v["code"]), origin=origin,
                         tool="MAYA-025", details=v.get("details", {}), writable_pairs=pairs)
            for v in uv["issues"]]


def write_summary(out, report):
    lines = ["# Maya Agent Inspector", "", f"Run status: {report['status']}.",
             f"Technical validation: {report['technical_validation']}. "
             f"Visual QA: {report['visual_qa']}. Production: {report['production']}.", ""]
    if "model_scan" in report:
        scan = report["model_scan"]
        lines.append(f"Inspected {scan['meshes']} evaluated meshes and {scan['file_nodes']} file texture nodes.")
    if "historical_comparison" in report:
        lines.append(f"Historical UV report agrees with the fresh measurements: {report['historical_comparison']['agrees_with_live']}.")
    if "plan" in report:
        intent = report["plan"]
        lines.extend(["", "Plan: " + (" -> ".join(intent["steps"]) or intent["reason"] or "inspection only"),
                      "Plan digest: " + intent["id"]])
        for refusal in intent.get("refusals", []):
            lines.append(f"Refused {refusal['subject']}: {', '.join(refusal['reasons'])}.")
        for proposal in intent.get("uv_plans", []):
            lines.append(f"UV analysis of {proposal['subject']}: {proposal['status']}. "
                         + proposal.get("reason", proposal.get("proof", "")))
    for label in ("issues_before", "issues_after"):
        if label in report:
            counts = Counter(i["code"] for i in report[label])
            lines.append(label.replace("_", " ").capitalize() + ": " + (", ".join(f"{k} ({v})" for k,v in counts.items()) or "none"))
    for event in report["actions"]:
        lines.append(f"{event['tool']}: {event['verification']}.")
        if "metrics" in event:
            lines.append(f"Covered {event['metrics']['covered_texels']} target texels. "
                         f"Changed protected bilinear taps: {event['writes']['protected_filter']}.")
    if "failure" in report:
        lines.append(report["failure"]["message"])
    lines.extend(["", "See Agent_Report.json for per-object findings and evidence."])
    with (out/"Agent_Report.md").open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines)+"\n")


def native_adapter(args):
    if getattr(args, "portable_contract_sha256", None):
        from .. import portable_clean
        return portable_clean
    from .. import clean_handoff
    return clean_handoff


def inspect_and_run(args, out, stage, report):
    import maya.cmds as cmds
    if not cmds.about(batch=True) or cmds.file(q=True, sceneName=True) or cmds.ls(type="mesh"):
        raise ValueError("Requires an empty disposable standalone scene")
    report["maya_api"] = cmds.about(apiVersion=True)
    paths = {"model": args.model.resolve()}
    if getattr(args, "project_source", None):
        paths["project_source"] = args.project_source.resolve()
    if getattr(args, "project_basecolor", None):
        if not (args.visual_capture and not args.apply and not args.general_repair and not args.texture and "project_source" in paths):
            raise ValueError("HOLD_PROJECT_DIAGNOSTIC_ONLY")
        paths["project_basecolor"] = args.project_basecolor.resolve()
    if getattr(args, "project_head", None):
        if not (args.visual_capture and not args.apply and not args.general_repair and not args.texture and "project_source" in paths):
            raise ValueError("HOLD_SID_HEAD_DIAGNOSTIC_ONLY")
        paths.update(head_receipt=args.head_receipt.resolve(), head_attachment=args.head_attachment.resolve())
    if args.texture:
        paths["texture"] = args.texture.resolve()
    if args.history:
        paths["history"] = args.history.resolve()
    if getattr(args, "asset_profile", None):
        paths["asset_profile"] = args.asset_profile.resolve()
    hashes = {k:sha256(v) for k,v in paths.items()}
    inputs = dict(hashes, source=args.source, target=args.target)
    report["inputs"] = inputs
    try:
        portable = getattr(args, "portable_contract_sha256", None)
        native = portable or getattr(args, "clean_contract_sha256", None)
        if native:
            if (args.model.suffix.lower() != ".mb" or args.source or args.target or args.texture or args.history
                    or not getattr(args, "qa_root", None)):
                raise ValueError("HOLD_UNSUPPORTED_CLEAN_REQUEST")
            inputs["portable_contract_sha256" if portable else "clean_contract_sha256"] = native
        elif args.model.suffix.lower() != ".fbx":
            raise ValueError("A native scene requires the independently pinned Clean handoff")
        model_copy = stage/("asset.mb" if native else "asset.fbx")
        shutil.copyfile(paths["model"], model_copy)
        texture = None
        if "texture" in paths:
            texture = stage/"BaseColor.png"
            shutil.copyfile(paths["texture"], texture)
        if sha256(model_copy) != hashes["model"] or (texture and sha256(texture) != hashes["texture"]):
            raise ValueError("Input changed during staging")
        if native:
            report["clean_handoff"] = native_adapter(args).open_verified(paths["model"],model_copy,native,args.qa_root)
            if report["clean_handoff"].get("policy")=="PRESERVE_VERIFIED" and (args.apply or args.general_repair):
                raise ValueError("HOLD_PRESERVE_INSPECTION_ONLY")
        else:
            cmds.loadPlugin("fbxmaya", quiet=True)
            cmds.file(str(model_copy), i=True, type="FBX", executeScriptNodes=False, ignoreVersion=True)
            if "project_basecolor" in paths:
                from ..forge.project_material import bind
                report["project_material"] = bind(cmds, paths["model"].parent, args.project_conversion, args.project_material_source)
                # Seal while the verified production face partitions and shader are still active.
                from ..forge.material_scene import seal
                data, folder, host = args.project_scene
                report["material_seal"] = seal(cmds, paths["project_source"], hashes["project_source"], data,
                                               report["project_material"], paths["project_basecolor"], folder, host)
        report["phases"].append("INSPECT")
        model = scan_scene(paths["model"].parent)
        report["model_scan"] = model
        findings = list(model["issues"])
        image = None
        if texture:
            try:
                image, _, _ = read_png(texture)
            except (Diagnostic, ValueError, OSError) as exc:
                findings.append(policy.issue("INVALID_BASECOLOR", "materials_textures", "BaseColor", str(exc)))
        pair = bool(args.source and args.target and args.source != args.target)
        if (args.source or args.target) and not (pair and texture):
            findings.append(policy.issue("INCOMPLETE_MIRROR_REQUEST", "execution", "scene",
                                         "Mirror requires distinct explicit regions and a texture."))
        opts = Settings(exact_crossing_pair=policy.pinned(inputs))
        uv = None
        if pair and texture:
            uv = uv_check(inputs, texture, opts)
            write_json(out/"UV_Before.json", uv)
        if args.history:
            old = policy.uv_summary(read_bound_json(paths["history"], hashes["history"]))
            live = policy.uv_summary(uv) if uv and uv.get("schema_version")==1 else None
            report["historical_comparison"] = dict(origin="historical", summary=old, agrees_with_live=old==live)
            if old != live:
                findings.append(policy.issue("HISTORICAL_REPORT_MISMATCH", "execution", "UV report",
                                             "Historical evidence does not match this run."))
        report["phases"].extend(["ISSUE", "PLAN"])
        report["issues_before"] = findings + uv_issues(uv, args.target, "live")
        if getattr(args, "visual_capture", False):
            from ..visual_inspector.capture import capture
            from ..visual_inspector.presets import profile
            report["planner"] = "MAYA-028"
            settings = profile(read_bound_json(paths["asset_profile"], hashes["asset_profile"])
                               if "asset_profile" in paths else {})
            if not model["meshes"] or (texture and image is None):
                report["status"] = "BLOCKED"
            elif args.dry_run:
                report.update(status="DRY_RUN", capture_intent="Six camera poses, five passes each and one UV layout")
            else:
                if getattr(args, "project_head", None):
                    from ..forge.sid_head_display import capture_vertex_colors
                    report["sid_head"] = capture_vertex_colors(cmds, args, hashes)
                report["visual_package"] = capture(out/"Visual", stage, args, hashes, model, image, settings=settings,
                                                   project_material=report.get("project_material"), sid_head=report.get("sid_head"))
                report.update(status="INSPECTION_ONLY", phases=report["phases"]+["CAPTURE","VALIDATE"])
            return
        if getattr(args, "general_repair", False):
            from .general_repair import execute
            execute(args, out, stage, report, inputs, model_copy, texture, image, findings)
            return
        intent = policy.plan(inputs, findings, uv)
        report["plan"] = intent
        if intent["status"] != "PLANNED":
            report["status"] = intent["status"]
            return
        if not args.apply:
            report["status"] = "DRY_RUN"
            return
        if (intent["requires_confirmation"] or args.approve_plan is not None) and args.approve_plan != intent["id"]:
            report["status"] = "CONFIRMATION_REQUIRED"
            return
        report["phases"].append("FIX")
        current = uv
        products = out/"work_products"
        products.mkdir()
        candidate = None
        outputs = {}
        for tool_id in intent["steps"]:
            if sha256(model_copy) != hashes["model"] or sha256(texture) != hashes["texture"]:
                raise ValueError("Staged input changed after planning")
            available = policy.facts(inputs, current)
            contract = policy.authorize(tool_id, intent, available, args.apply, args.approve_plan)
            event = dict(tool=tool_id, verification="NOT_VERIFIED", required=contract["verification"])
            report["actions"].append(event)
            if tool_id == "SQUID-UV-001":
                scene_path = products/"Squid_UV_Repaired.mb"
                event["readback"] = repair_copy(args.source, args.target, model_copy, texture, scene_path)
                current = uv_check(inputs, texture, opts)
                write_json(out/"UV_After_Repair.json", current)
                if not policy.is_clear(current, inputs["texture"]):
                    raise ValueError("Reopened repair failed MAYA-025")
                outputs[scene_path.name] = sha256(scene_path)
                readback = event["readback"]
                evidence = dict(one_uv_changed=readback["uv_id"] == 424 and readback["uv_assignments_unchanged"],
                                protected_meshes_unchanged=readback["protected_meshes_unchanged"] == model["meshes"]-1,
                                fresh_uv_clear=True)
            elif tool_id == "MAYA-024":
                pre_bake_regions = current["regions"]
                preview = maya.prepare(args.source, args.target, texture, stage/".pending-preview",
                                       settings=opts, agent_plan_id=intent["id"])
                transfer = json.loads((preview/"Transfer_Report.json").read_text(encoding="utf-8"))
                if transfer.get("status") != "READY_FOR_REVIEW":
                    raise ValueError("MAYA-024 diagnostic: " + str(transfer.get("issues")))
                candidate = preview/"BaseColor_Preview.png"
                candidate_sha = sha256(candidate)
                current = uv_check(inputs, texture, opts, candidate=candidate)
                write_json(out/"UV_After_Bake.json", current)
                if current.get("regions") != pre_bake_regions or not policy.validate_bake(transfer, current, inputs, candidate_sha):
                    raise ValueError("Missing or negative post-bake evidence")
                event["metrics"] = transfer["metrics"]
                event["writes"] = current["writes"]
                outputs["preview/"+candidate.name] = candidate_sha
                evidence = dict(full_coverage=True, candidate_sha256=True, protected_writes_zero=True)
            else:
                raise ValueError("No built-in handler for registered ID")
            after = scan_scene(paths["model"].parent)
            report["issues_after"] = after["issues"] + uv_issues(current, args.target, "live")
            if any(f not in model["issues"] or f["severity"] == "blocker" for f in after["issues"]):
                raise ValueError("Post-action scene scan found new or blocking issues")
            if any(after[k] != model[k] for k in ("meshes", "objects", "file_nodes")):
                raise ValueError("Scene inventory changed")
            evidence["rescan_model"] = True
            policy.verify_contract(contract, evidence)
            event["checks"] = evidence
            event["verification"] = "VERIFIED_THIS_RUN"
        report["phases"].append("VALIDATE")
        if not candidate or not report["actions"] or any(e["verification"] != "VERIFIED_THIS_RUN" for e in report["actions"]):
            raise ValueError("Incomplete verification chain")
        for name, expected in outputs.items():
            path = candidate if name == "preview/"+candidate.name else products/name
            if sha256(path) != expected:
                raise ValueError("Output changed after verification")
        report.update(status="TECHNICALLY_VERIFIED", technical_validation="VERIFIED_THIS_RUN", verified_outputs=outputs)
    finally:
        if getattr(args, "clean_contract_sha256", None) or getattr(args, "portable_contract_sha256", None):
            native_adapter(args).custody(paths["model"].parent,native)
        report["originals_unchanged"] = all(path.is_file() and sha256(path)==hashes[k] for k,path in paths.items())
        if not report["originals_unchanged"]:
            raise ValueError("An input changed during this run")


def run(args):
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    report = dict(schema_version=1, tool_id="MAYA-026", mode="apply" if args.apply else "dry_run",
                  status="NOT_VERIFIED", technical_validation="NOT_VERIFIED", visual_qa="NOT_VERIFIED",
                  production="NOT_READY", phases=["MODEL"], actions=[], verified_outputs={})
    try:
        if args.apply:
            stage = out/"staged_inputs"
            stage.mkdir()
            inspect_and_run(args, out, stage, report)
            if report["status"] == "TECHNICALLY_VERIFIED" and (stage/".pending-preview").is_dir():
                (stage/".pending-preview").rename(out/"work_products"/"preview")
        else:
            with tempfile.TemporaryDirectory(dir=out) as tmp:
                inspect_and_run(args, out, Path(tmp), report)
    except Exception as exc:
        # Host API and malformed report errors must also end with a negative
        # verification record. Preserve the exception type for diagnosis.
        status = "HOLD" if getattr(args,"portable_contract_sha256",None) else "NOT_VERIFIED"
        report.update(status=status, technical_validation="NOT_VERIFIED", verified_outputs={},
                      failure=policy.issue("EXECUTION_FAILED", "execution", "run", str(exc) or type(exc).__name__,
                                           exception=type(exc).__name__))
    write_summary(out, report)
    pending = out/".Agent_Report.pending"
    write_json(pending, report)
    pending.rename(out/"Agent_Report.json")
    return report
