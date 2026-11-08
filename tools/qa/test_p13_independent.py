"""Independent offline adversarial QA. Never import or execute ZIP payloads.

Run with ordinary CPython, not Maya/mayapy. Every write is in a fresh isolated
TemporaryDirectory. No user archive, Maya profile, plugin or donor code is used.
"""
from __future__ import annotations

import hashlib
import io
import json
import argparse
import multiprocessing
import os
from pathlib import Path
import struct
import sys
import tempfile
import time
import unittest
from unittest import mock
import warnings
import zipfile

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from toolvault.managed_p13.library import LibraryError, ManagedLibrary
from toolvault.managed_p13 import library as core_module


INERT = b'"""Independent synthetic fixture: NEVER EXECUTE."""\nraise RuntimeError("P13_REVIEW_FIXTURE_NOT_EXECUTABLE")\n'


def zip_bytes(members, compression=zipfile.ZIP_STORED):
    output = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', UserWarning)
        with zipfile.ZipFile(output, 'w', compression=compression) as archive:
            for name, content in members:
                if isinstance(name, str):
                    # Windows ZipInfo normalizes backslashes at construction.
                    # Restore the exact hostile bytes we intend to test.
                    info = zipfile.ZipInfo(name)
                    info.filename = name
                    info.orig_filename = name
                    info.compress_type = compression
                    name = info
                archive.writestr(name, content)
    return output.getvalue()


def patch_name(data, old, new):
    assert len(old) == len(new)
    assert data.count(old) == 2
    return data.replace(old, new)


def hold_os_lock(path, ready, release):
    """Independent child touches only the fixed scratch writer-lock file."""
    with open(path, 'r+b') as stream:
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        ready.set()
        release.wait(10)


class IndependentZIPTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='toolvault-p13-independent-')
        self.base = Path(self.temp.name)
        self.source = self.base / 'sources'
        self.source.mkdir()
        self.root = self.base / 'managed'
        self.library = ManagedLibrary(self.root, create=True)
        self.sentinel = self.base / 'outside-canary.txt'
        self.sentinel.write_bytes(b'UNCHANGED')

    def tearDown(self):
        self.assertEqual(self.sentinel.read_bytes(), b'UNCHANGED')
        self.temp.cleanup()

    def archive(self, content, name='input.zip'):
        path = self.source / name
        path.write_bytes(content)
        return path

    def reject(self, content):
        path = self.archive(content)
        before = path.read_bytes()
        with self.assertRaises(LibraryError):
            self.library.inspect_zip(path)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.library.list_packages(), [])

    def denied_or_hold(self, content):
        path = self.archive(content)
        try:
            preview = self.library.inspect_zip(path)
        except LibraryError:
            return
        self.assertTrue(preview['blocked'])
        with self.assertRaises(LibraryError):
            self.library.install(preview['token'], 'Blocked', 'System', ['tool.py'], confirmed=True)

    def test_windows_hostile_names(self):
        names = [
            '../outside-canary.txt', '/absolute.py', 'C:/drive.py',
            'C:relative.py', '//server/share.py', '\\\\server\\share.py',
            'a\\..\\escape.py', 'folder\\tool.py', 'tool.py:stream',
            'CON.py', 'aux.py', 'NUL', 'COM1.txt', 'lpt9.py',
            'CONIN$.py', 'CONOUT$.py', 'COM\u00b9.py', 'LPT\u00b2.py',
            'con .py',
            'trailing .py ', 'folder./tool.py', 'folder /tool.py',
            './tool.py', 'a//tool.py', 'a/../tool.py', 'a/./tool.py',
            'bad\x01.py', 'bad?.py', 'bad*.py', 'bad|.py',
            'bad<.py', 'bad>.py', 'bad".py',
        ]
        for name in names:
            with self.subTest(name=repr(name)):
                self.reject(zip_bytes([(name, INERT)]))

    def test_nul_original_filename_not_truncated_silently(self):
        data = zip_bytes([('nullXtail.py', INERT)])
        self.reject(patch_name(data, b'nullXtail.py', b'null\0tail.py'))

    def test_duplicate_case_and_file_directory_collisions(self):
        cases = [
            [('a.py', INERT), ('a.py', INERT)],
            [('A.py', INERT), ('a.py', INERT)],
            [('Folder/a.py', INERT), ('folder/b.py', INERT)],
            [('folder.py', INERT), ('folder.py/tool.py', INERT)],
            [('folder.py/tool.py', INERT), ('folder.py', INERT)],
            [('folder/', b''), ('folder', INERT)],
        ]
        for members in cases:
            with self.subTest(names=[x[0] for x in members]):
                self.reject(zip_bytes(members))

    def test_archive_link_and_device_metadata(self):
        for mode in (0o120777, 0o020666, 0o060666, 0o010666):
            info = zipfile.ZipInfo('tool.py')
            info.create_system = 3
            info.external_attr = mode << 16
            with self.subTest(mode=oct(mode)):
                self.reject(zip_bytes([(info, INERT)]))
        info = zipfile.ZipInfo('tool.py')
        info.create_system = 0
        info.external_attr = 0x400  # FILE_ATTRIBUTE_REPARSE_POINT
        self.reject(zip_bytes([(info, INERT)]))

    def test_nested_native_hooks_and_unsupported_content(self):
        for name in ('inner.zip', 'inner.7z', 'tool.mll', 'tool.pyd',
                     'setup.exe', 'install.bat', 'install.ps1', 'userSetup.py'):
            with self.subTest(name=name):
                self.denied_or_hold(zip_bytes([('tool.py', INERT), (name, b'not executed')]))

    def test_bounded_depth_ratio_member_count_and_size(self):
        fixtures = [
            zip_bytes([('/'.join(['a'] * 9) + '/tool.py', INERT)]),
            zip_bytes([('tool.py', b'x' * (4 * 1024 * 1024 + 1))]),
            zip_bytes([(f'tool{i}.py', INERT) for i in range(257)]),
            zip_bytes([('tool.py', b'x' * (1024 * 1024))], zipfile.ZIP_DEFLATED),
        ]
        for i, data in enumerate(fixtures):
            with self.subTest(boundary=i):
                self.reject(data)

    def test_malformed_crc_and_encrypted_flags(self):
        data = zip_bytes([('tool.py', INERT)])
        corrupt = data.replace(INERT, b'!' + INERT[1:])
        self.reject(corrupt)
        encrypted = bytearray(data)
        struct.pack_into('<H', encrypted, 6, struct.unpack_from('<H', encrypted, 6)[0] | 1)
        central = encrypted.index(b'PK\x01\x02')
        struct.pack_into('<H', encrypted, central + 8, struct.unpack_from('<H', encrypted, central + 8)[0] | 1)
        self.reject(bytes(encrypted))
        self.reject(b'PK\x03\x04incomplete')

    def test_corrupt_deflate_normalizes_error(self):
        data = bytearray(zip_bytes([('tool.py', INERT)], zipfile.ZIP_DEFLATED))
        payload = 30 + struct.unpack_from('<H', data, 26)[0] + struct.unpack_from('<H', data, 28)[0]
        data[payload:payload + 3] = b'\xff\xff\xff'
        self.reject(bytes(data))

    def test_local_header_mismatch_unknown_extra_and_compression(self):
        data = zip_bytes([('tool.py', INERT)])
        mismatch = bytearray(data)
        local_name = 30 + struct.unpack_from('<H', mismatch, 28)[0]
        mismatch[local_name:local_name + 7] = b'evil.py'
        self.reject(bytes(mismatch))
        unknown = zipfile.ZipInfo('tool.py')
        unknown.extra = struct.pack('<HH4s', 0xBEEF, 4, b'test')
        self.reject(zip_bytes([(unknown, INERT)]))
        unsupported = bytearray(data)
        struct.pack_into('<H', unsupported, 8, 99)
        central = unsupported.index(b'PK\x01\x02')
        struct.pack_into('<H', unsupported, central + 10, 99)
        self.reject(bytes(unsupported))

    def test_module_distribution_is_hold_not_installed(self):
        path = self.archive(zip_bytes([('module.mod', b'+ Example 1 ./\n'), ('tool.py', INERT)]))
        preview = self.library.inspect_zip(path)
        self.assertTrue(preview['blocked'])
        with self.assertRaises(LibraryError):
            self.library.install(preview['token'], 'Module', 'System', ['tool.py'], confirmed=True)
        self.assertEqual(self.library.list_packages(), [])

    def test_install_needs_confirmation_and_exact_preview_source(self):
        path = self.archive(zip_bytes([('tool.py', INERT)]))
        preview = self.library.inspect_zip(path)
        with self.assertRaises(LibraryError):
            self.library.install(preview['token'], 'Test', 'Model', ['tool.py'])
        path.write_bytes(zip_bytes([('tool.py', INERT + b'# substituted\n')]))
        try:
            installed = self.library.install(preview['token'], 'Test', 'Model', ['tool.py'], confirmed=True)
        except LibraryError:
            self.assertEqual(self.library.list_packages(), [])
        else:
            current = next(v for v in installed['versions'] if v['version_id'] == installed['current_version'])
            self.assertEqual(next(f['sha256'] for f in current['files'] if f['path'] == 'tool.py'), hashlib.sha256(INERT).hexdigest())

    def test_persistent_owner_metadata_dedupe_and_original_integrity(self):
        path = self.archive(zip_bytes([('tool.py', INERT), ('README.md', b'Synthetic modeling fixture only.')]))
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        preview = self.library.inspect_zip(path)
        installed = self.library.install(preview['token'], 'Original', 'Model', ['tool.py'], confirmed=True)
        package_id = installed['package_id']
        self.library.edit(package_id, {'title': 'Owner title', 'description': 'Owner description', 'category': 'System', 'favorite': True, 'tags': ['owner']})
        restarted = ManagedLibrary(self.root)
        saved = restarted.get_package(package_id)
        self.assertIn('Owner title', json.dumps(saved))
        self.assertIn('Owner description', json.dumps(saved))
        self.assertIn('System', json.dumps(saved))
        repeated = restarted.inspect_zip(path)
        restarted.install(repeated['token'], 'Duplicate', 'UV', ['tool.py'], confirmed=True)
        self.assertEqual(len(restarted.list_packages()), 1)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

    def install_fixture(self, content=INERT, update=None):
        path = self.archive(zip_bytes([('tool.py', content)]))
        preview = self.library.inspect_zip(path)
        return self.library.install(preview['token'], 'Initial', 'Model', ['tool.py'], update_package_id=update, confirmed=True)

    def test_version_rollback_disable_remove_and_denied_trust(self):
        first = self.install_fixture()
        pid, v1 = first['package_id'], first['current_version']
        self.library.edit(pid, {'title': 'Owner retained', 'favorite': True, 'category': 'My category'})
        second = self.install_fixture(INERT + b'# version 2\n', update=pid)
        self.assertEqual(second['package_id'], pid)
        self.assertEqual(len(second['versions']), 2)
        self.assertNotEqual(second['current_version'], v1)
        self.assertEqual(second['title'], 'Owner retained')
        self.assertEqual(second['category'], 'My category')
        self.assertTrue(second['favorite'])
        rolled = self.library.rollback(pid, v1)
        self.assertEqual(rolled['current_version'], v1)
        self.assertFalse(self.library.set_enabled(pid, False)['enabled'])
        removed = self.library.uninstall(pid)
        self.assertEqual(self.library.list_packages(), [])
        self.assertEqual(removed['execution_policy'], 'DENY')
        self.assertEqual(removed['approval'], 'NOT_GRANTED')
        self.assertIsNone(removed['current_version'])
        restored_history = ManagedLibrary(self.root).get_package(pid)
        self.assertEqual(len(restored_history['versions']), 2)
        self.assertEqual(restored_history['title'], 'Owner retained')

    def test_same_content_reimport_after_remove_preserves_owner_identity(self):
        first = self.install_fixture()
        pid = first['package_id']
        self.library.edit(pid, {'title': 'Retained after remove', 'favorite': True, 'category': 'Owner custom'})
        self.library.uninstall(pid)
        restored = self.install_fixture()
        self.assertEqual(restored['package_id'], pid)
        self.assertEqual(restored['title'], 'Retained after remove')
        self.assertEqual(restored['category'], 'Owner custom')
        self.assertTrue(restored['favorite'])
        self.assertEqual(restored['approval'], 'NOT_GRANTED')

    def test_registered_version_source_view_has_no_arbitrary_path(self):
        installed = self.install_fixture()
        pid, version = installed['package_id'], installed['current_version']
        self.assertEqual(self.library.version_text(pid, version, 'tool.py'), INERT.decode())
        for path in ('../outside-canary.txt', str(self.sentinel), 'missing.py'):
            with self.subTest(path=path):
                with self.assertRaises(LibraryError):
                    self.library.version_text(pid, version, path)
        with self.assertRaises(LibraryError):
            self.library.version_text(pid, '0' * 64, 'tool.py')

    def test_reserved_all_category_rejected_in_every_mutation_path(self):
        installed = self.install_fixture()
        before = (self.root / 'state.json').read_bytes()
        path = self.archive(zip_bytes([('tool.py', INERT + b'# unique\n')]))
        preview = self.library.inspect_zip(path)
        for name in ('all', 'All', 'ALL'):
            with self.subTest(name=name):
                with self.assertRaises(LibraryError):
                    self.library.add_category(name)
                with self.assertRaises(LibraryError):
                    self.library.edit(installed['package_id'], {'category': name})
                with self.assertRaises(LibraryError):
                    self.library.install(preview['token'], 'Unique', name, ['tool.py'], confirmed=True)
        self.assertEqual((self.root / 'state.json').read_bytes(), before)

    def test_static_analysis_budgets_preserve_literal_source(self):
        samples = [b'#' + b'x' * (130 * 1024) + b'\n' + INERT,
                   b'values = [' + b'1,' * 7000 + b']\n']
        for source in samples:
            with self.subTest(size=len(source)):
                path = self.archive(zip_bytes([('tool.py', source)]))
                preview = self.library.inspect_zip(path)
                self.assertTrue(any('budget' in warning.lower() for warning in preview['warnings']))
                self.assertEqual(next(f['sha256'] for f in preview['files'] if f['path'] == 'tool.py'), hashlib.sha256(source).hexdigest())

    def test_actual_hardlinked_source_and_payload_are_refused(self):
        original = self.archive(zip_bytes([('tool.py', INERT)]))
        linked = self.source / 'linked.zip'
        os.link(original, linked)
        try:
            with self.assertRaises(LibraryError):
                self.library.inspect_zip(linked)
        finally:
            linked.unlink()
        installed = self.install_fixture()
        payload = self.root / 'objects' / installed['current_version'] / 'payload' / 'tool.py'
        alias = self.base / 'payload-alias.py'
        os.link(payload, alias)
        try:
            with self.assertRaises(LibraryError):
                self.library.get_package(installed['package_id'])
        finally:
            alias.unlink()

    def test_failure_before_state_commit_preserves_visible_state_and_restart(self):
        state_before = (self.root / 'state.json').read_bytes()
        path = self.archive(zip_bytes([('tool.py', INERT)]))
        preview = self.library.inspect_zip(path)
        with mock.patch.object(self.library, '_commit_state', side_effect=OSError('injected precommit failure')):
            with self.assertRaises(OSError):
                self.library.install(preview['token'], 'Will not commit', 'Model', ['tool.py'], confirmed=True)
        self.assertEqual((self.root / 'state.json').read_bytes(), state_before)
        self.assertEqual(ManagedLibrary(self.root).list_packages(), [])

    def test_postcommit_receipt_failure_does_not_report_install_failed(self):
        path = self.archive(zip_bytes([('tool.py', INERT)]))
        preview = self.library.inspect_zip(path)
        with mock.patch.object(self.library, '_finish_stage', side_effect=OSError('injected postcommit receipt move failure')):
            installed = self.library.install(preview['token'], 'Committed', 'Model', ['tool.py'], confirmed=True)
        self.assertEqual(ManagedLibrary(self.root).get_package(installed['package_id'])['title'], 'Committed')

    def test_serialized_state_limit_refuses_before_commit(self):
        installed = self.install_fixture()
        state_path = self.root / 'state.json'
        before = state_path.read_bytes()
        # Shrink the budget in the test, rather than allocating a 32 MiB state.
        with mock.patch.object(core_module, 'MAX_TOTAL', len(before) + 32):
            with self.assertRaises(LibraryError):
                self.library.edit(installed['package_id'], {'description': 'x' * 2048})
        self.assertEqual(state_path.read_bytes(), before)
        self.assertEqual(ManagedLibrary(self.root).get_package(installed['package_id'])['description'], '')

    def test_staged_payload_write_and_atomic_state_replace_failure(self):
        for fault in ('payload_write', 'state_replace'):
            with self.subTest(fault=fault):
                state_before = (self.root / 'state.json').read_bytes()
                path = self.archive(zip_bytes([('tool.py', INERT)]))
                preview = self.library.inspect_zip(path)
                original_write = self.library._write_new
                original_replace = core_module.os.replace

                def fail_write(target, data):
                    if target.name == 'tool.py':
                        raise OSError('injected payload write failure')
                    return original_write(target, data)

                def fail_replace(source, destination):
                    if Path(destination) == self.root / 'state.json':
                        raise OSError('injected atomic state replace failure')
                    return original_replace(source, destination)

                patch = mock.patch.object(self.library, '_write_new', side_effect=fail_write) if fault == 'payload_write' else mock.patch.object(core_module.os, 'replace', side_effect=fail_replace)
                with patch:
                    with self.assertRaises(OSError):
                        self.library.install(preview['token'], 'Uncommitted', 'Model', ['tool.py'], confirmed=True)
                self.assertEqual((self.root / 'state.json').read_bytes(), state_before)
                self.assertEqual(ManagedLibrary(self.root).list_packages(), [])
                self.assertEqual(list((self.root / 'staging').iterdir()), [])

    def test_lock_contention_is_fail_closed_and_releases(self):
        with self.library._locked():
            with self.assertRaises(LibraryError):
                self.library.add_category('Must not commit')
        self.assertNotIn('Must not commit', self.library.list_categories())
        self.assertIn('After release', self.library.add_category('After release'))

    def test_cross_process_writer_lock_and_owned_child_completion(self):
        context = multiprocessing.get_context('spawn')
        ready, release = context.Event(), context.Event()
        child = context.Process(target=hold_os_lock, args=(str(self.root / '.write.lock'), ready, release))
        child.start()
        try:
            self.assertTrue(ready.wait(5), 'Writer lock child did not become ready')
            with self.assertRaises(LibraryError):
                self.library.add_category('Must not commit')
        finally:
            release.set()
            child.join(5)
            if child.is_alive():
                child.terminate()
                child.join(5)
        self.assertFalse(child.is_alive())
        self.assertEqual(child.exitcode, 0)
        self.assertIn('Released process lock', self.library.add_category('Released process lock'))

    def test_root_marker_clone_cannot_authorize_another_directory(self):
        other = self.base / 'other-root'
        other.mkdir()
        (other / '.toolvault-managed.json').write_bytes((self.root / '.toolvault-managed.json').read_bytes())
        with self.assertRaises(LibraryError):
            ManagedLibrary(other)
        self.assertEqual([p.name for p in other.iterdir()], ['.toolvault-managed.json'])

    def test_package_source_and_metadata_cannot_grant_execution(self):
        installed = self.install_fixture()
        pid = installed['package_id']
        state_before = (self.root / 'state.json').read_bytes()
        for metadata in ({'approval': 'APPROVED'}, {'execution_policy': 'ALLOW'}, {'path': str(self.sentinel)}, {'icon': '../outside.png'}):
            with self.subTest(metadata=metadata):
                with self.assertRaises(LibraryError):
                    self.library.edit(pid, metadata)
                self.assertEqual((self.root / 'state.json').read_bytes(), state_before)
        state = json.loads(state_before)
        state['packages'][pid]['approval'] = 'APPROVED'
        (self.root / 'state.json').write_text(json.dumps(state), encoding='utf-8')
        with self.assertRaises(LibraryError):
            ManagedLibrary(self.root)

    def test_payload_corruption_refuses_metadata_mutation(self):
        installed = self.install_fixture()
        state_before = (self.root / 'state.json').read_bytes()
        payload = self.root / 'objects' / installed['current_version'] / 'payload' / 'tool.py'
        payload.write_bytes(INERT + b'# tampered\n')
        with self.assertRaises(LibraryError):
            self.library.edit(installed['package_id'], {'title': 'Must not commit'})
        self.assertEqual((self.root / 'state.json').read_bytes(), state_before)

    def test_category_edit_at_capacity_does_not_commit_unreadable_state(self):
        installed = self.install_fixture()
        state_path = self.root / 'state.json'
        state = json.loads(state_path.read_bytes())
        state['categories'] += [f'Capacity {i}' for i in range(128 - len(state['categories']))]
        state_path.write_text(json.dumps(state), encoding='utf-8')
        before = state_path.read_bytes()
        with self.assertRaises(LibraryError):
            self.library.edit(installed['package_id'], {'category': 'One over capacity'})
        self.assertEqual(state_path.read_bytes(), before)
        self.assertEqual(len(ManagedLibrary(self.root).list_categories()), 128)


class ReceiptResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.records = []
        self.passing_subtests = 0

    def addSuccess(self, test):
        super().addSuccess(test)
        self.records.append({'test': test.id().split('.')[-1], 'status': 'PASS'})

    def addFailure(self, test, error):
        super().addFailure(test, error)
        self.records.append({'test': test.id().split('.')[-1], 'status': 'FAIL', 'exception': error[0].__name__})

    def addError(self, test, error):
        super().addError(test, error)
        self.records.append({'test': test.id().split('.')[-1], 'status': 'ERROR', 'exception': error[0].__name__})

    def addSubTest(self, test, subtest, error):
        super().addSubTest(test, subtest, error)
        if error is None:
            self.passing_subtests += 1
        else:
            self.records.append({'test': test.id().split('.')[-1], 'status': 'SUBTEST_FAIL', 'exception': error[0].__name__})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--json', type=Path)
    options, remaining = parser.parse_known_args()
    source = Path(core_module.__file__)
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    started = time.monotonic()
    program = unittest.main(argv=[sys.argv[0], *remaining], verbosity=2,
        testRunner=unittest.TextTestRunner(verbosity=2, resultclass=ReceiptResult), exit=False)
    result = program.result
    if options.json:
        options.json.parent.mkdir(parents=True, exist_ok=True)
        options.json.write_text(json.dumps({'scope': 'INDEPENDENT_OFFLINE_SYNTHETIC_ONLY_NO_MAYA_NO_PAYLOAD_EXECUTION',
            'tests_run': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
            'passing_subtests': result.passing_subtests, 'duration_seconds': round(time.monotonic() - started, 3),
            'python': sys.version.split()[0], 'core_working_sha256_before': before,
            'core_working_sha256_after': hashlib.sha256(source.read_bytes()).hexdigest(),
            'harness_working_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'checks': result.records}, indent=2) + '\n', encoding='utf-8')
    sys.exit(not result.wasSuccessful())
