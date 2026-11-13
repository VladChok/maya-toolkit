import ast
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tools")]
from code_mode_p032b_stage import default_off, port_module, private_defaults
from maya_toolkit.code_mode.p032b.changes import first_changes


class SourceGuards(unittest.TestCase):
    def test_open_denied_before_any_vendor_statement(self):
        patched = port_module(b'def openCommandPort(port):\n    """doc"""\n    open_socket(port)\n'
                              b'def listCommandPorts():\n    return list(active)\n')
        opened, listed = ast.parse(patched).body
        self.assertEqual(1, len(opened.body))
        self.assertEqual("FORGE_DISPOSABLE_COMMAND_PORT_DISABLED", opened.body[0].value.value)
        self.assertIn("return list(active)", ast.unparse(listed))

    def test_ambiguous_vendor_default_denied(self):
        pref = b'-iv "commandportOpenByDefault" 1'
        self.assertTrue(default_off(pref).endswith(b" 0"))
        for source in (b"", pref + pref):
            with self.assertRaises(RuntimeError):
                default_off(source)

    def test_diff_bounds_and_preserves_input(self):
        values = [[1], [2], [3]]
        diffs = first_changes({"a": values}, {"a": [[0], [1], [2]]}, 2)
        self.assertEqual([["a", 0, 0], ["a", 1, 0]], [d["path"] for d in diffs])
        self.assertEqual([[1], [2], [3]], values)

    def test_startup_execution_off_and_hash_protection_on(self):
        sample = (b'-iv "SafeModeExecUserSetupScript" 1\n-iv "SafeModeUserSetupHashOption" 1\n'
                  b'-iv "commandportOpenByDefault" 1')
        safe = private_defaults(sample)
        self.assertIn(b'"SafeModeExecUserSetupScript" 0', safe)
        self.assertIn(b'"SafeModeUserSetupHashOption" 1', safe)
        with self.assertRaises(RuntimeError):
            private_defaults(sample.replace(b'HashOption" 1', b'HashOption" 0'))

    def test_diff_added_property_and_private_string(self):
        delta = first_changes({"text": "sensitive-before"}, {"text": "sensitive-after", "extra": None})
        self.assertEqual("added", delta[0]["kind"])
        self.assertNotIn("sensitive", str(delta))
