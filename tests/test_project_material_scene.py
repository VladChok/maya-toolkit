"""Custody gates run before spawning arbitrary native scene readers."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from maya_toolkit.forge import material_scene as scene


class MaterialSceneCustodyTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.pins={}
        for name in (scene.SOURCE,scene.IMAGE,scene.SCENE):
            raw=name.encode()
            (self.root/name).write_bytes(raw)
            self.pins[name]=hashlib.sha256(raw).hexdigest()
        self.doc=dict(schema=scene.SCHEMA,source_sha256=self.pins[scene.SOURCE],scene_sha256=self.pins[scene.SCENE],
                      image_sha256=self.pins[scene.IMAGE],binding={'sampling_equivalence':'NOT_VERIFIED'})
        raw=json.dumps(self.doc).encode()
        (self.root/scene.CONTRACT).write_bytes(raw)
        self.pin=hashlib.sha256(raw).hexdigest()

    def check(self):
        return scene._custody(self.root,self.pin,self.pins[scene.SOURCE])

    def test_member_substitution_or_forged_contract(self):
        self.assertEqual(self.check(),self.doc)
        for name in (scene.SCENE,scene.IMAGE,scene.SOURCE,scene.CONTRACT):
            path=self.root/name
            original=path.read_bytes()
            path.write_bytes(original+b'altered')
            with self.subTest(name=name),self.assertRaisesRegex(ValueError,'HOLD_PROJECT_SEAL_MEMBERS'):
                self.check()
            path.write_bytes(original)

    def test_extra_members_and_mismatched_source(self):
        (self.root/'unused').mkdir()
        with self.assertRaisesRegex(ValueError,'HOLD_PROJECT_SEAL_MEMBERS'):
            self.check()
        (self.root/'unused').rmdir()
        with self.assertRaisesRegex(ValueError,'HOLD_PROJECT_SEAL'):
            scene._custody(self.root,self.pin,'0'*64)
