"""Direct route command life cycle on a minimal in-process Maya API recorder."""
import sys
from pathlib import Path
import unittest
import runpy
from types import ModuleType
from unittest.mock import MagicMock,patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modeler_lab import direct
from modeler_lab.test_lab import sample


class DirectTests(unittest.TestCase):
    def setUp(self):
        maya=ModuleType('maya')
        maya.api=ModuleType('maya.api')
        maya.api.OpenMaya=MagicMock()
        maya.cmds=MagicMock()
        self.c=maya.cmds
        self.c.pluginInfo.side_effect=lambda *a,**kw: str(direct.PLUGIN) if kw.get('path') else True
        self.om=maya.api.OpenMaya
        self.om.MPxCommand=object
        modules=patch.dict(sys.modules,{'maya':maya,'maya.api':maya.api,
                                       'maya.api.OpenMaya':self.om,'maya.cmds':self.c})
        modules.start()
        self.addCleanup(modules.stop)
        self.cmd=runpy.run_path(str(direct.PLUGIN))['Direct']()
        setattr(self.c,direct.COMMAND,lambda:self.cmd.doIt(None))

    def test_native_arguments_and_undo(self):
        mesh=sample()
        direct.create(mesh)
        fn=self.om.MFnMesh.return_value
        self.assertTrue(self.cmd.isUndoable())
        self.assertEqual(fn.create.call_args.args[2],sum(mesh['faces'],[]))
        fn.assignUVs.assert_called_once_with([3]*4,list(range(12)))
        self.assertEqual(fn.setFaceVertexNormals.call_args.args[1],[0]*3+[1]*3+[2]*3+[3]*3)
        shape=self.cmd.shape
        self.cmd.undoIt()
        self.assertFalse(self.cmd.live)
        self.cmd.redoIt()
        self.assertIs(shape,self.cmd.shape)
        self.assertTrue(self.cmd.live)
        self.assertIsNone(direct.take())

    def test_partial_failure(self):
        self.om.MFnMesh.return_value.assignUVs.side_effect=ValueError('UV')
        with self.assertRaisesRegex(RuntimeError,'DIRECT_UNKNOWN'):
            direct.create(sample())
        self.assertFalse(self.cmd.isUndoable())
        self.assertFalse(self.cmd.live)
        self.om.MDagModifier.return_value.doIt.assert_called_once()
        self.assertIsNone(direct.take())

    def test_no_request(self):
        self.cmd.doIt(None)
        self.om.MFnMesh.assert_not_called()
        self.assertFalse(self.cmd.isUndoable())

    def test_wrong_plugin(self):
        self.c.pluginInfo.side_effect=lambda *a,**kw:'other.py' if kw.get('path') else True
        with self.assertRaisesRegex(RuntimeError,'DIRECT_PLUGIN'):
            direct.create(sample())
        self.om.MFnMesh.assert_not_called()


if __name__=='__main__':
    unittest.main()
