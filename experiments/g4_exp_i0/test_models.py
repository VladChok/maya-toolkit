"""Authored offline tests. Not executed by the implementation-only task."""
from dataclasses import replace
import json
import struct
import unittest
from .schema import (Layer, Outcome, Evidence, CleanupEvidence, canonical, strict_json,
                     FRESH_NS, MAX_FRAME, PINS, sha, require)
from .fixtures import (receiver, accepted_before, prepare_phase, mutate, NEGATIVES,
                       MODEL_KEY, COLLECTOR, PROBE, ATTEMPT, BINDING, FakeProtectedRoot)
from .protocol import Peer, QCertificate, encode_frame, decode_frame, Receiver
from .observer import Event, Health, SyntheticObserver, KINDS
from .lifecycle import Ledger, State, CaseClock
from .verification import (Effects, independently_authentication_invalid,
                           verify_rejection, verify_restart_replay)
from .transport import FakeTransport, WindowsTransportSkeleton
from .windows import EndpointPlan, CLIENT_RIGHTS
from .runner import CampaignClock


def health(**changes):
    original = Health(Layer.SYNTHETIC, "observer.fixture", "trace.fixture", True, True,
                      False, 0, True, True, True, True, True, True, True)
    return replace(original, **changes)


def event(kind, index):
    a = ATTEMPT
    return Event(kind, index * 100, index * 100 + 10, a.attempt_id,
                 a.caller.pid, a.caller.birth_ns, a.tid, a.thread_birth_ns,
                 a.target_file, "fixture.IRP", 1, "trace.fixture",
                 ack_required=kind == "OPLOCK_BREAK")


ORDER = ("GUARD_ACQUIRED", "API_ENTER", "FILE_BEGIN", "OPLOCK_BREAK", "STOP",
         "GUARD_RELEASED", "OP_END", "NATIVE_RETURN", "CALLER_EXIT")


def observer(events=None):
    result = SyntheticObserver(ATTEMPT)
    for item in ([event(k, i + 1) for i, k in enumerate(ORDER)] if events is None else events):
        result.add(item)
    return result


def cleanup(ledger, now_ns=300):
    return CleanupEvidence(Layer.FAKE, "guardian.fixture", "worker.fixture", now_ns,
                           tuple(sorted(ledger.owned_processes)),
                           tuple(sorted(ledger.authorities)), tuple(sorted(ledger.guards)),
                           tuple(sorted(ledger.traces)), tuple(sorted(ledger.endpoints)),
                           (), True)


class SchemaTests(unittest.TestCase):
    def test_duplicate_noncanonical_invalid_types(self):
        for raw in (b'{"a":1,"a":1}', b'{ "a":1}', b'{"a":NaN}',
                    b'{"a":1.0}', b'\xff', b'{"a":1e400}'):
            with self.subTest(raw=raw):
                with self.assertRaises((ValueError, UnicodeError)):
                    strict_json(raw)

    def test_types_and_negative_time(self):
        for fields in ({"pid": True}, {"birth_ns": -1}, {"image_sha256": "bad"},
                       {"handle_id": ""}, {"windows_session": False}):
            with self.subTest(fields=fields):
                with self.assertRaises(ValueError):
                    replace(PROBE, **fields)
        with self.assertRaises(ValueError):
            replace(ATTEMPT, job_ids=())

    def test_manifest_pins(self):
        self.assertEqual(len(PINS), 3)
        self.assertEqual(BINDING.pins_digest, sha(PINS))
        self.assertEqual(canonical({"a": True, "b": 1}), b'{"a":true,"b":1}')

    def test_unstarted_evidence_and_no_real_model_claim(self):
        with self.assertRaises(ValueError):
            Evidence("case", Layer.FAKE, Outcome.MODEL_ACCEPTED, False, (), ())
        with self.assertRaises(ValueError):
            Evidence("case", Layer.REAL_WINDOWS, Outcome.MODEL_ACCEPTED, True, (), ())
        raw = Evidence("case", Layer.SYNTHETIC, Outcome.NOT_RUN, False, (), ()).envelope()
        self.assertFalse(strict_json(raw)["body"]["authority_on_import"])


