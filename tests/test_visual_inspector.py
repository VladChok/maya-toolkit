"""Framing, provenance and evidence matching work without Autodesk Maya or a model endpoint."""
import itertools
import json
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from maya_toolkit.agent_inspector.policy import digest, registry, select
from maya_toolkit.mirror_texture_transfer.files import sha256
from maya_toolkit.visual_inspector.presets import cameras, profile, MODES, VIEWS
from maya_toolkit.visual_inspector.analysis import analyze, match, open_package


class VisualTests(unittest.TestCase):
    def test_all_corners_fit_every_pose_and_depth_range(self):
        for up,front in (("y","+Z"),("z","-Y"),("y","-X")):
            bounds=[[110,-2,17],[184,22,38]]
            points=np.array(list(itertools.product(*zip(*bounds))))
            poses=cameras(bounds,up,front)
            self.assertEqual(set(poses),set(VIEWS))
            for cam in poses.values():
                matrix=np.array(cam["matrix"]).reshape(4,4)
                self.assertTrue(np.allclose(matrix[:3,:3]@matrix[:3,:3].T,np.eye(3)))
                self.assertAlmostEqual(np.linalg.det(matrix[:3,:3]),1)
                projected=(points-matrix[3,:3])@matrix[:3,:3].T
                self.assertLess(np.abs(projected[:,:2]).max(),cam["width"]/2)
                self.assertTrue(np.all((-projected[:,2]>cam["near"]) & (-projected[:,2]<cam["far"])))
            self.assertTrue(np.allclose(np.reshape(poses["Left"]["matrix"],(4,4))[2,:3],
                                        -np.reshape(poses["Right"]["matrix"],(4,4))[2,:3]))

    def test_ambiguous_orientation_and_bad_profile(self):
        for bounds,up,front in (([0]*6,"y",None),([0,0,0,1,1,1],"z","+Z")):
            with self.assertRaises(ValueError):
                cameras(bounds,up,front)
        for obj in ({"pairs":[["a","a"]]}, {"front_axis":"front"}, {"execute":"foo"}, {"symmetry_intent":"defective"}):
            with self.assertRaises(ValueError):
                profile(obj)
        self.assertEqual(profile({})["symmetry_intent"],"unknown")

    def setUp(self):
        images={v+"_"+m:dict(view=v,mode=m,path=v+"_"+m+".png") for v in VIEWS for m in MODES}
        images["UV_layout"]=dict(view=None,mode="uv_layout",path="UV_layout.png")
        self.pack=dict(tool_id="MAYA-028",schema_version=1,package_id="test",images=images,cameras=dict(VIEWS),scene={"resolution":[512,512]},
                       asset_profile=profile({"symmetry_intent":"expected_match"}),meshes={n:dict(material_faces={"sg":1}) for n in ("L","R","Q")},
                       materials={"sg":dict(source="constant",capture_source="explicit_atlas",file_node=None)},
                       inspector={"issues":[]},pair_checks=[dict(subjects=["L","R"],status="GEOMETRY_MATCH",paint_samples=dict(different=3))])
        self.item=dict(kind="paint_asymmetry",hypothesis="Pattern differs across the pair",subjects=["L","R"],
                       images=["Front_textured","Back_textured"])

    def result(self):
        return match(self.pack,dict(package_id="test",hypotheses=[self.item]))["issues"][0]

    def test_two_relevant_views_and_matching_measured_pair(self):
        self.assertEqual(self.result()["status"],"TECHNICALLY_SUPPORTED")
        for refs in (["Front_textured"],["Front_textured","Front_normal"],["UV_layout","Back_textured"],["Right_shaded","Front_normal"]):
            self.item["images"]=refs
            self.assertEqual(self.result()["status"],"REVIEW")

    def test_artist_intent_and_unrelated_pair_cannot_confirm_defect(self):
        for intent in ("unknown","intentional_asymmetry"):
            self.pack["asset_profile"]["symmetry_intent"]=intent
            self.assertEqual(self.result()["status"],"REVIEW")
        self.pack["asset_profile"]["symmetry_intent"]="expected_match"
        self.item["subjects"]=["L","Q"]
        self.assertEqual(self.result()["status"],"REVIEW")
        self.item["subjects"]=["L","R"]
        self.item["kind"]="missing_paint"
        self.assertEqual(self.result()["status"],"REVIEW")
        self.item["kind"]="paint_asymmetry"
        self.pack["pair_checks"][0]["paint_samples"]={"different":0}
        self.assertEqual(self.result()["status"],"REVIEW")

    def test_texture_findings_must_match_mesh_binding_and_capture(self):
        self.item.update(kind="missing_texture",subjects=["L"])
        self.pack["materials"]["sg"].update(file_node="map1",source="missing_file",capture_source="missing_file")
        self.pack["inspector"]["issues"]=[dict(code="MISSING_TEXTURE_FILE",subject="other")]
        self.assertEqual(self.result()["status"],"REVIEW")
        self.pack["inspector"]["issues"][0]["subject"]="map1"
        self.assertEqual(self.result()["status"],"TECHNICALLY_SUPPORTED")
        self.pack["materials"]["sg"]["capture_source"]="explicit_atlas"
        self.assertEqual(self.result()["status"],"REVIEW")

    def test_foreign_evidence_and_unsupported_fields_rejected(self):
        obs=dict(package_id="other",hypotheses=[self.item])
        with self.assertRaises(ValueError): match(self.pack,obs)
        for changes in (dict(status="PASS"),dict(subjects=["unknown"]),dict(images=["../unrelated.png"]),
                        dict(images=["Front_textured"]*2),dict(hypothesis="x"+" "*1200)):
            with self.assertRaises(ValueError):
                match(self.pack,dict(package_id="test",hypotheses=[dict(self.item,**changes)]))

    def test_only_complete_hash_bound_package_reaches_adapter(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            for key,frame in self.pack["images"].items():
                p=folder/frame["path"]
                Image.new("RGB",(512,512),"navy").save(p)
                frame["sha256"]=sha256(p)
            def save():
                self.pack["package_id"]=digest({k:v for k,v in self.pack.items() if k!="package_id"})
                (folder/"Package.json").write_text(json.dumps(self.pack))
            save()
            class Offline:
                def observe(_,manifest,images):
                    self.assertEqual(len(images),31)
                    return dict(package_id=manifest["package_id"],hypotheses=[])
            self.assertEqual(analyze(folder,Offline())["visual_qa"],"NOT_VERIFIED")
            self.pack["images"]["UV_layout"]["path"]="../UV_layout.png"
            save()
            with self.assertRaises(ValueError): open_package(folder)
            self.pack["images"]["UV_layout"]["path"]="UV_layout.png"
            save()
            (folder/"Front_textured.png").write_bytes(b"changed")
            with self.assertRaises(ValueError): open_package(folder)

    def test_capture_is_registered_only_as_read_only(self):
        contracts=registry()
        facts={"disposable_scene":True}
        self.assertEqual(select(contracts,"inspect",["VISUAL_CAPTURE_REQUEST"],facts)["id"],"MAYA-028")
        self.assertIsNone(select(contracts,"fix",["VISUAL_CAPTURE_REQUEST"],facts))
