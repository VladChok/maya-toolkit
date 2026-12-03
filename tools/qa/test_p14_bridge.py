"""Real P1.3 install -> read-only projection -> OFFLINE recording, never Maya."""
import copy
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from toolvault.managed_p13.library import ManagedLibrary
from toolvault.bridge_p14.projection import ReadOnlyLibrary, _V1MemoryView, V1_SOURCE_SHA256
from toolvault.bridge_p14.binding import OfflineReviewSession, OfflineRecordingExecutor, BindingError
from toolvault.bridge_p14.vendor import local_library_v1 as v1


def tree_receipt(root):
    return {path.relative_to(root).as_posix(): {"mtime_ns": path.stat().st_mtime_ns,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None}
        for path in [root, *root.rglob("*")]}


class BridgeProjectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="toolvault-p14-core-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.library = ManagedLibrary(self.base / "library", create=True)
        self.reader = ReadOnlyLibrary(self.library.root)
        self.metadata = {"name": "Literal fixture", "category": "System", "dependencies": [], "maya_min": "2026.3", "maya_max": "2026.3"}

    def install(self, source=b'print("P14_FIXTURE_NOT_EXECUTED")\n', name="fixture.py", extra=None, update=None):
        archive = self.base / ("fixture-" + str(len(list(self.base.glob("*.zip")))) + ".zip")
        files = {name: source, name + ".toolvault.json": json.dumps(self.metadata).encode(), "README.md": b"Read-only fixture"}
        files.update(extra or {})
        with zipfile.ZipFile(archive, "w") as stream:
            for path, raw in files.items(): stream.writestr(path, raw)
        preview = self.library.inspect_zip(archive)
        return self.library.install(preview["token"], "Fixture", "System", [name], update_package_id=update, confirmed=True)

    def action(self):
        return self.reader.snapshot()["actions"][0]["action_id"]

    def session(self, **kwargs):
        recorder = OfflineRecordingExecutor()
        return OfflineReviewSession(self.reader, recorder, **kwargs), recorder

    def test_exact_v1_pin_and_no_constructor_no_writes_full_projection(self):
        package = self.install()
        before = tree_receipt(self.library.root)
        with patch.object(ManagedLibrary, "__init__", side_effect=AssertionError("No writer constructor")), patch.object(v1.LocalLibrary, "__init__", side_effect=AssertionError("No V1 state constructor")):
            for _ in range(3):
                snapshot = self.reader.snapshot()
                self.assertEqual(snapshot["status"], "AVAILABLE")
                self.assertEqual(len(snapshot["actions"]), 1)
                action = snapshot["actions"][0]
                self.assertEqual(action["managed_package_id"], package["package_id"])
                detail = self.reader.inspect_action(action["action_id"])
                self.assertEqual(detail["invocation_contract"], "TOP_LEVEL_PRINT")
                self.assertEqual(detail["v1_issues"], [])
                self.assertNotEqual(detail["v1_tool_id"], action["managed_package_id"])
                self.assertEqual(detail["approval"], "NOT_GRANTED")
                self.assertEqual(detail["hold_reasons"], ["REAL_MAYA_HOLD"])
                self.assertIn("P14_FIXTURE_NOT_EXECUTED", self.reader.source_text(action["action_id"]))
                self.assertIsNone(self.reader.icon_bytes(package["package_id"]))
        self.assertEqual(tree_receipt(self.library.root), before)
        self.assertEqual(hashlib.sha256((ROOT / "toolvault/bridge_p14/vendor/local_library_v1.py").read_bytes()).hexdigest(), V1_SOURCE_SHA256)

    def test_empty_missing_locked_and_pending_stage_states_do_not_recover(self):
        self.assertEqual(self.reader.snapshot()["status"], "EMPTY")
        missing = self.base / "not-initialized"
        self.assertEqual(ReadOnlyLibrary(missing).snapshot()["status"], "UNAVAILABLE")
        self.assertFalse(missing.exists())
        before = tree_receipt(self.library.root)
        with self.library._locked(): self.assertEqual(self.reader.snapshot()["status"], "LOCKED")
        self.assertEqual(tree_receipt(self.library.root), before)
        stage = self.library.root / "staging/stage-pending"
        stage.mkdir(); (stage / "retained.txt").write_text("Do not move")
        before = tree_receipt(self.library.root)
        self.assertEqual(self.reader.snapshot()["status"], "STALE")
        self.assertIn("RECOVERY_REQUIRED", self.reader.snapshot()["reason"])
        self.assertEqual(tree_receipt(self.library.root), before)

    def test_offline_v1_sequence_records_literal_bytes_not_execution(self):
        self.install()
        before = tree_receipt(self.library.root)
        session, recorder = self.session()
        action = self.action()
        with self.assertRaises(BindingError): session.allow(action, confirmed=True)
        session.review(action, confirmed=True)
        with self.assertRaises(BindingError): session.record(action, confirmed=True)
        self.assertFalse(session.state(action)["reviewed"])
        session.review(action, confirmed=True)
        session.allow(action, confirmed=True)
        output = io.StringIO()
        with redirect_stdout(output): receipt = session.record(action, confirmed=True)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(receipt["status"], "RECORDED_NOT_EXECUTED")
        self.assertTrue(receipt["simulated"])
        self.assertEqual(receipt["runtime"], "NOT_RUN")
        self.assertEqual(receipt["production_policy"], "DENY")
        self.assertIn("P14_FIXTURE_NOT_EXECUTED", recorder.calls[0]["source"])
        self.assertEqual(tree_receipt(self.library.root), before)
        with self.assertRaises(BindingError): OfflineReviewSession(self.reader, lambda *args: None)

    def test_update_and_rollback_revoke_even_when_old_bytes_return(self):
        package = self.install(); action = self.action()
        session, recorder = self.session()
        session.review(action, confirmed=True); session.allow(action, confirmed=True)
        old = package["current_version"]
        updated = self.install(b'print("P14_CHANGED_SOURCE")\n', update=package["package_id"])
        self.assertEqual(self.action(), action)
        self.assertFalse(session.state(action)["allowed"])
        with self.assertRaises(BindingError): session.record(action, confirmed=True)
        session.review(action, confirmed=True); session.allow(action, confirmed=True)
        self.library.rollback(package["package_id"], old)
        self.assertFalse(session.state(action)["allowed"])
        self.assertEqual(recorder.calls, [])
        self.assertNotEqual(updated["current_version"], old)

    def test_metadata_disable_remove_entrypoint_and_sidecar_changes_invalidate(self):
        package = self.install(); action = self.action()
        session, recorder = self.session()
        session.review(action, confirmed=True); session.allow(action, confirmed=True)
        self.library.edit(package["package_id"], {"favorite": True})
        self.assertFalse(session.state(action)["allowed"])
        session.review(action, confirmed=True); session.allow(action, confirmed=True)
        self.library.set_enabled(package["package_id"], False)
        self.assertFalse(session.state(action)["allowed"])
        self.assertIn("HOLD_PACKAGE_DISABLED", self.reader.inspect_action(action)["hold_reasons"])
        with self.assertRaises(BindingError): session.review(action, confirmed=True)
        self.library.set_enabled(package["package_id"], True)
        self.metadata["description"] = "New exact sidecar bytes"
        self.install(update=package["package_id"])
        self.assertFalse(session.state(action)["allowed"])
        self.library.uninstall(package["package_id"])
        self.assertEqual(self.reader.snapshot()["status"], "EMPTY")
        with self.assertRaises(BindingError): session.record(action, confirmed=True)
        self.assertEqual(recorder.calls, [])

    def test_function_only_multifile_dependencies_and_version_hold(self):
        self.install(b'def go():\n    print("NOT_INVOKED")\n')
        detail = self.reader.inspect_action(self.action())
        self.assertEqual(detail["invocation_contract"], "FUNCTION_ONLY")
        self.assertTrue(any("HOLD_FUNCTION_ONLY" in reason for reason in detail["hold_reasons"]))
        session, _ = self.session()
        with self.assertRaises(BindingError): session.review(self.action(), confirmed=True)
        package = self.reader.snapshot()["packages"][0]
        self.install(extra={"helper.py": b"VALUE = 1\n"}, update=package["package_id"])
        self.assertTrue(any("multi-file" in reason for reason in self.reader.inspect_action(self.action())["hold_reasons"]))
        self.install(update=package["package_id"])
        detail = self.reader.inspect_action(self.action(), maya_version="2025")
        self.assertTrue(any("HOLD_V1_INSPECTION" in reason for reason in detail["hold_reasons"]))

    def test_corrupt_source_support_and_sidecar_fail_closed_and_revoke_records(self):
        package = self.install(); action = self.action()
        session, recorder = self.session()
        session.review(action, confirmed=True); session.allow(action, confirmed=True)
        root = self.library.root / "objects" / package["current_version"] / "payload"
        for name in ("fixture.py", "fixture.py.toolvault.json", "README.md"):
            path = root / name; raw = path.read_bytes(); path.write_bytes(raw + b"corrupt")
            before = tree_receipt(self.library.root)
            self.assertEqual(self.reader.snapshot()["status"], "CORRUPT")
            with self.assertRaises(BindingError): session.record(action, confirmed=True)
            self.assertEqual(tree_receipt(self.library.root), before)
            path.write_bytes(raw)
        self.assertFalse(session.state(action)["allowed"])
        self.assertEqual(recorder.calls, [])

    def test_mel_recording_wrong_thread_and_recorder_error_truth(self):
        self.install(b'print "P14_MEL_NOT_EXECUTED";\n', name="fixture.mel")
        action = self.action(); self.assertEqual(self.reader.inspect_action(action)["invocation_contract"], "TOP_LEVEL_PRINT")
        session, recorder = self.session(gui_thread_check=lambda: False)
        session.review(action, confirmed=True); session.allow(action, confirmed=True)
        with self.assertRaises(BindingError): session.record(action, confirmed=True)
        self.assertEqual(recorder.calls, [])
        session.gui_thread_check = lambda: True
        recorder.fail = True
        result = session.record(action, confirmed=True)
        self.assertEqual(result["status"], "OFFLINE_RECORDING_ERROR")
        self.assertEqual(result["runtime"], "NOT_RUN")
        self.assertNotIn("completed", str(result).lower())


if __name__ == "__main__": unittest.main()
