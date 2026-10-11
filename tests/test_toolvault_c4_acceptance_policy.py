"""C.4-I0.1 policy tests for the aggregate acceptance validator, manifest v2 and threshold contract v2.

A synthetic, internally complete evidence set (no workload, no product measurement) with a SYNTHETIC attestation is
the positive control: it must yield CONTROL_PASS (exit 3), never ACCEPT. Every negative control mutates one aspect
and must prevent ACCEPT and CONTROL_PASS with a specific diagnostic. The real CLI is exercised for each bypass class
(exit code, JSON verdict and diagnostic are all asserted)."""
import copy
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CI = ROOT / "tools" / "ci"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


acc = _load("toolvault_c4_acceptance", CI / "toolvault_c4_acceptance.py")
gate = _load("toolvault_ci_gate_c4_policy", CI / "toolvault_ci_gate.py")

MANIFEST = acc.strict_load(CI / "toolvault_c4_manifest.v2.json")
THRESHOLDS = acc.strict_load(CI / "toolvault_c4_thresholds.v2.json")
INVENTORY = gate.load_inventory(CI / "toolvault_required_tests.v4.json")
SHA = "c4" * 20
V1_MANIFEST_SHA = "af275dbdc624cc41d80ea6fe4471524c925a2468c9e4cdd0d75fce11992429da"
V1_THRESHOLDS_SHA = "22724b08c9d4b002094f2efe7caf42d9ea867bb689f84ae46a3070fd911fbc95"
DESIGN_LIMITS = {  # independent copy of design §5.1 (linux, windows); units as in the contract
    "T1": (120, 180), "T2": (96 * 2**20, 96 * 2**20), "T3-F": (1500, 2500), "T3-R": (3000, 4500),
    "T4": (2000, 3000), "T5": (2500, 3500), "T6": (2000, 3000), "T7": (600, 900),
    "T8": (512 * 2**20, 512 * 2**20), "T9": (262144, 262144), "T10": (180, 240), "T10-RB": (180, 240),
    "T11": (64 * 2**20, 64 * 2**20), "T12a": (5000, 7000), "T12b": (3000, 5000),
}
RUN = {"fast": 1001, "workload": 2002}


def h(text):
    return hashlib.sha256(text.encode()).hexdigest()


def subcase(scenario_id, subcase_id):
    s = next(x for x in MANIFEST["scenarios"] if x["id"] == scenario_id)
    return next(c for c in s["subcases"] if c["id"] == subcase_id)


def gate_env(os_name, sha=SHA):
    return {"platform": "Linux-6.8-x86_64" if os_name == "linux" else "Windows-2022-10.0.20348-SP0",
            "python": "3.13.0", "machine": "x86_64", "head": sha, "worktree_clean": False,
            "core.autocrlf": "(unset)" if os_name == "linux" else "true",
            "github_run": str(RUN["fast"]), "runner": f"GitHub Actions synthetic {os_name}"}


def constituents(os_name, sha=SHA):
    windows_only = set(INVENTORY["_windows_only"])
    rows = []
    for test_id in INVENTORY["required"]:
        skip = os_name == "linux" and test_id in windows_only
        rows.append({"id": test_id, "kind": "test", "outcome": "SKIP" if skip else "PASS",
                     "detail": "Windows NTFS process proof" if skip else "", "seconds": 0.0})
    problems, summary = gate.evaluate_suite(rows, os_name, INVENTORY)
    assert not problems, problems
    env = gate_env(os_name, sha)
    out = {
        "suite": {"gate": f"suite-{os_name}", "tests_run": len(rows), "counts": dict(Counter(r["outcome"] for r in rows)),
                  "inventory": summary, "environment": env, "results": rows, "problems": [], "verdict": "PASS"},
        "fixtures": {"gate": "fixtures", "environment": env, "preview_status": 200, "problems": [], "verdict": "PASS",
                     "files": {f: {"worktree_sha256": h(f), "blob_sha256": h(f)} for f in gate.FIXTURES}},
        "http": {"gate": "http", "environment": env, "checks": [{"name": f"check-{n}", "ok": True} for n in range(24)],
                 "counts": {"PASS": 24, "FAIL": 0}, "problems": [], "verdict": "PASS"},
        "js": {"tests": 46, "pass": 46, "fail": 0, "skipped": 0, "todo": 0, "cancelled": 0, "head": sha,
               "os": os_name, "github_run": str(RUN["fast"])},
    }
    if os_name == "windows":
        out["windows_only"] = {"gate": "windows-only", "tests_run": 32, "counts": {"PASS": 32},
                               "partition": {"handle_walker": 19, "generation_store": 13}, "environment": env,
                               "results": [{"id": "tests." + i, "kind": "test", "outcome": "PASS", "detail": "",
                                            "seconds": 0.0} for i in INVENTORY["_windows_only"]],
                               "problems": [], "verdict": "PASS"}
    return out


def build_result(s, c, os_name, thresholds):
    r = {"scenario": s["id"], "subcase": c["id"], "outcome": "PASS", "evidence_class": c["evidence_class"],
         "profiles": list(c["profiles"])}
    if c.get("datasets"):
        r["datasets"] = {p: {"recipe_sha256": MANIFEST["profiles"][p]["recipe_sha256"],
                             "dataset_sha256": h(f"synthetic dataset {p} {os_name}")} for p in c["profiles"]}
    if c.get("assertions"):
        r["assertions"] = {a: "PASS" for a in c["assertions"]}
    if c.get("schedule"):
        sp = c["schedule"]
        revisions = {g: h(f"revision {g}") for g in sp["generations"]}
        r["schedule"] = {"records": sp["records"], "per_worker": [sp["per_worker"]] * sp["workers"],
                         "worker_exceptions": 0, "switch_after": list(sp["switch_after"]),
                         "switch_sequence": list(sp["switch_sequence"]), "revisions": revisions,
                         "revisions_seen": sorted(revisions.values()), "statuses": {"200": 360, "409": 40},
                         "open_pins_end": 0}
    if c.get("privacy"):
        sp = c["privacy"]
        r["privacy"] = {"surfaces": {n: {"items": 3, "bytes": 2048} for n in sp["surfaces"]},
                        "stored": {f: 3 for f in sp["hidden_fields"]},
                        "dynamic_sentinels": {n: 1 for n in sp["dynamic_sentinels"]},
                        "self_control": "PASS", "hits": 0}
        if sp["public_control"]:
            r["privacy"]["public_control"] = {**sp["public_control"], "found": 2}
    if c.get("samples"):
        unit = thresholds["metrics"][c["metric"]]["unit"]
        r.update(samples=[1.0 + n / 100 for n in range(c["samples"]["timed"])], warmup=c["samples"]["warmup"], unit=unit)
    if c.get("values"):
        r["values"] = {m: {"value": 1, "unit": thresholds["metrics"][m]["unit"]} for m in c["values"]}
    if c.get("json_bound"):
        r["max_json_body_bytes"] = 57344
    if c.get("walk"):
        r["walk"] = {"pages": c["walk"]["pages"], "ids": c["walk"]["ids"], "unique_ids": c["walk"]["ids"],
                     "ordered": True, "terminal": True, "revision_stable": True}
    return r


