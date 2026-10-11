"""ToolVault C.4 aggregate acceptance validator (C.4-I0.1, contract v2).

Reads the reviewed mandatory manifest v2, the approved threshold contract v2, the C.4 evidence records (one per
suite x OS) and an artifact attestation, and decides one verdict (design §7, C.4-D0.1b; hardening C.4-I0.1):

  ACCEPT        exit 0  every check passed and every record is bound to an externally authenticated artifact
  CONTROL_PASS  exit 3  every check passed, but the attestation is synthetic: proves validator logic only and is
                        never a C.4 acceptance
  FAIL / BLOCKED / NOT_COMPLETE  exit 1

The validator fails closed. Every raw result is validated before any OS/suite filtering; each mandatory subcase must
appear exactly once with its declared evidence class, profiles, dataset/recipe identities, exact assertion set,
schedule, privacy census and numeric evidence. Fast records must carry their complete constituent gate records
(suite + inventory v4, fixtures, HTTP 24/24, JavaScript 46/46, Windows-only 32/32 on Windows), which are re-checked
here rather than trusted. Input is decoded strictly (no duplicate keys, no NaN/Infinity). A fresh structured result
is always written to --out, also when the input is malformed; a stale ACCEPT can never survive.

Usage: python tools/ci/toolvault_c4_acceptance.py --expected-sha SHA --out FILE [--attestation FILE] RECORD.json ...
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_MANIFEST = HERE / "toolvault_c4_manifest.v2.json"
DEFAULT_THRESHOLDS = HERE / "toolvault_c4_thresholds.v2.json"
DEFAULT_INVENTORY = HERE / "toolvault_required_tests.v4.json"
# Approved contract identities (canonical JSON SHA-256). A different file is not the reviewed contract.
CONTRACT_PINS = {
    "manifest": (2, "4387f66118b4f4edc31b707f4abb47ec286c515d30bd2a7da190297eb756e85e"),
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
               "thresholds_version", "thresholds_sha256", "provenance", "process", "results", "constituents",
               "environment"}
PROVENANCE_TYPES = {"repository": str, "workflow": str, "run_id": int, "run_attempt": int, "job_id": int,
                    "artifact_id": int, "artifact_name": str, "artifact_digest": str}
PERMITTED_RUN_ATTEMPTS = (1,)
SCENARIO_ID = re.compile(r"^[A-Z]{1,2}-\d{2}[a-zA-Z]?$")
TOKEN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,63}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
SHA40 = re.compile(r"^[0-9a-f]{40}$")
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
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
    return json.loads(raw, object_pairs_hook=_pairs, parse_constant=_constant, parse_float=_float)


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


def is_number(value, *, integer=False) -> bool:
    """Finite, non-negative, not a boolean; integers only where required (fractional bytes/counts rejected)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if isinstance(value, float) and (not math.isfinite(value) or integer):
        return False
    return value >= 0


