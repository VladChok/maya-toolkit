"""C.4-I0/I0.1/I0.2 self-checks of the acceptance support: recipes, full detail oracle with pin binding, detector,
canary scanner (surfaces, numeric/dynamic sentinels, self-control), harness classes, cleanup and leak visibility.
Small synthetic fixtures only; read-only projections of genuine Registry v1 files."""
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
        cls.addClassCleanup(cls.budget.close)            # registered before any build that can fail (I0.1-A1-09)
        root = cls.budget.root
        cls.records = {"A": c4.gen_small("A"), "B": c4.gen_small("B"), "A2": c4.gen_small("A2"),
                       "BOUND": c4.fx_bound()}
        cls.paths = {name: root / f"{name}.sqlite" for name in cls.records}
        cls.revisions = {name: c4.build(data, cls.paths[name], name) for name, data in cls.records.items()}
        cls.oracles = {cls.revisions[n]: c4.Oracle(cls.records[n], cls.revisions[n]) for n in ("A", "B", "A2")}
        cls.budget.check()

    def adapter(self, name):
        registry = InventoryRegistry(self.paths[name])
        self.addCleanup(registry.close)
        return RegistryCatalogAdapter(registry)


class RecipeAndOracleTests(Fixtures):
    def test_recipes_are_deterministic_and_counted(self):
        self.assertEqual(c4.recipe_sha256("FX-UI"), c4.recipe_sha256("FX-UI"))
        self.assertNotEqual(c4.recipe_sha256("FX-UI"), c4.recipe_sha256("GEN-B"))
        rebuilt = self.budget.root / "A-again.sqlite"
        self.addCleanup(rebuilt.unlink, missing_ok=True)
        self.assertEqual(c4.build(c4.gen_small("A"), rebuilt, "A"), self.revisions["A"])
        self.assertEqual(file_sha(rebuilt), file_sha(self.paths["A"]))   # same runtime, same ordered input
        a, b = self.records["A"], self.records["B"]
        self.assertEqual((len(a["tool_families"]), len(a["tool_packages"]), len(a["evidence"])), (300, 61, 100))
        self.assertEqual(len(b["tool_families"]), 290)
        self.assertEqual(len({f["family_id"] for f in a["tool_families"]}), 300)
        # A and A2: identical semantic content, distinct generation identity and revision (ABA).
        self.assertEqual(self.records["A"], self.records["A2"])
        self.assertNotEqual(self.revisions["A"], self.revisions["A2"])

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


class DetailOracleControls(Fixtures):
    """C.4-I0.1 (A1-08): the whole detail document and the request pin must match."""

    def body(self, name, family_id):
        return self.adapter(name).detail(family_id)

    def test_detail_negative_controls(self):
        good = self.body("A", "fam-002")
        self.assertEqual(c4.detect_detail(good, self.oracles, "fam-002"), [])
        mutations = {
            "removed cursor": lambda b: b.__setitem__("evidence_next_cursor", None),
            "extra field": lambda b: b.__setitem__("debug", True),
            "missing field": lambda b: b.pop("installed_state"),
            "license changed": lambda b: b["license"].__setitem__("status", "cleared"),
            "family provenance": lambda b: b["inventory"]["family_provenance"].__setitem__("provenance_id", "prov-c4-pkg"),
            "claim subject": lambda b: b["inventory"]["claims"][0].__setitem__("subject_id", "fam-003"),
            "sources not empty": lambda b: b["sources"].append({"source_id": "x"}),
        }
        for label, mutate in mutations.items():
            with self.subTest(control=label):
                body = json.loads(json.dumps(good))
                mutate(body)
                self.assertNotEqual(c4.detect_detail(body, self.oracles, "fam-002"), [])
        package = self.body("A", "fam-000")
        self.assertEqual(c4.detect_detail(package, self.oracles, "fam-000"), [])
        for label, mutate in {"package provenance": lambda b: b["package_versions"][3]["provenance"].__setitem__(
                                  "trust_level", "FACT"),
                              "package tool": lambda b: b["package_versions"][0].__setitem__("tool_id", "fam-001"),
                              "package claim subject": lambda b: b["inventory"]["claims"][-1].__setitem__(
                                  "subject_id", "pkg-fam-000-01")}.items():
            with self.subTest(control=label):
                body = json.loads(json.dumps(package))
                mutate(body)
                self.assertNotEqual(c4.detect_detail(body, self.oracles, "fam-000"), [])

    def test_aba_identity_and_pin_binding(self):
        a, a2 = self.body("A", "fam-002"), self.body("A2", "fam-002")
        self.assertNotEqual(a["catalog_revision"], a2["catalog_revision"])
        self.assertEqual(c4.detect_detail(a, self.oracles, "fam-002", pinned_revision=self.revisions["A"]), [])
        self.assertEqual(c4.detect_detail(a2, self.oracles, "fam-002", pinned_revision=self.revisions["A2"]), [])
        relabelled = json.loads(json.dumps(a))          # A content presented with A2's revision under an A pin
        relabelled["catalog_revision"] = self.revisions["A2"]
        relabelled["evidence_next_cursor"] = a2["evidence_next_cursor"]
        self.assertEqual(c4.detect_detail(relabelled, self.oracles, "fam-002"), [])     # content alone cannot tell
        problems = c4.detect_detail(relabelled, self.oracles, "fam-002", pinned_revision=self.revisions["A"])
        self.assertTrue(any("not the request's pinned revision" in p for p in problems), problems)
        page = self.adapter("A").catalog(limit=30)
        self.assertNotEqual(c4.detect_catalog(page, self.oracles, 0, 30, pinned_revision=self.revisions["A2"]), [])
        self.assertEqual(c4.detect_catalog(page, self.oracles, 0, 30, pinned_revision=self.revisions["A"]), [])


