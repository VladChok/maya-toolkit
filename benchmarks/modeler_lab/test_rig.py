"""Exercise the Maya call surface against a recorder, without any Maya installation."""
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import shutil

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modeler_lab import capture,plan,admitted
from modeler_lab.test_lab import sample
from modeler_lab.host import Host


class Recorder:
    def __init__(self,scene):
        self.scene=scene
        self.cameras={}
        self.panels={}
        self.wires={}
        self.calls=[]

    def about(self,**kw):return 20260300
    def file(self,**kw):return str(self.scene)
    def internalVar(self,**kw):return str(self.scene.parent/'profile')
    def currentUnit(self,**kw):return 'cm'
    def currentTime(self,**kw):return 1
    def refresh(self,**kw):pass
    def window(self,**kw):return 'win'
    def showWindow(self,*args):pass
    def paneLayout(self,**kw):return 'pane'

    def camera(self,**kw):
        name=kw['name']
        self.cameras[name]=kw
        return name,name+'Shape'

    def getAttr(self,plug):
        name,attr=plug.split('Shape.')
        return self.cameras[name][attr]

    def xform(self,cam,**kw):
        if kw.get('q'):
            return self.cameras[cam]['matrix']
        self.cameras[cam]['matrix']=kw['matrix']

    def modelPanel(self,*args,**kw):
        if args:
            return self.panels[args[0]]
        name='panel'+str(len(self.panels))
        self.panels[name]=kw['camera']
        return name

    def modelEditor(self,panel,**kw):
        if kw.get('q'):
            return self.wires[panel]
        if 'wireframeOnShaded' in kw:
            self.wires[panel]=kw['wireframeOnShaded']

    def playblast(self,**kw):
        self.calls.append(kw)
        panel=kw['editorPanelName']
        scene=self.panels[panel][4:]+('_wire' if self.wires[panel] else '')+'.png'
        shutil.copyfile(plan.source.VIEWS/scene,kw['completeFilename'])


class TestRig(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=plan.LAB/'temp')
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.folder=self.root/'A'
        self.profile=self.folder/'profile'
        self.profile.mkdir(parents=True)
        self.scene=self.folder/'Tron.ma'
        shutil.copyfile(plan.source.SOURCE/'Tron_baseline.ma',self.scene)
        self.c=Recorder(self.scene)
        p=patch.object(capture,'LAB',self.root.parent)
        p.start()
        self.addCleanup(p.stop)
        self.rig=capture.Rig(self.c,self.scene,self.profile)

    def test_open_isolated(self):
        from unittest.mock import MagicMock
        c=MagicMock()
        c.about.return_value=20260300
        c.currentUnit.return_value='cm'
        c.internalVar.return_value=str(self.profile)
        c.optionVar.return_value=False
        c.ls.return_value=[]
        c.file.side_effect=['',False,None,str(self.scene)]
        with patch.object(plan,'LAB',self.root.parent):
            admitted.open_copy(c,self.folder)
        opened=c.file.call_args_list[2]
        self.assertEqual(opened.args,(self.scene.as_posix(),))
        self.assertEqual(opened.kwargs,dict(open=True,executeScriptNodes=False,loadReferenceDepth='none',prompt=False))

    def test_never_replace_scene(self):
        with patch.object(plan,'LAB',self.root.parent),self.assertRaisesRegex(ValueError,'NONEMPTY_OR_FOREIGN'):
            admitted.open_copy(self.c,self.folder)

    def test_four_views(self):
        target=self.folder/'frames'
        self.rig.capture(target,lambda:'witness')
        self.assertEqual(capture.frames(target),capture.frames(plan.source.VIEWS))
        self.assertEqual(len(self.c.calls),8)
        self.assertTrue(all(call['offScreen'] and not call['viewer'] and not call['showOrnaments']
                            and call['widthHeight']==(1200,1200) for call in self.c.calls))

    def test_changed_camera(self):
        self.c.cameras['Lab_front']['matrix'][0]=0
        with self.assertRaisesRegex(ValueError,'CAMERA_DRIFT'):
            self.rig.capture(self.folder/'frames',lambda:'witness')
        self.assertFalse(self.c.calls)

    def test_wrong_scene(self):
        self.c.scene=plan.source.SOURCE/'Tron_baseline.ma'
        with self.assertRaisesRegex(ValueError,'FOREIGN_MAYA'):
            self.rig.capture(self.folder/'frames',lambda:'witness')
        self.assertFalse(self.c.calls)

    def test_changed_history(self):
        seq=iter([1,2])
        with self.assertRaisesRegex(ValueError,'CAPTURE_MUTATED_SCENE'):
            self.rig.capture(self.folder/'frames',lambda:next(seq))

    def test_forge_binding(self):
        import modeler_mesh
        fake=Host.__new__(Host)
        fake.arm='B'
        fake.check=lambda:None
        m=sample()
        approved=fake.forge_validate(m)['payload_sha256']
        receipt={'status':'APPLIED','payload_sha256':approved,'sources_sha256':plan.contract()['mesh_backend']}
        with patch.object(modeler_mesh,'create',return_value=receipt) as create:
            with self.assertRaisesRegex(ValueError,'MISSING_PREVIEW'):
                fake.forge_create(sample(3))
            create.assert_not_called()
            fake.forge_create(m)
            create.assert_called_once_with(m,expected_sha256=approved)
            with self.assertRaisesRegex(ValueError,'MISSING_PREVIEW'):
                fake.forge_create(m)

    def test_forge_through_command(self):
        from modeler_lab.bridge import Forge
        from modeler_mesh import fake_maya,transaction,verify
        from modeler_mesh.host import probe
        with patch.dict(sys.modules):
            scene=fake_maya.Scene()
            c=fake_maya.install(scene)
            c.loadPlugin(str(transaction.PLUGIN))
            c.setAttr('throne.tx',1.)
            c.setAttr('throne.ty',2.)
            c.undo()
            inside=Host.__new__(Host)
            inside.arm='B'
            inside.check=lambda:None
            writer=Forge(self.root,lambda:probe(c),inside.forge_create,inside.forge_validate)
            before=probe(c)
            preview=writer.preview(sample())
            self.assertEqual(before,probe(c))
            result=writer.apply(preview['preview'])
            self.assertEqual(result['payload_sha256'],preview['sha256'])
            self.assertTrue(verify(result)['matches'])
            c.undo()
            self.assertEqual(before['uuids'],probe(c)['uuids'])
            c.redo()
            self.assertTrue(verify(result)['matches'])
            with self.assertRaisesRegex(ValueError,'NO_PREVIEW'):
                writer.apply(preview['preview'])

    def test_unclosed_arm(self):
        from time import monotonic
        plan.save(self.root/'plan.json',{})
        plan.save(self.folder/'started.json',{})
        permit=dict(arm='B',manual_once=True,scope='DISPOSABLE_MODELER_LAB',deadline=monotonic()+10,
                    plan_sha256=plan.pin(self.root/'plan.json'))
        with patch.object(plan,'verify'),self.assertRaisesRegex(ValueError,'PARALLEL_OR_UNCLOSED'):
            admitted.check(self.root,'B',permit)

    def test_no_permit(self):
        with self.assertRaisesRegex(ValueError,'NOT_ADMITTED'):
            admitted.check(self.root,'B',dict(arm='A'))


if __name__=='__main__':
    unittest.main()