def is_count(value, *, positive=False) -> bool:
    return is_number(value, integer=True) and (value > 0 or not positive)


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
    """Full manifest/threshold schema validation (C4-I0-A1-08). Any defect is FAIL."""
    def bad(message):
        ev.add("FAIL", f"contract: {message}")

    if pinned:
        for name, doc in (("manifest", manifest), ("thresholds", thresholds)):
            version, digest = CONTRACT_PINS[name]
            if doc.get("version") != version or canonical_sha256(doc) != digest:
                bad(f"{name} is not the approved contract identity (v{version}, sha256 {digest[:12]}...)")
    if manifest.get("manifest") != "toolvault-c4-acceptance" or manifest.get("version") != 2:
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
        surfaces, hidden = privacy.get("surfaces"), privacy.get("hidden_fields")
        control = privacy.get("public_control")
        if (not surfaces or len(set(surfaces)) != len(surfaces) or not hidden or len(set(hidden)) != len(hidden)
                or not isinstance(privacy.get("dynamic_sentinels"), list)
                or (control is not None and not (control.get("field") and control.get("token")))):
            bad(f"{where}: invalid privacy specification")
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
def evaluate(manifest: dict, thresholds: dict, records: list[dict], expected_sha: str, *,
             attestation: dict | None = None, record_digests: list[str] | None = None,
             inventory_path: Path = DEFAULT_INVENTORY, pinned: bool = True) -> dict:
    ev = Evaluation()
    check_contracts(manifest, thresholds, ev, pinned=pinned)
    manifest_sha, thresholds_sha = canonical_sha256(manifest), canonical_sha256(thresholds)
    if not isinstance(expected_sha, str) or not SHA40.match(expected_sha):
        ev.add("FAIL", f"expected SHA {expected_sha!r} is not a 40-hex commit")
    if record_digests is None:
        record_digests = [hashlib.sha256(json.dumps(r).encode()).hexdigest() for r in records]
    owner = {}
    for s in manifest.get("scenarios") or []:
        for c in s.get("subcases") or []:
            owner[(s.get("id"), c.get("id"))] = (s, c)
    gate = _load_gate()
    try:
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
        label = f"record #{n} ({record.get('suite') if isinstance(record, dict) else '?'}/" \
                f"{record.get('os') if isinstance(record, dict) else '?'})"
        if not isinstance(record, dict) or record.get("record") != "toolvault-c4-evidence" or record.get("version") != 2:
            ev.add("FAIL", f"{label}: not a C.4 evidence record v2")
            continue
        unknown = sorted(set(record) - RECORD_KEYS)
        if unknown:
            ev.add("FAIL", f"{label}: unknown record keys {unknown}")
        suite, os_name = record.get("suite"), record.get("os")
        if suite not in SUITES or os_name not in (manifest.get("os") or []):
            ev.add("FAIL", f"{label}: unknown suite or OS")
            continue
        if record.get("source_sha") != expected_sha:
            ev.add("FAIL", f"{label}: wrong source SHA {record.get('source_sha')!r}, expected {expected_sha}")
        if record.get("manifest_sha256") != manifest_sha or record.get("manifest_version") != manifest.get("version"):
            ev.add("FAIL", f"{label}: manifest version/hash mismatch")
        if record.get("thresholds_sha256") != thresholds_sha or record.get("thresholds_version") != thresholds.get("version"):
            ev.add("FAIL", f"{label}: threshold contract version/hash mismatch")
        _check_provenance(ev, label, record.get("provenance"))
        proc = record.get("process") or {}
        results = record.get("results")
        if not isinstance(results, list) or not results:
            ev.add("INCOMPLETE", f"{label}: empty report")
            results = []
        if proc.get("exit_code") != 0 or isinstance(proc.get("exit_code"), bool):
            ev.add("FAIL", f"{label}: process exit code {proc.get('exit_code')!r}")
        elif not is_count(proc.get("assertion_failures")) or proc.get("assertion_failures") \
                or any(isinstance(r, dict) and r.get("outcome") in ("FAIL", "ERROR") for r in results):
            ev.add("FAIL", f"{label}: failed assertions hidden behind process exit 0")
        if suite == "fast" and inventory is not None:
            _check_constituents(ev, label, record, manifest, inventory, gate, expected_sha)
        elif record.get("constituents") is not None:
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
    _check_record_set(ev, records, slots)
    synthetic = _check_attestation(ev, attestation, records, record_digests, slots, expected_sha)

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
                    continue
                _check_result(ev, where, s, c, r, os_name, metrics, manifest, dataset_ids)
    for (profile, os_name), ids in dataset_ids.items():
        if len(ids) > 1:
            ev.add("FAIL", f"profile {profile} has inconsistent dataset identities on {os_name}")
    verdict = ev.verdict(synthetic)
    return {"verdict": verdict, "exit_code": EXIT.get(verdict, 1),
            "problems": [f"{s}: {m}" for s, m in ev.problems],
            "manifest_sha256": manifest_sha, "thresholds_sha256": thresholds_sha, "expected_sha": expected_sha,
            "records": len(records), "attestation": ("synthetic" if synthetic else
                                                     "external" if attestation else "absent"),
            "note": ("synthetic attestation: validator-logic control only, not a C.4 acceptance"
                     if verdict == "CONTROL_PASS" else "")}


