"""Project diagnostics own no publication permission. Ordinary RC01 keeps the full UV requirement."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from maya_toolkit.agent_inspector.policy import digest
from maya_toolkit.forge import delivery, pipeline, project, store
from maya_toolkit.mirror_texture_transfer.files import sha256
from maya_toolkit.visual_inspector.analysis import open_package
from maya_toolkit.visual_inspector.presets import MODES, VIEWS


class ProjectBoundary(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.assets=self.root/'inputs'
        self.assets.mkdir()
        self.src=self.assets/'original.glb'
        self.src.write_bytes(b'no DCC invocation')
        jobs=self.root/'jobs'
        jobs.mkdir()
        self.job,self.state=store.create(jobs,self.src,'INSPECT_ONLY','keep')

    def test_source_pin_required_before_import(self):
        self.state['requested_pin']='1'*64
        with self.assertRaisesRegex(ValueError,'SOURCE_DIGEST'):
            pipeline.intake(self.job,self.state,None)
        self.assertEqual(self.state['gates']['G1'],'NOT_VERIFIED')
        self.assertFalse((self.job/'inputs/source.glb').exists())

    def test_relative_host_fields_denied_before_jobs_created(self):
        cfg={key:str(self.root/key) for key in ('jobs','mayapy','blender','mesh_scout','dependencies')}
        cfg.update(mayapy_sha256='a'*64,maya_exe_sha256='b'*64,blender_sha256='c'*64)
        out=self.root/'fresh-jobs'
        cfg['jobs']=str(out)
        for key in ('jobs','mayapy','blender','mesh_scout','dependencies'):
            path=self.root/'host.json'
            store.save(path,dict(cfg,**{key:'relative'}))
            with self.subTest(key=key), self.assertRaisesRegex(ValueError,'ABSOLUTE_HOST_PATH'):
                project.Host(path)
            self.assertFalse(out.exists())
        cfg['jobs']=str(self.root/'transit'/'..'/'dependencies'/'alias')
        store.save(path,cfg)
        with self.assertRaisesRegex(ValueError,'UNSAFE_LOCAL_PATH'):
            project.Host(path)
        self.assertFalse((self.root/'dependencies').exists())

    def test_verified_diagnostic_cannot_repair_or_export(self):
        self.state.update(status='DIAGNOSTIC_VERIFIED',approval_digest='a'*64)
        with self.assertRaisesRegex(ValueError,'REPAIR_NOT_AUTHORIZED'):
            pipeline.repair(None,self.job,self.state,'a'*64)
        with self.assertRaisesRegex(ValueError,'DELIVERY_NOT_AUTHORIZED'):
            delivery.publish(None,self.job,self.state)

    def test_forged_native_success_does_not_commit(self):
        self.state['requested_pin']=sha256(self.src)
        pipeline.intake(self.job,self.state,None)
        class Host:
            def run(_,phase,args,out):
                return dict(status='DIAGNOSTIC_VERIFIED',report_sha256='a'*64)
        with self.assertRaises((ValueError, OSError)):
            project.prepare(Host(),self.job,self.state)
        persisted=store.read(self.job/'state.json')
        self.assertNotEqual(persisted['status'],'DIAGNOSTIC_VERIFIED')
        self.assertNotIn('diagnostic',persisted['artifacts'])

    def test_foreign_conversion_and_visual_cannot_be_relabelled(self):
        pin=sha256(self.src)
        self.state['requested_pin']=pin
        pipeline.intake(self.job,self.state,None)
        for target in ('conversion','visual'):
            foreign='f'*64
            package=dict(package_id='capture',inputs={})
            def native(phase,args,out):
                convert=out/'convert'
                visual=out/'agent'/'Visual'
                convert.mkdir(parents=True)
                visual.mkdir(parents=True)
                (convert/'import.fbx').write_bytes(b'converted mesh')
                fbx=sha256(convert/'import.fbx')
                inputs=dict(model=fbx,project_source=pin)
                package['inputs']=dict(inputs,project_source=foreign if target=='visual' else pin)
                store.save(visual/'Package.json',package)
                report=visual.parent/'Agent_Report.json'
                store.save(report,dict(tool_id='MAYA-026',status='INSPECTION_ONLY',inputs=inputs,
                                       visual_package={'package_id':'capture'},actions=[]))
                meta=convert/'material_manifest.json'
                store.save(meta,dict(format='maya-fbx-bridge-v2',images=[],generated_fbx='import.fbx',
                                     source_sha256=foreign if target=='conversion' else pin))
                return dict(schema='forge-project-diagnostic/1',status='DIAGNOSTIC_VERIFIED',source_sha256=pin,
                            eligible_repairs=[],actions=[],asset_acceptance='NOT_VERIFIED',converted_fbx_sha256=fbx,
                            report_sha256=sha256(report),package_id='capture',images=31,source={'uv0':True},
                            unavailable={},comparison={'uv':'VERIFIED_CORNERS'},manifest_sha256=sha256(visual/'Package.json'),
                            conversion_sha256=sha256(meta))
            with self.subTest(target=target), patch.object(project,'open_package',return_value=(package,range(31))):
                with self.assertRaisesRegex(ValueError,'HOLD_DIAGNOSTIC_'):
                    project.prepare(SimpleNamespace(run=native),self.job,self.state)
            self.assertNotIn('diagnostic',store.read(self.job/'state.json')['artifacts'])

    def test_missing_uv_capture_is_opt_in_and_bound_to_native_absence(self):
        visual=self.root/'images'
        visual.mkdir()
        images={}
        for view in VIEWS:
            for mode in MODES:
                key=view+'_'+mode
                p=visual/(key+'.png')
                Image.new('RGB',(512,512),'gray').save(p)
                images[key]=dict(view=view,mode=mode,path=p.name,sha256=sha256(p))
        uv=dict(count=0,assigned_corners=0)
        doc=dict(tool_id='MAYA-028',schema_version=1,meshes={'shape':dict(uv_sets={'map1':uv})},
                 scene={'resolution':[512,512]}, images=images,cameras=dict.fromkeys(VIEWS),
                 checks=dict(all_views=False,project_camera_passes=True,images_readable=True,inputs_unchanged=True),
                 project_profile=dict(kind='project-no-uv/1',source_sha256='b'*64,
                                      unavailable={'UV_layout':'ABSENT_IN_SOURCE_AND_MAYA'}))
        def save():
            doc['package_id']=digest({k:v for k,v in doc.items() if k!='package_id'})
            (visual/'Package.json').write_text(json.dumps(doc),encoding='utf8')
        save()
        with self.assertRaises(ValueError):
            open_package(visual)
        self.assertEqual(len(open_package(visual,project_diagnostic=True)[1]),30)
        uv['assigned_corners']=3
        save()
        with self.assertRaises(ValueError):
            open_package(visual,project_diagnostic=True)
        uv['assigned_corners']=0
        save()
        (visual/'UV_layout.png').write_bytes(b'fabricated')
        with self.assertRaises(ValueError):
            open_package(visual,project_diagnostic=True)
        (visual/'UV_layout.png').unlink()
        (visual/'Front_textured.png').write_bytes(b'substitution')
        with self.assertRaises(ValueError):
            open_package(visual,project_diagnostic=True)
