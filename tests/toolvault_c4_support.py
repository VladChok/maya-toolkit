"""C.4 acceptance support (not a test module): small deterministic recipes, an independent oracle, evidence-class
separation, a mixed-generation detector, a canary scanner and bounded cleanup helpers.

Design: docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md @ 12f364b (C.4-D0.1b). C.4-I0.1 hardening: full detail
oracle with pin binding, numeric and dynamic canaries, required-surface coverage, explicit leak checks.
Synthetic data only. Nothing here generates the FULL, LEAN or W-OBS-25K workloads.

`Budget` and `bounded_join` are cooperative helpers: they enforce limits only where called and never terminate
threads or processes. They are not the hard supervisor of design §8.3.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import unquote

GRADE_ORDER = ("source_located", "reported_test", "reproduced_test", "observed_runtime", "verified_runtime")
MAX_INLINE_EVIDENCE = 20
EVIDENCE_CLASSES = ("H-SWITCH", "H-REAL")
TAG_PATHS = ("items[].display_name", "items[].summary", "tool.display_name", "tool.summary",
             "package_versions[].version_label", "evidence_summary[].claim", "items[].claim",
             "inventory.claims[].value")


class SupportError(AssertionError):
    pass


def canonical_sha256(value) -> str:
    """SHA-256 of canonical JSON (sorted keys, compact, UTF-8). Used for recipe and manifest identities."""
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


# --------------------------------------------------------------------------------------------- small recipes
PROVENANCE = [
    {"provenance_id": "prov-c4-fam", "origin_kind": "manual_record", "local_ref_id": "c4h-provref-fam",
     "observed_at": "UNKNOWN", "trust_level": "UNKNOWN"},
    {"provenance_id": "prov-c4-pkg", "origin_kind": "manual_record", "local_ref_id": "c4h-provref-pkg",
     "observed_at": "UNKNOWN", "trust_level": "UNKNOWN"},
    {"provenance_id": "prov-c4-cand", "origin_kind": "manual_record", "local_ref_id": "c4h-provref-cand",
     "observed_at": "UNKNOWN", "trust_level": "UNKNOWN"},
]
UNICODE_TIES = {10: "Éclair", 11: "éclair", 12: "Eclair", 13: "ÉCLAIR"}
DOMAIN = ("rigging", "animation", "modeling", "shading", "lighting", "pipeline", "utility")
INVENTORY = ("UNKNOWN", "DISCOVERED", "BLOCKED", "METADATA_RECORDED")
VERIFICATION = ("UNKNOWN", "REPORTED", "STATIC_CHECKED")
SOURCE_KINDS = ("PURCHASED", "OWN", "EXTERNAL", "UNKNOWN")
LICENSES = ("cleared", "restricted", "unknown")
PUBLIC_CONTROL = ("tool_family.display_name", "c4p-public-name")      # design §3.3.1: designated public control
SIZE_SENTINEL = 940_404_040_000                                           # hidden numeric sentinels (12 / 19 digits)
MTIME_SENTINEL = 1_700_000_000_000_000_000


def _empty():
    return {"provenance": [dict(p) for p in PROVENANCE], "file_candidates": [], "tool_families": [],
            "tool_packages": [], "package_candidates": [], "evidence": [], "claims": []}


def fx_ui(tag: str = "gA", families: range | None = None, renamed: frozenset = frozenset()) -> dict:
    """FX-UI (plan §2.6): 300 families fam-000…299, 12 categories; fam-000 30 packages, fam-001 31 packages,
    fam-002 100 evidence; Unicode ties fam-010…013; the public control is in fam-005's display_name; hidden
    canaries (string and numeric) live only in non-exposed fields."""
    data = _empty()
    for i in (range(300) if families is None else families):
        family_id = f"fam-{i:03d}"
        word = "renamed" if i in renamed else DOMAIN[i % 7].capitalize()
        if i in UNICODE_TIES:
            name = f"{UNICODE_TIES[i]} [{tag}]"
        elif i == 5:
            name = f"Tool 005 {word} {PUBLIC_CONTROL[1]} [{tag}]"
        else:
            name = f"Tool {i:03d} {word} [{tag}]"
        data["tool_families"].append({
            "family_id": family_id, "display_name": name, "description": f"Synthetic {i:03d} {DOMAIN[i % 7]} [{tag}]",
            "category_ids": [f"ucat-{(i + j) % 12:02d}" for j in range(i % 3 + 1)],
            "inventory_status": INVENTORY[i % 4], "verification_status": VERIFICATION[i % 3],
            "provenance_id": "prov-c4-fam",
        })
        data["claims"].append({
            "claim_id": f"clm-{family_id}", "subject_type": "family", "subject_id": family_id, "field": "c4_note",
            "value": f"Reported note {i:03d} [{tag}]", "claim_class": "REPORTED", "evidence_id": None,
            "provenance_id": "prov-c4-fam",
        })
    present = {f["family_id"] for f in data["tool_families"]}
    for family_id, count in (("fam-000", 30), ("fam-001", 31)):
        if family_id not in present:
            continue
        for n in range(count):
            k = len(data["tool_packages"])
            data["tool_packages"].append({
                "package_id": f"pkg-{family_id}-{n:02d}", "family_id": family_id,
                "version_label": f"1.{n % 10}.0 [{tag}]", "source_kind": SOURCE_KINDS[k % 4],
                "license_status": LICENSES[k % 3], "provenance_id": "prov-c4-pkg",
            })
    if "fam-000" in present:
        data["claims"].append({   # a package-subject claim so nested claim subjects are exercised
            "claim_id": "clm-pkg-fam-000-00", "subject_type": "package", "subject_id": "pkg-fam-000-00",
            "field": "c4_pkg_note", "value": f"Package note [{tag}]", "claim_class": "REPORTED",
            "evidence_id": None, "provenance_id": "prov-c4-pkg"})
    if "fam-002" in present:
        for n in range(100):
            data["evidence"].append({
                "evidence_id": f"ev-fam-002-{n:03d}", "subject_type": "family", "subject_id": "fam-002",
                "grade": GRADE_ORDER[n % 5], "claim": f"Synthetic evidence {n:03d} [{tag}]",
                "local_ref_id": "c4h-evref", "limitations": [f"Synthetic only [{tag}]"],
                "recorded_at": "2026-03-01", "provenance_id": "prov-c4-fam",
            })
    for k, package in enumerate(data["tool_packages"]):
        candidate_id = f"c4h-cand-{k:05d}"
        data["file_candidates"].append({
            "candidate_id": candidate_id, "root_id": "c4h-root",
            "relative_path": f"lib/d{k % 25:03d}/c4h-path-{k:05d}.c4hsfx", "size_bytes": SIZE_SENTINEL + k,
            "mtime_ns": MTIME_SENTINEL + k, "suffix": ".c4hsfx", "inventory_status": "DISCOVERED",
            "provenance_id": "prov-c4-cand",
        })
        data["package_candidates"].append({"package_id": package["package_id"], "candidate_id": candidate_id,
                                           "assignment_basis": "MANUAL_REVIEW", "evidence_id": None})
    return data


def gen_small(name: str) -> dict:
    """Small GEN-A / B / A2 / B2 (plan §2.6): B removes fam-290…299, renames fam-1xx and swaps the tag.
    A2 / B2 have exactly the A / B content; only their generation identity (and so revision) differs."""
    if name in ("A", "A2"):
        return fx_ui("gA")
    if name in ("B", "B2"):
        return fx_ui("gB", families=range(290), renamed=frozenset(range(100, 200)))
    raise SupportError(f"unknown generation {name!r}")


def fx_bound() -> dict:
    """FX-BOUND (plan §2.6): independent package/claim/evidence boundary families."""
    data = _empty()
    for family_id in ("fb-pkg30", "fb-pkg31", "fb-clm30", "fb-clm31", "fb-ev21"):
        data["tool_families"].append({
            "family_id": family_id, "display_name": f"Bound {family_id} [gA]", "description": "Boundary [gA]",
            "category_ids": ["bound"], "inventory_status": "UNKNOWN", "verification_status": "UNKNOWN",
            "provenance_id": "prov-c4-fam"})
    for family_id, count in (("fb-pkg30", 30), ("fb-pkg31", 31)):
        for n in range(count):
            data["tool_packages"].append({
                "package_id": f"pkg-{family_id}-{n:02d}", "family_id": family_id, "version_label": "1.0 [gA]",
                "source_kind": "UNKNOWN", "license_status": "unknown", "provenance_id": "prov-c4-pkg"})
    for family_id, count in (("fb-clm30", 30), ("fb-clm31", 31)):
        for n in range(count):
            data["claims"].append({
                "claim_id": f"clm-{family_id}-{n:02d}", "subject_type": "family", "subject_id": family_id,
                "field": "c4_note", "value": f"Note {n:02d} [gA]", "claim_class": "REPORTED",
                "evidence_id": None, "provenance_id": "prov-c4-fam"})
    for n in range(21):
        data["evidence"].append({
            "evidence_id": f"ev-fb-{n:03d}", "subject_type": "family", "subject_id": "fb-ev21",
            "grade": "reported_test", "claim": f"Bound evidence {n:03d} [gA]", "local_ref_id": "c4h-evref",
            "limitations": [], "recorded_at": "2026-03-01", "provenance_id": "prov-c4-fam"})
    return data


SMALL_RECIPES = {
    "FX-UI": {"builder": "fx_ui", "families": 300, "categories": 12, "packages": {"fam-000": 30, "fam-001": 31},
              "evidence": {"fam-002": 100}, "unicode_ties": sorted(UNICODE_TIES), "tag": "gA",
              "public_control": list(PUBLIC_CONTROL)},
    "GEN-B": {"builder": "gen_small", "removes": "fam-290…299", "renames": "fam-100…199", "tag": "gB"},
    "FX-BOUND": {"builder": "fx_bound", "families": ["fb-pkg30", "fb-pkg31", "fb-clm30", "fb-clm31", "fb-ev21"]},
}

HIDDEN_CANARIES = {
    "provenance.local_ref_id": "c4h-provref", "evidence.local_ref_id": "c4h-evref",
    "file_candidate.candidate_id": "c4h-cand-", "file_candidate.relative_path": "c4h-path",
    "file_candidate.suffix": ".c4hsfx", "file_candidate.root_id": "c4h-root",
    "registry_meta.root_id": "c4h-root", "registry_meta.built_at": "c4h-built",
    "registry_meta.generation_id": "c4h-gen",
}
NUMERIC_FIELDS = ("file_candidate.size_bytes", "file_candidate.mtime_ns")
PUBLIC_CONTROLS = {PUBLIC_CONTROL[0]: PUBLIC_CONTROL[1]}


def numeric_sentinels(records: dict) -> dict[str, set[int]]:
    """Exact hidden numeric values of a recipe (matched only as whole numbers, never inside hex or words)."""
    return {"file_candidate.size_bytes": {c["size_bytes"] for c in records["file_candidates"]},
            "file_candidate.mtime_ns": {c["mtime_ns"] for c in records["file_candidates"]}}


def build(records: dict, path: Path, generation: str) -> str:
    """Build one genuine Registry v1 file with the hidden metadata canaries (H-SWITCH input)."""
    from toolvault.core.inventory_registry import build_registry
    return build_registry(path, records, generation_id=f"c4h-gen-{generation}", root_id="c4h-root",
                          built_at="c4h-built")


def stored_canaries(path: Path) -> dict[str, int]:
    """Read the Registry file directly to verify each hidden canary was actually stored before scanning."""
    import sqlite3
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        q = lambda sql: db.execute(sql).fetchone()[0]  # noqa: E731
        return {
            "provenance.local_ref_id": q("SELECT count(*) FROM provenance WHERE local_ref_id LIKE 'c4h-provref%'"),
            "evidence.local_ref_id": q("SELECT count(*) FROM evidence WHERE local_ref_id='c4h-evref'"),
            "file_candidate.candidate_id": q("SELECT count(*) FROM file_candidate WHERE candidate_id LIKE 'c4h-cand-%'"),
            "file_candidate.relative_path": q("SELECT count(*) FROM file_candidate WHERE relative_path LIKE '%c4h-path%'"),
            "file_candidate.suffix": q("SELECT count(*) FROM file_candidate WHERE suffix='.c4hsfx'"),
            "file_candidate.root_id": q("SELECT count(*) FROM file_candidate WHERE root_id='c4h-root'"),
            "file_candidate.size_bytes": q(f"SELECT count(*) FROM file_candidate WHERE size_bytes>={SIZE_SENTINEL}"),
            "file_candidate.mtime_ns": q(f"SELECT count(*) FROM file_candidate WHERE mtime_ns>={MTIME_SENTINEL}"),
            "registry_meta.root_id": q("SELECT count(*) FROM registry_meta WHERE root_id='c4h-root'"),
            "registry_meta.built_at": q("SELECT count(*) FROM registry_meta WHERE built_at='c4h-built'"),
            "registry_meta.generation_id": q("SELECT count(*) FROM registry_meta WHERE generation_id LIKE 'c4h-gen%'"),
        }
    finally:
        db.close()


def recipe_sha256(name: str) -> str:
    """Identity of a small recipe = canonical hash of its generated records (deterministic, no SQLite involved)."""
    builders = {"FX-UI": lambda: fx_ui(), "GEN-B": lambda: gen_small("B"), "FX-BOUND": fx_bound}
    return canonical_sha256(builders[name]())


# --------------------------------------------------------------------------------------------- independent oracle
def _cursor(index: int, fields: dict, revision: str) -> str:
    """Design cursor contract: base64url(no padding) of {index, revision, signature=sha256(bound fields)}."""
    signature = hashlib.sha256(json.dumps(fields, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    raw = json.dumps({"index": index, "signature": signature, "revision": revision},
                     sort_keys=True, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


class Oracle:
    """Expected API JSON computed only from recipe records (no SQL, no adapter code). Revision is supplied."""

    def __init__(self, records: dict, revision: str):
        self.revision = revision
        self.families = {f["family_id"]: f for f in records["tool_families"]}
        self.packages = sorted(records["tool_packages"], key=lambda p: p["package_id"])
        self.evidence = records["evidence"]
        self.claims = records["claims"]
        self.provenance = {p["provenance_id"]: p for p in records["provenance"]}

    def _search_key(self, family) -> str:
        return " ".join((family["display_name"], family["description"], " ".join(family["category_ids"]))).casefold()

    def catalog_ids(self, query: str = "", category: str = "", sort: str = "name") -> list[str]:
        needle = query.casefold().strip()
        rows = [f for f in self.families.values()
                if (not needle or needle in self._search_key(f))
                and (not category or category in f["category_ids"])]
        if sort == "name":
            key = lambda f: (f["display_name"].casefold(), f["family_id"])  # noqa: E731
        else:
            key = lambda f: (f["category_ids"][0].casefold(), f["display_name"].casefold(), f["family_id"])  # noqa: E731
        return [f["family_id"] for f in sorted(rows, key=key)]

    def _grades(self, family_id):
        present = {e["grade"] for e in self.evidence if e["subject_type"] == "family" and e["subject_id"] == family_id}
        return [g for g in GRADE_ORDER if g in present]

    def catalog_item(self, family_id: str) -> dict:
        f = self.families[family_id]
        return {
            "tool_id": family_id, "display_name": f["display_name"], "category_ids": list(f["category_ids"]),
            "kind": "unknown", "version_count": sum(p["family_id"] == family_id for p in self.packages),
            "evidence_grades": self._grades(family_id), "compatibility_verdicts": [], "installed_state": "unknown",
            "summary": f["description"], "inventory_status": f["inventory_status"],
            "verification_status": f["verification_status"],
        }

    def catalog_page(self, start: int, limit: int, **params) -> dict:
        """Expected body without next_cursor value (cursor bytes are opaque; presence is compared)."""
        ids = self.catalog_ids(**params)
        page = ids[start:start + limit]
        return {"items": [self.catalog_item(i) for i in page], "has_next": start + len(page) < len(ids),
                "catalog_revision": self.revision}

    def categories(self) -> list[dict]:
        counts: dict[str, int] = {}
        for f in self.families.values():
            for c in f["category_ids"]:
                counts[c] = counts.get(c, 0) + 1
        return [{"category_id": c, "family_count": counts[c]} for c in sorted(counts)]

    def family_evidence(self, family_id: str) -> list[dict]:
        rows = [e for e in self.evidence if e["subject_type"] == "family" and e["subject_id"] == family_id]
        rows.sort(key=lambda e: (e["recorded_at"], e["evidence_id"]))
        return [{"evidence_id": e["evidence_id"], "subject_type": e["subject_type"], "subject_id": e["subject_id"],
                 "claim": e["claim"], "grade": e["grade"], "origin_ref": e["provenance_id"],
                 "recorded_at": e["recorded_at"], "limitations": list(e["limitations"])} for e in rows]

    def _prov(self, provenance_id: str) -> dict:
        p = self.provenance[provenance_id]
        return {"provenance_id": provenance_id, "origin_kind": p["origin_kind"], "observed_at": p["observed_at"],
                "trust_level": p["trust_level"]}

    def detail(self, family_id: str) -> dict:
        """The complete expected detail document (every field, nested references, fixed unknowns, cursor)."""
        f = self.families[family_id]
        packages = [p for p in self.packages if p["family_id"] == family_id]
        evidence = self.family_evidence(family_id)
        inline = evidence[:MAX_INLINE_EVIDENCE]
        package_ids = [p["package_id"] for p in packages]
        claims = sorted((c for c in self.claims
                         if (c["subject_type"] == "family" and c["subject_id"] == family_id)
                         or (c["subject_type"] == "package" and c["subject_id"] in set(package_ids))),
                        key=lambda c: (c["subject_type"], c["subject_id"], c["claim_id"]))
        return {
            "tool": {"tool_id": family_id, "display_name": f["display_name"], "category_ids": list(f["category_ids"]),
                     "summary": f["description"], "kind": "unknown", "package_version_ids": package_ids,
                     "evidence_ids": [e["evidence_id"] for e in inline]},
            "package_versions": [{
                "package_version_id": p["package_id"], "tool_id": family_id, "version_label": p["version_label"],
                "source_ids": [], "entrypoint_descriptors": [], "declared_dependencies": [],
                "declared_maya_versions": [], "manifest_origin": "unknown", "source_kind": p["source_kind"],
                "license_status": p["license_status"], "provenance": self._prov(p["provenance_id"])} for p in packages],
            "sources": [], "compatibility": [],
            "license": {"status": "unknown", "spdx_id": None, "source_url": None, "attribution": None,
                        "evidence_ids": [], "package_version_id": None},
            "installed_state": {"state": "unknown", "observation_method": "not_observed", "observed_at": None,
                                "evidence_ids": [], "installation_id": None, "package_version_id": None},
            "evidence_summary": inline, "evidence_total": len(evidence),
            "evidence_next_cursor": (_cursor(len(inline), {"route": "evidence", "tool_id": family_id}, self.revision)
                                     if len(inline) < len(evidence) else None),
            "inventory": {
                "inventory_status": f["inventory_status"], "verification_status": f["verification_status"],
                "family_provenance": self._prov(f["provenance_id"]),
                "claims": [{"claim_id": c["claim_id"], "subject_type": c["subject_type"], "subject_id": c["subject_id"],
                            "field": c["field"], "value": c["value"], "claim_class": c["claim_class"],
                            "evidence_id": c["evidence_id"], "provenance": self._prov(c["provenance_id"])}
                           for c in claims]},
            "catalog_revision": self.revision,
        }


# --------------------------------------------------------------------------------------------- mixed generations
def _pin_problems(body: dict, pinned_revision: str | None) -> list[str]:
    if pinned_revision is not None and body.get("catalog_revision") != pinned_revision:
        return [f"response revision {body.get('catalog_revision')!r} is not the request's pinned revision "
                f"{pinned_revision!r}"]
    return []


def detect_catalog(body: dict, oracles: dict[str, Oracle], start: int, limit: int, *,
                   pinned_revision: str | None = None, **params) -> list[str]:
    """Non-vacuous mixed-generation check for a 200 catalog body: the revision must be a known generation (and the
    request's pinned revision when supplied) and the whole page must equal that generation's oracle."""
    problems = _pin_problems(body, pinned_revision)
    revision = body.get("catalog_revision")
    oracle = oracles.get(revision)
    if oracle is None:
        return problems + [f"unknown revision {revision!r}"]
    if set(body) != {"items", "next_cursor", "catalog_revision"}:
        problems.append(f"catalog fields {sorted(body)} differ from the contract")
    expected = oracle.catalog_page(start, limit, **params)
    if not expected["items"]:
        problems.append("oracle expects no items: this detector input is vacuous for a populated check")
    if body.get("items") != expected["items"]:
        problems.append("items differ from the oracle of the response revision (mixed, missing or altered data)")
    if bool(body.get("next_cursor")) != expected["has_next"]:
        problems.append("continuation presence differs from the oracle")
    return problems


def detect_detail(body: dict, oracles: dict[str, Oracle], family_id: str, *,
                  pinned_revision: str | None = None) -> list[str]:
    """Whole-document detail comparison (missing/extra fields, nested references, cursor) plus pin binding."""
    problems = _pin_problems(body, pinned_revision)
    oracle = oracles.get(body.get("catalog_revision"))
    if oracle is None:
        return problems + [f"unknown revision {body.get('catalog_revision')!r}"]
    if family_id not in oracle.families:
        return problems + [f"{family_id} does not exist in the response revision"]
    expected = oracle.detail(family_id)
    if body != expected:
        problems += [f"detail field {k!r} differs from the oracle" for k in sorted(set(body) | set(expected))
                     if body.get(k, "<missing>") != expected.get(k, "<missing>")]
    return problems


# --------------------------------------------------------------------------------------------- canary scanner
_LEGAL = re.compile(r"[A-Za-z0-9._/-]+\Z")
# C.4-I0.2 (C4-I0.1-A1-03): approved H-REAL identity classes (design §3.3.1 H-REAL field map). Input identities
# come from the submitted Batch; runtime identities are generated by GenerationStore. Both are hidden.
IDENTITY_KINDS = {
    "input": ("batch.source_id", "batch.root_id", "batch.operation_id", "observation.observation_id",
              "provenance.provenance_id", "provenance.local_ref_id"),
    "runtime": ("store_root_name", "generation_file_name", "generation_id", "store_id"),
}


def real_input_identities(batch) -> dict[str, set[str]]:
    """Input identity tokens taken from the Batch itself (never derived from candidate IDs)."""
    return {
        "batch.source_id": {batch.source_id}, "batch.root_id": {batch.root_id},
        "batch.operation_id": {batch.operation_id},
        "observation.observation_id": {o.observation_id for o in batch.observations},
        "provenance.provenance_id": {p.provenance_id for p in batch.provenance} | {batch.generation_provenance_id},
        "provenance.local_ref_id": {p.local_ref_id for p in batch.provenance},
    }


def real_runtime_identities(store, generation_ids) -> dict[str, set[str]]:
    """Runtime identity tokens of a real GenerationStore (root directory name, generation files/IDs, store ID)."""
    from toolvault.core.generation_store import CONTROL_NAME
    files = {p.name for p in Path(store.root).iterdir() if p.is_file() and p.name != CONTROL_NAME
             and not p.name.endswith((".lock", "-journal", "-wal", "-shm"))}
    return {"store_root_name": {Path(store.root).name}, "generation_file_name": files,
            "generation_id": set(generation_ids), "store_id": {store.store_id}}


class CanaryScanner:
    """Scan public surfaces for hidden canaries with per-surface coverage, a designated public positive control,
    numeric sentinels (whole-number matches only), dynamic runtime sentinels and a planted self-control."""

    def __init__(self, hidden: dict[str, str], public_controls: dict[str, str],
                 numeric_hidden: dict[str, set[int]] | None = None):
        if not hidden or not public_controls:
            raise SupportError("scanner needs hidden canaries and public positive controls")
        for token in (*hidden.values(), *public_controls.values()):
            if not token or not _LEGAL.match(token):
                raise SupportError(f"canary must be legal ASCII: {token!r}")
        self.hidden = dict(hidden)
        self.public = dict(public_controls)
        self.numeric = {k: set(v) for k, v in (numeric_hidden or {}).items()}
        self.surfaces: dict[str, dict] = {}
        self.hits: list[tuple[str, str]] = []
        self.public_found: dict[str, int] = {name: 0 for name in self.public}
        self.self_control_detected = False

    def add_dynamic(self, name: str, token: str) -> None:
        """Register a runtime identity (H-REAL store/generation names) as a hidden sentinel."""
        if not token or not _LEGAL.match(token):
            raise SupportError(f"dynamic sentinel must be legal ASCII: {token!r}")
        self.hidden[f"dynamic:{name}"] = token

    def add_identity(self, kind: str, cls: str, tokens) -> None:
        """C.4-I0.2: register every token of one H-REAL identity class. `kind` separates batch-supplied input
        identities from runtime-generated identities; stored-field canaries stay in `hidden`. A token that is already
        registered (under another class or as a stored canary) is rejected: one class cannot stand in for another,
        e.g. candidate IDs for observation IDs."""
        if kind not in IDENTITY_KINDS or cls not in IDENTITY_KINDS[kind]:
            raise SupportError(f"unknown {kind!r} identity class {cls!r}")
        tokens = sorted(set(tokens))
        if not tokens:
            raise SupportError(f"identity class {kind}:{cls} has no tokens")
        start = sum(k.startswith(f"{kind}:{cls}#") for k in self.hidden)
        for n, token in enumerate(tokens, start):
            if not isinstance(token, str) or not token or not _LEGAL.match(token):
                raise SupportError(f"identity token must be legal ASCII: {token!r}")
            if token in self.hidden.values() or token in self.public.values():
                raise SupportError(f"identity token {token!r} is already registered under another class")
            self.hidden[f"{kind}:{cls}#{n}"] = token

    def identity_counts(self) -> dict[str, dict[str, int]]:
        counts = {kind: {} for kind in IDENTITY_KINDS}
        for key in self.hidden:
            kind, _, rest = key.partition(":")
            if kind in IDENTITY_KINDS:
                cls = rest.split("#")[0]
                counts[kind][cls] = counts[kind].get(cls, 0) + 1
        return counts

    @staticmethod
    def _decode(payload) -> tuple[str, list]:
        text = payload.decode("utf-8", "replace") if isinstance(payload, (bytes, bytearray)) else str(payload)
        variants, numbers = [text, unquote(text)], []
        try:
            value = json.loads(text)
            variants.append(json.dumps(value, ensure_ascii=False))
            stack = [value]
            while stack:
                item = stack.pop()
                if isinstance(item, dict):
                    stack.extend(item.values())
                elif isinstance(item, list):
                    stack.extend(item)
                elif isinstance(item, int) and not isinstance(item, bool):
                    numbers.append(item)
        except (ValueError, TypeError):
            pass
        return "\n".join(variants), numbers

    def _matches(self, text: str, numbers: list) -> list[str]:
        found = [field for field, token in self.hidden.items() if token in text]
        whole = {int(m) for m in re.findall(r"(?<![0-9A-Za-z])[0-9]{9,}(?![0-9A-Za-z])", text)}
        for field, values in self.numeric.items():
            if values & (whole | set(numbers)):
                found.append(field)
        return found

    def scan(self, surface: str, payload) -> None:
        raw_len = len(payload) if isinstance(payload, (bytes, bytearray, str)) else len(str(payload))
        text, numbers = self._decode(payload)
        entry = self.surfaces.setdefault(surface, {"items": 0, "bytes": 0})
        entry["items"] += 1
        entry["bytes"] += raw_len
        self.hits += [(surface, field) for field in self._matches(text, numbers)]
        for name, token in self.public.items():
            if token in text:
                self.public_found[name] += 1

    def self_control(self) -> bool:
        """Plant every hidden token and one numeric sentinel into a private control payload; all must be detected.
        The control does not count as coverage or as a hit."""
        payload = json.dumps({"planted": list(self.hidden.values()),
                              "n": [next(iter(v)) for v in self.numeric.values() if v]})
        text, numbers = self._decode(payload)
        found = set(self._matches(text, numbers))
        self.self_control_detected = found == set(self.hidden) | {k for k, v in self.numeric.items() if v}
        return self.self_control_detected

    def report(self, stored: dict[str, int], required_surfaces: list[str] | tuple = (),
               public_control: str | None = PUBLIC_CONTROL[0], required_identities: dict | None = None) -> dict:
        """`stored`: count of each hidden canary verified as stored (read back from SQLite) before scanning.
        `required_identities`: {kind: [class, ...]} that must each have at least one registered token."""
        problems = []
        prefixes = ("dynamic:", *(f"{kind}:" for kind in IDENTITY_KINDS))
        for field in [f for f in self.hidden if not f.startswith(prefixes)] + list(self.numeric):
            if stored.get(field, 0) <= 0:
                problems.append(f"hidden canary {field} was not verified as stored")
        identities = self.identity_counts()
        for kind, classes in (required_identities or {}).items():
            for cls in classes:
                if identities.get(kind, {}).get(cls, 0) <= 0:
                    problems.append(f"required {kind} identity {cls} not registered")
        if not self.surfaces or sum(s["bytes"] for s in self.surfaces.values()) == 0:
            problems.append("zero scan coverage")
        for surface in required_surfaces:
            got = self.surfaces.get(surface, {"items": 0, "bytes": 0})
            if got["items"] <= 0 or got["bytes"] <= 0:
                problems.append(f"required surface {surface} not covered ({got})")
        if public_control is not None and self.public_found.get(public_control, 0) <= 0:
            problems.append(f"designated public control {public_control} not found (scanner not seeing bodies?)")
        if not self.self_control_detected:
            problems.append("scanner self-control not run or not detected")
        problems += [f"hidden canary {field} found on {surface}" for surface, field in self.hits]
        return {"surfaces": self.surfaces, "stored": dict(stored), "hits": len(self.hits),
                "public_found": dict(self.public_found), "self_control_detected": self.self_control_detected,
                "dynamic": sorted(f for f in self.hidden if f.startswith("dynamic:")), "identities": identities,
                "problems": problems, "verdict": "PASS" if not problems else "FAIL"}


# --------------------------------------------------------------------------------------------- evidence classes
class Ledger:
    """Monotonic pin ledger shared by both harness classes."""

    def __init__(self):
        self.entries: list[dict] = []
        self._lock = threading.Condition()
        self._seq = 0
        self.open_pins = 0

    def enter(self, generation: str | None) -> dict:
        with self._lock:
            self._seq += 1
            entry = {"seq": self._seq, "generation": generation, "revision": None, "t_enter": time.monotonic(),
                     "t_acquired": None, "t_released": None}
            self.entries.append(entry)
            self.open_pins += 1
            return entry

    def release(self, entry: dict) -> None:
        with self._lock:
            entry["t_released"] = time.monotonic()
            self.open_pins -= 1
            self._lock.notify_all()

    def wait_closed(self, timeout: float = 10.0) -> bool:
        with self._lock:
            return self._lock.wait_for(lambda: self.open_pins == 0, timeout)

    def assert_released(self, timeout: float = 10.0) -> None:
        """Visible failure for unreleased pins (never a silent pass)."""
        if not self.wait_closed(timeout):
            raise SupportError(f"{self.open_pins} pin(s) not released within {timeout}s")


class SwitchHarness:
    """H-SWITCH: test-only selection over genuine Registry files. The lock only captures the selected path;
    each pin opens its own verified InventoryRegistry outside the lock."""

    evidence_class = "H-SWITCH"

    def __init__(self, paths: dict[str, Path], initial: str):
        if initial not in paths:
            raise SupportError("unknown initial generation")
        self.paths = dict(paths)
        self.selected = initial
        self._lock = threading.Lock()
        self.ledger = Ledger()
        self.switches: list[tuple[str, float]] = []

    def switch(self, name: str) -> float:
        if name not in self.paths:
            raise SupportError(f"unknown generation {name!r}")
        with self._lock:
            self.selected = name
            stamp = time.monotonic()
            self.switches.append((name, stamp))
        return stamp

    @contextmanager
    def pin(self):
        from types import SimpleNamespace

        from toolvault.core.inventory_registry import InventoryRegistry
        with self._lock:
            name = self.selected
            path = self.paths[name]
        entry = self.ledger.enter(name)
        try:
            registry = InventoryRegistry(path)
            entry["t_acquired"] = time.monotonic()
            entry["revision"] = registry.revision
            try:
                yield SimpleNamespace(registry=registry)
            finally:
                registry.close()
        finally:
            self.ledger.release(entry)


class RealStoreLedger:
    """H-REAL: delegates to a real GenerationStore; records the same ledger. Cannot switch generations."""

    evidence_class = "H-REAL"

    def __init__(self, store):
        self.store = store
        self.ledger = Ledger()

    def switch(self, name):
        raise SupportError("H-REAL cannot switch; publication goes through GenerationStore.ingest/rollback")

    @contextmanager
    def pin(self):
        entry = self.ledger.enter(None)
        try:
            with self.store.pin() as pinned:
                entry["t_acquired"] = time.monotonic()
                entry["revision"] = pinned.registry.revision
                entry["generation"] = pinned.registry.generation_id
                yield pinned
        finally:
            self.ledger.release(entry)


def evidence_record(harness, scenario: str, subcase: str, outcome: str, **detail) -> dict:
    """Every C.4 record carries the class of the harness that produced it; it cannot be relabelled."""
    cls = getattr(harness, "evidence_class", None)
    if cls not in EVIDENCE_CLASSES:
        raise SupportError("records must come from an H-SWITCH or H-REAL harness")
    if "evidence_class" in detail and detail["evidence_class"] != cls:
        raise SupportError(f"cannot relabel {cls} evidence as {detail['evidence_class']}")
    detail.pop("evidence_class", None)
    return {"scenario": scenario, "subcase": subcase, "outcome": outcome, "evidence_class": cls, **detail}


# --------------------------------------------------------------------------------------------- resource bounds
class Budget:
    """Cooperative bounds and deterministic cleanup for a test-owned temporary root (plan §8.3).
    Limits are checked only when `check()` is called; it never interrupts running code."""

    def __init__(self, *, max_bytes: int = 64 * 1024 * 1024, deadline_s: float = 60.0, prefix: str = "toolvault-c4-"):
        self.max_bytes = max_bytes
        self.deadline = time.monotonic() + deadline_s
        self.root = Path(tempfile.mkdtemp(prefix=prefix))
        self.closed = False

    def used_bytes(self) -> int:
        total = 0
        for base, _dirs, files in os.walk(self.root):
            for name in files:
                try:
                    total += os.lstat(os.path.join(base, name)).st_size
                except OSError:
                    pass
        return total

    def check(self) -> None:
        if time.monotonic() > self.deadline:
            raise SupportError("STOP: deadline exceeded")
        used = self.used_bytes()
        if used > self.max_bytes:
            raise SupportError(f"STOP: temp budget exceeded ({used} > {self.max_bytes} bytes)")

    def remaining(self) -> float:
        return max(0.0, self.deadline - time.monotonic())

    def close(self) -> None:
        """Remove the root; cleanup failures propagate (they are reported, never suppressed)."""
        if not self.closed:
            if self.root.exists():
                shutil.rmtree(self.root)
            self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()


def bounded_join(threads, timeout: float = 10.0) -> list[str]:
    """Join every thread within one shared deadline; report the names still alive (does not kill them)."""
    deadline = time.monotonic() + timeout
    for thread in threads:
        thread.join(max(0.0, deadline - time.monotonic()))
    return [t.name for t in threads if t.is_alive()]


def assert_no_live_threads(threads, timeout: float = 10.0) -> None:
    """Visible failure for leaked worker threads."""
    alive = bounded_join(threads, timeout)
    if alive:
        raise SupportError(f"leaked live threads: {alive}")
