from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from maya_toolkit import preserve_scene as scene, preserve_material as pbr


class PreserveTests(unittest.TestCase):
    def test_authored_basis_uses_sign(self):
        src={'attributes':{'NORMAL':np.array([[0,0,1],[0,0,1]]),'TANGENT':np.array([[1,0,0,1],[1,0,0,-1]])}}
        _,b,_=pbr.basis(src)
        self.assertEqual(b.tolist(),[[0,1,0],[0,-1,0]])

    def test_packed_channels_and_sampling(self):
        nodes,links,settings=pbr.network()
        self.assertEqual(links['PbrSurface.metalness'],'PbrMR.outColorB')
        self.assertEqual(links['PbrSurface.specularRoughness'],'PbrMR.outColorG')
        self.assertEqual(links['PbrTwice.input1'],'PbrNormal.outColor')
        self.assertEqual(settings['PbrSigned.input3D[1]'],(1,1,1))
        self.assertEqual(nodes['PbrWorld'],'aiSpaceTransform')

    def test_no_partial_publication_or_overwrite(self):
        def fault(scratch,*args):
            scratch.mkdir()
            (scratch/scene.SCENE).write_bytes(b'partial')
            raise RuntimeError('injected crash')
        with tempfile.TemporaryDirectory() as tmp, patch.object(scene.native,'qa_host'), patch.object(scene,'_build',side_effect=fault):
            root=Path(tmp)
            dest=root/'result'
            with self.assertRaisesRegex(RuntimeError,'injected crash'):
                scene.build(dest,None,None,None,None,None,root,None)
            self.assertEqual(list(root.iterdir()),[])
            dest.mkdir()
            with self.assertRaisesRegex(ValueError,'HOLD_EXISTING_PACKAGE'):
                scene.build(dest,None,None,None,None,None,root,None)
            with self.assertRaisesRegex(ValueError,'HOLD_PACKAGE_LOCATION'):
                scene.build(root/'imports'/'out',None,None,None,None,None,root,None)

    def test_pending_payload_cannot_be_opened(self):
        with tempfile.TemporaryDirectory(prefix='.preserve-pending-') as tmp:
            with self.assertRaisesRegex(ValueError,'HOLD_PENDING_PACKAGE'):
                scene.custody(Path(tmp),'0'*64)
