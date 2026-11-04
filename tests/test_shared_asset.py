"""Synthetic documents only; real receiver, FBX and Maya cases use the opt-in pilot."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from uuid import uuid4

from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from maya_toolkit import shared_asset as sa


class CustodyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.jid = str(uuid4())
        self.job = self.root/self.jid
        self.adapter = self.job/"maya-adapter"
        (self.adapter/"textures").mkdir(parents=True)
        (self.job/"payload.glb").write_bytes(b"owned source")
        working = self.adapter/"clean_working.glb"
        working.write_bytes(b"owned derivative")
        (self.adapter/"import.fbx").write_bytes(b"Kaydara FBX Binary  \x00\x1a\x00" + bytes(256)
                                               + bytes.fromhex("f85a8c6adef5d97eece90ce3758f290b"))
        self.texture = self.adapter/"textures"/("a"*24+".png")
        Image.new("RGB",(2,2),(20,68,90)).save(self.texture)
        png, source = sa.sha256(self.texture), sa.sha256(self.job/"payload.glb")
        working_hash = sa.sha256(working)
        mesh = dict(vertices=8,faces=12,uv_sets=["map1"],face_corner_data_sha256="e"*64)
        self.clean = dict(root="|box",status="SOURCE_QA_PASS",old_uuid_matrix_preserved=True,
            meshes=[mesh],materials=[dict(source_material="m",png_sha256=png,png_exists=True,color_space="sRGB")],
            normalization_mode="bottom_center_static_cm_Y_up",resulting_bbox=[0,0,0,1,1,1],TRS={},
            source_glb_sha256=source,source_asset_sha256=source,working_glb_sha256=working_hash)
        self.receipt = dict(job_id=self.jid,status="done",clean_status="CLEAN_PASS",clean_delivered=True,
            clean_maya_receipt=self.clean,missing_assets=0,rollback={"status":"NOT_REQUIRED"},warnings=[],
            files=[dict(path="payload.glb",size=12,sha256=source)],payload_sha256=source,
            transaction_journal=dict(job_id=self.jid,outside_dependencies=[]))
        self.meta = dict(format=sa.BRIDGE,source="payload.glb",source_format=".glb",source_sha256=source,
            working_glb_sha256=working_hash,generated_fbx="import.fbx",weld_report="mesh_scout_weld_report.json",
            clean_maya=dict(status="PASS"),materials=[dict(name="m",fbx_name="m_fbx",textures={"baseColor":self.texture.name})],
            images=[dict(name=self.texture.name,sha256=png,size=self.texture.stat().st_size)])
        self.weld = dict(status="PASS",source_glb_sha256=source,source_asset_sha256=source,
                         working_glb_sha256=working_hash,meshes=[dict(after={"faces":12,"vertices":8})])
        self.write_docs()
        self.pins = self.pin()

    def write_docs(self):
        for path, obj in ((self.job/"receipt.json",self.receipt),(self.adapter/"material_manifest.json",self.meta),
                          (self.adapter/"mesh_scout_weld_report.json",self.weld)):
            path.write_text(json.dumps(obj),encoding="utf-8")

    def pin(self):
        return {p.relative_to(self.job).as_posix():sa.sha256(p) for p in self.job.rglob("*") if p.is_file()}

    def test_preserves_receipt_and_never_grants_repair(self):
        self.receipt["warnings"] = ["untrusted Python-like text: raise RuntimeError()"]
        self.write_docs()
        pins = self.pin()
        record = sa.bind(self.job,pins)
        self.assertEqual(record["asset_id"],pins["payload.glb"])
        self.assertEqual(record["status"],"READY_FOR_INSPECTION")
        self.assertEqual(self.pin(),pins)

    def test_replaced_source_and_texture(self):
        for path in (self.job/"payload.glb",self.texture,self.job/"receipt.json",self.adapter/"import.fbx"):
            with self.subTest(path=path.name):
                original = path.read_bytes()
                path.write_bytes(original+b"changed")
                with self.assertRaisesRegex(ValueError,"CHANGED_INPUT"):
                    sa.bind(self.job,self.pins)
                path.write_bytes(original)

    def test_missing_derivative(self):
        (self.adapter/"import.fbx").unlink()
        with self.assertRaisesRegex(ValueError,"ARTIFACT_PATH"):
            sa.bind(self.job,self.pins)

    def test_even_new_pin_cannot_approve_truncated_fbx(self):
        path = self.adapter/"import.fbx"
        path.write_bytes(path.read_bytes()[:-16])
        with self.assertRaisesRegex(ValueError,"FBX_FOOTER"):
            sa.bind(self.job,self.pin())

    def test_mismatched_job_and_rolled_back_clean_import(self):
        self.receipt["job_id"] = str(uuid4())
        self.write_docs()
        with self.assertRaisesRegex(ValueError,"JOB_ID"):
            sa.bind(self.job,self.pin())
        self.receipt.update(job_id=self.jid,clean_delivered=False,clean_status="CLEAN_HOLD")
        self.write_docs()
        with self.assertRaisesRegex(ValueError,"CLEAN_IMPORT"):
            sa.bind(self.job,self.pin())

    def test_wrong_converter_version(self):
        self.meta["format"] = "maya-fbx-bridge-v1"
        self.write_docs()
        with self.assertRaisesRegex(ValueError,"BRIDGE_VERSION"):
            sa.bind(self.job,self.pin())

    def test_wrong_receiver_protocol(self):
        for health in ({"version":"0.5.0","protocol":"mesh-scout/v1","running":True},
                       {"version":"0.6.0","protocol":"mesh-scout/v2","running":True}):
            with self.assertRaisesRegex(ValueError,"BRIDGE_VERSION"):
                sa.verify_bridge(health)

    def test_external_sidecar_paths(self):
        for value in ("../outside.png","C:/outside.png","//host/share.png","%TEMP%/image.png"):
            with self.subTest(path=value):
                with self.assertRaisesRegex(ValueError,"ARTIFACT_PATH"):
                    sa.artifact(self.job,value)
        self.meta["images"][0]["name"] = "../outside.png"
        self.write_docs()
        with self.assertRaisesRegex(ValueError,"TEXTURE_NAME"):
            sa.bind(self.job,self.pin())

    def test_units_materials_rig_and_geometry_must_match(self):
        base = sa.bind(self.job,self.pins)
        measured = dict(corner_sha256="e"*64,vertices=8,faces=12,uv_sets=["map1"],bounds=[0,0,0,1,1,1],
                        up_axis="y",linear_unit="cm",static_single_mesh=True,
                        face_basecolor_sha256=[sa.sha256(self.texture)]*12)
        self.assertEqual(sa.compare(base,measured)["status"],"MATCH")
        for key, value in (("up_axis","z"),("corner_sha256","0"*64),("uv_sets",[]),
                           ("face_basecolor_sha256",[None]*12),("static_single_mesh",False)):
            self.assertEqual(sa.compare(base,measured|{key:value})["status"],"HOLD_REPRESENTATION_MISMATCH")

    def test_main_maya_profile_gui_and_autosave_rejected(self):
        exe = self.root/"mayapy.exe"
        exe.touch()
        for name in ("profile","workspace","primary"):
            (self.root/name).mkdir()
        config=dict(executable=exe,approved_executable=exe,qa_root=self.root,workspace=self.root/"workspace",
                    profile=self.root/"profile",batch=True,api=20260300,autosave=False)
        sa.verify_qa(**config)
        for change in (dict(profile=self.root/"primary"),dict(batch=False),dict(autosave=True),dict(api=20260000)):
            with self.assertRaisesRegex(ValueError,"HOLD_"):
                sa.verify_qa(**(config|change))

    def test_existing_output_survives_failed_second_writer(self):
        target=self.root/"record.json"
        sa.write_new(target,{"old":True})
        with self.assertRaises(FileExistsError):
            sa.write_new(target,{"new":True})
        self.assertEqual(json.loads(target.read_text()),{"old":True})
