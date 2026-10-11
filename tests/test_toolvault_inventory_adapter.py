"""Isolated inventory adapter checks using synthetic metadata only."""
import copy
import os
import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from toolvault.core.contracts import validate_catalog
from toolvault.core.inventory_adapter import (
    UNKNOWN, InventoryError, _is_link_or_reparse, normalize_inventory,
    scan_metadata, to_catalog_v01,
)


def synthetic_record(tool_id="inv-example"):
    return {
        "tool_id": tool_id,
        "display_name": "Synthetic Shelf Helper",
        "version": UNKNOWN,
        "category": "python",
        "description": UNKNOWN,
        "source_kind": UNKNOWN,
        "compatibility": UNKNOWN,
        "dependencies": UNKNOWN,
        "inventory_status": "DISCOVERED",
        "verification_status": UNKNOWN,
        "provenance": {"kind": "manual_record", "reference_id": "synthetic-1"},
        "evidence": [],
        "facts": {"entry_type": "regular_file", "size_bytes": 12},
        "analyzer_inferences": [],
        "runtime_results": [],
    }


class InventoryAdapterTests(unittest.TestCase):
    def test_unknowns_and_existing_catalog_projection(self):
        record = synthetic_record()
        normalized = normalize_inventory([record])
        self.assertEqual(normalized[0]["source_kind"], UNKNOWN)
        self.assertEqual(normalized[0]["verification_status"], UNKNOWN)
        self.assertEqual(normalized[0]["dependencies"], UNKNOWN)
        self.assertEqual(normalized[0]["compatibility"], UNKNOWN)
        projected = to_catalog_v01(normalized)
        self.assertIs(validate_catalog(projected), projected)
        self.assertEqual(projected["sources"], [])
        self.assertEqual(projected["source_fingerprints"], [])
        self.assertEqual(projected["package_versions"][0]["declared_dependencies"], [UNKNOWN])
        self.assertEqual(projected["installed_states"][0]["state"], "unknown")
        self.assertEqual(projected["license_assessments"][0]["status"], "unknown")

    def test_duplicate_ids_and_invalid_provenance_rejected(self):
        record = synthetic_record()
        with self.assertRaisesRegex(InventoryError, "duplicate tool ID"):
            normalize_inventory([record, copy.deepcopy(record)])
        bad = copy.deepcopy(record)
        bad["provenance"]["reference_id"] = "../escape"
        with self.assertRaisesRegex(InventoryError, "provenance reference"):
            normalize_inventory([bad])
        bad = copy.deepcopy(record)
        bad["tool_id"] = "../escape"
        with self.assertRaisesRegex(InventoryError, "tool ID"):
            normalize_inventory([bad])

    def test_reported_evidence_is_not_promoted(self):
        record = synthetic_record()
        record["verification_status"] = "REPORTED"
        record["evidence"] = [{
            "evidence_id": "ev-synthetic-report", "grade": "reported_test",
            "reference_id": "local-result-1",
            "claim": "A synthetic report claims a test passed.",
            "limitations": ["No runtime reproduction"],
        }]
        projected = to_catalog_v01([record])
        self.assertEqual(projected["evidence"][0]["grade"], "reported_test")
        self.assertEqual(projected["evidence"][0]["origin_ref"], "local-result:local-result-1")
        self.assertEqual(projected["tools"][0]["evidence_ids"], ["ev-synthetic-report"])
        record["verification_status"] = "VERIFIED"
        with self.assertRaisesRegex(InventoryError, "lacks runtime"):
            normalize_inventory([record])

    def test_runtime_compatibility_needs_verified_evidence(self):
        record = synthetic_record()
        record["compatibility"] = {
            "maya_version": "2026.3", "verdict": "COMPATIBLE",
            "basis": "RUNTIME", "evidence_ids": [],
        }
        with self.assertRaisesRegex(InventoryError, "lacks verified evidence"):
            normalize_inventory([record])

    def test_scan_uses_metadata_only_and_stable_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Nested").mkdir()
            (root / "Nested" / "helper.py").write_text("synthetic text", encoding="utf-8")
            (root / "menu.mel").write_text("synthetic text", encoding="utf-8")
            (root / "notes.txt").write_text("synthetic text", encoding="utf-8")
            with mock.patch.object(Path, "read_bytes", side_effect=AssertionError("content read")), mock.patch.object(
                    Path, "read_text", side_effect=AssertionError("content read")):
                first, counts = scan_metadata(root)
                second, _ = scan_metadata(root)
            self.assertEqual(first, second)
            self.assertEqual(counts["candidates"], 2)
            self.assertEqual(counts["unsupported_files"], 1)
            self.assertEqual({row["category"] for row in first}, {"python", "mel"})
            self.assertTrue(all(row["verification_status"] == UNKNOWN for row in first))
            self.assertTrue(all(row["evidence"] == [] and row["runtime_results"] == []
                                for row in first))
            self.assertTrue(all(row["provenance"]["reference_id"].startswith("fs-")
                                for row in first))
            self.assertTrue(all(directory not in str(row) for row in first))
            self.assertEqual(len(to_catalog_v01(first)["tools"]), 2)

    def test_bounds_and_reparse_rejection(self):
        fake = SimpleNamespace(st_mode=stat.S_IFREG,
                               st_file_attributes=getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))
        if getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
            self.assertTrue(_is_link_or_reparse(fake))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "tool.py").write_text("synthetic text", encoding="utf-8")
            (root / "nested").mkdir()
            with self.assertRaisesRegex(InventoryError, "entry limit"):
                scan_metadata(root, max_entries=1)
            with self.assertRaisesRegex(InventoryError, "depth limit"):
                scan_metadata(root, max_depth=0)

    def test_external_symlink_rejected_when_supported(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as outside:
            root = Path(directory)
            target = Path(outside) / "external.py"
            target.write_text("synthetic text", encoding="utf-8")
            try:
                os.symlink(target, root / "linked.py")
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"symlink creation unavailable: {type(exc).__name__}")
            with self.assertRaisesRegex(InventoryError, "link or reparse"):
                scan_metadata(root)


if __name__ == "__main__":
    unittest.main()