def _check_provenance(ev, label, prov) -> None:
    if not isinstance(prov, dict):
        ev.add("INCOMPLETE", f"{label}: artifact provenance missing")
        return
    for key, kind in PROVENANCE_TYPES.items():
        value = prov.get(key)
        if value in (None, ""):
            ev.add("INCOMPLETE", f"{label}: artifact provenance missing {key}")
        elif not isinstance(value, kind) or isinstance(value, bool) or (kind is int and value <= 0):
            ev.add("FAIL", f"{label}: artifact provenance {key} has an invalid type/value")
    if isinstance(prov.get("artifact_digest"), str) and not DIGEST.match(prov["artifact_digest"]):
        ev.add("FAIL", f"{label}: artifact digest is not sha256:<64 hex>")
    extra = sorted(set(prov) - set(PROVENANCE_TYPES))
    if extra:
        ev.add("FAIL", f"{label}: unknown provenance keys {extra}")
    attempt = prov.get("run_attempt")
    if isinstance(attempt, int) and not isinstance(attempt, bool) and attempt > 0 and attempt not in PERMITTED_RUN_ATTEMPTS:
        ev.add("FAIL", f"{label}: run attempt {attempt} is not a permitted acceptance attempt "
                       f"{list(PERMITTED_RUN_ATTEMPTS)} (a rerun cannot replace a failed attempt)")


def _check_record_set(ev, records, slots) -> None:
    """Records of one suite share one workflow run; every job and artifact is distinct."""
    for suite in MANDATORY_SUITES:
        runs = {(records[n].get("provenance") or {}).get("run_id") for o in ("linux", "windows")
                for n in slots.get((suite, o), [])}
        if len(runs) > 1:
            ev.add("FAIL", f"{suite} records come from different workflow runs {sorted(map(str, runs))}")
    for field in ("job_id", "artifact_id"):
        values = [(r.get("provenance") or {}).get(field) for r in records if isinstance(r, dict)]
        values = [v for v in values if v is not None]
        if len(values) != len(set(map(str, values))):
            ev.add("FAIL", f"records share a provenance {field}")


def _check_attestation(ev, attestation, records, digests, slots, expected_sha) -> bool:
    """Bind every record to an externally downloaded and hashed artifact (C4-I0-A1-02 / Task B)."""
    if attestation is None:
        ev.add("INCOMPLETE", "artifacts not externally authenticated: no attestation supplied")
        return False
    if attestation.get("attestation") != "toolvault-c4-artifact-attestation" or attestation.get("version") != 1:
        ev.add("FAIL", "attestation is not toolvault-c4-artifact-attestation v1")
        return False
    synthetic = attestation.get("synthetic")
    if not isinstance(synthetic, bool):
        ev.add("FAIL", "attestation must declare synthetic true/false")
        return False
    if attestation.get("source_sha") != expected_sha:
        ev.add("FAIL", "attestation source SHA differs from the expected SHA")
    if not synthetic and attestation.get("method") != "github-api-download-sha256":
        ev.add("FAIL", "non-synthetic attestation must use method github-api-download-sha256")
    artifacts = attestation.get("artifacts")
    if not isinstance(artifacts, list):
        ev.add("FAIL", "attestation has no artifact list")
        return synthetic
    used = set()
    for n, record in enumerate(records):
        if not isinstance(record, dict) or not isinstance(record.get("provenance"), dict):
            continue
        prov = record["provenance"]
        match = [i for i, a in enumerate(artifacts) if isinstance(a, dict)
                 and all(a.get(k) == prov.get(k) for k in PROVENANCE_TYPES)]
        label = f"record #{n} ({record.get('suite')}/{record.get('os')})"
        if len(match) != 1:
            ev.add("FAIL", f"{label}: provenance does not match exactly one attested artifact")
            continue
        art = artifacts[match[0]]
        if match[0] in used:
            ev.add("FAIL", f"{label}: attested artifact reused by several records")
        used.add(match[0])
        if art.get("job_conclusion") != "success":
            ev.add("FAIL", f"{label}: attested job conclusion {art.get('job_conclusion')!r} is not success")
        if digests[n] not in (art.get("files") or {}).values():
            ev.add("FAIL", f"{label}: record bytes are not a file of the attested artifact")
        if art.get("repository") != attestation.get("repository"):
            ev.add("FAIL", f"{label}: attested artifact repository mismatch")
    return synthetic