HTTP_SURFACES = ["body:catalog", "body:categories", "body:detail", "body:evidence"]


class CanaryScannerTests(Fixtures):
    def scanner(self, records=None):
        return c4.CanaryScanner(c4.HIDDEN_CANARIES, c4.PUBLIC_CONTROLS,
                                c4.numeric_sentinels(records or self.records["A"]))

    def stored(self):
        return {**{f: 1 for f in c4.HIDDEN_CANARIES}, **{f: 1 for f in c4.NUMERIC_FIELDS}}

    def test_registry_projection_has_no_hidden_canary_and_full_coverage(self):
        stored = c4.stored_canaries(self.paths["A"])
        self.assertTrue(all(count > 0 for count in stored.values()), stored)
        self.assertEqual(set(stored), set(c4.HIDDEN_CANARIES) | set(c4.NUMERIC_FIELDS))
        scanner, adapter = self.scanner(), self.adapter("A")
        detail = adapter.detail("fam-002")
        bodies = {"body:catalog": [adapter.catalog(limit=100), adapter.catalog(limit=100, query="c4p-public-name")],
                  "body:categories": [adapter.categories(limit=100)],
                  "body:detail": [adapter.detail("fam-000"), detail, adapter.detail("fam-005")],
                  "body:evidence": [adapter.evidence("fam-002", cursor=detail["evidence_next_cursor"], limit=100)]}
        for surface, items in bodies.items():
            for body in items:
                scanner.scan(surface, json.dumps(body, ensure_ascii=False).encode("utf-8"))
        self.assertTrue(scanner.self_control())
        report = scanner.report(stored, HTTP_SURFACES)
        self.assertEqual((report["verdict"], report["hits"], report["problems"]), ("PASS", 0, []))
        self.assertGreater(report["public_found"]["tool_family.display_name"], 0)

    def test_scanner_detects_planted_hits_in_encoded_forms(self):
        planted = ['{"x":"c4h-provref-fam"}', "/a?x=c4h%2Dpath", json.dumps({"v": "c4h-evref"}), b"plain c4h-root bytes",
                   json.dumps({"size": c4.SIZE_SENTINEL}), f"mtime {c4.MTIME_SENTINEL + 3} in text",
                   "candidate c4h-cand-00007"]
        for payload in planted:
            with self.subTest(payload=str(payload)[:30]):
                scanner = self.scanner()
                scanner.scan("body:catalog", "c4p-public-name")
                scanner.scan("body:catalog", payload)
                scanner.self_control()
                self.assertEqual(scanner.report(self.stored(), ["body:catalog"])["verdict"], "FAIL")
        scanner = self.scanner()                     # numeric sentinel inside hex or a word is not a whole number
        scanner.scan("body:catalog", f"c4p-public-name rev a{c4.SIZE_SENTINEL}b x{c4.SIZE_SENTINEL}")
        scanner.self_control()
        self.assertEqual(scanner.report(self.stored(), ["body:catalog"])["verdict"], "PASS")

    def test_scanner_rejects_zero_coverage_missing_control_and_unverified_storage(self):
        stored = self.stored()
        scanner = self.scanner()
        scanner.self_control()
        self.assertIn("zero scan coverage", scanner.report(stored)["problems"])
        scanner.scan("body:catalog", "nothing public here")
        self.assertTrue(any("designated public control" in p for p in scanner.report(stored)["problems"]))
        scanner.scan("body:catalog", "c4p-public-name")
        self.assertTrue(any("not verified as stored" in p for p in scanner.report({})["problems"]))
        unchecked = self.scanner()
        unchecked.scan("body:catalog", "c4p-public-name")
        self.assertIn("scanner self-control not run or not detected", unchecked.report(stored)["problems"])
        with self.assertRaises(c4.SupportError):
            c4.CanaryScanner({"bad": "has space"}, c4.PUBLIC_CONTROLS)

    def test_required_surfaces_designated_control_and_dynamic_sentinels(self):
        stored = self.stored()
        scanner = self.scanner()
        for surface in HTTP_SURFACES[:-1]:                                   # delete one required surface
            scanner.scan(surface, "c4p-public-name")
        scanner.surfaces["body:unused"] = {"items": 0, "bytes": 1}              # a generic placeholder surface
        scanner.self_control()
        problems = scanner.report(stored, HTTP_SURFACES + ["body:unused"])["problems"]
        self.assertIn("required surface body:evidence not covered ({'items': 0, 'bytes': 0})", problems)
        self.assertIn("required surface body:unused not covered ({'items': 0, 'bytes': 1})", problems)
        wrong = c4.CanaryScanner(c4.HIDDEN_CANARIES, {"tool_family.description": "c4p-public-name"})
        wrong.scan("body:catalog", "c4p-public-name")
        wrong.self_control()
        self.assertTrue(any("designated public control tool_family.display_name" in p
                            for p in wrong.report(stored, ["body:catalog"])["problems"]))
        dynamic = self.scanner()
        dynamic.add_dynamic("store_root", "toolvault-private-abc123")
        dynamic.scan("body:catalog", "c4p-public-name")
        dynamic.scan("body:errors", '{"error":"x","path":"toolvault-private-abc123"}')
        self.assertTrue(dynamic.self_control())
        report = dynamic.report(stored, ["body:catalog"])
        self.assertIn("hidden canary dynamic:store_root found on body:errors", report["problems"])
        self.assertEqual(report["dynamic"], ["dynamic:store_root"])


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


