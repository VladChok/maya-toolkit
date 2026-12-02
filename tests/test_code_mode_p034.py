from pathlib import Path
import sys
import tempfile
import unittest
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from maya_toolkit.code_mode.core import Fault
from maya_toolkit.code_mode.p031.reconciliation import Baseline, Principal
from maya_toolkit.code_mode.p034.adapter import CodeSession
from maya_toolkit.code_mode.p034.ui import inspector_programs


class AdapterTests(unittest.TestCase):
    def setUp(self):
        session, scene, generation = (str(uuid.uuid4()) for _ in range(3))
        bound = Baseline(session, scene, 1, generation, "b" * 64)
        class Client:
            principal = Principal(session, str(uuid.uuid4()))
            current = bound
            calls = []
            def context(self):
                return self.current
            def read(self, operation, baseline):
                if self.current != baseline:
                    raise Fault("STALE")
                self.calls.append(operation)
                return {"texture.status":[{"node":"kept","status":"PRESENT"},{"node":"lost","status":"MISSING"}]}
        self.client = Client()
        self.code = CodeSession(self.client, lambda event:None)
        self.addCleanup(self.code.close)

    def test_filtered_issue_survives_exact_detail(self):
        data = self.code.engine.execute(inspector_programs()["material"])
        self.assertEqual(1, data["coverage"]["findings"]["STATUS_MISSING"])
        self.assertEqual([{"node":"kept"}], data["results"]["summary"])
        detail = self.code.engine.fetch(data["details"]["source"]["ref"],offset=1,limit=1)
        self.assertEqual([{"node":"lost","status":"MISSING"}], detail["rows"])
        self.assertEqual(["material.inspect"], self.client.calls)

    def test_handle_revoked_on_epoch_change(self):
        value = self.code.engine.execute(inspector_programs()["material"])
        old = self.client.current
        self.client.current = Baseline(old.session_id, str(uuid.uuid4()), old.revision, old.bridge_generation, old.fingerprint)
        with self.assertRaisesRegex(Fault, "STALE"):
            self.code.engine.fetch(value["details"]["source"]["ref"])

    def test_foreign_tool_denied_before_dispatch(self):
        program = inspector_programs()["material"]
        program["steps"][0]["tool"] = "python"
        with self.assertRaisesRegex(Fault, "DENIED"):
            self.code.engine.execute(program)
        self.assertFalse(self.client.calls)
