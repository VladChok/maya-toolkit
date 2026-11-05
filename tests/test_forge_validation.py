from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / "scripts"))
from maya_toolkit import forge_validation as repair, preserve_material as pbr
from maya_toolkit.agent_inspector import policy


class ForgeDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.coords = {"node":"|Part", "world_matrix":repair.IDENTITY,
                       "local_pivots":{"rotatePivot":[0]*3, "scalePivot":[0]*3},
                       "world_pivots":{"rotate":[0]*3, "scale":[0]*3}}
        self.source = {"schema":repair.portable_clean.SCHEMA,"scene_sha256":"source",
                       "baseline":{"meshes":{"uid":{"coordinates":self.coords}},"materials":{}}}
        tool = repair.general_repair.PIVOT
        self.report = {"planner":"MAYA-027", "originals_unchanged":True,"technical_validation":"VERIFIED_THIS_RUN",
                       "status":"TECHNICALLY_VERIFIED","inputs":{"model":"source","portable_contract_sha256":"seal"},
                       "plan":{"id":"approved","status":"PLANNED","requires_confirmation":True,"refusals":[],
                               "steps":[tool],"operations":[{"tool":tool,"subject":"|Part","value":[1,2,3]}]},
                       "actions":[{"tool":tool,"subject":"|Part","verification":"VERIFIED_THIS_RUN",
                                   "checks":{k:True for k in policy.registry()[tool]["verification"]}}],
                       "verified_outputs":{repair.SCENE:"candidate"}}

    def test_verified_pivot_changes_only_copy(self):
        base = repair._expected(self.source, "seal", self.report, "approved")
        self.assertEqual(base["meshes"]["uid"]["coordinates"]["world_pivots"]["rotate"], [1,2,3])
        self.assertEqual(self.coords["world_pivots"]["rotate"], [0]*3)

    def test_wrong_approval_profile_action_and_nonidentity_are_rejected(self):
        for change in ("approval","preserve","handler","matrix","missing_readback"):
            with self.subTest(change=change):
                source, report = deepcopy(self.source), deepcopy(self.report)
                if change == "approval": report["plan"]["id"] = "stale"
                if change == "preserve": source["schema"] = "mesh-scout-preserve-verified/1"
                if change == "handler": report["plan"]["operations"][0]["tool"] = "unregistered"
                if change == "matrix": source["baseline"]["meshes"]["uid"]["coordinates"]["world_matrix"][0] = 2
                if change == "missing_readback": report["actions"][0]["checks"]["saved_scene_readback"] = False
                with self.assertRaises(ValueError):
                    repair._expected(source,"seal",report,"approved")

    def test_package_inventory_includes_empty_dirs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/"source").mkdir()
            self.source["source_files"] = {}
            for name in repair._files(self.source, "seal"):
                (root/"source"/name).touch()
            for name in (repair.SCENE,repair.CONTRACT,repair.EXECUTION):
                (root/name).touch()
            repair._inventory(root,self.source,"seal")
            (root/"external").mkdir()
            with self.assertRaisesRegex(ValueError,"HOLD_PACKAGE_INVENTORY"):
                repair._inventory(root,self.source,"seal")

    def test_per_face_groups_follow_source_ids_even_when_native_slots_reorder(self):
        shape = Mock(numPolygons=3)
        shape.getConnectedShaders.return_value = (["brass","paint"],[1,0,1])
        self.assertEqual(pbr.verify_face_graphs(shape,0,str,[2,9,2],{2:"paint",9:"brass"}),3)
        with self.assertRaisesRegex(ValueError,"HOLD_FACE_MATERIAL"):
            pbr.verify_face_graphs(shape,0,str,[9,2,9],{2:"paint",9:"brass"})

    def test_only_resolved_approved_pivots_can_disappear(self):
        raw = {"code":"EXTERNAL_PIVOT","severity":"review","subject":"|Part","domain":"pivots_transforms",
               "origin":"live","evidence":{"kind":"rotate"}}
        uv = {"code":"UV_STACK_REVIEW","severity":"review","subject":"|Part|Shape","evidence":{"area":0.5}}
        self.report.update(issues_before=[raw,uv],issues_after=[uv])
        self.report["plan"]["operations"][0]["issues"]=[raw]
        self.assertEqual(repair._residual_findings(self.report,[uv,raw]),[uv])
        for observed in ([], [uv,uv], [dict(uv, evidence={"area":0.51})], [uv,raw],
                         [uv,dict(uv, severity="blocker")]):
            with self.subTest(observed=observed), self.assertRaisesRegex(ValueError,"REINSPECTION"):
                repair._same_issues([uv],observed)
        self.report["issues_after"]=[]
        with self.assertRaisesRegex(ValueError,"REINSPECTION"):
            repair._residual_findings(self.report,[uv,raw])
        blocker=dict(uv,severity="blocker")
        self.report.update(issues_before=[raw,blocker],issues_after=[blocker])
        with self.assertRaisesRegex(ValueError,"BLOCKING"):
            repair._residual_findings(self.report,[raw,blocker])
