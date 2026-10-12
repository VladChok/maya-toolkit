"""Synthetic observer skeleton. It cannot certify native pending."""
from dataclasses import dataclass
from .schema import Attempt, Layer, Outcome, integer, label, require, Evidence

KINDS = {"GUARD_ACQUIRED", "API_ENTER", "FILE_BEGIN", "OPLOCK_BREAK", "STOP",
         "GUARD_RELEASED", "OP_END", "NATIVE_RETURN", "CALLER_EXIT"}

@dataclass(frozen=True)
class Event:
    kind: str
    event_ns: int
    delivered_ns: int
    attempt_id: int
    pid: int
    birth_ns: int
    tid: int
    thread_birth_ns: int
    file_identity: str
    irp: str
    operation_generation: int
    trace_id: str
    ack_required: bool = False

    def __post_init__(self):
        require(self.kind in KINDS, "event_kind")
        for name in ("event_ns", "delivered_ns", "operation_generation"):
            integer(getattr(self, name), name)
        require(self.delivered_ns >= self.event_ns, "delivery_clock")
        for name in ("attempt_id", "pid", "birth_ns", "tid", "thread_birth_ns"):
            integer(getattr(self, name), name, 1)
        for name in ("file_identity", "irp", "trace_id"):
            label(getattr(self, name), name)
        require(type(self.ack_required) is bool, "ack_required")

@dataclass(frozen=True)
class Health:
    layer: Layer
    observer_id: str
    trace_id: str
    alive: bool
    trace_owned: bool
    collision: bool
    loss_count: int
    drained: bool
    clock_calibrated: bool
    schema_pinned: bool
    audited_single_call: bool
    no_intervening_read: bool
    target_accounted: bool
    cleanup_complete: bool

    def __post_init__(self):
        require(type(self.layer) is Layer, "health_layer")
        label(self.observer_id, "observer")
        label(self.trace_id, "trace")
        integer(self.loss_count, "loss")
        for name in ("alive", "trace_owned", "collision", "drained", "clock_calibrated",
                     "schema_pinned", "audited_single_call", "no_intervening_read",
                     "target_accounted", "cleanup_complete"):
            require(type(getattr(self, name)) is bool, name)

class SyntheticObserver:
    """No ETW session, oplock, process spawning or native API instrumentation."""
    def __init__(self, attempt, layer=Layer.SYNTHETIC, max_events=4096):
        require(type(attempt) is Attempt, "attempt")
        require(layer in (Layer.FAKE, Layer.SYNTHETIC), "no_real_observer_backend")
        integer(max_events, "event_cap", 1)
        require(max_events <= 4096, "event_cap")
        self.attempt, self.layer, self.max_events = attempt, layer, max_events
        self.events = []
        self.overflow = False

    def add(self, event):
        require(type(event) is Event, "event")
        if len(self.events) == self.max_events:
            self.overflow = True
            return False
        self.events.append(event)
        return True

    def evaluate(self, case_id, health, *, calibration=False):
        require(type(health) is Health and health.layer is self.layer, "health_provenance")
        a = self.attempt
        def result(outcome, reason):
            return Evidence(case_id, self.layer, outcome, True, (reason,),
                            ({"native_pending_proven": False, "event_count": len(self.events),
                              "loss_count": health.loss_count, "drained": health.drained,
                              "calibration": calibration},))
        if (self.overflow or health.loss_count or not health.alive
                or not health.trace_owned or health.collision or not health.cleanup_complete):
            return result(Outcome.INCOMPLETE, "observer_or_cleanup_failure")
        if not (health.drained and health.clock_calibrated and health.schema_pinned
                and health.audited_single_call and health.no_intervening_read):
            return result(Outcome.UNKNOWN, "observation_incomplete")
        # Delivery order is not causality. Reevaluate the complete drained ledger.
        events = sorted(self.events, key=lambda x: x.event_ns)
        by_kind = {}
        for e in events:
            if (e.attempt_id, e.pid, e.birth_ns, e.tid, e.thread_birth_ns,
                    e.file_identity, e.trace_id) != (
                    a.attempt_id, a.caller.pid, a.caller.birth_ns, a.tid,
                    a.thread_birth_ns, a.target_file, health.trace_id):
                return result(Outcome.MODEL_REJECTED, "foreign_lifetime_thread_or_target")
            if e.kind in by_kind:
                return result(Outcome.UNKNOWN, "duplicate_or_reused_operation")
            by_kind[e.kind] = e
        if not KINDS <= set(by_kind):
            return result(Outcome.UNKNOWN, "missing_required_event")
        t = {k: v.event_ns for k, v in by_kind.items()}
        begin, end = by_kind["FILE_BEGIN"], by_kind["OP_END"]
        if (begin.irp, begin.operation_generation) != (end.irp, end.operation_generation):
            return result(Outcome.MODEL_REJECTED, "irp_generation_mismatch")
        if t["OP_END"] <= t["STOP"] or t["NATIVE_RETURN"] <= t["STOP"]:
            return result(Outcome.MODEL_REJECTED, "completed_before_STOP")
        if not by_kind["OPLOCK_BREAK"].ack_required:
            return result(Outcome.MODEL_REJECTED, "ACK_REQUIRED_missing")
        valid = (a.admitted_ns <= t["GUARD_ACQUIRED"] <= t["API_ENTER"]
                 <= t["FILE_BEGIN"] <= t["OPLOCK_BREAK"] < t["STOP"]
                 <= t["GUARD_RELEASED"] <= t["OP_END"] <= t["NATIVE_RETURN"]
                 <= t["CALLER_EXIT"])
        if not valid:
            return result(Outcome.MODEL_REJECTED, "causal_chain_invalid")
        # No creator retirement substitute for calibration.
        if not health.target_accounted:
            return result(Outcome.INCOMPLETE, "target_accounting_missing")
        return result(Outcome.MODEL_ACCEPTED, "synthetic_chain_consistent_native_NOT_PROVEN")
