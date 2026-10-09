"""Fixture-only contract tests; no Maya or source execution."""
import json
import unittest
from pathlib import Path

from toolvault.core.contracts import ContractError, validate_catalog

FIXTURE = Path(__file__).resolve().parents[1] / "toolvault" / "fixtures" / "catalog-v0.1.json"


def data():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


class ContractTests(unittest.TestCase):
    def test_fixture_schema_and_references(self):
        catalog = validate_catalog(data())
        self.assertEqual(len(catalog["tools"]), 3)
        self.assertEqual({tool["kind"] for tool in catalog["tools"]}, {"python", "mel", "plugin"})

    def test_missing_package_reference_rejected(self):
        fixture = data()
        fixture["tools"][0]["package_version_ids"] = ["missing"]
        with self.assertRaises(ContractError):
            validate_catalog(fixture)

    def test_missing_evidence_reference_rejected(self):
        fixture = data()
        fixture["tools"][0]["evidence_ids"] = ["missing"]
        with self.assertRaises(ContractError):
            validate_catalog(fixture)

    def test_traversal_and_absolute_source_paths_rejected(self):
        for path in ("../secret.txt", "/etc/passwd", "C:\\Users\\private.txt", "a//b", "a/./b"):
            with self.subTest(path=path):
                fixture = data()
                fixture["sources"][0]["relative_path"] = path
                with self.assertRaises(ContractError):
                    validate_catalog(fixture)

    def test_reported_test_cannot_prove_runtime_compatibility(self):
        fixture = data()
        fixture["compatibility_assessments"][0].update(
            verdict="compatible", basis="runtime", evidence_ids=["ev-python-report"]
        )
        with self.assertRaises(ContractError):
            validate_catalog(fixture)

    def test_license_clearance_requires_source(self):
        fixture = data()
        fixture["license_assessments"][0]["status"] = "cleared"
        with self.assertRaises(ContractError):
            validate_catalog(fixture)

    def test_orphan_fingerprint_rejected(self):
        fixture = data()
        fixture["source_fingerprints"][0]["source_id"] = "missing"
        with self.assertRaises(ContractError):
            validate_catalog(fixture)

    def test_cross_tool_evidence_reference_rejected(self):
        fixture = data()
        fixture["license_assessments"][1]["evidence_ids"] = ["ev-python-report"]
        with self.assertRaises(ContractError):
            validate_catalog(fixture)

    def test_unknown_states_remain_explicit(self):
        fixture = validate_catalog(data())
        self.assertEqual(fixture["installed_states"][0]["state"], "unknown")
        self.assertEqual(fixture["license_assessments"][0]["status"], "unknown")
        self.assertEqual(fixture["compatibility_assessments"][0]["verdict"], "unknown")
        self.assertEqual(fixture["evidence"][1]["grade"], "reported_test")


if __name__ == "__main__":
    unittest.main()
