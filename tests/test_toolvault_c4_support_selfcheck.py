"""C.4-I0 self-checks of the acceptance support: recipes, oracle, detector, canary scanner, harness classes and
resource bounds. Small synthetic fixtures only; read-only projections of genuine Registry v1 files."""
import hashlib
import json
import shutil
import threading
import time
import unittest
from pathlib import Path

from tests import toolvault_c4_support as c4
from tests.test_toolvault_generation_store import synthetic_batch
from toolvault.core.catalog import CatalogError
from toolvault.core.generation_store import GenerationStore
from toolvault.core.inventory_registry import InventoryRegistry
from toolvault.core.registry_catalog_adapter import RegistryCatalogAdapter


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Fixtures(unittest.TestCase):
    """Build FX-UI A/B and FX-BOUND once per class inside a bounded, cleaned-up root."""

    @classmethod
    def setUpClass(cls):
        cls.budget = c4.Budget(max_bytes=64 * 1024 * 1024, deadline_s=120)
        root = cls.budget.root
        cls.records = {"A": c4.gen_small("A"), "B": c4.gen_small("B"), "BOUND": c4.fx_bound()}
        cls.paths = {name: root / f"{name}.sqlite" for name in cls.records}
        cls.revisions = {name: c4.build(data, cls.paths[name], name) for name, data in cls.records.items()}
        cls.oracles = {cls.revisions[n]: c4.Oracle(cls.records[n], cls.revisions[n]) for n in ("A", "B")}
        cls.budget.check()

    @classmethod
    def tearDownClass(cls):
        cls.budget.close()

    def adapter(self, name):
        registry = InventoryRegistry(self.paths[name])
        self.addCleanup(registry.close)
        return RegistryCatalogAdapter(registry)


class RecipeAndOracleTests(Fixtures):
    def test_recipes_are_deterministic_and_counted(self):
        self.assertEqual(c4.recipe_sha256("FX-UI"), c4.recipe_sha256("FX-UI"))
        self.assertNotEqual(c4.recipe_sha256("FX-UI"), c4.recipe_sha256("GEN-B"))
        rebuilt = self.budget.root / "A-again.sqlite"
        self.assertEqual(c4.build(c4.gen_small("A"), rebuilt, "A"), self.revisions["A"])
        self.assertEqual(file_sha(rebuilt), file_sha(self.paths["A"]))   # same runtime, same ordered input
        a, b = self.records["A"], self.records["B"]
        self.assertEqual((len(a["tool_families"]), len(a["tool_packages"]), len(a["evidence"])), (300, 61, 100))
        self.assertEqual(len(b["tool_families"]), 290)
        self.assertEqual(len({f["family_id"] for f in a["tool_families"]}), 300)
        rebuilt.unlink()

    def test_oracle_matches_catalog_pages_sorts_and_filters(self):
        adapter, oracle = self.adapter("A"), self.oracles[self.revisions["A"]]
        cases = [dict(), dict(sort="category"), dict(query="éclair"), dict(category="ucat-03"),
                 dict(query="rigging", category="ucat-00")]
        for params in cases:
            for limit in (1, 30, 100):
                with self.subTest(params=params, limit=limit):
                    ids, cursor, start = [], None, 0
                    while True:
                        page = adapter.catalog(cursor=cursor, limit=limit, **params)
                        self.assertEqual(c4.detect_catalog(page, self.oracles, start, limit, **params), [])
                        ids += [item["tool_id"] for item in page["items"]]
                        start += len(page["items"])
                        cursor = page["next_cursor"]
                        if cursor is None:
                            break
                    self.assertEqual(ids, oracle.catalog_ids(**params))
        # casefold() does not strip accents: "Eclair" is not an "éclair" match; ties sort by family_id.
        self.assertEqual(oracle.catalog_ids(query="éclair"), ["fam-010", "fam-011", "fam-013"])
        self.assertEqual(oracle.catalog_ids(query="eclair"), ["fam-012"])

    def test_oracle_matches_categories_detail_and_evidence(self):
        adapter, oracle = self.adapter("A"), self.oracles[self.revisions["A"]]
        self.assertEqual(adapter.categories(limit=100)["items"], oracle.categories())
        for family_id in ("fam-000", "fam-002", "fam-011", "fam-299"):
            with self.subTest(family=family_id):
                self.assertEqual(c4.detect_detail(adapter.detail(family_id), self.oracles, family_id), [])
        detail = adapter.detail("fam-002")
        self.assertEqual((len(detail["evidence_summary"]), detail["evidence_total"]), (20, 100))
        rest = adapter.evidence("fam-002", cursor=detail["evidence_next_cursor"], limit=100)["items"]
        self.assertEqual(rest, oracle.family_evidence("fam-002")[20:])

    def test_bound_fixture_limits(self):
        adapter = self.adapter("BOUND")
        self.assertEqual(len(adapter.detail("fb-pkg30")["package_versions"]), 30)
        self.assertEqual(len(adapter.detail("fb-clm30")["inventory"]["claims"]), 30)
        for family_id in ("fb-pkg31", "fb-clm31"):
            with self.assertRaises(CatalogError) as raised:
                adapter.detail(family_id)
            self.assertEqual((raised.exception.status, raised.exception.code), (413, "detail_too_large"))
        detail = adapter.detail("fb-ev21")
        self.assertEqual((len(detail["evidence_summary"]), detail["evidence_total"]), (20, 21))
        with self.assertRaises(CatalogError):
            self.adapter("A").detail("fam-001")                         # 31 packages in FX-UI


