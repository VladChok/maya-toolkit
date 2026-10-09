"""Synthetic-only typed metadata intake; no filesystem walk or database write.

Hashes use SHA256(domain || framed scalar sequence). Receipt and candidate
domains remain v1; the content domain is
``toolvault.synthetic-intake.v2\0content\0``. The v2 content hash is not
interchangeable with a v1 content hash. Each scalar is framed by an
8-byte unsigned big-endian length. A string is b"S" plus strict UTF-8, an
integer is b"I" plus canonical ASCII decimal, and None is b"N". Collection
counts are framed integers. Receipt field order: source_id, root_id,
operation_id, expected_parent_id, producer_kind, policy_version,
generation_provenance_id, provenance count then input-order provenance
(provenance_id, scope, source_id, root_id, origin_kind, local_ref_id,
observed_at, trust_level), observation count then input-order observations
(observation_id, ordinal, source_id, root_id, relative_path, kind,
volume_serial, file_id, size_bytes, mtime_ticks, source_provenance_id).
Content v2 field order: source_id, root_id, producer_kind, policy_version,
generation_provenance_id, all provenance count then provenance sorted by ID
(provenance_id, scope, origin_kind, local_ref_id, observed_at, trust_level), observation
count then observations sorted by (relative_path, kind, volume_serial,
file_id), each (relative_path, kind, volume_serial, file_id, size_bytes,
mtime_ticks, source_provenance_id). All provenance values projected to Registry
v1 are semantic, including SOURCE observed_at and GENERATION provenance.
Provenance input order, operation ID, expected parent, observation IDs and
ordinals are audit-only and affect the receipt, not content.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import PurePosixPath
from typing import Mapping

from toolvault.core.contracts import ID

MAX_OBSERVATIONS = 25_000
MAX_ENVELOPE_BYTES = 32 * 1024 * 1024
FILETIME_UNIX_EPOCH = 116444736000000000
MAX_SQLITE_INTEGER = (1 << 63) - 1
POLICY_VERSION = "synthetic-v1"
_HEX_ID = re.compile(r"[0-9a-f]{32}\Z")
_TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z")
_DEVICES = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
_DEVICES.update(f"{stem}{number}" for stem in ("COM", "LPT") for number in range(1, 10))
_FORBIDDEN = set('<>:"\\|?*')
_DOMAINS = {
    "receipt": b"toolvault.synthetic-intake.v1\0receipt\0",
    "content": b"toolvault.synthetic-intake.v2\0content\0",
    "candidate": b"toolvault.synthetic-intake.v1\0candidate\0",
}


class IntakeError(ValueError):
    """Rejected synthetic intake contract."""


_VALIDATION_TOKEN = object()


def _mapping(value: object, fields: tuple[str, ...], label: str) -> Mapping:
    if not isinstance(value, Mapping) or set(value) != set(fields):
        raise IntakeError(f"invalid {label} fields")
    return value


@dataclass(frozen=True, slots=True)
class Provenance:
    provenance_id: str
    scope: str
    source_id: str
    root_id: str
    origin_kind: str
    local_ref_id: str
    observed_at: str
    trust_level: str

    @classmethod
    def from_mapping(cls, value: object) -> "Provenance":
        data = _mapping(value, tuple(cls.__dataclass_fields__), "provenance")
        return cls(**data)


@dataclass(frozen=True, slots=True)
class Observation:
    observation_id: str
    ordinal: int
    source_id: str
    root_id: str
    relative_path: str
    kind: str
    volume_serial: int
    file_id: str
    size_bytes: int
    mtime_ticks: int
    source_provenance_id: str

    @classmethod
    def from_mapping(cls, value: object) -> "Observation":
        data = _mapping(value, tuple(cls.__dataclass_fields__), "observation")
        return cls(**data)


@dataclass(frozen=True, slots=True)
class Batch:
    source_id: str
    root_id: str
    operation_id: str
    expected_parent_id: str | None
    producer_kind: str
    policy_version: str
    generation_provenance_id: str
    provenance: tuple[Provenance, ...]
    observations: tuple[Observation, ...]

    @classmethod
    def from_mapping(cls, value: object) -> "Batch":
        data = dict(_mapping(value, tuple(cls.__dataclass_fields__), "batch"))
        if not isinstance(data["provenance"], (list, tuple)) or not isinstance(
                data["observations"], (list, tuple)):
            raise IntakeError("invalid batch collections")
        if (len(data["observations"]) > MAX_OBSERVATIONS
                or len(data["provenance"]) > MAX_OBSERVATIONS + 1):
            raise IntakeError("too many records")
        data["provenance"] = tuple(Provenance.from_mapping(p) for p in data["provenance"])
        data["observations"] = tuple(Observation.from_mapping(o) for o in data["observations"])
        return cls(**data)


@dataclass(frozen=True, slots=True)
class AcceptedBatch:
    batch: Batch
    input_receipt_sha256: str
    content_sha256: str
    candidate_ids: tuple[tuple[str, str], ...]
    _validation_token: object = field(repr=False, compare=False)


def _id(value: object, label: str) -> str:
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise IntakeError(f"invalid {label}")
    return value


def _uint(value: object, maximum: int, label: str) -> int:
    if type(value) is not int or not 0 <= value <= maximum:
        raise IntakeError(f"invalid {label}")
    return value


def _time(value: object) -> str:
    if value == "UNKNOWN":
        return value
    if not isinstance(value, str) or not _TIMESTAMP.fullmatch(value):
        raise IntakeError("invalid observed_at")
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise IntakeError("invalid observed_at") from exc
    return value


def _path(value: object) -> str:
    if (not isinstance(value, str) or not 1 <= len(value) <= 512
            or unicodedata.normalize("NFC", value) != value
            or value.startswith("/") or any(c in _FORBIDDEN for c in value)
            or any(unicodedata.category(c) in {"Cc", "Cf", "Cs"} for c in value)):
        raise IntakeError("unsafe relative path")
    for part in value.split("/"):
        if (part in {"", ".", ".."} or part.endswith((".", " "))
                or part.split(".", 1)[0].upper() in _DEVICES):
            raise IntakeError("unsafe relative path")
    return value


def _mtime_ns(ticks: int) -> int:
    result = (ticks - FILETIME_UNIX_EPOCH) * 100
    if result < 0 or result > MAX_SQLITE_INTEGER:
        raise IntakeError("FILETIME outside Registry v1 range")
    return result


def _scalar(value: str | int | None) -> bytes:
    if value is None:
        return b"N"
    if type(value) is int:
        return b"I" + str(value).encode("ascii")
    return b"S" + value.encode("utf-8", errors="strict")


def _hash(domain: str, values, *, cap: int | None = None) -> str:
    digest = hashlib.sha256(_DOMAINS[domain])
    total = 0
    for value in values:
        raw = _scalar(value)
        total += 8 + len(raw)
        if cap is not None and total > cap:
            raise IntakeError("canonical input envelope too large")
        digest.update(len(raw).to_bytes(8, "big"))
        digest.update(raw)
    return digest.hexdigest()


def _receipt_values(batch: Batch):
    yield from (batch.source_id, batch.root_id, batch.operation_id,
                batch.expected_parent_id, batch.producer_kind, batch.policy_version,
                batch.generation_provenance_id, len(batch.provenance))
    for p in batch.provenance:
        yield from (p.provenance_id, p.scope, p.source_id, p.root_id,
                    p.origin_kind, p.local_ref_id, p.observed_at, p.trust_level)
    yield len(batch.observations)
    for o in batch.observations:
        yield from (o.observation_id, o.ordinal, o.source_id, o.root_id,
                    o.relative_path, o.kind, o.volume_serial, o.file_id,
                    o.size_bytes, o.mtime_ticks, o.source_provenance_id)


def _content_values(batch: Batch):
    yield from (batch.source_id, batch.root_id, batch.producer_kind,
                batch.policy_version, batch.generation_provenance_id)
    yield len(batch.provenance)
    for p in sorted(batch.provenance, key=lambda row: row.provenance_id):
        yield from (p.provenance_id, p.scope, p.origin_kind,
                    p.local_ref_id, p.observed_at, p.trust_level)
    ordered = sorted(batch.observations, key=lambda o: (
        o.relative_path, o.kind, o.volume_serial, o.file_id))
    yield len(ordered)
    for o in ordered:
        yield from (o.relative_path, o.kind, o.volume_serial, o.file_id,
                    o.size_bytes, o.mtime_ticks, o.source_provenance_id)


def _candidate_id(root_id: str, relative_path: str) -> str:
    digest = _hash("candidate", (root_id, relative_path))
    return "inv-" + digest[:60]


def validate_batch(batch: Batch) -> AcceptedBatch:
    """Validate an entire synthetic envelope before returning an accepted batch."""
    if type(batch) is not Batch or type(batch.provenance) is not tuple or type(
            batch.observations) is not tuple:
        raise IntakeError("invalid batch type")
    for label, value in (("source ID", batch.source_id), ("root ID", batch.root_id),
                         ("operation ID", batch.operation_id),
                         ("generation provenance ID", batch.generation_provenance_id)):
        _id(value, label)
    if batch.expected_parent_id is not None:
        _id(batch.expected_parent_id, "expected parent ID")
    if batch.producer_kind != "SYNTHETIC_FIXTURE" or batch.policy_version != POLICY_VERSION:
        raise IntakeError("unsupported producer or policy")
    if len(batch.observations) > MAX_OBSERVATIONS or len(batch.provenance) > MAX_OBSERVATIONS + 1:
        raise IntakeError("too many records")
    provenance_by_id: dict[str, Provenance] = {}
    for p in batch.provenance:
        if type(p) is not Provenance:
            raise IntakeError("invalid provenance type")
        _id(p.provenance_id, "provenance ID")
        _id(p.source_id, "provenance source ID")
        _id(p.root_id, "provenance root ID")
        _id(p.local_ref_id, "local reference ID")
        if (p.provenance_id in provenance_by_id or p.source_id != batch.source_id
                or p.root_id != batch.root_id or not isinstance(p.scope, str)
                or p.scope not in {"SOURCE", "GENERATION"}
                or p.origin_kind != "manual_record" or p.trust_level != "UNKNOWN"):
            raise IntakeError("invalid synthetic provenance")
        _time(p.observed_at)
        provenance_by_id[p.provenance_id] = p
    generation = provenance_by_id.get(batch.generation_provenance_id)
    if generation is None or generation.scope != "GENERATION":
        raise IntakeError("missing generation provenance")
    paths: dict[str, Observation] = {}
    folded: set[str] = set()
    identities: set[tuple[int, str]] = set()
    observation_ids: set[str] = set()
    ordinals: set[int] = set()
    used_provenance = {batch.generation_provenance_id}
    candidate_ids: dict[str, str] = {}
    common_volume = None
    for o in batch.observations:
        if type(o) is not Observation:
            raise IntakeError("invalid observation type")
        _id(o.observation_id, "observation ID")
        if o.observation_id in observation_ids:
            raise IntakeError("duplicate observation ID")
        observation_ids.add(o.observation_id)
        _uint(o.ordinal, MAX_OBSERVATIONS - 1, "ordinal")
        if o.ordinal in ordinals:
            raise IntakeError("duplicate ordinal")
        ordinals.add(o.ordinal)
        if o.source_id != batch.source_id or o.root_id != batch.root_id:
            raise IntakeError("observation source/root mismatch")
        path = _path(o.relative_path)
        folded_path = path.casefold()
        if path in paths or folded_path in folded:
            raise IntakeError("duplicate or case-colliding path")
        paths[path] = o
        folded.add(folded_path)
        if not isinstance(o.kind, str) or o.kind not in {"FILE", "DIRECTORY"}:
            raise IntakeError("invalid kind")
        _uint(o.volume_serial, (1 << 64) - 1, "volume serial")
        if common_volume is None:
            common_volume = o.volume_serial
        elif common_volume != o.volume_serial:
            raise IntakeError("cross-volume observation")
        if not isinstance(o.file_id, str) or not _HEX_ID.fullmatch(o.file_id) or int(o.file_id, 16) == 0:
            raise IntakeError("invalid file identity")
        identity = (o.volume_serial, o.file_id)
        if identity in identities:
            raise IntakeError("ambiguous duplicate file identity")
        identities.add(identity)
        _uint(o.size_bytes, MAX_SQLITE_INTEGER, "size")
        _uint(o.mtime_ticks, MAX_SQLITE_INTEGER, "mtime ticks")
        _mtime_ns(o.mtime_ticks)
        _id(o.source_provenance_id, "source provenance ID")
        p = provenance_by_id.get(o.source_provenance_id)
        if p is None or p.scope != "SOURCE":
            raise IntakeError("invalid source provenance")
        used_provenance.add(o.source_provenance_id)
        if o.kind == "FILE":
            suffix = PurePosixPath(path.rsplit("/", 1)[-1]).suffix.casefold()
            if len(suffix) > 20:
                raise IntakeError("suffix exceeds Registry v1 bound")
            candidate_id = _candidate_id(batch.root_id, path)
            other = candidate_ids.get(candidate_id)
            if other is not None and other != path:
                raise IntakeError("candidate ID collision")
            candidate_ids[candidate_id] = path
    if ordinals != set(range(len(batch.observations))):
        raise IntakeError("noncontiguous ordinals")
    if set(provenance_by_id) != used_provenance:
        raise IntakeError("unused provenance")
    for path in paths:
        parts = path.split("/")
        for index in range(1, len(parts)):
            parent = "/".join(parts[:index])
            if parent not in paths or paths[parent].kind != "DIRECTORY":
                raise IntakeError("missing or non-directory ancestor")
    receipt = _hash("receipt", _receipt_values(batch), cap=MAX_ENVELOPE_BYTES)
    content = _hash("content", _content_values(batch))
    by_path = tuple(sorted(((path, identifier) for identifier, path in candidate_ids.items())))
    return AcceptedBatch(batch, receipt, content, by_path, _VALIDATION_TOKEN)


def to_registry_records(accepted: AcceptedBatch) -> dict[str, list[dict]]:
    """Pure Registry v1 projection; revalidation guards in-process mutation.

    The validation token is an accidental-misuse guard, not a cryptographic
    security boundary. This bounded recheck rejects altered AcceptedBatch
    copies before any records are projected.
    """
    if (type(accepted) is not AcceptedBatch
            or accepted._validation_token is not _VALIDATION_TOKEN):
        raise IntakeError("expected accepted batch")
    checked = validate_batch(accepted.batch)
    if (accepted.input_receipt_sha256 != checked.input_receipt_sha256
            or accepted.content_sha256 != checked.content_sha256
            or accepted.candidate_ids != checked.candidate_ids):
        raise IntakeError("accepted batch changed after validation")
    batch = accepted.batch
    ids = dict(accepted.candidate_ids)
    candidates = []
    for o in sorted(batch.observations, key=lambda row: row.relative_path):
        if o.kind != "FILE":
            continue
        candidates.append({
            "candidate_id": ids[o.relative_path], "root_id": batch.root_id,
            "relative_path": o.relative_path, "size_bytes": o.size_bytes,
            "mtime_ns": _mtime_ns(o.mtime_ticks),
            "suffix": PurePosixPath(o.relative_path.rsplit("/", 1)[-1]).suffix.casefold(),
            "inventory_status": "DISCOVERED",
            "provenance_id": o.source_provenance_id,
        })
    provenance = [{
        "provenance_id": p.provenance_id, "origin_kind": p.origin_kind,
        "local_ref_id": p.local_ref_id, "observed_at": p.observed_at,
        "trust_level": p.trust_level,
    } for p in sorted(batch.provenance, key=lambda row: row.provenance_id)]
    return {
        "provenance": provenance, "file_candidates": candidates,
        "tool_families": [], "tool_packages": [], "package_candidates": [],
        "evidence": [], "claims": [],
    }
