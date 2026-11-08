"""Exercise the real Qt/WebChannel/native-preview ZIP cycle using inert fixtures.

No payload is imported/executed. Only native file/confirmation answers are scripted;
the actual dialog, core installer, WebChannel and rendered HUD remain in the loop.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from PySide6 import QtCore, QtGui, QtWidgets
from toolvault.managed_p13.library import ManagedLibrary
from toolvault.managed_p13.desktop import DesktopWindow, ZipPreviewDialog


class Scenario:
    def __init__(self, fixtures, out):
        self.fixtures, self.out = fixtures, out
        self.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(['ToolVault P1.3 QA'])
        self.app.setQuitOnLastWindowClosed(False)
        # The offscreen Windows platform does not enumerate installed fonts.
        # Read existing system fonts for QA only; no font file is redistributed.
        for font in ('segoeui.ttf', 'segoeuib.ttf', 'consola.ttf'):
            path = Path(os.environ.get('SystemRoot', 'C:/Windows')) / 'Fonts' / font
            if path.is_file():
                QtGui.QFontDatabase.addApplicationFont(str(path))
        self.app.setFont(QtGui.QFont('Segoe UI', 10))
        self.rows, self.window = [], None
        self.temp = tempfile.TemporaryDirectory(prefix='ToolVaultP13-e2e-')
        self.managed = Path(self.temp.name) / 'managed'
        self.hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in fixtures.glob('*.zip')}
        self.dialog_state = None

    def check(self, condition, name):
        if not condition:
            raise AssertionError(name)
        self.rows.append({'check': name, 'status': 'PASS'})
        print('PASS:', name, flush=True)

    def wait(self, predicate, timeout=20):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            self.app.processEvents()
            if predicate():
                return
            time.sleep(.01)
        raise TimeoutError('Desktop scenario timed out')

    def js(self, code):
        result = []
        self.window.page.runJavaScript(code, lambda value: result.append(value))
        self.wait(lambda: bool(result))
        return result[0]

    def settle(self):
        end = time.monotonic() + .35
        self.wait(lambda: time.monotonic() >= end)

    def start(self, initialize=False):
        self.window = DesktopWindow(ManagedLibrary(self.managed, create=initialize))
        loaded = []
        loading = []
        self.window.view.loadFinished.connect(lambda ok: loaded.append(ok))
        self.window.page.loadingChanged.connect(lambda info: loading.append({'status': str(info.status()), 'error': info.errorString(), 'code': info.errorCode()}))
        self.window.open()
        self.wait(lambda: bool(loaded))
        self.check(loaded[-1], 'Actual desktop page loads its fixed local assets: ' + json.dumps({'loading': loading, 'denied': self.window.guard.denied}))
        self.wait(lambda: self.js("!!document.getElementById('import-zip')"))
        self.wait(lambda: self.js("!document.getElementById('import-zip').disabled"))
        self.check(self.window.profile.isOffTheRecord(), 'Qt browser profile is off the record')

    def stop(self):
        if not self.window:
            return
        port = int(self.window.origin.rsplit(':', 1)[1])
        self.window.close()
        self.app.processEvents()
        self.check(not self.window.server_thread.is_alive(), 'Owned HTTP thread stopped on desktop close')
        with socket.socket() as client:
            client.settimeout(.3)
            self.check(client.connect_ex(('127.0.0.1', port)) != 0, 'Owned static port is closed')
        self.window.deleteLater()
        self.app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
        self.app.processEvents()
        self.window = None

    def import_zip(self, archive, paths, title='Fixture Pivot', category='Model', update_id=None, capture=False):
        self.dialog_state = {'done': False, 'error': None}
        def answer_preview():
            dialog = self.app.activeModalWidget()
            if not isinstance(dialog, ZipPreviewDialog):
                return
            try:
                available = {dialog.entries.item(i).data(QtCore.Qt.ItemDataRole.UserRole)
                             for i in range(dialog.entries.count())}
                self.check(set(paths).issubset(available), 'Native preview exposes exact requested PY/MEL candidates')
                self.check(all(dialog.entries.item(i).checkState() == QtCore.Qt.CheckState.Unchecked
                               for i in range(dialog.entries.count())), 'Entrypoints require explicit choice')
                for i in range(dialog.entries.count()):
                    item = dialog.entries.item(i)
                    if item.data(QtCore.Qt.ItemDataRole.UserRole) in paths:
                        item.setCheckState(QtCore.Qt.CheckState.Checked)
                dialog.title.setText(title)
                dialog.category.setCurrentText(category)
                if capture:
                    name = 'native-update-compare.png' if update_id else 'native-package-preview.png'
                    dialog.grab().save(str(self.out / name))
                self.dialog_state['done'] = True
                dialog.install_button.click()
            except Exception as error:
                self.dialog_state['error'] = repr(error)
                self.dialog_state['done'] = True
                dialog.reject()
        timer = QtCore.QTimer()
        timer.timeout.connect(answer_preview)
        timer.start(25)
        try:
            with patch.object(QtWidgets.QFileDialog, 'getOpenFileName', return_value=(str(self.fixtures / archive), 'ZIP')):
                if update_id:
                    response = json.loads(self.window.bridge.chooseUpdate(update_id))
                else:
                    self.js("document.getElementById('import-zip').click(); true")
                    self.wait(lambda: self.dialog_state['done'])
                    response = {'ok': self.dialog_state['error'] is None}
                self.check(response['ok'] and not self.dialog_state['error'], 'Native ZIP confirmation completes without executing contents')
                self.wait(lambda: self.js("!document.getElementById('import-zip').disabled"))
                self.settle()
        finally:
            timer.stop()

    def bridge(self, method, *args):
        reply = json.loads(getattr(self.window.bridge, method)(*args))
        self.check(reply['ok'], 'Native bridge ' + method)
        self.app.processEvents()
        return reply.get('value')

    def run(self):
        confirmations = QtCore.QTimer()
        def confirm_native():
            dialog = self.app.activeModalWidget()
            if isinstance(dialog, QtWidgets.QMessageBox):
                button = dialog.button(QtWidgets.QMessageBox.StandardButton.Yes)
                if button:
                    self.check(dialog.textFormat() == QtCore.Qt.TextFormat.PlainText, 'Native confirmation treats owner metadata as plain text')
                    button.click()
        confirmations.timeout.connect(confirm_native)
        confirmations.start(30)
        try:
            self.start(True)
            self.import_zip('CenterPivot_fixture_v1.zip', ['center_pivot.py'], capture=True)
            self.wait(lambda: len(self.window.bridge.library.list_packages()) == 1)
            package = self.window.bridge.library.list_packages()[0]
            identity = package['package_id']
            self.check(package['category'] == 'Model', 'Initial category is saved')
            self.bridge('addCategory', 'Utilities')
            self.bridge('editPackage', identity, json.dumps({'title': 'My Fixture Pivot', 'category': 'Utilities',
                        'description': 'Owner text <img src=x onerror=alert(1)>', 'tags': ['synthetic', 'qa']}))
            self.wait(lambda: self.js("!!document.querySelector('.favorite-button')"))
            self.js("document.querySelector('.favorite-button').click(); true")
            self.wait(lambda: self.window.bridge.library.get_package(identity)['favorite'])
            self.js("document.getElementById('search').value='Fixture'; document.getElementById('search').dispatchEvent(new Event('input',{bubbles:true})); true")
            self.wait(lambda: self.window.bridge.library.get_settings().get('query') == 'Fixture')
            icon = self.managed.parent / 'custom-icon.png'
            import importlib.util
            spec = importlib.util.spec_from_file_location('p13_fixture_builder', ROOT / 'tools/qa/p13_fixtures.py')
            fixture_builder = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(fixture_builder)
            icon.write_bytes(fixture_builder.png())
            with patch.object(QtWidgets.QFileDialog, 'getOpenFileName', return_value=(str(icon), 'PNG')):
                self.bridge('chooseIcon', identity)
            icon_before = self.window.bridge.library.icon_bytes(identity)
            self.check(bool(icon_before), 'Native icon chooser stores a verified image in the library')
            self.app.processEvents()
            self.wait(lambda: self.js("document.getElementById('inspector-title').textContent==='My Fixture Pivot'"))
            self.wait(lambda: self.js("!!document.querySelector('img.custom-icon')"))
            self.settle()
            self.check(self.js("document.querySelector('.card-title').textContent==='My Fixture Pivot'"), 'Visible card shows saved title and custom icon')
            bounds = self.js("""(()=>{const i=document.querySelector('.tool-card .custom-icon').getBoundingClientRect(),d=document.querySelector('.tool-card .card-id').getBoundingClientRect(),p=document.querySelector('.inspector-preview').getBoundingClientRect(),a=document.querySelector('.inspector-art img').getBoundingClientRect();return JSON.stringify({card: i.bottom<=d.top||i.top>=d.bottom||i.right<=d.left||i.left>=d.right,inspector:a.top>=p.top&&a.bottom<=p.bottom&&a.left>=p.left&&a.right<=p.right});})()""")
            self.check(all(json.loads(bounds).values()), 'Opaque custom icons stay inside preview and do not cover package identity')
            self.window.grab().save(str(self.out / 'managed-library-desktop.png'))
            first_version = self.window.bridge.library.get_package(identity)['current_version']
            self.stop()
            reader = "from pathlib import Path; import sys,json,hashlib; sys.path.insert(0,sys.argv[1]); from toolvault.managed_p13.library import ManagedLibrary; lib=ManagedLibrary(Path(sys.argv[2])); p=lib.list_packages()[0]; print(json.dumps({'title':p['title'],'favorite':p['favorite'],'category':p['category'],'query':lib.get_settings()['query'],'icon':hashlib.sha256(lib.icon_bytes(p['package_id'])).hexdigest()}))"
            child = json.loads(subprocess.check_output([sys.executable, '-I', '-B', '-c', reader, str(ROOT), str(self.managed)], text=True, timeout=20))
            self.check(child == {'title': 'My Fixture Pivot', 'favorite': True, 'category': 'Utilities', 'query': 'Fixture', 'icon': hashlib.sha256(icon_before).hexdigest()}, 'A fresh ordinary Python process reloads the persisted library and preferences')
            self.start()
            saved = self.window.bridge.library.get_package(identity)
            self.check(saved['title'] == 'My Fixture Pivot' and saved['category'] == 'Utilities' and saved['favorite'], 'Title/custom category/favorite survive real desktop restart')
            self.check(self.window.bridge.library.get_settings()['query'] == 'Fixture', 'Search setting survives desktop restart')
            self.check(self.window.bridge.library.icon_bytes(identity) == icon_before, 'Custom icon survives desktop restart')
            self.wait(lambda: self.js("document.getElementById('inspector-title').textContent==='My Fixture Pivot' && document.getElementById('search').value==='Fixture' && document.querySelector('.favorite-button').getAttribute('aria-pressed')==='true'"))
            self.check(True, 'Rendered HUD restores title, search and favorite after reopening')
            self.import_zip('CenterPivot_fixture_v1.zip', ['center_pivot.py'])
            self.check(len(self.window.bridge.library.list_packages()) == 1, 'Second identical ZIP does not create a second card')
            self.import_zip('CenterPivot_fixture_v2.zip', ['center_pivot.py'], update_id=identity, capture=True)
            updated = self.window.bridge.library.get_package(identity)
            self.check(updated['current_version'] != first_version and len(updated['versions']) == 2, 'Explicit update records distinct content versions')
            self.check(updated['title'] == saved['title'] and updated['category'] == 'Utilities' and updated['favorite'], 'Owner metadata survives update')
            self.check(self.window.bridge.library.icon_bytes(identity) == icon_before, 'Owner icon survives update')
            self.js("document.getElementById('tab-versions').click(); true")
            self.settle()
            self.window.grab().save(str(self.out / 'managed-version-history.png'))
            self.bridge('rollback', identity, first_version)
            self.check(self.window.bridge.library.get_package(identity)['current_version'] == first_version, 'Rollback restores original version')
            self.bridge('setEnabled', identity, False)
            self.check(not self.window.bridge.library.get_package(identity)['enabled'], 'Disable persists')
            self.bridge('setEnabled', identity, True)
            self.import_zip('MyUVTools_fixture.zip', ['uv_inspect.py', 'uv_layout.mel'], title='Two fixture UV actions', category='UV')
            self.check(len(self.window.bridge.library.list_packages()) == 2, 'Multi-action Python/MEL ZIP becomes one durable package')
            multi = next(p for p in self.window.bridge.library.list_packages() if p['package_id'] != identity)
            current = next(v for v in multi['versions'] if v['version_id'] == multi['current_version'])
            self.check(len(current['entrypoints']) == 2, 'Explicit package actions exclude support modules')
            self.bridge('uninstall', identity)
            self.check(self.window.bridge.library.get_package(identity)['removed'], 'Uninstall removes package from active library while retaining history')
            self.check(not any(name == 'maya' or name.startswith('maya.') for name in sys.modules), 'No Maya module was imported')
            self.check(all(hashlib.sha256((self.fixtures / name).read_bytes()).hexdigest() == digest for name, digest in self.hashes.items()), 'Original fixture ZIP bytes are unchanged')
            self.check(not self.window.guard.denied, 'Normal UI made no forbidden resource request')
            self.settle()
            self.window.grab().save(str(self.out / 'managed-library-final.png'))
            return {'verdict': 'PASS', 'checks': self.rows}
        finally:
            confirmations.stop()
            self.stop()
            self.temp.cleanup()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixtures', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    product = ROOT / 'toolvault/managed_p13'
    def hashes():
        return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in product.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
    before = hashes()
    started = time.monotonic()
    scenario = Scenario(args.fixtures.resolve(), args.out.resolve())
    report = {'verdict': 'FAIL', 'checks': scenario.rows}
    try:
        report = scenario.run()
    except Exception as error:
        report['error'] = repr(error)
        raise
    finally:
        report.update({'schema': 'toolvault-p13-desktop-e2e/1', 'seconds': round(time.monotonic()-started,3),
                       'check_count': len(scenario.rows), 'runtime': 'Actual PySide6 QtWebEngine and native widgets; no Maya',
                       'qa_rendering': 'Windows offscreen, installed system fonts, software rendering; no sandbox/web-security disable',
                       'source_hashes_before': before, 'source_hashes_after': hashes(),
                       'source_hashes_unchanged': before == hashes(), 'fixtures_unchanged': scenario.hashes})
        (args.out / 'desktop-e2e.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    if before != hashes():
        raise RuntimeError('Product changed during QA; repeat on stable sources')


if __name__ == '__main__':
    main()