class RealIdentityCensusTests(unittest.TestCase):
    """C.4-I0.2 (C4-I0.1-A1-03): complete H-REAL input/runtime identity census over a real candidate-only store."""

    REAL_SURFACES = ["body:catalog", "body:categories", "body:detail", "body:errors"]
    STORED = {**{f: 1 for f in c4.HIDDEN_CANARIES}, **{f: 1 for f in c4.NUMERIC_FIELDS}}

    def setUp(self):
        self.store = GenerationStore.create()
        self.addCleanup(lambda: shutil.rmtree(self.store.root, ignore_errors=True))   # before the fallible ingest
        self.batch = synthetic_batch()
        self.published = self.store.ingest(self.batch)
        self.identities = {"input": c4.real_input_identities(self.batch),
                           "runtime": c4.real_runtime_identities(self.store, [self.published.generation_id])}

    def scanner(self, skip=None):
        scanner = c4.CanaryScanner(dict(c4.HIDDEN_CANARIES), dict(c4.PUBLIC_CONTROLS))
        for kind, classes in self.identities.items():
            for cls, tokens in classes.items():
                if (kind, cls) != skip:
                    scanner.add_identity(kind, cls, tokens)
        return scanner

    def public_bodies(self, scanner):
        with c4.RealStoreLedger(self.store).pin() as pinned:
            adapter = RegistryCatalogAdapter(pinned.registry)
            scanner.scan("body:catalog", json.dumps(adapter.catalog()))
            scanner.scan("body:categories", json.dumps(adapter.categories()))
        scanner.scan("body:detail", json.dumps({"error": {"code": "not_found", "message": "Tool not found"}}))
        scanner.scan("body:errors", "/api/v1/tools/fam-001 registry.html catalog_unavailable Tool 001")

    def required(self):
        return {kind: list(c4.IDENTITY_KINDS[kind]) for kind in c4.IDENTITY_KINDS}

    def test_complete_registry_and_public_fields_are_not_leaks(self):
        self.assertEqual({k: sorted(v) for k, v in self.identities.items()},
                         {k: sorted(v) for k, v in c4.IDENTITY_KINDS.items()})
        self.assertTrue(all(tokens for classes in self.identities.values() for tokens in classes.values()))
        self.assertEqual(self.identities["input"]["observation.observation_id"], {"obs-dir", "obs-file"})
        scanner = self.scanner()
        self.public_bodies(scanner)
        self.assertTrue(scanner.self_control())
        report = scanner.report(self.STORED, self.REAL_SURFACES, public_control=None,
                                required_identities=self.required())
        self.assertEqual((report["verdict"], report["hits"], report["problems"]), ("PASS", 0, []))
        self.assertEqual(set(report["identities"]["input"]), set(c4.IDENTITY_KINDS["input"]))
        self.assertEqual(set(report["identities"]["runtime"]), set(c4.IDENTITY_KINDS["runtime"]))

    def test_each_identity_planted_independently_is_detected(self):
        for kind, classes in self.identities.items():
            for cls, tokens in classes.items():
                for token in sorted(tokens):
                    with self.subTest(f"{kind}:{cls}={token}"):
                        scanner = self.scanner()
                        self.public_bodies(scanner)
                        scanner.scan("body:errors", json.dumps({"error": {"message": f"x {token} y"}}))
                        self.assertTrue(scanner.self_control())
                        report = scanner.report(self.STORED, self.REAL_SURFACES, public_control=None,
                                                required_identities=self.required())
                        self.assertEqual(report["verdict"], "FAIL")
                        self.assertTrue(any(p.startswith(f"hidden canary {kind}:{cls}#") and p.endswith("body:errors")
                                            for p in report["problems"]), report["problems"])

    def test_missing_identity_class_fails_and_classes_cannot_substitute(self):
        for kind, classes in c4.IDENTITY_KINDS.items():
            for cls in classes:
                with self.subTest(f"omit {kind}:{cls}"):
                    scanner = self.scanner(skip=(kind, cls))
                    self.public_bodies(scanner)
                    self.assertTrue(scanner.self_control())
                    report = scanner.report(self.STORED, self.REAL_SURFACES, public_control=None,
                                            required_identities=self.required())
                    self.assertIn(f"required {kind} identity {cls} not registered", report["problems"])
        scanner = self.scanner(skip=("input", "observation.observation_id"))
        with self.assertRaises(c4.SupportError):        # a candidate/other-class token cannot stand in for observations
            scanner.add_identity("input", "observation.observation_id", self.identities["input"]["batch.source_id"])
        with self.assertRaises(c4.SupportError):
            scanner.add_identity("input", "observation.candidate_id", {"c4h-cand-00001"})
        with self.assertRaises(c4.SupportError):
            scanner.add_identity("runtime", "store_id", set())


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


