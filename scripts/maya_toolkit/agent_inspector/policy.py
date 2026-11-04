"""Pure planning and verification rules. Report content is data, never a command."""
import hashlib
import json
from importlib.resources import files
from .squid_recipe import FBX, PNG, TARGET


def registry():
    data = json.loads(files(__package__).joinpath("tool_registry.json").read_text(encoding="utf-8"))
    tools = {c["id"]: c for c in data["tools"]}
    if len(tools) != len(data["tools"]):
        raise ValueError("Duplicate execution contract")
    return tools


def digest(data):
    canonical = json.dumps(data, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


def issue(code, domain, subject, message, *, severity="blocker", origin="live", **evidence):
    return dict(code=code, domain=domain, severity=severity, subject=subject,
                origin=origin, message=message, evidence=evidence)


def uv_summary(report):
    """Keep measured evidence and immutable region identities in both historical and live records."""
    if report.get("tool_id") != "MAYA-025" or report.get("schema_version") != 1:
        raise ValueError("Expected a version 1 MAYA-025 report")
    pairs = [dict(triangles=p["triangles"], shared_centers=p["shared_centers"],
                  conflicting_write_centers=p.get("conflicting_write_centers"),
                  scope=p["scope"]) for p in report.get("overlaps", []) if p["scope"] != "source_read_only"]
    return dict(status=report["status"], codes=sorted(i["code"] for i in report["issues"]),
                resolution=report.get("resolution"), texture=report.get("texture_sha256"),
                regions=[(r["name"], r["fingerprint"]) for r in report.get("regions", [])], pairs=pairs,
                unequal_centers=(report.get("duplicate_writes") or {}).get("unequal_centers"))


def pinned(inputs):
    return (inputs["model"], inputs.get("texture"), inputs.get("source"), inputs.get("target")) == (
        FBX, PNG, "squid_leg_r", "squid_leg_l")


def is_clear(report, texture):
    if not report or report.get("tool_id") != "MAYA-025" or report.get("schema_version") != 1:
        return False
    sampling = report.get("sampling", {})
    return (report.get("status") == "INSPECTED" and report.get("issues") == []
            and report.get("scene_readback_unchanged") is True and report.get("texture_sha256") == texture
            and bool(texture) and len(report.get("regions", [])) >= 2
            and sampling.get("target_centers", 0) > 0 and sampling.get("protected_shared_centers") == 0
            and (report.get("duplicate_writes") or {}).get("unequal_centers") == 0
            and isinstance(report.get("overlaps"), list)
            and all(p["scope"] == "source_read_only" for p in report["overlaps"]))


def original_conflict(report):
    if not report or report.get("schema_version") != 1 or report.get("tool_id") != "MAYA-025":
        return False
    data = uv_summary(report)
    return (report.get("scene_readback_unchanged") is True and data["status"] == "ISSUES_FOUND"
            and data["texture"] == PNG and data["resolution"] == [1024, 1024]
            and data["codes"] == ["UNRESOLVED_SHARED_WRITE", "WRITABLE_UV_OVERLAP"]
            and data["unequal_centers"] == 1 and bool(data["regions"]) and data["regions"][0][1] == TARGET
            and [(p["scope"], p["triangles"], p["shared_centers"], p["conflicting_write_centers"])
                 for p in data["pairs"]] == [("target", [680, 881], 0, 0), ("target", [681, 881], 0, 0),
                                             ("target", [881, 886], 2, 1)])


def facts(inputs, uv):
    return dict(named_pair=bool(inputs.get("source") and inputs.get("target") and inputs["source"] != inputs["target"]),
                texture_available=bool(inputs.get("texture")), pinned_squid=pinned(inputs),
                original_conflict_signature=original_conflict(uv), fresh_uv_clear=is_clear(uv, inputs.get("texture")))


def select(contracts, role, codes, available):
    matches = [tool for tool in contracts.values() if tool["role"] == role
               and set(codes).issubset(tool["supported_issues"])
               and all(available.get(p) is True for p in tool["preconditions"])]
    return matches[0] if len(matches) == 1 else None


def plan(inputs, findings, uv=None):
    contracts = registry()
    available = facts(inputs, uv)
    blocked = sorted({i["code"] for i in findings if i["severity"] == "blocker"})
    steps = []
    reason = None
    if blocked:
        reason = "Blocking findings require review: " + ", ".join(blocked)
    elif available["named_pair"]:
        if not available["fresh_uv_clear"]:
            tool = select(contracts, "fix", [i["code"] for i in (uv or {}).get("issues", [])] or ["NO_LIVE_UV"], available)
            if tool is None:
                reason = "No unique registered repair satisfies the live preconditions."
            else:
                steps.append(tool["id"])
                # Conditional edge only. The executor measures this fact again before MAYA-024.
                available["fresh_uv_clear"] = True
        if not reason:
            tool = select(contracts, "fix", ["MIRROR_REQUEST"], available)
            if tool:
                steps.append(tool["id"])
            else:
                reason = "Mirror inputs are incomplete."
    if reason:
        steps = []
    confirmation = any(contracts[s]["risk"] == "reviewed_copy_edit" for s in steps)
    binding = dict(inputs=inputs, findings=findings, uv=uv_summary(uv) if uv and uv.get("schema_version")==1 else uv,
                   steps=steps, contracts=contracts)
    operations = [{k: contracts[t][k] for k in ("id", "risk", "inputs", "outputs", "preconditions",
                                                "verification", "rollback")} for t in steps]
    return dict(steps=steps, operations=operations, reason=reason, requires_confirmation=confirmation,
                id=digest(binding), status="BLOCKED" if reason else "PLANNED" if steps else "INSPECTION_ONLY")


def authorize(tool_id, intent, available, applied, approved_plan):
    contract = registry().get(tool_id)
    if not contract or contract["role"] != "fix" or tool_id not in intent["steps"] or not applied:
        raise ValueError("Fix is not registered and authorized for this live plan")
    if intent["status"] != "PLANNED" or ((intent["requires_confirmation"] or approved_plan is not None)
                                         and approved_plan != intent["id"]):
        raise ValueError("Exact plan confirmation required")
    if not all(available.get(p) is True for p in contract["preconditions"]):
        raise ValueError("Live preconditions no longer hold")
    return contract


def verify_contract(contract, evidence):
    required = contract["verification"]
    if not required or not all(evidence.get(name) is True for name in required):
        raise ValueError("Missing positive verification required by " + contract["id"])


def validate_bake(transfer, uv, inputs, candidate_sha):
    if not is_clear(uv, inputs["texture"]) or not candidate_sha or uv.get("candidate_sha256") != candidate_sha:
        return False
    metrics = transfer.get("metrics", {})
    writes = uv.get("writes", {})
    return (transfer.get("status") == "READY_FOR_REVIEW" and transfer.get("issues") == []
            and transfer.get("context", {}).get("source_unchanged") is True
            and transfer["context"].get("texture_sha256") == inputs["texture"]
            and transfer.get("artifacts", {}).get("BaseColor_Preview.png") == candidate_sha
            and metrics.get("target_texels") == metrics.get("covered_texels") == uv["sampling"]["target_centers"]
            and metrics.get("uncovered_texels") == 0
            and all(writes.get(k) == 0 for k in ("protected_centers", "protected_filter", "outside_scope", "alpha"))
            and writes.get("changed") == metrics.get("changed_texels") and type(writes.get("changed")) is int)