class DetectorTests(Fixtures):
    def page(self, name, **kw):
        return self.adapter(name).catalog(limit=30, **kw)

    def test_positive_both_generations(self):
        for name in ("A", "B"):
            with self.subTest(generation=name):
                self.assertEqual(c4.detect_catalog(self.page(name), self.oracles, 0, 30), [])

    def test_negative_controls_reject(self):
        a, b = self.page("A"), self.page("B")
        mixed = json.loads(json.dumps(a))
        mixed["items"][5] = b["items"][5]
        untagged = json.loads(json.dumps(a))
        untagged["items"][0]["display_name"] = untagged["items"][0]["display_name"].replace(" [gA]", "")
        empty = dict(a, items=[])
        wrong_revision = dict(a, catalog_revision=b["catalog_revision"])
        unknown = dict(a, catalog_revision="0" * 64)
        for label, body in (("mixed", mixed), ("missing tag", untagged), ("empty", empty),
                            ("wrong revision", wrong_revision), ("unknown revision", unknown)):
            with self.subTest(control=label):
                self.assertNotEqual(c4.detect_catalog(body, self.oracles, 0, 30), [])
        self.assertNotEqual(c4.detect_catalog(a, self.oracles, 0, 30, query="zz-no-hit"), [])   # vacuous
        wrong_detail = self.adapter("B").detail("fam-150")
        wrong_detail["catalog_revision"] = a["catalog_revision"]
        self.assertNotEqual(c4.detect_detail(wrong_detail, self.oracles, "fam-150"), [])
        self.assertNotEqual(c4.detect_detail(self.adapter("A").detail("fam-295"), {
            self.revisions["B"]: self.oracles[self.revisions["B"]],
            self.revisions["A"]: c4.Oracle(self.records["B"], self.revisions["A"])}, "fam-295"), [])


class CanaryScannerTests(Fixtures):
    def scanner(self):
        return c4.CanaryScanner(c4.HIDDEN_CANARIES, c4.PUBLIC_CONTROLS)

    def test_registry_projection_has_no_hidden_canary_and_full_coverage(self):
        stored = c4.stored_canaries(self.paths["A"])
        self.assertTrue(all(count > 0 for count in stored.values()), stored)
        scanner, adapter = self.scanner(), self.adapter("A")
        bodies = [adapter.catalog(limit=100), adapter.catalog(limit=100, query="c4p-public-name"),
                  adapter.categories(limit=100), adapter.detail("fam-000"), adapter.detail("fam-002"),
                  adapter.detail("fam-005")]
        bodies.append(adapter.evidence("fam-002", cursor=bodies[4]["evidence_next_cursor"], limit=100))
        for n, body in enumerate(bodies):
            scanner.scan(f"body-{n}", json.dumps(body, ensure_ascii=False).encode("utf-8"))
        report = scanner.report(stored)
        self.assertEqual((report["verdict"], report["hits"], report["problems"]), ("PASS", 0, []))
        self.assertGreater(report["public_found"]["tool_family.description"], 0)

    def test_scanner_detects_planted_hits_in_encoded_forms(self):
        stored = {field: 1 for field in c4.HIDDEN_CANARIES}
        for payload in ('{"x":"c4h-provref-fam"}', "/a?x=c4h%2Dpath", json.dumps({"v": "c4h-evref"}),
                        b"plain c4h-root bytes"):
            with self.subTest(payload=str(payload)[:30]):
                scanner = self.scanner()
                scanner.scan("control", "c4p-public-name")
                scanner.scan("planted", payload)
                self.assertEqual(scanner.report(stored)["verdict"], "FAIL")

    def test_scanner_rejects_zero_coverage_missing_control_and_unverified_storage(self):
        stored = {field: 1 for field in c4.HIDDEN_CANARIES}
        self.assertIn("zero scan coverage", self.scanner().report(stored)["problems"])
        scanner = self.scanner()
        scanner.scan("body", "nothing public here")
        self.assertTrue(any("positive control" in p for p in scanner.report(stored)["problems"]))
        scanner.scan("body", "c4p-public-name")
        self.assertTrue(any("not verified as stored" in p for p in scanner.report({})["problems"]))
        with self.assertRaises(c4.SupportError):
            c4.CanaryScanner({"bad": "has space"}, c4.PUBLIC_CONTROLS)


