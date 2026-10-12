"""ToolVault C.4 aggregate acceptance validator (C.4-I0.2: manifest v3, thresholds v2, payload v3, envelope v1).

Reads the reviewed mandatory manifest v3, the approved threshold contract v2 and the C.4 producer payloads, and decides
one verdict (design §7, C.4-D0.1b; hardening C.4-I0.1; contract closure C.4-I0.2):

  CONTROL_PASS  exit 3  every check passed and every payload came from a ZIP that matched a SYNTHETIC collector
                        envelope: proves validator logic only, never a C.4 acceptance
  FAIL / BLOCKED / NOT_COMPLETE  exit 1
  ACCEPT        exit 0  NOT REACHABLE in I0.2. A caller-supplied envelope (synthetic:false, any method string) is not
                        proof of external authentication; until a trusted GitHub collector and its independent
                        verification boundary are implemented and authorized, real-acceptance claims are NOT_COMPLETE.

Provenance is non-circular (C4-I0.1-A1-04): producer payload bytes are immutable and never carry their own artifact
ID or ZIP digest. A collector-owned envelope lists runs, jobs, artifacts, ZIP SHA-256 and the SHA-256 of the exact
archived member bytes; this validator rehashes every supplied ZIP and member and binds the payload's suite/OS/source
SHA/contract identities to the envelope. Loose payload files are never authenticated.

The validator fails closed. Every raw result is validated before any OS/suite filtering; each mandatory subcase must
appear exactly once with its declared evidence class, profiles, dataset/recipe identities, exact assertion set,
schedule, privacy census (including the H-REAL input/runtime identity classes) and numeric evidence. Fast payloads
must carry complete, schema-valid constituent gate records (suite + inventory v5, the exact two fixture paths, the 24
frozen HTTP check identities, JavaScript 46/46, Windows-only 32/32 on Windows), re-checked here rather than trusted.
Input is decoded strictly (no duplicate keys, no NaN/Infinity). A fresh structured result is written to writable --out destinations; output I/O failures are reported separately.

Usage: python tools/ci/toolvault_c4_acceptance.py --expected-sha SHA --out FILE
           [--envelope ENVELOPE.json --archive ARTIFACT.zip ...] [PAYLOAD.json ...]
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import math
import os
import re
import sys
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_MANIFEST = HERE / "toolvault_c4_manifest.v3.json"
DEFAULT_THRESHOLDS = HERE / "toolvault_c4_thresholds.v2.json"
DEFAULT_INVENTORY = HERE / "toolvault_required_tests.v5.json"
# Approved contract identities (canonical JSON SHA-256). A different file is not the reviewed contract.
CONTRACT_PINS = {
    "manifest": (3, "ac8091aba30d2594967a33903a2a9b56e742020d4331a57223a0c6cce18ca373"),
    "thresholds": (2, "c9a78e451150d608c3a30cc93566012a1352554cad5aeb41e32a784aa4205362"),
}
MANDATORY_SUITES = ("fast", "workload")
SUITES = (*MANDATORY_SUITES, "diagnostic")
SEVERITY = ("FAIL", "BLOCKED", "INCOMPLETE")
VERDICT = {"FAIL": "FAIL", "BLOCKED": "BLOCKED", "INCOMPLETE": "NOT_COMPLETE"}
EXIT = {"ACCEPT": 0, "CONTROL_PASS": 3}
OUTCOMES = {"PASS": None, "FAIL": "FAIL", "ERROR": "FAIL", "BLOCKED": "BLOCKED", "NOT_RUN": "INCOMPLETE"}
PROHIBITED_OUTCOMES = ("SKIP", "XFAIL", "XPASS")
RESULT_KEYS = {"scenario", "subcase", "outcome", "evidence_class", "profiles", "datasets", "assertions", "schedule",
               "privacy", "samples", "warmup", "unit", "values", "max_json_body_bytes", "walk", "note"}
RECORD_KEYS = {"record", "version", "suite", "os", "source_sha", "manifest_version", "manifest_sha256",
               "thresholds_version", "thresholds_sha256", "process", "results", "constituents", "environment"}
PERMITTED_RUN_ATTEMPTS = (1,)
# C4-I0.1-A1-03: approved H-REAL identity classes; every H-REAL privacy subcase must require all of them.
REAL_INPUT_IDENTITIES = ["batch.source_id", "batch.root_id", "batch.operation_id", "observation.observation_id",
                         "provenance.provenance_id", "provenance.local_ref_id"]
REAL_RUNTIME_IDENTITIES = ["store_root_name", "generation_file_name", "generation_id", "store_id"]
PRIVACY_SPEC_KEYS = {"surfaces", "stored_fields", "input_identities", "runtime_identities", "public_control"}
PRIVACY_RESULT_KEYS = {"surfaces", "stored", "input_identities", "runtime_identities", "public_control",
                       "self_control", "hits"}
SCENARIO_ID = re.compile(r"^[A-Z]{1,2}-\d{2}[a-zA-Z]?$")
TOKEN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,63}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
SHA40 = re.compile(r"^[0-9a-f]{40}$")
SURROGATE = re.compile(r"[\ud800-\udfff]")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
UNITS = {"s", "ms", "bytes"}
STATISTICS = {"p95": 30, "max": None}


class MalformedInput(ValueError):
    pass


# ------------------------------------------------------------------------------------------------ strict decoding
def _pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise MalformedInput(f"duplicate JSON key {key!r}")
        out[key] = value
    return out


def _constant(name):
    raise MalformedInput(f"non-standard JSON constant {name}")


def _float(text):
    value = float(text)
    if not math.isfinite(value):
        raise MalformedInput(f"non-finite JSON number {text}")
    return value


def strict_loads(raw: bytes | str):
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    value = json.loads(raw, object_pairs_hook=_pairs, parse_constant=_constant, parse_float=_float)
    # JSON escapes can decode to lone surrogates even when the source bytes are valid UTF-8.
    # Check keys AND values before any diagnostic or canonical UTF-8 encoding consumes them.
    pending = [("$", value)]
    while pending:
        path, item = pending.pop()
        if isinstance(item, str):
            match = SURROGATE.search(item)
            if match:
                raise MalformedInput(f"isolated Unicode surrogate U+{ord(match[0]):04X} at {path}")
        elif isinstance(item, dict):
            for key, child in item.items():
                pending.append((f"{path}[{ascii(key)}]", child))
                pending.append((f"{path} object key {ascii(key)}", key))
        elif isinstance(item, list):
            pending.extend((f"{path}[{i}]", child) for i, child in enumerate(item))
    return value


def strict_load(path: Path, raw: bytes | None = None):
    try:
        return strict_loads(Path(path).read_bytes() if raw is None else raw)
    except MalformedInput as exc:
        raise MalformedInput(f"{Path(path).name}: {exc}") from None
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MalformedInput(f"{Path(path).name}: malformed JSON ({exc})") from None


def canonical_sha256(value) -> str:
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def is_sha256(value) -> bool:
    """Digest fields are lowercase hex strings, never coerced JSON scalars."""
    return isinstance(value, str) and HEX64.fullmatch(value) is not None


def is_number(value, *, integer=False) -> bool:
    """Finite, non-negative, not a boolean; integers only where required (fractional bytes/counts rejected)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if isinstance(value, float) and (not math.isfinite(value) or integer):
        return False
    return value >= 0


def is_count(value, *, positive=False) -> bool:
    return is_number(value, integer=True) and (value > 0 or not positive)


def _fields(ev, where, doc, domains) -> bool:
    """Check JSON types before equality, hashing, sorting or truthiness. Missing policy stays at the caller."""
    valid = True
    for field, (predicate, description) in domains.items():
        if field in doc and not predicate(doc[field]):
            ev.add("FAIL", f"{where}.{field} must be {description}")
            valid = False
    return valid


def _strings(value) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def statistic(samples: list[float], name: str) -> float:
    ordered = sorted(samples)
    if name == "p95":
        if len(ordered) != 30:
            raise ValueError("p95 is defined on exactly 30 samples")
        return ordered[28]
    if name == "max":
        if not ordered:
            raise ValueError("max needs at least one sample")
        return ordered[-1]
    raise ValueError(f"unknown statistic {name}")


