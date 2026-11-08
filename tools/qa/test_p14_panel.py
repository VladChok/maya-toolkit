"""Native widget boundary tests. Fake read-only reader; never import Maya/payloads."""
import copy
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6 import QtCore, QtWidgets
from shiboken6 import isValid
from toolvault.bridge_p14 import panel


class Reader:
    def __init__(self, title='<img src=file:///never-read> literal', delay=0):
        self.delay = delay
        self.calls = []
        self.rows = [dict(action_id='a', title=title, category='System', favorite=True,
            enabled=True, language='python', relative_entrypoint='literal.py',
            managed_package_id='p', version_id='v', source_sha256='s', closure_sha256='v',
            trust_revision=1, generation=1, state_sha256='state')]
        self.state = 'AVAILABLE'

    def snapshot(self):
        self.calls.append(('snapshot', threading.get_ident()))
        time.sleep(self.delay)
        return dict(status=self.state, reason='fixture state', actions=copy.deepcopy(self.rows),
                    categories=['System'], packages=[{}])

    def inspect_action(self, action_id, **kwargs):
        self.calls.append(('inspect', threading.get_ident()))
        time.sleep(self.delay)
        return dict(self.rows[0], status='AVAILABLE', source='print("LITERAL_ONLY")',
                    hold_reasons=['REAL_MAYA_HOLD'], dependencies=[], compatibility={})

    def icon_bytes(self, package_id):
        return None


class PanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        self.widgets = []

    def make(self, reader=None):
        widget = panel.create_panel(reader)
        self.widgets.append(widget)
        widget.show()
        return widget

    def tearDown(self):
        for widget in self.widgets:
            if isValid(widget):
                widget.setProperty(panel.OWNER_PROPERTY, widget.owner_token)
                widget.close()
                QtCore.QCoreApplication.sendPostedEvents(widget, QtCore.QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def test_literal_source_registered_only_and_runtime_hold(self):
        reader = Reader()
        widget = self.make(reader)
        self.assertTrue(widget.wait_for_idle())
        self.assertEqual(widget.list.count(), 1)
        self.assertEqual(widget.source.toPlainText(), 'print("LITERAL_ONLY")')
        self.assertIn('<img src=file:///never-read>', widget.details.toPlainText())
        self.assertEqual(widget.status.textFormat(), QtCore.Qt.TextFormat.PlainText)
        self.assertIn('OFFLINE', widget.context.text())
        for button in (widget.run_button, widget.allow_button, widget.review_button):
            self.assertFalse(button.isEnabled())
        self.assertTrue(all(tid != threading.get_ident() for _, tid in reader.calls))
        with self.assertRaises(ValueError):
            widget.select_action('unregistered.py')

    def test_local_search_category_favorites_are_readonly(self):
        reader = Reader()
        widget = self.make(reader)
        self.assertTrue(widget.wait_for_idle())
        before = len(reader.calls)
        widget.search.setText('absent')
        self.assertEqual(widget.list.count(), 0)
        widget.search.clear()
        widget.favorites.setChecked(True)
        widget.category.setCurrentIndex(1)
        self.assertEqual(widget.list.count(), 1)
        self.assertEqual(len(reader.calls), before)
        self.assertEqual(reader.rows[0]['favorite'], True)

    def test_root_switch_coalesces_and_progresses_without_wait_helper(self):
        slow = Reader('old', .06)
        current = Reader('new', .01)
        widget = self.make(slow)
        widget.attach_reader(current)
        widget.refresh()
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and widget.current_details is None:
            self.app.processEvents()
            time.sleep(.005)
        self.assertEqual(widget.current_details['title'], 'new')
        self.assertIsNone(widget._pending)

    def test_nonavailable_states_clear_admitted_source(self):
        reader = Reader()
        widget = self.make(reader)
        self.assertTrue(widget.wait_for_idle())
        for state in ('LOCKED', 'UNAVAILABLE', 'STALE', 'CORRUPT'):
            reader.state = state
            widget.refresh()
            self.assertTrue(widget.wait_for_idle())
            self.assertEqual(widget.list.count(), 0)
            self.assertEqual(widget.source.toPlainText(), '')
            self.assertIn(state, widget.status.text())

    def test_binding_change_requires_refresh(self):
        reader = Reader()
        widget = self.make(reader)
        self.assertTrue(widget.wait_for_idle())
        reader.rows[0]['generation'] = 2
        widget.select_action('a')
        self.assertTrue(widget.wait_for_idle())
        self.assertEqual(widget.list.count(), 0)
        self.assertEqual(widget.source.toPlainText(), '')

    def test_wrong_thread_fails_before_qt_access(self):
        widget = self.make()
        errors = []
        def invoke():
            for callback in (widget.refresh, lambda: panel.show('/does/not/exist'), panel.close):
                try:
                    callback()
                except RuntimeError:
                    errors.append(True)
        thread = threading.Thread(target=invoke)
        thread.start(); thread.join()
        self.assertEqual(len(errors), 3)
        self.assertNotIn('maya.cmds', sys.modules)

    def test_close_during_read_never_updates_replacement(self):
        widget = self.make(Reader('old', .3))
        worker = widget._worker
        widget.close()
        self.assertEqual(widget.worker_close_status, 'DRAINING_READ_ONLY')
        QtCore.QCoreApplication.sendPostedEvents(widget, QtCore.QEvent.Type.DeferredDelete)
        replacement = self.make(Reader('replacement'))
        self.assertTrue(replacement.wait_for_idle())
        worker.join(1)
        self.app.processEvents()
        self.assertEqual(replacement.current_details['title'], 'replacement')

    def test_foreign_owner_and_name_collision_are_not_closed(self):
        widget = self.make()
        widget.setProperty(panel.OWNER_PROPERTY, 'foreign')
        self.assertFalse(widget.close())
        self.assertTrue(isValid(widget))
        with self.assertRaises(RuntimeError):
            panel.create_panel(None)

    def test_import_does_not_load_qt_maya_or_webengine(self):
        code = "import sys; from toolvault.bridge_p14 import panel; assert not any(k.startswith(('PySide6', 'maya', 'http.server')) for k in sys.modules)"
        result = subprocess.run([sys.executable, '-B', '-c', code], cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_singleton_show_close_reopen_owns_only_its_window(self):
        from shiboken6 import getCppPointer
        main = QtWidgets.QWidget()
        maya = types.ModuleType('maya')
        cmds = types.ModuleType('maya.cmds')
        cmds.about = lambda **kw: {'majorVersion':'2026', 'minorVersion':'3', 'patchVersion':'0'}[next(iter(kw))]
        omui = types.ModuleType('maya.OpenMayaUI')
        omui.MQtUtil = types.SimpleNamespace(mainWindow=lambda: getCppPointer(main)[0])
        maya.cmds, maya.OpenMayaUI = cmds, omui
        with patch.dict(sys.modules, {'maya':maya, 'maya.cmds':cmds, 'maya.OpenMayaUI':omui}):
            first = panel.show()
            self.widgets.append(first)
            self.assertIs(panel.show(), first)
            self.assertEqual(first.runtime_version, '2026.3.0')
            self.assertTrue(panel.close())
            second = panel.show()
            self.widgets.append(second)
            self.assertIsNot(first, second)
            self.assertFalse(isValid(first))
            self.assertIs(panel._panel, second)
            self.assertTrue(isValid(main))
            self.assertTrue(panel.close())
        main.deleteLater()


if __name__ == '__main__':
    unittest.main(verbosity=2)
