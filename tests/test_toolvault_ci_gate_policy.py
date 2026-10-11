"""W3.1 CI gate policy tests (W3-A1-01 XFAIL enforcement, W3-A1-02 required-test inventory).

Pure policy checks run against the real, versioned inventory. End-to-end negative controls run the real gate CLI
on disposable synthetic unittest modules and assert its exit status and JSON verdict. No product code is involved.
"""
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE_PATH = ROOT / "tools" / "ci" / "toolvault_ci_gate.py"
_spec = importlib.util.spec_from_file_location("toolvault_ci_gate", GATE_PATH)
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

ABI, NTFS = "Windows ABI requires Windows", "Windows NTFS process proof"


def rows_for(inventory, platform_name, prefix=""):
    """Rows exactly as a correct run would record them."""
    windows_only = set(inventory["_windows_only"])
    rows = []
    for test_id in inventory["required"]:
        skip = platform_name == "linux" and test_id in windows_only
        reason = (ABI if "DirectoryBufferParser" in test_id else NTFS) if skip else ""
        rows.append({"id": prefix + test_id, "outcome": "SKIP" if skip else "PASS", "detail": reason})
    return rows


def set_outcome(rows, test_id, outcome, detail=""):
    for row in rows:
        if gate.normalize(row["id"]) == test_id:
            row["outcome"], row["detail"] = outcome, detail
            return rows
    raise AssertionError(test_id)


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.inventory = gate.load_inventory()

    def test_seeded_inventory_and_confirmed_partition(self):
        inv = self.inventory
        self.assertEqual(inv["version"], 1)
        self.assertEqual(inv["seeded_from"]["commit"], "81bd68b3aaf37c38207733fd09eb37efcc6ee635")
        self.assertEqual(len(inv["required"]), 254)
        walker, store = inv["windows_only"]["handle_walker"], inv["windows_only"]["generation_store"]
        self.assertEqual((len(walker), len(store)), (19, 13))
        self.assertTrue(all(i.startswith("test_toolvault_windows_handle_walk.") for i in walker))
        self.assertTrue(all(i.startswith("test_toolvault_generation_store.") for i in store))
        self.assertEqual(sum("DirectoryBufferParserTests" in i for i in walker), 6)
        self.assertEqual(len(inv["_browser"]), 77)

    def test_tampered_inventory_is_rejected(self):
        base = json.loads(gate.DEFAULT_INVENTORY.read_text(encoding="utf-8"))
        cases = {
            "unreviewed edit": lambda d: d["required"].append("test_zz.Z.test_z"),
            "partition 18+14": lambda d: d["windows_only"]["generation_store"].append(
                d["windows_only"]["handle_walker"].pop()),
            "unsorted": lambda d: d["required"].reverse(),
            "prefixed id": lambda d: d["required"].__setitem__(0, "tests." + d["required"][0]),
        }
        for name, mutate in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                data = json.loads(json.dumps(base))
                mutate(data)
                path = Path(temp) / "inventory.json"
                path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(gate.InventoryError):
                    gate.load_inventory(path)


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.inventory = gate.load_inventory()

    def check(self, rows, platform_name):
        return gate.evaluate_suite(rows, platform_name, self.inventory)[0]

    def test_correct_runs_pass_with_either_id_prefix(self):
        for platform_name in ("linux", "windows"):
            for prefix in ("", "tests."):
                with self.subTest(platform=platform_name, prefix=prefix):
                    self.assertEqual(self.check(rows_for(self.inventory, platform_name, prefix), platform_name), [])

    def test_reviewed_additions_are_allowed(self):
        rows = rows_for(self.inventory, "windows") + [{"id": "test_new_module.New.test_extra", "outcome": "PASS",
                                                       "detail": ""}]
        problems, summary = gate.evaluate_suite(rows, "windows", self.inventory)
        self.assertEqual(problems, [])
        self.assertEqual(summary["additions"], ["test_new_module.New.test_extra"])

    def test_control_1_xfail_and_other_bad_outcomes_fail(self):
        target = "test_toolvault_read_api.RegistryHTTPTests.test_static_routes_match_once_decoded_path_only"
        for outcome in ("XFAIL", "FAIL", "ERROR", "XPASS"):
            with self.subTest(outcome=outcome):
                problems = self.check(set_outcome(rows_for(self.inventory, "windows"), target, outcome), "windows")
                self.assertIn(f"{outcome} {target}", problems)

    def test_control_2_unrelated_skip_with_permitted_reason_fails(self):
        rows = rows_for(self.inventory, "linux")
        walker = self.inventory["windows_only"]["handle_walker"][0]
        unrelated = "test_toolvault_registry_catalog_adapter.RegistryCatalogAdapterTests.test_zero_package_family_and_unknowns"
        set_outcome(rows, walker, "PASS")                      # the swap keeps 222 PASS + 32 SKIP
        set_outcome(rows, unrelated, "SKIP", NTFS)
        problems = self.check(rows, "linux")
        self.assertIn(f"skip outside the Windows-only inventory: {unrelated} ({NTFS})", problems)
        self.assertIn(f"Windows-only test did not skip off Windows: {walker}", problems)

    def test_control_3_required_test_replaced_with_same_total_fails(self):
        removed = "test_toolvault_read_api.RegistryHTTPTests.test_failure_before_response_still_returns_503"
        rows = [r for r in rows_for(self.inventory, "windows") if r["id"] != removed]
        rows.append({"id": "test_toolvault_read_api.RegistryHTTPTests.test_lookalike", "outcome": "PASS", "detail": ""})
        self.assertEqual(len(rows), 254)
        self.assertIn(f"missing required test {removed}", self.check(rows, "windows"))

    def test_control_4_missing_browser_test_fails(self):
        browser = "test_toolvault_registry_inspector_v12.RegistryInspectorV12Tests.test_i11_evidence_continuation_boundary_and_end"
        self.assertIn(browser, self.inventory["_browser"])
        rows = [r for r in rows_for(self.inventory, "linux") if r["id"] != browser]
        self.assertIn(f"missing browser test {browser}", self.check(rows, "linux"))

    def test_control_5_unexpected_windows_skip_fails(self):
        store = self.inventory["windows_only"]["generation_store"][0]
        rows = set_outcome(rows_for(self.inventory, "windows"), store, "SKIP", NTFS)
        self.assertIn(f"unexpected skip on Windows: {store} ({NTFS})", self.check(rows, "windows"))

    def test_duplicate_ids_after_normalization_fail(self):
        rows = rows_for(self.inventory, "windows")
        rows.append(dict(rows[0], id="tests." + rows[0]["id"]))
        self.assertIn(f"duplicate test ID {rows[0]['id']} (2x)", self.check(rows, "windows"))

    def test_problems_make_the_gate_exit_nonzero(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "gate.json"
            self.assertEqual(gate.write(str(out), {"gate": "unit"}, ["XFAIL x"]), 1)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["verdict"], "FAIL")
            self.assertEqual(gate.write(str(out), {"gate": "unit"}, []), 0)