def _load_gate():
    spec = importlib.util.spec_from_file_location("toolvault_ci_gate_for_c4", HERE / "toolvault_ci_gate.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Evaluation:
    def __init__(self):
        self.problems: list[tuple[str, str]] = []

    def add(self, severity: str, message: str) -> None:
        assert severity in SEVERITY
        self.problems.append((severity, message))

    def verdict(self, synthetic: bool = False) -> str:
        for severity in SEVERITY:
            if any(s == severity for s, _ in self.problems):
                return VERDICT[severity]
        return "CONTROL_PASS" if synthetic else "ACCEPT"


# ------------------------------------------------------------------------------------------------ contract schema
def check_contracts(manifest: dict, thresholds: dict, ev: Evaluation, *, pinned: bool = True) -> None:
    """Full manifest/threshold schema validation (C4-I0-A1-07; manifest v3 adds C4-I0.1-A1-01..04). Any defect is
    FAIL."""
    def bad(message):
        ev.add("FAIL", f"contract: {message}")

    if pinned:
        for name, doc in (("manifest", manifest), ("thresholds", thresholds)):
            version, digest = CONTRACT_PINS[name]
            if doc.get("version") != version or canonical_sha256(doc) != digest:
                bad(f"{name} is not the approved contract identity (v{version}, sha256 {digest[:12]}...)")
    if manifest.get("manifest") != "toolvault-c4-acceptance" or manifest.get("version") != 3:
        bad("manifest identity/version mismatch")
    if thresholds.get("thresholds") != "toolvault-c4-thresholds" or thresholds.get("version") != 2:
        bad("threshold contract identity/version mismatch")
    os_set = manifest.get("os")
    if os_set != ["linux", "windows"]:
        bad("manifest OS set must be ['linux', 'windows']")
        os_set = ["linux", "windows"]
    suites = manifest.get("suites") or {}
    if set(suites) != set(SUITES) or [k for k in MANDATORY_SUITES if not suites[k].get("mandatory")] \
            or suites["diagnostic"].get("mandatory") is not False:
        bad("suite set must be fast/workload (mandatory) and diagnostic (non-mandatory)")
    classes = manifest.get("evidence_classes") or {}
    if set(classes) != {"H-SWITCH", "H-REAL", "FIXTURE", "NONE"}:
        bad("evidence classes must be exactly H-SWITCH, H-REAL, FIXTURE, NONE")
    profiles = manifest.get("profiles") or {}
    for name, profile in profiles.items():
        if not isinstance(profile.get("recipe"), dict) or canonical_sha256(profile["recipe"]) != profile.get("recipe_sha256"):
            bad(f"profile {name} recipe hash does not match its recipe")
        if (profile.get("suite") not in SUITES or not isinstance(profile.get("mandatory"), bool)
                or profile["mandatory"] != (profile["suite"] in MANDATORY_SUITES)):
            bad(f"profile {name} has an invalid suite/mandatory flag")
    metrics = thresholds.get("metrics") or {}
    scenarios = manifest.get("scenarios")
    if not isinstance(scenarios, list) or not scenarios:
        bad("manifest has no scenarios")
        return
    by_id = {}
    for s in scenarios:
        sid = s.get("id")
        if not isinstance(sid, str) or not SCENARIO_ID.match(sid):
            bad(f"invalid scenario ID {sid!r}")
            continue
        if sid in by_id:
            bad(f"duplicate scenario ID {sid}")
        by_id[sid] = s
    subcase_ids = Counter()
    metric_users: dict[str, set] = {}
    for sid, s in by_id.items():
        kind, suite, subs = s.get("kind"), s.get("suite"), s.get("subcases")
        if kind not in ("mandatory", "diagnostic"):
            bad(f"scenario {sid} has invalid kind {kind!r}")
        if suite not in SUITES:
            bad(f"scenario {sid} has unknown suite {suite!r}")
        if kind == "diagnostic" and suite != "diagnostic":
            bad(f"diagnostic scenario {sid} is placed in a mandatory suite")
        if kind == "mandatory" and suite not in MANDATORY_SUITES:
            bad(f"mandatory scenario {sid} is placed outside the mandatory suites")
        if not isinstance(subs, list):
            bad(f"scenario {sid} has no subcase list")
            continue
        alias = s.get("satisfied_by")
        if alias is not None:
            target = by_id.get(alias) if isinstance(alias, str) else None
            if target is None and isinstance(alias, str):
                target = next((x for x in scenarios if x.get("id") == alias), None)
            if target is None:
                bad(f"alias {sid} -> {alias!r} is dangling")
            elif alias == sid or target.get("satisfied_by") is not None:
                bad(f"alias {sid} -> {alias} is cyclic or chained")
            elif target.get("kind") != "mandatory" or target.get("suite") != suite or not target.get("subcases"):
                bad(f"alias {sid} -> {alias} targets a non-mandatory, other-suite or empty scenario")
            if subs:
                bad(f"alias {sid} hides its own executable subcases")
            if kind != "mandatory":
                bad(f"alias {sid} must be a mandatory scenario")
            continue
        if not subs:
            bad(f"scenario {sid} has no subcases and no alias")
        for c in subs:
            _check_subcase_schema(bad, sid, s, c, os_set, classes, profiles, metrics, metric_users)
            subcase_ids[c.get("id")] += 1
    for cid, n in subcase_ids.items():
        if n > 1:
            bad(f"subcase ID {cid} is not unique across the manifest")
    # metric <-> subcase <-> sampling <-> units, both directions
    for name, metric in metrics.items():
        if metric.get("unit") not in UNITS:
            bad(f"metric {name} has unknown unit {metric.get('unit')!r}")
        limit, stop = metric.get("limit") or {}, (metric.get("stop") or {}).get("value")
        if set(limit) != set(os_set) or not all(is_number(v) and v > 0 for v in limit.values()):
            bad(f"metric {name} limits are not positive numbers for every OS")
        elif not is_number(stop) or any(v > stop for v in limit.values()):
            bad(f"metric {name} has no hard STOP value at or above its limits")
        if metric.get("value_type") != ("integer" if metric.get("unit") == "bytes" else "number"):
            bad(f"metric {name} value type does not match its unit")
        if sorted(metric.get("applies_to") or []) != sorted(metric_users.get(name, set())):
            bad(f"metric {name} applies_to does not match the subcases that use it")
    for name in metric_users:
        if name not in metrics:
            bad(f"subcase references unknown metric {name}")
    # vector subcases and the mandatory record digest
    vector = manifest.get("vector_subcases") or {}
    by_scenario = vector.get("by_scenario") or {}
    actual = {k: len(by_id.get(k, {}).get("subcases") or []) for k in by_scenario}
    if actual != by_scenario or sum(actual.values()) != vector.get("per_os") or vector.get("per_os") != 329:
        bad(f"vector subcases per OS are {sum(actual.values())}, manifest requires 329")
    keys = sorted(f"{s['id']}::{c.get('id')}::{o}" for s in by_id.values() if s.get("kind") == "mandatory"
                  for c in s.get("subcases") or [] for o in c.get("os") or [])
    if (len(keys) != manifest.get("mandatory_record_count")
            or hashlib.sha256("\n".join(keys).encode()).hexdigest() != manifest.get("mandatory_records_sha256")):
        bad("mandatory record list does not match its recorded count/digest")
    per_os = {o: sum(k.endswith("::" + o) for k in keys) for o in os_set}
    if per_os != manifest.get("mandatory_records_per_os"):
        bad("mandatory records per OS do not match the recorded counts")
    if not isinstance(manifest.get("fast_constituents"), dict) or not isinstance(manifest.get("evidence_contract"), dict):
        bad("manifest lacks the fast constituent / evidence contract sections")
    else:
        _check_constituent_contract(bad, manifest["fast_constituents"])
        payload = manifest["evidence_contract"].get("payload") or {}
        envelope = manifest["evidence_contract"].get("envelope") or {}
        if (payload.get("record"), payload.get("version"), envelope.get("envelope"), envelope.get("version")) != \
                ("toolvault-c4-evidence", 3, "toolvault-c4-collector-envelope", 1):
            bad("evidence contract must be producer payload v3 + collector envelope v1")
    # thresholds: approval and runner metadata
    approval = thresholds.get("approval") or {}
    if approval.get("status") != "APPROVED":
        ev.add("INCOMPLETE", "threshold contract is not APPROVED: performance cannot PASS, C.4 cannot be ACCEPT")
    if not (approval.get("approved_by") == "FRIDAY" and isinstance(approval.get("authority"), str)
            and DATE.match(str(approval.get("approval_date", ""))) and approval.get("reference")
            and approval.get("evidence_form") and approval.get("version") == thresholds.get("version")):
        ev.add("INCOMPLETE", "threshold approval metadata incomplete (authority, date, reference, evidence form)")
    runner = thresholds.get("runner_class") or {}
    required_env = thresholds.get("runner_environment_required") or {}
    if any(not (runner.get(o) or {}).get("id") for o in os_set) or not required_env.get("strings") \
            or not required_env.get("positive_integers"):
        bad("runner class identity or required runner environment fields are undefined")


def _check_constituent_contract(bad, fc) -> None:
    gate = _load_gate()
    fixtures, http, schemas = fc.get("fixtures") or {}, fc.get("http") or {}, fc.get("schemas") or {}
    if fixtures.get("paths") != list(gate.FIXTURES) or fixtures.get("fingerprint_path") not in gate.FIXTURES:
        bad("fixture constituent paths differ from the W3 gate producer FIXTURES")
    checks = http.get("checks") or []
    ids = [c.get("check") for c in checks if isinstance(c, dict)]
    kinds = {"alias", "status404", "status405", "empty_query", "query", "unavailable"}
    if len(ids) != 24 or len(set(ids)) != 24 or len(ids) != len(checks) \
            or not all(c.get("observed") in kinds for c in checks) or http.get("counts") != {"PASS": 24, "FAIL": 0}:
        bad("HTTP constituent must freeze exactly 24 distinct check identities with known observation kinds")
    need = {"environment", "suite", "result_row", "fixtures", "http", "http_check", "js", "windows_only"}
    if set(schemas) != need or not all(isinstance(v, list) and v for v in schemas.values()):
        bad("constituent schemas incomplete")


def _check_subcase_schema(bad, sid, scenario, c, os_set, classes, profiles, metrics, metric_users):
    cid = c.get("id")
    where = f"{sid}/{cid}"
    if not isinstance(cid, str) or not TOKEN_ID.match(cid):
        bad(f"invalid subcase ID {cid!r} in {sid}")
    os_list = c.get("os")
    if not isinstance(os_list, list) or not os_list or len(set(os_list)) != len(os_list) or not set(os_list) <= set(os_set):
        bad(f"{where}: OS set {os_list!r} is not a non-empty subset of {os_set}")
    cls, profs = c.get("evidence_class"), c.get("profiles")
    if cls not in classes:
        bad(f"{where}: unknown evidence class {cls!r}")
    if not isinstance(profs, list) or len(set(profs)) != len(profs) or not set(profs) <= set(profiles):
        bad(f"{where}: profiles {profs!r} are not known profiles")
        profs = []
    if (cls == "NONE") != (not profs):
        bad(f"{where}: evidence class NONE must have no profiles and every other class at least one")
    if scenario.get("kind") == "mandatory":
        for p in profs:
            if not profiles[p].get("mandatory") or profiles[p].get("suite") != scenario.get("suite"):
                bad(f"{where}: profile {p} is not a mandatory {scenario.get('suite')} profile")
    if scenario.get("suite") == "workload" and scenario.get("kind") == "mandatory" and profs and c.get("datasets") is not True:
        bad(f"{where}: workload subcase must require dataset identities")
    assertions = c.get("assertions")
    if assertions is not None and (not isinstance(assertions, list) or not assertions
                                   or len(set(assertions)) != len(assertions)
                                   or not all(isinstance(a, str) and TOKEN_ID.match(a) for a in assertions)):
        bad(f"{where}: invalid assertion list")
    schedule = c.get("schedule")
    if schedule is not None:
        seq, after = schedule.get("switch_sequence"), schedule.get("switch_after")
        ok = (is_count(schedule.get("records"), positive=True) and is_count(schedule.get("workers"), positive=True)
              and schedule.get("records") == schedule.get("workers") * schedule.get("per_worker", 0)
              and isinstance(seq, list) and isinstance(after, list) and len(seq) == len(after) > 0
              and after == sorted(set(after)) and 0 < after[0] and after[-1] < schedule["records"]
              and set(seq) <= set(schedule.get("generations") or []) and seq[0] != "A"
              and all(a != b for a, b in zip(seq, seq[1:])) and schedule.get("worker_exceptions") == 0
              and schedule.get("open_pins_end") == 0)
        if not ok:
            bad(f"{where}: invalid schedule specification")
    privacy = c.get("privacy")
    if privacy is not None:
        surfaces, hidden = privacy.get("surfaces"), privacy.get("stored_fields")
        control = privacy.get("public_control")
        inputs, runtime = privacy.get("input_identities"), privacy.get("runtime_identities")
        if (set(privacy) != PRIVACY_SPEC_KEYS or not surfaces or len(set(surfaces)) != len(surfaces) or not hidden
                or len(set(hidden)) != len(hidden) or not isinstance(inputs, list) or not isinstance(runtime, list)
                or (control is not None and not (control.get("field") and control.get("token")))):
            bad(f"{where}: invalid privacy specification")
        elif cls == "H-REAL" and (sorted(inputs) != sorted(REAL_INPUT_IDENTITIES)
                                  or sorted(runtime) != sorted(REAL_RUNTIME_IDENTITIES)):
            bad(f"{where}: H-REAL privacy census must require every approved input and runtime identity class")
        elif cls != "H-REAL" and (inputs or runtime):
            bad(f"{where}: input/runtime identity classes apply to H-REAL evidence only")
    samples = c.get("samples")
    if samples is not None:
        metric = metrics.get(c.get("metric"))
        metric_users.setdefault(c.get("metric"), set()).add(cid)
        stat = samples.get("statistic")
        if stat not in STATISTICS or (STATISTICS[stat] and samples.get("timed") != STATISTICS[stat]) \
                or not is_count(samples.get("timed"), positive=True) or not is_count(samples.get("warmup")):
            bad(f"{where}: invalid sampling specification")
        elif metric is not None and (metric.get("statistic") != stat or metric.get("unit") != "ms"):
            bad(f"{where}: sampling statistic/unit does not match metric {c.get('metric')}")
    elif c.get("metric") is not None:
        bad(f"{where}: metric without a sampling specification")
    for name in c.get("values") or []:
        metric_users.setdefault(name, set()).add(cid)
        if name in metrics and metrics[name].get("statistic") != "value":
            bad(f"{where}: value metric {name} is not a single-value metric")
    if c.get("json_bound"):
        metric_users.setdefault("T9", set()).add(cid)
    walk = c.get("walk")
    if walk is not None and not (is_count(walk.get("pages"), positive=True) and is_count(walk.get("ids"), positive=True)
                                 and walk["pages"] * walk.get("limit", 0) == walk["ids"]):
        bad(f"{where}: invalid walk specification")


# ------------------------------------------------------------------------------------------------ evaluation
def evaluate(manifest: dict, thresholds: dict, records: list[dict] | None, expected_sha: str, *,
             envelope: dict | None = None, archives: list[tuple[str, bytes]] | None = None,
             inventory_path: Path = DEFAULT_INVENTORY, pinned: bool = True) -> dict:
    """`records`: loose producer payloads (never authenticated). With an `envelope`, payloads are taken only from
    the supplied artifact `archives` [(name, ZIP bytes)] after rehashing them against the envelope."""
    ev = Evaluation()
    check_contracts(manifest, thresholds, ev, pinned=pinned)
    manifest_sha, thresholds_sha = canonical_sha256(manifest), canonical_sha256(thresholds)
    if not isinstance(expected_sha, str) or not SHA40.fullmatch(expected_sha):
        ev.add("FAIL", f"expected SHA {expected_sha!r} is not a 40-hex commit")
    records = list(records or [])
    synthetic = False
    if envelope is not None or archives:
        if records:
            ev.add("FAIL", "loose payload files cannot be bound to a collector envelope; supply the artifact ZIPs")
            records = []
        records, bindings, synthetic = collect(ev, envelope, archives or [], expected_sha)
    else:
        bindings = [None] * len(records)
        ev.add("INCOMPLETE", "artifacts not externally authenticated: no collector envelope supplied")
    owner = {}
    for s in manifest.get("scenarios") or []:
        for c in s.get("subcases") or []:
            owner[(s.get("id"), c.get("id"))] = (s, c)
    gate = _load_gate()
    try:
        inventory_doc = strict_load(inventory_path)
        if not isinstance(inventory_doc, dict):
            raise MalformedInput("inventory must be an object")
        valid = _fields(ev, "inventory", inventory_doc, {
            "version": (lambda v: is_count(v, positive=True), "a positive integer"),
            "required_count": (is_count, "a nonnegative integer"),
            "browser_count": (is_count, "a nonnegative integer"),
            "browser_modules": (_strings, "an array of strings"),
            "required": (_strings, "an array of strings"),
            "required_sha256": (is_sha256, "a SHA-256 string"),
            "windows_only": (lambda v: isinstance(v, dict), "an object"),
        })
        partition = inventory_doc.get("windows_only")
        if isinstance(partition, dict):
            valid = _fields(ev, "inventory.windows_only", partition,
                            {k: (_strings, "an array of strings") for k in gate.REQUIRED_PARTITION}) and valid
        if not valid:
            raise MalformedInput("inventory field domains invalid")
        inventory = gate.load_inventory(inventory_path)
    except Exception as exc:                                     # noqa: BLE001 - reported as FAIL
        inventory = None
        ev.add("FAIL", f"inventory {Path(inventory_path).name} invalid: {exc}")
    want_inv = (manifest.get("fast_constituents") or {}).get("inventory") or {}
    if inventory is not None and (inventory.get("version"), inventory.get("required_count"),
                                  inventory.get("required_sha256")) != (want_inv.get("version"),
                                                                        want_inv.get("required_count"),
                                                                        want_inv.get("required_sha256")):
        ev.add("FAIL", "inventory identity does not match the manifest's fast constituent inventory")

    slots: dict[tuple[str, str], list[int]] = {}
    seen: dict[tuple[str, str, str], list[dict]] = {}
    for n, record in enumerate(records):
        binding = bindings[n]
        label = f"record #{n} ({record.get('suite') if isinstance(record, dict) else '?'}/" \
                f"{record.get('os') if isinstance(record, dict) else '?'})"
        if (not isinstance(record, dict) or record.get("record") != "toolvault-c4-evidence"
                or not is_count(record.get("version")) or record.get("version") != 3):
            ev.add("FAIL", f"{label}: not a C.4 producer payload v3 (record/version)")
            continue
        unknown = sorted(set(record) - RECORD_KEYS)
        if unknown:
            ev.add("FAIL", f"{label}: unknown payload keys {unknown} (post-upload provenance belongs in the envelope)")
        if not _fields(ev, label, record, {
            "suite": (lambda v: isinstance(v, str), "a string"),
            "os": (lambda v: isinstance(v, str), "a string"),
            "manifest_version": (is_count, "a nonnegative integer"),
            "thresholds_version": (is_count, "a nonnegative integer"),
        }):
            continue
        suite, os_name = record.get("suite"), record.get("os")
        if suite not in SUITES or os_name not in (manifest.get("os") or []):
            ev.add("FAIL", f"{label}: unknown suite or OS")
            continue
        if binding is not None and (suite, os_name) != (binding["suite"], binding["os"]):
            ev.add("FAIL", f"{label}: payload suite/OS differ from its envelope artifact {binding['artifact']} "
                           f"({binding['suite']}/{binding['os']})")
        if record.get("source_sha") != expected_sha:
            ev.add("FAIL", f"{label}: wrong source SHA {record.get('source_sha')!r}, expected {expected_sha}")
        if record.get("manifest_sha256") != manifest_sha or record.get("manifest_version") != manifest.get("version"):
            ev.add("FAIL", f"{label}: manifest version/hash mismatch")
        if record.get("thresholds_sha256") != thresholds_sha or record.get("thresholds_version") != thresholds.get("version"):
            ev.add("FAIL", f"{label}: threshold contract version/hash mismatch")
        proc = record.get("process") if isinstance(record.get("process"), dict) else {}
        results = record.get("results")
        if "results" in record and not isinstance(results, list):
            ev.add("FAIL", f"{label}.results must be an array")
            results = []
        elif not results:
            ev.add("INCOMPLETE", f"{label}: empty report")
            results = []
        if not is_count(proc.get("exit_code")) or proc.get("exit_code") != 0:
            ev.add("FAIL", f"{label}: process exit_code (process exit code) {proc.get('exit_code')!r}")
        elif not is_count(proc.get("assertion_failures")) or proc.get("assertion_failures") \
                or any(isinstance(r, dict) and r.get("outcome") in ("FAIL", "ERROR") for r in results):
            ev.add("FAIL", f"{label}: failed assertions hidden behind process exit 0")
        if suite == "fast" and inventory is not None:
            _check_constituents(ev, label, record, manifest, inventory, gate, expected_sha,
                                binding["run_id"] if binding else None)
        elif "constituents" in record and suite != "fast":
            ev.add("FAIL", f"{label}: constituent gate records belong to fast records only")
        if suite == "workload":
            _check_environment(ev, label, record, thresholds, expected_sha)
        slots.setdefault((suite, os_name), []).append(n)
        # -------- every raw result is validated before any filtering (C4-I0-A1-06)
        for i, r in enumerate(results):
            where = f"{label} result #{i}"
            if not isinstance(r, dict):
                ev.add("FAIL", f"{where}: not an object")
                continue
            extra = sorted(set(r) - RESULT_KEYS)
            if extra:
                ev.add("FAIL", f"{where}: unknown result keys {extra}")
            if not _fields(ev, where, r, {k: (lambda v: isinstance(v, str), "a string")
                                          for k in ("outcome", "scenario", "subcase")}):
                continue
            outcome = r.get("outcome")
            if outcome in PROHIBITED_OUTCOMES:
                ev.add("FAIL", f"{where} {r.get('scenario')}/{r.get('subcase')}: prohibited outcome {outcome}")
            elif outcome not in OUTCOMES:
                ev.add("FAIL", f"{where} {r.get('scenario')}/{r.get('subcase')}: unknown outcome {outcome!r}")
            key = (r.get("scenario"), r.get("subcase"))
            found = owner.get(key)
            if found is None:
                ev.add("FAIL", f"{where}: result for unknown scenario/subcase {key}")
                continue
            s, c = found
            if s.get("kind") == "diagnostic" and suite != "diagnostic":
                ev.add("FAIL", f"{where}: diagnostic {key[0]} substituted for mandatory evidence")
                continue
            if s.get("kind") == "mandatory" and suite == "diagnostic":
                ev.add("FAIL", f"{where}: diagnostic record cannot fill mandatory slot {key[0]}/{key[1]}")
                continue
            if suite != s.get("suite"):
                ev.add("FAIL", f"{where}: {key} belongs to the {s.get('suite')} suite, not {suite}")
                continue
            if os_name not in (c.get("os") or []):
                ev.add("FAIL", f"{where}: inapplicable result {key[0]}/{key[1]} in a {os_name} record "
                               f"(subcase OS {c.get('os')})")
                continue
            if s.get("kind") == "mandatory":
                seen.setdefault((key[0], key[1], os_name), []).append(r)

    for suite in MANDATORY_SUITES:
        for os_name in manifest.get("os") or []:
            found = slots.get((suite, os_name), [])
            if not found:
                ev.add("INCOMPLETE", f"missing {suite} record for {os_name}")
            elif len(found) > 1:
                ev.add("FAIL", f"duplicate {suite} records for {os_name}")
        runs = {bindings[n]["run_id"] for o in ("linux", "windows") for n in slots.get((suite, o), [])
                if bindings[n] is not None}
        if len(runs) > 1:
            ev.add("FAIL", f"{suite} records come from different workflow runs {sorted(runs)}")

    metrics = thresholds.get("metrics") or {}
    dataset_ids: dict[tuple[str, str], set] = {}
    for s in manifest.get("scenarios") or []:
        if s.get("kind") != "mandatory" or s.get("satisfied_by"):
            continue
        for c in s.get("subcases") or []:
            for os_name in c.get("os") or []:
                got = seen.get((s["id"], c["id"], os_name), [])
                where = f"{s['id']}/{c['id']}/{os_name}"
                if not got:
                    ev.add("INCOMPLETE", f"missing mandatory subcase {where}")
                    continue
                if len(got) > 1:
                    ev.add("FAIL", f"duplicate mandatory subcase {where}")
                r = got[0]
                outcome = r.get("outcome")
                if outcome != "PASS":
                    if outcome in OUTCOMES:
                        ev.add(OUTCOMES[outcome], f"{where}: outcome {outcome}")
                # Outcome completeness must not suppress malformed present fields or proven STOP.
                _check_result(ev, where, s, c, r, os_name, metrics, manifest, dataset_ids,
                              complete=outcome == "PASS")
    for (profile, os_name), ids in dataset_ids.items():
        if len(ids) > 1:
            ev.add("FAIL", f"profile {profile} has inconsistent dataset identities on {os_name}")
    if envelope is not None and synthetic is False and isinstance(envelope, dict) \
            and isinstance(envelope.get("synthetic"), bool):
        ev.add("INCOMPLETE", "external collector authentication is not implemented or authorized (C.4-I0.2 trust "
                             "boundary): a caller-supplied envelope, synthetic:false or a method string is not proof; "
                             "no ACCEPT is possible from this validator")
    verdict = ev.verdict(synthetic)
    if verdict == "ACCEPT":                                      # unreachable by construction; fail closed anyway
        ev.add("INCOMPLETE", "no trusted collector verification boundary is implemented")
        verdict = ev.verdict(synthetic)
    return {"verdict": verdict, "exit_code": EXIT.get(verdict, 1),
            "problems": [f"{s}: {m}" for s, m in ev.problems],
            "manifest_sha256": manifest_sha, "thresholds_sha256": thresholds_sha, "expected_sha": expected_sha,
            "records": len(records), "envelope": ("synthetic" if synthetic else
                                                  "unverified" if envelope is not None else "absent"),
            "note": ("synthetic envelope: validator-logic control only, not a C.4 acceptance"
                     if verdict == "CONTROL_PASS" else "")}


# ------------------------------------------------------------------------------------------------ envelope + ZIPs
ENVELOPE_KEYS = {"envelope", "version", "synthetic", "repository", "head_sha", "collector", "runs", "jobs", "artifacts"}
COLLECTOR_KEYS = {"name", "source_commit", "schema_version", "collected_at"}
RUN_KEYS = {"run_id", "workflow", "event", "run_attempt", "conclusion"}
JOB_KEYS = {"job_id", "run_id", "run_attempt", "name", "suite", "os", "head_sha", "conclusion"}
ARTIFACT_KEYS = {"artifact_id", "name", "job_id", "suite", "os", "zip_sha256", "zip_bytes", "members"}
MEMBER_KEYS = {"path", "sha256", "bytes"}


def _is_id(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def collect(ev, envelope, archives, expected_sha):
    """C4-I0.1-A1-04: bind immutable producer payloads (ZIP members) to a collector-owned envelope. Payload bytes
    never carry their own artifact/ZIP identity. Returns (payloads, bindings, synthetic)."""
    def bad(message, severity="FAIL"):
        ev.add(severity, f"envelope: {message}")

    if not isinstance(envelope, dict):
        bad("collector envelope missing or not an object; archives cannot be bound")
        return [], [], False
    if envelope.get("envelope") != "toolvault-c4-collector-envelope" or not _is_id(envelope.get("version")) or envelope.get("version") != 1:
        bad("not a toolvault-c4-collector-envelope v1")
        return [], [], False
    if set(envelope) != ENVELOPE_KEYS:
        bad(f"schema: missing {sorted(ENVELOPE_KEYS - set(envelope))} unknown {sorted(set(envelope) - ENVELOPE_KEYS)}")
        return [], [], False
    synthetic = envelope["synthetic"]
    if not isinstance(synthetic, bool):
        bad("synthetic must be true or false")
        return [], [], False
    if envelope["head_sha"] != expected_sha:
        bad(f"HEAD {envelope['head_sha']!r} differs from the expected SHA")
    if not isinstance(envelope["repository"], str) or not envelope["repository"]:
        bad("repository missing")
    col = envelope["collector"]
    if not (isinstance(col, dict) and set(col) == COLLECTOR_KEYS
            and isinstance(col.get("source_commit"), str) and SHA40.fullmatch(col["source_commit"])
            and _is_id(col.get("schema_version")) and col["schema_version"] == 1 and isinstance(col.get("name"), str) and col["name"]
            and isinstance(col.get("collected_at"), str) and col["collected_at"]):
        bad("collector identity incomplete (name, source_commit, schema_version 1, collected_at)")
    runs, jobs, arts = {}, {}, {}
    for kind, items, keys, store, key in (("run", envelope["runs"], RUN_KEYS, runs, "run_id"),
                                          ("job", envelope["jobs"], JOB_KEYS, jobs, "job_id"),
                                          ("artifact", envelope["artifacts"], ARTIFACT_KEYS, arts, "artifact_id")):
        if not isinstance(items, list) or not items:
            bad(f"{kind} list missing or empty")
            continue
        for item in items:
            if not isinstance(item, dict) or set(item) != keys or not _is_id(item.get(key)):
                bad(f"malformed {kind} entry: expected object fields {sorted(keys)} with positive integer {key}; got {item!r:.120}")
                continue
            if item[key] in store:
                bad(f"duplicate {kind} {item[key]}")
                continue
            domains = {
                "run": {"run_attempt": (_is_id, "an integer equal to 1"),
                        "conclusion": (lambda v: isinstance(v, str), "a string")},
                "job": {"run_id": (_is_id, "a positive integer"),
                        "run_attempt": (_is_id, "an integer equal to 1"),
                        **{k: (lambda v: isinstance(v, str), "a string")
                           for k in ("suite", "os", "head_sha", "conclusion")}},
                "artifact": {"job_id": (_is_id, "a positive integer"),
                             **{k: (lambda v: isinstance(v, str), "a string") for k in ("name", "suite", "os")}},
            }
            if not _fields(ev, f"envelope {kind} {item[key]}", item, domains[kind]):
                continue
            store[item[key]] = item
    for run in runs.values():
        if not _is_id(run["run_attempt"]):
            bad(f"run {run['run_id']} run_attempt must be an integer equal to 1")
        elif run["run_attempt"] not in PERMITTED_RUN_ATTEMPTS:
            bad(f"run {run['run_id']} attempt {run['run_attempt']!r} is not a permitted acceptance attempt "
                f"{list(PERMITTED_RUN_ATTEMPTS)} (a rerun cannot replace a failed attempt)")
        if run["conclusion"] != "success":
            bad(f"run {run['run_id']} conclusion {run['conclusion']!r} is not success")
    for job in jobs.values():
        if not _is_id(job["run_attempt"]):
            bad(f"job {job['job_id']} run_attempt must be an integer equal to 1")
        if not _is_id(job["run_id"]) or job["run_id"] not in runs:
            bad(f"job {job['job_id']} references unknown run {job['run_id']}")
        elif job["run_attempt"] != runs[job["run_id"]]["run_attempt"] or job["run_attempt"] not in PERMITTED_RUN_ATTEMPTS:
            bad(f"job {job['job_id']} attempt {job['run_attempt']!r} is not the permitted run attempt")
        if job["conclusion"] != "success":
            bad(f"job {job['job_id']} conclusion {job['conclusion']!r} is not success")
        if job["head_sha"] != expected_sha:
            bad(f"job {job['job_id']} HEAD {job['head_sha']!r} differs from the expected SHA")
        if job["suite"] not in SUITES or job["os"] not in ("linux", "windows"):
            bad(f"job {job['job_id']} has unknown suite/OS")
    by_slot, by_zip, by_job = Counter(), {}, Counter()
    for art in arts.values():
        name = art["name"]
        if not _is_id(art["job_id"]):
            bad(f"artifact {name} job_id must be a positive integer")
            continue
        job = jobs.get(art["job_id"])
        if job is None:
            bad(f"artifact {name} references unknown job {art['job_id']}")
            continue
        by_job[art["job_id"]] += 1
        if (art["suite"], art["os"]) != (job["suite"], job["os"]):
            bad(f"artifact {name} suite/OS {art['suite']}/{art['os']} differ from job {job['job_id']} "
                f"({job['suite']}/{job['os']})")
        if name != f"c4-evidence-{art['suite']}-{art['os']}":
            bad(f"artifact name {name!r} is not c4-evidence-{art['suite']}-{art['os']}")
        if not is_sha256(art["zip_sha256"]):
            bad(f"artifact {name} zip_sha256 must be a 64-character lowercase hex string")
            continue
        if not _is_id(art["zip_bytes"]):
            bad(f"artifact {name} zip_bytes must be a positive integer")
        if art["zip_sha256"] in by_zip:
            bad(f"artifacts {by_zip[art['zip_sha256']]} and {name} claim the same ZIP digest")
        by_zip[art["zip_sha256"]] = name
        members = art["members"]
        want_path = f"c4-evidence-{art['suite']}-{art['os']}.json"
        if not (isinstance(members, list) and len(members) == 1 and isinstance(members[0], dict)
                and set(members[0]) == MEMBER_KEYS and is_sha256(members[0]["sha256"])
                and _is_id(members[0]["bytes"])):
            bad(f"artifact {name} must declare exactly one well-formed member (path, sha256 string, integer bytes)")
        elif members[0]["path"] != want_path:
            bad(f"artifact {name} member path {members[0]['path']!r} is not {want_path}")
        by_slot[(art["suite"], art["os"])] += 1
    for slot, n in by_slot.items():
        if n > 1:
            bad(f"{n} artifacts claim the same suite/OS {slot[0]}/{slot[1]}")
    for job_id, n in by_job.items():
        if n > 1:
            bad(f"job {job_id} owns {n} artifacts")
    # ---- archives: rehash ZIP bytes, then the exact member bytes
    payloads, bindings, used = [], [], set()
    for name, blob in archives:
        digest = hashlib.sha256(blob).hexdigest()
        art = next((a for a in arts.values() if a["zip_sha256"] == digest), None)
        if art is None:
            bad(f"archive {name} (sha256 {digest[:12]}...) matches no envelope artifact (tampered or foreign ZIP)")
            continue
        if art["artifact_id"] in used:
            bad(f"archive {name} duplicates artifact {art['name']}")
            continue
        used.add(art["artifact_id"])
        if len(blob) != art["zip_bytes"]:
            bad(f"archive {name} size {len(blob)} != declared {art['zip_bytes']}")
        try:
            with zipfile.ZipFile(io.BytesIO(blob)) as archive:
                infos = archive.infolist()
                # ZipInfo.filename is sanitized (including NUL truncation); validate the original first.
                raw_names = [i.orig_filename for i in infos]
                invalid_raw = [n for n in raw_names if not n.isascii()
                               or any(ord(c) < 32 or ord(c) == 127 for c in n)]
                if invalid_raw:
                    bad(f"archive {name} raw member path contains forbidden controls/non-ASCII: {invalid_raw!r}")
                    continue
                if any(i.orig_filename != i.filename for i in infos):
                    bad(f"archive {name} raw member path was altered by normalization/sanitization")
                    continue
                names = raw_names
                if len(names) != len(set(names)):
                    bad(f"archive {name} has duplicate/ambiguous entries {sorted(n for n, c in Counter(names).items() if c > 1)}")
                    continue
                unsafe = [n for n in names if n.endswith("/") or n.startswith("/") or "\\" in n
                          or ".." in n.split("/") or ":" in n]
                if unsafe:
                    bad(f"archive {name} has unsafe entries {unsafe}")
                    continue
                member = (art["members"][0] if isinstance(art["members"], list) and art["members"]
                          and isinstance(art["members"][0], dict) else {})
                if names != [member.get("path")]:
                    bad(f"archive {name} entries {names} differ from the envelope member {member.get('path')!r}")
                    continue
                data = archive.read(infos[0])
        except (zipfile.BadZipFile, zipfile.LargeZipFile, RuntimeError, OSError, EOFError) as exc:
            bad(f"archive {name} unreadable: {exc}")
            continue
        if hashlib.sha256(data).hexdigest() != member.get("sha256") or len(data) != member.get("bytes"):
            bad(f"archive {name} member {member.get('path')} bytes differ from the envelope hash (payload tampered)")
            continue
        try:
            payload = strict_loads(data)
        except (MalformedInput, UnicodeDecodeError, json.JSONDecodeError) as exc:
            bad(f"archive {name} member {member.get('path')}: malformed JSON payload ({exc})")
            continue
        job = jobs.get(art["job_id"])
        if job is None:
            continue                                             # already reported: unknown job
        payloads.append(payload)
        bindings.append({"suite": art["suite"], "os": art["os"], "artifact": art["name"], "job_id": job["job_id"],
                         "run_id": job["run_id"]})
    for art in arts.values():
        if art["artifact_id"] not in used:
            bad(f"archive for artifact {art['name']} not supplied", "INCOMPLETE")
    return payloads, bindings, synthetic


# ------------------------------------------------------------------------------------------------ fast constituents
def _int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _fixture_eol_ok(value) -> bool:
    # Compact policy-control form or the exact Git ls-files --eol LF/-text producer form.
    # Token tuples reject duplicate/contradictory w/*, substring matches and unknown tokens.
    return isinstance(value, str) and tuple(value.split()) in (
        ("w/lf",), ("i/lf", "w/lf", "attr/-text"),
    )


def _gate_env_ok(env, os_name, sha) -> bool:
    prefix = "Linux" if os_name == "linux" else "Windows"
    return (env.get("head") == sha and isinstance(env.get("platform"), str) and env["platform"].startswith(prefix)
            and isinstance(env.get("github_run"), str) and env["github_run"].isdigit()
            and isinstance(env.get("runner"), str) and bool(env["runner"])
            and isinstance(env.get("worktree_clean"), bool) and isinstance(env.get("python"), str))


def _http_observed_ok(kind, ok, obs) -> bool:
    if kind == "alias":
        return (isinstance(obs, dict) and set(obs) == {"alias", "canonical", "same_bytes"} and _int(obs["alias"])
                and _int(obs["canonical"]) and isinstance(obs["same_bytes"], bool)
                and ok == (obs["alias"] == 200 and obs["same_bytes"]))
    if kind in ("status404", "status405"):
        return _int(obs) and ok == (obs == int(kind[-3:]))
    if kind == "empty_query":
        return (isinstance(obs, dict) and set(obs) == {"plain", "marked"} and _int(obs["plain"])
                and _int(obs["marked"]) and (not ok or obs["marked"] == 200))
    if kind == "query":
        return obs == "?x=1"
    if kind == "unavailable":
        return isinstance(obs, dict) and set(obs) == {"status"} and _int(obs["status"]) and (not ok or obs["status"] == 503)
    return False


def _check_constituents(ev, label, record, manifest, inventory, gate, sha, run_id) -> None:
    """A-15 PASS alone never establishes compatibility. Every applicable constituent must be a complete,
    non-empty, schema-valid object (C4-I0.1-A1-01) and is re-checked here, including the exact fixture paths and
    the 24 HTTP check identities (C4-I0.1-A1-02)."""
    os_name = record["os"]
    spec = manifest.get("fast_constituents") or {}
    schemas = spec.get("schemas") or {}
    if "constituents" not in record:
        ev.add("INCOMPLETE", f"{label}: fast constituent evidence missing")
        return
    cons = record["constituents"]
    if not isinstance(cons, dict) or not cons:
        ev.add("FAIL", f"{label}: constituents is not a non-empty object (got {type(cons).__name__})")
        return
    want = {"suite", "fixtures", "http", "js"} | ({"windows_only"} if os_name == "windows" else set())
    for name in sorted(want - set(cons)):
        ev.add("INCOMPLETE", f"{label}: constituent {name} missing")
    for name in sorted(set(cons) - want):
        ev.add("FAIL", f"{label}: inapplicable constituent {name} on {os_name}")
    runs, runners = set(), set()

    def fail(name, message):
        ev.add("FAIL", f"{label}: constituent {name} {message}")

    def obj(name, doc, keys) -> bool:
        if not isinstance(doc, dict) or not doc:
            fail(name, f"is not a non-empty object (got {type(doc).__name__})")
            return False
        if set(doc) != set(keys):
            fail(name, f"schema invalid: missing {sorted(set(keys) - set(doc))} unknown {sorted(set(doc) - set(keys))}")
            return False
        return True

    def gate_doc(name, doc, keys, gate_name) -> bool:
        if not obj(name, doc, keys):
            return False
        env = doc["environment"]
        if not obj(f"{name}.environment", env, schemas.get("environment", ())):
            return False
        valid_env = True
        for field in schemas["environment"]:
            value = env[field]
            valid = isinstance(value, bool) if field == "worktree_clean" else isinstance(value, str) and bool(value)
            if not valid:
                expected = "a boolean" if field == "worktree_clean" else "a non-empty string"
                fail(name, f"environment.{field} must be {expected}")
                valid_env = False
        if not valid_env:
            return False
        if not _gate_env_ok(env, os_name, sha):
            fail(name, "environment contradicts SHA/OS/run/runner")
        runs.add(env.get("github_run"))
        runners.add(env.get("runner"))
        if doc["gate"] != gate_name or doc["verdict"] != "PASS" or doc["problems"] != []:
            fail(name, f"is not a PASS {gate_name} gate record with no problems")
        return True

    def counter(name, field, value) -> bool:
        if not is_count(value):
            fail(name, f"{field} must be a nonnegative integer (not bool or float)")
            return False
        return True

    def counters(name, field, values, expected) -> None:
        if not isinstance(values, dict) or set(values) != set(expected):
            fail(name, f"{field} has the wrong counter schema; expected {sorted(expected)}")
            return
        for key, value in values.items():
            counter(name, f"{field}.{key}", value)

    def rows_ok(name, rows) -> bool:
        keys = set(schemas.get("result_row", ()))
        if not isinstance(rows, list) or not rows:
            fail(name, "has malformed raw result rows")
            return False
        valid = True
        for i, row in enumerate(rows):
            if not isinstance(row, dict) or set(row) != keys:
                fail(name, f"has malformed raw result rows: results[{i}] schema; expected {sorted(keys)}")
                valid = False
                continue
            for field in ("id", "kind", "outcome", "detail"):
                if not isinstance(row[field], str):
                    fail(name, f"results[{i}].{field} must be a string")
                    valid = False
            if isinstance(row["outcome"], str) and row["outcome"] not in {"PASS", "SKIP", *gate.REJECTED_OUTCOMES}:
                fail(name, f"results[{i}].outcome is not an approved raw gate outcome")
                valid = False
            if not is_number(row["seconds"]):
                fail(name, f"results[{i}].seconds must be finite, numeric, nonnegative and not boolean")
                valid = False
        return valid

    suite = cons.get("suite", _ABSENT)
    if suite is not _ABSENT and gate_doc("suite", suite, schemas.get("suite", ()), f"suite-{os_name}") \
            and rows_ok("suite", suite["results"]):
        rows = suite["results"]
        problems, summary = gate.evaluate_suite(rows, os_name, inventory)
        counts = dict(Counter(r["outcome"] for r in rows))
        counter("suite", "tests_run", suite["tests_run"])
        counters("suite", "counts", suite["counts"], counts)
        if obj("suite.inventory", suite["inventory"], summary):
            for key in ("inventory_version", "required", "required_present", "skipped", "approved_windows_only_skips"):
                counter("suite", f"inventory.{key}", suite["inventory"][key])
            counters("suite", "inventory.skipped_by_kind", suite["inventory"]["skipped_by_kind"],
                     summary["skipped_by_kind"])
            additions = suite["inventory"]["additions"]
            if not isinstance(additions, list) or not all(isinstance(v, str) for v in additions):
                fail("suite", "inventory.additions must be a list of test-ID strings")
        if problems:
            fail("suite", f"fails the gate policy on recheck: {problems[:3]}")
        if suite["inventory"] != summary or suite["counts"] != counts \
                or suite["tests_run"] != sum(r["kind"] == "test" for r in rows) or not _int(suite["tests_run"]):
            fail("suite", "summary/counts/tests_run contradict its raw rows")
        want_skips = (spec.get("suite") or {}).get(f"{os_name}_skips")
        if summary["skipped"] != want_skips or summary["required_present"] != inventory["required_count"]:
            fail("suite", f"skip membership/required coverage wrong ({summary['skipped']} skips, "
                          f"{summary['required_present']} required present)")
    fixtures = cons.get("fixtures", _ABSENT)
    fx = spec.get("fixtures") or {}
    if fixtures is not _ABSENT and gate_doc("fixtures", fixtures, schemas.get("fixtures", ()), "fixtures"):
        files = fixtures["files"]
        if not isinstance(files, dict) or sorted(files) != sorted(fx.get("paths", [])):
            fail("fixtures", f"paths {sorted(files) if isinstance(files, dict) else files!r} are not exactly "
                             f"{fx.get('paths')}")
        else:
            for path, entry in files.items():
                if not isinstance(entry, dict) or set(entry) != set(fx["file_fields"]):
                    fail("fixtures", f"{path} entry schema invalid; expected {fx['file_fields']}")
                elif not (is_sha256(entry["worktree_sha256"]) and is_sha256(entry["blob_sha256"])):
                    fail("fixtures", f"{path} digests are not SHA-256 hex: worktree_sha256/blob_sha256 "
                                     "must be 64-character lowercase hex strings")
                elif entry["worktree_sha256"] != entry["blob_sha256"]:
                    fail("fixtures", f"{path} worktree bytes differ from the committed blob")
                elif entry["text_attr"] != fx["text_attr"] or not _fixture_eol_ok(entry["eol"]):
                    fail("fixtures", f"{path} EOL/text attributes wrong: eol must be 'w/lf' or "
                                     "'i/lf w/lf attr/-text' tokens; text_attr must be 'unset'")
            source_entry = files.get(fx.get("fingerprint_path"))
            source = source_entry.get("worktree_sha256") if isinstance(source_entry, dict) else None
            fingerprint = fixtures["catalog_fingerprint"]
            if not isinstance(fingerprint, dict) or not all(is_sha256(v) for v in fingerprint.values()):
                fail("fixtures", "catalog_fingerprint values must be SHA-256 strings")
            if not is_sha256(fixtures["preview_source_revision"]):
                fail("fixtures", "preview_source_revision must be a SHA-256 string")
            if fixtures["catalog_fingerprint"] != {fx.get("fingerprint_source"): source}:
                fail("fixtures", "catalog source fingerprint differs from the source file digest")
            if not _int(fixtures["preview_status"]) or fixtures["preview_status"] != fx.get("preview_status") \
                    or fixtures["preview_source_revision"] != source:
                fail("fixtures", "preview status/source revision is not 200 at the fingerprinted source")
    http = cons.get("http", _ABSENT)
    hs = spec.get("http") or {}
    if http is not _ABSENT and gate_doc("http", http, schemas.get("http", ()), "http"):
        checks, kinds = http["checks"], {c["check"]: c["observed"] for c in hs.get("checks", [])}
        if not isinstance(checks, list) or not all(isinstance(c, dict) and set(c) == set(schemas.get("http_check", ()))
                                                   and isinstance(c["check"], str) and isinstance(c["ok"], bool)
                                                   for c in checks):
            fail("http", "checks are not a list of {check, ok, observed} objects")
        else:
            ids = Counter(c["check"] for c in checks)
            for cid, n in sorted(ids.items()):
                if n > 1:
                    fail("http", f"duplicate check {cid!r} ({n}x)")
            for cid in sorted(set(kinds) - set(ids)):
                fail("http", f"missing check {cid!r}")
            for cid in sorted(set(ids) - set(kinds)):
                fail("http", f"unknown/replaced check {cid!r}")
            for i, c in enumerate(checks):
                kind = kinds.get(c["check"])
                observed = c["observed"]
                domains = {"alias": {"alias": (_int, "an integer"), "canonical": (_int, "an integer"),
                                     "same_bytes": (lambda v: isinstance(v, bool), "a boolean")},
                           "empty_query": {k: (_int, "an integer") for k in ("plain", "marked")},
                           "unavailable": {"status": (_int, "an integer")}}
                if kind in domains and isinstance(observed, dict):
                    _fields(ev, f"{label}: constituent http.checks[{i}].observed", observed, domains[kind])
                    for field in set(domains[kind]) - set(observed):
                        fail("http", f"checks[{i}].observed.{field} missing")
                if c["check"] in kinds and not _http_observed_ok(kinds[c["check"]], c["ok"], c["observed"]):
                    fail("http", f"check {c['check']!r} observation {c['observed']!r} contradicts ok={c['ok']}")
            recomputed = {"PASS": sum(c["ok"] for c in checks), "FAIL": sum(not c["ok"] for c in checks)}
            counters("http", "counts", http["counts"], recomputed)
            if http["counts"] != recomputed:
                fail("http", f"counts {http['counts']!r} contradict the checks {recomputed}")
            if recomputed != hs.get("counts"):
                fail("http", f"is not {hs.get('counts')}")
    js = cons.get("js", _ABSENT)
    want_js = spec.get("js") or {}
    if js is not _ABSENT and obj("js", js, schemas.get("js", ())):
        numbers = ("tests", "pass", "fail", "skipped", "todo", "cancelled")
        for field in numbers:
            counter("js", field, js[field])
        if not all(is_count(js[k]) for k in numbers) or any(js[k] != v for k, v in want_js.items()) \
                or js["skipped"] or js["todo"] or js["cancelled"]:
            fail("js", f"is not {want_js.get('pass')}/{want_js.get('tests')} with no skip/todo/cancel")
        if js["head"] != sha or js["os"] != os_name or not (isinstance(js["github_run"], str) and js["github_run"].isdigit()):
            fail("js", "is not bound to this SHA/OS/run")
        if isinstance(js["github_run"], str):
            runs.add(js["github_run"])
    wo = cons.get("windows_only", _ABSENT)
    want_wo = spec.get("windows_only") or {}
    if os_name == "windows" and wo is not _ABSENT and gate_doc("windows_only", wo, schemas.get("windows_only", ()),
                                                               "windows-only") and rows_ok("windows_only", wo["results"]):
        rows = wo["results"]
        counter("windows_only", "tests_run", wo["tests_run"])
        counters("windows_only", "counts", wo["counts"], want_wo["counts"])
        counters("windows_only", "partition", wo["partition"], want_wo["partition"])
        leaf = [r for r in rows if r["kind"] == "test"]
        for i, row in enumerate(rows):
            if row["kind"] != "test":
                fail("windows_only", f"results[{i}].kind must be 'test'")
            if row["outcome"] != "PASS":
                fail("windows_only", f"results[{i}].outcome must be 'PASS'")
        passed = sorted(gate.normalize(r["id"]) for r in leaf if r["outcome"] == "PASS")
        recomputed = dict(Counter(r["outcome"] for r in leaf))
        partition = {name: sum(gate.normalize(r["id"]) in inventory["windows_only"][name] for r in leaf)
                     for name in want_wo["partition"]}
        if wo["partition"] != partition:
            fail("windows_only", "partition contradicts its leaf-test identities")
        if (wo["counts"] != recomputed or wo["counts"] != want_wo.get("counts")
                or wo["partition"] != want_wo.get("partition") or wo["tests_run"] != len(leaf)
                or len(rows) != len(passed) or passed != inventory["_windows_only"]):
            fail("windows_only", "is not 32/32 inventory PASS")
    if len(runners) > 1:
        ev.add("FAIL", f"{label}: constituents ran on different runners {sorted(map(str, runners))}")
    if len(runs) > 1:
        ev.add("FAIL", f"{label}: constituents disagree on the workflow run {sorted(map(str, runs))}")
    elif run_id is not None and runs and runs != {str(run_id)}:
        ev.add("FAIL", f"{label}: constituent run {sorted(runs)} differs from the envelope run {run_id}")


_ABSENT = object()


def _check_environment(ev, label, record, thresholds, sha) -> None:
    env = record.get("environment", _ABSENT)
    need = thresholds.get("runner_environment_required") or {}
    if env is _ABSENT:
        ev.add("INCOMPLETE", f"{label}: workload runner environment missing")
        return
    if not isinstance(env, dict):
        ev.add("FAIL", f"{label}: workload runner environment must be an object")
        return
    for key in need.get("strings", []):
        if key not in env:
            ev.add("INCOMPLETE", f"{label}: runner environment field {key} missing")
        elif not isinstance(env[key], str) or not env[key]:
            ev.add("FAIL", f"{label}: runner environment field {key} must be a non-empty string")
    for key in need.get("positive_integers", []):
        if key not in env:
            ev.add("INCOMPLETE", f"{label}: runner environment field {key} missing")
        elif not is_count(env[key], positive=True):
            ev.add("FAIL", f"{label}: runner environment field {key} must be a positive integer")
    runner_class = env.get("runner_class")
    approved = ((thresholds.get("runner_class") or {}).get(record["os"]) or {}).get("id")
    if isinstance(runner_class, str) and runner_class and runner_class != approved:
        ev.add("FAIL", f"{label}: runner class {env.get('runner_class')!r} differs from the approved class")
    if env.get("head") != sha:
        ev.add("FAIL", f"{label}: runner environment head differs from the source SHA")


def _check_result(ev, where, s, c, r, os_name, metrics, manifest, dataset_ids, *, complete=True) -> None:
    # Task A: evidence class, profiles, datasets/recipes
    if (complete or "evidence_class" in r) and r.get("evidence_class") != c["evidence_class"]:
        ev.add("FAIL", f"{where}: evidence class {r.get('evidence_class')!r} != required {c['evidence_class']!r}")
    profiles = r.get("profiles")
    if (complete or "profiles" in r) and (not _strings(profiles) or sorted(profiles) != sorted(c["profiles"])
                                           or len(set(profiles)) != len(profiles)):
        ev.add("FAIL", f"{where}: profiles {profiles!r} != required {c['profiles']}")
    if c.get("datasets") and (complete or "datasets" in r):
        ds = r.get("datasets")
        if not isinstance(ds, dict) or sorted(ds) != sorted(c["profiles"]):
            ev.add("FAIL", f"{where}: dataset identities missing or for the wrong profiles; expected datasets {c['profiles']}")
        else:
            for p, ident in ds.items():
                recipe = manifest["profiles"][p]["recipe_sha256"]
                if (not isinstance(ident, dict) or set(ident) != {"recipe_sha256", "dataset_sha256"}
                        or ident["recipe_sha256"] != recipe or not is_sha256(ident["dataset_sha256"])
                        or ident["dataset_sha256"] == recipe):
                    ev.add("FAIL", f"{where}: wrong recipe/dataset identity for profile {p}")
                else:
                    dataset_ids.setdefault((p, os_name), set()).add(ident["dataset_sha256"])
    elif r.get("datasets") is not None:
        ev.add("FAIL", f"{where}: dataset identities supplied for a subcase without datasets")
    # Task C: exact assertions, schedule
    want = c.get("assertions")
    got = r.get("assertions")
    if want and (complete or "assertions" in r):
        if not isinstance(got, dict):
            ev.add("FAIL", f"{where}: mandatory assertion evidence missing")
        else:
            for a in sorted(set(want) - set(got)):
                ev.add("FAIL", f"{where}: missing mandatory assertion {a}")
            for a in sorted(set(got) - set(want)):
                ev.add("FAIL", f"{where}: unknown assertion {a}")
            for a in sorted(set(want) & set(got)):
                if got[a] != "PASS":
                    ev.add("FAIL", f"{where}: assertion {a} is {got[a]!r}")
    elif got is not None:
        ev.add("FAIL", f"{where}: assertions supplied for a subcase without an assertion list")
    if c.get("schedule") and (complete or "schedule" in r):
        _check_schedule(ev, where, c["schedule"], r.get("schedule"))
    elif r.get("schedule") is not None:
        ev.add("FAIL", f"{where}: schedule supplied for a subcase without a schedule")
    # Task D: privacy
    if c.get("privacy") and (complete or "privacy" in r):
        _check_privacy(ev, where, c["privacy"], r.get("privacy"))
    elif r.get("privacy") is not None:
        ev.add("FAIL", f"{where}: privacy census supplied for a subcase without one")
    # Task E: numeric evidence
    _check_measurements(ev, where, c, r, os_name, metrics, complete=complete)


def _check_schedule(ev, where, spec, got) -> None:
    if not isinstance(got, dict):
        ev.add("FAIL", f"{where}: schedule evidence missing")
        return
    for key in ("records", "worker_exceptions", "per_worker", "switch_after", "switch_sequence", "revisions",
                "revisions_seen", "statuses", "open_pins_end"):
        if key not in got:
            ev.add("FAIL", f"{where}: schedule.{key} missing")
    _fields(ev, f"{where}.schedule", got, {
        **{k: (is_count, "a nonnegative integer") for k in ("records", "worker_exceptions", "open_pins_end")},
        **{k: (lambda v: isinstance(v, list) and all(is_count(i) for i in v), "an array of integers")
           for k in ("per_worker", "switch_after")},
        **{k: (_strings, "an array of strings") for k in ("switch_sequence", "revisions_seen")},
        **{k: (lambda v: isinstance(v, dict), "an object") for k in ("revisions", "statuses")},
    })
    revisions = got.get("revisions")
    if isinstance(revisions, dict):
        for generation in set(spec["generations"]) - set(revisions):
            ev.add("FAIL", f"{where}.schedule.revisions.{generation} missing")
        for generation, revision in revisions.items():
            if not is_sha256(revision):
                ev.add("FAIL", f"{where}.schedule.revisions.{generation} must be a SHA-256 string")
    statuses = got.get("statuses")
    per_worker = got.get("per_worker")
    problems = []
    if got.get("records") != spec["records"] or not is_count(got.get("records")):
        problems.append(f"{got.get('records')!r} of {spec['records']} records")
    if not is_count(got.get("worker_exceptions")) or got.get("worker_exceptions") != 0:
        problems.append(f"worker exceptions {got.get('worker_exceptions')!r}")
    if not (isinstance(per_worker, list) and len(per_worker) == spec["workers"]
            and all(v == spec["per_worker"] and is_count(v) for v in per_worker)):
        problems.append("per-worker record counts differ from the schedule")
    if not (isinstance(got.get("switch_after"), list) and all(is_count(v) for v in got["switch_after"])):
        problems.append("switch_after must be an array of nonnegative integers")
    if got.get("switch_after") != spec["switch_after"] or got.get("switch_sequence") != spec["switch_sequence"]:
        problems.append("switch schedule differs from the approved schedule (switch_after/switch_sequence)")
    if not (isinstance(revisions, dict) and sorted(revisions) == sorted(spec["generations"])
            and all(is_sha256(v) for v in revisions.values())
            and len(set(revisions.values())) == len(revisions)):
        problems.append("generation/revision set is not the approved distinct set (revisions)")
    elif not (_strings(got.get("revisions_seen")) and got["revisions_seen"]
              and set(got["revisions_seen"]) <= set(revisions.values())):
        problems.append("records observed a revision outside the approved set (revisions_seen)")
    if not (isinstance(statuses, dict) and set(statuses) <= {str(s) for s in spec["allowed_statuses"]}
            and all(is_count(v) for v in statuses.values()) and sum(statuses.values()) == spec["records"]):
        problems.append(f"status census {statuses!r} is not {spec['records']} records of {spec['allowed_statuses']}")
    if not is_count(got.get("open_pins_end")) or got.get("open_pins_end") != 0:
        problems.append(f"{got.get('open_pins_end')!r} pins not released")
    for p in problems:
        ev.add("FAIL", f"{where}: schedule {p}")


def _check_privacy(ev, where, spec, got) -> None:
    if not isinstance(got, dict):
        ev.add("FAIL", f"{where}: privacy census missing")
        return
    surfaces = got.get("surfaces") if isinstance(got.get("surfaces"), dict) else {}
    for name in spec["surfaces"]:
        cov = surfaces.get(name)
        if not isinstance(cov, dict) or set(cov) != {"items", "bytes"} \
                or not is_count(cov.get("items"), positive=True) or not is_count(cov.get("bytes"), positive=True):
            ev.add("FAIL", f"{where}: privacy surface {name} missing or with zero coverage (items/bytes)")
    for name in sorted(set(surfaces) - set(spec["surfaces"])):
        ev.add("FAIL", f"{where}: unexpected privacy surface {name} (not a mandatory surface)")
    for key in sorted(set(got) - PRIVACY_RESULT_KEYS):
        ev.add("FAIL", f"{where}: unknown privacy census key {key}")
    stored = got.get("stored") if isinstance(got.get("stored"), dict) else {}
    for field in spec["stored_fields"]:
        if not is_count(stored.get(field), positive=True):
            ev.add("FAIL", f"{where}: stored hidden-field census has no canaries for {field}")
    for field in sorted(set(stored) - set(spec["stored_fields"])):
        ev.add("FAIL", f"{where}: unexpected stored census field {field}")
    for kind, classes in (("input", spec["input_identities"]), ("runtime", spec["runtime_identities"])):
        got_ids = got.get(f"{kind}_identities")
        if not isinstance(got_ids, dict):
            ev.add("FAIL", f"{where}: {kind} identity census missing")
            continue
        for name in classes:
            if not is_count(got_ids.get(name), positive=True):
                ev.add("FAIL", f"{where}: {kind} identity {name} not registered/covered")
        for name in sorted(set(got_ids) - set(classes)):
            ev.add("FAIL", f"{where}: unexpected {kind} identity class {name} (cannot substitute for a required class)")
    control = spec.get("public_control")
    found = got.get("public_control")
    if control is not None:
        if not (isinstance(found, dict) and found.get("field") == control["field"]
                and found.get("token") == control["token"] and is_count(found.get("found"), positive=True)):
            ev.add("FAIL", f"{where}: designated public control {control['field']} not observed (field/token/found)")
    elif found is not None:
        ev.add("FAIL", f"{where}: public control supplied where none is designated")
    if got.get("self_control") != "PASS":
        ev.add("FAIL", f"{where}: scanner self-control did not PASS")
    hits = got.get("hits")
    if not is_count(hits) or hits != 0:
        ev.add("FAIL", f"{where}: hidden canary disclosed ({hits!r} hits)")


def _check_measurements(ev, where, c, r, os_name, metrics, *, complete=True) -> None:
    spec = c.get("samples")
    if spec:
        metric = metrics[c["metric"]]
        samples = r.get("samples")
        stop = metric["stop"]["value"]
        # Stage A: independent checks of every present field (no completeness short-circuit).
        valid_samples = isinstance(samples, list) and all(is_number(v) for v in samples)
        if (complete or "samples" in r) and not valid_samples:
            ev.add("FAIL", f"{where}: samples contain negative, non-finite, boolean or non-numeric values")
        if "warmup" in r and not is_count(r["warmup"]):
            ev.add("FAIL", f"{where}: warmup must be a nonnegative integer")
        if (complete or "unit" in r) and r.get("unit") != metric["unit"]:
            ev.add("FAIL", f"{where}: unit {r.get('unit')!r} != {metric['unit']}")
        # Stage B: any typed sample can establish STOP, without inventing absent samples.
        observed = [v for v in samples if is_number(v)] if isinstance(samples, list) else []
        if observed and max(observed) > stop:
            ev.add("FAIL", f"{where}: sample {max(observed)} exceeds hard STOP {stop} {metric['unit']}")
        # Ordinary statistic/limit checks retain the approved timed AND warmup counts.
        # Hard STOP above is independently provable even when those counts are incomplete.
        if (valid_samples and len(samples) == spec["timed"] and samples
                and is_count(r.get("warmup")) and r["warmup"] == spec["warmup"]
                and r.get("unit") == metric["unit"]):
            value = statistic(samples, spec["statistic"])
            if value > metric["limit"][os_name]:
                ev.add("FAIL", f"{where}: {c['metric']} {spec['statistic']} {value} > {metric['limit'][os_name]}")
        # Stage C: only well-typed incomplete counts are NOT_COMPLETE.
        if valid_samples and len(samples) != spec["timed"]:
            ev.add("INCOMPLETE", f"{where}: incomplete sample count ({len(samples)} of {spec['timed']})")
        if ("warmup" not in r or is_count(r["warmup"])) and r.get("warmup") != spec["warmup"]:
            ev.add("INCOMPLETE", f"{where}: warm-up count {r.get('warmup')!r} != {spec['warmup']}")
    elif any(r.get(k) is not None for k in ("samples", "warmup", "unit")):
        ev.add("FAIL", f"{where}: samples supplied for a subcase without sampling")
    want = c.get("values") or []
    values = r.get("values", _ABSENT)
    if (want and complete) or values is not _ABSENT and (want or values is not None):
        if values is _ABSENT:
            ev.add("INCOMPLETE", f"{where}: missing measured values {want}")
            values = {}
        elif not isinstance(values, dict):
            ev.add("FAIL", f"{where}: values must be an object")
            values = {}
        for name in sorted(set(values) - set(want)):
            ev.add("FAIL", f"{where}: unknown numeric key {name}")
        for name in want:
            metric = metrics[name]
            entry = values.get(name, _ABSENT)
            integer = metric["value_type"] == "integer"
            if entry is _ABSENT:
                ev.add("INCOMPLETE", f"{where}: missing measured value for {name}")
            elif not isinstance(entry, dict):
                ev.add("FAIL", f"{where}: values.{name} must be an object")
            else:
                if set(entry) != {"value", "unit"}:
                    ev.add("FAIL", f"{where}: {name} has unknown keys {sorted(set(entry) - {'value', 'unit'})}; "
                                   f"missing keys {sorted({'value', 'unit'} - set(entry))}")
                typed = "value" in entry and is_number(entry["value"], integer=integer)
                if "value" in entry and not typed:
                    ev.add("FAIL", f"{where}: {name} value {entry['value']!r} is negative, non-finite, boolean, "
                                   f"non-numeric{' or fractional' if integer else ''}")
                if "unit" in entry and entry["unit"] != metric["unit"]:
                    ev.add("FAIL", f"{where}: {name} unit {entry['unit']!r} != {metric['unit']}")
                if typed and entry["value"] > metric["stop"]["value"]:
                    ev.add("FAIL", f"{where}: {name} {entry['value']} exceeds hard STOP {metric['stop']['value']}")
                elif typed and entry.get("unit") == metric["unit"] and entry["value"] > metric["limit"][os_name]:
                    ev.add("FAIL", f"{where}: {name} {entry['value']} > {metric['limit'][os_name]}")
    size = r.get("max_json_body_bytes")
    if c.get("json_bound") and (complete or "max_json_body_bytes" in r):
        bound = metrics["T9"]["limit"][os_name]
        if "max_json_body_bytes" not in r:
            ev.add("INCOMPLETE", f"{where}: missing max JSON body size (T9)")
        elif not is_count(size, positive=True):
            ev.add("FAIL", f"{where}: max JSON body size {size!r} is not a positive integer")
        elif size > bound:
            ev.add("FAIL", f"{where}: JSON body {size} B exceeds product bound {bound} B")
    elif size is not None:
        ev.add("FAIL", f"{where}: JSON body size supplied for a subcase without T9")
    walk_spec = c.get("walk")
    walk = r.get("walk")
    if walk_spec and (complete or "walk" in r):
        want_walk = {"pages": walk_spec["pages"], "ids": walk_spec["ids"], "unique_ids": walk_spec["ids"],
                     "ordered": True, "terminal": True, "revision_stable": True}
        domains = {k: (is_count, "a nonnegative integer") for k in ("pages", "ids", "unique_ids")}
        domains.update({k: (lambda v: isinstance(v, bool), "a boolean")
                        for k in ("ordered", "terminal", "revision_stable")})
        if isinstance(walk, dict):
            for key in set(want_walk) - set(walk):
                ev.add("FAIL", f"{where}.walk.{key} missing")
        typed = isinstance(walk, dict) and _fields(ev, f"{where}.walk", walk, domains)
        if not typed or walk != want_walk:
            ev.add("FAIL", f"{where}: partial or inconsistent catalog walk {walk}")
    elif walk is not None:
        ev.add("FAIL", f"{where}: walk supplied for a subcase without a walk")


# ------------------------------------------------------------------------------------------------ CLI
def _write(out: Path, payload: dict) -> None:
    # Serialize BEFORE opening anything. ASCII escapes preserve Unicode on JSON round-trip,
    # and also safely represent a surrogate originating in an exception/path diagnostic.
    raw = (json.dumps(payload, indent=1, ensure_ascii=True, allow_nan=False) + "\n").encode("utf-8")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=out.parent, prefix=".c4-verdict-", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, out)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _emit(message, stream=None) -> None:
    stream = sys.stdout if stream is None else stream
    # Windows redirected stdout can be cp1252/cp1251. Escape only unrepresentable
    # characters for display; the JSON verdict retains every valid character.
    encoding = stream.encoding or "utf-8"
    safe = message.encode(encoding, errors="backslashreplace").decode(encoding)
    print(safe, file=stream)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="ToolVault C.4 aggregate acceptance validator (manifest v3)")
    parser.add_argument("records", nargs="*", type=Path, help="loose producer payloads (never authenticated)")
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--thresholds", type=Path, default=DEFAULT_THRESHOLDS)
    parser.add_argument("--inventory", type=Path, default=DEFAULT_INVENTORY)
    parser.add_argument("--envelope", type=Path, help="collector-owned provenance envelope v1")
    parser.add_argument("--archive", type=Path, action="append", default=[], help="downloaded artifact ZIP")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        manifest = strict_load(args.manifest)
        thresholds = strict_load(args.thresholds)
        records = [strict_load(path) for path in args.records]
        envelope = strict_load(args.envelope) if args.envelope else None
        if args.envelope and not isinstance(envelope, dict):
            raise MalformedInput(f"{args.envelope.name}: envelope must be a JSON object")
        archives = [(Path(p).name, Path(p).read_bytes()) for p in args.archive]
        if not isinstance(manifest, dict) or not isinstance(thresholds, dict):
            raise MalformedInput("contract is not a JSON object")
        result = evaluate(manifest, thresholds, records, args.expected_sha, envelope=envelope, archives=archives,
                          inventory_path=args.inventory)
    except Exception as exc:                                     # noqa: BLE001 - fail closed with a fresh result
        result = {"verdict": "FAIL", "exit_code": 1,
                  "problems": [f"FAIL: malformed input: {type(exc).__name__}: {exc}"],
                  "expected_sha": args.expected_sha, "records": len(args.records) + len(args.archive)}
    try:
        _write(args.out, result)
    except OSError as exc:
        _emit(f"TOOLVAULT C.4 OUTPUT I/O FAILURE: JSON verdict was not written: {type(exc).__name__}: {exc}",
              sys.stderr)
        return 1
    _emit(f"TOOLVAULT C.4 ACCEPTANCE: {result['verdict']} ({len(result['problems'])} problems, "
          f"{result['records']} records)")
    for problem in result["problems"][:50]:
        _emit("   " + problem)
    return result["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
