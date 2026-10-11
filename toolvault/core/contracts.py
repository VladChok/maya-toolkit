"""Strict validation for inert ToolVault v0.1 fixture records.

Inventory, fingerprints, compatibility, license, installed state and evidence
are separate records. No inspected source is imported or executed.
"""
from __future__ import annotations

import re
from typing import Any

ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
KINDS = {"python", "mel", "plugin", "mixed", "unknown"}
GRADES = {"source_located", "reported_test", "reproduced_test",
          "observed_runtime", "verified_runtime"}
VERDICTS = {"compatible", "incompatible", "unknown"}
LICENSES = {"cleared", "restricted", "unknown"}
INSTALLED = {"installed", "absent", "unknown"}


class ContractError(ValueError):
    """Fixture or API contract violation."""


def _obj(value: Any, label: str) -> dict:
    if not isinstance(value, dict):
        raise ContractError(f"{label} must be an object")
    return value


def _list(value: Any, label: str) -> list:
    if not isinstance(value, list):
        raise ContractError(f"{label} must be an array")
    return value


def _id(value: Any, label: str) -> str:
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ContractError(f"{label} must be an opaque ID")
    return value


def _text(value: Any, label: str, maximum: int = 512) -> str:
    if not isinstance(value, str) or len(value) > maximum:
        raise ContractError(f"{label} must be bounded text")
    return value


def _unique(rows: list, key: str, label: str) -> dict:
    result = {}
    for row in rows:
        _obj(row, label)
        rid = _id(row.get(key), f"{label}.{key}")
        if rid in result:
            raise ContractError(f"duplicate {label} ID")
        result[rid] = row
    return result


