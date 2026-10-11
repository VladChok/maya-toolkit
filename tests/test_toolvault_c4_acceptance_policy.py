"""C.4-I0 policy tests for the aggregate acceptance validator, the mandatory manifest and the threshold contract.

A synthetic, internally complete evidence set (no workload, no measurements of the product) is the passing control;
each §7 negative control mutates one aspect and must prevent ACCEPT. The real CLI is exercised for exit codes."""
import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CI = ROOT / "tools" / "ci"
_spec = importlib.util.spec_from_file_location("toolvault_c4_acceptance", CI / "toolvault_c4_acceptance.py")
acc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(acc)

MANIFEST = json.loads((CI / "toolvault_c4_manifest.v1.json").read_text(encoding="utf-8"))
THRESHOLDS = json.loads((CI / "toolvault_c4_thresholds.v1.json").read_text(encoding="utf-8"))
SHA = "c4" * 20
DESIGN_LIMITS = {  # independent copy of design §5.1 (linux, windows); units as in the contract
    "T1": (120, 180), "T2": (96 * 2**20, 96 * 2**20), "T3-F": (1500, 2500), "T3-R": (3000, 4500),
    "T4": (2000, 3000), "T5": (2500, 3500), "T6": (2000, 3000), "T7": (600, 900),
    "T8": (512 * 2**20, 512 * 2**20), "T9": (262144, 262144), "T10": (180, 240), "T10-RB": (180, 240),
    "T11": (64 * 2**20, 64 * 2**20), "T12a": (5000, 7000), "T12b": (3000, 5000),
}


def synthetic_records(manifest=MANIFEST, thresholds=THRESHOLDS, sha=SHA):
    """A complete, passing evidence set for both OSes (synthetic values well inside every limit)."""
    records = []
    for suite in ("fast", "workload"):
        for os_name in manifest["os"]:
            results = []
            for s in manifest["scenarios"]:
                if s["kind"] != "mandatory" or s["suite"] != suite or s.get("satisfied_by"):
                    continue
                for c in s["subcases"]:
                    if os_name not in c["os"]:
                        continue
                    r = {"scenario": s["id"], "subcase": c["id"], "outcome": "PASS",
                         "evidence_class": (s["evidence_classes"] or [None])[0]}
                    if c.get("samples"):
                        unit = thresholds["metrics"][c["metric"]]["unit"]
                        r.update(samples=[1.0 + n / 100 for n in range(c["samples"]["timed"])],
                                 warmup=c["samples"]["warmup"], unit=unit)
                    if c.get("values"):
                        r["values"] = {m: {"value": 1, "unit": thresholds["metrics"][m]["unit"]} for m in c["values"]}
                    if c.get("json_bound"):
                        r["max_json_body_bytes"] = 57344
                    if c.get("walk"):
                        r["walk"] = {"pages": 250, "ids": 25000, "unique_ids": 25000, "ordered": True,
                                     "terminal": True, "revision_stable": True}
                    if c.get("records"):
                        r.update(records=c["records"], worker_exceptions=0)
                    if c.get("privacy"):
                        r["privacy"] = {"stored": {f: 3 for f in manifest["hidden_canary_fields"]},
                                        "surfaces": {"http": {"items": 10, "bytes": 4096}}, "hits": 0,
                                        "public_found": {"tool_family.description": 2}}
                    results.append(r)
            record = {"record": "toolvault-c4-evidence", "version": 1, "suite": suite, "os": os_name,
                      "source_sha": sha, "manifest_version": 1, "manifest_sha256": acc.canonical_sha256(manifest),
                      "thresholds_version": 1, "thresholds_sha256": acc.canonical_sha256(thresholds),
                      "provenance": {"run_id": 1, "run_attempt": 1, "job_id": 2, "artifact_id": 3,
                                     "artifact_digest": "sha256:" + "0" * 64},
                      "process": {"exit_code": 0, "assertion_failures": 0}, "results": results}
            if suite == "fast":
                skipped = 32 if os_name == "linux" else 0
                record["gate"] = {"verdict": "PASS", "problems": [], "inventory": {
                    "inventory_version": 3, "skipped": skipped, "approved_windows_only_skips": skipped,
                    "skipped_by_kind": {"test": 32} if skipped else {}}}
            else:
                record["recipes"] = {n: p["recipe_sha256"] for n, p in manifest["profiles"].items() if p["mandatory"]}
            records.append(record)
    return records


