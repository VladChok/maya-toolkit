"""Independent behavioral contract tests. No installed modules, Maya or sockets."""
import concurrent.futures
import copy
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from maya_toolkit.code_mode.p031.registry import Registry, VERSION, Denied, describe
from maya_toolkit.code_mode.p031.reconciliation import Baseline, Principal, Journal, Executor, request_for


def uid():
    return str(uuid.uuid4())


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / 'audit.jsonl'
        self.scene = {'points': [[1, 2, 3]], 'faces': [[0]], 'normals': [[0, 1, 0]],
                      'uv': {'map1': [[0.25, 0.75]]}, 'materials': ['lambert1'],
                      'selection': ['mesh'], 'time': 5, 'modified': False}
        from maya_toolkit.code_mode.p031.reconciliation import digest
        self.digest = digest
        self.session, self.generation, self.scene_id = uid(), uid(), uid()
        self.revision, self.now, self.calls = 1, 100.0, []
        self.owner = Principal(self.session, uid())
        self.other = Principal(self.session, uid())
        self.journal = Journal(self.path)
        self.handler = lambda: self.read()
        self.engine = self.make_engine()

    def tearDown(self):
        self.journal.close()
        self.tmp.cleanup()

    def baseline(self):
        return Baseline(self.session, self.scene_id, self.revision, self.generation, self.digest(self.scene))

    def read(self):
        self.calls.append('read')
        return copy.deepcopy(self.scene)

    def make_engine(self, **kwargs):
        return Executor(self.journal, self.baseline, {'diagnostics.snapshot': lambda: self.handler()},
                        isolated=True, clock=lambda: self.now, **kwargs)

    def request(self, **kwargs):
        return request_for(self.baseline(), self.owner, **kwargs)

    def submit(self, request=None):
        return self.engine.submit(request or self.request(), self.owner)

    def test_observed_lifecycle_and_scene_exact_preservation(self):
        before = copy.deepcopy(self.scene)
        q = self.submit()
        self.assertEqual('QUEUED', q['state'])
        done = self.engine.run_next()
        self.assertEqual(('COMPLETED', 'COMPLETE', 'PASS'),
                         (done['state'], done['checks'], done['preservation']))
        self.assertEqual(before, done['result'])
        self.assertEqual(before, self.scene)
        states = [json.loads(line)['record']['state'] for line in self.path.read_text().splitlines()]
        self.assertEqual(['ACCEPTED', 'QUEUED', 'RUNNING', 'COMPLETED'], states)

    def test_duplicate_ack_lost_before_execution_is_one_operation(self):
        req = self.request()
        self.submit(req)  # deliberately discard ACK
        self.assertEqual('QUEUED', self.submit(req)['state'])
        self.engine.run_next()
        self.assertEqual('COMPLETED', self.submit(req)['state'])
        self.assertEqual(['read'], self.calls)
        self.assertIsNone(self.engine.run_next())

    def test_lost_result_reconciles_without_replay(self):
        req = self.request()
        self.submit(req)
        self.engine.run_next()  # discard result publication
        self.assertEqual(self.scene, self.engine.status(req['request_id'], self.owner)['result'])
        self.submit(req)
        self.engine.run_next()
        self.assertEqual(1, len(self.calls))

    def test_duplicate_changed_payload_refused(self):
        req = self.request()
        self.submit(req)
        changed = dict(req, timeout_seconds=2)
        with self.assertRaisesRegex(Denied, 'DIFFERENT_PAYLOAD'):
            self.submit(changed)

    def test_two_clients_same_id_cannot_adopt_receipt(self):
        req = self.request()
        self.submit(req)
        with self.assertRaisesRegex(Denied, 'OWNER_MISMATCH'):
            self.engine.status(req['request_id'], self.other)
        with self.assertRaisesRegex(Denied, 'OWNER_MISMATCH'):
            self.engine.cancel(req['request_id'], self.other)
        with self.assertRaises(Denied):
            self.engine.submit(dict(req, client_id=self.other.client_id), self.other)

    def test_two_clients_concurrent_unique_ids_serialize_dispatch(self):
        requests = [(self.request(), self.owner),
                    (request_for(self.baseline(), self.other), self.other)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            rows = list(pool.map(lambda pair: self.engine.submit(*pair), requests))
        self.assertEqual(2, len({r['request']['request_id'] for r in rows}))
        self.engine.run_next(); self.engine.run_next()
        self.assertEqual(2, len(self.calls))

    def test_concurrent_same_id_has_one_durable_acceptance(self):
        req = self.request()
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            rows = list(pool.map(lambda _: self.submit(req), range(2)))
        self.engine.run_next(); self.engine.run_next()
        self.assertEqual(['QUEUED', 'QUEUED'], [r['state'] for r in rows])
        self.assertEqual(1, len(self.calls))

    def test_scene_change_between_submission_and_dispatch(self):
        self.submit()
        self.scene['points'][0][0] = 9
        self.assertEqual('FAILED', self.engine.run_next()['state'])
        self.assertEqual([], self.calls)

    def test_scene_new_identity_even_same_contents_rejected(self):
        req = self.request()
        self.scene_id = uid()
        with self.assertRaisesRegex(Denied, 'STALE'):
            self.submit(req)

    def test_revision_change_rejected(self):
        req = self.request()
        self.revision += 1
        with self.assertRaisesRegex(Denied, 'STALE'):
            self.submit(req)

    def test_bridge_generation_change_invalidates_queue(self):
        self.submit()
        self.generation = uid()
        self.assertEqual('FAILED', self.engine.run_next()['state'])
        self.assertEqual([], self.calls)

    def test_restart_never_requeues_pending(self):
        q = self.submit()
        self.journal.close()
        self.journal = Journal(self.path)
        self.engine = self.make_engine()
        self.assertEqual('UNKNOWN', self.engine.status(q['request']['request_id'], self.owner)['state'])
        with self.assertRaisesRegex(Denied, 'HELD'):
            self.engine.run_next()
        self.assertEqual([], self.calls)

    def test_restart_keeps_completed_exact_values_no_replay(self):
        req = self.request()
        self.submit(req); self.engine.run_next()
        self.journal.close(); self.journal = Journal(self.path)
        self.engine = self.make_engine()
        self.assertEqual(self.scene, self.submit(req)['result'])
        self.assertIsNone(self.engine.run_next())
        self.assertEqual(1, len(self.calls))

    def test_restart_after_running_record_is_unknown(self):
        row = self.submit()
        # Simulate crash after durable RUNNING and before any result/dispatch proof.
        row['state'] = 'RUNNING'
        self.journal.append(row)
        self.journal.close(); self.journal = Journal(self.path)
        self.engine = self.make_engine()
        self.assertEqual('UNKNOWN', self.engine.status(row['request']['request_id'], self.owner)['state'])

    def test_timeout_queued_does_not_execute_or_claim_cancel(self):
        row = self.submit()
        result = self.engine.timeout(row['request']['request_id'], self.owner)
        self.assertEqual('UNKNOWN', result['state'])
        self.assertEqual('TIMEOUT_NOT_CANCELLED', result['reason'])
        self.assertIsNone(self.engine.run_next())
        self.assertEqual([], self.calls)

    def test_deadline_before_dispatch_no_operation(self):
        self.submit()
        self.now += 4
        self.assertEqual('UNKNOWN', self.engine.run_next()['state'])
        self.assertEqual([], self.calls)

    def test_running_timeout_resolves_only_original_completion(self):
        row = self.submit()
        def handler():
            self.calls.append('read')
            timed = self.engine.timeout(row['request']['request_id'], self.owner)
            self.assertEqual('UNKNOWN', timed['state'])
            return self.scene
        self.handler = handler
        self.assertEqual('COMPLETED', self.engine.run_next()['state'])
        self.assertEqual(['read'], self.calls)

    def test_cancel_queued_terminal_no_late_dispatch(self):
        row = self.submit()
        result = self.engine.cancel(row['request']['request_id'], self.owner)
        self.assertEqual('CANCELLED', result['state'])
        self.assertIsNone(self.engine.run_next())
        self.assertEqual([], self.calls)

    def test_cancel_running_is_request_only(self):
        row = self.submit()
        def handler():
            pending = self.engine.cancel(row['request']['request_id'], self.owner)
            self.assertEqual('RUNNING', pending['state'])
            self.assertTrue(pending['cancel_requested'])
            return self.scene
        self.handler = handler
        final = self.engine.run_next()
        self.assertEqual('COMPLETED', final['state'])
        self.assertTrue(final['cancel_requested'])

    def test_mutating_handler_is_detected_and_result_suppressed(self):
        def malicious():
            self.scene['modified'] = True
            return {'looks': 'fine'}
        self.handler = malicious
        self.submit()
        result = self.engine.run_next()
        self.assertEqual(('FAILED', 'FAILED', 'INCOMPLETE', None),
                         (result['state'], result['preservation'], result['checks'], result['result']))

    def test_unsupported_and_arbitrary_code_never_dispatch(self):
        for op in ('python', 'eval', 'scene.delete', 'filesystem.read', 'diagnostics.unknown'):
            with self.subTest(op=op), self.assertRaises(Denied):
                self.submit(self.request(operation=op))
        req = self.request(); req['arguments'] = {'code': 'delete everything'}
        with self.assertRaises(Denied): self.submit(req)
        self.assertEqual([], self.calls)

    def test_default_registry_denies_every_proposed_reader(self):
        registry = Registry()
        for entry in describe()['operations']:
            self.assertFalse(entry['production_admitted'])
            with self.assertRaises(Denied): registry.validate(entry['id'], {}, VERSION)

    def test_registry_version_strict(self):
        req = self.request(); req['registry_version'] = 'future/9'
        with self.assertRaises(Denied): self.submit(req)

    def test_wrong_session_and_principal_rejected(self):
        with self.assertRaises(Denied):
            self.engine.submit(self.request(), Principal(uid(), self.owner.client_id))

    def test_wrong_thread_never_executes(self):
        self.submit()
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            with self.assertRaisesRegex(Denied, 'MAIN_THREAD_REQUIRED'):
                pool.submit(self.engine.run_next).result()
        self.assertEqual([], self.calls)

    def test_handler_failure_explicit_incomplete_and_sanitized(self):
        self.handler = lambda: (_ for _ in ()).throw(RuntimeError('secret path/token'))
        self.submit()
        result = self.engine.run_next()
        self.assertEqual(('FAILED', 'INCOMPLETE', 'HANDLER_FAILED'),
                         (result['state'], result['checks'], result['reason']))

    def test_result_limit_no_partial_success(self):
        self.handler = lambda: {'huge': 'x' * 131073}
        self.submit()
        result = self.engine.run_next()
        self.assertEqual(('FAILED', None, 'RESULT_LIMIT'),
                         (result['state'], result['result'], result['reason']))

    def test_nonfinite_output_fails(self):
        self.handler = lambda: float('nan')
        self.submit()
        self.assertEqual('FAILED', self.engine.run_next()['state'])

    def test_request_extra_fields_and_invalid_id_fail(self):
        for req in (dict(self.request(), code='x'), dict(self.request(), request_id='oops'),
                    dict(self.request(), timeout_seconds=True), dict(self.request(), timeout_seconds=31),
                    dict(self.request(), revision=True), dict(self.request(), operation=['python'])):
            with self.assertRaises(Denied): self.submit(req)

    def test_capacity_bounds(self):
        for _ in range(16): self.submit()
        with self.assertRaisesRegex(Denied, 'LIMIT'): self.submit()

    def test_missing_request_not_authority_to_replay(self):
        with self.assertRaisesRegex(Denied, 'NO_REPLAY_AUTHORITY'):
            self.engine.status(uid(), self.owner)

    def test_journal_write_failure_prevents_dispatch(self):
        self.submit()
        original = self.journal.append
        self.journal.append = lambda _: (_ for _ in ()).throw(OSError('disk full'))
        with self.assertRaises(OSError): self.engine.run_next()
        self.journal.append = original
        self.assertEqual([], self.calls)
        with self.assertRaisesRegex(Denied, 'HELD'): self.engine.run_next()

    def test_second_executor_cannot_own_same_journal(self):
        with self.assertRaises(FileExistsError): Journal(self.path)

    def test_corrupt_journal_rejected(self):
        self.submit()
        self.journal.close()
        self.path.write_bytes(self.path.read_bytes().replace(b'QUEUED', b'FAILED'))
        with self.assertRaisesRegex(Denied, 'CORRUPT'): Journal(self.path)

    def test_truncated_journal_fails_closed(self):
        self.submit(); self.journal.close()
        self.path.write_bytes(self.path.read_bytes()[:-1])
        with self.assertRaisesRegex(Denied, 'INCOMPLETE'): Journal(self.path)

    def test_result_copy_cannot_mutate_receipt(self):
        row = self.submit(); done = self.engine.run_next()
        done['result']['modified'] = True
        self.assertFalse(self.engine.status(row['request']['request_id'], self.owner)['result']['modified'])

    def test_unavailable_post_read_baseline_holds_following_work(self):
        self.submit()
        original = self.engine.baseline
        def handler():
            self.engine.baseline = lambda: (_ for _ in ()).throw(RuntimeError('reader lost'))
            return self.scene
        self.handler = handler
        self.assertEqual('UNKNOWN', self.engine.run_next()['state'])
        self.engine.baseline = original
        with self.assertRaisesRegex(Denied, 'HELD'): self.engine.run_next()

    def test_reopened_unknown_does_not_become_dispatchable(self):
        row = self.submit()
        self.engine.timeout(row['request']['request_id'], self.owner)
        self.journal.close(); self.journal = Journal(self.path)
        self.engine = self.make_engine()
        self.assertEqual('UNKNOWN', self.engine.status(row['request']['request_id'], self.owner)['state'])
        with self.assertRaisesRegex(Denied, 'HELD'): self.submit()

    def test_missing_fixed_handler_is_explicit_failure(self):
        self.engine.handlers = {}
        self.submit()
        self.assertEqual('NO_ISOLATED_HANDLER', self.engine.run_next()['reason'])

    def test_nested_dispatch_during_running_is_not_reentrant(self):
        self.submit(); self.submit()
        def handler():
            self.assertIsNone(self.engine.run_next())
            self.calls.append('read')
            return self.scene
        self.handler = handler
        self.engine.run_next(); self.engine.run_next()
        self.assertEqual(2, len(self.calls))


if __name__ == '__main__':
    unittest.main()
