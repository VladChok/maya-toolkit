"""Adversarial G4-EXP-I0.1/I0.2 regressions: AUTHORED / NOT RUN.

Original counterexamples: QA review 6047411a73209f2415b3fc23aefe001c7e54d3af.
Repeated-Q chronology: FRIDAY's G4-EXP-I0.2 correction request in the conversation.
No module-level workers or test execution. Every identity/effect/clock is FAKE.
"""
from contextlib import contextmanager, nullcontext
from dataclasses import replace
import io
import threading
import unittest
from unittest.mock import patch
from . import runner as runner_module
from .fixtures import ATTEMPT, BINDING, COLLECTOR, receiver, accepted_before
from .schema import CleanupEvidence, Layer, canonical
from .lifecycle import Ledger, State, QCertificate
from .protocol import Peer
from .runner import OfflineRunner, DeadlineResult, AdmissionClosed


TARGET = (400, 20, "target.fixture.handle")


def cleanup(ledger, observed_ns):
    return CleanupEvidence(Layer.FAKE, "guardian.fixture", "worker.fixture", observed_ns,
                           tuple(sorted(ledger.owned_processes)),
                           tuple(sorted(ledger.authorities)), tuple(sorted(ledger.guards)),
                           tuple(sorted(ledger.traces)), tuple(sorted(ledger.endpoints)),
                           (), True)


def pending(*, time_ns=0):
    ledger = Ledger(BINDING.session, ATTEMPT.epoch, "b" * 64)
    ledger.register(replace(ATTEMPT, admitted_ns=time_ns), True)
    ledger.transition(1, State.ADMITTED, time_ns)
    ledger.transition(1, State.OUTSTANDING, time_ns)
    return ledger


def retire(ledger, *, request=150, exit_ns=160, terminal=170):
    ledger.transition(1, State.RETIRE_REQUESTED, request)
    ledger.transition(1, State.CREATOR_EXIT, exit_ns)
    ledger.transition(1, State.RETIRED, terminal, native_retirement_complete=True)


def terminal_q(r):
    accepted_before(r)  # Accepted at 300.
    r.ledger.stop(350)
    certificate = r.ledger.verify_q(cleanup(r.ledger, 400), 400)
    if certificate is None:
        raise AssertionError("valid FAKE Q fixture did not issue")
    return certificate


class QA01Resume(unittest.TestCase):
    def test_exact_failed_creation_settled_caller_exit_never_resumes(self):
        ledger = pending()
        ledger.transition(1, State.RETURNED_FAILURE, 1)
        ledger.transition(1, State.ACCOUNTED, 2, accounting_complete=True)
        ledger.transition(1, State.SETTLED, 3, accounting_complete=True)
        ledger.record_caller_exit(1, True, now_ns=4)
        self.assertEqual(ledger.states[1], State.SETTLED)
        self.assertIs(ledger.creation_results[1], False)
        self.assertNotIn(1, ledger.creation_targets)
        self.assertFalse(ledger.can_resume(1))
        self.assertFalse(ledger.can_resume(1, TARGET))

    def test_success_resume_is_bound_to_exact_owned_target(self):
        ledger = pending()
        ledger.transition(1, State.RETURNED_SUCCESS, 1, target_key=TARGET)
        ledger.transition(1, State.ACCOUNTED, 2, accounting_complete=True)
        ledger.transition(1, State.SETTLED, 3, accounting_complete=True)
        self.assertFalse(ledger.can_resume(1, TARGET))
        ledger.record_caller_exit(1, True, now_ns=4)
        self.assertTrue(ledger.can_resume(1, TARGET))
        self.assertFalse(ledger.can_resume(1, (401, 20, TARGET[2])))
        self.assertFalse(ledger.can_resume(1, (400, 21, TARGET[2])))
        self.assertFalse(ledger.can_resume(1, (400, 20, "foreign.handle")))

    def test_resume_requires_target_and_handle_remaining_owned(self):
        ledger = pending()
        ledger.transition(1, State.RETURNED_SUCCESS, 1, target_key=TARGET)
        ledger.transition(1, State.ACCOUNTED, 2, accounting_complete=True)
        ledger.transition(1, State.SETTLED, 3, accounting_complete=True)
        ledger.record_caller_exit(1, True, now_ns=4)
        ledger.owned_processes.remove(TARGET)
        self.assertFalse(ledger.can_resume(1))
        ledger.owned_processes.add(TARGET)
        ledger.authorities.remove(TARGET[2])
        self.assertFalse(ledger.can_resume(1))

    def test_failure_cannot_smuggle_success_target(self):
        ledger = pending()
        with self.assertRaisesRegex(ValueError, "failure_has_target"):
            ledger.transition(1, State.RETURNED_FAILURE, 1, target_key=TARGET)
        self.assertFalse(ledger.can_resume(1))


