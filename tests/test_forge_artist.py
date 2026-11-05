import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from maya_toolkit.forge_artist import markdown, summarize


class ArtistWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.state = dict(asset="Avocado.glb", job_id="job1", profile="PRESERVE_VERIFIED",
                          status="INSPECTED", gates={f"G{i}": "PASS" for i in range(1, 6)},
                          artifacts={"visual": "visual/Visual/Package.json"})
        self.finding = dict(code="UV_STACK_REVIEW", domain="uv", subject="|fruit|shape",
                            severity="review", evidence={"triangles": [4, 5]})
        self.inspect = dict(model_scan=dict(meshes=1, objects=1, file_nodes=3,
                                            domains=["geometry", "uv", "materials_textures"],
                                            issues=[self.finding]), issues_before=[self.finding])

    def test_capture_and_technical_findings_do_not_claim_artistic_defect(self):
        visual = dict(package_id="v1", images={"Front_textured": {}, "Back_textured": {}},
                      asset_profile={"symmetry_intent": "intentional_asymmetry"})
        result = summarize(self.state, self.inspect, visual=visual)
        self.assertEqual(result["visual"]["observations"], "NOT_RUN")
        self.assertEqual(result["visual"]["artistic_review"], "NOT_VERIFIED")
        self.assertEqual(result["domains"], dict(uv="REVIEW", geometry="NO_FINDING_IN_SCAN",
                                                materials_textures="NO_FINDING_IN_SCAN"))
        self.assertEqual(result["remaining"], result["initial"])
        text = markdown(json.loads(json.dumps(result)))
        self.assertIn("намеренная асимметрия", text)
        self.assertIn("visual/Visual/Package.json", text)
        self.assertIn("UV_STACK_REVIEW", text)

    def test_proposed_target_and_digest_are_separate_from_execution(self):
        plan = dict(plan=dict(status="PLANNED", id="a"*64, operations=[
            dict(tool="MAYA-027-NAME", subject="|pCube42", value="mesh_cube_42")]))
        result = summarize(self.state, self.inspect, plan)
        self.assertEqual(result["completed"], [])
        self.assertIn("mesh_cube_42", markdown(result))
        self.assertIn("a"*64, markdown(result))
        self.assertEqual(result["independent_validation"], "NOT_VERIFIED")

    def test_reopened_copy_gate_is_independent_of_worker_report(self):
        self.state["gates"].update(G6="PASS", G7="FAIL", G8="HOLD")
        exe = dict(status="TECHNICALLY_VERIFIED", technical_validation="VERIFIED_THIS_RUN",
                   issues_after=[], actions=[dict(tool="MAYA-027-PIVOT", verification="VERIFIED_THIS_RUN",
                                                  subject="|part", changed_components=["pivot"])])
        result = summarize(self.state, self.inspect, execution=exe)
        self.assertEqual(result["remaining"], [])
        self.assertEqual(result["remaining_basis"], "EXECUTOR_RESCAN")
        self.assertEqual(result["completed"][0]["tool"], "MAYA-027-PIVOT")
        self.assertEqual(result["independent_validation"], "FAIL")
        self.assertEqual(result["delivery"], "HOLD")
        exe["status"] = "NOT_VERIFIED"
        result = summarize(self.state, self.inspect, execution=exe)
        self.assertIsNone(result["remaining"])
        self.assertEqual(result["completed"], [])

    def test_missing_gate_and_capture_evidence_are_unknown(self):
        self.state.update(gates={}, status="HOLD", error="HOLD_UNSUPPORTED_PBR")
        result = summarize(self.state, visual={"images": {"stale": {}}})
        self.assertEqual(set(result["domains"].values()), {"NOT_VERIFIED"})
        self.assertEqual(result["visual"]["images"], 0)
        self.assertIsNone(result["remaining"])
        self.assertIn("HOLD_UNSUPPORTED_PBR", markdown(result))

    def test_asset_display_cannot_insert_new_heading_or_terminal_control(self):
        self.state["asset"] = "local`asset\r\n# command\x1b[2J"
        text = markdown(summarize(self.state))
        self.assertNotIn("\n# command", text)
        self.assertNotIn("\x1b", text)
        self.assertIn("`` local`asset", text)
