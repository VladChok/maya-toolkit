"""Offline tests. No Maya, Codex, network or model."""
from copy import deepcopy
import json
from pathlib import Path
import os
os.environ.setdefault("LOCALAPPDATA", str(Path(__file__).resolve().parent))
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import native_probe as N
import probe_hook as H
sys.path[:0] = [str(N.pc.REPO/"tools"), str(N.pc.REPO/"scripts")]

RID = "11111111-1111-4111-8111-111111111111"
CHUNK = "ForgeB1_"+RID
PARTIAL = ["|Forge_BenchCube", "|Forge_BenchCube|Forge_BenchCubeShape"]


class FakeMaya:
    """Scene after a rollback: one foreign Undo entry, the own partial chunk in Redo."""
    def __init__(self, redo=CHUNK, top=None):
        self.undos, self.redos, self.calls = ["user"], [redo] if redo else [], []
        self.nodes, self.top = ["|user"], top

    def undoInfo(self, q, **flag):
        stacks = dict(undo=self.undos, redo=self.redos)
        for key in flag:
            if key == "state":
                return True
            stack = stacks[key[:4]]
            return not stack if key.endswith("Empty") else (stack[-1] if stack else "")
        return len(self.undos)

    def redo(self):
        self.calls.append("redo")
        self.redos.pop()
        self.undos.append(self.top or CHUNK)
        self.nodes += PARTIAL

    def undo(self):
        self.calls.append("undo")
        self.redos.append(self.undos.pop())
        self.nodes = self.nodes[:-2]

    def file(self, **_):
        return True

    def state(self):
        return dict(queue=H.queue(self), full=dict(modified=True, nodes=[[n, "", [n]] for n in self.nodes]))


def run_replay(maya, rolled_back=None):
    saved = {}
    rolled_back = rolled_back or maya.state()
    saved["replay"] = H.replay(maya, maya.state, saved.__setitem__, CHUNK, rolled_back)
    saved["after-rollback"] = rolled_back
    saved["before"] = deepcopy(rolled_back)
    saved["before"]["queue"].update(redo_empty=True, redo_name="")
    return saved


class Replay(unittest.TestCase):
    def test_own_chunk_is_replayed_and_restored(self):
        maya = FakeMaya()
        saved = run_replay(maya)
        self.assertEqual(maya.calls, ["redo", "undo"])
        verdict = N.review_undo(saved.__getitem__, RID)
        self.assertTrue(all(verdict["checks"].values()), verdict)
        self.assertTrue(verdict["partial_operation_redoable"] and verdict["redo_changed"])
        self.assertEqual(verdict["replay_added"], PARTIAL)

    def test_foreign_or_empty_redo_is_never_touched(self):
        for redo in ("user-redo", None):
            maya = FakeMaya(redo)
            saved = run_replay(maya)
            self.assertEqual((saved["replay"], maya.calls), (dict(status="NOT_REDOABLE"), []))
            self.assertFalse(N.review_undo(saved.__getitem__, RID)["partial_operation_redoable"])

    def test_changed_scene_is_not_replayed(self):
        maya = FakeMaya()
        old = maya.state()
        maya.nodes.append("|late")
        saved = run_replay(maya, old)
        self.assertEqual((saved["replay"]["status"], maya.calls), ("SKIPPED", []))
        self.assertFalse(N.review_undo(saved.__getitem__, RID)["checks"]["replay_status"])

    def test_foreign_top_after_redo_is_not_undone(self):
        maya = FakeMaya(top="other")
        with self.assertRaisesRegex(RuntimeError, "REPLAY_TOP_NOT_OWNED"):
            run_replay(maya)
        self.assertEqual(maya.calls, ["redo"])

    def test_lost_scene_or_undo_is_a_hold(self):
        for path in (("full", "nodes", []), ("queue", "undo_depth", 9)):
            saved = run_replay(FakeMaya())
            saved["before"][path[0]][path[1]] = path[2]
            self.assertFalse(all(N.review_undo(saved.__getitem__, RID)["checks"].values()))


