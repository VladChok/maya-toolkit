"""No Maya or external asset files required for diagnostic display/authority regression tests."""
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from maya_toolkit.forge import sid_head
from maya_toolkit.forge.__main__ import arguments


class SidHeadTests(unittest.TestCase):
    def setUp(self):
        self.pixels = np.zeros((256,256,4),np.uint8)
        self.samples = []
        for i in range(30):
            name = list(sid_head.FACES)[int(i>=15)]
            rgb = [151+i,105,51] if i<15 else [39,30,24]
            self.samples.append([i,15,*rgb,name])
            self.pixels[15,i] = [*rgb,255]

    def test_only_explicit_diagnostic(self):
        common = ['--config','host.json','diagnose','model.glb','--source-sha256','0'*64]
        self.assertFalse(arguments(common).sid_head)
        self.assertTrue(arguments(common+['--sid-head']).sid_head)
        with tempfile.TemporaryDirectory() as root:
            wrong = Path(root)/'fake.glb'
            wrong.write_bytes(b'not the source')
            with self.assertRaisesRegex(ValueError,'HOLD_SID_HEAD_DIGEST'):
                sid_head.stage_provenance(wrong,Path(root),dict(source_sha256='0'*64,profile='INSPECT_ONLY'))

    def test_attachment_substitution(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            (folder/'Head_Receipt.json').write_text('{}')
            with self.assertRaises(ValueError):
                sid_head.provenance(folder)

    def test_transfer_function_and_coverage(self):
        self.assertAlmostEqual(sid_head.srgb(np.array([.18]))[0], .4613561295)
        sid_head.verify_samples(self.pixels,self.samples)
        with self.assertRaisesRegex(ValueError,'COVERAGE'):
            sid_head.verify_samples(self.pixels,self.samples[:15]*2)
        changed = [row[:-1]+['P01B_skin'] for row in self.samples]
        with self.assertRaisesRegex(ValueError,'COVERAGE'):
            sid_head.verify_samples(self.pixels,changed)

    def test_substituted_ignored_or_wrong_gamma_rejected(self):
        self.pixels[15,0,0] = 154
        with self.assertRaisesRegex(ValueError,'DISPLAY_PIXEL'):
            sid_head.verify_samples(self.pixels,self.samples)
        self.pixels[:,:,0:3] = 128
        with self.assertRaisesRegex(ValueError,'DISPLAY_PIXEL'):
            sid_head.verify_samples(self.pixels,self.samples)
        self.assertTrue(all(v>2 for v in sid_head.control_errors(self.pixels,self.samples).values()))

    def test_control_rejects_same_image(self):
        with self.assertRaisesRegex(ValueError,'RENDER_CONTROL'):
            sid_head.control_errors(self.pixels,self.samples)
