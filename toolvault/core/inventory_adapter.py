"""Read-only inventory metadata adapter; never imports or reads tool source."""
from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path

from toolvault.core.contracts import GRADES, ID, validate_catalog

UNKNOWN = "UNKNOWN"
SOURCE_KINDS = {"PURCHASED", "OWN", "EXTERNAL", UNKNOWN}
INVENTORY_STATUSES = {"DISCOVERED", "METADATA_RECORDED", "BLOCKED", UNKNOWN}
VERIFICATION_STATUSES = {"REPORTED", "STATIC_CHECKED", "VERIFIED", UNKNOWN}
CANDIDATE_SUFFIXES = {".py": "python", ".mel": "mel", ".mll": "plugin", ".mod": "plugin"}
MAX_ENTRIES = 25000
MAX_DEPTH = 20


class InventoryError(ValueError):
    """Inventory metadata is invalid or unsafe to inspect."""


def _id(value: object, label: str) -> str:
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise InventoryError(f"invalid {label}")
    return value


def _text(value: object, label: str, maximum: int = 512) -> str:
    if not isinstance(value, str) or len(value) > maximum:
        raise InventoryError(f"invalid {label}")
    if any(marker in value for marker in ("\\", "/Users/", "/home/")):
        raise InventoryError(f"local path in {label}")
    if len(value) >= 3 and value[1:3] in (":\\", ":/"):
        raise InventoryError(f"local path in {label}")
    return value


def _is_link_or_reparse(metadata: os.stat_result) -> bool:
    return stat.S_ISLNK(metadata.st_mode) or bool(
        getattr(metadata, "st_file_attributes", 0)
        & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    )