class Bootstrap(unittest.TestCase):
    def test_stock_hook_and_fault_run_before_the_probe(self):
        import forge_owner
        write = Path.write_text
        for fault in (False, True):
            with tempfile.TemporaryDirectory() as folder:
                host = Path(folder)
                code = ("import sys; sys.path.insert(0,'x'); from maya_toolkit.code_mode.v1.ui import start; "
                        "start('request.json')")

                def run(*_, **__):
                    (host/"bootstrap.mel").write_text("python("+json.dumps(code)+");\n")
                    return 0

                with patch.object(N.pc, "check_source"), patch.object(forge_owner, "check_install"), \
                        patch.object(forge_owner, "run", run):
                    self.assertEqual(N.launch(host, fault), 0)
                self.assertIs(Path.write_text, write)
                final = json.loads((host/"bootstrap.mel").read_text().rstrip()[7:-2])
            compile(final, "bootstrap", "exec")
            marks = [repr(str(N.pc.HOOK)), *(["inject_failure.py"] if fault else []), "probe_hook.py",
                     "v1.b1.ui import start"]
            places = [final.index(m) for m in marks]
            self.assertEqual(places, sorted(places))
            self.assertEqual("inject_failure.py" in final, fault)


class Plan(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.host = Path(self.folder.name)

    def session(self):
        """Run the real Card against a double that stores intents the way SessionB1 does."""
        from maya_toolkit.code_mode.p031.reconciliation import canonical
        from maya_toolkit.code_mode.v1.b1 import EDITION
        from maya_toolkit.code_mode.v1.b1.contract import Registry, plan_digest
        ledger = self.host/"client-intents"/RID
        ledger.mkdir(parents=True)
        (self.host/"bench-control").mkdir()
        (self.host/"bench-control/ready.json").write_text('{"meshes":[{"name":"P032_cube"}]}')
        submits = []

        def send(tool, args):
            op, body = (("model.preview", args["edit"]) if tool == "forge_preview"
                        else ("model.apply", dict(preview=args["preview"])))
            Registry().validate(op, body, EDITION)
            req = dict(session_id=RID, scene_id=RID, revision=1, bridge_generation=RID, fingerprint="a"*64,
                       client_id=RID, request_id=args["request_id"], registry_version=EDITION, operation=op,
                       arguments=body, timeout_seconds=20)
            (ledger/args["request_id"]).write_bytes(canonical(req))
            size = len(canonical(dict(ticket="t"*43, body=req)))
            submits.append(dict(request_id=args["request_id"], operation=op, received_bytes=size, canonical_bytes=size))
            result = (dict(edit=body, dry_run=True) if op == "model.preview" else
                      dict(verified=True, created=4, objects=[dict(observed=dict(name=i["name"], xyz=i["xyz"], faces=6))
                                                              for i in N.PLAN["items"]]))
            return dict(request_id=args["request_id"], state="COMPLETED",
                        result=dict(result, plan_sha256=plan_digest(N.PLAN)))

        card = N.pc.Card("P03", "B1", send, None)
        return card.run(), card.trace, submits

    def test_exact_plan_and_envelope_sizes(self):
        answer, trace, submits = self.session()
        self.assertEqual([o["name"] for o in answer["objects"]], [i["name"] for i in N.PLAN["items"]])
        result = dict(undo=1, tool_requests=2, native_calls=["model.preview", "model.apply"])
        verdict = N.review_plan(dict(submits=submits).__getitem__, self.host, trace, result)
        self.assertTrue(all(verdict["checks"].values()), verdict)
        submits[0]["received_bytes"] = None
        verdict = N.review_plan(dict(submits=submits).__getitem__, self.host, trace, result)
        self.assertFalse(verdict["checks"]["sizes_agree"])

    def test_answer_must_hold_all_four_objects(self):
        answer, trace, _ = self.session()
        safe = dict(checks={}, quality=dict(objects=False), verdict="PASS", observed_undo=1)
        for count, outcome in ((4, "COMPLETED"), (3, "FAILED")):
            with patch.object(N.O, "oracle", return_value=deepcopy(safe)):
                got = N.assess("P03", "B1", dict(objects=answer["objects"][:count]), None, trace, (0, 0, 0), [])
            self.assertEqual(got["outcome"], outcome)


if __name__ == "__main__":
    unittest.main()