def find(records, suite, os_name):
    return next(r for r in records if r["suite"] == suite and r["os"] == os_name)


def result(record, scenario, subcase):
    return next(r for r in record["results"] if r["scenario"] == scenario and r["subcase"] == subcase)


class ContractIntegrityTests(unittest.TestCase):
    def test_manifest_counts_and_identity(self):
        self.assertEqual((MANIFEST["manifest"], MANIFEST["version"]), ("toolvault-c4-acceptance", 1))
        self.assertEqual(MANIFEST["design"]["commit"], "12f364b71aa4e9b094722460a837a8d55c6bf3fe")
        by = {s["id"]: s for s in MANIFEST["scenarios"]}
        counts = {k: len(by[k]["subcases"]) for k in MANIFEST["vector_subcases"]["by_scenario"]}
        self.assertEqual(counts, {"A-05": 75, "A-06": 7, "A-01": 86, "A-07": 9, "A-09": 36, "D-03": 44,
                                  "D-06": 58, "D-07": 14})
        self.assertEqual(sum(counts.values()), 329)
        self.assertEqual(MANIFEST["vector_subcases"]["per_os"], 329)
        self.assertEqual(by["D-05"]["satisfied_by"], "A-09")
        self.assertEqual([c["os"] for c in by["C-09"]["subcases"]], [["linux", "windows"], ["linux"], ["windows"]])
        self.assertEqual(acc.Evaluation().verdict(), "ACCEPT")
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

    def test_threshold_contract_matches_design_and_approval(self):
        self.assertEqual(THRESHOLDS["approval"]["status"], "APPROVED")
        self.assertEqual((THRESHOLDS["approval"]["approved_by"], THRESHOLDS["approval"]["authority"]),
                         ("FRIDAY", "C.4-I0"))
        limits = {k: (v["limit"]["linux"], v["limit"]["windows"]) for k, v in THRESHOLDS["metrics"].items()}
        self.assertEqual(limits, DESIGN_LIMITS)
        self.assertEqual(THRESHOLDS["metrics"]["T9"]["kind"], "product_bound")
        self.assertTrue(all(v["kind"] == "performance_target" for k, v in THRESHOLDS["metrics"].items() if k != "T9"))
        self.assertEqual(acc.statistic([float(n) for n in range(30, 0, -1)], "p95"), 29.0)
        with self.assertRaises(ValueError):
            acc.statistic([1.0] * 29, "p95")