class QA02Chronology(unittest.TestCase):
    def test_exact_STOP0_retired11_cleanup9_never_Q_and_sticky(self):
        ledger = pending()
        ledger.stop(0)
        ledger.transition(1, State.RETIRE_REQUESTED, 1_000_000_000)
        ledger.transition(1, State.CREATOR_EXIT, 2_000_000_000)
        with self.assertRaisesRegex(ValueError, "STOP_Q_deadline"):
            ledger.transition(1, State.RETIRED, 11_000_000_000,
                              native_retirement_complete=True)
        self.assertTrue(ledger.incomplete)
        self.assertIsNone(ledger.verify_q(cleanup(ledger, 9_000_000_000), 9_000_000_000))
        self.assertIsNone(ledger.verify_q(cleanup(ledger, 12_000_000_000), 12_000_000_000))
        self.assertTrue(ledger.incomplete)

    def test_cleanup_cannot_predate_timely_terminal_event(self):
        ledger = pending()
        ledger.stop(0)
        retire(ledger, request=1_000_000_000, exit_ns=2_000_000_000, terminal=8_000_000_000)
        self.assertIsNone(ledger.verify_q(cleanup(ledger, 7_000_000_000), 9_000_000_000))
        self.assertTrue(ledger.incomplete)
        self.assertIsNone(ledger.verify_q(cleanup(ledger, 9_000_000_000), 9_000_000_000))

    def test_STOP_cannot_predate_latest_event(self):
        ledger = pending(time_ns=10)
        with self.assertRaisesRegex(ValueError, "global_time_order"):
            ledger.stop(9)
        self.assertTrue(ledger.incomplete)
        self.assertFalse(ledger.can_resume(1))

    def test_chronology_is_global_across_attempts(self):
        ledger = pending()
        ledger.record_caller_exit(1, True, now_ns=10)
        with self.assertRaisesRegex(ValueError, "global_time_order"):
            ledger.register(replace(ATTEMPT, attempt_id=2, admitted_ns=9), True)
        self.assertTrue(ledger.incomplete)
        self.assertNotIn(2, ledger.attempts)

    def test_post_STOP10_return_exit_and_repeat_STOP_rejected(self):
        for operation in ("late_return", "caller_exit", "stop"):
            with self.subTest(operation=operation):
                ledger = pending()
                ledger.stop(0)
                if operation == "late_return":
                    action = lambda: ledger.record_late_return(
                        1, True, TARGET, now_ns=10_000_000_001)
                elif operation == "caller_exit":
                    action = lambda: ledger.record_caller_exit(
                        1, True, now_ns=10_000_000_001)
                else:
                    action = lambda: ledger.stop(10_000_000_001)
                with self.assertRaisesRegex(ValueError, "STOP_Q_deadline"):
                    action()
                self.assertTrue(ledger.incomplete)
                self.assertIsNone(ledger.verify_q(cleanup(ledger, 9_000_000_000), 9_000_000_000))

    def test_retirement_request_deadline_latch_survives_timely_later_cleanup(self):
        ledger = pending()
        ledger.stop(0)
        retire(ledger, request=6_000_000_000, exit_ns=7_000_000_000, terminal=8_000_000_000)
        self.assertTrue(ledger.incomplete)
        self.assertIsNone(ledger.verify_q(cleanup(ledger, 9_000_000_000), 9_000_000_000))