def normalize_inventory(rows: list[dict]) -> list[dict]:
    """Validate P11 records without upgrading claims or dropping unknowns."""
    if not isinstance(rows, list):
        raise InventoryError("inventory must be a list")
    result, seen_ids, seen_evidence = [], set(), set()
    fields = {"tool_id", "display_name", "version", "category", "description",
              "source_kind", "compatibility", "dependencies", "inventory_status",
              "verification_status", "provenance", "evidence", "facts",
              "analyzer_inferences", "runtime_results"}
    for raw in rows:
        if not isinstance(raw, dict) or set(raw) != fields:
            raise InventoryError("invalid inventory record fields")
        tool_id = _id(raw["tool_id"], "tool ID")
        if tool_id in seen_ids:
            raise InventoryError("duplicate tool ID")
        seen_ids.add(tool_id)
        display_name = _text(raw["display_name"], "display name", 120)
        version = _text(raw["version"], "version", 80)
        category = _id(raw["category"], "category")
        description = _text(raw["description"], "description")
        source_kind = raw["source_kind"]
        inventory_status = raw["inventory_status"]
        verification_status = raw["verification_status"]
        if (source_kind not in SOURCE_KINDS or inventory_status not in INVENTORY_STATUSES
                or verification_status not in VERIFICATION_STATUSES):
            raise InventoryError("invalid inventory status")
        dependencies = raw["dependencies"]
        if dependencies != UNKNOWN:
            if not isinstance(dependencies, list) or any(
                    not isinstance(item, str) or not item or len(item) > 80
                    or "/" in item or "\\" in item or ":" in item
                    for item in dependencies):
                raise InventoryError("invalid dependencies")
            dependencies = list(dependencies)
        provenance = raw["provenance"]
        if (not isinstance(provenance, dict)
                or set(provenance) != {"kind", "reference_id"}
                or provenance["kind"] not in {"filesystem_metadata", "manual_record", "manifest"}):
            raise InventoryError("invalid provenance")
        provenance = {"kind": provenance["kind"],
                      "reference_id": _id(provenance["reference_id"], "provenance reference")}
        evidence = raw["evidence"]
        if not isinstance(evidence, list):
            raise InventoryError("invalid evidence")
        checked_evidence = []
        for item in evidence:
            if not isinstance(item, dict) or set(item) != {
                    "evidence_id", "grade", "reference_id", "claim", "limitations"}:
                raise InventoryError("invalid evidence record")
            evidence_id = _id(item["evidence_id"], "evidence ID")
            if evidence_id in seen_evidence or item["grade"] not in GRADES:
                raise InventoryError("duplicate or invalid evidence")
            seen_evidence.add(evidence_id)
            limitations = item["limitations"]
            if not isinstance(limitations, list):
                raise InventoryError("invalid evidence limitations")
            checked_evidence.append({
                "evidence_id": evidence_id, "grade": item["grade"],
                "reference_id": _id(item["reference_id"], "evidence reference"),
                "claim": _text(item["claim"], "evidence claim"),
                "limitations": [_text(value, "evidence limitation") for value in limitations],
            })
        compatibility = raw["compatibility"]
        if compatibility != UNKNOWN:
            if (not isinstance(compatibility, dict)
                    or set(compatibility) != {"maya_version", "verdict", "basis", "evidence_ids"}
                    or compatibility["verdict"] not in {"UNKNOWN", "COMPATIBLE", "INCOMPATIBLE"}
                    or compatibility["basis"] not in {"DECLARED", "STATIC", "RUNTIME"}
                    or not isinstance(compatibility["evidence_ids"], list)):
                raise InventoryError("invalid compatibility")
            compatibility = {
                "maya_version": _text(compatibility["maya_version"], "Maya version", 40),
                "verdict": compatibility["verdict"], "basis": compatibility["basis"],
                "evidence_ids": [_id(value, "compatibility evidence")
                                 for value in compatibility["evidence_ids"]],
            }
            grades = {item["evidence_id"]: item["grade"] for item in checked_evidence}
            if any(ref not in grades for ref in compatibility["evidence_ids"]):
                raise InventoryError("missing compatibility evidence")
            if (compatibility["basis"] == "RUNTIME"
                    and compatibility["verdict"] == "COMPATIBLE"
                    and (not compatibility["evidence_ids"] or any(
                        grades[ref] != "verified_runtime"
                        for ref in compatibility["evidence_ids"]))):
                raise InventoryError("runtime compatibility lacks verified evidence")
        facts = raw["facts"]
        if (not isinstance(facts, dict) or set(facts) != {"entry_type", "size_bytes"}
                or facts["entry_type"] != "regular_file"
                or not isinstance(facts["size_bytes"], int)
                or isinstance(facts["size_bytes"], bool) or facts["size_bytes"] < 0):
            raise InventoryError("invalid metadata facts")
        inferences = raw["analyzer_inferences"]
        if not isinstance(inferences, list):
            raise InventoryError("invalid analyzer inferences")
        checked_inferences = []
        for item in inferences:
            if (not isinstance(item, dict) or set(item) != {"field", "value", "basis"}
                    or item["field"] not in {"category", "kind"}
                    or item["basis"] != "filename_suffix"):
                raise InventoryError("invalid analyzer inference")
            checked_inferences.append({
                "field": item["field"], "value": _text(item["value"], "inference value", 80),
                "basis": item["basis"],
            })
        runtime = raw["runtime_results"]
        if not isinstance(runtime, list):
            raise InventoryError("invalid runtime results")
        checked_runtime = []
        for item in runtime:
            if (not isinstance(item, dict)
                    or set(item) != {"reference_id", "result", "maya_version"}
                    or item["result"] not in {"PASS", "FAIL"}):
                raise InventoryError("invalid runtime result")
            checked_runtime.append({
                "reference_id": _id(item["reference_id"], "runtime reference"),
                "result": item["result"],
                "maya_version": _text(item["maya_version"], "runtime Maya version", 40),
            })
        if verification_status == "VERIFIED" and not any(
                item["grade"] == "verified_runtime"
                and any(run["reference_id"] == item["reference_id"]
                        and run["result"] == "PASS" for run in checked_runtime)
                for item in checked_evidence):
            raise InventoryError("verified status lacks runtime result and evidence")
        result.append({
            "tool_id": tool_id, "display_name": display_name, "version": version,
            "category": category, "description": description, "source_kind": source_kind,
            "compatibility": compatibility, "dependencies": dependencies,
            "inventory_status": inventory_status,
            "verification_status": verification_status,
            "provenance": provenance, "evidence": checked_evidence,
            "facts": dict(facts), "analyzer_inferences": checked_inferences,
            "runtime_results": checked_runtime,
        })
    return sorted(result, key=lambda item: item["tool_id"])


