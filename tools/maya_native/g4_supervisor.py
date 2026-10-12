"""G4-F1 bounded experiments. No Maya, ETW session controller or F0 proof grant.

Run: ordinary CPython -I -S -B -X utf8 g4_supervisor.py policy
Controls live in offline_tests/g4_supervisor_checks.py (explicit invocation only).
Decoded ETW input validation is metadata validation, never trace provenance/proof.
"""
from __future__ import annotations

import argparse
import ctypes as C
import hashlib
import json
import math
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import shutil
import time
from dataclasses import dataclass

MAX_FRAME = 65536
MAX_EVIDENCE = 1048576
PRIVILEGED = frozenset(("F0-01", "F0-02", "F0-03-source-negative"))
CONTRACT_PATH = Path(__file__).with_name("g4_runtime_contract.v1.json")
# Async buffers cannot be freed while a cancellation/completion is unproved.
QUARANTINE = []
OBSERVATIONS = []


class Refusal(RuntimeError):
    pass


class Incomplete(Refusal):
    pass


def require(condition, reason):
    if not condition:
        raise Refusal(reason)


def exact_keys(value, keys, where):
    require(type(value) is dict and set(value) == set(keys), where + ": keys")


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def strict_json(raw, limit=MAX_FRAME):
    require(type(raw) is bytes and 0 < len(raw) <= limit, "json: size")
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "json: duplicate key")
            result[key] = value
        return result
    def bad_constant(_):
        raise Refusal("json: nonfinite")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                          parse_constant=bad_constant)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise Refusal("json: malformed") from exc


def contract(config=None):
    """Only mode is selectable; every other setting is frozen, including denial."""
    frozen = strict_json(CONTRACT_PATH.read_bytes())
    require(frozen.get("authorization") == "NOT_AUTHORIZED"
            and frozen.get("version") == 1 and frozen.get("mode") == "NOT_AUTHORIZED",
            "contract: default denial missing")
    require(frozen.get("privileged") == dict.fromkeys(
        ("environment", "approval", "source_review", "guardian", "decoder")),
        "contract: untrusted approval")
    require(frozen.get("proof_cells") == dict.fromkeys(PRIVILEGED, "NOT_AUTHORIZED"),
            "contract: proof grant forbidden")
    candidate = frozen if config is None else config
    exact_keys(candidate, frozen, "contract")
    require(candidate["mode"] in ("NOT_AUTHORIZED", "CONTROLS", *PRIVILEGED),
            "contract: unknown mode")
    without_mode = dict(candidate, mode=frozen["mode"])
    require(canonical(without_mode) == canonical(frozen), "contract: altered pins/settings")
    return candidate


def admission(config):
    checked = contract(config)
    mode = checked["mode"]
    if mode in PRIVILEGED:
        # This source has no trusted approval channel, independent guardian,
        # loss-free ETW decoder or distinct-token bootstrap. A JSON grant is
        # never authority. A later separately reviewed implementation is needed.
        raise Refusal("NOT_AUTHORIZED: separate environment/approval/readiness absent")
    require(mode == "CONTROLS", "NOT_AUTHORIZED")
    return checked


def controls_config():
    return dict(contract(), mode="CONTROLS")


def encode_frame(payload):
    body = canonical(payload)
    require(len(body) + 4 <= MAX_FRAME, "frame: oversized")
    return struct.pack("<I", len(body)) + body


def decode_frame(frame):
    require(type(frame) is bytes and 4 < len(frame) <= MAX_FRAME, "frame: size")
    length = struct.unpack_from("<I", frame)[0]
    require(length == len(frame) - 4, "frame: truncated/trailing")
    payload = strict_json(frame[4:])
    require(canonical(payload) == frame[4:], "frame: noncanonical")
    return payload


class ReceiptVerifier:
    """Only consumes frames after OS authentication. No filesystem/admission effects."""
    KEYS = ("version", "stage", "binding", "nonce", "sequence", "captured_ns",
            "complete", "raw_digest", "before_digest", "q_digest", "digest")

    def __init__(self, binding, nonce, peer, epoch_start_ns):
        require(type(nonce) is str and re.fullmatch(r"[0-9a-f]{32}", nonce),
                "receipt: nonce")
        require(type(epoch_start_ns) is int and epoch_start_ns >= 0, "receipt: epoch")
        self.binding, self.nonce, self.peer = binding, nonce, dict(peer)
        self.epoch_start_ns = epoch_start_ns
        self.sequence = 0
        self.before = None

    def accept(self, frame, authenticated_peer, now_ns, q_digest=None):
        # Authentication metadata must come from ReceiptPipe, never the frame.
        require(authenticated_peer == self.peer, "receipt: source")
        require(type(now_ns) is int and now_ns >= self.epoch_start_ns, "receipt: clock")
        value = decode_frame(frame)
        exact_keys(value, self.KEYS, "receipt")
        unsigned = {k: v for k, v in value.items() if k != "digest"}
        require(value["digest"] == digest(unsigned), "receipt: digest")
        require(type(value["version"]) is int and value["version"] == 1, "receipt: version")
        require(value["binding"] == self.binding and value["nonce"] == self.nonce,
                "receipt: binding")
        require(type(value["sequence"]) is int and value["sequence"] == self.sequence,
                "receipt: replay/sequence")
        captured = value["captured_ns"]
        require(type(captured) is int and self.epoch_start_ns <= captured <= now_ns
                and now_ns - captured <= 30_000_000_000, "receipt: freshness")
        require(value["complete"] is True, "receipt: incomplete")
        require(type(value["raw_digest"]) is str
                and re.fullmatch(r"[0-9a-f]{64}", value["raw_digest"]), "receipt: raw digest")
        if self.sequence == 0:
            require(value["stage"] == "BEFORE" and value["before_digest"] is None
                    and value["q_digest"] is None, "receipt: BEFORE")
        else:
            require(self.sequence == 1 and value["stage"] == "AFTER"
                    and value["before_digest"] == self.before
                    and type(q_digest) is str and re.fullmatch(r"[0-9a-f]{64}", q_digest)
                    and value["q_digest"] == q_digest, "receipt: AFTER/Q")
        self.sequence += 1
        if self.sequence == 1:
            self.before = value["digest"]
        return {"status": "METADATA_VALIDATED", "digest": value["digest"],
                "capability_proof": False}


def classify_native(entry, returned, observed):
    for value in (entry, returned, observed):
        require(value is None or (type(value) is int and value >= 0), "native: timestamp")
    require(observed is not None and (returned is None or
            (entry is not None and returned >= entry)), "native: interval")
    if entry is None or observed < entry:
        return "PRE_ENTRY"
    if returned is not None and observed >= returned:
        return "RETURNED_DELIVERY_PENDING"
    return "NATIVE_INTERVAL_UNPROVEN"