def synthetic_records(manifest=MANIFEST, thresholds=THRESHOLDS, sha=SHA):
    """A complete evidence set for both OSes (synthetic values well inside every limit). Not product evidence."""
    records, job = [], 10
    for suite in ("fast", "workload"):
        for os_name in manifest["os"]:
            job += 1
            results = [build_result(s, c, os_name, thresholds) for s in manifest["scenarios"]
                       if s["kind"] == "mandatory" and s["suite"] == suite and not s.get("satisfied_by")
                       for c in s["subcases"] if os_name in c["os"]]
            record = {"record": "toolvault-c4-evidence", "version": 2, "suite": suite, "os": os_name,
                      "source_sha": sha, "manifest_version": 2, "manifest_sha256": acc.canonical_sha256(manifest),
                      "thresholds_version": 2, "thresholds_sha256": acc.canonical_sha256(thresholds),
                      "provenance": {"repository": "VladChok/maya-toolkit", "workflow": f"synthetic-{suite}",
                                     "run_id": RUN[suite], "run_attempt": 1, "job_id": job, "artifact_id": 100 + job,
                                     "artifact_name": f"c4-{suite}-{os_name}",
                                     "artifact_digest": "sha256:" + h(f"artifact {suite} {os_name}")},
                      "process": {"exit_code": 0, "assertion_failures": 0}, "results": results}
            if suite == "fast":
                record["constituents"] = constituents(os_name, sha)
            else:
                env = {k: "synthetic" for k in thresholds["runner_environment_required"]["strings"]}
                env.update({k: 2 for k in thresholds["runner_environment_required"]["positive_integers"]})
                env.update(runner_class=thresholds["runner_class"][os_name]["id"], head=sha)
                record["environment"] = env
            records.append(record)
    return records


def record_bytes(record):
    return json.dumps(record).encode()


def attestation(records, *, synthetic=True, sha=SHA):
    """Synthetic attestation: what an external downloader would emit. Here it is fabricated, so it is marked
    synthetic and can only ever yield CONTROL_PASS."""
    artifacts = []
    for record in records:
        prov = record.get("provenance") or {}
        artifacts.append({**prov, "job_conclusion": "success",
                          "files": {"c4-evidence.json": hashlib.sha256(record_bytes(record)).hexdigest()}})
    return {"attestation": "toolvault-c4-artifact-attestation", "version": 1, "synthetic": synthetic,
            "method": "synthetic-control" if synthetic else "github-api-download-sha256",
            "repository": "VladChok/maya-toolkit", "source_sha": sha, "artifacts": artifacts}


def find(records, suite, os_name):
    return next(r for r in records if r["suite"] == suite and r["os"] == os_name)


def result(record, scenario, sub):
    return next(r for r in record["results"] if r["scenario"] == scenario and r["subcase"] == sub)


def evaluate(records, manifest=MANIFEST, thresholds=THRESHOLDS, sha=SHA, attest="auto"):
    att = attestation(records) if attest == "auto" else attest
    return acc.evaluate(manifest, thresholds, records, sha, attestation=att)