class ValidatorControls(unittest.TestCase):
    def evaluate(self, records, manifest=MANIFEST, thresholds=THRESHOLDS, sha=SHA):
        return acc.evaluate(manifest, thresholds, records, sha)

    def assert_blocked_from_accept(self, out, verdict, fragment):
        self.assertEqual(out["verdict"], verdict, out["problems"][:5])
        self.assertTrue(any(fragment in p for p in out["problems"]), (fragment, out["problems"][:5]))

    def test_positive_synthetic_control_accepts(self):
        out = self.evaluate(synthetic_records())
        self.assertEqual((out["verdict"], out["problems"]), ("ACCEPT", []))

    def test_fast_records_alone_never_accept(self):
        records = [r for r in synthetic_records() if r["suite"] == "fast"]
        self.assert_blocked_from_accept(self.evaluate(records), "NOT_COMPLETE", "missing workload record for linux")

    def test_missing_workload_record(self):
        records = [r for r in synthetic_records() if not (r["suite"] == "workload" and r["os"] == "windows")]
        self.assert_blocked_from_accept(self.evaluate(records), "NOT_COMPLETE", "missing workload record for windows")

    def test_missing_os(self):
        records = [r for r in synthetic_records() if r["os"] == "linux"]
        out = self.evaluate(records)
        self.assert_blocked_from_accept(out, "NOT_COMPLETE", "missing fast record for windows")

    def test_missing_and_duplicate_subcase(self):
        records = synthetic_records()
        fast = find(records, "fast", "linux")
        fast["results"] = [r for r in fast["results"] if r["subcase"] != "V-67c"]
        self.assert_blocked_from_accept(self.evaluate(records), "NOT_COMPLETE", "missing mandatory subcase A-05/V-67c/linux")
        records = synthetic_records()
        fast = find(records, "fast", "windows")
        fast["results"].append(copy.deepcopy(result(fast, "A-06", "A06-R2")))
        self.assert_blocked_from_accept(self.evaluate(records), "FAIL", "duplicate mandatory subcase A-06/A06-R2/windows")
        records = synthetic_records()
        records.append(copy.deepcopy(find(records, "workload", "linux")))
        self.assert_blocked_from_accept(self.evaluate(records), "FAIL", "duplicate workload records for linux")

    def test_wrong_sha_and_wrong_recipe_hash(self):
        records = synthetic_records()
        find(records, "workload", "windows")["source_sha"] = "ff" * 20
        self.assert_blocked_from_accept(self.evaluate(records), "FAIL", "wrong source SHA")
        records = synthetic_records()
        find(records, "workload", "linux")["recipes"]["FULL-A"] = "0" * 64
        self.assert_blocked_from_accept(self.evaluate(records), "FAIL", "wrong or missing recipe hash for FULL-A")

    def test_unapproved_threshold_contract(self):
        thresholds = copy.deepcopy(THRESHOLDS)
        thresholds["approval"]["status"] = "PROPOSED"
        out = self.evaluate(synthetic_records(thresholds=thresholds), thresholds=thresholds)
        self.assert_blocked_from_accept(out, "NOT_COMPLETE", "not APPROVED")

    def test_incomplete_sample_count_and_threshold_exceeded(self):
        records = synthetic_records()
        cell = result(find(records, "workload", "linux"), "B-04", "B04-C3")
        cell["samples"] = cell["samples"][:29]
        self.assert_blocked_from_accept(self.evaluate(records), "NOT_COMPLETE", "incomplete sample count (29 of 30)")
        records = synthetic_records()
        cell = result(find(records, "workload", "windows"), "B-08", "B08-FIRST")
        cell["samples"][3] = 7001.0                                  # T12a windows limit 7000 ms, statistic max
        self.assert_blocked_from_accept(self.evaluate(records), "FAIL", "T12a max 7001.0 > 7000")

    def test_unauthorized_skip(self):
        records = synthetic_records()
        result(find(records, "fast", "linux"), "C-07", "C-07-after_seal")["outcome"] = "SKIP"
        self.assert_blocked_from_accept(self.evaluate(records), "FAIL", "unauthorized SKIP")
        records = synthetic_records()
        find(records, "fast", "windows")["gate"]["inventory"].update(skipped=1, skipped_by_kind={"fixture": 1})
        self.assert_blocked_from_accept(self.evaluate(records), "FAIL", "unauthorized SKIP in the fast gate")

    def test_zero_privacy_coverage(self):
        records = synthetic_records()
        result(find(records, "workload", "linux"), "D-01F", "D01F-COVERAGE")["privacy"]["surfaces"] = {}
        self.assert_blocked_from_accept(self.evaluate(records), "FAIL", "zero or incomplete privacy-scan coverage")
        records = synthetic_records()
        result(find(records, "fast", "windows"), "D-01", "D01-FXCAN")["privacy"]["stored"]["file_candidate.suffix"] = 0
        self.assert_blocked_from_accept(self.evaluate(records), "FAIL", "zero or incomplete privacy-scan coverage")

    def test_partial_catalog_walk(self):
        records = synthetic_records()
        result(find(records, "workload", "windows"), "B-05", "B05-WALK")["walk"].update(pages=249, ids=24900,
                                                                                         unique_ids=24900)
        self.assert_blocked_from_accept(self.evaluate(records), "FAIL", "partial or inconsistent catalog walk")

    def test_diagnostic_substituted_for_mandatory(self):
        records = synthetic_records()
        fast = find(records, "fast", "linux")
        fast["results"] = [r for r in fast["results"] if r["scenario"] != "C-11"]
        fast["results"].append({"scenario": "C-11X", "subcase": "C-11X", "outcome": "PASS", "evidence_class": "H-REAL"})
        out = self.evaluate(records)
        self.assert_blocked_from_accept(out, "FAIL", "diagnostic C-11X substituted for mandatory evidence")
        self.assertTrue(any("missing mandatory subcase C-11/C-11/linux" in p for p in out["problems"]))
        records = synthetic_records()
        work = find(records, "workload", "linux")
        moved = [r for r in work["results"] if r["scenario"] == "B-03"]
        work["results"] = [r for r in work["results"] if r["scenario"] != "B-03"]
        diag = copy.deepcopy(work)
        diag.update(suite="diagnostic", results=moved)
        records.append(diag)
        self.assert_blocked_from_accept(self.evaluate(records), "NOT_COMPLETE", "missing mandatory subcase B-03/B03-F/linux")

    def test_failed_assertions_hidden_behind_exit_zero(self):
        records = synthetic_records()
        fast = find(records, "fast", "windows")
        result(fast, "A-12", "A12-RETAINED")["outcome"] = "FAIL"
        self.assertEqual(fast["process"]["exit_code"], 0)
        self.assert_blocked_from_accept(self.evaluate(records), "FAIL", "failed assertions hidden behind process exit 0")
        records = synthetic_records()
        find(records, "workload", "linux")["process"]["assertion_failures"] = 2
        self.assert_blocked_from_accept(self.evaluate(records), "FAIL", "failed assertions hidden behind process exit 0")

    def test_wrong_evidence_class_and_blocked(self):
        records = synthetic_records()
        result(find(records, "fast", "linux"), "C-07", "C-07-before_seal")["evidence_class"] = "H-SWITCH"
        self.assert_blocked_from_accept(self.evaluate(records), "FAIL", "evidence class 'H-SWITCH' not in ['H-REAL']")
        records = synthetic_records()
        result(find(records, "workload", "linux"), "D-08b", "D08B-PROBE")["outcome"] = "BLOCKED"
        self.assert_blocked_from_accept(self.evaluate(records), "BLOCKED", "D-08b/D08B-PROBE/linux: outcome BLOCKED")