def _gate_env_ok(env, os_name, sha, run_id) -> bool:
    prefix = "Linux" if os_name == "linux" else "Windows"
    return (isinstance(env, dict) and env.get("head") == sha and str(env.get("platform", "")).startswith(prefix)
            and env.get("github_run") == str(run_id) and bool(env.get("runner")))


def _check_constituents(ev, label, record, manifest, inventory, gate, sha) -> None:
    """A-15 PASS alone never establishes compatibility (C4-I0-A1-02): re-check every constituent gate record."""
    os_name = record["os"]
    spec = manifest.get("fast_constituents") or {}
    cons = record.get("constituents")
    if not isinstance(cons, dict):
        ev.add("INCOMPLETE", f"{label}: fast constituent evidence missing")
        return
    want = {"suite", "fixtures", "http", "js"} | ({"windows_only"} if os_name == "windows" else set())
    for name in sorted(want - set(cons)):
        ev.add("INCOMPLETE", f"{label}: constituent {name} missing")
    for name in sorted(set(cons) - want):
        ev.add("FAIL", f"{label}: inapplicable constituent {name} on {os_name}")
    run_id = (record.get("provenance") or {}).get("run_id")
    runners = set()

    def env_ok(name, doc):
        env = doc.get("environment") if isinstance(doc, dict) else None
        if not _gate_env_ok(env, os_name, sha, run_id):
            ev.add("FAIL", f"{label}: constituent {name} environment contradicts SHA/OS/run")
        else:
            runners.add(env["runner"])

    suite = cons.get("suite")
    if isinstance(suite, dict):
        env_ok("suite", suite)
        rows = suite.get("results")
        if not isinstance(rows, list) or not all(isinstance(r, dict) and {"id", "kind", "outcome", "detail"} <= set(r)
                                                  for r in rows):
            ev.add("FAIL", f"{label}: suite constituent has no raw result rows")
        else:
            problems, summary = gate.evaluate_suite(rows, os_name, inventory)
            counts = dict(Counter(r["outcome"] for r in rows))
            if problems:
                ev.add("FAIL", f"{label}: suite constituent fails the gate policy on recheck: {problems[:3]}")
            if suite.get("gate") != f"suite-{os_name}" or suite.get("verdict") != "PASS" or suite.get("problems"):
                ev.add("FAIL", f"{label}: suite constituent verdict is not PASS for suite-{os_name}")
            if suite.get("inventory") != summary or suite.get("counts") != counts:
                ev.add("FAIL", f"{label}: suite constituent summary/counts contradict its raw rows")
            want_skips = (spec.get("suite") or {}).get(f"{os_name}_skips")
            if summary["skipped"] != want_skips or summary["required_present"] != inventory["required_count"]:
                ev.add("FAIL", f"{label}: suite skip membership/required coverage wrong "
                               f"({summary['skipped']} skips, {summary['required_present']} required present)")
    fixtures = cons.get("fixtures")
    if isinstance(fixtures, dict):
        env_ok("fixtures", fixtures)
        files = fixtures.get("files") or {}
        if (fixtures.get("gate") != "fixtures" or fixtures.get("verdict") != "PASS" or fixtures.get("problems")
                or fixtures.get("preview_status") != 200 or len(files) != 2
                or not all(f.get("worktree_sha256") == f.get("blob_sha256") and f.get("blob_sha256") for f in files.values())):
            ev.add("FAIL", f"{label}: fixtures constituent is not a complete PASS")
    http = cons.get("http")
    if isinstance(http, dict):
        env_ok("http", http)
        checks = http.get("checks")
        want_counts = (spec.get("http") or {}).get("counts")
        if (http.get("gate") != "http" or http.get("verdict") != "PASS" or http.get("problems")
                or http.get("counts") != want_counts or not isinstance(checks, list)
                or len(checks) != sum(want_counts.values()) or not all(c.get("ok") is True for c in checks)):
            ev.add("FAIL", f"{label}: HTTP constituent is not {want_counts}")
    js = cons.get("js")
    if isinstance(js, dict):
        want_js = spec.get("js") or {}
        if (any(js.get(k) != v for k, v in want_js.items()) or js.get("skipped") != 0 or js.get("todo") != 0
                or js.get("cancelled") != 0 or js.get("head") != sha or js.get("os") != os_name
                or js.get("github_run") != str(run_id)):
            ev.add("FAIL", f"{label}: JavaScript constituent is not {want_js.get('pass')}/{want_js.get('tests')} "
                           "at this SHA/OS/run")
    wo = cons.get("windows_only")
    if os_name == "windows" and isinstance(wo, dict):
        env_ok("windows_only", wo)
        rows = wo.get("results") or []
        passed = sorted(gate.normalize(r.get("id", "")) for r in rows if r.get("outcome") == "PASS")
        want_wo = spec.get("windows_only") or {}
        if (wo.get("gate") != "windows-only" or wo.get("verdict") != "PASS" or wo.get("problems")
                or wo.get("counts") != want_wo.get("counts") or wo.get("partition") != want_wo.get("partition")
                or len(rows) != len(passed) or passed != inventory["_windows_only"]):
            ev.add("FAIL", f"{label}: Windows-only constituent is not 32/32 inventory PASS")
    if len(runners) > 1:
        ev.add("FAIL", f"{label}: constituents ran on different runners {sorted(runners)}")