MODULE = '''
import unittest

class W(unittest.TestCase):
{walker}

class G(unittest.TestCase):
{store}

class R(unittest.TestCase):
    def test_ok(self):
        pass
{target}
'''
BROWSER_MODULE = '''
import unittest

class B(unittest.TestCase):
    def test_page_one(self):
        pass
{second}
'''


class GateCliNegativeControls(unittest.TestCase):
    """Run the real gate CLI on disposable synthetic suites with a synthetic inventory (same validator)."""

    def run_gate(self, platform_name, target, *, walker_00_passes=False, browser_second=True,
                 inventory_target="test_target"):
        temp = tempfile.TemporaryDirectory(prefix="toolvault-gate-policy-")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        suite = root / "suite"
        suite.mkdir()
        walker = "\n".join(
            f"    def test_{n:02d}(self):\n" + ("        pass\n" if walker_00_passes and n == 0
                                                else f"        self.skipTest({ABI!r})\n") for n in range(19))
        store = "\n".join(f"    def test_{n:02d}(self):\n        self.skipTest({NTFS!r})\n" for n in range(13))
        (suite / "test_gatefixture.py").write_text(MODULE.format(walker=walker, store=store, target=target),
                                                   encoding="utf-8")
        second = "    def test_page_two(self):\n        pass\n" if browser_second else ""
        (suite / "test_gatefixture_browser.py").write_text(BROWSER_MODULE.format(second=second), encoding="utf-8")
        walker_ids = [f"test_gatefixture.W.test_{n:02d}" for n in range(19)]
        store_ids = [f"test_gatefixture.G.test_{n:02d}" for n in range(13)]
        browser_ids = ["test_gatefixture_browser.B.test_page_one", "test_gatefixture_browser.B.test_page_two"]
        required = sorted(walker_ids + store_ids + browser_ids +
                          ["test_gatefixture.R.test_ok", f"test_gatefixture.R.{inventory_target}"])
        inventory = {"version": 1, "required": required, "required_count": len(required),
                     "required_sha256": hashlib.sha256("\n".join(required).encode("utf-8")).hexdigest(),
                     "windows_only": {"handle_walker": walker_ids, "generation_store": store_ids},
                     "browser_modules": ["test_gatefixture_browser"], "browser_count": 2}
        (root / "inventory.json").write_text(json.dumps(inventory), encoding="utf-8")
        out = root / "gate.json"
        process = subprocess.run(
            [sys.executable, "-B", str(GATE_PATH), "suite", "--platform", platform_name,
             "--inventory", str(root / "inventory.json"), "--start-dir", str(suite), "--out", str(out)],
            cwd=ROOT, capture_output=True, text=True, timeout=120)
        record = json.loads(out.read_text(encoding="utf-8"))
        return process.returncode, record

    PASSING = "    def test_target(self):\n        pass\n"

    def test_positive_control_exit_zero(self):
        code, record = self.run_gate("linux", self.PASSING)
        self.assertEqual((code, record["verdict"], record["problems"]), (0, "PASS", []))

    def test_cli_control_1_one_xfail_exits_nonzero(self):
        target = "    @unittest.expectedFailure\n    def test_target(self):\n        self.assertEqual(1, 2)\n"
        code, record = self.run_gate("linux", target)
        self.assertEqual((code, record["verdict"]), (1, "FAIL"))
        self.assertEqual(record["counts"].get("XFAIL"), 1)
        self.assertIn("XFAIL test_gatefixture.R.test_target", record["problems"])

    def test_cli_control_2_permitted_reason_on_unrelated_test_exits_nonzero(self):
        target = f"    def test_target(self):\n        self.skipTest({NTFS!r})\n"
        code, record = self.run_gate("linux", target, walker_00_passes=True)
        self.assertEqual(record["counts"].get("SKIP"), 32)             # same number of skips as a correct run
        self.assertEqual(code, 1)
        self.assertIn(f"skip outside the Windows-only inventory: test_gatefixture.R.test_target ({NTFS})",
                      record["problems"])

    def test_cli_control_3_replaced_required_test_exits_nonzero(self):
        target = "    def test_lookalike(self):\n        pass\n"
        code, record = self.run_gate("linux", target)
        self.assertEqual(code, 1)
        self.assertIn("missing required test test_gatefixture.R.test_target", record["problems"])

    def test_cli_control_4_missing_browser_test_exits_nonzero(self):
        code, record = self.run_gate("linux", self.PASSING, browser_second=False)
        self.assertEqual(code, 1)
        self.assertIn("missing browser test test_gatefixture_browser.B.test_page_two", record["problems"])

    def test_cli_control_5_unexpected_windows_skip_exits_nonzero(self):
        code, record = self.run_gate("windows", self.PASSING)
        self.assertEqual(code, 1)
        self.assertIn(f"unexpected skip on Windows: test_gatefixture.G.test_00 ({NTFS})", record["problems"])


if __name__ == "__main__":
    unittest.main()