def validate_causal_evidence(record):
    """Bounded normalized ETW/control ledger; never declares genuine F0 PASS.

    Decoder/ETL provenance, kernel session ownership, actual settings, guardian,
    access effects and Q must still be independently established outside this
    verifier. Uses event QPC, not delivery order. No OpEnd TTID is invented.
    """
    require(len(canonical(record)) <= MAX_EVIDENCE, "etw: byte cap")
    exact_keys(record, ("version", "source", "boot", "qpc_frequency", "loss",
                        "drained", "attempt", "events", "guard", "cleanup"), "etw")
    require(record["version"] == 1 and record["source"] in ("SYNTHETIC_CONTROL", "DECODED_ETW"),
            "etw: source/version")
    require(type(record["boot"]) is str and record["boot"], "etw: boot")
    require(type(record["qpc_frequency"]) is int and record["qpc_frequency"] > 0,
            "etw: clock")
    exact_keys(record["loss"], ("events", "log_buffers", "realtime_buffers"), "etw loss")
    require(all(type(v) is int and v == 0 for v in record["loss"].values())
            and record["drained"] is True, "etw: loss/drain")
    a = record["attempt"]
    exact_keys(a, ("id", "pid", "birth", "tid", "thread_start", "thread_end",
                   "target", "entry", "returned", "witness", "pre_entry", "post_return"),
               "etw attempt")
    for key in ("pid", "birth", "tid", "thread_start", "thread_end", "entry",
                "returned", "witness", "pre_entry", "post_return"):
        require(type(a[key]) is int and a[key] >= 0, "etw: attempt integer")
    require(type(a["id"]) is str and a["id"] and type(a["target"]) is str and a["target"],
            "etw: identity")
    require(a["thread_start"] <= a["pre_entry"] < a["entry"] <= a["witness"]
            < a["returned"] <= a["post_return"] <= a["thread_end"], "etw: native interval")
    guard = record["guard"]
    exact_keys(guard, ("target", "acquired", "break", "release", "level", "flags"), "etw guard")
    require(guard["target"] == a["target"] and guard["level"] == 7
            and type(guard["flags"]) is int and guard["flags"] & 1, "etw: ACK_REQUIRED RWH")
    require(all(type(guard[k]) is int for k in ("acquired", "break", "release"))
            and guard["acquired"] <= a["entry"] <= guard["break"] <= a["witness"]
            < guard["release"] <= a["returned"], "etw: guard interval")
    events = record["events"]
    require(type(events) is list and 0 < len(events) <= 4096, "etw: event cap")
    begins, ends = [], []
    for event in events:
        exact_keys(event, ("provider", "version", "width", "opcode", "qpc", "irp",
                           "ttid", "pid", "birth", "target", "status"), "etw event")
        require(event["provider"] == contract()["etw"]["file_provider"]
                and type(event["version"]) is int and event["version"] == 2
                and event["width"] == 64, "etw: unreviewed schema")
        require(type(event["qpc"]) is int and type(event["irp"]) is int
                and 0 < event["irp"] < 2**64, "etw: event fields")
        require(event["opcode"] in (64, 76), "etw: opcode")
        if event["opcode"] == 64:
            # Lifetime binding is decoded/externally corroborated PID/birth,
            # not the often-unrelated ETW event header's PID.
            require(event["ttid"] == a["tid"] and event["pid"] == a["pid"]
                    and event["birth"] == a["birth"] and event["target"] == a["target"]
                    and a["thread_start"] <= event["qpc"] <= a["thread_end"],
                    "etw: caller/target")
            begins.append(event)
        else:
            require(event["ttid"] is None and event["pid"] is None
                    and event["birth"] is None and event["target"] is None
                    and type(event["status"]) is int and 0 <= event["status"] < 2**32,
                    "etw: OpEnd schema")
            ends.append(event)
    require(len(begins) == len(ends) == 1, "etw: missing/ambiguous begin/end")
    begin, end = begins[0], ends[0]
    require(begin["irp"] == end["irp"] and a["entry"] <= begin["qpc"]
            <= guard["break"] <= a["witness"] < guard["release"]
            <= end["qpc"] <= a["returned"], "etw: causal pair")
    exact_keys(record["cleanup"], ("owned_exits", "handles_closed", "guard_released",
                                  "trace_stopped", "independent_q", "deadline_met"), "etw cleanup")
    require(all(v is True for v in record["cleanup"].values()), "etw: incomplete cleanup")
    return {"status": "METADATA_VALIDATED", "source": record["source"],
            "capability_proof": False, "pre": "PRE_ENTRY",
            "post": "RETURNED_DELIVERY_PENDING"}


@dataclass
class Deadline:
    end: float

    @classmethod
    def after(cls, seconds):
        require(type(seconds) in (int, float) and math.isfinite(seconds)
                and 0 < seconds <= 20, "deadline: range")
        return cls(time.monotonic() + seconds)

    def milliseconds(self):
        remaining = self.end - time.monotonic()
        require(remaining > 0, "deadline: expired")
        return max(1, int(remaining * 1000))


# Windows structures use fixed-width fields; ctypes.wintypes aliases must not
# accidentally use host LP64 on a non-Windows metadata-control run.
U32, U16, I32, PTR = C.c_uint32, C.c_uint16, C.c_int32, C.c_void_p


class Overlapped(C.Structure):
    _fields_ = [("Internal", C.c_size_t), ("InternalHigh", C.c_size_t),
                ("Offset", U32), ("OffsetHigh", U32), ("hEvent", PTR)]


class OplockInput(C.Structure):
    _fields_ = [("version", U16), ("length", U16), ("level", U32), ("flags", U32)]


class OplockOutput(C.Structure):
    _fields_ = [("version", U16), ("length", U16), ("original", U32),
                ("new", U32), ("flags", U32), ("access", U32), ("share", U16)]


class Startup(C.Structure):
    _fields_ = [("cb", U32), ("reserved", PTR), ("desktop", PTR), ("title", PTR),
                ("x", U32), ("y", U32), ("xsize", U32), ("ysize", U32),
                ("xchars", U32), ("ychars", U32), ("fill", U32), ("flags", U32),
                ("show", U16), ("reserved2size", U16), ("reserved2", PTR),
                ("stdin", PTR), ("stdout", PTR), ("stderr", PTR)]


class StartupEx(C.Structure):
    _fields_ = [("startup", Startup), ("attributes", PTR)]


class ProcessInfo(C.Structure):
    _fields_ = [("process", PTR), ("thread", PTR), ("pid", U32), ("tid", U32)]


class JobBasic(C.Structure):
    _fields_ = [("process_time", C.c_int64), ("job_time", C.c_int64),
                ("flags", U32), ("min_ws", C.c_size_t), ("max_ws", C.c_size_t),
                ("active_limit", U32), ("affinity", C.c_size_t),
                ("priority", U32), ("scheduling", U32)]


class IoCounters(C.Structure):
    _fields_ = [(n, C.c_uint64) for n in
                ("read_ops", "write_ops", "other_ops", "read_bytes", "write_bytes", "other_bytes")]


class JobLimits(C.Structure):
    _fields_ = [("basic", JobBasic), ("io", IoCounters),
                ("process_memory", C.c_size_t), ("job_memory", C.c_size_t),
                ("peak_process_memory", C.c_size_t), ("peak_job_memory", C.c_size_t)]


class SecurityAttributes(C.Structure):
    _fields_ = [("length", U32), ("descriptor", PTR), ("inherit", I32)]


class Luid(C.Structure):
    _fields_ = [("low", U32), ("high", I32)]


class TokenStats(C.Structure):
    _fields_ = [("token_id", Luid), ("authentication", Luid), ("expiration", C.c_int64),
                ("type", U32), ("impersonation", U32), ("dynamic_charged", U32),
                ("dynamic_available", U32), ("groups", U32), ("privileges", U32),
                ("modified", Luid)]