class LifecycleTests(unittest.TestCase):
    def test_normal_transitions_and_accounting(self):
        l = Ledger(BINDING.session, ATTEMPT.epoch, "b" * 64)
        l.register(ATTEMPT, True)
        with self.assertRaises(ValueError):
            l.transition(1, State.SETTLED, 1)
        for s in (State.ADMITTED, State.OUTSTANDING, State.RETURNED_SUCCESS):
            l.transition(1, s, 1, target_key=(400, 20, "target.handle") if s is State.RETURNED_SUCCESS else None)
        with self.assertRaises(ValueError):
            l.transition(1, State.ACCOUNTED, 2)
        l.transition(1, State.ACCOUNTED, 2, accounting_complete=True)
        l.transition(1, State.SETTLED, 3, accounting_complete=True)
        self.assertFalse(l.can_resume(1))
        l.record_caller_exit(1, True, now_ns=4)
        self.assertTrue(l.can_resume(1))
        l.stop(100)
        self.assertFalse(l.can_resume(1))
        self.assertIsNotNone(l.verify_q(cleanup(l), 300))

    def test_missing_return_zero_jobs_not_Q(self):
        l = Ledger(BINDING.session, ATTEMPT.epoch, "b" * 64)
        l.register(ATTEMPT, True)
        l.transition(1, State.ADMITTED, 1)
        l.transition(1, State.OUTSTANDING, 2)
        l.stop(100)
        # Exit/zero Jobs cannot settle an outstanding creation attempt.
        self.assertIsNone(l.verify_q(cleanup(l), 300))

    def test_retirement_requires_completion_and_owned_authority(self):
        l = Ledger(BINDING.session, ATTEMPT.epoch, "b" * 64)
        l.register(ATTEMPT, True)
        l.stop(100)
        l.transition(1, State.RETIRE_REQUESTED, 200)
        l.transition(1, State.CREATOR_EXIT, 250)
        with self.assertRaises(ValueError):
            l.transition(1, State.RETIRED, 300)
        l.transition(1, State.RETIRED, 300, native_retirement_complete=True)
        proof = cleanup(l, 350)
        self.assertIsNotNone(l.verify_q(proof, 350))
        # Independent verification with missing handle disposition fails closed.
        self.assertIsNone(l.verify_q(replace(proof, closed_authority_ids=()), 350))

    def test_stop_no_new_attempt_late_target_no_resume(self):
        l = Ledger(BINDING.session, ATTEMPT.epoch, "b" * 64)
        l.register(ATTEMPT, True)
        l.stop(100)
        with self.assertRaises(ValueError):
            l.register(replace(ATTEMPT, attempt_id=2), True)
        l.record_late_return(1, True, (400, 20, "late.target.handle"), now_ns=101)
        self.assertFalse(l.can_resume(1))
        self.assertIn((400, 20, "late.target.handle"), l.owned_processes)

    def test_deadline_latches_incomplete(self):
        l = Ledger(BINDING.session, ATTEMPT.epoch, "b" * 64)
        l.register(ATTEMPT, True)
        l.stop(0)
        l.transition(1, State.RETIRE_REQUESTED, 5_000_000_001)
        self.assertTrue(l.incomplete)
        with self.assertRaises(ValueError):
            CaseClock(0).check(20_000_000_001, 20)

    def test_campaign_setup_and_case_deadlines_are_sticky(self):
        c = CampaignClock(0)
        self.assertFalse(c.complete_setup(120_000_000_001))
        with self.assertRaises(ValueError):
            c.begin(c.ordered_ids[0], 120_000_000_002)
        c = CampaignClock(0)
        c.complete_setup(0)
        c.begin(c.ordered_ids[0], 1)
        self.assertFalse(c.finish(20_000_000_002, True, True, True))
        with self.assertRaises(ValueError):
            c.begin(c.ordered_ids[1], 20_000_000_003)

    def test_no_retry_or_next_after_unverified_cleanup(self):
        c = CampaignClock(0)
        self.assertTrue(c.complete_setup(1))
        c.begin(c.ordered_ids[0], 2)
        self.assertFalse(c.finish(3, False, True, True))
        with self.assertRaises(ValueError):
            c.begin(c.ordered_ids[1], 4)


