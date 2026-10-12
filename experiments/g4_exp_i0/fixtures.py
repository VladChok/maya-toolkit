"""Deterministic offline fixtures, never real Windows credentials or processes."""
from dataclasses import replace, asdict
from .schema import ProcessIdentity, Attempt, CleanupEvidence, Layer, PINS, sha, require
from .protocol import Binding, Receiver, Peer, QCertificate, encode_frame, decode_frame

MODEL_KEY = b"FAKE-ONLY-FIXTURE-KEY-000000000000"
COLLECTOR = ProcessIdentity(200, 10, "c" * 64, "C.handle", "fixture:C", "C.logon", 1)
PROBE = ProcessIdentity(100, 10, "p".encode().hex() * 32, "P.handle", "fixture:P", "P.logon", 1)
BINDING = Binding("fixture.session", "G4-EXP-I0", "fixture.host", "local-fixture",
                  "a" * 64, sha(PINS), sha(asdict(PROBE)))
ATTEMPT = Attempt(BINDING.session, "fixture.epoch", 1, PROBE, 300, 10,
                  "fixture.volume:file", "e" * 64, ("Creator.Job", "Payload.Job"), 0)

NEGATIVES = (
    "unapproved_collector_sid", "unapproved_collector_instance", "endpoint_squat",
    "weak_endpoint_dacl", "identification_query_denied", "forge_recomputed_digest",
    "altered_root_recomputed_digest_authenticated", "replay", "stale", "wrong_session",
    "wrong_epoch", "wrong_probe_token", "wrong_root", "wrong_pins", "wrong_nonce", "wrong_host",
)


def receiver():
    return Receiver(BINDING, COLLECTOR, MODEL_KEY)


def accepted_before(r):
    wire = r.issue_model_frame("BEFORE", 100, 200, "b" * 64)
    require(r.receive(wire, Peer(COLLECTOR), 300).accepted, "fixture_before")
    return wire


def prepare_phase(r, phase):
    if phase == "AFTER":
        accepted_before(r)
        # Explicit benign empty owned domain, created only after this BEFORE.
        r.ledger.stop(350)
        proof = CleanupEvidence(Layer.FAKE, "independent.fixture.guardian", "fixture.receiver",
                                400, (), (), (), (), (), (), True)
        certificate = r.ledger.verify_q(proof, 400)
        require(certificate is not None, "fixture_Q")
        r.bind_q(certificate, 400)
        return r.issue_model_frame("AFTER", 500, 600, "b" * 64), 700
    return r.issue_model_frame("BEFORE", 100, 200, "b" * 64), 300


def mutate(r, wire, tail):
    body = decode_frame(wire, MODEL_KEY)
    peer = Peer(COLLECTOR)
    if tail == "unapproved_collector_sid":
        peer = replace(peer, identity=replace(COLLECTOR, sid=PROBE.sid))
    elif tail == "unapproved_collector_instance":
        peer = replace(peer, identity=replace(COLLECTOR, birth_ns=11, handle_id="other.handle"))
    elif tail in ("endpoint_squat", "weak_endpoint_dacl"):
        # Policy simulation only, no actual pipe collision or DACL observation.
        peer = replace(peer, endpoint_ok=False)
    elif tail == "identification_query_denied":
        peer = replace(peer, query_ok=False)
    elif tail == "forge_recomputed_digest":
        body["ledger_digest"] = "f" * 64
        peer = Peer(PROBE)  # Claimed digest/MAC does not repair actual model identity.
    elif tail in ("wrong_root", "altered_root_recomputed_digest_authenticated"):
        body["binding"]["root_digest"] = "f" * 64
    elif tail == "wrong_session":
        body["binding"]["session"] = "other.session"
    elif tail == "wrong_epoch":
        body["receiver_epoch"] = "f" * 64
    elif tail == "wrong_probe_token":
        body["binding"]["probe_token_digest"] = "f" * 64
    elif tail == "wrong_pins":
        body["binding"]["pins_digest"] = "f" * 64
    elif tail == "wrong_nonce":
        body["nonce"] = "f" * 64
    elif tail == "wrong_host":
        body["binding"]["host"] = "other.host"
    elif tail not in ("stale", "replay"):
        raise ValueError("unknown_fixture")
    return encode_frame(body, MODEL_KEY), peer


class FakeProtectedRoot:
    """Policy-only access oracle, no Windows ACL claim."""
    def __init__(self):
        self.reads = 0

    def collect(self, identity):
        require(identity == COLLECTOR, "model_owner_read_denied")
        self.reads += 1
        return "b" * 64