class HarnessClassTests(Fixtures):
    def test_switch_harness_ledger_and_inflight_isolation(self):
        harness = c4.SwitchHarness(self.paths, "A")
        with harness.pin() as first:
            harness.switch("B")
            self.assertEqual(first.registry.revision, self.revisions["A"])   # in-flight pin keeps A
            with harness.pin() as second:
                self.assertEqual(second.registry.revision, self.revisions["B"])
        self.assertTrue(harness.ledger.wait_closed(5))
        self.assertEqual([e["generation"] for e in harness.ledger.entries], ["A", "B"])
        self.assertTrue(all(e["t_enter"] <= e["t_acquired"] <= e["t_released"] for e in harness.ledger.entries))
        record = c4.evidence_record(harness, "C-01a", "C-01a", "PASS")
        self.assertEqual(record["evidence_class"], "H-SWITCH")
        with self.assertRaises(c4.SupportError):
            c4.evidence_record(harness, "C-01b", "C-01b", "PASS", evidence_class="H-REAL")

    def test_real_store_ledger_is_candidate_only_and_cannot_switch(self):
        store = GenerationStore.create()
        self.addCleanup(lambda: shutil.rmtree(store.root))
        published = store.ingest(synthetic_batch())
        harness = c4.RealStoreLedger(store)
        with harness.pin() as pinned:
            adapter = RegistryCatalogAdapter(pinned.registry)
            self.assertEqual(adapter.catalog()["items"], [])
            self.assertEqual(pinned.registry.revision, published.registry_revision)
        self.assertTrue(harness.ledger.wait_closed(5))
        self.assertEqual(harness.ledger.entries[0]["generation"], published.generation_id)
        with self.assertRaises(c4.SupportError):
            harness.switch("B")
        self.assertEqual(c4.evidence_record(harness, "C-01b", "C-01b", "PASS")["evidence_class"], "H-REAL")
        with self.assertRaises(c4.SupportError):
            c4.evidence_record(harness, "C-01a", "C-01a", "PASS", evidence_class="H-SWITCH")
        with self.assertRaises(c4.SupportError):
            c4.evidence_record(object(), "A-01", "A01-OK-01", "PASS")


class ResourceBoundTests(unittest.TestCase):
    def test_budget_bounds_and_cleanup(self):
        budget = c4.Budget(max_bytes=1024, deadline_s=60)
        root = budget.root
        (root / "small").write_bytes(b"x" * 100)
        budget.check()
        (root / "large").write_bytes(b"x" * 2048)
        with self.assertRaises(c4.SupportError):
            budget.check()
        budget.close()
        self.assertFalse(root.exists())
        expired = c4.Budget(deadline_s=0)
        time.sleep(0.01)
        with self.assertRaises(c4.SupportError):
            expired.check()
        expired.close()

    def test_bounded_join_reports_stuck_workers(self):
        release = threading.Event()
        stuck = threading.Thread(target=release.wait, name="stuck", daemon=True)
        done = threading.Thread(target=lambda: None, name="done")
        stuck.start(), done.start()
        self.assertEqual(c4.bounded_join([stuck, done], timeout=0.2), ["stuck"])
        release.set()
        self.assertEqual(c4.bounded_join([stuck], timeout=5), [])


if __name__ == "__main__":
    unittest.main()