def _check_environment(ev, label, record, thresholds, sha) -> None:
    env = record.get("environment")
    need = thresholds.get("runner_environment_required") or {}
    if not isinstance(env, dict):
        ev.add("INCOMPLETE", f"{label}: workload runner environment missing")
        return
    for key in need.get("strings", []):
        if not isinstance(env.get(key), str) or not env[key]:
            ev.add("INCOMPLETE", f"{label}: runner environment field {key} missing")
    for key in need.get("positive_integers", []):
        if not is_count(env.get(key), positive=True):
            ev.add("INCOMPLETE", f"{label}: runner environment field {key} missing or not a positive integer")
    if env.get("runner_class") and env.get("runner_class") != ((thresholds.get("runner_class") or {}).get(record["os"]) or {}).get("id"):
        ev.add("FAIL", f"{label}: runner class {env.get('runner_class')!r} differs from the approved class")
    if env.get("head") != sha:
        ev.add("FAIL", f"{label}: runner environment head differs from the source SHA")


def _check_result(ev, where, s, c, r, os_name, metrics, manifest, dataset_ids) -> None:
    # Task A: evidence class, profiles, datasets/recipes
    if r.get("evidence_class") != c["evidence_class"]:
        ev.add("FAIL", f"{where}: evidence class {r.get('evidence_class')!r} != required {c['evidence_class']!r}")
    profiles = r.get("profiles")
    if not isinstance(profiles, list) or sorted(profiles) != sorted(c["profiles"]) or len(set(profiles)) != len(profiles):
        ev.add("FAIL", f"{where}: profiles {profiles!r} != required {c['profiles']}")
    if c.get("datasets"):
        ds = r.get("datasets")
        if not isinstance(ds, dict) or sorted(ds) != sorted(c["profiles"]):
            ev.add("FAIL", f"{where}: dataset identities missing or for the wrong profiles")
        else:
            for p, ident in ds.items():
                recipe = manifest["profiles"][p]["recipe_sha256"]
                if (not isinstance(ident, dict) or set(ident) != {"recipe_sha256", "dataset_sha256"}
                        or ident["recipe_sha256"] != recipe or not HEX64.match(str(ident["dataset_sha256"]))
                        or ident["dataset_sha256"] == recipe):
                    ev.add("FAIL", f"{where}: wrong recipe/dataset identity for profile {p}")
                else:
                    dataset_ids.setdefault((p, os_name), set()).add(ident["dataset_sha256"])
    elif r.get("datasets") is not None:
        ev.add("FAIL", f"{where}: dataset identities supplied for a subcase without datasets")
    # Task C: exact assertions, schedule
    want = c.get("assertions")
    got = r.get("assertions")
    if want:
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
    if c.get("schedule"):
        _check_schedule(ev, where, c["schedule"], r.get("schedule"))
    elif r.get("schedule") is not None:
        ev.add("FAIL", f"{where}: schedule supplied for a subcase without a schedule")
    # Task D: privacy
    if c.get("privacy"):
        _check_privacy(ev, where, c["privacy"], r.get("privacy"))
    elif r.get("privacy") is not None:
        ev.add("FAIL", f"{where}: privacy census supplied for a subcase without one")
    # Task E: numeric evidence
    _check_measurements(ev, where, c, r, os_name, metrics)