class ObserverCases(unittest.TestCase):
    def test_native_observer_calibration(self):
        result = observer().evaluate("O-29.W.native_observer_calibration", health(), calibration=True)
        self.assertEqual(result.outcome, Outcome.MODEL_ACCEPTED)
        self.assertFalse(result.records[0]["native_pending_proven"])
        self.assertEqual(result.layer, Layer.SYNTHETIC)

    def test_observer_missed_begin(self):
        obs = observer([event(k, i+1) for i,k in enumerate(ORDER) if k != "FILE_BEGIN"])
        self.assertEqual(obs.evaluate("case", health()).outcome, Outcome.UNKNOWN)

    def test_observer_events_lost(self):
        self.assertEqual(observer().evaluate("case", health(loss_count=1)).outcome, Outcome.INCOMPLETE)

    def test_observer_wrong_ttid(self):
        events = [event(k, i+1) for i,k in enumerate(ORDER)]
        events[2] = replace(events[2], tid=301)
        self.assertEqual(observer(events).evaluate("case", health()).outcome, Outcome.MODEL_REJECTED)

    def test_observer_unowned_target(self):
        events = [event(k, i+1) for i,k in enumerate(ORDER)]
        events[2] = replace(events[2], file_identity="sentinel.file")
        self.assertEqual(observer(events).evaluate("case", health()).outcome, Outcome.MODEL_REJECTED)

    def test_observer_dies_guard_released(self):
        self.assertEqual(observer().evaluate("case", health(alive=False)).outcome, Outcome.INCOMPLETE)

    def test_observer_guard_release_unproved(self):
        events = [event(k, i+1) for i,k in enumerate(ORDER) if k != "GUARD_RELEASED"]
        self.assertEqual(observer(events).evaluate("case", health()).outcome, Outcome.UNKNOWN)

    def test_preentry_pause_not_native(self):
        obs = observer([event("GUARD_ACQUIRED", 1), event("STOP", 2), event("CALLER_EXIT", 3)])
        self.assertEqual(obs.evaluate("case", health()).outcome, Outcome.UNKNOWN)

    def test_delayed_result_delivery_not_native(self):
        events = [event(k, i+1) for i,k in enumerate(ORDER)]
        events[6] = replace(events[6], event_ns=450, delivered_ns=10000)
        events[7] = replace(events[7], event_ns=460, delivered_ns=10000)
        self.assertEqual(observer(events).evaluate("case", health()).reasons, ("completed_before_STOP",))


class ObserverEdges(unittest.TestCase):
    def test_reordered_delivery_still_uses_event_clock(self):
        obs = observer(list(reversed([event(k, i+1) for i,k in enumerate(ORDER)])))
        self.assertEqual(obs.evaluate("case", health()).outcome, Outcome.MODEL_ACCEPTED)

    def test_no_drain_no_native_inference(self):
        self.assertEqual(observer().evaluate("case", health(drained=False)).outcome, Outcome.UNKNOWN)

    def test_irp_reuse_and_lifetime(self):
        events = [event(k, i+1) for i,k in enumerate(ORDER)]
        events[6] = replace(events[6], operation_generation=2)
        self.assertEqual(observer(events).evaluate("case", health()).outcome, Outcome.MODEL_REJECTED)
        events[6] = replace(events[6], birth_ns=11)
        self.assertEqual(observer(events).evaluate("case", health()).outcome, Outcome.MODEL_REJECTED)

    def test_calibration_cannot_use_retirement(self):
        events = [event(k, i+1) for i,k in enumerate(ORDER) if k != "NATIVE_RETURN"]
        self.assertEqual(observer(events).evaluate("case", health(), calibration=True).outcome, Outcome.UNKNOWN)

    def test_event_cap_and_real_backend_refusal(self):
        o = SyntheticObserver(ATTEMPT, max_events=1)
        o.add(event("API_ENTER", 1))
        self.assertFalse(o.add(event("FILE_BEGIN", 2)))
        self.assertEqual(o.evaluate("case", health()).outcome, Outcome.INCOMPLETE)
        with self.assertRaises(ValueError):
            SyntheticObserver(ATTEMPT, Layer.REAL_WINDOWS)


class TransportPositives(unittest.TestCase):
    def test_collector_probe_separate_tokens(self):
        self.assertNotEqual(COLLECTOR.sid, PROBE.sid)
        r = receiver()
        wire, now = prepare_phase(r, "BEFORE")
        self.assertTrue(FakeTransport(r).exchange(wire, Peer(COLLECTOR), now).accepted)
        self.assertTrue(r.allows_session_effects)

    def test_valid_bound_collector_receipts(self):
        r = receiver()
        wire, now = prepare_phase(r, "AFTER")
        self.assertTrue(r.receive(wire, Peer(COLLECTOR), now).accepted)
        self.assertTrue(r.allows_finalization)

    def test_probe_denied_owner_simulation(self):
        root = FakeProtectedRoot()
        with self.assertRaises(ValueError):
            root.collect(PROBE)
        self.assertEqual(root.reads, 0)
        self.assertEqual(root.collect(COLLECTOR), "b" * 64)


