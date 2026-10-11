"""ToolVault C.4 aggregate acceptance validator (C.4-I0).

Reads the versioned mandatory manifest, the approved threshold contract and the C.4 evidence records produced by
the fast and workload suites, and decides ACCEPT / NOT_COMPLETE / BLOCKED / FAIL (design §7, C.4-D0.1b).

ACCEPT requires complete Linux and Windows fast **and** workload evidence at one implementation SHA, every
mandatory subcase exactly once with PASS, full sample counts, approved thresholds met (statistics recomputed here),
complete walks and non-zero privacy coverage. A fast record alone can never be ACCEPT. Exit status is 0 only for
ACCEPT.

Usage: python tools/ci/toolvault_c4_acceptance.py --expected-sha SHA --out FILE RECORD.json [RECORD.json ...]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_MANIFEST = HERE / "toolvault_c4_manifest.v1.json"
DEFAULT_THRESHOLDS = HERE / "toolvault_c4_thresholds.v1.json"
MANDATORY_SUITES = ("fast", "workload")
SEVERITY = ("FAIL", "BLOCKED", "INCOMPLETE")
VERDICT = {"FAIL": "FAIL", "BLOCKED": "BLOCKED", "INCOMPLETE": "NOT_COMPLETE"}
PROVENANCE_KEYS = ("run_id", "run_attempt", "job_id", "artifact_id", "artifact_digest")
NOT_PASS_OUTCOMES = {"FAIL": "FAIL", "ERROR": "FAIL", "SKIP": "FAIL", "XFAIL": "FAIL", "XPASS": "FAIL",
                     "BLOCKED": "BLOCKED", "NOT_RUN": "INCOMPLETE"}


def canonical_sha256(value) -> str:
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def statistic(samples: list[float], name: str) -> float:
    ordered = sorted(samples)
    if name == "p95":
        if len(ordered) != 30:
            raise ValueError("p95 is defined on exactly 30 samples")
        return ordered[28]
    if name == "max":
        return ordered[-1]
    raise ValueError(f"unknown statistic {name}")


class Evaluation:
    def __init__(self):
        self.problems: list[tuple[str, str]] = []

    def add(self, severity: str, message: str) -> None:
        assert severity in SEVERITY
        self.problems.append((severity, message))

    def verdict(self) -> str:
        for severity in SEVERITY:
            if any(s == severity for s, _ in self.problems):
                return VERDICT[severity]
        return "ACCEPT"


def check_contracts(manifest: dict, thresholds: dict, ev: Evaluation) -> None:
    if manifest.get("manifest") != "toolvault-c4-acceptance" or manifest.get("version") != 1:
        ev.add("FAIL", "manifest identity/version mismatch")
    ids = [s["id"] for s in manifest["scenarios"]]
    if len(ids) != len(set(ids)):
        ev.add("FAIL", "manifest has duplicate scenario IDs")
    for s in manifest["scenarios"]:
        sub = [c["id"] for c in s["subcases"]]
        if len(sub) != len(set(sub)):
            ev.add("FAIL", f"manifest scenario {s['id']} has duplicate subcase IDs")
        if s["kind"] == "diagnostic" and s["suite"] in MANDATORY_SUITES:
            ev.add("FAIL", f"diagnostic scenario {s['id']} is placed in a mandatory suite")
    vector = sum(len(next(s for s in manifest["scenarios"] if s["id"] == k)["subcases"])
                 for k in manifest["vector_subcases"]["by_scenario"])
    if vector != manifest["vector_subcases"]["per_os"] or vector != 329:
        ev.add("FAIL", f"vector subcases per OS are {vector}, manifest requires 329")
    keys = sorted(f"{s['id']}::{c['id']}::{o}" for s in manifest["scenarios"] if s["kind"] == "mandatory"
                  for c in s["subcases"] for o in c["os"])
    if (len(keys) != manifest["mandatory_record_count"]
            or hashlib.sha256("\n".join(keys).encode()).hexdigest() != manifest["mandatory_records_sha256"]):
        ev.add("FAIL", "mandatory record list does not match its recorded count/digest")
    for name, profile in manifest["profiles"].items():
        if canonical_sha256(profile["recipe"]) != profile["recipe_sha256"]:
            ev.add("FAIL", f"profile {name} recipe hash does not match its recipe")
    if thresholds.get("thresholds") != "toolvault-c4-thresholds" or thresholds.get("version") != 1:
        ev.add("FAIL", "threshold contract identity/version mismatch")
    if thresholds.get("approval", {}).get("status") != "APPROVED":
        ev.add("INCOMPLETE", "threshold contract is not APPROVED: performance cannot PASS, C.4 cannot be ACCEPT")
    for s in manifest["scenarios"]:
        for metric in s["metrics"]:
            if metric not in thresholds["metrics"]:
                ev.add("FAIL", f"scenario {s['id']} references unknown metric {metric}")


def _gate_skips_ok(os_name: str, gate: dict) -> bool:
    inv = gate.get("inventory", {})
    expected = 32 if os_name == "linux" else 0
    by_kind = inv.get("skipped_by_kind", {})
    return (inv.get("skipped") == expected and inv.get("approved_windows_only_skips") == expected
            and by_kind == ({"test": 32} if expected else {}))


def evaluate(manifest: dict, thresholds: dict, records: list[dict], expected_sha: str) -> dict:
    ev = Evaluation()
    check_contracts(manifest, thresholds, ev)
    manifest_sha, thresholds_sha = canonical_sha256(manifest), canonical_sha256(thresholds)
    scenarios = {s["id"]: s for s in manifest["scenarios"]}
    subcase_owner = {}
    for s in manifest["scenarios"]:
        for c in s["subcases"]:
            subcase_owner[(s["id"], c["id"])] = (s, c)

    # ---------------------------------------------------------------- record envelopes
    slots: dict[tuple[str, str], list[dict]] = {}
    for n, record in enumerate(records):
        label = f"record #{n} ({record.get('suite')}/{record.get('os')})"
        if record.get("record") != "toolvault-c4-evidence" or record.get("version") != 1:
            ev.add("FAIL", f"{label}: not a C.4 evidence record v1")
            continue
        if record.get("suite") not in (*MANDATORY_SUITES, "diagnostic") or record.get("os") not in manifest["os"]:
            ev.add("FAIL", f"{label}: unknown suite or OS")
            continue
        if record.get("source_sha") != expected_sha:
            ev.add("FAIL", f"{label}: wrong source SHA {record.get('source_sha')!r}, expected {expected_sha}")
        if record.get("manifest_sha256") != manifest_sha or record.get("manifest_version") != manifest["version"]:
            ev.add("FAIL", f"{label}: manifest version/hash mismatch")
        if record.get("thresholds_sha256") != thresholds_sha or record.get("thresholds_version") != thresholds["version"]:
            ev.add("FAIL", f"{label}: threshold contract version/hash mismatch")
        prov = record.get("provenance") or {}
        missing_prov = [k for k in PROVENANCE_KEYS if prov.get(k) in (None, "")]
        if missing_prov:
            ev.add("INCOMPLETE", f"{label}: artifact provenance missing {missing_prov}")
        proc = record.get("process") or {}
        results = record.get("results") or []
        if not results:
            ev.add("INCOMPLETE", f"{label}: empty report")
        failed = [r for r in results if r.get("outcome") != "PASS"]
        if proc.get("exit_code") != 0:
            ev.add("FAIL", f"{label}: process exit code {proc.get('exit_code')!r}")
        elif proc.get("assertion_failures", 0) or any(r.get("outcome") in ("FAIL", "ERROR") for r in failed):
            ev.add("FAIL", f"{label}: failed assertions hidden behind process exit 0")
        if record["suite"] == "fast":
            gate = record.get("gate") or {}
            if gate.get("verdict") != "PASS" or gate.get("problems"):
                ev.add("FAIL", f"{label}: fast gate verdict {gate.get('verdict')!r}")
            if (gate.get("inventory") or {}).get("inventory_version") != manifest["suites"]["fast"]["inventory_version"]:
                ev.add("FAIL", f"{label}: fast gate did not use inventory v3")
            if not _gate_skips_ok(record["os"], gate):
                ev.add("FAIL", f"{label}: unauthorized SKIP in the fast gate")
        if record["suite"] == "workload":
            recipes = record.get("recipes") or {}
            for name, profile in manifest["profiles"].items():
                if profile["mandatory"] and recipes.get(name) != profile["recipe_sha256"]:
                    ev.add("FAIL", f"{label}: wrong or missing recipe hash for {name}")
        slots.setdefault((record["suite"], record["os"]), []).append(record)

    for suite in MANDATORY_SUITES:
        for os_name in manifest["os"]:
            found = slots.get((suite, os_name), [])
            if not found:
                ev.add("INCOMPLETE", f"missing {suite} record for {os_name}")
            elif len(found) > 1:
                ev.add("FAIL", f"duplicate {suite} records for {os_name}")

    # ---------------------------------------------------------------- results
    seen: dict[tuple[str, str, str], list[dict]] = {}
    for (suite, os_name), recs in slots.items():
        for record in recs:
            for result in record.get("results") or []:
                key = (result.get("scenario"), result.get("subcase"))
                owner = subcase_owner.get(key)
                if owner is None:
                    ev.add("FAIL", f"{suite}/{os_name}: result for unknown scenario/subcase {key}")
                    continue
                scenario, _ = owner
                if scenario["kind"] == "diagnostic" and suite in MANDATORY_SUITES:
                    ev.add("FAIL", f"{suite}/{os_name}: diagnostic {key[0]} substituted for mandatory evidence")
                    continue
                if suite != scenario["suite"]:
                    if scenario["kind"] == "mandatory":
                        ev.add("INCOMPLETE", f"{suite}/{os_name}: {key} belongs to the {scenario['suite']} suite and "
                                             "cannot be satisfied from here")
                    continue
                seen.setdefault((key[0], key[1], os_name), []).append(result)

    t_metrics = thresholds["metrics"]
    for s in manifest["scenarios"]:
        if s["kind"] != "mandatory" or s.get("satisfied_by"):
            continue
        for c in s["subcases"]:
            for os_name in c["os"]:
                got = seen.get((s["id"], c["id"], os_name), [])
                where = f"{s['id']}/{c['id']}/{os_name}"
                if not got:
                    ev.add("INCOMPLETE", f"missing mandatory subcase {where}")
                    continue
                if len(got) > 1:
                    ev.add("FAIL", f"duplicate mandatory subcase {where}")
                result = got[0]
                outcome = result.get("outcome")
                if outcome != "PASS":
                    severity = NOT_PASS_OUTCOMES.get(outcome, "FAIL")
                    label = "unauthorized SKIP" if outcome == "SKIP" else f"outcome {outcome}"
                    ev.add(severity, f"{where}: {label}")
                    continue
                classes = s["evidence_classes"]
                if classes and result.get("evidence_class") not in classes:
                    ev.add("FAIL", f"{where}: evidence class {result.get('evidence_class')!r} not in {classes}")
                _check_measurements(ev, where, c, result, os_name, t_metrics, manifest)
    return {"verdict": ev.verdict(), "problems": [f"{s}: {m}" for s, m in ev.problems],
            "manifest_sha256": manifest_sha, "thresholds_sha256": thresholds_sha, "expected_sha": expected_sha,
            "records": len(records)}


def _check_measurements(ev, where, subcase, result, os_name, metrics, manifest) -> None:
    spec = subcase.get("samples")
    if spec:
        metric = metrics[subcase["metric"]]
        samples = result.get("samples")
        if (not isinstance(samples, list) or len(samples) != spec["timed"]
                or not all(isinstance(v, (int, float)) and v >= 0 for v in samples)):
            ev.add("INCOMPLETE", f"{where}: incomplete sample count "
                                 f"({len(samples) if isinstance(samples, list) else 'none'} of {spec['timed']})")
        elif result.get("warmup") != spec["warmup"]:
            ev.add("INCOMPLETE", f"{where}: warm-up count {result.get('warmup')!r} != {spec['warmup']}")
        elif result.get("unit") != metric["unit"]:
            ev.add("FAIL", f"{where}: unit {result.get('unit')!r} != {metric['unit']}")
        else:
            value = statistic(samples, spec["statistic"])
            if value > metric["limit"][os_name]:
                ev.add("FAIL", f"{where}: {subcase['metric']} {spec['statistic']} {value} > {metric['limit'][os_name]}")
    for name in subcase.get("values", []):
        metric = metrics[name]
        value = (result.get("values") or {}).get(name)
        if not isinstance(value, dict) or not isinstance(value.get("value"), (int, float)):
            ev.add("INCOMPLETE", f"{where}: missing measured value for {name}")
        elif value.get("unit") != metric["unit"]:
            ev.add("FAIL", f"{where}: {name} unit {value.get('unit')!r} != {metric['unit']}")
        elif value["value"] > metric["limit"][os_name]:
            ev.add("FAIL", f"{where}: {name} {value['value']} > {metric['limit'][os_name]}")
    if subcase.get("json_bound"):
        size = result.get("max_json_body_bytes")
        bound = metrics["T9"]["limit"][os_name]
        if not isinstance(size, int) or size <= 0:
            ev.add("INCOMPLETE", f"{where}: missing max JSON body size (T9)")
        elif size > bound:
            ev.add("FAIL", f"{where}: JSON body {size} B exceeds product bound {bound} B")
    if subcase.get("walk"):
        want = manifest["walk"][subcase["id"]]
        walk = result.get("walk") or {}
        if not (walk.get("pages") == want["pages"] and walk.get("ids") == want["ids"]
                and walk.get("unique_ids") == want["ids"] and walk.get("ordered") is True
                and walk.get("terminal") is True and walk.get("revision_stable") is True):
            ev.add("FAIL", f"{where}: partial or inconsistent catalog walk {walk}")
    if subcase.get("records"):
        if result.get("records") != subcase["records"] or result.get("worker_exceptions", 1) != 0:
            ev.add("FAIL", f"{where}: schedule produced {result.get('records')!r} of {subcase['records']} records")
    if subcase.get("privacy"):
        privacy = result.get("privacy") or {}
        stored = privacy.get("stored") or {}
        surfaces = privacy.get("surfaces") or {}
        if (any(stored.get(f, 0) <= 0 for f in manifest["hidden_canary_fields"])
                or not surfaces or sum(s.get("bytes", 0) for s in surfaces.values()) <= 0
                or not all(v > 0 for v in (privacy.get("public_found") or {"none": 0}).values())):
            ev.add("FAIL", f"{where}: zero or incomplete privacy-scan coverage")
        if privacy.get("hits", 1) != 0:
            ev.add("FAIL", f"{where}: hidden canary disclosed ({privacy.get('hits')!r} hits)")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="ToolVault C.4 aggregate acceptance validator")
    parser.add_argument("records", nargs="*", type=Path)
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--thresholds", type=Path, default=DEFAULT_THRESHOLDS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    thresholds = json.loads(args.thresholds.read_text(encoding="utf-8"))
    records = [json.loads(p.read_text(encoding="utf-8")) for p in args.records]
    result = evaluate(manifest, thresholds, records, args.expected_sha)
    args.out.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"TOOLVAULT C.4 ACCEPTANCE: {result['verdict']} ({len(result['problems'])} problems, {len(records)} records)")
    for problem in result["problems"][:50]:
        print("  ", problem)
    return 0 if result["verdict"] == "ACCEPT" else 1


if __name__ == "__main__":
    sys.exit(main())