def validate_catalog(data: Any) -> dict:
    """Validate independent record sets and every cross-record reference."""
    data = _obj(data, "catalog")
    if data.get("schema_version") != "0.1":
        raise ContractError("unsupported schema version")
    tools = _unique(_list(data.get("tools"), "tools"), "tool_id", "tool")
    packages = _unique(_list(data.get("package_versions"), "package_versions"),
                       "package_version_id", "package")
    sources = _unique(_list(data.get("sources"), "sources"), "source_id", "source")
    fingerprints = _unique(_list(data.get("source_fingerprints"), "source_fingerprints"),
                           "source_id", "fingerprint")
    compatibility = _unique(_list(data.get("compatibility_assessments"), "compatibility_assessments"),
                            "assessment_id", "compatibility")
    licenses = _unique(_list(data.get("license_assessments"), "license_assessments"),
                       "package_version_id", "license")
    installed = _unique(_list(data.get("installed_states"), "installed_states"),
                        "installation_id", "installed state")
    evidence = _unique(_list(data.get("evidence"), "evidence"), "evidence_id", "evidence")
    if not tools:
        raise ContractError("catalog must contain a tool")

    for tid, tool in tools.items():
        _text(tool.get("display_name"), "tool.display_name", 120)
        _text(tool.get("summary"), "tool.summary")
        if tool.get("kind") not in KINDS:
            raise ContractError("invalid tool kind")
        cats = _list(tool.get("category_ids"), "tool.category_ids")
        if not cats or any(not isinstance(c, str) or not ID.fullmatch(c) for c in cats):
            raise ContractError("invalid categories")
        listed = _list(tool.get("package_version_ids"), "tool.package_version_ids")
        if not listed:
            raise ContractError("tool has no package version")
        for pid in listed:
            if _id(pid, "package ID") not in packages or packages[pid].get("tool_id") != tid:
                raise ContractError("broken package reference")

    for pid, package in packages.items():
        tid = package.get("tool_id")
        if tid not in tools or pid not in tools[tid]["package_version_ids"]:
            raise ContractError("unlisted or orphan package")
        _text(package.get("version_label"), "package.version_label", 80)
        _list(package.get("declared_dependencies"), "package.declared_dependencies")
        _list(package.get("declared_maya_versions"), "package.declared_maya_versions")
        _list(package.get("entrypoint_descriptors"), "package.entrypoint_descriptors")
        _text(package.get("manifest_origin"), "package.manifest_origin", 80)
        for sid in _list(package.get("source_ids"), "package.source_ids"):
            if _id(sid, "source ID") not in sources or sources[sid].get("package_version_id") != pid:
                raise ContractError("broken source reference")
        if pid not in licenses:
            raise ContractError("missing license assessment")

    for sid, source in sources.items():
        pid = source.get("package_version_id")
        if pid not in packages or sid not in packages[pid]["source_ids"]:
            raise ContractError("unlisted or orphan source")
        if source.get("origin_kind") != "fixture" or source.get("root_id") != "fixture_sources":
            raise ContractError("first slice permits fixture sources only")
        path = _text(source.get("relative_path"), "source.relative_path", 256)
        if (not path or path.startswith(("/", "\\")) or "\\" in path
                or any(part in {"", ".", ".."} for part in path.split("/"))
                or ":" in path):
            raise ContractError("unsafe fixture relative path")
        if source.get("content_type") != "text/plain":
            raise ContractError("unsupported source content type")
        if sid not in fingerprints:
            raise ContractError("missing source fingerprint")

    for sid, record in fingerprints.items():
        if sid not in sources:
            raise ContractError("fingerprint references missing source")
        if record.get("algorithm") != "sha256" or record.get("digest_scope") != "current_file":
            raise ContractError("unsupported fingerprint")
        if not isinstance(record.get("digest"), str) or not re.fullmatch(r"[0-9a-f]{64}", record["digest"]):
            raise ContractError("invalid source SHA256")
        _text(record.get("observed_at"), "fingerprint.observed_at", 40)
        if (record.get("evidence_id") not in evidence or
                evidence[record["evidence_id"]]["subject_id"] !=
                packages[sources[sid]["package_version_id"]]["tool_id"]):
            raise ContractError("fingerprint lacks matching evidence")

    for eid, item in evidence.items():
        if item.get("grade") not in GRADES:
            raise ContractError("invalid evidence grade")
        if item.get("subject_type") != "tool" or item.get("subject_id") not in tools:
            raise ContractError("broken evidence subject")
        _text(item.get("claim"), "evidence.claim")
        _text(item.get("origin_ref"), "evidence.origin_ref")
        _text(item.get("recorded_at"), "evidence.recorded_at", 40)
        _list(item.get("limitations"), "evidence.limitations")
        if eid not in tools[item["subject_id"]].get("evidence_ids", []):
            raise ContractError("unlisted evidence")

    for tid, tool in tools.items():
        for eid in _list(tool.get("evidence_ids"), "tool.evidence_ids"):
            if eid not in evidence or evidence[eid]["subject_id"] != tid:
                raise ContractError("broken tool evidence reference")

    for aid, assessment in compatibility.items():
        pid = assessment.get("package_version_id")
        if pid not in packages:
            raise ContractError("compatibility references missing package")
        _obj(assessment.get("target"), "compatibility.target")
        if assessment.get("verdict") not in VERDICTS:
            raise ContractError("invalid compatibility verdict")
        if assessment.get("basis") not in {"declared", "static", "runtime"}:
            raise ContractError("invalid compatibility basis")
        _text(assessment.get("assessed_at"), "compatibility.assessed_at", 40)
        refs = _list(assessment.get("evidence_ids"), "compatibility.evidence_ids")
        if any(ref not in evidence or evidence[ref]["subject_id"] != packages[pid]["tool_id"] for ref in refs):
            raise ContractError("broken compatibility evidence")
        if assessment["basis"] == "runtime" and assessment["verdict"] == "compatible" and (
                not refs or any(evidence[ref]["grade"] != "verified_runtime" for ref in refs)):
            raise ContractError("runtime compatibility lacks verified evidence")

    for pid, license_info in licenses.items():
        if pid not in packages or license_info.get("status") not in LICENSES:
            raise ContractError("invalid license assessment")
        if license_info["status"] == "cleared" and not license_info.get("source_url"):
            raise ContractError("license clearance lacks source")
        for ref in _list(license_info.get("evidence_ids"), "license.evidence_ids"):
            if ref not in evidence or evidence[ref]["subject_id"] != packages[pid]["tool_id"]:
                raise ContractError("broken license evidence")

    observed_packages = set()
    for iid, state in installed.items():
        pid = state.get("package_version_id")
        if pid not in packages or pid in observed_packages:
            raise ContractError("invalid installed-state package reference")
        observed_packages.add(pid)
        if state.get("state") not in INSTALLED:
            raise ContractError("invalid installed state")
        _text(state.get("observation_method"), "installed_state.observation_method", 80)
        for ref in _list(state.get("evidence_ids"), "installed_state.evidence_ids"):
            if ref not in evidence or evidence[ref]["subject_id"] != packages[pid]["tool_id"]:
                raise ContractError("broken installed-state evidence")
    if observed_packages != set(packages):
        raise ContractError("missing installed-state observation")
    return data