class QA03BoundQ(unittest.TestCase):
    def test_exact_BEFORE300_Q50_AFTER100_200_cannot_finalize(self):
        r = receiver()
        q = terminal_q(r)
        premature = replace(q, verified_ns=50)
        with self.assertRaisesRegex(ValueError, "Q_BEFORE_chronology"):
            r.bind_q(premature, 400)
        wire = r.issue_model_frame("AFTER", 100, 200, "b" * 64)
        self.assertFalse(r.receive(wire, Peer(COLLECTOR), 400).accepted)
        self.assertFalse(r.allows_finalization)
        self.assertEqual(r.state, "INCOMPLETE")

    def test_foreign_session_epoch_and_BEFORE_rejected(self):
        for mutation in ({"session": "foreign.session"}, {"epoch": "f" * 64},
                         {"before_digest": "f" * 64}):
            with self.subTest(mutation=mutation):
                r = receiver()
                q = terminal_q(r)
                with self.assertRaisesRegex(ValueError, "Q_session_binding"):
                    r.bind_q(replace(q, **mutation), 400)
                self.assertFalse(r.allows_finalization)

    def test_premature_outstanding_ledger_cannot_issue_or_bind_Q(self):
        r = receiver()
        accepted_before(r)
        r.ledger.register(replace(ATTEMPT, epoch=r.receiver_epoch, admitted_ns=310), True)
        r.ledger.transition(1, State.ADMITTED, 320)
        r.ledger.transition(1, State.OUTSTANDING, 330)
        r.ledger.stop(340)
        self.assertIsNone(r.ledger.verify_q(cleanup(r.ledger, 350), 350))
        fabricated = QCertificate("d" * 64, 350, "guardian.fixture", r.binding.session,
                                  r.receiver_epoch, r.before_digest,
                                  r.ledger.snapshot_digest(), "a" * 64)
        with self.assertRaisesRegex(ValueError, "Q_terminal_ledger"):
            r.bind_q(fabricated, 350)
        self.assertFalse(r.allows_finalization)

    def test_same_context_and_digest_from_different_ledger_has_no_authority(self):
        r = receiver()
        terminal_q(r)
        foreign = Ledger(r.binding.session, r.receiver_epoch, r.before_digest, 300)
        foreign.stop(350)
        foreign_q = foreign.verify_q(cleanup(foreign, 400), 400)
        with self.assertRaisesRegex(ValueError, "Q_terminal_ledger"):
            r.bind_q(foreign_q, 400)
        self.assertFalse(r.allows_finalization)

    def test_changed_ledger_revokes_Q_even_after_valid_AFTER(self):
        r = receiver()
        q = terminal_q(r)
        r.bind_q(q, 400)
        wire = r.issue_model_frame("AFTER", 500, 600, "b" * 64)
        self.assertTrue(r.receive(wire, Peer(COLLECTOR), 700).accepted)
        self.assertTrue(r.allows_finalization)
        r.ledger.authorities.add("unexpected.fixture.authority")
        self.assertFalse(r.allows_finalization)

    def test_valid_BEFORE_Q_AFTER_and_capture_before_Q_rejected(self):
        r = receiver()
        q = terminal_q(r)
        r.bind_q(q, 400)
        wire = r.issue_model_frame("AFTER", 310, 320, "b" * 64)
        self.assertFalse(r.receive(wire, Peer(COLLECTOR), 450).accepted)
        self.assertFalse(r.allows_finalization)

    def test_copied_certificate_fields_do_not_restore_live_issuance(self):
        r = receiver()
        q = terminal_q(r)
        copied = replace(q)
        self.assertEqual(copied, q)
        self.assertIsNot(copied, q)
        with self.assertRaisesRegex(ValueError, "Q_terminal_ledger"):
            r.bind_q(copied, 400)
        self.assertFalse(r.allows_finalization)


