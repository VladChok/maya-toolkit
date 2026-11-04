import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
from maya_toolkit.agent_inspector import policy, worker
from maya_toolkit.agent_inspector.inspection import object_issues
from maya_toolkit.agent_inspector.squid_recipe import FBX, PNG, TARGET


def inputs():
    return dict(model=FBX, texture=PNG, source="squid_leg_r", target="squid_leg_l")


def report(clear=False):
    pairs = [dict(scope="target", triangles=ids, shared_centers=centers, conflicting_write_centers=unequal)
             for ids, centers, unequal in [([680,881],0,0), ([681,881],0,0), ([881,886],2,1)]]
    return dict(tool_id="MAYA-025", schema_version=1, issues=[] if clear else
                [dict(code="UNRESOLVED_SHARED_WRITE"),dict(code="WRITABLE_UV_OVERLAP")],
                resolution=[1024,1024], texture_sha256=PNG,
                regions=[dict(name="target",fingerprint=TARGET),dict(name="source",fingerprint="source-hash")],
                duplicate_writes=dict(unequal_centers=0 if clear else 1), overlaps=[] if clear else pairs,
                sampling=dict(target_centers=10,protected_shared_centers=0), scene_readback_unchanged=True,
                status="INSPECTED" if clear else "ISSUES_FOUND")