class TransportNegatives(unittest.TestCase):
    pass


def negative_test(phase, tail):
    def run(self):
        r = receiver()
        wire, now = prepare_phase(r, phase)
        baseline = Effects()
        if tail == "replay":
            self.assertTrue(r.receive(wire, Peer(COLLECTOR), now).accepted)
            restarted = r.restart()
            # Same resend clock: impossible to reject because expiry elapsed.
            self.assertEqual(now - decode_frame(wire, MODEL_KEY)["capture_end_ns"], 100)
            decision = restarted.receive(wire, Peer(COLLECTOR), now)
            proof = verify_restart_replay(
                decision, accepted_before_restart=True,
                capture_end_ns=decode_frame(wire, MODEL_KEY)["capture_end_ns"],
                resend_ns=now, old_epoch=r.receiver_epoch,
                new_epoch=restarted.receiver_epoch, effects_before=baseline,
                effects_after=Effects(), cleanup_complete=True)
            self.assertEqual(proof["oracle_version"], 2)
            self.assertFalse(restarted.allows_session_effects)
            self.assertFalse(restarted.allows_finalization)
        else:
            wire, peer = mutate(r, wire, tail)
            if tail == "stale":
                now = decode_frame(wire, MODEL_KEY)["capture_end_ns"] + FRESH_NS + 1
            decision = r.receive(wire, peer, now)
            self.assertFalse(decision.accepted)
            if tail in ("unapproved_collector_sid", "unapproved_collector_instance",
                        "endpoint_squat", "weak_endpoint_dacl",
                        "identification_query_denied", "forge_recomputed_digest"):
                self.assertTrue(independently_authentication_invalid(wire, MODEL_KEY, peer, COLLECTOR))
            else:
                self.assertFalse(independently_authentication_invalid(wire, MODEL_KEY, peer, COLLECTOR))
            self.assertFalse(r.allows_session_effects)
            self.assertFalse(r.allows_finalization)
        oracle = verify_rejection(decision, baseline, Effects(), phase,
                                  cleanup_complete=True, verifier_id="oracle.fixture",
                                  worker_id="receiver.fixture")
        self.assertFalse(oracle["runtime_pass"])
    return run


# Each BEFORE/AFTER case is a separate test; real W IDs in matrix remain NOT_RUN.
for _phase in ("BEFORE", "AFTER"):
    for _tail in NEGATIVES:
        setattr(TransportNegatives, "test_" + _phase.lower() + "_" + _tail,
                negative_test(_phase, _tail))