class QA04LateReturn(unittest.TestCase):
    def test_exact_late_success_account_retire_cleanup_Q_then_AFTER(self):
        r = receiver()
        accepted_before(r)
        ledger = r.ledger
        ledger.register(replace(ATTEMPT, epoch=r.receiver_epoch, admitted_ns=310), True)
        ledger.transition(1, State.ADMITTED, 315)
        ledger.transition(1, State.OUTSTANDING, 320)
        ledger.stop(330)
        ledger.record_late_return(1, True, TARGET, now_ns=340)
        self.assertFalse(ledger.can_resume(1))
        ledger.account_late_target(1, TARGET, 350, owned_handle_signalled=True,
                                   authority_closed=True)
        retire(ledger, request=360, exit_ns=370, terminal=380)
        q = ledger.verify_q(cleanup(ledger, 400), 410)
        self.assertIsInstance(q, QCertificate)
        self.assertTrue(ledger.certificate_matches(q))
        normalized = ledger.snapshot()
        late = next(x for x in normalized["history"] if x["kind"] == "late_return")
        self.assertEqual(late["target_key"], list(TARGET))
        self.assertIs(type(late["target_key"]), list)
        self.assertIsInstance(canonical(normalized), bytes)
        r.bind_q(q, 410)
        wire = r.issue_model_frame("AFTER", 420, 430, "b" * 64)
        self.assertTrue(r.receive(wire, Peer(COLLECTOR), 440).accepted)
        self.assertTrue(r.allows_finalization)

    def test_late_target_must_be_accounted_before_retirement_and_Q(self):
        ledger = pending()
        ledger.stop(100)
        ledger.record_late_return(1, True, TARGET, now_ns=120)
        ledger.transition(1, State.RETIRE_REQUESTED, 150)
        ledger.transition(1, State.CREATOR_EXIT, 160)
        with self.assertRaisesRegex(ValueError, "late_target_unaccounted"):
            ledger.transition(1, State.RETIRED, 170, native_retirement_complete=True)
        self.assertIsNone(ledger.verify_q(cleanup(ledger, 180), 190))
        self.assertTrue(ledger.incomplete)

    def test_internal_normalization_does_not_weaken_canonical_wire_schema(self):
        with self.assertRaisesRegex(ValueError, "canonical_type"):
            canonical({"nested": {"target_key": TARGET}})
        ledger = pending()
        ledger.stop(100)
        ledger.record_late_return(1, True, TARGET, now_ns=120)
        self.assertIsInstance(canonical(ledger.snapshot()), bytes)
        with self.assertRaisesRegex(ValueError, "canonical_type"):
            canonical([{"target_key": TARGET}])

    def test_late_failure_has_no_resume_and_serializes_to_Q(self):
        ledger = pending()
        ledger.stop(100)
        ledger.record_late_return(1, False, now_ns=120)
        retire(ledger)
        q = ledger.verify_q(cleanup(ledger, 180), 190)
        self.assertIsInstance(q, QCertificate)
        self.assertFalse(ledger.can_resume(1))
        self.assertNotIn(1, ledger.creation_targets)