class AgentPolicyTests(unittest.TestCase):
    def test_pinned_case_selects_reviewed_copy_then_bake(self):
        plan = policy.plan(inputs(), [], report())
        self.assertEqual(plan["steps"], ["SQUID-UV-001","MAYA-024"])
        self.assertTrue(plan["requires_confirmation"])
        self.assertEqual(plan["id"], policy.plan(inputs(), [], report())["id"])

    def test_unknown_asset_wrong_direction_or_other_overlap_gives_no_fix(self):
        for changes in [dict(model="different"),dict(texture="different"),dict(source="other")]:
            self.assertEqual(policy.plan(dict(inputs(),**changes), [], report())["status"], "BLOCKED")
        uv = report()
        uv["overlaps"][0]["triangles"] = [111,222]
        self.assertFalse(policy.plan(inputs(), [], uv)["steps"])

    def test_clear_generic_pair_selects_only_mirror(self):
        self.assertEqual(policy.plan(dict(inputs(),model="generic"),[],report(True))["steps"],["MAYA-024"])

    def test_no_live_evidence_cannot_authorize_bake(self):
        for uv in [None, dict(tool_id="MAYA-025",status="INSPECTED",issues=[]),
                   dict(report(True),scene_readback_unchanged=False)]:
            self.assertFalse(policy.plan(inputs(), [], uv)["steps"])

    def test_unrelated_blocker_prevents_fixes_and_review_items_are_retained(self):
        f = policy.issue("MISSING_MATERIAL","materials_textures","mesh","Missing material.")
        self.assertFalse(policy.plan(inputs(), [f], report(True))["steps"])
        self.assertTrue(policy.plan(inputs(), [dict(f,severity="review")], report(True))["steps"])

    def test_stale_approval_and_dry_run_cannot_execute(self):
        intent=policy.plan(inputs(), [], report()); facts=policy.facts(inputs(), report())
        for apply, approval in [(False,intent["id"]),(True,None),(True,"stale")]:
            with self.assertRaises(ValueError):
                policy.authorize("SQUID-UV-001",intent,facts,apply,approval)
        changed=policy.plan(dict(inputs(),texture="other"),[],dict(report(True),texture_sha256="other"))
        with self.assertRaises(ValueError):
            policy.authorize("MAYA-024",changed,policy.facts(inputs(),report(True)),True,intent["id"])

    def test_unregistered_and_read_only_handlers_cannot_become_fixes(self):
        intent=policy.plan(inputs(),[],report()); facts=policy.facts(inputs(),report())
        for name in ["MAYA-025","python:exec","MAYA-001"]:
            with self.assertRaises(ValueError):
                policy.authorize(name,dict(intent,steps=[name]),facts,True,intent["id"])

    def test_bake_requires_measured_clearance_after_uv_edit(self):
        intent=policy.plan(inputs(),[],report())
        with self.assertRaises(ValueError):
            policy.authorize("MAYA-024",intent,policy.facts(inputs(),report()),True,intent["id"])
        self.assertEqual(policy.authorize("MAYA-024",intent,policy.facts(inputs(),report(True)),
                                         True,intent["id"])["id"],"MAYA-024")

    def test_ambiguous_matching_contracts_do_not_choose_by_order(self):
        registry=policy.registry()
        registry["duplicate"]=dict(registry["MAYA-024"],id="duplicate")
        self.assertIsNone(policy.select(registry,"fix",["MIRROR_REQUEST"],policy.facts(inputs(),report(True))))

    def test_no_contract_can_declare_itself_verified(self):
        with self.assertRaises(ValueError):
            policy.verify_contract(dict(id="tool",verification=["missing"]),{"other":True})
        with self.assertRaises(ValueError):
            policy.verify_contract(dict(id="tool",verification=[]),{})

    def test_protection_freshness_and_missing_evidence_fail_validation(self):
        sha="abc"
        uv=dict(report(True),candidate_sha256=sha,
                writes=dict(changed=4,protected_centers=0,protected_filter=0,outside_scope=0,alpha=0))
        transfer=dict(status="READY_FOR_REVIEW",issues=[],context=dict(source_unchanged=True,texture_sha256=PNG),
                      metrics=dict(changed_texels=4,target_texels=10,covered_texels=10,uncovered_texels=0),
                      artifacts={"BaseColor_Preview.png":sha})
        self.assertTrue(policy.validate_bake(transfer,uv,inputs(),sha))
        for key,value in [("candidate_sha256","stale"),("texture_sha256","other"),("writes",{}),
                          ("writes",dict(uv["writes"],protected_filter=1))]:
            self.assertFalse(policy.validate_bake(transfer,dict(uv,**{key:value}),inputs(),sha))
        for key in ("artifacts","metrics","context"):
            incomplete=copy.deepcopy(transfer);del incomplete[key]
            self.assertFalse(policy.validate_bake(incomplete,uv,inputs(),sha))

    def test_name_transform_and_pivot_findings_match_schema(self):
        matrix=np.diag([0.,1.,1.,1.])
        found=object_issues("|group|pCube1",2,matrix,{"rotate":[2,0,0]},[-1,-1,-1,1,1,1])
        self.assertEqual({i["code"] for i in found},
                         {"SINGULAR_TRANSFORM","DEFAULT_OBJECT_NAME","DUPLICATE_SHORT_NAME","EXTERNAL_PIVOT"})
        schema=json.loads((ROOT/"contracts/agent_issue.schema.json").read_text())
        for i in found:
            self.assertEqual(set(i),set(schema["required"]))
            for key in ("origin","severity","domain"):
                self.assertIn(i[key],schema["properties"][key]["enum"])

    def test_exception_never_exposes_verified_outputs_and_directory_cannot_be_reused(self):
        def fail(args,out,stage,report):
            report["verified_outputs"]={"stale":"a"}
            raise RuntimeError("postcheck missing")
        with tempfile.TemporaryDirectory() as tmp:
            args=SimpleNamespace(apply=True,output=Path(tmp)/"fresh")
            with patch.object(worker,"inspect_and_run",fail):
                result=worker.run(args)
                self.assertEqual(result["technical_validation"],"NOT_VERIFIED")
                self.assertEqual(result["verified_outputs"],{})
                with self.assertRaises(FileExistsError):
                    worker.run(args)

    def test_registry_discovery_and_required_contract_fields(self):
        index=json.loads((ROOT/"contracts/maya_knowledge_index.json").read_text(encoding="utf-8"))
        agent=next(e for e in index["entries"] if e["id"]=="MAYA-026")
        for key in ("tool_card","skill_path","execution_registry","issue_schema","runtime_test_path","validation_record"):
            self.assertTrue((ROOT/agent[key]).is_file(),key)
        for name,c in policy.registry().items():
            for key in ("supported_issues","preconditions","risk","inputs","outputs","verification","rollback"):
                self.assertTrue(c[key],(name,key))