class ContractIntegrityTests(unittest.TestCase):
    def test_manifest_counts_and_identity(self):
        self.assertEqual((MANIFEST["manifest"], MANIFEST["version"]), ("toolvault-c4-acceptance", 2))
        self.assertEqual(MANIFEST["design"]["commit"], "12f364b71aa4e9b094722460a837a8d55c6bf3fe")
        by = {s["id"]: s for s in MANIFEST["scenarios"]}
        counts = {k: len(by[k]["subcases"]) for k in MANIFEST["vector_subcases"]["by_scenario"]}
        self.assertEqual(counts, {"A-05": 75, "A-06": 7, "A-01": 86, "A-07": 9, "A-09": 36, "D-03": 44,
                                  "D-06": 58, "D-07": 14})
        self.assertEqual(sum(counts.values()), 329)
        self.assertEqual(MANIFEST["vector_subcases"]["per_os"], 329)
        self.assertEqual((by["D-05"]["satisfied_by"], by["D-05"]["subcases"]), ("A-09", []))
        self.assertEqual([c["os"] for c in by["C-09"]["subcases"]], [["linux", "windows"], ["linux"], ["windows"]])
        self.assertEqual((MANIFEST["mandatory_record_count"], MANIFEST["mandatory_records_per_os"]),
                         (832, {"linux": 416, "windows": 416}))
        self.assertEqual(acc.CONTRACT_PINS["manifest"], (2, acc.canonical_sha256(MANIFEST)))
        self.assertEqual(acc.CONTRACT_PINS["thresholds"], (2, acc.canonical_sha256(THRESHOLDS)))
        self.assertEqual(acc.Evaluation().verdict(), "ACCEPT")
        self.assertEqual(acc.Evaluation().verdict(True), "CONTROL_PASS")
        ev = acc.Evaluation()
        acc.check_contracts(MANIFEST, THRESHOLDS, ev)
        self.assertEqual(ev.problems, [])

    def test_mandatory_and_diagnostic_scenarios_are_distinct(self):
        diag = {s["id"] for s in MANIFEST["scenarios"] if s["kind"] == "diagnostic"}
        self.assertEqual(diag, {"B-09", "B-10", "C-11X", "C-12", "A-10X", "E-01", "E-02", "E-03", "E-04", "E-05",
                                "DX-01", "DX-02", "DX-03"})
        self.assertTrue(all(s["suite"] == "diagnostic" for s in MANIFEST["scenarios"] if s["kind"] == "diagnostic"))
        self.assertTrue(all(s["suite"] in ("fast", "workload") for s in MANIFEST["scenarios"] if s["kind"] == "mandatory"))
        mandatory_workload = {s["id"] for s in MANIFEST["scenarios"] if s["kind"] == "mandatory" and s["suite"] == "workload"}
        self.assertEqual(mandatory_workload, {"B-01", "B-02", "B-03", "B-04", "B-05", "B-06", "B-07", "B-08", "A-14",
                                              "D-01F", "D-08b"})
        self.assertFalse(MANIFEST["profiles"]["LEAN"]["mandatory"])
        self.assertEqual((MANIFEST["profiles"]["FULL-A"]["total_rows"], MANIFEST["profiles"]["FULL-B"]["total_rows"],
                          MANIFEST["profiles"]["W-OBS-25K"]["total_rows"], MANIFEST["profiles"]["LEAN"]["total_rows"]),
                         (200003, 198489, 24753, 75005))
        self.assertFalse(any("LEAN" in c["profiles"] for s in MANIFEST["scenarios"] for c in s["subcases"]))

    def test_threshold_contract_matches_design_and_approval(self):
        approval = THRESHOLDS["approval"]
        self.assertEqual((approval["status"], approval["approved_by"], approval["authority"], approval["version"]),
                         ("APPROVED", "FRIDAY", "C.4-I0", 2))
        self.assertEqual(approval["approval_date"], "2026-10-12")
        self.assertIn("no separate signed approval document", approval["evidence_form"])
        limits = {k: (v["limit"]["linux"], v["limit"]["windows"]) for k, v in THRESHOLDS["metrics"].items()}
        self.assertEqual(limits, DESIGN_LIMITS)
        self.assertEqual(THRESHOLDS["metrics"]["T9"]["kind"], "product_bound")
        self.assertTrue(all(v["kind"] == "performance_target" for k, v in THRESHOLDS["metrics"].items() if k != "T9"))
        self.assertTrue(all(v["stop"]["value"] >= max(v["limit"].values()) for v in THRESHOLDS["metrics"].values()))
        self.assertEqual(THRESHOLDS["metrics"]["T4"]["stop"]["value"], 60000)
        self.assertEqual(acc.statistic([float(n) for n in range(30, 0, -1)], "p95"), 29.0)
        with self.assertRaises(ValueError):
            acc.statistic([1.0] * 29, "p95")
        need = THRESHOLDS["runner_environment_required"]
        self.assertTrue({"cpu_model", "image", "python", "sqlite", "chromium"} <= set(need["strings"]))
        self.assertTrue({"vcpu", "ram_bytes", "disk_bytes"} <= set(need["positive_integers"]))

    def test_historical_contracts_preserved_and_superseded(self):
        v1m = json.loads((CI / "toolvault_c4_manifest.v1.json").read_text(encoding="utf-8"))
        v1t = json.loads((CI / "toolvault_c4_thresholds.v1.json").read_text(encoding="utf-8"))
        self.assertEqual((acc.canonical_sha256(v1m), acc.canonical_sha256(v1t)), (V1_MANIFEST_SHA, V1_THRESHOLDS_SHA))
        self.assertEqual(MANIFEST["supersedes"]["canonical_sha256"], V1_MANIFEST_SHA)
        self.assertEqual(THRESHOLDS["supersedes"]["canonical_sha256"], V1_THRESHOLDS_SHA)
        self.assertEqual({k: v["limit"] for k, v in v1t["metrics"].items()},
                         {k: v["limit"] for k, v in THRESHOLDS["metrics"].items()})
        v1_keys = {(s["id"], c["id"]) for s in v1m["scenarios"] for c in s["subcases"]}
        v2_keys = {(s["id"], c["id"]) for s in MANIFEST["scenarios"] for c in s["subcases"]}
        self.assertEqual(sorted(v1_keys - v2_keys), [("A-02", "A02-ALL"), ("A-08", "A08-ALL"), ("D-04", "D04-ALL")])
        self.assertEqual(sorted(v2_keys - v1_keys), [("A-02", "A02-HREAL"), ("A-02", "A02-HSWITCH"),
                                                     ("A-08", "A08-HREAL"), ("A-08", "A08-HSWITCH"),
                                                     ("D-04", "D04-HREAL"), ("D-04", "D04-HSWITCH")])
        self.assertEqual((INVENTORY["version"], INVENTORY["previous"]["version"]), (4, 3))
        v3 = json.loads((CI / "toolvault_required_tests.v3.json").read_text(encoding="utf-8"))
        self.assertTrue(set(v3["required"]) <= set(INVENTORY["required"]))

    def test_subcase_evidence_bindings(self):
        """C4-I0-A1-01: exact evidence class and profile per subcase, including mixed-class scenarios."""
        expect = {("B-03", "B03-F"): ("H-SWITCH", ["FULL-A"]), ("B-03", "B03-R"): ("H-REAL", ["W-OBS-25K"]),
                  ("A-13", "A13-503"): ("H-REAL", ["OBS-SMALL"]), ("A-13", "A13-EMPTY"): ("H-REAL", ["OBS-SMALL"]),
                  ("A-13", "A13-413"): ("H-SWITCH", ["FX-UI"]), ("A-05", "V-P11"): ("H-REAL", ["OBS-SMALL"]),
                  ("A-01", "A01-ERR-V-P11"): ("H-REAL", ["OBS-SMALL"]), ("A-05", "V-67c"): ("H-REAL", ["OBS-SMALL"]),
                  ("A-01", "A01-ERR-V-67c"): ("H-REAL", ["OBS-SMALL"]), ("A-02", "A02-HREAL"): ("H-REAL", ["OBS-SMALL"]),
                  ("A-01", "A01-OK-18"): ("FIXTURE", ["FIXTURE-CATALOG"]), ("A-15", "A15-GATE"): ("NONE", []),
                  ("C-05b", "C-05b"): ("H-REAL", ["OBS-SMALL"]), ("C-05a", "C-05a"): ("H-SWITCH", ["FX-UI", "GEN-B"])}
        for (sid, cid), want in expect.items():
            c = subcase(sid, cid)
            self.assertEqual((c["evidence_class"], c["profiles"]), want, cid)
        self.assertEqual(subcase("B-03", "B03-R")["metric"], "T3-R")
        self.assertEqual(subcase("B-03", "B03-F")["metric"], "T3-F")
        recipes = {n: p["recipe_sha256"] for n, p in MANIFEST["profiles"].items()}
        self.assertEqual(len(set(recipes.values())), len(recipes))

    def test_grouped_scenarios_have_exact_assertions_and_schedule(self):
        """C4-I0-A1-03: C-02 constraints and grouped-scenario assertion IDs live where the validator checks them."""
        journey = subcase("A-11", "A11-JOURNEY")["assertions"]
        self.assertEqual([a for a in journey if a.startswith("LOAD-NEXT-")], [f"LOAD-NEXT-{n}" for n in range(1, 10)])
        self.assertTrue({"INITIAL-LOAD-30", "TERMINAL-NO-REQUEST", "SEARCH", "CATEGORY", "SORT", "DETAIL-FAM-002",
                         "EVIDENCE-CONTINUATION-80", "BACK"} <= set(journey))
        self.assertEqual(len(subcase("A-02", "A02-HSWITCH")["assertions"]), 40)
        self.assertEqual(len(subcase("A-02", "A02-HREAL")["assertions"]), 10)
        for sid, cid in (("A-08", "A08-HSWITCH"), ("A-08", "A08-HREAL"), ("C-03", "C-03"), ("C-04", "C-04"),
                         ("D-04", "D04-HSWITCH"), ("D-04", "D04-HREAL")):
            self.assertTrue(subcase(sid, cid)["assertions"], cid)
        schedule = subcase("C-02", "C-02")["schedule"]
        self.assertEqual((schedule["records"], schedule["workers"], schedule["per_worker"], schedule["worker_exceptions"],
                          schedule["open_pins_end"], len(schedule["switch_after"])), (400, 8, 50, 0, 0, 15))
        self.assertEqual(subcase("B-06", "B06-SCHEDULE")["schedule"], schedule)
        missing = [(s["id"], c["id"]) for s in MANIFEST["scenarios"] if s["kind"] == "mandatory"
                   for c in s["subcases"] if c["evidence_class"] != "NONE" and len(s["subcases"]) == 1
                   and not (c.get("assertions") or c.get("schedule") or c.get("privacy") or c.get("samples")
                            or c.get("values"))]
        self.assertEqual(missing, [])

    def test_contract_schema_negative_controls(self):
        """C4-I0-A1-08: dangling/cyclic aliases, aliases with own subcases, metric/subcase mismatch, OS sets."""
        def problems(mutate):
            manifest, thresholds = copy.deepcopy(MANIFEST), copy.deepcopy(THRESHOLDS)
            mutate(manifest, thresholds)
            ev = acc.Evaluation()
            acc.check_contracts(manifest, thresholds, ev)
            return ev.problems

        def scen(m, sid):
            return next(s for s in m["scenarios"] if s["id"] == sid)

        cases = {
            "dangling": (lambda m, t: scen(m, "D-05").update(satisfied_by="A-99"), "is dangling"),
            "self": (lambda m, t: scen(m, "D-05").update(satisfied_by="D-05"), "cyclic or chained"),
            "chained": (lambda m, t: (scen(m, "A-09").update(satisfied_by="D-05"), scen(m, "A-09").update(subcases=[])),
                        "cyclic or chained"),
            "diagnostic target": (lambda m, t: scen(m, "D-05").update(satisfied_by="E-01"), "non-mandatory"),
            "own subcases": (lambda m, t: scen(m, "D-05")["subcases"].append(
                {"id": "D05-HIDDEN", "os": ["linux"], "evidence_class": "NONE", "profiles": []}),
                "hides its own executable subcases"),
            "unknown metric": (lambda m, t: scen(m, "B-03")["subcases"][0].update(metric="T99"), "unknown metric T99"),
            "applies_to": (lambda m, t: t["metrics"]["T4"]["applies_to"].append("B04-D1"), "applies_to does not match"),
            "os set": (lambda m, t: scen(m, "A-10")["subcases"][0].update(os=["macos"]), "is not a non-empty subset"),
            "stop below limit": (lambda m, t: t["metrics"]["T5"]["stop"].update(value=10), "no hard STOP"),
            "statistic": (lambda m, t: scen(m, "B-08")["subcases"][0]["samples"].update(statistic="p95", timed=30),
                          "does not match metric T12a"),
            "unit": (lambda m, t: t["metrics"]["T7"].update(unit="minutes"), "unknown unit"),
            "diagnostic in mandatory suite": (lambda m, t: scen(m, "E-02").update(suite="fast"),
                                              "placed in a mandatory suite"),
            "LEAN in mandatory": (lambda m, t: scen(m, "B-03")["subcases"][0].update(profiles=["LEAN"]),
                                  "not a mandatory workload profile"),
            "approval date": (lambda m, t: t["approval"].pop("approval_date"), "approval metadata incomplete"),
        }
        for name, (mutate, fragment) in cases.items():
            with self.subTest(name):
                got = problems(mutate)
                self.assertTrue(any(fragment in p for _, p in got), (fragment, got[:4]))
                self.assertTrue(any("not the approved contract identity" in p for _, p in got))


