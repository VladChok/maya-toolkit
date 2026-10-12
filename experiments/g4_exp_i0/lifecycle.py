"""Owned-resource and STOP policy model; never opens/kills a process."""
from dataclasses import dataclass, asdict
from enum import Enum
from threading import RLock
from .schema import Attempt, CleanupEvidence, Layer, integer, label, digest, require, sha


class State(str, Enum):
    REGISTERED = "REGISTERED"
    ADMITTED = "ADMITTED"
    OUTSTANDING = "OS_CALL_OUTSTANDING"
    RETURNED_SUCCESS = "RETURNED_SUCCESS"
    RETURNED_FAILURE = "RETURNED_FAILURE"
    ACCOUNTED = "ACCOUNTED"
    SETTLED = "SETTLED"
    STOPPED = "STOPPED_OUTSTANDING"
    RETIRE_REQUESTED = "RETIRE_REQUESTED"
    CREATOR_EXIT = "CREATOR_EXIT_OBSERVED"
    RETIRED = "RETIRED_VERIFIED"


NORMAL = {
    State.REGISTERED: {State.ADMITTED},
    State.ADMITTED: {State.OUTSTANDING},
    State.OUTSTANDING: {State.RETURNED_SUCCESS, State.RETURNED_FAILURE},
    State.RETURNED_SUCCESS: {State.ACCOUNTED},
    State.RETURNED_FAILURE: {State.ACCOUNTED},
    State.ACCOUNTED: {State.SETTLED},
    State.STOPPED: {State.RETIRE_REQUESTED},
    State.RETIRE_REQUESTED: {State.CREATOR_EXIT},
    State.CREATOR_EXIT: {State.RETIRED},
}


def _json_tree(value):
    """Normalize internal ledger tuples recursively; strict wire schema stays strict."""
    if isinstance(value, Enum):
        return value.value
    if type(value) is dict:
        return {key: _json_tree(item) for key, item in value.items()}
    if type(value) in (tuple, list):
        return [_json_tree(item) for item in value]
    return value


def _target_key(value):
    require(type(value) is tuple and len(value) == 3, "target_identity")
    integer(value[0], "target_pid", 1)
    integer(value[1], "target_birth", 1)
    label(value[2], "target_handle")
    return value


@dataclass(frozen=True)
class QCertificate:
    digest: str
    verified_ns: int
    independent_verifier: str
    session: str
    epoch: str
    before_digest: str
    ledger_digest: str
    cleanup_digest: str
    layer: Layer = Layer.FAKE

    def __post_init__(self):
        for name in ("digest", "before_digest", "ledger_digest", "cleanup_digest"):
            digest(getattr(self, name), name)
        integer(self.verified_ns, "q_time")
        for name in ("independent_verifier", "session", "epoch"):
            label(getattr(self, name), name)
        require(self.layer is Layer.FAKE, "no_real_Q_adapter")


@dataclass(frozen=True)
class CaseClock:
    t0_ns: int

    def __post_init__(self):
        integer(self.t0_ns, "t0")

    def deadline(self, seconds):
        return self.t0_ns + seconds * 1_000_000_000

    def check(self, now_ns, seconds):
        integer(now_ns, "now")
        require(self.t0_ns <= now_ns <= self.deadline(seconds), "deadline")


