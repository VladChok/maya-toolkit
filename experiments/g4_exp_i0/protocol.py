"""FAKE transport authentication model. HMAC is not Windows identity evidence."""
from dataclasses import dataclass, asdict
import hashlib
import hmac
import secrets
import re
import struct
from threading import RLock
from .lifecycle import Ledger, QCertificate
from .schema import (Layer, MAX_FRAME, FRESH_NS, canonical, strict_json, fields,
                     require, integer, label, digest, sha, ProcessIdentity)


@dataclass(frozen=True)
class Binding:
    session: str
    stage: str
    host: str
    namespace: str
    root_digest: str
    pins_digest: str
    probe_token_digest: str

    def __post_init__(self):
        for name in ("session", "stage", "host", "namespace"):
            label(getattr(self, name), name)
        require(self.namespace == "local-fixture", "no_crosshost_authority")
        for name in ("root_digest", "pins_digest", "probe_token_digest"):
            digest(getattr(self, name), name)


@dataclass(frozen=True)
class Peer:
    identity: ProcessIdentity
    layer: Layer = Layer.FAKE
    identification: bool = True
    query_ok: bool = True
    reverted: bool = True
    endpoint_ok: bool = True
    live: bool = True

    def __post_init__(self):
        require(type(self.identity) is ProcessIdentity and type(self.layer) is Layer, "peer")
        for flag in ("identification", "query_ok", "reverted", "endpoint_ok", "live"):
            require(type(getattr(self, flag)) is bool, flag)


@dataclass(frozen=True)
class Decision:
    accepted: bool
    reason: str
    phase: str
    frame_digest: str = ""

    def __post_init__(self):
        require(type(self.accepted) is bool and self.phase in ("BEFORE", "AFTER", "UNKNOWN"), "decision")
        label(self.reason, "reason")


FRAME_FIELDS = {"version", "kind", "binding", "receiver_epoch", "nonce", "sequence",
                "capture_start_ns", "capture_end_ns", "ledger_digest", "complete",
                "before_digest", "q_digest", "comparison"}


def encode_frame(body, key):
    raw = canonical(body)
    require(type(key) is bytes and len(key) >= 32, "model_key")
    payload = canonical({"body": body, "mac": hmac.new(key, raw, hashlib.sha256).hexdigest()})
    require(len(payload) <= MAX_FRAME, "frame_size")
    return struct.pack("<I", len(payload)) + payload


def decode_frame(wire, key):
    require(type(wire) is bytes and 4 < len(wire) <= MAX_FRAME + 4, "wire_size")
    require(struct.unpack("<I", wire[:4])[0] == len(wire) - 4, "frame_length")
    obj = strict_json(wire[4:])
    fields(obj, {"body", "mac"})
    digest(obj["mac"], "mac")
    expected = hmac.new(key, canonical(obj["body"]), hashlib.sha256).hexdigest()
    require(hmac.compare_digest(expected, obj["mac"]), "forged_mac")
    fields(obj["body"], FRAME_FIELDS)
    return obj["body"]