class Win:
    def __init__(self):
        require(os.name == "nt" and C.sizeof(PTR) == 8, "Windows amd64 required")
        require(C.sizeof(Overlapped) == 32 and C.sizeof(OplockInput) == 12
                and C.sizeof(OplockOutput) == 24 and C.sizeof(Startup) == 104
                and C.sizeof(JobLimits) == 144 and C.sizeof(StartupEx) == 112,
                "Windows ABI mismatch")
        self.k = C.WinDLL("kernel32", use_last_error=True)
        self.a = C.WinDLL("advapi32", use_last_error=True)
        b, w, p = I32, C.c_wchar_p, PTR
        signatures = {
            "CloseHandle": (b, [p]), "CreateEventW": (p, [p, b, b, w]),
            "WaitForSingleObject": (U32, [p, U32]),
            "CreateFileW": (p, [w, U32, U32, p, U32, U32, p]),
            "DeviceIoControl": (b, [p, U32, p, U32, p, U32, p, p]),
            "CancelIoEx": (b, [p, p]), "GetOverlappedResult": (b, [p, p, p, b]),
            "CreateProcessW": (b, [w, w, p, p, b, U32, p, w, p, p]),
            "InitializeProcThreadAttributeList": (b, [p, U32, U32, p]),
            "UpdateProcThreadAttribute": (b, [p, U32, C.c_size_t, p, C.c_size_t, p, p]),
            "DeleteProcThreadAttributeList": (None, [p]),
            "DuplicateHandle": (b, [p, p, p, p, U32, b, U32]),
            "CreateFileMappingW": (p, [p, p, U32, U32, U32, w]),
            "MapViewOfFile": (p, [p, U32, U32, U32, C.c_size_t]),
            "UnmapViewOfFile": (b, [p]), "SetEvent": (b, [p]),
            "QueryInformationJobObject": (b, [p, I32, p, U32, p]),
            "QueryPerformanceCounter": (b, [p]), "QueryPerformanceFrequency": (b, [p]),
            "CreateJobObjectW": (p, [p, w]),
            "SetInformationJobObject": (b, [p, I32, p, U32]),
            "IsProcessInJob": (b, [p, p, p]),
            "TerminateJobObject": (b, [p, U32]),
            "TerminateProcess": (b, [p, U32]), "ResumeThread": (U32, [p]),
            "GetProcessId": (U32, [p]), "GetProcessTimes": (b, [p, p, p, p, p]),
            "QueryFullProcessImageNameW": (b, [p, U32, w, p]),
            "GetCurrentProcess": (p, []), "GetCurrentThread": (p, []),
            "OpenProcess": (p, [U32, b, U32]), "GetExitCodeProcess": (b, [p, p]),
            "CreateNamedPipeW": (p, [w, U32, U32, U32, U32, U32, U32, p]),
            "ConnectNamedPipe": (b, [p, p]),
            "GetNamedPipeClientProcessId": (b, [p, p]),
            "GetNamedPipeServerProcessId": (b, [p, p]),
            "SetNamedPipeHandleState": (b, [p, p, p, p]),
            "ReadFile": (b, [p, p, U32, p, p]), "WriteFile": (b, [p, p, U32, p, p]),
            "LocalFree": (p, [p]),
        }
        for name, (result, args) in signatures.items():
            fn = getattr(self.k, name)
            fn.restype, fn.argtypes = result, args
        signatures = {
            "OpenProcessToken": (b, [p, U32, p]),
            "OpenThreadToken": (b, [p, U32, b, p]),
            "GetTokenInformation": (b, [p, U32, p, U32, p]),
            "ConvertSidToStringSidW": (b, [p, p]),
            "ConvertStringSecurityDescriptorToSecurityDescriptorW": (b, [w, U32, p, p]),
            "ConvertSecurityDescriptorToStringSecurityDescriptorW": (b, [p, U32, U32, p, p]),
            "GetSecurityInfo": (U32, [p, U32, U32, p, p, p, p, p]),
            "ImpersonateNamedPipeClient": (b, [p]), "RevertToSelf": (b, []),
        }
        for name, (result, args) in signatures.items():
            fn = getattr(self.a, name)
            fn.restype, fn.argtypes = result, args
        token_handle = PTR()
        self.check(self.a.OpenProcessToken(self.k.GetCurrentProcess(), 8, C.byref(token_handle)))
        with self.handle(token_handle.value) as token:
            elevated, size = U32(), U32()
            self.check(self.a.GetTokenInformation(token.raw, 20, C.byref(elevated),
                                                  C.sizeof(elevated), C.byref(size)))
            require(elevated.value == 0, "non-privileged controls require an unelevated token")

    @staticmethod
    def check(ok):
        if not ok:
            raise C.WinError(C.get_last_error())

    def handle(self, raw):
        require(raw not in (None, 0, C.c_void_p(-1).value), "invalid native handle")
        return Handle(self, raw)

    def event(self):
        return self.handle(self.k.CreateEventW(None, True, False, None))

    def wait(self, handle, deadline):
        result = self.k.WaitForSingleObject(handle, deadline.milliseconds())
        if result == 0:
            return True
        if result == 258:
            return False
        self.check(False)

    def identity(self, handle):
        pid = int(self.k.GetProcessId(handle))
        require(pid > 0, "peer: process ID")
        stamps = [C.c_uint64() for _ in range(4)]
        self.check(self.k.GetProcessTimes(handle, *(C.byref(x) for x in stamps)))
        image, size = C.create_unicode_buffer(32768), U32(32768)
        self.check(self.k.QueryFullProcessImageNameW(handle, 0, image, C.byref(size)))
        return {"pid": pid, "birth": stamps[0].value,
                "image": image.value, "image_sha256": file_hash(Path(image.value))}

    def token(self, process=None, thread=False):
        raw = PTR()
        if thread:
            self.check(self.a.OpenThreadToken(self.k.GetCurrentThread(), 8, True, C.byref(raw)))
        else:
            self.check(self.a.OpenProcessToken(
                self.k.GetCurrentProcess() if process is None else process, 8, C.byref(raw)))
        with self.handle(raw.value) as handle:
            def info(kind):
                size = U32()
                ok = self.a.GetTokenInformation(handle.raw, kind, None, 0, C.byref(size))
                require(not ok and C.get_last_error() == 122 and 0 < size.value <= 65536,
                        "token: size")
                buf = C.create_string_buffer(size.value)
                self.check(self.a.GetTokenInformation(handle.raw, kind, buf, size, C.byref(size)))
                return buf
            user = info(1)
            sid = PTR.from_buffer(user).value
            text = PTR()
            self.check(self.a.ConvertSidToStringSidW(sid, C.byref(text)))
            try:
                sid_text = C.wstring_at(text.value)
            finally:
                self.k.LocalFree(text)
            stats_buf = info(10)
            stats = TokenStats.from_buffer_copy(stats_buf)
            session = U32.from_buffer_copy(info(12)).value
            return {"sid": sid_text, "logon": [stats.authentication.low, stats.authentication.high],
                    "session": session, "token_type": stats.type,
                    "level": stats.impersonation if thread else None}

    def descriptor(self, sddl):
        raw = PTR()
        self.check(self.a.ConvertStringSecurityDescriptorToSecurityDescriptorW(
            sddl, 1, C.byref(raw), None))
        return raw

    def sddl(self, descriptor):
        text = PTR()
        self.check(self.a.ConvertSecurityDescriptorToStringSecurityDescriptorW(
            descriptor, 1, 7, C.byref(text), None))
        try:
            return C.wstring_at(text.value)
        finally:
            self.k.LocalFree(text)

    def verify_descriptor(self, handle, expected):
        raw = PTR()
        error = self.a.GetSecurityInfo(handle, 6, 7, None, None, None, None, C.byref(raw))
        if error:
            raise C.WinError(error)
        # Named-pipe creation materializes GENERIC_ALL in the Network deny
        # ACE as FILE_ALL_ACCESS. Map only that fixed deny ACE; compare every
        # owner/group/protection/ACE/grant field exactly after materialization.
        wanted = self.descriptor(expected.replace("(D;;GA;;;NU)", "(D;;FA;;;NU)"))
        try:
            require(self.sddl(raw) == self.sddl(wanted), "pipe: descriptor mismatch")
        finally:
            self.k.LocalFree(raw)
            self.k.LocalFree(wanted)

    def io(self, handle, invoke, buffers, deadline, connected=False):
        require(len(QUARANTINE) < 16, "IO: unresolved cancellation")
        event = self.event()
        overlapped = Overlapped(hEvent=event.raw)
        ok = invoke(C.byref(overlapped))
        error = 0 if ok else C.get_last_error()
        if connected and error == 535:  # Client connected before ConnectNamedPipe.
            event.close()
            return 0
        if not ok and error != 997:
            event.close()
            raise C.WinError(error)
        count = U32()
        try:
            completed = ok or self.wait(handle=event.raw, deadline=deadline)
        except Refusal:
            completed = False
        if not completed:
            cancel_ok = self.k.CancelIoEx(handle, C.byref(overlapped))
            cancel_error = 0 if cancel_ok else C.get_last_error()
            if cancel_error not in (0, 1168) or not self.wait(event.raw, Deadline.after(1)):
                QUARANTINE.append((event, overlapped, buffers))
                raise Incomplete("IO cancellation not drained; storage retained")
            self.k.GetOverlappedResult(handle, C.byref(overlapped), C.byref(count), False)
            event.close()
            raise Refusal("IO deadline; cancelled/drained")
        try:
            self.check(self.k.GetOverlappedResult(
                handle, C.byref(overlapped), C.byref(count), False))
            return count.value
        finally:
            event.close()


