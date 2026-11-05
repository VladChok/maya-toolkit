import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from maya_toolkit.forge import project, project_material as m, store


class TestBoundBaseColor(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.dir=Path(td.name)
        pin=hashlib.sha256(b'image').hexdigest()
        (self.dir/'textures').mkdir()
        path=self.dir/'textures'/(pin[:24]+'.png')
        path.write_bytes(b'image')
        name='Author'
        shader='MSMATP090000'+hashlib.sha256(name.encode()).hexdigest()[:12].upper()
        self.source=dict(triangles=3,material=dict(name=name),texture=dict(image_sha256=pin,sampler=dict(m.SAMPLER),texcoord=0,color_space='sRGB'))
        self.manifest=dict(images=[dict(name=path.name,sha256=pin,size=5)],materials=[dict(name=name,source_material_index=0,fbx_name=shader,textures={'baseColor':path.name})])
        self.path=path
        self.binding=dict(profile=m.PROFILE,sampler=dict(m.SAMPLER),material=name,color_space='sRGB',maya_filter='Mipmap',wrap=['REPEAT']*2,faces=3,
                          shader=shader,file='image',group='sg',image_sha256=pin,sampling_equivalence='NOT_VERIFIED')
        self.package=dict(project_material=dict(self.binding),materials=dict(sg=dict(shader=shader,file_node='image',sha256=pin,source='file_png',capture_source='bound_file_sampler')),
                          inputs=dict(project_basecolor=pin))

    def test_converter_identity_and_image_pin_are_both_required(self):
        self.assertEqual(m.converted_texture(self.dir,self.manifest,self.source)[0],self.path)
        self.manifest['materials'][0]['fbx_name']='Other'
        with self.assertRaisesRegex(ValueError,'MATERIAL_IDENTITY'):
            m.converted_texture(self.dir,self.manifest,self.source)
        self.path.write_bytes(b'other')
        with self.assertRaisesRegex(ValueError,'PROJECT_PNG'):
            m.converted_texture(self.dir,self.manifest,self.source)

    def test_hashed_png_does_not_prove_render_used_its_sampler(self):
        m.check_capture(self.source,self.binding,self.package)
        self.package['materials']['sg']['capture_source']='explicit_atlas'
        with self.assertRaisesRegex(ValueError,'CAPTURE_MATERIAL'):
            m.check_capture(self.source,self.binding,self.package)

    def test_deny_cross_renderer_claim_and_wrong_face_count(self):
        for key,value in [('faces',2),('sampling_equivalence','PASS')]:
            forged=dict(self.binding,**{key:value})
            with self.assertRaisesRegex(ValueError,'CAPTURE_MATERIAL'):
                m.check_capture(self.source,forged,dict(self.package,project_material=forged))

    def test_no_open_of_substituted_scene_or_revoked_job(self):
        host=Mock()
        host.jobs=self.dir
        host.config_sha='f'*64
        job,state=store.create(self.dir,self.dir/'source.glb','INSPECT_ONLY','keep')
        local=job/'validation'/'scene'
        local.mkdir()
        (local/'Scene.mb').write_bytes(b'authorized')
        store.pin(job,state,'material_scene',local)
        state.update(host_config_sha256=host.config_sha)
        store.stage(job,state,'DIAGNOSTIC_VERIFIED')
        foreign=self.dir/'moved'
        foreign.mkdir()
        (foreign/'Scene.mb').write_bytes(b'substitute')
        with self.assertRaisesRegex(ValueError,'CHANGED_DIAGNOSTIC_SCENE'):
            project.verify_copy(host,job.name,foreign)
        store.stage(job,state,'ROLLED_BACK')
        with self.assertRaisesRegex(ValueError,'DIAGNOSTIC_JOB'):
            project.verify_copy(host,job.name,local)
        host.run.assert_not_called()
