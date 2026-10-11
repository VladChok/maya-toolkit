"""Synthetic-only checks for the isolated SQLite registry foundation."""
import copy
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from toolvault.core.catalog import CatalogError
from toolvault.core.inventory_registry import (
    InventoryRegistry, RegistryError, build_registry,
)


def synthetic_registry(count=3):
    families = []
    packages = []
    for index in range(count):
        family_id = f"family-{index:03d}"
        families.append({
            "family_id": family_id,
            "display_name": f"Synthetic Tool {index:03d}",
            "description": "Fixture only",
            "category_ids": ["python", "shelf"] if index % 2 == 0 else ["mel"],
            "inventory_status": "METADATA_RECORDED",
            "verification_status": "UNKNOWN",
            "provenance_id": "prov-synthetic",
        })
        packages.append({
            "package_id": f"package-{index:03d}", "family_id": family_id,
            "version_label": "UNKNOWN", "source_kind": "UNKNOWN",
            "license_status": "unknown", "provenance_id": "prov-synthetic",
        })
    return {
        "provenance": [{
            "provenance_id": "prov-synthetic", "origin_kind": "manual_record",
            "local_ref_id": "ref-synthetic", "observed_at": "UNKNOWN",
            "trust_level": "UNKNOWN",
        }],
        "file_candidates": [{
            "candidate_id": "candidate-synthetic", "root_id": "synthetic",
            "relative_path": "fixture/tool.py", "size_bytes": 12, "mtime_ns": 1,
            "suffix": ".py", "inventory_status": "DISCOVERED",
            "provenance_id": "prov-synthetic",
        }],
        "tool_families": families,
        "tool_packages": packages,
        "package_candidates": [{
            "package_id": "package-000", "candidate_id": "candidate-synthetic",
            "assignment_basis": "MANUAL_REVIEW", "evidence_id": None,
        }],
        "evidence": [{
            "evidence_id": "evidence-synthetic", "subject_type": "family",
            "subject_id": "family-000", "grade": "reported_test",
            "claim": "Synthetic reported result", "local_ref_id": "result-synthetic",
            "limitations": ["Not reproduced"], "recorded_at": "UNKNOWN",
            "provenance_id": "prov-synthetic",
        }],
        "claims": [{
            "claim_id": "claim-synthetic", "subject_type": "family",
            "subject_id": "family-000", "field": "compatibility",
            "value": "UNKNOWN", "claim_class": "REPORTED",
            "evidence_id": "evidence-synthetic",
            "provenance_id": "prov-synthetic",
        }],
    }


class RegistryFoundationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.path = self.root / "registry.sqlite"

    def build(self, records=None, **kwargs):
        return build_registry(self.path, synthetic_registry() if records is None else records,
                              **kwargs)

    def test_read_only_page_and_unknowns(self):
        revision = self.build()
        with InventoryRegistry(self.path) as registry:
            self.assertEqual(registry.revision, revision)
            first = registry.catalog(limit=2)
            self.assertEqual([item["family_id"] for item in first["items"]],
                             ["family-000", "family-001"])
            self.assertEqual(first["items"][0]["category_ids"], ["python", "shelf"])
            self.assertEqual(first["items"][0]["verification_status"], "UNKNOWN")
            self.assertEqual(first["catalog_revision"], revision)
            second = registry.catalog(cursor=first["next_cursor"], limit=2)
            self.assertEqual([item["family_id"] for item in second["items"]],
                             ["family-002"])
            self.assertIsNone(second["next_cursor"])
            self.assertEqual(registry.connection.execute("PRAGMA query_only").fetchone()[0], 1)
            with self.assertRaises(sqlite3.OperationalError):
                registry.connection.execute("DELETE FROM tool_family")

    def test_deterministic_revision_independent_of_input_order_and_time(self):
        records = synthetic_registry(7)
        first = self.build(records, built_at="first")
        second_path = self.root / "second.sqlite"
        reordered = copy.deepcopy(records)
        for rows in reordered.values():
            rows.reverse()
        second = build_registry(second_path, reordered, built_at="second")
        self.assertEqual(first, second)
        with InventoryRegistry(self.path) as one, InventoryRegistry(second_path) as two:
            self.assertEqual(one.catalog(limit=3), two.catalog(limit=3))
        third = build_registry(self.root / "third.sqlite", records,
                               generation_id="next-generation")
        self.assertNotEqual(first, third)

    def test_bounded_multi_page_filter_search_sort_and_stable_tie_break(self):
        records = synthetic_registry(137)
        records["tool_families"][5]["display_name"] = "Synthetic Tool 004"
        self.build(records)
        with InventoryRegistry(self.path) as registry:
            seen, cursor = [], None
            while True:
                page = registry.catalog(limit=17, cursor=cursor)
                seen.extend(item["family_id"] for item in page["items"])
                cursor = page["next_cursor"]
                if cursor is None:
                    break
            self.assertEqual(len(seen), 137)
            self.assertEqual(len(set(seen)), 137)
            self.assertLess(seen.index("family-004"), seen.index("family-005"))
            filtered = registry.catalog(category="shelf", query="SYNTHETIC tool",
                                        sort="category", limit=100)
            self.assertEqual(len(filtered["items"]), 69)
            self.assertTrue(all("shelf" in item["category_ids"]
                                for item in filtered["items"]))
            self.assertEqual(registry.catalog(query="no-match")["items"], [])

    def test_cursor_query_filter_sort_and_revision_binding(self):
        self.build(synthetic_registry(5))
        with InventoryRegistry(self.path) as registry:
            cursor = registry.catalog(limit=1)["next_cursor"]
            self.assertLessEqual(len(cursor), 512)
            for arguments in ({"query": "other"}, {"category": "python"},
                              {"sort": "category"}):
                with self.assertRaises(CatalogError) as caught:
                    registry.catalog(limit=1, cursor=cursor, **arguments)
                self.assertEqual(caught.exception.status, 400)
            for bad in ("!", "A" * 513, json.dumps({"index": 1}), 7):
                with self.assertRaises(CatalogError) as caught:
                    registry.catalog(cursor=bad)
                self.assertEqual(caught.exception.status, 400)
        newer = self.root / "new.sqlite"
        build_registry(newer, synthetic_registry(5), generation_id="new")
        with InventoryRegistry(newer) as registry:
            with self.assertRaises(CatalogError) as caught:
                registry.catalog(limit=1, cursor=cursor)
            self.assertEqual(caught.exception.status, 409)

    def test_bounds_and_duplicate_identifiers(self):
        records = synthetic_registry()
        records["tool_families"].append(copy.deepcopy(records["tool_families"][0]))
        with self.assertRaisesRegex(RegistryError, "duplicate family"):
            self.build(records)
        self.assertFalse(self.path.exists())
        self.build()
        with InventoryRegistry(self.path) as registry:
            for arguments in ({"limit": 0}, {"limit": 101}, {"query": "x" * 129},
                              {"category": "../escape"}, {"sort": "bad"}):
                with self.assertRaises(CatalogError):
                    registry.catalog(**arguments)

    def test_foreign_key_and_status_rejection(self):
        for collection, field, value in (
            ("file_candidates", "provenance_id", "missing"),
            ("tool_packages", "family_id", "missing"),
            ("tool_families", "inventory_status", "VERIFIED"),
            ("tool_families", "verification_status", "INVALID"),
            ("tool_packages", "source_kind", "INVALID"),
            ("evidence", "grade", "INVALID"),
        ):
            with self.subTest(collection=collection, field=field):
                records = synthetic_registry()
                records[collection][0][field] = value
                with self.assertRaises(RegistryError):
                    self.build(records)
                self.assertFalse(self.path.exists())

    def test_evidence_claim_and_verified_grade_not_promoted(self):
        records = synthetic_registry()
        records["evidence"][0]["subject_id"] = "missing"
        with self.assertRaisesRegex(RegistryError, "evidence subject"):
            self.build(records)
        records = synthetic_registry()
        records["claims"][0]["subject_id"] = "family-001"
        with self.assertRaisesRegex(RegistryError, "claim evidence"):
            self.build(records)
        records = synthetic_registry()
        records["tool_families"][0]["verification_status"] = "VERIFIED"
        with self.assertRaisesRegex(RegistryError, "runtime claim"):
            self.build(records)
        records = synthetic_registry()
        records["claims"][0]["claim_class"] = "RUNTIME_RESULT"
        with self.assertRaisesRegex(RegistryError, "verified evidence"):
            self.build(records)

    def test_path_leakage_and_unsafe_relative_path_rejected(self):
        records = synthetic_registry()
        records["tool_families"][0]["description"] = "C:" + chr(92) + "Users" + chr(92) + "private"
        with self.assertRaisesRegex(RegistryError, "local path"):
            self.build(records)
        for unsafe in ("../escape.py", "folder" + chr(92) + "tool.py"):
            records = synthetic_registry()
            records["file_candidates"][0]["relative_path"] = unsafe
            with self.assertRaisesRegex(RegistryError, "relative path"):
                self.build(records)
        records = synthetic_registry()
        records["tool_families"][0]["description"] = "see /tmp/private"
        with self.assertRaisesRegex(RegistryError, "local path"):
            self.build(records)
        records = synthetic_registry()
        records["provenance"][0]["local_ref_id"] = "C:" + chr(92) + "private"
        with self.assertRaisesRegex(RegistryError, "local reference"):
            self.build(records)
        self.build()
        with InventoryRegistry(self.path) as registry:
            payload = json.dumps(registry.catalog())
            self.assertNotIn("fixture/tool.py", payload)
            self.assertNotIn(str(self.root), payload)

    def test_free_text_allows_safe_separators_and_keeps_revision_stable(self):
        records = synthetic_registry()
        records["tool_families"][0]["display_name"] = "Shelf/Tools"
        records["tool_families"][0]["description"] = (
            "Maps A/B and Ctrl" + chr(92) + "Shift; see https://example.test/help"
        )
        records["tool_packages"][0]["version_label"] = "2026/1"
        records["evidence"][0]["claim"] = "Synthetic input/output report"
        records["evidence"][0]["limitations"] = ["A" + chr(92) + "B is only notation"]
        records["claims"][0]["value"] = "A/B"
        revision = self.build(records)
        another = self.root / "same.sqlite"
        self.assertEqual(revision, build_registry(another, copy.deepcopy(records)))
        with InventoryRegistry(self.path) as registry:
            result = registry.catalog(query="A/B")
            self.assertEqual(len(result["items"]), 1)
            self.assertEqual(result["items"][0]["description"],
                             records["tool_families"][0]["description"])
            self.assertEqual(registry.connection.execute(
                "SELECT version_label FROM tool_package WHERE package_id='package-000'"
            ).fetchone()[0], "2026/1")

    def test_free_text_rejects_absolute_paths_inside_prose(self):
        backslash = chr(92)
        examples = (
            "Open C:" + backslash + "Users" + backslash + "private",
            "See " + backslash * 2 + "server" + backslash + "share",
            "Read /tmp/private",
            "See (" + backslash + "Windows" + backslash + "private)",
        )
        for value in examples:
            with self.subTest(value=value):
                records = synthetic_registry()
                records["tool_families"][0]["description"] = value
                with self.assertRaisesRegex(RegistryError, "local path"):
                    self.build(records)
                self.assertFalse(self.path.exists())

    def test_catalog_invalid_types_return_400(self):
        self.build()
        cases = (
            ({"query": []}, "bad_query"),
            ({"query": None}, "bad_query"),
            ({"category": []}, "bad_category"),
            ({"category": {}}, "bad_category"),
            ({"category": 0}, "bad_category"),
            ({"category": False}, "bad_category"),
            ({"category": None}, "bad_category"),
            ({"sort": []}, "bad_sort"),
            ({"sort": {}}, "bad_sort"),
            ({"cursor": []}, "bad_cursor"),
            ({"cursor": {}}, "bad_cursor"),
            ({"cursor": 0}, "bad_cursor"),
            ({"limit": []}, "bad_limit"),
            ({"limit": False}, "bad_limit"),
            ({"limit": "1"}, "bad_limit"),
        )
        with InventoryRegistry(self.path) as registry:
            for arguments, code in cases:
                with self.subTest(arguments=arguments):
                    with self.assertRaises(CatalogError) as caught:
                        registry.catalog(**arguments)
                    self.assertEqual((caught.exception.status, caught.exception.code),
                                     (400, code))

    def test_reader_rejects_tampered_revision(self):
        self.build()
        connection = sqlite3.connect(self.path)
        connection.execute("UPDATE registry_meta SET revision_sha256=?", ("0" * 64,))
        connection.commit()
        connection.close()
        with self.assertRaisesRegex(RegistryError, "revision mismatch"):
            InventoryRegistry(self.path)

    def test_sql_constraints_enforced_directly(self):
        self.build()
        connection = sqlite3.connect(self.path)
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            for statement, values in (
                ("INSERT INTO provenance VALUES (?, ?, ?, ?, ?)",
                 ("prov-synthetic", "manual_record", "ref-other", "UNKNOWN", "UNKNOWN")),
                ("INSERT INTO provenance VALUES (?, ?, ?, ?, ?)",
                 ("prov-bad", "manual_record", "ref-other", "UNKNOWN", "INVALID")),
                ("INSERT INTO tool_package VALUES (?, ?, ?, ?, ?, ?)",
                 ("package-bad", "missing", "UNKNOWN", "UNKNOWN", "unknown", "prov-synthetic")),
            ):
                with self.subTest(statement=statement, values=values):
                    with self.assertRaises(sqlite3.IntegrityError):
                        connection.execute(statement, values)
                    connection.rollback()
        finally:
            connection.close()

    def test_builder_rolls_back_and_closes_on_revision_failure(self):
        with mock.patch("toolvault.core.inventory_registry._revision",
                        side_effect=RegistryError("injected revision failure")):
            with self.assertRaisesRegex(RegistryError, "revision failure"):
                self.build()
        self.assertFalse(self.path.exists())
        self.assertEqual(list(self.root.iterdir()), [])
        revision = self.build()
        with InventoryRegistry(self.path) as registry:
            self.assertEqual(registry.revision, revision)
            self.assertEqual(registry.generation_id, "synthetic")
            self.assertEqual(registry.root_id, "synthetic")

    def test_target_exclusive_and_no_extra_files(self):
        self.build()
        with self.assertRaisesRegex(RegistryError, "already exists"):
            self.build()
        self.assertEqual([item.name for item in self.root.iterdir()], ["registry.sqlite"])


if __name__ == "__main__":
    unittest.main()
