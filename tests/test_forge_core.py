"""Controller-level safety regressions. Native hosts are test doubles; no DCC is launched."""
from contextlib import redirect_stdout
from hashlib import sha256 as hash_bytes
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from maya_toolkit.forge import __main__ as cli
from maya_toolkit.forge import delivery, host as host_module, pipeline, review, store
from maya_toolkit.mirror_texture_transfer.files import sha256


class ForgeCoreTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.jobs = self.root / "jobs"
        self.jobs.mkdir()
        self.source = self.root / "Original.glb"
        self.source.write_bytes(b"operator input")
        self.job, self.state = store.create(self.jobs, self.source, "CLEAN_STRICT", "bounds-center")
        self.host = Mock()
        self.host.jobs = self.jobs
        self.host.config_sha = "a" * 64
        self.state["host_config_sha256"] = self.host.config_sha
        # In real CLI use the first compulsory intake has already acquired this lock.
        with store.writer(self.job):
            store.save(self.job / "state.json", self.state)

    def command(self, command, *options):
        out = io.StringIO()
        with patch.object(cli, "Host", return_value=self.host), redirect_stdout(out):
            result = cli.main(["--config",str(self.root / "test-config"),command,self.job.name,*options])
        return result, json.loads(out.getvalue())

    def stage_source(self):
        pipeline.intake(self.job, self.state, None)

    def ready(self):
        self.stage_source()
        package = self.job / "provenance" / "package"
        package.mkdir()
        (package / "Portable_Clean.mb").write_bytes(b"fixture scene")
        store.save(package / "Portable_Contract.json", {"schema":"fixture"})
        self.state["seal"] = sha256(package / "Portable_Contract.json")
        visual = self.job / "visual" / "capture"
        visual.mkdir()
        (visual / "fixture.png").write_bytes(b"synthetic capture")
        store.pin(self.job, self.state, "package", package)
        store.pin(self.job, self.state, "visual", visual)
        self.state["gates"].update(G2="PASS", G3="PASS", G4="PASS", G5="PASS", G6="NOT_APPLICABLE")
        store.stage(self.job, self.state, "READY_TO_EXPORT")
        self.host.run.return_value = {"status":"VERIFIED_THIS_PROCESS","contract_sha256":self.state["seal"]}
        self.addCleanup(patch.stopall)
        patch.object(delivery,"open_package",return_value=({"package_id":"fixture"}, {})).start()

    def test_source_and_new_visual_files_are_rechecked(self):
        self.ready()
        added = self.job / self.state["artifacts"]["visual"] / "injected.json"
        added.write_bytes(b"extra")
        with self.assertRaisesRegex(ValueError, "HOLD_CHANGED_ARTIFACT visual"):
            store.check(self.job, self.state)
        added.unlink()
        self.source.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "HOLD_CHANGED_SOURCE"):
            store.check(self.job, self.state)
        self.host.run.assert_not_called()

    def test_failed_state_write_preserves_previous_committed_record(self):
        target = self.job/"state.json"
        original = target.read_bytes()
        count = set(self.job.iterdir())
        with self.assertRaises(ValueError):
            store.save(target, {"status":"DELIVERED","invalid":float("nan")})
        self.assertEqual(target.read_bytes(), original)
        self.assertEqual(set(self.job.iterdir()), count)
        with patch.object(store.os,"replace",side_effect=OSError("interrupted filesystem")), self.assertRaises(OSError):
            store.save(target, {"status":"DELIVERED"})
        self.assertEqual(target.read_bytes(), original)
        self.assertEqual(set(self.job.iterdir()), count)

    def test_delivery_prechecks_gates_and_source_before_invoking_reader(self):
        self.ready()
        self.state["gates"]["G4"] = "NOT_VERIFIED"
        with self.assertRaisesRegex(ValueError,"HOLD_MISSING_GATE"):
            delivery.publish(self.host,self.job,self.state)
        self.state["gates"]["G4"] = "PASS"
        self.state["approval_digest"] = "a"*64
        with self.assertRaisesRegex(ValueError,"HOLD_UNVALIDATED_REPAIR"):
            delivery.publish(self.host,self.job,self.state)
        self.assertFalse(any((self.job/"outputs").iterdir()))
        self.host.run.assert_not_called()

    def test_copy_rejects_external_parent_before_creating_it(self):
        src = self.root / "source-dir"
        src.mkdir()
        dest = self.job / "inputs" / "copied"
        with self.assertRaises(ValueError):
            pipeline.copy_tree(src, dest, {"../../../escaped/subdir/texture.png":"0"*64})
        self.assertFalse((self.jobs / "escaped").exists(), "Rejected dependency created external directories")
        self.assertFalse((self.root / "escaped").exists(), "Rejected dependency escaped the job store")

    def test_orphan_survives_denied_config_without_job_mutation(self):
        self.stage_source()
        orphan = self.job / "outputs" / ("1"*32)
        orphan.mkdir()
        (orphan / "unverified").write_bytes(b"pending")
        before = store.inventory(self.job)
        self.host.config_sha = "b"*64
        code, reply = self.command("status")
        self.assertEqual((code, reply["reason"]), (2, "HOLD_CHANGED_HOST_CONFIG"))
        self.assertEqual(store.inventory(self.job), before)
        self.assertTrue(orphan.is_dir())
        self.host.run.assert_not_called()

    def test_stale_digest_preserves_plan_and_cannot_dispatch(self):
        self.stage_source()
        self.state["approval_digest"] = "1"*64
        store.stage(self.job, self.state, "AWAITING_APPROVAL")
        saved = (self.job/"state.json").read_bytes()
        code, reply = self.command("repair", "--approve-plan", "2"*64)
        self.assertEqual((code, reply["reason"]), (2, "HOLD_STALE_APPROVAL"))
        self.assertEqual((self.job/"state.json").read_bytes(), saved)
        self.assertEqual(list((self.job/"execution").iterdir()), [])
        self.host.run.assert_not_called()

    def test_resume_does_not_rerun_partially_applied_edit(self):
        self.stage_source()
        self.state["approval_digest"] = "1"*64
        store.stage(self.job, self.state, "APPLYING")
        partial = self.job / "execution" / "partial.mb"
        partial.write_bytes(b"incomplete candidate")
        code, reply = self.command("resume")
        self.assertEqual((code, reply["status"]), (2,"REVIEW_RETRY"))
        self.assertNotIn("candidate", reply["artifacts"])
        self.assertEqual(partial.read_bytes(), b"incomplete candidate")
        self.host.run.assert_not_called()

    def test_publish_crash_orphan_requires_independent_recheck(self):
        self.ready()
        stage = store.stage

        def crash_before_commit(job, state, status):
            if status == "DELIVERED":
                raise SystemExit("injected after rename")
            stage(job, state, status)

        with patch.object(store, "stage", side_effect=crash_before_commit), self.assertRaises(SystemExit):
            delivery.publish(self.host,self.job,self.state)
        _, recovered = store.lookup(self.jobs,self.job.name)
        self.assertEqual(recovered["status"], "PUBLISHING")
        self.assertEqual(recovered["gates"]["G8"], "NOT_VERIFIED")
        self.assertNotIn("delivery", recovered["artifacts"])
        orphan, = (self.job/"outputs").iterdir()
        delivery.quarantine_orphans(self.job,recovered)
        self.assertFalse(orphan.exists())
        self.assertEqual(len(list((self.job/"validation").glob("orphan-*"))),1)
        delivery.publish(self.host,self.job,recovered)
        final = self.job / recovered["artifacts"]["delivery"]
        self.assertNotEqual(final, orphan)
        self.assertEqual(store.inventory(final), recovered["pins"]["delivery"])
        self.assertEqual(self.host.run.call_count,2)
        self.assertEqual(recovered["gates"]["G8"],"PASS")
        delivery.rollback(self.job,recovered)
        self.assertFalse(final.exists())
        _, revoked = store.lookup(self.jobs,self.job.name)
        self.assertEqual(revoked["gates"]["G8"], "REVOKED")
        self.assertNotIn("delivery", revoked["artifacts"])

    def test_readback_substitution_after_manifest_creation_cannot_publish(self):
        self.ready()
        emit = delivery.emit

        def corrupt(folder,name,data,expected):
            emit(folder,name,data,expected)
            if name == "Delivery.json":
                (folder / "Readback.json").write_text("{}", encoding="utf8")

        with patch.object(delivery,"emit",side_effect=corrupt), self.assertRaisesRegex(ValueError, "HOLD_DELIVERY_CHANGED"):
            delivery.publish(self.host,self.job,self.state)
        _, state = store.lookup(self.jobs,self.job.name)
        self.assertNotIn("delivery",state["artifacts"])
        self.assertFalse(any((self.job/"outputs").iterdir()))

    def test_blocked_plan_cannot_become_noop_export(self):
        self.ready()
        scan = self.job / "inspection" / "before.json"
        store.save(scan,{"issues":[]})
        for role in ("inspection","readback"):
            store.pin(self.job,self.state,role,scan)
        self.state["gates"]["G5"] = "NOT_VERIFIED"
        plan = dict(status="BLOCKED",steps=[],operations=[],requires_confirmation=False,id="b"*64,
                    refusals=[{"reasons":["unsafe"]}])

        def plan_worker(phase,args,out):
            self.assertEqual(phase,"plan")
            (out/"agent").mkdir(parents=True)
            report = out/"agent"/"Agent_Report.json"
            store.save(report,{"plan":plan,"inputs":{"portable_contract_sha256":self.state["seal"]},"status":"BLOCKED"})
            return {"report_sha256":sha256(report),"status":"BLOCKED"}

        self.host.run.side_effect=plan_worker
        with self.assertRaises(ValueError):
            pipeline.prepare(self.host,self.job,self.state)
        self.assertNotEqual(self.state["gates"]["G5"],"PASS")

    def test_review_rechecks_sealed_payload_after_host_returns(self):
        self.ready()
        delivery.publish(self.host,self.job,self.state)
        folder = self.job / self.state["artifacts"]["delivery"]
        seal = sha256(folder/"Delivery.json")
        returned = self.host.run.return_value

        def replace_after_verified_open(phase,args,out):
            self.assertEqual(phase,"open")
            (folder/"Scene"/"Portable_Clean.mb").write_bytes(b"different bytes")
            return returned

        self.host.run.side_effect=replace_after_verified_open
        with patch.object(review,"open_package"), self.assertRaisesRegex(ValueError,"HOLD_DELIVERY_CONTENT"):
            review.open_delivery(self.host,folder,seal,review=False)

    def test_review_from_another_contract_cannot_publish_even_with_matching_bytes(self):
        self.ready()
        delivery.publish(self.host,self.job,self.state)
        folder = self.job / self.state["artifacts"]["delivery"]
        content = b"same review bytes"
        checksum = hash_bytes(content).hexdigest()
        for wrong_phase in ("save-review","verify-review"):
            def run(phase,args,out):
                if phase == "save-review":
                    out.mkdir()
                    (out/"Review.mb").write_bytes(content)
                return {"status":"SAVED_AWAITING_REOPEN" if phase=="save-review" else "VERIFIED_THIS_PROCESS",
                        "kind":"CLEAN_STRICT","contract_sha256":"f"*64 if phase==wrong_phase else self.state["seal"],
                        "scene":"Review.mb","scene_sha256":checksum,"pid":10 if phase=="save-review" else 11}

            with self.subTest(wrong_phase=wrong_phase), patch.object(review,"open_package"):
                self.host.run.side_effect=run
                with self.assertRaises(ValueError):
                    review.open_delivery(self.host,folder,sha256(folder/"Delivery.json"),review=True)
        self.assertEqual(list((self.jobs/".reviews").glob("*/Review.mb")),[])

    def test_repaired_readback_must_match_approved_digest_in_delivery(self):
        self.ready()
        candidate = self.job / "execution" / "candidate"
        candidate.mkdir()
        (candidate/"Repaired.mb").write_bytes(b"repaired fixture")
        approval = "a"*64
        store.save(candidate/"Repair_Contract.json",{"approved_plan":approval})
        seal = sha256(candidate/"Repair_Contract.json")
        store.pin(self.job,self.state,"candidate",candidate)
        self.state.update(repaired_seal=seal,approval_digest=approval)
        self.state["gates"]["G6"] = "PASS"
        self.host.run.return_value={"status":"VERIFIED_THIS_PROCESS","contract_sha256":seal,"approved_plan":approval}
        delivery.publish(self.host,self.job,self.state)
        folder = self.job / self.state["artifacts"]["delivery"]
        self.host.run.return_value=dict(self.host.run.return_value,approved_plan="b"*64)
        with patch.object(review,"open_package"), self.assertRaises(ValueError):
            review.open_delivery(self.host,folder,sha256(folder/"Delivery.json"),review=False)

    def test_untrusted_scene_seal_does_not_start_host(self):
        source = self.root / "Portable_Clean.mb"
        source.write_bytes(b"loose native scene")
        self.state["source"] = str(source)
        with self.assertRaisesRegex(ValueError,"HOLD_INDEPENDENT_SEAL_REQUIRED"):
            pipeline.intake(self.job,self.state,None,self.host)
        self.assertEqual(self.state["gates"]["G1"],"NOT_VERIFIED")
        self.host.run.assert_not_called()

    def test_host_rejects_crashed_or_noncommitting_child(self):
        config = dict(jobs=str(self.jobs), mesh_scout=str(self.root / "bridge"),
                      dependencies=str(self.root / "deps"))
        for key, file in (("mayapy", "mayapy.exe"),("blender", "blender.exe"),("maya_exe","maya.exe")):
            path = self.root / file
            path.write_bytes(file.encode())
            config[key+"_sha256"] = hash_bytes(path.read_bytes()).hexdigest()
            if key != "maya_exe":
                config[key] = str(path)
        cfg = self.root / "host.json"
        store.save(cfg,config)
        runner = host_module.Host(cfg)

        def crash_child(argv, *, cwd, env, **kwargs):
            self.assertEqual(argv[0],config["mayapy"])
            self.assertEqual(argv[1:4],["-s","-m","maya_toolkit.forge.worker"])
            self.assertNotEqual(env.get("MAYA_APP_DIR"), "DANGEROUS")
            self.assertNotIn("DANGEROUS",env["PYTHONPATH"])
            request = Path(argv[4])
            self.assertEqual(sha256(request), argv[5])
            self.assertEqual(Path(env["MAYA_APP_DIR"]).parent,cwd.parent)
            req = store.read(request)
            if req["args"]["emit"]:
                store.save(Path(req["out"])/"result.json",{"phase":"open","status":"OK","data":{"status":"PASS"}})
            return SimpleNamespace(returncode=74)

        with patch.dict("os.environ",{"MAYA_APP_DIR":"DANGEROUS","PYTHONPATH":"DANGEROUS"}), \
                patch.object(host_module.subprocess,"run",side_effect=crash_child) as proc:
            for i, expected in enumerate(("HOLD_CHILD_NO_COMMIT","HOLD_MAYA_PHASE")):
                with self.assertRaisesRegex(ValueError,expected):
                    runner.run("open",{"emit":bool(i)},self.root/("test-run-"+str(i)))
            with self.assertRaisesRegex(ValueError,"HOLD_UNREGISTERED_PHASE"):
                runner.run("python",{},self.root/"arbitrary")
            (self.root/"maya.exe").write_bytes(b"replaced")
            with self.assertRaisesRegex(ValueError,"HOLD_MAYA_BINARY"):
                runner.run("open",{},self.root/"wrong-host")
            self.assertEqual(proc.call_count,2)
