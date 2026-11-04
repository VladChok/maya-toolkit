"""The new tool must remain discoverable through the existing index."""
import json
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]


class CatalogTests(unittest.TestCase):
    def test_unique_id_in_existing_registry(self):
        entries=json.loads((ROOT/"contracts/maya_knowledge_index.json").read_text())["entries"]
        ids=[e["id"] for e in entries]
        self.assertEqual(len(ids),len(set(ids)))
        self.assertEqual(ids.count("MAYA-024"),1)

    def test_tool_entry_resolves_to_implementation_card_skill_tests_and_evidence(self):
        entries=json.loads((ROOT/"contracts/maya_knowledge_index.json").read_text())["entries"]
        tool=next(e for e in entries if e["id"]=="MAYA-024")
        for key in ("source_path","tool_card","skill_path","test_path","validation_record"):
            path=(ROOT/tool[key]).resolve()
            self.assertTrue(path.is_relative_to(ROOT.resolve()))
            self.assertTrue(path.is_file(),key)


if __name__=="__main__":
    unittest.main()
