"""Regression cases from the PR #3–#7 integration audit."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
from maya_toolkit.asset_paths import local_file_path
from maya_toolkit.agent_inspector import general_repair, policy
from maya_toolkit.mirror_texture_transfer import files
from maya_toolkit.mirror_texture_transfer.geometry import Diagnostic
from maya_toolkit.visual_inspector import analysis


class IntegrationSafety(unittest.TestCase):
    def test_scene_references_are_checked_before_filesystem_access(self):
        root = Path.cwd()
        with patch.object(Path, "lstat", side_effect=AssertionError("unexpected filesystem access")):
            for binding in ("../canary.png", "//remote.invalid/share/a", "$DRIVE/f.png", "C:relative.png",
                            "sample.png:stream", chr(92)*2+"?"+chr(92)+"C:"+chr(92)+"thing"):
                with self.subTest(binding=binding):
                    self.assertIsNone(local_file_path(binding, root))

    def test_contained_relative_and_explicit_local_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            image = root/"paint.png"
            image.touch()
            self.assertEqual(local_file_path("paint.png",root),image)
            self.assertEqual(local_file_path(str(image)),image)
            self.assertIsNone(local_file_path("paint.png"))
            self.assertIsNone(local_file_path(str(image),root/"asset"))

    def test_bound_json_reads_the_bytes_it_verifies(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"profile.json"
            p.write_text('{"pairs":[]}')
            expected = files.sha256(p)
            self.assertEqual(files.read_bound_json(p,expected),{"pairs":[]})
            p.write_text("{}")
            with self.assertRaises(ValueError):
                files.read_bound_json(p,expected)

    def test_approved_dependency_is_not_rebaselined_before_execution(self):
        plan = dict(status="PLANNED",id="accepted",dependency_digest=policy.digest({"file":"approved"}))
        args = SimpleNamespace(pivot_strategy="keep",apply=True,approve_plan="accepted",model=Path("fixture.fbx"))
        report = dict(phases=[])
        with patch.object(general_repair.maya,"_api",return_value=(None,None)), patch.object(
                general_repair,"build",return_value=plan), patch.object(
                general_repair.proof,"texture_files",return_value={"file":"substituted"}), patch.object(
                general_repair.proof,"capture") as capture:
            with self.assertRaisesRegex(ValueError,"dependency"):
                general_repair.execute(args,None,None,report,{},None,None,None,[])
            capture.assert_not_called()

    def test_agent_candidate_requires_a_final_matching_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage = root/"staged_inputs"
            stage.mkdir()
            pending = stage/".pending-preview"
            with self.assertRaisesRegex(Diagnostic,"pending"):
                files.publish(pending,root/"bad",reviewed=True)
            preview = root/"work_products"/"preview"
            preview.mkdir(parents=True)
            candidate = preview/"BaseColor_Preview.png"
            candidate.write_bytes(b"test candidate")
            checksum = files.sha256(candidate)
            manifest = dict(status="READY_FOR_REVIEW",issues=[],artifacts={candidate.name:checksum})
            (preview/"Transfer_Report.json").write_text(json.dumps(manifest))
            record = root/"Agent_Report.json"
            for report in (None,dict(status="NOT_VERIFIED"),dict(status="TECHNICALLY_VERIFIED",originals_unchanged=True,
                                                               verified_outputs={"preview/"+candidate.name:"different"})):
                if report is not None:
                    record.write_text(json.dumps(report))
                with self.assertRaises(Diagnostic):
                    files.publish(preview,root/"bad",reviewed=True)
                self.assertFalse((root/"bad").exists())
            record.write_text(json.dumps(dict(status="TECHNICALLY_VERIFIED",originals_unchanged=True,
                                              verified_outputs={"preview/"+candidate.name:checksum})))
            files.publish(preview,root/"accepted",reviewed=True)
            self.assertEqual(files.sha256(root/"accepted/BaseColor_Mirrored.png"),checksum)

    def test_managed_candidate_stays_bound_after_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            preview = root/"detached"
            preview.mkdir()
            candidate = preview/"BaseColor_Preview.png"
            candidate.write_bytes(b"candidate")
            digest = files.sha256(candidate)
            manifest = dict(status="READY_FOR_REVIEW", issues=[], artifacts={candidate.name:digest})
            for ctx in (dict(agent_plan_id="reviewed-plan"),
                        dict(maya_api=20260000, texture_path="previous/run/staged_inputs/BaseColor.png")):
                manifest["context"] = ctx
                (preview/"Transfer_Report.json").write_text(json.dumps(manifest))
                with self.assertRaisesRegex(Diagnostic, "verified run"):
                    files.publish(preview, root/"bad", reviewed=True)
            managed = root/"work_products"/"preview"
            managed.parent.mkdir()
            preview.rename(managed)
            manifest["context"] = dict(agent_plan_id="reviewed-plan")
            (managed/"Transfer_Report.json").write_text(json.dumps(manifest))
            record = dict(status="TECHNICALLY_VERIFIED", originals_unchanged=True,
                          verified_outputs={"preview/"+candidate.name:digest}, plan={"id":"other-plan"})
            (root/"Agent_Report.json").write_text(json.dumps(record))
            with self.assertRaisesRegex(Diagnostic, "another agent plan"):
                files.publish(managed, root/"bad", reviewed=True)
            self.assertFalse((root/"bad").exists())
            record["plan"]["id"] = "reviewed-plan"
            (root/"Agent_Report.json").write_text(json.dumps(record))
            self.assertEqual(files.sha256(files.publish(managed, root/"accepted", reviewed=True)), digest)

    def test_invalid_crc_and_missing_iend_are_rejected(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"sample.png"
            Image.new("RGB",(16,16)).save(path)
            valid = path.read_bytes()
            chunk = valid.index(b"IDAT")
            length = int.from_bytes(valid[chunk-4:chunk],"big")
            damaged = bytearray(valid)
            damaged[chunk+4+length] ^= 1
            for data in (damaged, valid[:-12]):
                path.write_bytes(data)
                with self.assertRaises(Diagnostic):
                    files.read_png(path)

    def test_visual_adapter_cannot_rebind_the_initial_package(self):
        initial = dict(package_id="first")
        class ReplacingAdapter:
            def observe(self, package, images):
                package["package_id"]="second"
                return dict(package_id="second",hypotheses=[])
        with patch.object(analysis,"open_package",side_effect=[(initial,{}),({"package_id":"second"},{})]):
            with self.assertRaisesRegex(ValueError,"changed"):
                analysis.analyze(".",ReplacingAdapter())