class ValidatorControls(unittest.TestCase):
    def assert_blocked_from_accept(self, out, verdict, fragment):
        self.assertEqual(out["verdict"], verdict, out["problems"][:5])
        self.assertTrue(any(fragment in p for p in out["problems"]), (fragment, out["problems"][:5]))

    def test_positive_synthetic_control_accepts(self):
        """Correctly labelled positive control: synthetic attestation -> CONTROL_PASS, never ACCEPT."""
        records = synthetic_records()
        out = evaluate(records)
        self.assertEqual((out["verdict"], out["problems"], out["exit_code"]), ("CONTROL_PASS", [], 3))
        self.assertIn("not a C.4 acceptance", out["note"])
        out = evaluate(records, attest=None)
        self.assert_blocked_from_accept(out, "NOT_COMPLETE", "artifacts not externally authenticated")
        # Reachability of the ACCEPT branch only: the attestation below is fabricated in-process, so this is
        # validator logic, not evidence. It shows the external attestation is the sole remaining gate.
        out = evaluate(records, attest=attestation(records, synthetic=False))
        self.assertEqual((out["verdict"], out["exit_code"]), ("ACCEPT", 0))

    def test_fast_records_alone_never_accept(self):
        records = [r for r in synthetic_records() if r["suite"] == "fast"]
        self.assert_blocked_from_accept(evaluate(records), "NOT_COMPLETE", "missing workload record for linux")

    def test_missing_workload_record(self):
        records = [r for r in synthetic_records() if not (r["suite"] == "workload" and r["os"] == "windows")]
        self.assert_blocked_from_accept(evaluate(records), "NOT_COMPLETE", "missing workload record for windows")

    def test_missing_os(self):
        records = [r for r in synthetic_records() if r["os"] == "linux"]
        self.assert_blocked_from_accept(evaluate(records), "NOT_COMPLETE", "missing fast record for windows")

    def test_missing_and_duplicate_subcase(self):
        records = synthetic_records()
        fast = find(records, "fast", "linux")
        fast["results"] = [r for r in fast["results"] if r["subcase"] != "V-67c"]
        self.assert_blocked_from_accept(evaluate(records), "NOT_COMPLETE", "missing mandatory subcase A-05/V-67c/linux")
        records = synthetic_records()
        fast = find(records, "fast", "windows")
        fast["results"].append(copy.deepcopy(result(fast, "A-06", "A06-R2")))
        self.assert_blocked_from_accept(evaluate(records), "FAIL", "duplicate mandatory subcase A-06/A06-R2/windows")
        records = synthetic_records()
        records.append(copy.deepcopy(find(records, "workload", "linux")))
        self.assert_blocked_from_accept(evaluate(records), "FAIL", "duplicate workload records for linux")

    def test_wrong_sha_and_wrong_recipe_hash(self):
        records = synthetic_records()
        find(records, "workload", "windows")["source_sha"] = "ff" * 20
        self.assert_blocked_from_accept(evaluate(records), "FAIL", "wrong source SHA")
        records = synthetic_records()
        result(find(records, "workload", "linux"), "B-01", "B01-COUNTS")["datasets"]["FULL-A"]["recipe_sha256"] = "0" * 64
        self.assert_blocked_from_accept(evaluate(records), "FAIL", "wrong recipe/dataset identity for profile FULL-A")

    def test_unapproved_threshold_contract(self):
        thresholds = copy.deepcopy(THRESHOLDS)
        thresholds["approval"]["status"] = "PROPOSED"
        out = evaluate(synthetic_records(thresholds=thresholds), thresholds=thresholds)
        self.assertNotIn(out["verdict"], ("ACCEPT", "CONTROL_PASS"))
        self.assertTrue(any("not APPROVED" in p for p in out["problems"]))
        self.assertTrue(any("not the approved contract identity" in p for p in out["problems"]))

    def test_incomplete_sample_count_and_threshold_exceeded(self):
        records = synthetic_records()
        cell = result(find(records, "workload", "linux"), "B-04", "B04-C3")
        cell["samples"] = cell["samples"][:29]
        self.assert_blocked_from_accept(evaluate(records), "NOT_COMPLETE", "incomplete sample count (29 of 30)")
        records = synthetic_records()
        cell = result(find(records, "workload", "windows"), "B-08", "B08-FIRST")
        cell["samples"][3] = 7001.0                                  # T12a windows limit 7000 ms, statistic max
        self.assert_blocked_from_accept(evaluate(records), "FAIL", "T12a max 7001.0 > 7000")

    def test_unauthorized_skip(self):
        records = synthetic_records()
        result(find(records, "fast", "linux"), "C-07", "C-07-after_seal")["outcome"] = "SKIP"
        self.assert_blocked_from_accept(evaluate(records), "FAIL", "prohibited outcome SKIP")
        records = synthetic_records()
        suite = find(records, "fast", "windows")["constituents"]["suite"]
        suite["results"][0].update(outcome="SKIP", detail="Windows NTFS process proof")
        self.assert_blocked_from_accept(evaluate(records), "FAIL", "suite constituent fails the gate policy")

    def test_zero_privacy_coverage(self):
        records = synthetic_records()
        result(find(records, "workload", "linux"), "D-01F", "D01F-COVERAGE")["privacy"]["surfaces"] = {}
        self.assert_blocked_from_accept(evaluate(records), "FAIL", "privacy surface body:health missing")
        records = synthetic_records()
        result(find(records, "fast", "windows"), "D-01", "D01-FXCAN")["privacy"]["stored"]["file_candidate.suffix"] = 0
        self.assert_blocked_from_accept(evaluate(records), "FAIL", "no canaries for file_candidate.suffix")

    def test_partial_catalog_walk(self):
        records = synthetic_records()
        result(find(records, "workload", "windows"), "B-05", "B05-WALK")["walk"].update(pages=249, ids=24900,
                                                                                         unique_ids=24900)
        self.assert_blocked_from_accept(evaluate(records), "FAIL", "partial or inconsistent catalog walk")

    def test_diagnostic_substituted_for_mandatory(self):
        records = synthetic_records()
        fast = find(records, "fast", "linux")
        fast["results"] = [r for r in fast["results"] if r["scenario"] != "C-11"]
        fast["results"].append({"scenario": "C-11X", "subcase": "C-11X", "outcome": "PASS", "evidence_class": "NONE",
                                "profiles": []})
        out = evaluate(records)
        self.assert_blocked_from_accept(out, "FAIL", "diagnostic C-11X substituted for mandatory evidence")
        self.assertTrue(any("missing mandatory subcase C-11/C-11/linux" in p for p in out["problems"]))
        records = synthetic_records()
        work = find(records, "workload", "linux")
        moved = [r for r in work["results"] if r["scenario"] == "B-03"]
        work["results"] = [r for r in work["results"] if r["scenario"] != "B-03"]
        diag = copy.deepcopy(work)
        diag.update(suite="diagnostic", results=moved)
        diag.pop("environment")
        diag["provenance"].update(job_id=99, artifact_id=199)
        records.append(diag)
        out = evaluate(records)
        self.assert_blocked_from_accept(out, "FAIL", "diagnostic record cannot fill mandatory slot B-03/B03-F")
        self.assertTrue(any("missing mandatory subcase B-03/B03-F/linux" in p for p in out["problems"]))

    def test_failed_assertions_hidden_behind_exit_zero(self):
        records = synthetic_records()
        fast = find(records, "fast", "windows")
        result(fast, "A-12", "A12-RETAINED")["outcome"] = "FAIL"
        self.assertEqual(fast["process"]["exit_code"], 0)
        self.assert_blocked_from_accept(evaluate(records), "FAIL", "failed assertions hidden behind process exit 0")
        records = synthetic_records()
        find(records, "workload", "linux")["process"]["assertion_failures"] = 2
        self.assert_blocked_from_accept(evaluate(records), "FAIL", "failed assertions hidden behind process exit 0")
        records = synthetic_records()
        result(find(records, "fast", "linux"), "C-03", "C-03")["assertions"]["PAGE-4-STALE-CURSOR-409"] = "FAIL"
        self.assert_blocked_from_accept(evaluate(records), "FAIL", "assertion PAGE-4-STALE-CURSOR-409 is 'FAIL'")

    def test_wrong_evidence_class_and_blocked(self):
        records = synthetic_records()
        result(find(records, "fast", "linux"), "C-07", "C-07-before_seal")["evidence_class"] = "H-SWITCH"
        self.assert_blocked_from_accept(evaluate(records), "FAIL", "evidence class 'H-SWITCH' != required 'H-REAL'")
        records = synthetic_records()
        result(find(records, "workload", "linux"), "D-08b", "D08B-PROBE")["outcome"] = "BLOCKED"
        self.assert_blocked_from_accept(evaluate(records), "BLOCKED", "D-08b/D08B-PROBE/linux: outcome BLOCKED")