class Receiver:
    """Fresh construction/restart invalidates all old authority, never restores archive.

    The model is intentionally FAKE only. A receiver restart is a new in-memory
    incarnation. The future real pipe receiver must prove process restart,
    trusted bootstrap pinning and independent retirement of the previous actors.
    """
    def __init__(self, binding, collector, key=None, *, bootstrap_admitted=True):
        require(type(binding) is Binding and type(collector) is ProcessIdentity, "bootstrap")
        require(type(bootstrap_admitted) is bool, "bootstrap_admission")
        self.binding, self.collector = binding, collector
        self._key = secrets.token_bytes(32) if key is None else key
        require(type(self._key) is bytes and len(self._key) >= 32, "model_key")
        self.receiver_epoch = secrets.token_hex(32)
        self.nonces = {"BEFORE": secrets.token_hex(32), "AFTER": secrets.token_hex(32)}
        self.state = "WAIT_BEFORE" if bootstrap_admitted else "RESTART_HOLD"
        self.last_sequence = 0
        self.consumed = set()
        self.before_digest = ""
        self.before_accepted_ns = None
        self._ledger = None
        self.q = None
        self.history = []
        self.lock = RLock()
        self.stopped = False

    def issue_model_frame(self, kind, capture_start_ns, capture_end_ns,
                          ledger_digest, *, sequence=None, comparison="MATCH"):
        # Fixture encoder, not an external collector or source-authentication API.
        require(kind in ("BEFORE", "AFTER"), "phase")
        body = {"version": 1, "kind": kind, "binding": asdict(self.binding),
                "receiver_epoch": self.receiver_epoch, "nonce": self.nonces[kind],
                "sequence": (1 if kind == "BEFORE" else 2) if sequence is None else sequence,
                "capture_start_ns": capture_start_ns, "capture_end_ns": capture_end_ns,
                "ledger_digest": ledger_digest, "complete": True,
                "before_digest": "" if kind == "BEFORE" else self.before_digest,
                "q_digest": "" if kind == "BEFORE" or self.q is None else self.q.digest,
                "comparison": "NOT_APPLICABLE" if kind == "BEFORE" else comparison}
        return encode_frame(body, self._key)

    def restart(self):
        with self.lock:
            self.stopped = True
            self.state = "RESTARTED"
            self.history.append(("restart", self.receiver_epoch))
            # New key/epoch/nonces. No permissive authority recovered from JSON.
            # Old resources must be externally settled before a new bootstrap.
            return Receiver(self.binding, self.collector, bootstrap_admitted=False)

    def admit_fresh_bootstrap(self, prior_cleanup_complete):
        with self.lock:
            require(self.state == "RESTART_HOLD" and prior_cleanup_complete is True,
                    "restart_cleanup_required")
            self.state = "WAIT_BEFORE"

    @property
    def ledger(self):
        """The one live FAKE ledger allocated for this accepted BEFORE."""
        return self._ledger

    def _q_still_valid(self):
        return (self.q is not None and self._ledger is not None
                and self._ledger.certificate_matches(self.q)
                and (self.q.session, self.q.epoch, self.q.before_digest)
                == (self.binding.session, self.receiver_epoch, self.before_digest)
                and self.before_accepted_ns <= self.q.verified_ns)

    def bind_q(self, certificate, now_ns):
        with self.lock:
            try:
                integer(now_ns, "q_bind_clock")
                require(self.state == "BEFORE_ACCEPTED" and not self.stopped, "q_state")
                require(type(certificate) is QCertificate, "q_certificate")
                require(self.before_accepted_ns <= certificate.verified_ns <= now_ns,
                        "Q_BEFORE_chronology")
                require((certificate.session, certificate.epoch, certificate.before_digest)
                        == (self.binding.session, self.receiver_epoch, self.before_digest),
                        "Q_session_binding")
                require(self._ledger is not None
                        and self._ledger.certificate_matches(certificate), "Q_terminal_ledger")
                self.q = certificate
            except ValueError:
                self.q = None
                self.stopped = True
                self.state = "INCOMPLETE"
                raise

    def _source(self, peer):
        require(type(peer) is Peer and peer.layer is Layer.FAKE, "fake_transport_only")
        require(peer.endpoint_ok, "endpoint_security")
        require(peer.live and peer.identity == self.collector, "source_instance")
        require(peer.identification and peer.query_ok, "identification_denied")
        require(peer.reverted, "reversion_failed")

    def receive(self, wire, peer, now_ns):
        integer(now_ns, "receive_clock")
        with self.lock:
            phase = "UNKNOWN"
            try:
                # Fully read frame -> fresh source check -> checked reversion -> parse.
                self._source(peer)
                body = decode_frame(wire, self._key)
                phase = body["kind"]
                require(phase in ("BEFORE", "AFTER"), "phase")
                require(body["version"] == 1 and type(body["version"]) is int, "version")
                require(body["receiver_epoch"] == self.receiver_epoch, "old_authority")
                require(not self.stopped, "STOP")
                require(body["binding"] == asdict(self.binding), "binding")
                require(type(body["complete"]) is bool and body["complete"], "incomplete_capture")
                digest(body["ledger_digest"], "ledger_digest")
                integer(body["sequence"], "sequence", 1)
                digest(body["nonce"], "nonce")
                receipt_digest = sha(body)
                require(receipt_digest not in self.consumed
                        and body["sequence"] > self.last_sequence, "replay")
                require(body["nonce"] == self.nonces[phase], "nonce_binding")
                start = integer(body["capture_start_ns"], "capture_start")
                end = integer(body["capture_end_ns"], "capture_end")
                require(start <= end <= now_ns, "capture_clock")
                require(now_ns - end <= FRESH_NS, "stale")
                if phase == "BEFORE":
                    require(self.state == "WAIT_BEFORE" and body["sequence"] == 1, "before_state")
                    require(body["before_digest"] == body["q_digest"] == ""
                            and body["comparison"] == "NOT_APPLICABLE", "before_association")
                    self.before_digest = receipt_digest
                    self.before_accepted_ns = now_ns
                    self._ledger = Ledger(self.binding.session, self.receiver_epoch,
                                          receipt_digest, before_accepted_ns=now_ns)
                    self.state = "BEFORE_ACCEPTED"
                else:
                    require(self.state == "BEFORE_ACCEPTED" and self._q_still_valid(), "q_required")
                    require(body["sequence"] == 2, "sequence_gap")
                    require(body["before_digest"] == self.before_digest
                            and body["q_digest"] == self.q.digest, "after_association")
                    require(self.q.verified_ns <= start
                            and start - self.q.verified_ns <= FRESH_NS, "after_capture_before_q")
                    require(body["comparison"] == "MATCH", "comparison")
                    self.state = "AFTER_ACCEPTED"
                self.consumed.add(receipt_digest)
                self.last_sequence = body["sequence"]
                decision = Decision(True, "model_accepted", phase, receipt_digest)
            except (ValueError, UnicodeError, KeyError, TypeError, RecursionError) as error:
                self.stopped = True
                self.state = "INCOMPLETE"
                reason = str(error) if isinstance(error, ValueError) else "malformed_frame"
                if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", reason):
                    reason = "malformed_frame"
                if reason == "reversion_failed":
                    # Permanent model worker death; real worker must exit externally.
                    self.state = "WORKER_TERMINAL"
                decision = Decision(False, reason, phase if phase in ("BEFORE", "AFTER") else "UNKNOWN")
            self.history.append(decision)
            return decision

    @property
    def allows_session_effects(self):
        return (not self.stopped and self.state == "BEFORE_ACCEPTED"
                and self._ledger is not None and self._ledger.stop_ns is None
                and not self._ledger.incomplete)

    @property
    def allows_finalization(self):
        return (not self.stopped and self.state == "AFTER_ACCEPTED"
                and self._q_still_valid())
