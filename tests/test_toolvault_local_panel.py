"""Offline Maya boundary tests. These do not prove Maya runtime compatibility."""
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import types
import unittest
from unittest.mock import Mock, patch

from toolvault.maya_local import panel


class LocalPanelBoundaryTests(unittest.TestCase):
    def test_invoke_rejects_non_ids_before_show(self):
        with patch.object(panel, "show") as show:
            for value in (None, "", "tool.py", "A" * 64, "g" * 64, "0" * 63):
                with self.assertRaises(ValueError):
                    panel.invoke(value)
            show.assert_not_called()

    def test_numeric_runtime_version_preserves_update_and_patch(self):
        cmds = Mock()
        values = {"majorVersion": "2026", "minorVersion": "3", "patchVersion": "0"}
        cmds.about.side_effect = lambda **kw: values[next(iter(kw))]
        self.assertEqual(panel.maya_version(cmds), "2026.3.0")
        values["minorVersion"] = "unknown"
        with self.assertRaises(ValueError):
            panel.maya_version(cmds)

    def test_profile_protection_precedes_state_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            maya = base / "maya"
            cmds = Mock()
            cmds.internalVar.side_effect = lambda **kw: str(maya if "userAppDir" in kw else maya / "2026" / "prefs")
            with patch.dict("os.environ", {}, clear=True):
                for candidate in (maya, maya / "toolvault", base):
                    with self.assertRaises(ValueError):
                        panel.validate_profile(candidate, cmds)
                allowed = base / "isolated-state"
                self.assertEqual(panel.validate_profile(allowed, cmds), allowed.resolve())
                self.assertFalse(allowed.exists())
            with patch.dict("os.environ", {"MAYA_APP_DIR": str(base / "redirected")}):
                with self.assertRaises(ValueError):
                    panel.validate_profile(base / "redirected" / "state", cmds)

    def test_profile_validation_preserves_original_path_for_link_checks(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            original = base / "candidate-alias"
            actual = base / "actual-target"
            cmds = Mock()
            cmds.internalVar.return_value = str(base / "protected-maya")
            resolve = Path.resolve
            def resolution(value, *args, **kwargs):
                return actual if value == original else resolve(value, *args, **kwargs)
            with patch.object(Path, "resolve", resolution), patch.dict(os.environ, {}, clear=True):
                self.assertEqual(panel.validate_profile(original, cmds), original)

    def test_dependency_probe_never_imports_candidate_module(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            marker = root / "IMPORTED"
            (root / "untrusted_probe.py").write_text(
                "from pathlib import Path\nPath(" + repr(str(marker)) + ").write_text('bad')\n", encoding="utf-8")
            cmds = Mock()
            cmds.pluginInfo.return_value = False
            with patch.object(sys, "path", [str(root)]):
                found = panel.available_dependencies(("python:untrusted_probe", "python:missing_probe", "plugin:missing"), cmds)
            self.assertEqual(found, ("python:untrusted_probe",))
            self.assertNotIn("untrusted_probe", sys.modules)
            self.assertFalse(marker.exists())

    def test_executor_refuses_non_main_thread_before_source(self):
        with patch.object(panel, "is_gui_thread", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "main thread"):
                panel.execute_source("python", "raise AssertionError('must not execute')", "test.py")

    def test_executor_uses_captured_python_and_mel_text(self):
        maya = types.ModuleType("maya")
        mel = types.ModuleType("maya.mel")
        mel.eval = Mock(return_value=None)
        maya.mel = mel
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / "marker"
            filename = str(Path(directory) / "approved.py")
            source = "from pathlib import Path\nPath(" + repr(str(marker)) + ").write_text(__file__)"
            with patch.dict(sys.modules, {"maya": maya, "maya.mel": mel}), patch.object(panel, "is_gui_thread", return_value=True):
                panel.execute_source("python", source, filename)
                self.assertEqual(marker.read_text(), filename)
                panel.execute_source("mel", "print(\"captured\");", "approved.mel")
                mel.eval.assert_called_once_with("print(\"captured\");")
                with self.assertRaises(ValueError):
                    panel.execute_source("unknown", "", "")


class LocalPanelQtTests(unittest.TestCase):
    def test_real_offscreen_qt_lifecycle_with_fake_maya(self):
        # PySide6 is an explicit test dependency. Missing Qt is a failure, not a
        # skipped PASS. This exercises real widgets but never loads real Maya.
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6 import QtCore, QtWidgets
        from shiboken6 import isValid
        self.__class__.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        self.assertTrue(panel.is_gui_thread())
        worker_observations = []
        def worker():
            worker_observations.append(panel.is_gui_thread())
            try:
                panel.show()
            except RuntimeError as error:
                worker_observations.append(str(error))
        thread = threading.Thread(target=worker)
        thread.start()
        thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertEqual(worker_observations, [False, "Open ToolVault on Maya's GUI main thread"])
        from toolvault.maya_native.launcher import LaunchResult, LaunchStatus
        maya = types.ModuleType("maya")
        cmds, omui = (types.ModuleType("maya." + name) for name in ("cmds", "OpenMayaUI"))
        omui.MQtUtil = types.SimpleNamespace(mainWindow=lambda: None)
        cmds.about = lambda **kw: {"majorVersion": "2026", "minorVersion": "3", "patchVersion": "0"}[next(iter(kw))]
        cmds.pluginInfo = lambda *args, **kw: False
        maya.cmds, maya.OpenMayaUI = cmds, omui
        shelf = types.ModuleType("toolvault.maya_native.maya_shelf")
        shelf.open_catalog = Mock(return_value=LaunchResult(LaunchStatus.READY, None, "offline fixture", None, created=True, instance_id="a" * 32))
        shelf.close_catalog = Mock(return_value=LaunchResult(LaunchStatus.CLOSED, None, "offline closed", None))
        shelf.close_owned_catalog = shelf.close_catalog
        modules = {"maya": maya, "maya.cmds": cmds, "maya.OpenMayaUI": omui,
                   "toolvault.maya_native.maya_shelf": shelf}
        with tempfile.TemporaryDirectory() as directory, patch.dict(sys.modules, modules):
            base = Path(directory)
            cmds.internalVar = lambda **kw: str(base / "protected-maya")
            scripts = base / "scripts"
            scripts.mkdir()
            source = scripts / "smoke.py"
            source.write_text("print('OFFLINE fixture result')\n", encoding="utf-8")
            metadata = {"name": "Offline smoke", "category": "Tests", "dependencies": [],
                        "maya_min": "2026.3", "maya_max": "2026.3.9"}
            Path(str(source) + ".toolvault.json").write_text(json.dumps(metadata), encoding="utf-8")
            try:
                widget = panel.show(base / "state")
                widget.confirm = lambda *args: True
                widget.library.trust_root(scripts, confirmed=True)
                widget.rescan()
                widget.list.setCurrentRow(0)
                tool_id = widget.current.tool_id
                self.assertFalse(widget.run.isEnabled())
                with self.assertRaises(ValueError):
                    panel.invoke(tool_id)
                widget.mark_reviewed()
                self.assertTrue(widget.approve.isEnabled())
                widget.allow()
                widget.toggle_favorite()
                self.assertTrue(widget.current.favorite)
                widget.search.setText("absent")
                self.assertEqual(widget.list.count(), 0)
                self.assertFalse(widget.run.isEnabled())
                result = panel.invoke(tool_id)
                self.assertTrue(result.ok)
                self.assertIn("OFFLINE fixture result", result.output)
                widget.confirm = lambda *args: False
                self.assertIsNone(panel.invoke(tool_id))
                widget.confirm = lambda *args: True
                widget.resize(440, 560)
                self.app.processEvents()
                self.assertLessEqual(widget.width(), 460)
                self.assertEqual(widget.root_label.textFormat(), QtCore.Qt.TextFormat.PlainText)
                self.assertIn("Tool ID: " + tool_id, widget.metadata.text())
                self.assertTrue(widget.metadata.textInteractionFlags() & QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
                widget.open_registry()
                shelf.close_catalog.return_value = LaunchResult(LaunchStatus.START_FAILED, None, "fixture failed cleanup", None)
                panel.close()
                self.assertIs(panel._panel, widget)
                self.assertTrue(widget._owns_catalog)
                shelf.close_catalog.return_value = LaunchResult(LaunchStatus.CLOSED, None, "offline closed", None)
                widget.reject()  # Escape route must also clean up the owned child.
                self.assertFalse(widget._owns_catalog)
                self.assertFalse(widget.isVisible())
                panel.close()
                self.assertIsNone(panel._panel)
                QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
                self.assertFalse(isValid(widget))
                widget = panel.show(base / "state")
                widget.list.setCurrentRow(0)
                self.assertTrue(widget.current.favorite)
                self.assertTrue(widget.current.approved)
                widget.revoke_selected()
                self.assertFalse(widget.run.isEnabled())
                with self.assertRaises(ValueError):
                    panel.invoke(tool_id)
                with self.assertRaises(ValueError):
                    panel.invoke("0" * 64)
                shelf.open_catalog.return_value = LaunchResult(LaunchStatus.BROWSER_FAILED, None, "new child/browser failed", None, created=True, instance_id="b" * 32)
                widget.open_registry()
                self.assertTrue(widget._owns_catalog)
                before = shelf.close_catalog.call_count
                panel.close()
                self.assertEqual(shelf.close_catalog.call_count, before + 1)
                shelf.close_owned_catalog.assert_called_with("b" * 32)
                widget = panel.show(base / "state")
                widget.open_registry()
                self.assertEqual(widget._catalog_instance, "b" * 32)
                shelf.close_catalog.return_value = LaunchResult(LaunchStatus.NOT_OWNED, None, "old child replaced", None)
                panel.close()
                self.assertIsNone(panel._panel)
                self.assertFalse(widget._owns_catalog)
                shelf.close_owned_catalog.assert_called_with("b" * 32)
                widget = panel.show(base / "state")
                shelf.open_catalog.return_value = LaunchResult(LaunchStatus.BROWSER_FAILED, None, "preexisting/browser failed", None)
                widget.open_registry()
                self.assertFalse(widget._owns_catalog)
                shelf.open_catalog.return_value = LaunchResult(LaunchStatus.FOCUSED, None, "preexisting", None)
                widget.open_registry()
                self.assertFalse(widget._owns_catalog)
                before = shelf.close_catalog.call_count
                panel.close()
                self.assertEqual(shelf.close_catalog.call_count, before)
            finally:
                # Cleanup only the fake owned route; no process exists in this test.
                shelf.close_catalog.return_value = LaunchResult(LaunchStatus.CLOSED, None, "offline closed", None)
                panel.close()


if __name__ == "__main__":
    unittest.main()