class QA02QWatermark(unittest.TestCase):
    """Q issuance shares the event clock; all assertions remain FAKE / NOT RUN."""
    def terminal_receiver(self):
        r = receiver()
        wire = r.issue_model_frame("BEFORE", 0, 0, "b" * 64)
        self.assertTrue(r.receive(wire, Peer(COLLECTOR), 0).accepted)
        ledger = r.ledger
        ledger.register(replace(ATTEMPT, epoch=r.receiver_epoch, admitted_ns=0), True)
        ledger.transition(1, State.ADMITTED, 0)
        ledger.transition(1, State.OUTSTANDING, 0)
        ledger.stop(0)
        retire(ledger, request=1_000_000_000, exit_ns=2_000_000_000,
               terminal=3_000_000_000)
        return r

    def first_q(self, r):
        q = r.ledger.verify_q(cleanup(r.ledger, 8_000_000_000), 9_000_000_000)
        self.assertIsInstance(q, QCertificate)
        self.assertTrue(r.ledger.certificate_matches(q))
        return q

    def test_exact_Q9_then_cleanup4_Q5_latches_and_revokes_finalization(self):
        r = self.terminal_receiver()
        ledger = r.ledger
        q = self.first_q(r)
        r.bind_q(q, 9_000_000_000)
        wire = r.issue_model_frame("AFTER", 9_100_000_000, 9_200_000_000, "b" * 64)
        self.assertTrue(r.receive(wire, Peer(COLLECTOR), 9_300_000_000).accepted)
        self.assertTrue(r.allows_finalization)

        self.assertIsNone(ledger.verify_q(cleanup(ledger, 4_000_000_000), 5_000_000_000))
        self.assertTrue(ledger.incomplete)
        self.assertEqual(ledger.last_event_ns, 9_000_000_000)
        self.assertEqual(q.verified_ns, 9_000_000_000)
        self.assertFalse(ledger.certificate_matches(q))
        self.assertFalse(r.allows_finalization)
        # Later truthful clocks cannot repair the failed session or revive old Q.
        self.assertIsNone(ledger.verify_q(cleanup(ledger, 9_400_000_000), 9_500_000_000))
        self.assertTrue(ledger.incomplete)
        self.assertFalse(ledger.certificate_matches(q))
        self.assertFalse(r.allows_finalization)

    def test_cleanup_before_last_Q_rejected_even_when_verification_is_later(self):
        r = self.terminal_receiver()
        q = self.first_q(r)
        ledger = r.ledger
        self.assertIsNone(ledger.verify_q(cleanup(ledger, 8_500_000_000), 9_500_000_000))
        self.assertTrue(ledger.incomplete)
        self.assertFalse(ledger.certificate_matches(q))
        self.assertFalse(r.allows_finalization)

    def test_backdated_mutations_after_Q_latch_without_recording_event(self):
        for operation in ("stop", "caller_exit"):
            with self.subTest(operation=operation):
                r = self.terminal_receiver()
                q = self.first_q(r)
                ledger = r.ledger
                previous_history = ledger.snapshot()["history"]
                with self.assertRaisesRegex(ValueError, "global_time_order"):
                    if operation == "stop":
                        ledger.stop(8_500_000_000)
                    else:
                        ledger.record_caller_exit(1, True, now_ns=8_500_000_000)
                self.assertTrue(ledger.incomplete)
                self.assertEqual(ledger.snapshot()["history"], previous_history)
                self.assertEqual(ledger.last_event_ns, 9_000_000_000)
                self.assertFalse(ledger.certificate_matches(q))
                self.assertIsNone(ledger.verify_q(cleanup(ledger, 9_500_000_000),
                                                 9_600_000_000))
                self.assertFalse(r.allows_finalization)

    def test_increasing_Q_cleanup_and_mutations_preserve_valid_finalization(self):
        r = self.terminal_receiver()
        ledger = r.ledger
        first = self.first_q(r)
        self.assertEqual(ledger.last_event_ns, 9_000_000_000)
        second = ledger.verify_q(cleanup(ledger, 9_100_000_000), 9_200_000_000)
        self.assertIsInstance(second, QCertificate)
        self.assertEqual(ledger.last_event_ns, 9_200_000_000)
        self.assertFalse(ledger.certificate_matches(first))
        self.assertTrue(ledger.certificate_matches(second))
        ledger.stop(9_300_000_000)
        self.assertEqual(ledger.stop_ns, 0)  # STOP+10 is never extended.
        self.assertFalse(ledger.certificate_matches(second))
        current = ledger.verify_q(cleanup(ledger, 9_400_000_000), 9_500_000_000)
        self.assertIsInstance(current, QCertificate)
        self.assertEqual(ledger.last_event_ns, 9_500_000_000)
        self.assertFalse(ledger.incomplete)
        self.assertTrue(ledger.certificate_matches(current))
        r.bind_q(current, 9_500_000_000)
        wire = r.issue_model_frame("AFTER", 9_600_000_000, 9_700_000_000, "b" * 64)
        self.assertTrue(r.receive(wire, Peer(COLLECTOR), 9_800_000_000).accepted)
        self.assertTrue(r.allows_finalization)


class FakeClock:
    def __init__(self):
        self.now = 0

    def __call__(self):
        return self.now