class CleanupTests(unittest.TestCase):
    """C.4-I0.1 (A1-09): cleanup registered before fallible setup; leaks are visible failures."""

    def test_cleanup_on_fixture_creation_error(self):
        budget = c4.Budget(max_bytes=1024 * 1024, deadline_s=30)
        root = budget.root
        case = unittest.FunctionTestCase(lambda: None)
        case.addCleanup(budget.close)
        bad = c4.gen_small("A")
        bad["tool_families"][0]["description"] = "C:\\private\\path"           # rejected by the Registry
        from toolvault.core.inventory_registry import RegistryError
        with self.assertRaises(RegistryError):
            c4.build(bad, root / "bad.sqlite", "bad")
        case.doCleanups()
        self.assertFalse(root.exists())

    def test_cleanup_on_failed_assertion(self):
        roots = []

        class Inner(unittest.TestCase):
            def test_fails_after_acquiring(self):
                budget = c4.Budget(max_bytes=1024 * 1024, deadline_s=30)
                self.addCleanup(budget.close)
                roots.append(budget.root)
                (budget.root / "f").write_bytes(b"x")
                self.fail("deliberate assertion failure")

        result = unittest.TestResult()
        unittest.defaultTestLoader.loadTestsFromTestCase(Inner).run(result)
        self.assertEqual((len(result.failures), len(result.errors)), (1, 0))
        self.assertTrue(roots and not roots[0].exists())

    def test_leaked_threads_and_unreleased_pins_are_failures(self):
        release = threading.Event()
        worker = threading.Thread(target=release.wait, name="leaky", daemon=True)
        worker.start()
        with self.assertRaises(c4.SupportError):
            c4.assert_no_live_threads([worker], timeout=0.1)
        release.set()
        c4.assert_no_live_threads([worker], timeout=5)
        ledger = c4.Ledger()
        entry = ledger.enter("A")
        with self.assertRaises(c4.SupportError):
            ledger.assert_released(timeout=0.05)
        ledger.release(entry)
        ledger.assert_released(timeout=1)


if __name__ == "__main__":
    unittest.main()
