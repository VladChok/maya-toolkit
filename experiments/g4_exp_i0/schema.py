"""Strict shared model/evidence types. Labels are provenance, never authority."""
from dataclasses import dataclass, asdict
from enum import Enum
import hashlib
import json
import re

SPEC_SHA = "e5931f7dc979d8cebb93bb1e24cb839c5f6b6b9a"
CONTRACT_SHA = "a2dd10c2ec631950e213e8f42476abd62f12bf7b"
REVIEW_SHA = "a8c00d864dd98e3f2fca60eca27aca0a565d97dd"
MAX_FRAME = 65536
FRESH_NS = 30_000_000_000
PINS = {"spec": SPEC_SHA, "contract": CONTRACT_SHA, "review": REVIEW_SHA}


class Layer(str, Enum):
    FAKE = "FAKE"
    SYNTHETIC = "SYNTHETIC"
    REAL_WINDOWS = "REAL_WINDOWS"


class Outcome(str, Enum):
    NOT_RUN = "NOT_RUN"
    BLOCKED = "BLOCKED"
    UNKNOWN = "UNKNOWN"
    INCOMPLETE = "INCOMPLETE"
    MODEL_ACCEPTED = "MODEL_ACCEPTED"
    MODEL_REJECTED = "MODEL_REJECTED"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def integer(value, name, minimum=0):
    require(type(value) is int and value >= minimum, name)
    return value


def label(value, name):
    require(type(value) is str and bool(re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", value)), name)
    return value


def digest(value, name="digest"):
    require(type(value) is str and bool(re.fullmatch(r"[0-9a-f]{64}", value)), name)
    return value


def canonical(value):
    # No floats, NaN, arbitrary objects or ambiguous map keys.
    def walk(v):
        if type(v) is dict:
            require(all(type(k) is str for k in v), "map_keys")
            for x in v.values():
                walk(x)
        elif type(v) is list:
            for x in v:
                walk(x)
        else:
            require(type(v) in (str, int, bool, type(None)), "canonical_type")
    walk(value)
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def sha(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def strict_json(raw, cap=MAX_FRAME):
    require(type(raw) is bytes and 0 < len(raw) <= cap, "json_size")
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate_key")
            result[key] = value
        return result
    def invalid(_):
        raise ValueError("json_constant")
    value = json.loads(raw.decode("utf-8", errors="strict"),
                       object_pairs_hook=pairs, parse_constant=invalid)
    require(canonical(value) == raw, "noncanonical_json")
    return value


def fields(value, expected):
    require(type(value) is dict and set(value) == set(expected), "fields")


@dataclass(frozen=True)
class ProcessIdentity:
    pid: int
    birth_ns: int
    image_sha256: str
    handle_id: str
    sid: str
    logon_id: str
    windows_session: int

    def __post_init__(self):
        integer(self.pid, "pid", 1)
        integer(self.birth_ns, "birth", 1)
        digest(self.image_sha256, "image")
        label(self.handle_id, "retained_handle")
        label(self.sid, "sid")
        label(self.logon_id, "logon")
        integer(self.windows_session, "windows_session")

    @property
    def key(self):
        return (self.pid, self.birth_ns, self.handle_id)


@dataclass(frozen=True)
class Attempt:
    session: str
    epoch: str
    attempt_id: int
    caller: ProcessIdentity
    tid: int
    thread_birth_ns: int
    target_file: str
    target_sha256: str
    job_ids: tuple
    admitted_ns: int

    def __post_init__(self):
        label(self.session, "session")
        label(self.epoch, "epoch")
        integer(self.attempt_id, "attempt_id", 1)
        require(type(self.caller) is ProcessIdentity, "caller")
        integer(self.tid, "tid", 1)
        integer(self.thread_birth_ns, "thread_birth", 1)
        label(self.target_file, "volume_file_identity")
        digest(self.target_sha256, "target_hash")
        require(type(self.job_ids) is tuple and len(self.job_ids) >= 1
                and len(set(self.job_ids)) == len(self.job_ids), "jobs")
        for job in self.job_ids:
            label(job, "job")
        integer(self.admitted_ns, "admitted")


@dataclass(frozen=True)
class CleanupEvidence:
    layer: Layer
    verifier_id: str
    subject_id: str
    observed_ns: int
    exited_process_keys: tuple
    closed_authority_ids: tuple
    released_guards: tuple
    stopped_traces: tuple
    closed_endpoints: tuple
    unknown_resources: tuple
    drainage_complete: bool

    def __post_init__(self):
        require(type(self.layer) is Layer, "cleanup_layer")
        label(self.verifier_id, "verifier")
        label(self.subject_id, "subject")
        require(self.verifier_id != self.subject_id, "independent_verifier")
        integer(self.observed_ns, "cleanup_time")
        for value in (self.exited_process_keys, self.closed_authority_ids,
                      self.released_guards, self.stopped_traces,
                      self.closed_endpoints, self.unknown_resources):
            require(type(value) is tuple and len(set(value)) == len(value), "cleanup_set")
        require(type(self.drainage_complete) is bool, "drainage")


@dataclass(frozen=True)
class Evidence:
    case_id: str
    layer: Layer
    outcome: Outcome
    executed: bool
    reasons: tuple
    records: tuple

    def __post_init__(self):
        label(self.case_id, "case_id")
        require(type(self.layer) is Layer and type(self.outcome) is Outcome, "evidence_enums")
        require(type(self.executed) is bool, "executed")
        require(self.executed or self.outcome in (Outcome.NOT_RUN, Outcome.BLOCKED), "no_execution_claim")
        require(type(self.reasons) is tuple and type(self.records) is tuple, "evidence_lists")
        require(len(self.reasons) <= 64 and len(self.records) <= 4096, "evidence_record_cap")
        for reason in self.reasons:
            label(reason, "reason")
        require(self.layer is not Layer.REAL_WINDOWS or self.outcome not in
                (Outcome.MODEL_ACCEPTED, Outcome.MODEL_REJECTED), "model_not_windows")

    def envelope(self):
        # Digest is integrity only. No key, nonce or token dump; no authority import path.
        body = {"version": 1, "pins": PINS, "case_id": self.case_id,
                "layer": self.layer.value, "outcome": self.outcome.value,
                "executed": self.executed, "reasons": list(self.reasons),
                "records": list(self.records), "authority_on_import": False}
        raw = canonical({"body": body, "sha256": sha(body)})
        require(len(raw) <= MAX_FRAME, "model_evidence_cap")
        return raw