# ------------------------------------------------------------------------------------------------ real CLI controls
def _mut(suite, os_name, scenario=None, sub=None):
    """Decorator-free helper: returns the record or result to mutate."""
    def pick(records):
        record = find(records, suite, os_name)
        return result(record, scenario, sub) if scenario else record
    return pick


def set_path(pick, *path_and_value, delete=False):
    *path, value = path_and_value

    def mutate(records):
        node = pick(records)
        for key in path[:-1]:
            node = node[key]
        if delete:
            del node[path[-1]]
        else:
            node[path[-1]] = value
    return mutate


B03R = _mut("workload", "linux", "B-03", "B03-R")
B03F = _mut("workload", "windows", "B-03", "B03-F")
A13 = _mut("fast", "windows", "A-13", "A13-503")
V67 = _mut("fast", "linux", "A-05", "V-67c")
HEADV67 = _mut("fast", "windows", "A-01", "A01-ERR-V-67c")
C02 = _mut("fast", "linux", "C-02", "C-02")
D01 = _mut("fast", "linux", "D-01", "D01-FXCAN")
D02 = _mut("fast", "windows", "D-02", "D02-ALL")
D10 = _mut("fast", "windows", "D-10", "D10-ALL")
B04 = _mut("workload", "linux", "B-04", "B04-H1")
B02 = _mut("workload", "windows", "B-02", "B02-BUILD-1")
FASTL = _mut("fast", "linux")
FASTW = _mut("fast", "windows")
WORKL = _mut("workload", "linux")