class QA05Timeout(unittest.TestCase):
    @contextmanager
    def timed_out(self, *, wrapper=False):
        clock = FakeClock()
        owner = OfflineRunner()
        first_started = threading.Event()
        release_first = threading.Event()
        second_started = threading.Event()
        controller_done = threading.Event()
        reports = {}
        factories = []

        def first():
            first_started.set()
            if not release_first.wait(10):
                raise AssertionError("fixture release missing")

        def second():
            second_started.set()

        def factory():
            factories.append("called")
            return unittest.TestSuite([unittest.FunctionTestCase(first),
                                       unittest.FunctionTestCase(second)])

        def invoke():
            try:
                call = runner_module.run_offline if wrapper else owner.run
                reports["initial"] = call(1, suite_factory=factory, clock=clock)
            finally:
                controller_done.set()

        # Separate FAKE fixture instance: does not reset the enclosing real runner.
        scope = patch.object(runner_module, "_DEFAULT_RUNNER", owner) if wrapper else nullcontext()
        controller = threading.Thread(target=invoke, daemon=True)
        with scope:
            try:
                controller.start()
                self.assertTrue(first_started.wait(2), "first fixture case did not start")
                clock.now = 2_000_000_000
                self.assertTrue(owner.enforce_deadline())
                self.assertTrue(controller_done.wait(2), "deadline did not return")
                controller.join(2)
                self.assertEqual(reports["initial"]["status"], "INCOMPLETE")
                yield owner, clock, release_first, second_started, reports, factories
            finally:
                release_first.set()
                controller.join(2)
                if owner._worker is not None:
                    owner._worker.join(2)
                self.assertFalse(controller.is_alive())
                self.assertFalse(owner._worker is not None and owner._worker.is_alive())

    def test_exact_first_released_after_timeout_second_never_begins(self):
        with self.timed_out() as (owner, clock, release, second, reports, factories):
            self.assertFalse(second.is_set())
            release.set()
            owner._worker.join(2)
            self.assertFalse(second.is_set())
            self.assertEqual(owner.state, "INCOMPLETE")
            self.assertTrue(owner._result.shouldStop)

    def test_repeat_default_run_offline_is_permanently_blocked(self):
        with self.timed_out(wrapper=True) as (owner, clock, release, second, reports, factories):
            def forbidden_factory():
                self.fail("subsequent runner factory must not execute")
            report = runner_module.run_offline(1, suite_factory=forbidden_factory, clock=clock)
            self.assertEqual(report["status"], "INCOMPLETE")
            self.assertFalse(report["next_case_allowed"])
            self.assertEqual(len(factories), 1)
            release.set()
            owner._worker.join(2)
            repeated = runner_module.run_offline(1, suite_factory=forbidden_factory, clock=clock)
            self.assertEqual(repeated["status"], "INCOMPLETE")
            self.assertFalse(second.is_set())

    def test_case_admission_checks_deadline_without_waiting_for_watchdog(self):
        owner = OfflineRunner()
        owner._clock = lambda: 10
        owner._deadline = 10
        result = DeadlineResult(io.StringIO(), True, 0, owner=owner)
        with self.assertRaises(AdmissionClosed):
            result.startTest(unittest.FunctionTestCase(lambda: self.fail("must not enter")))
        self.assertEqual(result.testsRun, 0)
        self.assertTrue(result.shouldStop)
        self.assertEqual(owner.state, "INCOMPLETE")

    def test_late_worker_completion_cannot_overwrite_INCOMPLETE(self):
        with self.timed_out() as (owner, clock, release, second, reports, factories):
            release.set()
            owner._worker.join(2)
            self.assertTrue(owner._done.is_set())
            self.assertEqual(owner.state, "INCOMPLETE")
            report = owner.run(1, suite_factory=lambda: self.fail("latch bypass"), clock=clock)
            self.assertEqual(report["status"], "INCOMPLETE")
            self.assertFalse(report["worker_outstanding"])
            self.assertFalse(report["next_case_allowed"])

    def test_admitted_thread_remains_alive_until_cooperative_release(self):
        with self.timed_out() as (owner, clock, release, second, reports, factories):
            self.assertTrue(owner._worker.is_alive())
            self.assertTrue(reports["initial"]["worker_outstanding"])
            self.assertFalse(reports["initial"]["forced_thread_termination"])
            self.assertFalse(reports["initial"]["next_case_allowed"])
            self.assertFalse(second.is_set())


if __name__ == "__main__":
    unittest.main()
