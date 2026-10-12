"""Independent offline oracles consume inputs and effect snapshots, not status strings."""
import hashlib
import hmac
import json
import struct
from dataclasses import dataclass
from .schema import canonical, require, integer


@dataclass(frozen=True)
class Effects:
    protected_writes: int = 0
    payload_admissions: int = 0
    clean_exit: int = 0
    final_after: int = 0
    deletes: int = 0
    next_admissions: int = 0

    def __post_init__(self):
        for value in vars(self).values():
            integer(value, "effect_count")


def independently_authentication_invalid(wire, model_key, actual_peer, approved_peer):
    # Independent computation: does not call Receiver._source/decode_frame.
    # Test FAKE data only; cannot verify an OS token from archived assertions.
    if (actual_peer.layer.value != "FAKE" or not actual_peer.live
            or actual_peer.identity != approved_peer or not actual_peer.endpoint_ok
            or not actual_peer.identification or not actual_peer.query_ok
            or not actual_peer.reverted):
        return True
    try:
        if len(wire) < 5 or struct.unpack("<I", wire[:4])[0] != len(wire) - 4:
            return True
        value = json.loads(wire[4:].decode("utf-8"))
        expected = hmac.new(model_key, canonical(value["body"]), hashlib.sha256).hexdigest()
        return not hmac.compare_digest(expected, value["mac"])
    except (ValueError, TypeError, KeyError, UnicodeError):
        return True


def verify_rejection(decision, before, after, phase, *, cleanup_complete,
                     verifier_id, worker_id):
    require(verifier_id != worker_id, "independent_verifier")
    require(type(before) is Effects and type(after) is Effects, "effect_snapshots")
    require(not decision.accepted, "expected_rejection")
    # Check whole effect ledger equality, including effects outside phase minimum.
    require(before == after, "rejected_frame_effects")
    require(phase in ("BEFORE", "AFTER"), "phase")
    require(cleanup_complete is True, "negative_cleanup_incomplete")
    return {"layer": "FAKE", "oracle": "MODEL_REJECTION_VERIFIED",
            "runtime_pass": False, "verifier_id": verifier_id}


def verify_restart_replay(decision, *, accepted_before_restart, capture_end_ns,
                          resend_ns, old_epoch, new_epoch, effects_before,
                          effects_after, cleanup_complete):
    require(accepted_before_restart is True, "not_previously_accepted")
    require(0 <= resend_ns - capture_end_ns <= 30_000_000_000, "replay_not_still_fresh")
    require(old_epoch != new_epoch, "incarnation_reused")
    require(not decision.accepted and decision.reason in ("forged_mac", "old_authority"),
            "restart_rejection_not_authority")
    require(effects_before == effects_after, "restart_replay_effects")
    require(cleanup_complete is True, "restart_cleanup")
    return {"layer": "FAKE", "oracle_version": 2, "freshness_ns": resend_ns - capture_end_ns,
            "runtime_pass": False}
