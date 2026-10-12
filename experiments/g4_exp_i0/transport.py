"""Local transport skeleton. Real Windows execution is intentionally blocked."""
from threading import RLock
from .schema import MAX_FRAME, require
from .protocol import Receiver, Peer
from .windows import EndpointPlan

class FakeTransport:
    layer = "FAKE"

    def __init__(self, receiver):
        require(type(receiver) is Receiver, "receiver")
        self.receiver = receiver
        self.lock = RLock()
        self.terminal = False
        self.message_count = 0

    def exchange(self, wire, peer, now_ns):
        # No blocking I/O. Model serialized last-message identity and reversion.
        require(type(wire) is bytes and len(wire) <= MAX_FRAME + 4, "bounded_read")
        require(type(peer) is Peer, "peer")
        with self.lock:
            require(not self.terminal, "worker_terminal")
            self.message_count += 1
            decision = self.receiver.receive(wire, peer, now_ns)
            if self.receiver.stopped:
                self.terminal = True
            return decision

class WindowsTransportSkeleton:
    """Reviewable endpoint plan; no native ABI or token operations implemented."""
    def __init__(self, plan):
        require(type(plan) is EndpointPlan, "endpoint_plan")
        self.plan = plan

    def prepare(self):
        return {"endpoint": self.plan.parameters(),
                "read_order": ["bounded_full_message", "kernel_client_PID",
                               "retained_live_birth_image", "impersonate_last_message",
                               "TOKEN_QUERY_identification_SID_logon_session",
                               "checked_RevertToSelf", "canonical_frame_and_bindings"],
                "reciprocal_check_before_send": ["kernel_server_PID", "retained_live_birth_image",
                                                 "actual_owner_and_exact_protected_DACL"],
                "reversion_failure": "worker_terminal_external_actor_verifies_exit",
                "restart_policy": "invalidate_all_old_authority_fresh_key_epoch_nonces",
                "archive_import": "NO_AUTHORITY",
                "state": "BLOCKED_REAL_BACKEND"}

    def open(self):
        raise RuntimeError("Windows transport execution not implemented or authorized")
