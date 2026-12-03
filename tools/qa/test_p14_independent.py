"""Independent P1.4 tests: synthetic managed bytes only; no Maya or payload exec.

Ordinary CPython prepares an isolated P1.3 fixture. The bridge must only read it.
Exact content/mtime receipts exclude access time, which readers may change.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import argparse
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
import uuid
from zipfile import ZipFile, ZIP_STORED

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from toolvault.managed_p13.library import ManagedLibrary

INERT = b'print("P14_INDEPENDENT_LITERAL_ONLY_NEVER_EXECUTE")\n'
SIDECAR = json.dumps({'name':'Independent literal fixture','category':'System',
    'description':'Read source only. No offline payload execution.',
    'dependencies':[],'maya_min':'2026.3','maya_max':'2026.3'}, sort_keys=True).encode()


def archive_bytes(members):
    buffer = io.BytesIO()
    with ZipFile(buffer, 'w', compression=ZIP_STORED) as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def tree_identity(root):
    """Bounded test fixture inventory. Do not follow links or inspect user roots."""
    result = {}
    for path in [root, *sorted(root.rglob('*'))]:
        info = path.lstat()
        assert not path.is_symlink()
        result[path.relative_to(root).as_posix()] = {
            'kind': 'directory' if path.is_dir() else 'file',
            'mtime_ns': info.st_mtime_ns,
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None,
        }
    return result


class IndependentBridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='toolvault-p14-independent-')
        self.base = Path(self.temp.name)
        self.root = self.base / 'managed'
        self.writer = ManagedLibrary(self.root, create=True)
        self.source = self.base / 'fixture.zip'
        self.package = self.install({'tool.py': INERT, 'tool.py.toolvault.json': SIDECAR})

    def tearDown(self):
        self.temp.cleanup()

    def install(self, members, update=None):
        self.source.write_bytes(archive_bytes(members))
        preview = self.writer.inspect_zip(self.source)
        return self.writer.install(preview['token'], 'Independent fixture', 'System',
            [item['path'] for item in preview['entrypoints']], update_package_id=update, confirmed=True)

    def reader(self):
        from toolvault.bridge_p14.projection import ReadOnlyLibrary
        return ReadOnlyLibrary(self.root)

    def test_repeated_snapshot_inspection_source_and_icon_are_exactly_readonly(self):
        before = tree_identity(self.root)
        reader = self.reader()
        for _ in range(3):
            snapshot = reader.snapshot()
            self.assertEqual(snapshot['status'], 'AVAILABLE')
            self.assertEqual(len(snapshot['packages']), 1)
            self.assertEqual(len(snapshot['actions']), 1)
            action = snapshot['actions'][0]
            inspected = reader.inspect_action(action['action_id'])
            self.assertIn(INERT.decode().strip(), inspected['source'])
            self.assertEqual(reader.source_text(action['action_id']), INERT.decode())
            self.assertIsNone(reader.icon_bytes(self.package['package_id']))
        self.assertEqual(tree_identity(self.root), before)

    def test_owned_pending_stage_is_not_recovered_or_quarantined(self):
        name = 'stage-' + uuid.uuid4().hex
        stage = self.root / 'staging' / name
        stage.mkdir()
        (stage / '.owner.json').write_text(json.dumps({'library_id':self.writer.library_id,'stage':name}), encoding='utf-8')
        (stage / 'partial.txt').write_bytes(b'PENDING TEST RECEIPT')
        before = tree_identity(self.root)
        result = self.reader().snapshot()
        self.assertEqual(result['status'], 'STALE')
        self.assertIn('RECOVERY', result['reason'].upper())
        self.assertEqual(tree_identity(self.root), before)

    def test_existing_writer_lock_returns_locked_without_any_write(self):
        reader = self.reader()
        before = tree_identity(self.root)
        with self.writer._locked():
            result = reader.snapshot()
            self.assertEqual(result['status'], 'LOCKED')
        self.assertEqual(tree_identity(self.root), before)
        self.assertEqual(reader.snapshot()['status'], 'AVAILABLE')

    def test_missing_root_is_not_created(self):
        from toolvault.bridge_p14.projection import ReadOnlyLibrary
        missing = self.base / 'does-not-exist'
        result = ReadOnlyLibrary(missing).snapshot()
        self.assertEqual(result['status'], 'UNAVAILABLE')
        self.assertFalse(missing.exists())

    def test_corrupt_source_sidecar_and_extra_object_fail_closed_no_cleanup(self):
        version = self.package['current_version']
        payload = self.root / 'objects' / version / 'payload'
        for member in ('tool.py', 'tool.py.toolvault.json', 'unexpected.txt'):
            path = payload / member
            original = path.read_bytes() if path.exists() else None
            path.write_bytes(b'CHANGED BY TEST ONLY')
            before = tree_identity(self.root)
            with self.subTest(member=member):
                result = self.reader().snapshot()
                self.assertEqual(result['status'], 'CORRUPT')
                self.assertEqual(result.get('actions', []), [])
                self.assertEqual(tree_identity(self.root), before)
            if original is None:
                path.unlink()
            else:
                path.write_bytes(original)

    def test_support_file_is_not_a_registered_action_and_corruption_denies_all(self):
        self.package = self.install({'tool.py': INERT, 'tool.py.toolvault.json': SIDECAR,
            'helpers/__init__.py': b'# Literal support, not an action.\n'}, update=self.package['package_id'])
        reader = self.reader()
        snapshot = reader.snapshot()
        self.assertEqual(snapshot['status'], 'AVAILABLE')
        self.assertEqual([a['relative_entrypoint'] for a in snapshot['actions']], ['tool.py'])
        support = self.root / 'objects' / self.package['current_version'] / 'payload/helpers/__init__.py'
        support.write_bytes(b'# changed support bytes\n')
        before = tree_identity(self.root)
        self.assertEqual(reader.snapshot()['status'], 'CORRUPT')
        self.assertEqual(tree_identity(self.root), before)

    def inspect_first(self, reader=None, **kwargs):
        reader = reader or self.reader()
        snapshot = reader.snapshot()
        self.assertEqual(snapshot['status'], 'AVAILABLE')
        self.assertTrue(snapshot['actions'])
        return reader.inspect_action(snapshot['actions'][0]['action_id'], **kwargs)

    def test_binding_keeps_package_version_source_closure_sidecar_and_v1_separate(self):
        before = tree_identity(self.root)
        info = self.inspect_first()
        binding = info['binding']
        required = {'library_id','managed_package_id','version_id','relative_entrypoint',
            'source_sha256','closure_sha256','sidecar_sha256','trust_revision',
            'generation','state_sha256','v1_tool_id','v1_digest'}
        self.assertTrue(required.issubset(binding))
        self.assertEqual(binding['managed_package_id'], self.package['package_id'])
        self.assertEqual(binding['version_id'], self.package['current_version'])
        self.assertEqual(binding['source_sha256'], hashlib.sha256(INERT).hexdigest())
        self.assertEqual(binding['sidecar_sha256'], hashlib.sha256(SIDECAR).hexdigest())
        self.assertNotEqual(info['action_id'], info['v1_tool_id'])
        self.assertNotEqual(binding['managed_package_id'], info['v1_tool_id'])
        self.assertEqual(info['execution_policy'], 'DENY')
        self.assertEqual(info['approval'], 'NOT_GRANTED')
        self.assertIn('REAL_MAYA_HOLD', info['hold_reasons'])
        self.assertEqual(tree_identity(self.root), before)

    def test_same_hash_rollback_changes_binding_via_generation_and_trust_revision(self):
        reader = self.reader()
        first = self.inspect_first(reader)
        self.writer.rollback(self.package['package_id'], self.package['current_version'])
        before = tree_identity(self.root)
        second = self.inspect_first(reader)
        for field in ('version_id','source_sha256','closure_sha256','sidecar_sha256'):
            self.assertEqual(first[field], second[field])
        self.assertNotEqual(first['generation'], second['generation'])
        self.assertNotEqual(first['trust_revision'], second['trust_revision'])
        self.assertNotEqual(first['binding_sha256'], second['binding_sha256'])
        self.assertEqual(tree_identity(self.root), before)

    def test_update_disable_remove_revoke_current_projection_binding(self):
        reader = self.reader()
        first = self.inspect_first(reader)
        self.install({'tool.py':INERT+b'# updated\n','tool.py.toolvault.json':SIDECAR}, update=self.package['package_id'])
        second = self.inspect_first(reader)
        self.assertEqual(first['action_id'], second['action_id'])
        self.assertNotEqual(first['binding_sha256'], second['binding_sha256'])
        self.writer.set_enabled(self.package['package_id'], False)
        disabled = self.inspect_first(reader)
        self.assertIn('HOLD_PACKAGE_DISABLED', disabled['hold_reasons'])
        self.assertEqual(disabled['execution_policy'], 'DENY')
        self.writer.uninstall(self.package['package_id'])
        before = tree_identity(self.root)
        self.assertEqual(reader.snapshot()['status'], 'EMPTY')
        self.assertEqual(reader.inspect_action(first['action_id'])['status'], 'STALE')
        self.assertEqual(tree_identity(self.root), before)

    def test_function_only_and_import_contracts_are_held(self):
        for source, expected in ((b'def only_declares():\n    print("not invoked")\n', 'FUNCTION_ONLY'),
            (b'from .support import helper\nprint("not resolved")\n', 'UNSUPPORTED_ACTION')):
            with self.subTest(source=source.decode()):
                self.install({'tool.py':source,'tool.py.toolvault.json':SIDECAR}, update=self.package['package_id'])
                info = self.inspect_first()
                self.assertTrue(any(expected in reason for reason in info['hold_reasons']))
                self.assertEqual(info['execution_policy'], 'DENY')

    def test_wrong_maya_version_has_explicit_hold_not_tested_claim(self):
        info = self.inspect_first(maya_version='2025.0')
        self.assertTrue(info['v1_issues'])
        self.assertTrue(any('V1_INSPECTION' in reason for reason in info['hold_reasons']))
        self.assertEqual(info['compatibility']['test_status'], 'NOT_RUN')
        self.assertEqual(info['execution_policy'], 'DENY')

    def test_literal_print_contract_excludes_nested_calls_keywords_and_other_code(self):
        sources = [b'print(__import__("os"))\n', b'print("x", file=open("ignored", "w"))\n',
            b'print("x"); other_call()\n', b'print = dangerous_callable\nprint("x")\n']
        for source in sources:
            with self.subTest(source=source.decode()):
                self.install({'tool.py':source,'tool.py.toolvault.json':SIDECAR}, update=self.package['package_id'])
                info = self.inspect_first()
                self.assertNotEqual(info['invocation_contract'], 'TOP_LEVEL_PRINT')
                self.assertTrue(any('UNSUPPORTED_ACTION' in reason for reason in info['hold_reasons']))

    def test_malformed_sidecar_is_literal_and_permission_is_denied(self):
        self.install({'tool.py':INERT,'tool.py.toolvault.json':b'{ invalid json'}, update=self.package['package_id'])
        before = tree_identity(self.root)
        info = self.inspect_first()
        self.assertTrue(info['v1_issues'])
        self.assertTrue(any('V1_INSPECTION' in reason for reason in info['hold_reasons']))
        self.assertEqual(info['execution_policy'], 'DENY')
        self.assertEqual(tree_identity(self.root), before)

    def test_complex_python_analysis_fails_closed_without_raw_recursion_error(self):
        # P1.3 deliberately skips AST construction above its token budget.
        # The bridge must not hand that source to V1's unbudgeted AST parser.
        source = b'x = 1' + b'+1' * 7000 + b'\n'
        self.install({'tool.py':source,'tool.py.toolvault.json':SIDECAR}, update=self.package['package_id'])
        before = tree_identity(self.root)
        info = self.inspect_first()
        self.assertEqual(info['execution_policy'], 'DENY')
        self.assertTrue(info['hold_reasons'])
        self.assertNotEqual(info.get('invocation_contract'), 'TOP_LEVEL_PRINT')
        self.assertEqual(tree_identity(self.root), before)

    def test_bounded_deep_sidecar_json_has_controlled_hold(self):
        deep = b'{"name":' + b'[' * 5000 + b'0' + b']' * 5000 + b'}'
        self.install({'tool.py':INERT,'tool.py.toolvault.json':deep}, update=self.package['package_id'])
        before = tree_identity(self.root)
        info = self.inspect_first()
        self.assertEqual(info['execution_policy'], 'DENY')
        self.assertTrue(info['hold_reasons'])
        self.assertEqual(tree_identity(self.root), before)

    def test_bounded_deep_state_json_is_controlled_corrupt(self):
        deep = b'{"packages":' + b'[' * 5000 + b'0' + b']' * 5000 + b'}'
        (self.root / 'state.json').write_bytes(deep)
        before = tree_identity(self.root)
        snapshot = self.reader().snapshot()
        self.assertEqual(snapshot['status'], 'CORRUPT')
        self.assertEqual(snapshot['actions'], [])
        self.assertEqual(tree_identity(self.root), before)

    def session(self, **kwargs):
        from toolvault.bridge_p14.binding import OfflineReviewSession, OfflineRecordingExecutor
        recorder = OfflineRecordingExecutor()
        return OfflineReviewSession(self.reader(), recorder, **kwargs), recorder

    def test_review_allow_record_are_separate_memory_only_and_never_execution(self):
        from toolvault.bridge_p14.binding import BindingError
        session, recorder = self.session()
        action = self.inspect_first()['action_id']
        before = tree_identity(self.root)
        for method in (session.review, session.allow, session.record):
            with self.subTest(method=method.__name__):
                with self.assertRaises(BindingError):
                    method(action)
        with self.assertRaises(BindingError):
            session.allow(action, confirmed=True)
        with self.assertRaises(BindingError):
            session.record(action, confirmed=True)
        review = session.review(action, confirmed=True)
        self.assertEqual(review['runtime'], 'NOT_RUN')
        with self.assertRaises(BindingError):
            session.record(action, confirmed=True)
        # A premature record may retain or revoke a still-valid review;
        # either policy is safe. It must not supply the missing allow grant.
        session.review(action, confirmed=True)
        session.allow(action, confirmed=True)
        receipt = session.record(action, confirmed=True)
        self.assertEqual(receipt['status'], 'RECORDED_NOT_EXECUTED')
        self.assertEqual(receipt['runtime'], 'NOT_RUN')
        self.assertEqual(receipt['production_policy'], 'DENY')
        self.assertEqual(receipt['approval'], 'NOT_GRANTED')
        self.assertEqual(len(recorder.calls), 1)
        self.assertEqual(recorder.calls[0]['source'], INERT.decode())
        self.assertFalse(session.state(action)['production_approved'])
        self.assertEqual(tree_identity(self.root), before)

    def test_offline_allow_is_revoked_on_same_hash_rollback_and_owner_metadata(self):
        from toolvault.bridge_p14.binding import BindingError
        session, recorder = self.session()
        action = self.inspect_first()['action_id']
        for mutate in (lambda: self.writer.rollback(self.package['package_id'], self.package['current_version']),
            lambda: self.writer.edit(self.package['package_id'], {'favorite':True})):
            session.review(action, confirmed=True)
            session.allow(action, confirmed=True)
            mutate()
            before = tree_identity(self.root)
            with self.assertRaises(BindingError):
                session.record(action, confirmed=True)
            self.assertFalse(session.state(action)['reviewed'])
            self.assertFalse(session.state(action)['allowed'])
            self.assertEqual(tree_identity(self.root), before)
        self.assertEqual(recorder.calls, [])

    def test_offline_session_rejects_arbitrary_executor_and_wrong_thread(self):
        from toolvault.bridge_p14.binding import BindingError, OfflineReviewSession
        with self.assertRaises(BindingError):
            OfflineReviewSession(self.reader(), lambda *args: None)
        session, recorder = self.session()
        action = self.inspect_first()['action_id']
        session.review(action, confirmed=True)
        session.allow(action, confirmed=True)
        errors = []
        def attempt():
            try:
                session.record(action, confirmed=True)
            except BindingError:
                errors.append('DENIED')
        before = tree_identity(self.root)
        child = threading.Thread(target=attempt)
        child.start()
        child.join(5)
        self.assertFalse(child.is_alive())
        self.assertEqual(errors, ['DENIED'])
        self.assertEqual(recorder.calls, [])
        self.assertEqual(tree_identity(self.root), before)

    def test_offline_wrong_version_function_and_relative_import_cannot_be_allowed(self):
        from toolvault.bridge_p14.binding import BindingError
        session, recorder = self.session(maya_version='2025.0')
        with self.assertRaises(BindingError):
            session.review(self.inspect_first()['action_id'], confirmed=True)
        self.assertEqual(recorder.calls, [])
        for source in (b'def only():\n    print("not called")\n', b'from .support import helper\n'):
            self.install({'tool.py':source,'tool.py.toolvault.json':SIDECAR}, update=self.package['package_id'])
            session, recorder = self.session()
            with self.assertRaises(BindingError):
                session.review(self.inspect_first()['action_id'], confirmed=True)
            self.assertEqual(recorder.calls, [])

    def test_exact_vendored_v1_identity(self):
        path = REPO / 'toolvault/bridge_p14/vendor/local_library_v1.py'
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
            'eea444221e046d6e4b93f6a088621ef5d47e78019e81de320071d448267a1d78')


class ReceiptResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.records, self.passing_subtests = [], 0

    def addSuccess(self, test):
        super().addSuccess(test)
        self.records.append({'test':test.id().split('.')[-1],'status':'PASS'})

    def addFailure(self, test, error):
        super().addFailure(test, error)
        self.records.append({'test':test.id().split('.')[-1],'status':'FAIL','exception':error[0].__name__})

    def addError(self, test, error):
        super().addError(test, error)
        self.records.append({'test':test.id().split('.')[-1],'status':'ERROR','exception':error[0].__name__})

    def addSubTest(self, test, subtest, error):
        super().addSubTest(test, subtest, error)
        if error is None:
            self.passing_subtests += 1
        else:
            self.records.append({'test':test.id().split('.')[-1],'status':'SUBTEST_FAIL','exception':error[0].__name__})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--json', type=Path)
    options, remaining = parser.parse_known_args()
    paths = ['toolvault/bridge_p14/projection.py','toolvault/bridge_p14/binding.py',
        'toolvault/bridge_p14/panel.py','toolvault/bridge_p14/vendor/local_library_v1.py',
        'toolvault/managed_p13/library.py','tools/qa/test_p14_independent.py']
    hashes = lambda: {path:hashlib.sha256((REPO/path).read_bytes()).hexdigest() for path in paths}
    before = hashes()
    started = time.monotonic()
    program = unittest.main(argv=[sys.argv[0],*remaining],verbosity=2,
        testRunner=unittest.TextTestRunner(verbosity=2,resultclass=ReceiptResult),exit=False)
    result = program.result
    if options.json:
        options.json.parent.mkdir(parents=True,exist_ok=True)
        after = hashes()
        options.json.write_text(json.dumps({'scope':'INDEPENDENT_OFFLINE_SYNTHETIC_READONLY_NO_MAYA_NO_PAYLOAD_EXECUTION',
            'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
            'passing_subtests':result.passing_subtests,'duration_seconds':round(time.monotonic()-started,3),
            'python':sys.version.split()[0],'source_hashes_before':before,'source_hashes_after':after,
            'source_hashes_unchanged':before==after,
            'maya_modules_loaded':[name for name in sys.modules if name=='maya' or name.startswith('maya.')],
            'qt_modules_loaded':[name for name in sys.modules if name=='PySide6' or name.startswith('PySide6.')],
            'checks':result.records},indent=2)+'\n',encoding='utf-8')
    sys.exit(not result.wasSuccessful())
