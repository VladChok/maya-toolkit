"""Pure regressions for name collisions, footprint proof, scene equivalence and policy gates."""
import copy
import json
from pathlib import Path
import sys
import unittest
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from maya_toolkit.agent_inspector import policy, scene_proof as proof
from maya_toolkit.agent_inspector.general_repair import next_name, NAME, TRS, PIVOT
from maya_toolkit.agent_inspector.uv_proposal import local_proposal
from maya_toolkit.mirror_texture_transfer import Mesh


class GeneralRepairTests(unittest.TestCase):
    def test_name_collision_and_invalid_characters(self):
        occupied={"mesh_cube_47","mesh_cube_47_02"}
        self.assertEqual(next_name("|pCube47",occupied),"mesh_cube_47_03")
        self.assertEqual(next_name("|body|7 invalid-part",set()),"mesh_7_invalid_part")
        self.assertEqual(next_name("|l|pin",{"pin"}),"pin_02")

    def test_universal_contracts_cannot_run_in_mirror_mode(self):
        registry=policy.registry()
        for tool in (NAME,TRS,PIVOT):
            c=registry[tool]
            available=dict.fromkeys(c["preconditions"],True)
            self.assertEqual(policy.select(registry,"fix",c["supported_issues"],available)["id"],tool)
            available.pop("general_mode")
            self.assertIsNone(policy.select(registry,"fix",c["supported_issues"],available))
        self.assertEqual(registry["MAYA-027-UV-PLAN"]["role"],"inspect")

    def setUp(self):
        self.uv=np.array([[(.2,.2),(.5,.2),(.2,.5)],[(.347,.35),(.65,.5),(.48,.65)]])
        self.mesh=Mesh("surface",np.arange(18.).reshape(6,3),np.arange(6).reshape(2,3),self.uv,("mat",)*2)
        self.flat=np.zeros((64,64,4),np.uint8)+127

    def test_subpixel_proposal_is_read_only_and_texture_specific(self):
        before=self.mesh.fingerprint()
        p=local_proposal(self.mesh,[],self.flat)
        self.assertEqual(p["status"],"CANDIDATE_FOR_REVIEW")
        self.assertFalse(p["executable"])
        self.assertNotEqual(p["before_uv"],p["after_uv"])
        self.assertEqual(before,self.mesh.fingerprint())
        image=self.flat.copy()
        image[:,:,3]=np.arange(64,dtype=np.uint8)  # alpha-only authored variation also matters
        self.assertEqual(local_proposal(self.mesh,[],image)["reason"],"PAINT_EQUIVALENCE_UNPROVEN")

    def test_uv_refuses_protected_region_or_absent_texture(self):
        self.assertEqual(local_proposal(self.mesh,[],None)["reason"],"NO_BASECOLOR")
        self.assertEqual(local_proposal(self.mesh,[self.mesh],self.flat)["status"],"REFUSED")

    def state(self):
        return {"shape":dict(node="|pCube2",shape="|pCube2|shape",parent_uuid=None,transform_uuid="owner",
            topology="uv-and-materials",links="stable",matrix=np.eye(4).ravel(),bounds=[0,0,0,1,1,1],
            trs=dict(translate=[0]*3,rotate=[0]*3,scale=[1]*3),pivots=dict(rotate=[0]*3,scale=[0]*3),
            points=np.array([[0.,0.,0.],[1.,1.,1.],[.5,.5,.5]]),normals=np.array([[0.,1.,0.]]))}

    def test_world_shape_without_bounds_change_is_rejected(self):
        before=self.state();after=copy.deepcopy(before)
        after["shape"]["points"][2,1]+=.01
        with self.assertRaisesRegex(ValueError,"geometry"):
            proof.verify(before,after)
        after["shape"]["points"][2,1]=float("nan")
        with self.assertRaises(ValueError):
            proof.verify(before,after)

    def test_name_repair_cannot_change_links_or_other_dag_paths(self):
        before=self.state();after=copy.deepcopy(before)
        op=dict(tool=NAME,value="bracket")
        after["shape"].update(node="|bracket",shape="|bracket|shape")
        self.assertEqual(proof.verify(before,after,"shape",op),0)
        for key in ("links","topology","parent_uuid","transform_uuid","shape"):
            corrupted=copy.deepcopy(after)
            corrupted["shape"][key]="unexpected"
            with self.assertRaises(ValueError):
                proof.verify(before,corrupted,"shape",op)

    def test_pivot_and_residual_matrix_are_measured(self):
        before=self.state();after=copy.deepcopy(before)
        with self.assertRaisesRegex(ValueError,"pivot"):
            proof.verify(before,after,"shape",dict(tool=PIVOT,value=[2]*3))
        after["shape"]["matrix"][12]=.2
        with self.assertRaisesRegex(ValueError,"Residual transform"):
            proof.verify(before,after,"shape",dict(tool=TRS,value="identity"))

    def test_catalog_links_to_shared_contracts_evidence_and_skill(self):
        entries=json.loads((ROOT/"contracts/maya_knowledge_index.json").read_text(encoding="utf-8"))["entries"]
        entry=next(e for e in entries if e["id"]=="MAYA-027")
        for key in ("source_path","tool_card","skill_path","execution_registry","test_path","validation_record"):
            self.assertTrue((ROOT/entry[key]).is_file(),key)