class Handle:
    def __init__(self, win, raw):
        self.win, self.raw = win, raw
        self.closed = False

    def close(self):
        if not self.closed:
            self.win.check(self.win.k.CloseHandle(self.raw))
            self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def file_hash(path):
    # Read-only runtime/source identity; never a protected profile manifest.
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1048576):
            h.update(chunk)
    return h.hexdigest()


class Disposable:
    """Creates its own root; callers cannot supply an existing root or target."""
    def __init__(self, config):
        admission(config)
        self.path = Path(tempfile.mkdtemp(prefix="toolvault-g4-control-")).absolute()
        self.preserve = False

    def file(self, name):
        require(name in ("fixture.bin", "frame.bin", "peer.json", "experiment.json"), "fixture: name")
        p = self.path / name
        if p.exists():
            stat = p.lstat()
            require(stat.st_nlink == 1 and not p.is_symlink()
                    and not getattr(stat, "st_file_attributes", 0) & 0x400,
                    "fixture: alias/reparse")
        return p

    def cleanup(self):
        if self.preserve or QUARANTINE:
            OBSERVATIONS.append({"root_preserved": str(self.path), "status": "INCOMPLETE"})
            return
        # No recursive deletion: only our declared files, then our empty root.
        for name in ("fixture.bin", "frame.bin", "peer.json", "experiment.json"):
            p = self.file(name)
            if p.exists():
                p.unlink()
        self.path.rmdir()



def atomic_create(win, image, argv, cwd, jobs, inherited=(), ledger=None, entering=None, returned=None):
    """Actual STARTUPINFOEX JOB_LIST; no downgrade on unsupported/error."""
    require(0 < len(jobs) <= 2 and len(inherited) <= 12, "creation: attribute caps")
    values = [(0x2000D, (PTR * len(jobs))(*jobs))]
    if inherited:
        values.append((0x20002, (PTR * len(inherited))(*inherited)))
    size = C.c_size_t()
    ok = win.k.InitializeProcThreadAttributeList(None, len(values), 0, C.byref(size))
    require(not ok and C.get_last_error() == 122 and 0 < size.value <= 4096,
            "creation: attribute sizing")
    attributes = C.create_string_buffer(size.value)
    win.check(win.k.InitializeProcThreadAttributeList(attributes, len(values), 0, C.byref(size)))
    pi = ProcessInfo()
    env = {"SystemRoot": os.environ["SystemRoot"], "TEMP": str(cwd), "TMP": str(cwd)}
    block = C.create_unicode_buffer("\0".join(k + "=" + v for k, v in sorted(env.items())) + "\0\0")
    command = C.create_unicode_buffer(subprocess.list2cmdline(argv))
    startup = StartupEx(startup=Startup(cb=C.sizeof(StartupEx)),
                        attributes=C.cast(attributes, PTR))
    try:
        for key, value in values:
            win.check(win.k.UpdateProcThreadAttribute(attributes, 0, key, value,
                                                     C.sizeof(value), None, None))
        if ledger is not None:
            ledger["api_enter_ns"] = time.monotonic_ns()
        if entering is not None:
            entering()
        ok = win.k.CreateProcessW(str(image), command, None, None, bool(inherited),
                                 0x4 | 0x400 | 0x8000000 | 0x80000, block, str(cwd),
                                 C.byref(startup), C.byref(pi))
        error = 0 if ok else C.get_last_error()
        if returned is not None:
            returned(pi, error, bool(ok))
        if ledger is not None:
            ledger.update(api_return_ns=time.monotonic_ns(), winerror=error,
                          job_attribute=0x2000D, late_assign_fallback=False)
        if not ok:
            raise C.WinError(error)
        return pi
    finally:
        win.k.DeleteProcThreadAttributeList(attributes)


def new_job(win, limit):
    require(limit in (1, 2), "Job: actor cap")
    job = win.handle(win.k.CreateJobObjectW(None, None))
    try:
        limits = JobLimits()
        limits.basic.flags = 0x2000 | 0x8
        limits.basic.active_limit = limit
        win.check(win.k.SetInformationJobObject(job.raw, 9, C.byref(limits), C.sizeof(limits)))
        return job
    except BaseException:
        job.close()
        raise


def job_active(win, job):
    # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION is 48 bytes on amd64.
    buf = C.create_string_buffer(48)
    win.check(win.k.QueryInformationJobObject(job, 1, buf, len(buf), None))
    return U32.from_buffer(buf, 40).value


def duplicate(win, source, source_process=None, inherit=False, access=None):
    raw = PTR()
    current = win.k.GetCurrentProcess()
    win.check(win.k.DuplicateHandle(current if source_process is None else source_process,
                                   source, current, C.byref(raw), 0 if access is None else access,
                                   inherit, 2 if access is None else 0))
    return win.handle(raw.value)


def native_instance(win, handle):
    stamps = [C.c_uint64() for _ in range(4)]
    win.check(win.k.GetProcessTimes(handle, *(C.byref(x) for x in stamps)))
    return {"pid": int(win.k.GetProcessId(handle)), "birth": stamps[0].value}


