import json
from pathlib import Path
import sys
import tempfile
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from maya_toolkit.code_mode.core import Fault
from maya_toolkit.code_mode.p031.reconciliation import Baseline, Executor, Journal, request_for
from maya_toolkit.code_mode.p031.registry import Denied
from maya_toolkit.code_mode.p033.client import OwnedClient
from maya_toolkit.code_mode.p033.service import ReadRoutes


class IndependentAdmissions(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.journal = Journal(Path(self.folder.name) / "audit.jsonl")
        self.addCleanup(self.journal.close)
        keys = [str(uuid.uuid4()) for _ in range(3)]
        self.bound = Baseline(keys[0], keys[1], 0, keys[2], "a" * 64)
        self.calls = []
        self.engine = Executor(self.journal, lambda:self.bound,
                               {"scene.inspect":lambda:self.calls.append(1) or ["fixture"]}, isolated=True)
        self.routes = ReadRoutes(self.engine, lambda:self.bound, before_bind=None, bound=None)
        self.ticket, self.owner = self.routes.issue_client()
        self.other, self.other_owner = self.routes.issue_client()
        self.req = request_for(self.bound, self.owner, "scene.inspect")

    def send(self, op, body, ticket=None):
        return self.routes.handle(op, {"ticket": ticket or self.ticket, "body": body})

    def test_auth_precedes_lookup(self):
        with self.assertRaisesRegex(Denied, "AUTH"):
            self.send("status", {"request_id":self.req["request_id"]}, "nobody")

    def test_owner_not_supplied_by_body(self):
        self.send("submit", self.req)
        with self.assertRaisesRegex(Denied, "OWNER_MISMATCH"):
            self.send("status", {"request_id":self.req["request_id"]}, self.other)
        with self.assertRaisesRegex(Denied, "AUTH_OR_DEADLINE"):
            self.send("submit", self.req, self.other)

    def test_duplicate_payload_bound_to_original_result(self):
        self.send("submit", self.req)
        self.engine.run_next()
        done = self.send("submit", self.req)
        self.assertEqual(["fixture"], done["result"])
        self.assertEqual(done, self.send("status", {"request_id":self.req["request_id"]}))
        self.assertEqual([1], self.calls)
        with self.assertRaisesRegex(Denied, "DIFFERENT_PAYLOAD"):
            self.send("submit", dict(self.req, timeout_seconds=1))

    def test_context_is_host_owned(self):
        self.assertEqual(self.bound.wire(), self.send("context", {})["context"])
        with self.assertRaisesRegex(Denied, "SCHEMA"):
            self.send("context", {"scene_id":"fake"})
        with self.assertRaisesRegex(Denied, "LIMIT"):
            self.routes.issue_client()

    def test_unknown_lookup_does_not_dispatch(self):
        with self.assertRaisesRegex(Denied, "NO_REPLAY"):
            self.send("status", {"request_id":self.req["request_id"]})
        self.assertEqual([], self.calls)

    def test_reserved_service_cannot_be_used_by_client(self):
        from types import SimpleNamespace
        service = SimpleNamespace(server=SimpleNamespace(server_port=17557))
        with self.assertRaisesRegex(Fault, "OWNED_EPHEMERAL"):
            OwnedClient(service, "", "", self.ticket, self.owner)

    def test_running_restart_reconciles_to_unknown(self):
        self.send("submit", self.req)
        row = self.engine.rows[self.req["request_id"]]
        self.engine._change(row, "RUNNING")
        self.journal.close()
        recovered = Journal(Path(self.folder.name) / "audit.jsonl")
        self.addCleanup(recovered.close)
        engine = Executor(recovered, lambda:self.bound, {}, isolated=True)
        self.assertTrue(engine.held)
        self.assertEqual("UNKNOWN", engine.status(self.req["request_id"],self.owner)["state"])
        with self.assertRaisesRegex(Denied, "HELD"):
            engine.run_next()
