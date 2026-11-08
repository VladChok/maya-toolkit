"""Real native Qt widgets over a real P1.3 fixture library, never actual Maya.

No source payload is imported or executed. All library writes are explicit P1.3
fixture setup or controlled tamper tests in a TemporaryDirectory. The bridge's
read-only phases require identical source bytes and file/directory mtimes.
"""
from pathlib import Path
import argparse
from contextlib import contextmanager
import hashlib
import json
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from PySide6 import QtCore, QtWidgets
from toolvault.managed_p13.library import ManagedLibrary
from toolvault.bridge_p14.projection import ReadOnlyLibrary
from toolvault.bridge_p14.panel import create_panel


def fingerprint(root):
    result = {}
    for path in [root, *sorted(root.rglob('*'))]:
        data = path.stat()
        result[path.relative_to(root).as_posix()] = {'mtime_ns': data.st_mtime_ns,
            'size': data.st_size if path.is_file() else None,
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None}
    return result


class Scenario:
    def __init__(self, fixtures, out):
        self.fixtures, self.out, self.checks = fixtures, out, []
        self.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(['ToolVault P1.4 OFFLINE QA'])
        self.app.setQuitOnLastWindowClosed(False)
        self.widgets = []

    def check(self, value, label):
        if not value: raise AssertionError(label)
        self.checks.append({'check': label, 'status': 'PASS'})
        print('PASS:', label, flush=True)

    def wait(self, condition, seconds=10):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self.app.processEvents()
            if condition(): return
            time.sleep(.005)
        raise TimeoutError('Native read-only scenario timed out')

    def open(self, reader):
        panel = create_panel(reader, runtime_version='2026.3', runtime_kind='OFFLINE')
        self.widgets.append(panel)
        panel.show()
        self.check(panel.wait_for_idle(10000), 'Native read worker reaches idle')
        self.app.processEvents()
        return panel

    def close(self, panel):
        worker = panel._worker
        self.check(panel.close(), 'Owned native panel accepts close')
        if worker: worker.join(timeout=2)
        self.check(worker is None or not worker.is_alive(), 'Owned read thread has stopped')
        self.app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
        self.app.processEvents()
        self.widgets.remove(panel)

    @contextmanager
    def scratch(self):
        with tempfile.TemporaryDirectory(prefix='toolvault-p14-native-') as temporary:
            try:
                yield temporary
            finally:
                # Retire readers before removing their isolated fixture root,
                # including failure paths, never a user-selected library.
                for panel in list(self.widgets): self.close(panel)

    def run(self):
        archives = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in self.fixtures.glob('*.zip')}
        with self.scratch() as temporary:
            managed = Path(temporary) / 'managed'
            producer = ManagedLibrary(managed, create=True)
            specifications = [
                ('readonly-print.zip', 'P1.4 print fixture', 'System', ['print_fixture.py']),
                ('readonly-mel.zip', 'P1.4 MEL fixture', 'System', ['print_fixture.mel']),
                ('unsupported-functions.zip', 'P1.4 function-only fixture', 'System', ['function_only.py']),
                ('unsupported-package.zip', 'P1.4 unsupported package', 'Rig', ['main.py', 'second.py']),
            ]
            installed = []
            for archive, title, category, entries in specifications:
                preview = producer.inspect_zip((self.fixtures / archive).resolve())
                installed.append(producer.install(preview['token'], title, category, entries, confirmed=True))
            producer.edit(installed[0]['package_id'], {'favorite': True,
                'description': 'Literal owner metadata <img src="file:///not-a-source">'})
            baseline = fingerprint(managed)
            reader = ReadOnlyLibrary(managed)
            panel = self.open(reader)
            self.check(panel.snapshot_data['status'] == 'AVAILABLE', 'Read-only projection is AVAILABLE')
            self.check(panel.list.count() == 5, 'Only five registered actions from four packages are shown')
            actions = panel.snapshot_data['actions']
            self.check(not any(a['relative_entrypoint'].startswith('helpers/') for a in actions), 'Unregistered support modules are not tool buttons')
            self.check(all(not b.isEnabled() for b in [panel.review_button, panel.allow_button, panel.run_button]), 'Review/allow/run stay disabled behind REAL_MAYA_HOLD')
            self.check('OFFLINE' in panel.context.text(), 'Screenshot context explicitly says OFFLINE, not Maya runtime')
            panel.search.setText('function-only')
            self.check(panel.list.count() == 1, 'Search filters actual registered metadata')
            panel.search.clear()
            panel.favorites.setChecked(True)
            self.check(panel.list.count() == 1, 'P1.3 favorite is read without changing it')
            panel.favorites.setChecked(False)
            panel.category.setCurrentIndex(panel.category.findData('Rig'))
            self.check(panel.list.count() == 2, 'Source package category filters its two registered actions')
            panel.category.setCurrentIndex(0)
            selected = next(a for a in actions if a['relative_entrypoint'] == 'print_fixture.py')
            panel.select_action(selected['action_id'])
            self.check(panel.wait_for_idle(10000), 'Selected source inspection finishes asynchronously')
            self.check(panel.source.toPlainText() == 'print("TOOLVAULT_P14_BENIGN_FIXTURE")\n', 'Exact source is displayed as plain text without executing it')
            self.check(bool(panel.current_details), 'Full closure/action binding is displayed')
            panel.inspector.setCurrentIndex(1)
            self.app.processEvents()
            panel.grab().save(str(self.out / 'offline-native-source.png'))
            panel.inspector.setCurrentIndex(0)
            self.app.processEvents()
            panel.grab().save(str(self.out / 'offline-native-overview.png'))
            self.check(fingerprint(managed) == baseline, 'Browsing/search/source/inspection preserve every library byte and mtime')
            ticks = []
            timer = QtCore.QTimer()
            timer.timeout.connect(lambda: ticks.append(True))
            timer.start(2)
            with producer._locked():
                panel.refresh()
                self.check(panel.wait_for_idle(5000), 'A writer lock returns promptly without waiting on the GUI')
                self.check(panel.snapshot_data['status'] == 'LOCKED' and panel.list.count() == 0, 'LOCKED state admits no stale action cards')
                self.wait(lambda: bool(ticks))
            timer.stop()
            panel.refresh()
            self.check(panel.wait_for_idle(10000) and panel.list.count() == 5, 'Refresh recovers after writer lock is released')
            self.close(panel)
            panel = self.open(ReadOnlyLibrary(managed))
            self.check(panel.list.count() == 5, 'Close/reopen reads the same registered library')
            self.check(fingerprint(managed) == baseline, 'Close/reopen performs no recovery, settings write or library mutation')
            self.close(panel)
            self.check(not any(k == 'maya' or k.startswith('maya.') for k in sys.modules), 'No actual or fake Maya module was imported by this native widget scenario')
            self.check(all(hashlib.sha256((self.fixtures / n).read_bytes()).hexdigest() == digest for n,digest in archives.items()), 'Original fixture ZIPs remain unchanged')
            return {'verdict': 'PASS', 'checks': self.checks, 'fixture_archives': archives,
                    'library_before': baseline, 'library_after': fingerprint(managed),
                    'runtime': 'Actual ordinary-CPython PySide6 widgets; OFFLINE, no Maya process',
                    'bridge_library_mutations': 0, 'source_execution': 'NOT_RUN'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixtures', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    def source_hashes():
        files = [p for p in (ROOT/'toolvault/bridge_p14').rglob('*')
                 if p.is_file() and '__pycache__' not in p.parts]
        files.append(ROOT/'toolvault/managed_p13/library.py')
        return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    before = source_hashes()
    started = time.monotonic()
    scenario = Scenario(args.fixtures.resolve(), args.out.resolve())
    report = {'verdict': 'FAIL', 'checks': scenario.checks}
    try:
        report = scenario.run()
    except Exception as error:
        report['error'] = repr(error)
        raise
    finally:
        for panel in list(scenario.widgets):
            try: scenario.close(panel)
            except Exception: pass
        report['seconds'] = round(time.monotonic()-started,3)
        report['check_count'] = len(scenario.checks)
        report.update({'source_hashes_before':before,'source_hashes_after':source_hashes(),
                       'sources_unchanged':before==source_hashes()})
        (args.out/'native-e2e.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    if before != source_hashes(): raise RuntimeError('Source changed during QA; stable rerun required')


if __name__ == '__main__': main()