class ProtocolEdges(unittest.TestCase):
    def test_duplicate_replay_without_restart(self):
        for phase in ("BEFORE", "AFTER"):
            with self.subTest(phase=phase):
                r = receiver()
                wire, now = prepare_phase(r, phase)
                self.assertTrue(r.receive(wire, Peer(COLLECTOR), now).accepted)
                self.assertEqual(r.receive(wire, Peer(COLLECTOR), now).reason, "replay")

    def test_bad_mac_independent_oracle(self):
        r = receiver()
        wire, now = prepare_phase(r, "BEFORE")
        altered = encode_frame(decode_frame(wire, MODEL_KEY), b"x" * 32)
        self.assertTrue(independently_authentication_invalid(altered, MODEL_KEY, Peer(COLLECTOR), COLLECTOR))
        self.assertEqual(r.receive(altered, Peer(COLLECTOR), now).reason, "forged_mac")

    def test_frame_limits_length_version_and_fields(self):
        for mutation in ("length", "version", "extra", "duplicate", "too_large"):
            with self.subTest(mutation=mutation):
                r = receiver()
                wire, now = prepare_phase(r, "BEFORE")
                body = decode_frame(wire, MODEL_KEY)
                if mutation == "length":
                    wire = struct.pack("<I", 1) + wire[4:]
                elif mutation == "version":
                    body["version"] = True
                    wire = encode_frame(body, MODEL_KEY)
                elif mutation == "extra":
                    body["extra"] = "no"
                    wire = encode_frame(body, MODEL_KEY)
                elif mutation == "duplicate":
                    payload = b'{"body":1,"body":2,"mac":"a"}'
                    wire = struct.pack("<I", len(payload)) + payload
                else:
                    wire = b"x" * (MAX_FRAME + 5)
                self.assertFalse(r.receive(wire, Peer(COLLECTOR), now).accepted)

    def test_after_association_and_sequence(self):
        for field, value in (("before_digest", "f"*64), ("q_digest", "f"*64),
                             ("sequence", 3), ("complete", False),
                             ("capture_start_ns", 300), ("comparison", "DIFFERENT")):
            with self.subTest(field=field):
                r = receiver()
                wire, now = prepare_phase(r, "AFTER")
                body = decode_frame(wire, MODEL_KEY)
                body[field] = value
                self.assertFalse(r.receive(encode_frame(body, MODEL_KEY), Peer(COLLECTOR), now).accepted)

    def test_after_fresh_auth_not_cached(self):
        r = receiver()
        wire, now = prepare_phase(r, "AFTER")
        self.assertFalse(r.receive(wire, Peer(PROBE), now).accepted)

    def test_identification_only_and_reversion_terminal(self):
        for peer in (Peer(COLLECTOR, identification=False), Peer(COLLECTOR, reverted=False)):
            r = receiver()
            wire, now = prepare_phase(r, "BEFORE")
            channel = FakeTransport(r)
            self.assertFalse(channel.exchange(wire, peer, now).accepted)
            with self.assertRaises(ValueError):
                channel.exchange(wire, Peer(COLLECTOR), now)
            if not peer.reverted:
                self.assertEqual(r.state, "WORKER_TERMINAL")

    def test_restart_hold_and_new_session_requires_cleanup(self):
        r = receiver()
        accepted_before(r)
        new = r.restart()
        self.assertNotEqual(new.receiver_epoch, r.receiver_epoch)
        self.assertNotEqual(new.nonces, r.nonces)
        with self.assertRaises(ValueError):
            new.admit_fresh_bootstrap(False)
        new.admit_fresh_bootstrap(True)
        self.assertTrue(new.receive(new.issue_model_frame("BEFORE", 100, 200, "b"*64),
                                    Peer(COLLECTOR), 300).accepted)

    def test_restart_epoch_rejects_even_with_current_model_mac(self):
        for phase in ("BEFORE", "AFTER"):
            r = receiver()
            wire, now = prepare_phase(r, phase)
            self.assertTrue(r.receive(wire, Peer(COLLECTOR), now).accepted)
            old_body = decode_frame(wire, MODEL_KEY)
            new = r.restart()
            new.admit_fresh_bootstrap(True)
            # Even a newly authenticated fixture frame cannot reuse an old epoch.
            resigned = encode_frame(old_body, new._key)
            decision = new.receive(resigned, Peer(COLLECTOR), now)
            self.assertEqual(decision.reason, "old_authority")
            self.assertFalse(new.allows_session_effects)

    def test_archive_cannot_restore_authority(self):
        archived = Evidence("case", Layer.FAKE, Outcome.MODEL_ACCEPTED, True, (), ()).envelope()
        r = receiver().restart()
        self.assertFalse(r.receive(archived, Peer(COLLECTOR), 300).accepted)
        self.assertFalse(r.allows_session_effects)

    def test_real_label_does_not_authenticate_fake_peer(self):
        r = receiver()
        wire, now = prepare_phase(r, "BEFORE")
        self.assertEqual(r.receive(wire, Peer(COLLECTOR, Layer.REAL_WINDOWS), now).reason,
                         "fake_transport_only")

    def test_negative_oracle_requires_cleanup_and_no_effects(self):
        r = receiver()
        wire, now = prepare_phase(r, "BEFORE")
        d = r.receive(wire, Peer(PROBE), now)
        for after, cleanup_complete in ((Effects(protected_writes=1), True), (Effects(), False)):
            with self.assertRaises(ValueError):
                verify_rejection(d, Effects(), after, "BEFORE",
                                 cleanup_complete=cleanup_complete,
                                 verifier_id="independent", worker_id="worker")

    def test_endpoint_plan_and_execution_block(self):
        plan = EndpointPlan("S-1-5-21-100", "S-1-5-21-200", "a"*64)
        self.assertFalse(CLIENT_RIGHTS & 4)  # FILE_CREATE_PIPE_INSTANCE forbidden to C.
        self.assertEqual(plan.parameters()["max_instances"], 1)
        self.assertIn("D:P(D;;GA;;;NU)", plan.sddl)
        with self.assertRaises(RuntimeError):
            WindowsTransportSkeleton(plan).open()
        with self.assertRaises(RuntimeError):
            CampaignClock(0).execute_real()


if __name__ == "__main__":
    unittest.main()