class OwnedProcess:
    """Fixed benign fixture with Job ownership set inside CreateProcessW.

    No AssignProcessToJobObject or late-assignment fallback. New potentially
    blocking image experiments use the independently controlled creator below.
    """
    def __init__(self, win, workspace, mode="idle", endpoint=None, runtime=None):
        require(mode in ("idle", "open", "pipe"), "process: arbitrary mode")
        require(isinstance(workspace, Disposable), "process: private root")
        require(sys.implementation.name == "cpython" and os.name == "nt"
                and Path(sys.executable).name.lower() == "python.exe"
                and not any("maya" in part.lower() for part in Path(sys.executable).parts),
                "process: ordinary CPython only")
        if mode == "pipe":
            require(type(endpoint) is str and re.fullmatch(r"[0-9a-f]{32}", endpoint),
                    "pipe: endpoint")
        else:
            require(endpoint is None, "process: unexpected argument")
        self.win, self.workspace = win, workspace
        self.process = self.thread = self.job = None
        self.resumed, self.exited, self.closed = False, False, False
        self.ledger = {"attempt": os.urandom(16).hex(), "registered_ns": time.monotonic_ns(),
                       "mode": mode, "api_enter_ns": None, "api_return_ns": None,
                       "assigned": False, "exit_observed": False, "handles_closed": False}
        fixture = Path(__file__).parent / "offline_tests" / "owned_process_fixture.py"
        image = Path(sys.executable).absolute() if runtime is None else runtime.image
        if runtime is not None:
            require(isinstance(runtime, PrivateRuntime) and runtime.root is workspace,
                    "process: unapproved image")
            runtime.verify()
        self.ledger.update(image_sha256=file_hash(image), fixture_sha256=file_hash(fixture))
        argv = [str(image), "-I", "-S", "-B", "-X", "utf8", str(fixture), mode]
        if endpoint is not None:
            argv.append(endpoint)
        try:
            self.job = win.handle(win.k.CreateJobObjectW(None, None))
            limits = JobLimits()
            limits.basic.flags = 0x2000 | 0x8  # KILL_ON_JOB_CLOSE | ACTIVE_PROCESS
            limits.basic.active_limit = 1
            win.check(win.k.SetInformationJobObject(self.job.raw, 9, C.byref(limits), C.sizeof(limits)))
            pi = atomic_create(win, image, argv, workspace.path, [self.job.raw],
                               ledger=self.ledger)
            self.process, self.thread = win.handle(pi.process), win.handle(pi.thread)
            self.ledger["creation_time_job"] = True
            in_job = I32()
            win.check(win.k.IsProcessInJob(self.process.raw, self.job.raw, C.byref(in_job)))
            require(in_job.value == 1, "process: Job ownership")
            self.ledger["assigned"] = True
            self.peer = win.identity(self.process.raw)
            require(self.peer["pid"] == pi.pid and self.peer["image_sha256"] ==
                    self.ledger["image_sha256"], "process: returned identity")
        except BaseException:
            self.cleanup()
            raise

    def resume(self):
        require(not self.resumed and not self.closed and self.ledger["assigned"],
                "process: resume authority")
        previous = self.win.k.ResumeThread(self.thread.raw)
        self.win.check(previous != 0xFFFFFFFF)
        require(previous == 1, "process: unexpected suspend count")
        self.resumed = True

    def wait(self, deadline):
        require(not self.closed and self.process is not None, "process: closed/unowned")
        self.exited = self.win.wait(self.process.raw, deadline)
        self.ledger["exit_observed"] = self.exited
        if self.exited:
            code = U32()
            self.win.check(self.win.k.GetExitCodeProcess(self.process.raw, C.byref(code)))
            self.ledger["exit_code"] = code.value
        return self.exited

    def cleanup(self):
        if self.closed:
            return
        try:
            if self.process is not None and not self.exited:
                # Retained-handle retirement also covers a failed ownership observation.
                if self.ledger["assigned"]:
                    self.win.check(self.win.k.TerminateJobObject(self.job.raw, 0xE041))
                else:
                    self.win.check(self.win.k.TerminateProcess(self.process.raw, 0xE042))
                require(self.wait(Deadline.after(2)), "process: termination not observed")
        except BaseException:
            self.workspace.preserve = True
            raise
        finally:
            try:
                for handle in (self.thread, self.job, self.process):
                    if handle is not None:
                        handle.close()
                self.closed = True
                self.ledger["handles_closed"] = True
            finally:
                self.ledger["cleanup_ns"] = time.monotonic_ns()
                OBSERVATIONS.append(dict(self.ledger))


class RwhGuard:
    """RWH on the fixed disposable data file, never an executable or owner file."""
    def __init__(self, win, workspace, runtime=None):
        require(isinstance(workspace, Disposable), "oplock: private fixture")
        if runtime is not None:
            require(SAFETY_PASSED and isinstance(runtime, PrivateRuntime)
                    and runtime.root is workspace and runtime.executed,
                    "oplock: executable safety gate")
        path = workspace.file("fixture.bin") if runtime is None else runtime.image
        self.win, self.file, self.event = win, None, None
        self.output, self.overlapped = OplockOutput(), None
        self.pending = False
        self.record = {"scope": "DATA_FILE_CONTROL" if runtime is None else "PRIVATE_EXECUTABLE_IMAGE",
                       "capability_proof": False, "acquire_qpc": qpc(win)}
        try:
            self.file = win.handle(win.k.CreateFileW(
                str(path), 0xC0000000, 7, None, 3,
                0x40000000 | 0x200000 | 0x80, None))
            self.event = win.event()
            self.overlapped = Overlapped(hEvent=self.event.raw)
            self.input = OplockInput(1, 12, 7, 1)
            ok = win.k.DeviceIoControl(self.file.raw, 0x00090240,
                                      C.byref(self.input), 12, C.byref(self.output), 24,
                                      None, C.byref(self.overlapped))
            error = 0 if ok else C.get_last_error()
            self.record["request_winerror"] = error
            require(not ok and error == 997, "oplock: RWH not granted")
            self.pending = True
            self.record["acquired_ns"] = time.monotonic_ns()
            self.record["granted_qpc"] = qpc(win)
        except BaseException:
            self.close()
            raise

    def observe_break(self, deadline):
        require(self.pending, "oplock: not armed")
        require(self.win.wait(self.event.raw, deadline), "oplock: no break before deadline")
        count = U32()
        self.win.check(self.win.k.GetOverlappedResult(
            self.file.raw, C.byref(self.overlapped), C.byref(count), False))
        self.pending = False
        require(count.value == 24 and self.output.version == 1 and self.output.length == 24,
                "oplock: output ABI")
        self.record.update(break_ns=time.monotonic_ns(), break_qpc=qpc(self.win),
                           original=self.output.original,
                           new=self.output.new, flags=self.output.flags,
                           ack_required=bool(self.output.flags & 1),
                           ntstatus=int(self.overlapped.Internal & 0xFFFFFFFF))
        require(self.output.original == 7, "oplock: not RWH")
        return dict(self.record)

    def close(self, deadline=None, release_only=False):
        if self.file is None:
            return
        if not self.file.closed:
            self.file.close()
            self.record.update(release_ns=time.monotonic_ns(), release_qpc=qpc(self.win),
                               release_method="CLOSE_OWNED_GUARD_HANDLE")
        if release_only:
            return
        if self.event is not None and self.event.closed:
            return
        if self.pending:
            try:
                completed = self.win.wait(self.event.raw, deadline or Deadline.after(2))
            except Refusal:
                completed = False
            if not completed:
                QUARANTINE.append((self.event, self.overlapped, self.input, self.output))
                raise Incomplete("oplock: close completion not observed")
            self.pending = False
        if self.event is not None:
            self.event.close()
        self.record["handles_closed"] = True
        OBSERVATIONS.append(dict(self.record))


def endpoint_name(endpoint):
    require(type(endpoint) is str and re.fullmatch(r"[0-9a-f]{32}", endpoint), "pipe: endpoint")
    return "\\\\.\\pipe\\ToolVault.G4.receipt.v2." + endpoint


def pipe_sddl(p_sid, c_sid):
    require(all(type(s) is str and re.fullmatch(r"S-1-(?:[0-9]+-)*[0-9]+", s)
                for s in (p_sid, c_sid)), "pipe: SID")
    return ("O:" + p_sid + "G:" + p_sid + "D:P(D;;GA;;;NU)"
            "(A;;0x0012019f;;;" + p_sid + ")(A;;0x00120083;;;" + c_sid + ")")