def remove_assertion(pick, name):
    def mutate(records):
        del pick(records)["assertions"][name]
    return mutate


def add_result(pick_record, scenario, sub, **extra):
    def mutate(records):
        record = pick_record(records)
        s = next(x for x in MANIFEST["scenarios"] if x["id"] == scenario)
        c = next(x for x in s["subcases"] if x["id"] == sub)
        record["results"].append({**build_result(s, c, "windows", THRESHOLDS), **extra})
    return mutate


def windows_only_rows_drop(records):
    find(records, "fast", "windows")["constituents"]["windows_only"]["results"].pop()


def contradict_suite_counts(records):
    find(records, "fast", "linux")["constituents"]["suite"]["counts"]["PASS"] += 1


def suite_missing_test(records):
    suite = find(records, "fast", "windows")["constituents"]["suite"]
    suite["results"] = suite["results"][1:]


def chain(*mutations):
    def mutate(records):
        for m in mutations:
            m(records)
    return mutate


class ValidatorCliTests(unittest.TestCase):
    def run_cli(self, records=None, *, attest="auto", files=None, manifest=None, thresholds=None, stale_out=False):
        records = synthetic_records() if records is None else records
        with tempfile.TemporaryDirectory(prefix="toolvault-c4-acc-") as temp:
            temp = Path(temp)
            paths = []
            for n, record in enumerate(records):
                path = temp / f"record-{n}.json"
                path.write_bytes(record_bytes(record))
                paths.append(str(path))
            for name, raw in (files or {}).items():
                (temp / name).write_bytes(raw)
                paths.append(str(temp / name))
            args = [sys.executable, "-B", str(CI / "toolvault_c4_acceptance.py"), "--expected-sha", SHA]
            att = attestation(records) if attest == "auto" else attest
            if att is not None:
                (temp / "attestation.json").write_bytes(att if isinstance(att, bytes) else json.dumps(att).encode())
                args += ["--attestation", str(temp / "attestation.json")]
            for flag, doc in (("--manifest", manifest), ("--thresholds", thresholds)):
                if doc is not None:
                    (temp / flag[2:]).write_bytes(doc if isinstance(doc, bytes) else json.dumps(doc).encode())
                    args += [flag, str(temp / flag[2:])]
            out = temp / "verdict.json"
            if stale_out:
                out.write_text(json.dumps({"verdict": "ACCEPT", "problems": []}), encoding="utf-8")
            process = subprocess.run([*args, "--out", str(out), *paths], cwd=ROOT, capture_output=True, text=True,
                                     timeout=180)
            return process.returncode, json.loads(out.read_text(encoding="utf-8"))

    def run_controls(self, cases):
        for name, mutate, verdict, fragment in cases:
            with self.subTest(name):
                records = synthetic_records()
                mutate(records)
                code, out = self.run_cli(records)
                self.assertEqual((code, out["verdict"]), (1, verdict), out["problems"][:4])
                self.assertTrue(any(fragment in p for p in out["problems"]), (fragment, out["problems"][:4]))

    def test_cli_exit_codes(self):
        code, verdict = self.run_cli()
        self.assertEqual((code, verdict["verdict"]), (3, "CONTROL_PASS"))
        self.assertEqual(verdict["attestation"], "synthetic")
        code, verdict = self.run_cli([r for r in synthetic_records() if r["suite"] == "fast"])
        self.assertEqual((code, verdict["verdict"]), (1, "NOT_COMPLETE"))
        code, verdict = self.run_cli([])
        self.assertEqual((code, verdict["verdict"]), (1, "NOT_COMPLETE"))
        code, verdict = self.run_cli(attest=None)
        self.assertEqual((code, verdict["verdict"]), (1, "NOT_COMPLETE"))
        self.assertIn("INCOMPLETE: artifacts not externally authenticated: no attestation supplied", verdict["problems"])

    def test_cli_task_a_binding_controls(self):
        self.run_controls([
            ("swapped class B03-R", set_path(B03R, "evidence_class", "H-SWITCH"), "FAIL",
             "B-03/B03-R/linux: evidence class 'H-SWITCH' != required 'H-REAL'"),
            ("absent class", set_path(B03F, "evidence_class", None, delete=True), "FAIL",
             "B-03/B03-F/windows: evidence class None != required 'H-SWITCH'"),
            ("H-SWITCH for H-REAL 503", set_path(A13, "evidence_class", "H-SWITCH"), "FAIL",
             "A-13/A13-503/windows: evidence class 'H-SWITCH'"),
            ("H-SWITCH for 503 vector", set_path(V67, "evidence_class", "H-SWITCH"), "FAIL",
             "A-05/V-67c/linux: evidence class 'H-SWITCH'"),
            ("H-SWITCH for 503 HEAD twin", set_path(HEADV67, "evidence_class", "H-SWITCH"), "FAIL",
             "A-01/A01-ERR-V-67c/windows: evidence class 'H-SWITCH'"),
            ("wrong profile", set_path(B03R, "profiles", ["W-OBS-B"]), "FAIL", "profiles ['W-OBS-B'] != required"),
            ("missing profile", set_path(B03F, "profiles", None, delete=True), "FAIL", "profiles None != required"),
            ("LEAN for FULL", chain(set_path(B03F, "profiles", ["LEAN"]),
                                    lambda rs: B03F(rs)["datasets"].update(LEAN=B03F(rs)["datasets"].pop("FULL-A"))),
             "FAIL", "profiles ['LEAN'] != required ['FULL-A']"),
            ("wrong dataset identity", set_path(B03R, "datasets", "W-OBS-25K", "dataset_sha256",
                                                MANIFEST["profiles"]["W-OBS-25K"]["recipe_sha256"]),
             "FAIL", "wrong recipe/dataset identity for profile W-OBS-25K"),
            ("inconsistent datasets", set_path(B04, "datasets", "FULL-A", "dataset_sha256", "ab" * 32), "FAIL",
             "profile FULL-A has inconsistent dataset identities on linux"),
        ])

    def test_cli_task_b_constituent_and_provenance_controls(self):
        self.run_controls([
            ("A15 PASS without constituents", set_path(FASTL, "constituents", None, delete=True), "NOT_COMPLETE",
             "fast constituent evidence missing"),
            ("missing JS", set_path(FASTW, "constituents", "js", None, delete=True), "NOT_COMPLETE",
             "constituent js missing"),
            ("JS 45/46", set_path(FASTL, "constituents", "js", "pass", 45), "FAIL", "JavaScript constituent is not 46/46"),
            ("HTTP 23/24", set_path(FASTW, "constituents", "http", "counts", {"PASS": 23, "FAIL": 1}), "FAIL",
             "HTTP constituent is not"),
            ("fixtures FAIL", set_path(FASTL, "constituents", "fixtures", "verdict", "FAIL"), "FAIL",
             "fixtures constituent is not a complete PASS"),
            ("missing Windows-only", set_path(FASTW, "constituents", "windows_only", None, delete=True),
             "NOT_COMPLETE", "constituent windows_only missing"),
            ("Windows-only 31/32", windows_only_rows_drop, "FAIL", "Windows-only constituent is not 32/32"),
            ("Windows-only on Linux", lambda rs: FASTL(rs)["constituents"].update(
                windows_only=copy.deepcopy(FASTW(rs)["constituents"]["windows_only"])), "FAIL",
             "inapplicable constituent windows_only on linux"),
            ("contradictory nested counts", contradict_suite_counts, "FAIL",
             "suite constituent summary/counts contradict its raw rows"),
            ("suite missing required test", suite_missing_test, "FAIL", "suite constituent fails the gate policy"),
            ("nested wrong SHA", set_path(FASTW, "constituents", "http", "environment", "head", "ee" * 20), "FAIL",
             "constituent http environment contradicts SHA/OS/run"),
            ("nested wrong OS", set_path(FASTL, "constituents", "fixtures", "environment", "platform", "Windows-11"),
             "FAIL", "constituent fixtures environment contradicts SHA/OS/run"),
            ("nested wrong run", set_path(FASTL, "constituents", "suite", "environment", "github_run", "7"), "FAIL",
             "constituent suite environment contradicts SHA/OS/run"),
            ("rerun attempt", set_path(FASTW, "provenance", "run_attempt", 2), "FAIL",
             "run attempt 2 is not a permitted acceptance attempt"),
            ("different runs", set_path(FASTW, "provenance", "run_id", 1002), "FAIL",
             "fast records come from different workflow runs"),
            ("shared job", set_path(WORKL, "provenance", "job_id", 11), "FAIL", "records share a provenance job_id"),
            ("bool run id", set_path(WORKL, "provenance", "run_id", True), "FAIL",
             "artifact provenance run_id has an invalid type/value"),
            ("missing runner environment", set_path(WORKL, "environment", "vcpu", None, delete=True), "NOT_COMPLETE",
             "runner environment field vcpu missing"),
            ("wrong runner class", set_path(WORKL, "environment", "runner_class", "self-hosted-fast"), "FAIL",
             "differs from the approved class"),
        ])

    def test_cli_attestation_controls(self):
        records = synthetic_records()
        cases = []
        att = attestation(records)
        att["artifacts"][0]["job_conclusion"] = "failure"
        cases.append(("failed job", att, "attested job conclusion 'failure' is not success"))
        att = attestation(records)
        att["artifacts"][1]["files"]["c4-evidence.json"] = "0" * 64
        cases.append(("record bytes not attested", att, "record bytes are not a file of the attested artifact"))
        att = attestation(records)
        att["artifacts"][2]["artifact_digest"] = "sha256:" + "1" * 64
        cases.append(("self-declared digest", att, "provenance does not match exactly one attested artifact"))
        att = attestation(records, synthetic=False)
        att["method"] = "operator-says-so"
        cases.append(("unknown method", att, "must use method github-api-download-sha256"))
        att = attestation(records)
        att["source_sha"] = "ee" * 20
        cases.append(("attestation SHA", att, "attestation source SHA differs"))
        for name, att, fragment in cases:
            with self.subTest(name):
                code, out = self.run_cli(records, attest=att)
                self.assertEqual((code, out["verdict"]), (1, "FAIL"), out["problems"][:4])
                self.assertTrue(any(fragment in p for p in out["problems"]), (fragment, out["problems"][:4]))

    def test_cli_task_c_assertion_and_schedule_controls(self):
        self.run_controls([
            ("missing LOAD-NEXT-7", remove_assertion(_mut("fast", "linux", "A-11", "A11-JOURNEY"), "LOAD-NEXT-7"),
             "FAIL", "A-11/A11-JOURNEY/linux: missing mandatory assertion LOAD-NEXT-7"),
            ("missing A02 header", remove_assertion(_mut("fast", "windows", "A-02", "A02-HSWITCH"), "A02-413-CSP"),
             "FAIL", "missing mandatory assertion A02-413-CSP"),
            ("missing A08 manifest", remove_assertion(_mut("fast", "linux", "A-08", "A08-HREAL"), "MANIFEST-AFTER"),
             "FAIL", "missing mandatory assertion MANIFEST-AFTER"),
            ("missing C-04 check", remove_assertion(_mut("fast", "windows", "C-04", "C-04"), "EVIDENCE-STALE-CURSOR-409"),
             "FAIL", "missing mandatory assertion EVIDENCE-STALE-CURSOR-409"),
            ("missing D04 census", remove_assertion(_mut("fast", "linux", "D-04", "D04-HREAL"), "CODE-CENSUS"),
             "FAIL", "missing mandatory assertion CODE-CENSUS"),
            ("no assertion evidence", set_path(_mut("fast", "linux", "C-03", "C-03"), "assertions", None, delete=True),
             "FAIL", "C-03/C-03/linux: mandatory assertion evidence missing"),
            ("C-02 399 records", set_path(C02, "schedule", "records", 399), "FAIL", "schedule 399 of 400 records"),
            ("C-02 worker exception", set_path(C02, "schedule", "worker_exceptions", 1), "FAIL",
             "schedule worker exceptions 1"),
            ("C-02 switch schedule", lambda rs: C02(rs)["schedule"]["switch_sequence"].reverse(), "FAIL",
             "switch schedule differs"),
            ("C-02 foreign revision", lambda rs: C02(rs)["schedule"]["revisions_seen"].append("ab" * 32), "FAIL",
             "observed a revision outside the approved set"),
            ("C-02 A equals A2 revision", lambda rs: C02(rs)["schedule"]["revisions"].update(
                A2=C02(rs)["schedule"]["revisions"]["A"]), "FAIL", "not the approved distinct set"),
            ("C-02 open pins", set_path(C02, "schedule", "open_pins_end", 2), "FAIL", "schedule 2 pins not released"),
            ("C-02 status census", set_path(C02, "schedule", "statuses", {"200": 399, "500": 1}), "FAIL",
             "status census"),
        ])

    def test_cli_task_d_privacy_controls(self):
        self.run_controls([
            ("planted hit", set_path(D01, "privacy", "hits", 1), "FAIL", "hidden canary disclosed (1 hits)"),
            ("delete one surface", lambda rs: D01(rs)["privacy"]["surfaces"].pop("headers:detail"), "FAIL",
             "privacy surface headers:detail missing"),
            ("generic unused surface", set_path(D01, "privacy", "surfaces", {"unused": {"items": 0, "bytes": 1}}),
             "FAIL", "unexpected privacy surface unused"),
            ("zero-item surface", set_path(D10, "privacy", "surfaces", "dom:attributes", {"items": 0, "bytes": 10}),
             "FAIL", "privacy surface dom:attributes missing or with zero coverage"),
            ("D-10 console missing", lambda rs: D10(rs)["privacy"]["surfaces"].pop("console"), "FAIL",
             "privacy surface console missing"),
            ("wrong public control", set_path(D01, "privacy", "public_control", "field", "tool_family.description"),
             "FAIL", "designated public control tool_family.display_name not observed"),
            ("dynamic sentinel missing", lambda rs: D02(rs)["privacy"]["dynamic_sentinels"].pop("generation_id"),
             "FAIL", "dynamic sentinel generation_id not registered"),
            ("stored census zero", set_path(D02, "privacy", "stored", "file_candidate.mtime_ns", 0), "FAIL",
             "no canaries for file_candidate.mtime_ns"),
            ("self-control", set_path(D10, "privacy", "self_control", "FAIL"), "FAIL", "self-control did not PASS"),
        ])

    def test_cli_task_e_numeric_controls(self):
        def sample(i, value):
            return lambda rs: B04(rs)["samples"].__setitem__(i, value)
        self.run_controls([
            ("negative duration", sample(0, -1.0), "FAIL", "samples contain negative"),
            ("boolean sample", sample(1, True), "FAIL", "samples contain negative, non-finite, boolean"),
            ("string sample", sample(2, "5"), "FAIL", "non-numeric"),
            ("61-second sample under p95", sample(5, 61000.0), "FAIL", "sample 61000.0 exceeds hard STOP 60000 ms"),
            ("fractional bytes", set_path(B02, "values", "T2", "value", 1.5), "FAIL", "T2 value 1.5 is negative"),
            ("bool value", set_path(B02, "values", "T1", "value", False), "FAIL", "T1 value False"),
            ("negative value", set_path(B02, "values", "T1", "value", -3), "FAIL", "T1 value -3"),
            ("over STOP value", set_path(B02, "values", "T1", "value", 1801), "FAIL", "T1 1801 exceeds hard STOP 1800"),
            ("unknown numeric key", set_path(B02, "values", "T99", {"value": 1, "unit": "s"}), "FAIL",
             "unknown numeric key T99"),
            ("extra value field", set_path(B02, "values", "T1", "p50", 1), "FAIL", "T1 has unknown keys ['p50']"),
            ("fractional JSON bound", set_path(B04, "max_json_body_bytes", 1000.5), "FAIL",
             "max JSON body size 1000.5 is not a positive integer"),
            ("bool warmup", set_path(B04, "warmup", True), "NOT_COMPLETE", "warm-up count True != 3"),
        ])
        nonfinite = synthetic_records()
        raw = record_bytes(find(nonfinite, "workload", "linux")).replace(b'"samples": [1.0,', b'"samples": [NaN,', 1)
        for name, blob, fragment in (("NaN", raw, "non-standard JSON constant NaN"),
                                     ("Infinity", raw.replace(b"NaN", b"Infinity"), "non-standard JSON constant Infinity"),
                                     ("1e999", raw.replace(b"NaN", b"1e999"), "non-finite JSON number 1e999")):
            with self.subTest(name):
                records = [r for r in nonfinite if not (r["suite"] == "workload" and r["os"] == "linux")]
                code, out = self.run_cli(records, files={"nonfinite.json": blob})
                self.assertEqual((code, out["verdict"]), (1, "FAIL"))
                self.assertTrue(any(fragment in p for p in out["problems"]), out["problems"])

    def test_cli_task_f_raw_and_schema_controls(self):
        self.run_controls([
            ("Windows-only subcase in Linux record", add_result(FASTL, "C-09", "C-09b-W"), "FAIL",
             "inapplicable result C-09/C-09b-W in a linux record"),
            ("XFAIL anywhere", add_result(FASTL, "C-09", "C-09b-W", outcome="XFAIL"), "FAIL",
             "prohibited outcome XFAIL"),
            ("XPASS", set_path(_mut("fast", "windows", "A-06", "A06-N1"), "outcome", "XPASS"), "FAIL",
             "prohibited outcome XPASS"),
            ("unknown outcome", set_path(_mut("fast", "linux", "A-06", "A06-N1"), "outcome", "PASSED"), "FAIL",
             "unknown outcome 'PASSED'"),
            ("unknown result key", set_path(_mut("fast", "linux", "A-06", "A06-N2"), "outcome_override", "PASS"),
             "FAIL", "unknown result keys ['outcome_override']"),
            ("workload result in fast record", add_result(FASTW, "B-03", "B03-F"), "FAIL",
             "belongs to the workload suite, not fast"),
            ("alias result", lambda rs: FASTL(rs)["results"].append({"scenario": "D-05", "subcase": "S01",
                                                                    "outcome": "PASS"}), "FAIL",
             "result for unknown scenario/subcase ('D-05', 'S01')"),
        ])
        # duplicate keys, malformed JSON, schema mutation: always a fresh FAIL replacing a stale ACCEPT file
        good = record_bytes(find(synthetic_records(), "fast", "linux"))
        dup = good.replace(b'"outcome": "PASS"', b'"outcome": "FAIL", "outcome": "PASS"', 1)
        others = [r for r in synthetic_records() if not (r["suite"] == "fast" and r["os"] == "linux")]
        for name, files, fragment in (("duplicate key", {"dup.json": dup}, "duplicate JSON key 'outcome'"),
                                      ("truncated JSON", {"cut.json": good[:-40]}, "malformed JSON")):
            with self.subTest(name):
                code, out = self.run_cli(others, files=files, stale_out=True)
                self.assertEqual((code, out["verdict"]), (1, "FAIL"))
                self.assertTrue(any(fragment in p for p in out["problems"]), out["problems"])
        manifest = copy.deepcopy(MANIFEST)
        next(s for s in manifest["scenarios"] if s["id"] == "D-05")["satisfied_by"] = "D-05"
        records = synthetic_records(manifest=manifest)
        code, out = self.run_cli(records, manifest=manifest, stale_out=True)
        self.assertEqual((code, out["verdict"]), (1, "FAIL"))
        self.assertTrue(any("alias D-05 -> D-05 is cyclic or chained" in p for p in out["problems"]))
        self.assertTrue(any("manifest is not the approved contract identity" in p for p in out["problems"]))
        code, out = self.run_cli(manifest=b'{"manifest": "toolvault-c4-acceptance", "version": 2, "version": 1}',
                                 stale_out=True)
        self.assertEqual((code, out["verdict"]), (1, "FAIL"))
        self.assertTrue(any("duplicate JSON key 'version'" in p for p in out["problems"]))
        code, out = self.run_cli(manifest=b"[]", stale_out=True)
        self.assertEqual((code, out["verdict"]), (1, "FAIL"))
        self.assertTrue(any("malformed input" in p for p in out["problems"]))


if __name__ == "__main__":
    unittest.main()
