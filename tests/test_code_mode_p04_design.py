from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from maya_toolkit.code_mode.p031.registry import Registry, VERSION, Denied


class ModelingAdmissionBoundary(unittest.TestCase):
    def test_every_proposed_modeling_id_remains_denied(self):
        proposals = (ROOT/'docs/architecture/forge/code-mode-trial/P04-MODELING-DESIGN.md').read_text(encoding='utf8')
        names = [line.split('|')[1].strip() for line in proposals.splitlines() if line.startswith(
                 ('| geometry.','| uv.','| material.','| scene.','| repair.'))]
        self.assertEqual(len(names),6)
        for name in names:
            with self.subTest(name=name), self.assertRaises(Denied):
                Registry(isolated=True).validate(name,{},VERSION)