def verify_live_peer(win, process, expected):
    require(win.k.WaitForSingleObject(process, 0) == 258, "pipe: peer not live")
    # Compare native instance first. No PID-only source claim.
    pid = int(win.k.GetProcessId(process))
    require(pid == expected["pid"], "pipe: peer PID")
    stamps = [C.c_uint64() for _ in range(4)]
    win.check(win.k.GetProcessTimes(process, *(C.byref(x) for x in stamps)))
    require(stamps[0].value == expected["birth"], "pipe: peer birth")
    # Code/image read happens only after impersonation has been reverted.
    require(win.identity(process) == expected, "pipe: peer image")


class ReceiptPipe:
    def __init__(self, win, endpoint, collector_sid):
        self.win = win
        p_sid = win.token()["sid"]
        self.sddl = pipe_sddl(p_sid, collector_sid)
        descriptor = win.descriptor(self.sddl)
        try:
            sa = SecurityAttributes(C.sizeof(SecurityAttributes), descriptor, False)
            self.handle = win.handle(win.k.CreateNamedPipeW(
                endpoint_name(endpoint), 3 | 0x40000000 | 0x80000,
                4 | 2 | 8, 1, MAX_FRAME, MAX_FRAME, 0, C.byref(sa)))
        finally:
            win.k.LocalFree(descriptor)
        try:
            win.verify_descriptor(self.handle.raw, self.sddl)
        except BaseException:
            self.handle.close()
            raise

    def connect(self, deadline):
        self.win.io(self.handle.raw,
                    lambda ov: self.win.k.ConnectNamedPipe(self.handle.raw, ov),
                    (), deadline, connected=True)

    def read_authenticated(self, peer_handle, peer_identity, expected_token, deadline):
        frame = C.create_string_buffer(MAX_FRAME)
        count = self.win.io(self.handle.raw,
                            lambda ov: self.win.k.ReadFile(self.handle.raw, frame,
                                                           MAX_FRAME, None, ov),
                            (frame,), deadline)
        # No intervening read between completed frame and token authentication.
        pid = U32()
        self.win.check(self.win.k.GetNamedPipeClientProcessId(self.handle.raw, C.byref(pid)))
        require(pid.value == peer_identity["pid"], "pipe: client instance")
        require(self.win.k.WaitForSingleObject(peer_handle, 0) == 258
                and int(self.win.k.GetProcessId(peer_handle)) == pid.value, "pipe: retained peer")
        stamps = [C.c_uint64() for _ in range(4)]
        self.win.check(self.win.k.GetProcessTimes(peer_handle, *(C.byref(x) for x in stamps)))
        require(stamps[0].value == peer_identity["birth"], "pipe: client birth")
        self.win.check(self.win.a.ImpersonateNamedPipeClient(self.handle.raw))
        try:
            observed = self.win.token(thread=True)
            require(observed == dict(expected_token, token_type=2, level=1),
                    "pipe: identification token")
        finally:
            # Continuing after a failed revert is unsafe. Terminate this helper
            # directly without any protected effect or logging under that token.
            if not self.win.a.RevertToSelf():
                os._exit(71)
        verify_live_peer(self.win, peer_handle, peer_identity)
        return bytes(frame[:count]), {"process": dict(peer_identity), "token": observed}

    def close(self):
        self.handle.close()  # No FlushFileBuffers: it may block indefinitely.


def pipe_client_send(win, endpoint, parent, parent_token, frame, deadline):
    """Same-token control client. Parent spec is a fixture pin, not F0 authority."""
    handle = win.handle(win.k.CreateFileW(endpoint_name(endpoint), 0x00120083, 0,
                                         None, 3, 0x40000000 | 0x110000, None))
    parent_handle = None
    try:
        pid = U32()
        win.check(win.k.GetNamedPipeServerProcessId(handle.raw, C.byref(pid)))
        require(pid.value == parent["pid"], "pipe: server PID")
        parent_handle = win.handle(win.k.OpenProcess(0x1000 | 0x100000, False, pid.value))
        verify_live_peer(win, parent_handle.raw, parent)
        require(win.token(parent_handle.raw) == parent_token, "pipe: server token")
        win.verify_descriptor(handle.raw, pipe_sddl(parent_token["sid"], parent_token["sid"]))
        # Client stays in byte read mode; no rights-expanding mode-change call.
        require(4 < len(frame) <= MAX_FRAME, "pipe: frame cap")
        buf = C.create_string_buffer(frame)
        n = win.io(handle.raw,
                   lambda ov: win.k.WriteFile(handle.raw, buf, len(frame), None, ov),
                   (buf,), deadline)
        require(n == len(frame), "pipe: short write")
        # Remain live until the parent closes its endpoint. Bounded read yields
        # BROKEN_PIPE on closure; no acknowledgement/semantic effect is needed.
        ack = C.create_string_buffer(1)
        try:
            win.io(handle.raw, lambda ov: win.k.ReadFile(handle.raw, ack, 1, None, ov),
                   (ack,), deadline)
        except (OSError, Refusal):
            pass
    finally:
        handle.close()
        if parent_handle is not None:
            parent_handle.close()


# F2 fixtures use an independent creator process. The controller never enters
# the possibly blocked target CreateProcessW, never joins its thread or waits
# for fixture log output on its STOP path.
SAFETY_PASSED = False


def qpc(win):
    stamp = C.c_int64()
    win.check(win.k.QueryPerformanceCounter(C.byref(stamp)))
    return stamp.value


class SharedCall(C.Structure):
    _fields_ = [("ready_qpc", C.c_int64), ("entry_qpc", C.c_int64),
                ("returned_qpc", C.c_int64), ("target_handle", C.c_uint64),
                ("target_birth", C.c_uint64), ("target_pid", U32),
                ("native_winerror", U32), ("worker_error", U32),
                ("target_handles_closed", U32), ("finish_qpc", C.c_int64)]