def to_catalog_v01(rows: list[dict]) -> dict:
    """Project metadata into current Catalog records without real source paths."""
    normalized = normalize_inventory(rows)
    catalog = {
        "schema_version": "0.1", "tools": [], "package_versions": [],
        "sources": [], "evidence": [], "source_fingerprints": [],
        "compatibility_assessments": [], "license_assessments": [],
        "installed_states": [],
    }
    for item in normalized:
        tool_id = item["tool_id"]
        package_id = "pkg-" + tool_id
        evidence_ids = [evidence["evidence_id"] for evidence in item["evidence"]]
        kind = item["category"] if item["category"] in {"python", "mel", "plugin"} else "unknown"
        catalog["tools"].append({
            "tool_id": tool_id, "display_name": item["display_name"],
            "category_ids": [item["category"]], "summary": item["description"],
            "kind": kind, "package_version_ids": [package_id],
            "evidence_ids": evidence_ids,
        })
        compatibility = item["compatibility"]
        catalog["package_versions"].append({
            "package_version_id": package_id, "tool_id": tool_id,
            "version_label": item["version"], "source_ids": [],
            "entrypoint_descriptors": [],
            "declared_dependencies": (["UNKNOWN"] if item["dependencies"] == UNKNOWN
                                      else item["dependencies"]),
            "declared_maya_versions": (["UNKNOWN"] if compatibility == UNKNOWN
                                       else [compatibility["maya_version"]]),
            "manifest_origin": "inventory_metadata",
        })
        for evidence in item["evidence"]:
            catalog["evidence"].append({
                "evidence_id": evidence["evidence_id"], "subject_type": "tool",
                "subject_id": tool_id, "claim": evidence["claim"],
                "grade": evidence["grade"],
                "origin_ref": "local-result:" + evidence["reference_id"],
                "recorded_at": UNKNOWN, "limitations": evidence["limitations"],
            })
        if compatibility != UNKNOWN:
            catalog["compatibility_assessments"].append({
                "assessment_id": "compat-" + tool_id,
                "package_version_id": package_id,
                "target": {"maya": compatibility["maya_version"],
                           "os": UNKNOWN, "python": UNKNOWN},
                "verdict": compatibility["verdict"].lower(),
                "basis": compatibility["basis"].lower(),
                "evidence_ids": compatibility["evidence_ids"],
                "assessed_at": UNKNOWN,
            })
        catalog["license_assessments"].append({
            "package_version_id": package_id, "status": "unknown",
            "spdx_id": None, "source_url": None, "attribution": None,
            "evidence_ids": [],
        })
        catalog["installed_states"].append({
            "installation_id": "obs-" + tool_id, "package_version_id": package_id,
            "state": "unknown", "observation_method": "not_observed",
            "observed_at": None, "evidence_ids": [],
        })
    return validate_catalog(catalog)


def scan_metadata(root: Path, max_entries: int = MAX_ENTRIES,
                  max_depth: int = MAX_DEPTH) -> tuple[list[dict], dict]:
    """Read names and stat metadata only; refuse links and reparse points."""
    if not isinstance(max_entries, int) or max_entries < 1 or not isinstance(max_depth, int) or max_depth < 0:
        raise InventoryError("invalid scan bound")
    root = Path(root)
    try:
        root_info = root.lstat()
        if _is_link_or_reparse(root_info) or not stat.S_ISDIR(root_info.st_mode):
            raise InventoryError("unsafe inventory root")
        stack = [(root, Path(), 0)]
        records = []
        counts = {"entries": 0, "directories": 0, "files": 0,
                  "candidates": 0, "unsupported_files": 0}
        while stack:
            directory, relative, depth = stack.pop()
            current_info = directory.lstat()
            if _is_link_or_reparse(current_info) or not stat.S_ISDIR(current_info.st_mode):
                raise InventoryError("link or reparse point in inventory")
            with os.scandir(directory) as iterator:
                entries = sorted(iterator, key=lambda entry: entry.name.casefold())
            for entry in entries:
                counts["entries"] += 1
                if counts["entries"] > max_entries:
                    raise InventoryError("inventory entry limit exceeded")
                metadata = entry.stat(follow_symlinks=False)
                if _is_link_or_reparse(metadata):
                    raise InventoryError("link or reparse point in inventory")
                child_relative = relative / entry.name
                if stat.S_ISDIR(metadata.st_mode):
                    counts["directories"] += 1
                    if depth >= max_depth:
                        raise InventoryError("inventory depth limit exceeded")
                    stack.append((Path(entry.path), child_relative, depth + 1))
                elif stat.S_ISREG(metadata.st_mode):
                    counts["files"] += 1
                    suffix = Path(entry.name).suffix.lower()
                    category = CANDIDATE_SUFFIXES.get(suffix)
                    if category is None:
                        counts["unsupported_files"] += 1
                        continue
                    counts["candidates"] += 1
                    identity = hashlib.sha256(
                        child_relative.as_posix().casefold().encode("utf-8")).hexdigest()[:32]
                    records.append({
                        "tool_id": "inv-" + identity,
                        "display_name": Path(entry.name).stem,
                        "version": UNKNOWN, "category": category,
                        "description": UNKNOWN, "source_kind": UNKNOWN,
                        "compatibility": UNKNOWN, "dependencies": UNKNOWN,
                        "inventory_status": "DISCOVERED",
                        "verification_status": UNKNOWN,
                        "provenance": {"kind": "filesystem_metadata",
                                       "reference_id": "fs-" + identity},
                        "evidence": [],
                        "facts": {"entry_type": "regular_file",
                                  "size_bytes": metadata.st_size},
                        "analyzer_inferences": [{"field": "category", "value": category,
                                                 "basis": "filename_suffix"}],
                        "runtime_results": [],
                    })
                else:
                    raise InventoryError("unsupported inventory entry")
        return normalize_inventory(records), counts
    except OSError:
        raise InventoryError("cannot read inventory metadata") from None