class Ledger:
    def __init__(self, session, epoch, before_digest, before_accepted_ns=0):
        label(session, "session")
        label(epoch, "epoch")
        digest(before_digest, "accepted_BEFORE")
        integer(before_accepted_ns, "before_admission_time")
        self.session, self.epoch = session, epoch
        self.before_digest = before_digest
        self.before_accepted_ns = before_accepted_ns
        self.lock = RLock()
        self.attempts = {}
        self.states = {}
        self.owned_processes = set()
        self.authorities = set()
        self.guards = set()
        self.traces = set()
        self.endpoints = set()
        self.stop_ns = None
        self.incomplete = False
        self.retirement_times = {}
        self.last_times = {}
        self.last_event_ns = before_accepted_ns
        self.caller_exits = set()
        self.creation_results = {}
        self.creation_targets = {}
        self.late_successes = set()
        self.accounted_late_targets = set()
        self.history = []
        self.failures = []
        self._certificate = None

    def _latch(self, reason):
        self.incomplete = True
        self._certificate = None
        self.failures.append(reason)

    def _event_time(self, now_ns):
        try:
            integer(now_ns, "event_time")
            require(now_ns >= self.last_event_ns, "global_time_order")
            if self.stop_ns is not None:
                require(now_ns <= self.stop_ns + 10_000_000_000, "STOP_Q_deadline")
        except ValueError as error:
            self._latch(str(error))
            raise

    def _record(self, kind, now_ns, **data):
        self.last_event_ns = now_ns
        self._certificate = None
        self.history.append({"kind": kind, "at_ns": now_ns, **data})

    def register(self, attempt, observer_ack):
        require(type(attempt) is Attempt and observer_ack is True, "registration")
        with self.lock:
            require(self.stop_ns is None and not self.incomplete, "STOP_admission")
            require((attempt.session, attempt.epoch) == (self.session, self.epoch), "epoch")
            require(attempt.attempt_id > max(self.attempts, default=0), "attempt_reuse")
            self._event_time(attempt.admitted_ns)
            self.attempts[attempt.attempt_id] = attempt
            self.states[attempt.attempt_id] = State.REGISTERED
            self.owned_processes.add(attempt.caller.key)
            self.authorities.add(attempt.caller.handle_id)
            self.authorities.update(attempt.job_ids)
            self.last_times[attempt.attempt_id] = attempt.admitted_ns
            self.creation_results[attempt.attempt_id] = None
            self._record("register", attempt.admitted_ns, attempt_id=attempt.attempt_id)

    def _created(self, attempt_id, target_key):
        _target_key(target_key)
        require(target_key != self.attempts[attempt_id].caller.key, "target_is_caller")
        require(target_key[2] not in self.authorities, "target_handle_reused")
        self.creation_results[attempt_id] = True
        self.creation_targets[attempt_id] = target_key
        self.owned_processes.add(target_key)
        self.authorities.add(target_key[2])

    def transition(self, attempt_id, target, now_ns, accounting_complete=False,
                   native_retirement_complete=False, target_key=None):
        with self.lock:
            require(attempt_id in self.states and type(target) is State, "transition")
            current = self.states[attempt_id]
            if self.stop_ns is not None and target in (State.ADMITTED, State.OUTSTANDING):
                raise ValueError("STOP_admission")
            require(target in NORMAL.get(current, set()), "state_order")
            self._event_time(now_ns)
            if target in (State.ACCOUNTED, State.SETTLED):
                require(accounting_complete is True, "target_accounting")
            if target is State.RETIRED:
                require(native_retirement_complete is True, "opaque_native_completion")
                if attempt_id in self.late_successes:
                    require(self.creation_targets[attempt_id] in self.accounted_late_targets,
                            "late_target_unaccounted")
            if target is State.RETURNED_SUCCESS:
                self._created(attempt_id, target_key)
            elif target is State.RETURNED_FAILURE:
                require(target_key is None, "failure_has_target")
                self.creation_results[attempt_id] = False
            elif target is State.CREATOR_EXIT:
                self.caller_exits.add(self.attempts[attempt_id].caller.key)
            elif target is State.RETIRE_REQUESTED:
                require(self.stop_ns is not None, "retirement_before_STOP")
                if now_ns > self.stop_ns + 5_000_000_000:
                    self._latch("retirement_request_deadline")
                self.retirement_times[attempt_id] = now_ns
            self.states[attempt_id] = target
            self.last_times[attempt_id] = now_ns
            self._record(target.value, now_ns, attempt_id=attempt_id, target_key=target_key)

    def record_late_return(self, attempt_id, success, target_key=None, *, now_ns):
        with self.lock:
            require(self.stop_ns is not None and attempt_id in self.states, "late_return")
            require(self.states[attempt_id] in (State.STOPPED, State.RETIRE_REQUESTED,
                                               State.CREATOR_EXIT), "late_return_after_terminal")
            require(type(success) is bool, "return_status")
            require(self.creation_results[attempt_id] is None, "duplicate_return")
            self._event_time(now_ns)
            if success:
                self._created(attempt_id, target_key)
                self.late_successes.add(attempt_id)
            else:
                require(target_key is None, "failure_has_target")
                self.creation_results[attempt_id] = False
            self.last_times[attempt_id] = now_ns
            # Internal tuple is retained; recursive normalization happens at snapshot.
            self._record("late_return", now_ns, attempt_id=attempt_id,
                         success=success, target_key=target_key)

    def account_late_target(self, attempt_id, target_key, now_ns, *,
                            owned_handle_signalled, authority_closed):
        with self.lock:
            require(attempt_id in self.late_successes
                    and target_key == self.creation_targets[attempt_id], "late_target_identity")
            require(owned_handle_signalled is True and authority_closed is True,
                    "late_target_accounting")
            self._event_time(now_ns)
            self.accounted_late_targets.add(target_key)
            self.last_times[attempt_id] = now_ns
            self._record("late_target_accounted", now_ns, attempt_id=attempt_id,
                         target_key=target_key)

    def stop(self, now_ns):
        with self.lock:
            self._event_time(now_ns)
            if self.stop_ns is None:
                self.stop_ns = now_ns
                for key, state in self.states.items():
                    if state not in (State.SETTLED, State.RETIRED):
                        self.states[key] = State.STOPPED
                self._record("STOP", now_ns)
            else:
                self._record("STOP_repeat", now_ns)
            return self.stop_ns

    def record_caller_exit(self, attempt_id, owned_handle_signalled, *, now_ns):
        with self.lock:
            require(attempt_id in self.attempts and owned_handle_signalled is True, "caller_exit")
            self._event_time(now_ns)
            self.caller_exits.add(self.attempts[attempt_id].caller.key)
            self.last_times[attempt_id] = now_ns
            self._record("caller_exit", now_ns, attempt_id=attempt_id)

    def can_resume(self, attempt_id, target_key=None):
        with self.lock:
            associated = self.creation_targets.get(attempt_id)
            return (self.stop_ns is None and not self.incomplete
                    and self.states.get(attempt_id) is State.SETTLED
                    and self.creation_results.get(attempt_id) is True
                    and associated is not None and associated in self.owned_processes
                    and associated[2] in self.authorities
                    and (target_key is None or target_key == associated)
                    and self.attempts[attempt_id].caller.key in self.caller_exits)

    def snapshot(self):
        with self.lock:
            return _json_tree({
                "layer": Layer.FAKE, "session": self.session, "epoch": self.epoch,
                "before_digest": self.before_digest, "before_accepted_ns": self.before_accepted_ns,
                "stop_ns": self.stop_ns, "last_event_ns": self.last_event_ns,
                "incomplete": self.incomplete, "failures": self.failures,
                "attempts": {str(k): asdict(v) for k, v in self.attempts.items()},
                "states": {str(k): v for k, v in self.states.items()},
                "last_times": {str(k): v for k, v in self.last_times.items()},
                "creation_results": {str(k): v for k, v in self.creation_results.items()},
                "creation_targets": {str(k): v for k, v in self.creation_targets.items()},
                "late_successes": sorted(self.late_successes),
                "accounted_late_targets": sorted(self.accounted_late_targets),
                "owned_processes": sorted(self.owned_processes),
                "caller_exits": sorted(self.caller_exits), "authorities": sorted(self.authorities),
                "guards": sorted(self.guards), "traces": sorted(self.traces),
                "endpoints": sorted(self.endpoints), "history": self.history})

    def snapshot_digest(self):
        return sha(self.snapshot())

    def _cleanup_matches(self, proof):
        return (self.owned_processes == set(proof.exited_process_keys)
                and self.authorities == set(proof.closed_authority_ids)
                and self.guards == set(proof.released_guards)
                and self.traces == set(proof.stopped_traces)
                and self.endpoints == set(proof.closed_endpoints)
                and not proof.unknown_resources and proof.drainage_complete)

    def verify_q(self, proof, now_ns):
        with self.lock:
            if (type(proof) is not CleanupEvidence or proof.layer is not Layer.FAKE
                    or type(now_ns) is not int or now_ns < 0):
                self._latch("model_cleanup_or_clock")
                return None
            complete = (
                self.stop_ns is not None and not self.incomplete
                and self.before_accepted_ns <= self.stop_ns <= self.last_event_ns
                <= proof.observed_ns <= now_ns <= self.stop_ns + 10_000_000_000
                and all(t <= proof.observed_ns for t in self.last_times.values())
                and all(s in (State.SETTLED, State.RETIRED) for s in self.states.values())
                and all(a.caller.key in self.caller_exits for a in self.attempts.values())
                and all(self.creation_targets[k] in self.accounted_late_targets
                        for k in self.late_successes)
                and self._cleanup_matches(proof))
            if not complete:
                self._latch("Q_incomplete_or_chronology")
                return None
            cleanup_digest = sha(_json_tree(asdict(proof)))
            # Q verification is part of the shared monotonic timeline, including
            # subsequent cleanup observations and mutations. Record it before
            # hashing so the live certificate binds the advanced boundary.
            self._record("Q_verified", now_ns, cleanup_observed_ns=proof.observed_ns,
                         cleanup_digest=cleanup_digest)
            ledger_digest = self.snapshot_digest()
            body = {"layer": "FAKE", "session": self.session, "epoch": self.epoch,
                    "before_digest": self.before_digest, "ledger_digest": ledger_digest,
                    "cleanup_digest": cleanup_digest, "verified_ns": now_ns,
                    "independent_verifier": proof.verifier_id}
            certificate = QCertificate(sha(body), now_ns, proof.verifier_id, self.session,
                                       self.epoch, self.before_digest, ledger_digest, cleanup_digest)
            self._certificate = certificate
            return certificate

    def certificate_matches(self, certificate):
        """Live model issuance and unchanged terminal ledger; archive fields alone fail."""
        with self.lock:
            return (type(certificate) is QCertificate and certificate is self._certificate
                    and not self.incomplete and certificate.layer is Layer.FAKE
                    and (certificate.session, certificate.epoch, certificate.before_digest)
                    == (self.session, self.epoch, self.before_digest)
                    and certificate.verified_ns >= self.last_event_ns
                    and certificate.ledger_digest == self.snapshot_digest())
