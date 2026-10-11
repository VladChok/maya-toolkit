"""W3.2 evidence: run identical real-unittest skip scenarios through the W3.1 gate (ae357f3) and the W3.2 gate.

Usage (repository root): python -B before_after_controls.py <w3.1 gate.py> <w3.2 gate.py> <out.json>
Reuses the committed test harness (GateCliHarness) so the synthetic suites and inventory are exactly the tested ones.
"""
import json, subprocess, sys, tempfile, textwrap
from pathlib import Path
sys.path.insert(0, "tests")
import test_toolvault_ci_gate_policy as P

old_gate, new_gate, out = map(Path, sys.argv[1:4])
S = P.GateCliSkipRecordControls
scenarios = {
    "teardown_class_skip_after_required_passed": ({"test_gatefixture_td": textwrap.dedent('''
        import unittest
        class TD(unittest.TestCase):
            def test_a(self):
                pass
            @classmethod
            def tearDownClass(cls):
                raise unittest.SkipTest("Windows NTFS process proof")
        ''')}, ["test_gatefixture_td.TD.test_a"]),
    "optional_setup_class_skip": ({"test_gatefixture_opt": textwrap.dedent('''
        import unittest
        class Optional(unittest.TestCase):
            @classmethod
            def setUpClass(cls):
                raise unittest.SkipTest("Windows ABI requires Windows")
            def test_never_runs(self):
                pass
        ''')}, []),
    "setup_module_skip": ({"test_gatefixture_mod": textwrap.dedent('''
        import unittest
        def setUpModule():
            raise unittest.SkipTest("real Windows proof requires Windows")
        class M(unittest.TestCase):
            def test_never_runs(self):
                pass
        ''')}, []),
    "teardown_module_skip": ({"test_gatefixture_modtd": textwrap.dedent('''
        import unittest
        def tearDownModule():
            raise unittest.SkipTest("Windows NTFS process proof")
        class M(unittest.TestCase):
            def test_runs(self):
                pass
        ''')}, ["test_gatefixture_modtd.M.test_runs"]),
    "optional_parameterized_subtest_skip": ({"test_gatefixture_sub": S.SUBTEST}, []),
    "positive_control": ({}, []),
}

class H(P.GateCliHarness):
    def addCleanup(self, fn): pass

results = []
for label, gate in (("W3.1 ae357f3", old_gate), ("W3.2", new_gate)):
    P.GATE_PATH = gate.resolve()
    for name, (mods, req) in scenarios.items():
        for platform_name in ("linux", "windows"):
            code, record = H().run_gate(platform_name, H.PASSING, extra_modules=mods, extra_required=req)
            inv = record.get("inventory", {})
            results.append({"gate": label, "scenario": name, "platform": platform_name, "exit": code,
                            "verdict": record["verdict"], "raw_SKIP_records": record["counts"].get("SKIP", 0),
                            "reported_skipped": inv.get("skipped"), "skipped_by_kind": inv.get("skipped_by_kind"),
                            "problems": record["problems"]})
            r = results[-1]
            print(f"{label:13} {name:42} {platform_name:7} exit={code} {r['verdict']:4} raw_skips={r['raw_SKIP_records']:2} reported={r['reported_skipped']}")
out.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