def _check_schedule(ev, where, spec, got) -> None:
    if not isinstance(got, dict):
        ev.add("FAIL", f"{where}: schedule evidence missing")
        return
    revisions = got.get("revisions")
    statuses = got.get("statuses")
    per_worker = got.get("per_worker")
    problems = []
    if got.get("records") != spec["records"] or not is_count(got.get("records")):
        problems.append(f"{got.get('records')!r} of {spec['records']} records")
    if got.get("worker_exceptions") != 0 or isinstance(got.get("worker_exceptions"), bool):
        problems.append(f"worker exceptions {got.get('worker_exceptions')!r}")
    if not (isinstance(per_worker, list) and len(per_worker) == spec["workers"]
            and all(v == spec["per_worker"] and is_count(v) for v in per_worker)):
        problems.append("per-worker record counts differ from the schedule")
    if got.get("switch_after") != spec["switch_after"] or got.get("switch_sequence") != spec["switch_sequence"]:
        problems.append("switch schedule differs from the approved schedule")
    if not (isinstance(revisions, dict) and sorted(revisions) == sorted(spec["generations"])
            and all(HEX64.match(str(v)) for v in revisions.values())
            and len(set(revisions.values())) == len(revisions)):
        problems.append("generation/revision set is not the approved distinct set")
    elif not (isinstance(got.get("revisions_seen"), list) and got["revisions_seen"]
              and set(got["revisions_seen"]) <= set(revisions.values())):
        problems.append("records observed a revision outside the approved set")
    if not (isinstance(statuses, dict) and set(statuses) <= {str(s) for s in spec["allowed_statuses"]}
            and all(is_count(v) for v in statuses.values()) and sum(statuses.values()) == spec["records"]):
        problems.append(f"status census {statuses!r} is not {spec['records']} records of {spec['allowed_statuses']}")
    if got.get("open_pins_end") != 0 or isinstance(got.get("open_pins_end"), bool):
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
            ev.add("FAIL", f"{where}: privacy surface {name} missing or with zero coverage")
    for name in sorted(set(surfaces) - set(spec["surfaces"])):
        ev.add("FAIL", f"{where}: unexpected privacy surface {name} (not a mandatory surface)")
    stored = got.get("stored") if isinstance(got.get("stored"), dict) else {}
    for field in spec["hidden_fields"]:
        if not is_count(stored.get(field), positive=True):
            ev.add("FAIL", f"{where}: stored hidden-field census has no canaries for {field}")
    for field in sorted(set(stored) - set(spec["hidden_fields"])):
        ev.add("FAIL", f"{where}: unexpected stored census field {field}")
    dynamic = got.get("dynamic_sentinels") if isinstance(got.get("dynamic_sentinels"), dict) else {}
    for name in spec["dynamic_sentinels"]:
        if not is_count(dynamic.get(name), positive=True):
            ev.add("FAIL", f"{where}: dynamic sentinel {name} not registered")
    control = spec.get("public_control")
    found = got.get("public_control")
    if control is not None:
        if not (isinstance(found, dict) and found.get("field") == control["field"]
                and found.get("token") == control["token"] and is_count(found.get("found"), positive=True)):
            ev.add("FAIL", f"{where}: designated public control {control['field']} not observed")
    elif found is not None:
        ev.add("FAIL", f"{where}: public control supplied where none is designated")
    if got.get("self_control") != "PASS":
        ev.add("FAIL", f"{where}: scanner self-control did not PASS")
    hits = got.get("hits")
    if hits != 0 or isinstance(hits, bool):
        ev.add("FAIL", f"{where}: hidden canary disclosed ({hits!r} hits)")


