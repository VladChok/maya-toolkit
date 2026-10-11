"""Synthetic contract tests for the read-only Registry Catalog adapter."""
import copy
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from toolvault.core.catalog import CatalogError
from toolvault.core.inventory_registry import InventoryRegistry, RegistryError, build_registry
from toolvault.core.registry_catalog_adapter import RegistryCatalogAdapter


def records(family_count=1):
    result = {
        "provenance": [{
            "provenance_id": "prov", "origin_kind": "manual_record",
            "local_ref_id": "private-ref", "observed_at": "UNKNOWN",
            "trust_level": "UNKNOWN",
        }],
        "file_candidates": [{
            "candidate_id": "candidate", "root_id": "synthetic",
            "relative_path": "hidden/file.py", "size_bytes": 1, "mtime_ns": 1,
            "suffix": ".py", "inventory_status": "DISCOVERED",
            "provenance_id": "prov",
        }],
        "tool_families": [],
        "tool_packages": [],
        "package_candidates": [],
        "evidence": [],
        "claims": [],
    }
    for index in range(family_count):
        result["tool_families"].append({
            "family_id": f"family-{index:03d}",
            "display_name": f"Tool {index:03d}",
            "description": "Synthetic description",
            "category_ids": ["first", "second"] if index % 2 == 0 else ["second"],
            "inventory_status": "UNKNOWN",
            "verification_status": "UNKNOWN",
            "provenance_id": "prov",
        })
    return result


def add_packages(data, count, family_id="family-000"):
    for index in range(count):
        data["tool_packages"].append({
            "package_id": f"package-{index:03d}", "family_id": family_id,
            "version_label": "UNKNOWN", "source_kind": "UNKNOWN",
            "license_status": "unknown", "provenance_id": "prov",
        })


def add_evidence(data, count, subject_type="family", subject_id="family-000"):
    for index in range(count):
        data["evidence"].append({
            "evidence_id": f"ev-{subject_type}-{index:03d}",
            "subject_type": subject_type, "subject_id": subject_id,
            "grade": "reported_test", "claim": "Synthetic reported result",
            "local_ref_id": "private-evidence", "limitations": ["No runtime"],
            "recorded_at": f"2026-01-{index + 1:02d}" if index < 28 else "UNKNOWN",
            "provenance_id": "prov",
        })


class RegistryCatalogAdapterTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="toolvault-c1-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.number = 0

    def adapter(self, data=None, generation="gen-a"):
        self.number += 1
        path = self.root / f"registry-{self.number}.sqlite"
        build_registry(path, records() if data is None else data,
                       generation_id=generation, root_id="synthetic")
        registry = InventoryRegistry(path)
        self.addCleanup(registry.close)
        return RegistryCatalogAdapter(registry)

    def assert_error(self, status, code, call):
        with self.assertRaises(CatalogError) as context:
            call()
        self.assertEqual((context.exception.status, context.exception.code),
                         (status, code))

    def test_candidate_only_catalog_is_empty(self):
        adapter = self.adapter(records(0))
        self.assertEqual(adapter.catalog()["items"], [])
        self.assertIsNone(adapter.catalog()["next_cursor"])
        self.assertEqual(adapter.categories()["items"], [])

    def test_zero_package_family_and_unknowns(self):
        adapter = self.adapter()
        card = adapter.catalog()["items"][0]
        self.assertEqual(card["tool_id"], "family-000")
        self.assertEqual(card["version_count"], 0)
        self.assertEqual(card["kind"], "unknown")
        self.assertEqual(card["compatibility_verdicts"], [])
        self.assertEqual(card["installed_state"], "unknown")
        detail = adapter.detail("family-000")
        self.assertEqual(detail["package_versions"], [])
        self.assertEqual(detail["sources"], [])
        self.assertEqual(detail["compatibility"], [])
        self.assertEqual(detail["license"]["status"], "unknown")
        self.assertEqual(detail["installed_state"]["state"], "unknown")
        self.assertEqual(detail["tool"]["evidence_ids"], [])
        self.assertEqual(detail["evidence_total"], 0)
        self.assertIsNone(detail["evidence_next_cursor"])
        self.assertNotIn("candidate", json.dumps(detail))

    def test_one_and_multiple_packages_preserve_unknowns(self):
        one = records()
        add_packages(one, 1)
        first = self.adapter(one).detail("family-000")
        self.assertEqual(len(first["package_versions"]), 1)
        self.assertEqual(first["package_versions"][0]["source_kind"], "UNKNOWN")
        self.assertEqual(first["package_versions"][0]["declared_dependencies"], [])
        self.assertEqual(first["license"]["status"], "unknown")
        many = records()
        add_packages(many, 3)
        detail = self.adapter(many).detail("family-000")
        self.assertEqual(detail["tool"]["package_version_ids"],
                         [f"package-{i:03d}" for i in range(3)])
        self.assertEqual(detail["sources"], [])
        self.assertEqual(detail["compatibility"], [])

    def test_package_limit_30_31(self):
        accepted = records()
        add_packages(accepted, 30)
        self.assertEqual(len(self.adapter(accepted).detail("family-000")["package_versions"]), 30)
        rejected = records()
        add_packages(rejected, 31)
        adapter = self.adapter(rejected)
        self.assert_error(413, "detail_too_large", lambda: adapter.detail("family-000"))

    def test_claim_limit_30_31_and_scope(self):
        data = records()
        add_packages(data, 1)
        for index in range(30):
            data["claims"].append({
                "claim_id": f"claim-{index:03d}",
                "subject_type": "family" if index < 15 else "package",
                "subject_id": "family-000" if index < 15 else "package-000",
                "field": "compatibility", "value": "UNKNOWN",
                "claim_class": "REPORTED", "evidence_id": None,
                "provenance_id": "prov",
            })
        data["claims"].append({
            "claim_id": "candidate-claim", "subject_type": "candidate",
            "subject_id": "candidate", "field": "kind", "value": "python",
            "claim_class": "ANALYZER_INFERENCE", "evidence_id": None,
            "provenance_id": "prov",
        })
        detail = self.adapter(data).detail("family-000")
        self.assertEqual(len(detail["inventory"]["claims"]), 30)
        self.assertNotIn("candidate-claim", json.dumps(detail))
        data["claims"].append({
            "claim_id": "claim-030", "subject_type": "family",
            "subject_id": "family-000", "field": "dependency",
            "value": "reported", "claim_class": "REPORTED",
            "evidence_id": None, "provenance_id": "prov",
        })
        adapter = self.adapter(data)
        self.assert_error(413, "detail_too_large", lambda: adapter.detail("family-000"))

    def test_evidence_zero_twenty_twenty_one_and_continuation(self):
        zero = self.adapter()
        self.assertEqual(zero.detail("family-000")["evidence_total"], 0)
        twenty = records()
        add_evidence(twenty, 20)
        detail20 = self.adapter(twenty).detail("family-000")
        self.assertEqual(len(detail20["evidence_summary"]), 20)
        self.assertIsNone(detail20["evidence_next_cursor"])
        twenty_one = records()
        add_evidence(twenty_one, 21)
        adapter = self.adapter(twenty_one)
        detail = adapter.detail("family-000")
        self.assertEqual(len(detail["evidence_summary"]), 20)
        self.assertEqual(detail["evidence_total"], 21)
        self.assertEqual(detail["tool"]["evidence_ids"],
                         [row["evidence_id"] for row in detail["evidence_summary"]])
        remainder = adapter.evidence("family-000", cursor=detail["evidence_next_cursor"])
        self.assertEqual(len(remainder["items"]), 1)
        self.assertIsNone(remainder["next_cursor"])
        self.assertEqual(detail["evidence_summary"] + remainder["items"],
                         adapter.evidence("family-000", limit=100)["items"])

    def test_evidence_scope_and_page_limit(self):
        data = records()
        add_packages(data, 1)
        add_evidence(data, 2)
        add_evidence(data, 1, "package", "package-000")
        add_evidence(data, 1, "candidate", "candidate")
        adapter = self.adapter(data)
        self.assertEqual(len(adapter.evidence("family-000")["items"]), 2)
        self.assertEqual(adapter.catalog()["items"][0]["evidence_grades"],
                         ["reported_test"])
        self.assertTrue(all(row["subject_type"] == "family"
                            for row in adapter.detail("family-000")["evidence_summary"]))
        self.assertEqual(len(adapter.evidence("family-000", limit=100)["items"]), 2)
        self.assert_error(400, "bad_limit",
                          lambda: adapter.evidence("family-000", limit=101))

    def test_verified_status_requires_registry_evidence_gate(self):
        invalid = records()
        invalid["tool_families"][0]["verification_status"] = "VERIFIED"
        with self.assertRaises(RegistryError):
            self.adapter(invalid)
        valid = records()
        valid["tool_families"][0]["verification_status"] = "VERIFIED"
        valid["evidence"].append({
            "evidence_id": "ev-verified", "subject_type": "family",
            "subject_id": "family-000", "grade": "verified_runtime",
            "claim": "Synthetic runtime proof", "local_ref_id": "private",
            "limitations": [], "recorded_at": "UNKNOWN", "provenance_id": "prov",
        })
        valid["claims"].append({
            "claim_id": "claim-verified", "subject_type": "family",
            "subject_id": "family-000", "field": "verification_status",
            "value": "VERIFIED", "claim_class": "RUNTIME_RESULT",
            "evidence_id": "ev-verified", "provenance_id": "prov",
        })
        adapter = self.adapter(valid)
        self.assertEqual(adapter.catalog()["items"][0]["verification_status"],
                         "VERIFIED")
        self.assertEqual(adapter.detail("family-000")["inventory"]["verification_status"],
                         "VERIFIED")

    def test_category_counts_are_distinct_family_units(self):
        adapter = self.adapter(records(3))
        self.assertEqual(adapter.categories()["items"], [
            {"category_id": "first", "family_count": 2},
            {"category_id": "second", "family_count": 3},
        ])
        first = adapter.categories(limit=1)
        second = adapter.categories(cursor=first["next_cursor"], limit=1)
        self.assertEqual(first["items"][0]["category_id"], "first")
        self.assertEqual(second["items"][0]["category_id"], "second")
        self.assertIsNone(second["next_cursor"])

    def test_generation_specific_revision_a_b_a2(self):
        a_data = records(3)
        a = self.adapter(a_data, "gen-a")
        a_cursor = a.catalog(limit=1)["next_cursor"]
        b_data = copy.deepcopy(a_data)
        b_data["tool_families"][0]["description"] = "Changed"
        b = self.adapter(b_data, "gen-b")
        a2 = self.adapter(a_data, "gen-a2")
        self.assertEqual(len({a.revision, b.revision, a2.revision}), 3)
        self.assert_error(409, "stale_cursor",
                          lambda: b.catalog(cursor=a_cursor, limit=1))
        self.assert_error(409, "stale_cursor",
                          lambda: a2.catalog(cursor=a_cursor, limit=1))
        self.assert_error(409, "stale_revision",
                          lambda: b.detail("family-000", expected_revision=a.revision))

    def test_malformed_mismatched_and_stale_cursors(self):
        adapter = self.adapter(records(4))
        cursor = adapter.catalog(limit=1)["next_cursor"]
        self.assert_error(400, "bad_cursor",
                          lambda: adapter.catalog(cursor="bad!", limit=1))
        self.assert_error(400, "bad_cursor",
                          lambda: adapter.catalog(query="different", cursor=cursor, limit=1))
        self.assert_error(400, "bad_cursor",
                          lambda: adapter.evidence("family-000", cursor=cursor))
        self.assert_error(400, "bad_parameter",
                          lambda: adapter.detail("family-000", expected_revision="BAD"))
        self.assert_error(409, "stale_revision",
                          lambda: adapter.categories(expected_revision="0" * 64))
        self.assert_error(404, "not_found", lambda: adapter.detail("candidate"))

    def test_stable_sort_filter_and_bounded_page(self):
        data = records(105)
        data["tool_families"][1]["display_name"] = "Tool 000"
        adapter = self.adapter(data)
        first = adapter.catalog(limit=100)
        self.assertEqual(len(first["items"]), 100)
        second = adapter.catalog(cursor=first["next_cursor"], limit=100)
        ids = [row["tool_id"] for row in first["items"] + second["items"]]
        self.assertEqual(len(ids), 105)
        self.assertEqual(len(set(ids)), 105)
        self.assertLess(ids.index("family-000"), ids.index("family-001"))
        filtered = adapter.catalog(category="first", query="TOOL", sort="category",
                                   limit=100)
        self.assertEqual(len(filtered["items"]), 53)

    def test_no_private_references_or_source_content(self):
        data = records()
        add_packages(data, 1)
        add_evidence(data, 1)
        adapter = self.adapter(data)
        output = json.dumps({
            "catalog": adapter.catalog(),
            "detail": adapter.detail("family-000"),
            "evidence": adapter.evidence("family-000"),
            "categories": adapter.categories(),
        })
        self.assertNotIn("private-ref", output)
        self.assertNotIn("private-evidence", output)
        self.assertNotIn("hidden/file.py", output)
        self.assertNotIn(str(self.root), output)

    def test_bounded_catalog_sql_count_and_read_only_connection(self):
        adapter = self.adapter(records(100))
        statements = []
        adapter.db.set_trace_callback(statements.append)
        try:
            self.assertEqual(len(adapter.catalog(limit=100)["items"]), 100)
        finally:
            adapter.db.set_trace_callback(None)
        selects = [statement for statement in statements
                   if statement.lstrip().upper().startswith("SELECT")]
        self.assertLessEqual(len(selects), 5)
        self.assertEqual(adapter.db.execute("PRAGMA query_only").fetchone()[0], 1)
        with self.assertRaises(sqlite3.OperationalError):
            adapter.db.execute("DELETE FROM tool_family")

    def test_cursor_compatibility_and_route_revision_binding(self):
        data = records(3)
        add_evidence(data, 21)
        adapter = self.adapter(data, "gen-a")
        page = adapter.catalog(limit=1)
        self.assertEqual(adapter.registry.catalog(
            cursor=page["next_cursor"], limit=1)["items"][0]["family_id"],
            "family-001")
        registry_page = adapter.registry.catalog(limit=1)
        self.assertEqual(adapter.catalog(
            cursor=registry_page["next_cursor"], limit=1)["items"][0]["tool_id"],
            "family-001")
        evidence_cursor = adapter.detail("family-000")["evidence_next_cursor"]
        category_cursor = adapter.categories(limit=1)["next_cursor"]
        self.assert_error(400, "bad_cursor",
                          lambda: adapter.evidence("family-001", cursor=evidence_cursor))
        self.assert_error(400, "bad_cursor",
                          lambda: adapter.categories(cursor=evidence_cursor))
        self.assert_error(400, "bad_cursor",
                          lambda: adapter.catalog(cursor=category_cursor))
        next_generation = self.adapter(data, "gen-b")
        self.assert_error(409, "stale_cursor",
                          lambda: next_generation.evidence(
                              "family-000", cursor=evidence_cursor))
        self.assert_error(409, "stale_cursor",
                          lambda: next_generation.categories(cursor=category_cursor))
        self.assert_error(409, "stale_revision",
                          lambda: next_generation.evidence(
                              "family-000", expected_revision=adapter.revision))
        self.assert_error(400, "bad_parameter",
                          lambda: next_generation.categories(
                              expected_revision=adapter.revision.upper()))

    def test_rejects_non_registry_and_invalid_inputs(self):
        with self.assertRaises(TypeError):
            RegistryCatalogAdapter(object())
        adapter = self.adapter()
        self.assert_error(400, "bad_query", lambda: adapter.catalog(query=3))
        self.assert_error(400, "bad_limit", lambda: adapter.catalog(limit=True))
        self.assert_error(400, "bad_category", lambda: adapter.catalog(category="../"))
        self.assert_error(400, "bad_sort", lambda: adapter.catalog(sort="unsafe"))
        self.assert_error(400, "bad_limit", lambda: adapter.categories(limit=101))