def own_handle_types(win):
    """Read-only bounded current-process handle snapshot, no names/foreign PIDs.

    Diagnostic ABI pinned to the actual Windows 19045 amd64 control tuple.
    Unknown/unsupported responses fail closed. Never close runtime-owned handles.
    """
    nt = C.WinDLL("ntdll")
    nt.NtQueryInformationProcess.restype, nt.NtQueryInformationProcess.argtypes = (
        I32, [PTR, U32, PTR, U32, PTR])
    nt.NtQueryObject.restype, nt.NtQueryObject.argtypes = (I32, [PTR, U32, PTR, U32, PTR])
    buf, size = C.create_string_buffer(65536), U32()
    require(nt.NtQueryInformationProcess(win.k.GetCurrentProcess(), 51, buf, len(buf),
                                       C.byref(size)) == 0, "handles: snapshot unsupported")
    count = C.c_uint64.from_buffer(buf).value
    require(count < 1024 and 16 + count * 40 <= len(buf), "handles: snapshot ABI")
    result = {}
    for i in range(count):
        handle = C.c_uint64.from_buffer(buf, 16 + i * 40).value
        info, length = C.create_string_buffer(4096), U32()
        require(nt.NtQueryObject(handle, 2, info, len(info), C.byref(length)) == 0,
                "handles: type query")
        n, pointer = U16.from_buffer(info).value, PTR.from_buffer(info, 8).value
        require(n <= 512 and n % 2 == 0 and C.addressof(info) <= pointer
                and pointer + n <= C.addressof(info) + len(info), "handles: type ABI")
        result[handle] = C.wstring_at(pointer, n // 2)
    return result


class PrivateRuntime:
    """Bounded ordinary-CPython runtime copy, with byte-for-byte hash ledger."""
    def __init__(self, root):
        require(SAFETY_PASSED and isinstance(root, Disposable), "runtime: safety gate")
        self.root, self.path = root, root.path / "runtime"
        self.image, self.executed = self.path / "python.exe", False
        self.manifest, self.directories = [], []
        source = Path(sys.executable).parent
        self.path.mkdir()
        self.directories.append(self.path)
        names = ("python.exe", "python3.dll", "python%d%d.dll" % sys.version_info[:2],
                 "vcruntime140.dll", "vcruntime140_1.dll")
        inputs = [source / name for name in names if (source / name).is_file()]
        require(inputs and inputs[0].name == "python.exe", "runtime: executable")
        # Copy standard runtime only; never site-packages, user-site, profiles,
        # configuration, project libraries, Pythonw/Maya or arbitrary commands.
        for dirname in ("Lib", "DLLs"):
            for current, dirs, files in os.walk(source / dirname, followlinks=False):
                dirs[:] = sorted(d for d in dirs if d not in ("site-packages", "__pycache__")
                                 and not (Path(current) / d).is_symlink())
                inputs.extend(Path(current) / f for f in sorted(files)
                              if not f.endswith((".pyc", ".pyo")))
        cap, total = contract()["f2"], 0
        try:
            require(len(inputs) <= cap["runtime_copy_files"], "runtime: file cap")
            for src in inputs:
                stat = src.lstat()
                require(not src.is_symlink() and not getattr(stat, "st_file_attributes", 0) & 0x400
                        and stat.st_nlink == 1, "runtime: alias/reparse")
                total += stat.st_size
                require(total <= cap["runtime_copy_bytes"], "runtime: byte cap")
                relative = src.relative_to(source)
                target = self.path / relative
                missing = []
                parent = target.parent
                while not parent.exists():
                    missing.append(parent)
                    parent = parent.parent
                for directory in reversed(missing):
                    directory.mkdir()
                    self.directories.append(directory)
                original = file_hash(src)
                shutil.copyfile(src, target)
                self.manifest.append({"name": relative.as_posix(), "sha256": original,
                                      "bytes": stat.st_size})
                require(file_hash(target) == original, "runtime: copy hash")
            self.verify()
            OBSERVATIONS.append({"control": "PRIVATE_RUNTIME_STAGING", "files": len(inputs),
                                 "bytes": total, "manifest_digest": digest(self.manifest),
                                 "image_sha256": file_hash(self.image), "hash_verified": True})
        except BaseException:
            self.cleanup()
            raise

    def verify(self):
        require(self.path.parent == self.root.path and self.path.is_dir()
                and not self.path.is_symlink(), "runtime: private root")
        for item in self.manifest:
            p = self.path / item["name"]
            stat = p.lstat()
            require(stat.st_nlink == 1 and not p.is_symlink()
                    and not getattr(stat, "st_file_attributes", 0) & 0x400
                    and stat.st_size == item["bytes"] and file_hash(p) == item["sha256"],
                    "runtime: verification")
        # All verification streams have closed before any guard/API admission.

    def cleanup(self):
        if self.root.preserve or QUARANTINE:
            return
        # Delete only recorded copy outputs after all owned actors are retired.
        require(self.path.parent == self.root.path, "runtime: cleanup containment")
        for item in reversed(self.manifest):
            p = self.path / item["name"]
            require(p.is_relative_to(self.path), "runtime: cleanup escape")
            p.unlink()
        for directory in reversed(self.directories):
            directory.rmdir()


def run_supervised_call(win, root, kind, runtime=None):
    require(kind in ("blocking_file", "returned_hang", "image"), "experiment: fixed mode")
    if kind == "image":
        require(SAFETY_PASSED and isinstance(runtime, PrivateRuntime) and runtime.executed,
                "experiment: safety gate")
        runtime.verify()
    creator_job = target_job = mapping = actor = primary = target = guard = None
    duplicates, events, view = [], {}, None
    record = {"control": "F2_" + kind.upper(), "attempt": os.urandom(16).hex(),
              "capability_proof": False, "kernel_pending_proven": False,
              "late_assign_fallback": False, "target_resumed": False,
              "registered_qpc": qpc(win), "cleanup_complete": False}
    frequency = C.c_int64()
    win.check(win.k.QueryPerformanceFrequency(C.byref(frequency)))
    record["qpc_frequency"] = frequency.value
    try:
        creator_job, target_job = new_job(win, 2), new_job(win, 1)
        mapping = win.handle(win.k.CreateFileMappingW(C.c_void_p(-1), None, 4, 0, 4096, None))
        view = win.k.MapViewOfFile(mapping.raw, 0xF001F, 0, 0, 4096)
        require(view, "experiment: mapping")
        state = SharedCall.from_address(view)
        for name in ("ready", "start", "entry", "returned", "stop"):
            events[name] = win.event()
        roles = {"target_job": target_job, "mapping": mapping, **events}
        inherited = {}
        for name, handle in roles.items():
            copy = duplicate(win, handle.raw, inherit=True)
            duplicates.append(copy)
            inherited[name] = copy.raw
        image = Path(sys.executable) if runtime is None else runtime.image
        root.file("experiment.json").write_bytes(canonical({
            "kind": kind, "handles": inherited, "image": str(image),
            "creator_pid": os.getpid(), "fixed_target_argv": ["-I", "-S", "-B", "-c", "pass"]}))
        if kind == "blocking_file":
            root.file("fixture.bin").write_bytes(b"PRIVATE F2 BLOCKING FILE CONTROL\n")
            guard = RwhGuard(win, root)
        elif kind == "image":
            guard = RwhGuard(win, root, runtime)
        fixture = Path(__file__).parent / "offline_tests" / "owned_process_fixture.py"
        argv = [sys.executable, "-I", "-S", "-B", "-X", "utf8", str(fixture), "creator"]
        bootstrap = {}
        pi = atomic_create(win, Path(sys.executable), argv, root.path,
                           [creator_job.raw], [h.raw for h in duplicates], bootstrap)
        actor, primary = win.handle(pi.process), win.handle(pi.thread)
        for copy in duplicates:
            copy.close()
        record["bootstrap"] = bootstrap
        in_job = I32()
        win.check(win.k.IsProcessInJob(actor.raw, creator_job.raw, C.byref(in_job)))
        require(in_job.value == 1 and job_active(win, creator_job.raw) == 1,
                "experiment: atomic creator ownership")
        record["creator"] = native_instance(win, actor.raw)
        win.check(win.k.ResumeThread(primary.raw) == 1)
        require(win.wait(events["ready"].raw, Deadline.after(2)), "experiment: creator not ready")
        record["ready_qpc"] = state.ready_qpc
        start_at = time.monotonic()
        stop_at = start_at + contract()["f2"]["stop_after_seconds"]
        win.check(win.k.SetEvent(events["start"].raw))
        require(win.wait(events["entry"].raw, Deadline.after(0.5)), "experiment: entry not observed")
        record["entry_observed_qpc"] = qpc(win)
        while time.monotonic() < stop_at:
            if guard is not None and not guard.file.closed and guard.pending and win.k.WaitForSingleObject(guard.event.raw, 0) == 0:
                guard.observe_break(Deadline.after(0.1))
            if target is None and win.k.WaitForSingleObject(events["returned"].raw, 0) == 0:
                record["return_observed_qpc"] = qpc(win)
                if state.target_handle:
                    # Duplicate from the retained live creator after its return
                    # event. Never let the creator allocate a hidden parent handle.
                    target = duplicate(win, state.target_handle, actor.raw,
                                       access=0x1000 | 0x100000)
                    record["target"] = native_instance(win, target.raw)
                    require(record["target"] == {"pid": state.target_pid, "birth": state.target_birth},
                            "experiment: target instance")
                    for job, label in ((creator_job, "creator"), (target_job, "target")):
                        owned = I32()
                        win.check(win.k.IsProcessInJob(target.raw, job.raw, C.byref(owned)))
                        require(owned.value == 1, "experiment: atomic target " + label)
                    record["target_creation_time_jobs"] = True
            # Image ACK/release is an intervention before the fixed STOP
            # deadline, so native return can be recorded without extending STOP.
            if kind == "image" and not guard.file.closed and time.monotonic() >= (
                    start_at + contract()["f2"]["image_release_after_seconds"]):
                guard.close(release_only=True)
                record["image_release_qpc"] = guard.record["release_qpc"]
            # A bounded native event wait, not creator join/output/EOF.
            win.k.WaitForSingleObject(events["stop"].raw, 10)
        record.update(returned_before_stop=bool(state.returned_qpc),
                      stop_qpc=qpc(win), entry_qpc=state.entry_qpc)
    finally:
        record.setdefault("stop_qpc", qpc(win))
        deadline = Deadline.after(contract()["f2"]["cleanup_seconds"])
        stop_errors = []
        def settle(operation):
            try:
                operation()
            except BaseException as exc:
                stop_errors.append(type(exc).__name__ + ": " + str(exc))
        # Release the barrier first, without waiting for completion/drain.
        # Independent Job retirement must proceed even if guard/STOP IO fails.
        if guard is not None:
            settle(lambda: guard.close(release_only=True))
        if events.get("stop") is not None:
            settle(lambda: win.check(win.k.SetEvent(events["stop"].raw)))
        for job in (creator_job, target_job):
            if job is not None:
                settle(lambda job=job: win.check(win.k.TerminateJobObject(job.raw, 0xE052)))
        try:
            if actor is not None:
                def observe_actor():
                    require(win.wait(actor.raw, deadline), "experiment: creator exit unproved")
                    record["creator_exit_observed"] = True
                settle(observe_actor)
            if target is not None:
                def observe_target():
                    require(win.wait(target.raw, deadline), "experiment: target exit unproved")
                    record["target_exit_observed"] = True
                settle(observe_target)
            for job, label in ((creator_job, "creator"), (target_job, "target")):
                if job is not None:
                    def observe_job(job=job, label=label):
                        require(job_active(win, job.raw) == 0, "experiment: Job not empty")
                        record[label + "_job_active_final"] = 0
                    settle(observe_job)
            if guard is not None:
                settle(lambda: guard.close(deadline))
                record["guard"] = dict(guard.record)
            if view:
                record.update(native_return_qpc=state.returned_qpc or None,
                              native_winerror=state.native_winerror if state.returned_qpc else None,
                              worker_error=state.worker_error,
                              worker_closed_target_handles=bool(state.target_handles_closed))
            record["cleanup_complete"] = not stop_errors
            if stop_errors:
                root.preserve = True
        finally:
            if view:
                settle(lambda: win.check(win.k.UnmapViewOfFile(view)))
            for handle in (target, primary, actor, *duplicates, *events.values(),
                           mapping, target_job, creator_job):
                if handle is not None:
                    settle(handle.close)
            record.update(cleanup_qpc=qpc(win), parent_handles_closed=not stop_errors,
                          stop_errors=stop_errors)
            if stop_errors:
                root.preserve = True
                record["cleanup_complete"] = False
            OBSERVATIONS.append(record)
        if stop_errors:
            raise Incomplete("experiment: independent STOP incomplete")
    if kind == "blocking_file":
        require(record.get("guard", {}).get("ack_required") is True
                and not record["returned_before_stop"], "safety: blocking native control")
    elif kind == "returned_hang":
        require(record.get("target_creation_time_jobs") is True
                and record["returned_before_stop"] and record["native_winerror"] == 0,
                "safety: returned target ownership")
    else:
        record["outcome"] = ("ACK_REQUIRED_IMAGE_BREAK" if record.get("guard", {}).get("ack_required")
                             else "NO_ACK_REQUIRED_IMAGE_BREAK_OBSERVED")
        record["native_state"] = ("RETURNED" if record["returned_before_stop"]
                                  else "ENTRY_MARKER_WITHOUT_OBSERVED_RETURN")
    return record


def creator_fixture(win):
    """One fixed native call, then a bounded delivery hang. No target resume."""
    spec = strict_json((Path.cwd() / "experiment.json").read_bytes())
    exact_keys(spec, ("kind", "handles", "image", "creator_pid", "fixed_target_argv"), "creator spec")
    require(spec["kind"] in ("blocking_file", "returned_hang", "image"), "creator: kind")
    require(spec["fixed_target_argv"] == ["-I", "-S", "-B", "-c", "pass"], "creator: argv")
    handles = spec["handles"]
    exact_keys(handles, ("target_job", "mapping", "ready", "start", "entry", "returned", "stop"),
               "creator handles")
    view = win.k.MapViewOfFile(handles["mapping"], 0xF001F, 0, 0, 4096)
    require(view, "creator: mapping")
    state = SharedCall.from_address(view)
    process = primary = opened = None
    try:
        state.ready_qpc = qpc(win)
        win.check(win.k.SetEvent(handles["ready"]))
        require(win.wait(handles["start"], Deadline.after(2)), "creator: start deadline")
        def entering():
            state.entry_qpc = qpc(win)
            win.check(win.k.SetEvent(handles["entry"]))
        def returned(pi, error, ok):
            state.returned_qpc = qpc(win)
            state.native_winerror = error
            if ok:
                state.target_handle = pi.process
                instance = native_instance(win, pi.process)
                state.target_pid, state.target_birth = instance["pid"], instance["birth"]
            win.check(win.k.SetEvent(handles["returned"]))
        if spec["kind"] == "blocking_file":
            entering()
            raw = win.k.CreateFileW(str(Path.cwd() / "fixture.bin"), 0xC0000000, 7,
                                   None, 3, 0x200000 | 0x80, None)
            error = 0 if raw not in (None, C.c_void_p(-1).value) else C.get_last_error()
            state.returned_qpc, state.native_winerror = qpc(win), error
            if not error:
                opened = win.handle(raw)
            win.check(win.k.SetEvent(handles["returned"]))
        else:
            image = Path(spec["image"])
            require(image.name == "python.exe" and image.is_absolute(), "creator: image")
            if spec["kind"] == "image":
                require(image == Path.cwd() / "runtime" / "python.exe", "creator: private image")
            else:
                require(image == Path(sys.executable), "creator: fixed image")
            # No image verification/read between entry marker and native call.
            pi = atomic_create(win, image, [str(image), *spec["fixed_target_argv"]],
                               Path.cwd(), [handles["target_job"]],
                               entering=entering, returned=returned)
            process, primary = win.handle(pi.process), win.handle(pi.thread)
        win.wait(handles["stop"], Deadline.after(5))
    except BaseException:
        state.worker_error = 1
        raise
    finally:
        for handle in (opened, primary, process):
            if handle is not None:
                handle.close()
        state.target_handles_closed = 1
        state.finish_qpc = qpc(win)
        win.k.UnmapViewOfFile(view)
        for raw in handles.values():
            win.handle(raw).close()



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("policy", *sorted(PRIVILEGED)), nargs="?", default="policy")
    args = parser.parse_args()
    config = contract()
    if args.mode != "policy":
        config = dict(config, mode=args.mode)
    try:
        admission(config)
    except Refusal as exc:
        print(canonical({"status": "NOT_AUTHORIZED", "reason": str(exc),
                         "capability_proof": False}).decode("ascii"))
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