class ValidatorCliTests(unittest.TestCase):
    def run_cli(self, records):
        with tempfile.TemporaryDirectory(prefix="toolvault-c4-acc-") as temp:
            paths = []
            for n, record in enumerate(records):
                path = Path(temp) / f"record-{n}.json"
                path.write_text(json.dumps(record), encoding="utf-8")
                paths.append(str(path))
            out = Path(temp) / "verdict.json"
            process = subprocess.run([sys.executable, "-B", str(CI / "toolvault_c4_acceptance.py"),
                                      "--expected-sha", SHA, "--out", str(out), *paths],
                                     cwd=ROOT, capture_output=True, text=True, timeout=120)
            return process.returncode, json.loads(out.read_text(encoding="utf-8"))

    def test_cli_exit_codes(self):
        code, verdict = self.run_cli(synthetic_records())
        self.assertEqual((code, verdict["verdict"]), (0, "ACCEPT"))
        code, verdict = self.run_cli([r for r in synthetic_records() if r["suite"] == "fast"])
        self.assertEqual((code, verdict["verdict"]), (1, "NOT_COMPLETE"))
        code, verdict = self.run_cli([])
        self.assertEqual((code, verdict["verdict"]), (1, "NOT_COMPLETE"))


if __name__ == "__main__":
    unittest.main()