def _check_measurements(ev, where, c, r, os_name, metrics) -> None:
    spec = c.get("samples")
    if spec:
        metric = metrics[c["metric"]]
        samples = r.get("samples")
        stop = metric["stop"]["value"]
        if not isinstance(samples, list) or not all(is_number(v) for v in samples):
            ev.add("FAIL", f"{where}: samples contain negative, non-finite, boolean or non-numeric values")
        elif len(samples) != spec["timed"]:
            ev.add("INCOMPLETE", f"{where}: incomplete sample count ({len(samples)} of {spec['timed']})")
        elif r.get("warmup") != spec["warmup"] or isinstance(r.get("warmup"), bool):
            ev.add("INCOMPLETE", f"{where}: warm-up count {r.get('warmup')!r} != {spec['warmup']}")
        elif r.get("unit") != metric["unit"]:
            ev.add("FAIL", f"{where}: unit {r.get('unit')!r} != {metric['unit']}")
        else:
            if max(samples) > stop:
                ev.add("FAIL", f"{where}: sample {max(samples)} exceeds hard STOP {stop} {metric['unit']}")
            value = statistic(samples, spec["statistic"])
            if value > metric["limit"][os_name]:
                ev.add("FAIL", f"{where}: {c['metric']} {spec['statistic']} {value} > {metric['limit'][os_name]}")
    elif any(r.get(k) is not None for k in ("samples", "warmup", "unit")):
        ev.add("FAIL", f"{where}: samples supplied for a subcase without sampling")
    want = c.get("values") or []
    values = r.get("values")
    if want or values is not None:
        if not isinstance(values, dict):
            ev.add("INCOMPLETE", f"{where}: missing measured values {want}")
            values = {}
        for name in sorted(set(values) - set(want)):
            ev.add("FAIL", f"{where}: unknown numeric key {name}")
        for name in want:
            metric = metrics[name]
            entry = values.get(name)
            integer = metric["value_type"] == "integer"
            if not isinstance(entry, dict):
                ev.add("INCOMPLETE", f"{where}: missing measured value for {name}")
            elif set(entry) != {"value", "unit"}:
                ev.add("FAIL", f"{where}: {name} has unknown keys {sorted(set(entry) - {'value', 'unit'})}")
            elif not is_number(entry["value"], integer=integer):
                ev.add("FAIL", f"{where}: {name} value {entry['value']!r} is negative, non-finite, boolean, "
                               f"non-numeric{' or fractional' if integer else ''}")
            elif entry["unit"] != metric["unit"]:
                ev.add("FAIL", f"{where}: {name} unit {entry['unit']!r} != {metric['unit']}")
            elif entry["value"] > metric["stop"]["value"]:
                ev.add("FAIL", f"{where}: {name} {entry['value']} exceeds hard STOP {metric['stop']['value']}")
            elif entry["value"] > metric["limit"][os_name]:
                ev.add("FAIL", f"{where}: {name} {entry['value']} > {metric['limit'][os_name]}")
    size = r.get("max_json_body_bytes")
    if c.get("json_bound"):
        bound = metrics["T9"]["limit"][os_name]
        if size is None:
            ev.add("INCOMPLETE", f"{where}: missing max JSON body size (T9)")
        elif not is_count(size, positive=True):
            ev.add("FAIL", f"{where}: max JSON body size {size!r} is not a positive integer")
        elif size > bound:
            ev.add("FAIL", f"{where}: JSON body {size} B exceeds product bound {bound} B")
    elif size is not None:
        ev.add("FAIL", f"{where}: JSON body size supplied for a subcase without T9")
    walk_spec = c.get("walk")
    walk = r.get("walk")
    if walk_spec:
        want_walk = {"pages": walk_spec["pages"], "ids": walk_spec["ids"], "unique_ids": walk_spec["ids"],
                     "ordered": True, "terminal": True, "revision_stable": True}
        if not isinstance(walk, dict) or walk != want_walk or any(isinstance(walk[k], bool) for k in ("pages", "ids", "unique_ids")):
            ev.add("FAIL", f"{where}: partial or inconsistent catalog walk {walk}")
    elif walk is not None:
        ev.add("FAIL", f"{where}: walk supplied for a subcase without a walk")


