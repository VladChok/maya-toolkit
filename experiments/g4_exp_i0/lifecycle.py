"""Owned-resource and STOP policy model; never opens/kills a process."""
from dataclasses import dataclass
from enum import Enum
from threading import RLock
from .schema import Attempt, CleanupEvidence, Layer, integer, require, sha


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
    def __init__(self, session, epoch):
        self.session, self.epoch = session, epoch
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
        self.caller_exits = set()
        self.history = []

    def register(self, attempt, observer_ack):
        require(type(attempt) is Attempt and observer_ack is True, "registration")
        with self.lock:
            require(self.stop_ns is None, "STOP_admission")
            require((attempt.session, attempt.epoch) == (self.session, self.epoch), "epoch")
            require(attempt.attempt_id > max(self.attempts, default=0), "attempt_reuse")
            self.attempts[attempt.attempt_id] = attempt
            self.states[attempt.attempt_id] = State.REGISTERED
            self.owned_processes.add(attempt.caller.key)
            self.authorities.add(attempt.caller.handle_id)
            self.authorities.update(attempt.job_ids)
            self.last_times[attempt.attempt_id] = attempt.admitted_ns
            self.history.append(("register", attempt.attempt_id))

    def transition(self, attempt_id, target, now_ns, accounting_complete=False,
                   native_retirement_complete=False, target_key=None):
        integer(now_ns, "transition_time")
        with self.lock:
            require(attempt_id in self.states and type(target) is State, "transition")
            current = self.states[attempt_id]
            # Late native returns are retained after STOP, never allowed to resume.
            if self.stop_ns is not None and target in (State.ADMITTED, State.OUTSTANDING):
                raise ValueError("STOP_admission")
            require(target in NORMAL.get(current, set()), "state_order")
            require(now_ns >= self.last_times[attempt_id], "time_order")
            if target is State.RETURNED_SUCCESS:
                require(type(target_key) is tuple and len(target_key) == 3, "returned_target")
                self.owned_processes.add(target_key)
                self.authorities.add(target_key[2])
            if target is State.CREATOR_EXIT:
                self.caller_exits.add(self.attempts[attempt_id].caller.key)
            if target in (State.ACCOUNTED, State.SETTLED):
                require(accounting_complete is True, "target_accounting")
            if target is State.RETIRED:
                require(native_retirement_complete is True, "opaque_native_completion")
            if target is State.RETIRE_REQUESTED:
                require(self.stop_ns is not None, "retirement_before_STOP")
                if now_ns > self.stop_ns + 5_000_000_000:
                    self.incomplete = True
                self.retirement_times[attempt_id] = now_ns
            self.states[attempt_id] = target
            self.last_times[attempt_id] = now_ns
            self.history.append((target.value, attempt_id, now_ns))

    def record_late_return(self, attempt_id, success, target_key=None):
        with self.lock:
            require(self.stop_ns is not None and attempt_id in self.states, "late_return")
            require(type(success) is bool, "return_status")
            if success:
                require(type(target_key) is tuple and len(target_key) == 3, "late_target")
                self.owned_processes.add(target_key)
                self.authorities.add(target_key[2])
            self.history.append(("late_return", attempt_id, success, target_key))

    def stop(self, now_ns):
        integer(now_ns, "STOP_time")
        with self.lock:
            if self.stop_ns is None:
                self.stop_ns = now_ns
                for key, state in self.states.items():
                    if state not in (State.SETTLED, State.RETIRED):
                        self.states[key] = State.STOPPED
                self.history.append(("STOP", now_ns))
            # Caller of real adapter must release barrier immediately, outside lock.
            return self.stop_ns

    def record_caller_exit(self, attempt_id, owned_handle_signalled):
        with self.lock:
            require(attempt_id in self.attempts and owned_handle_signalled is True, "caller_exit")
            self.caller_exits.add(self.attempts[attempt_id].caller.key)

    def can_resume(self, attempt_id):
        with self.lock:
            return (self.stop_ns is None and self.states.get(attempt_id) is State.SETTLED
                    and self.attempts[attempt_id].caller.key in self.caller_exits)

    def verify_q(self, proof, now_ns):
        require(type(proof) is CleanupEvidence and proof.layer is Layer.FAKE, "model_cleanup_only")
        integer(now_ns, "q_time")
        with self.lock:
            complete = (
                self.stop_ns is not None and not self.incomplete
                and self.stop_ns <= proof.observed_ns <= now_ns <= self.stop_ns + 10_000_000_000
                and all(s in (State.SETTLED, State.RETIRED) for s in self.states.values())
                and self.owned_processes == set(proof.exited_process_keys)
                and self.authorities == set(proof.closed_authority_ids)
                and self.guards == set(proof.released_guards)
                and self.traces == set(proof.stopped_traces)
                and self.endpoints == set(proof.closed_endpoints)
                and not proof.unknown_resources and proof.drainage_complete
            )
            if not complete:
                self.incomplete = True
                return None
            return sha({"session": self.session, "epoch": self.epoch,
                        "history": [list(x) for x in self.history],
                        "cleanup": {"verifier": proof.verifier_id,
                                    "observed_ns": proof.observed_ns,
                                    "processes": [list(x) for x in sorted(self.owned_processes)]},
                        "layer": "FAKE"})