# ------------------------------------------------------------------------------------------------ CLI
def _write(out: Path, payload: dict) -> None:
    out.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="ToolVault C.4 aggregate acceptance validator (contract v2)")
    parser.add_argument("records", nargs="*", type=Path)
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--thresholds", type=Path, default=DEFAULT_THRESHOLDS)
    parser.add_argument("--inventory", type=Path, default=DEFAULT_INVENTORY)
    parser.add_argument("--attestation", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    # Fresh output first: a previous ACCEPT file can never survive a crash or malformed input.
    _write(args.out, {"verdict": "NOT_COMPLETE", "exit_code": 1, "problems": ["INCOMPLETE: validator did not finish"]})
    try:
        manifest = strict_load(args.manifest)
        thresholds = strict_load(args.thresholds)
        raw = [Path(p).read_bytes() for p in args.records]
        records = [strict_load(path, data) for path, data in zip(args.records, raw)]  # digest == parsed bytes
        attestation = strict_load(args.attestation) if args.attestation else None
        if not isinstance(manifest, dict) or not isinstance(thresholds, dict) \
                or (attestation is not None and not isinstance(attestation, dict)):
            raise MalformedInput("contract or attestation is not a JSON object")
        result = evaluate(manifest, thresholds, records, args.expected_sha, attestation=attestation,
                          record_digests=[hashlib.sha256(d).hexdigest() for d in raw], inventory_path=args.inventory)
    except Exception as exc:                                     # noqa: BLE001 - fail closed with a fresh result
        result = {"verdict": "FAIL", "exit_code": 1,
                  "problems": [f"FAIL: malformed input: {type(exc).__name__}: {exc}"],
                  "expected_sha": args.expected_sha, "records": len(args.records)}
    _write(args.out, result)
    print(f"TOOLVAULT C.4 ACCEPTANCE: {result['verdict']} ({len(result['problems'])} problems, "
          f"{result['records']} records)")
    for problem in result["problems"][:50]:
        print("  ", problem)
    return result["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
