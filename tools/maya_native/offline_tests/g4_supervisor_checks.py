"""Explicit G4-F1 controls; not ordinary discovery or any F0 proof cell.

ordinary CPython -I -S -B -X utf8 tools/maya_native/offline_tests/g4_supervisor_checks.py
Outputs one JSON report to stdout. No evidence/source/config file is overwritten.
Preserve stdout from the first run before any correction/retest.
"""
import copy
import argparse
import ctypes as C
import os
from pathlib import Path
import sys
import time
import struct
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import g4_supervisor as g


def receipt(stage="BEFORE", sequence=0, before=None, q=None, captured=10):
    value = {"version": 1, "stage": stage, "binding": {"epoch": "CONTROL",
             "pins": g.contract()["baseline"], "root_set": "SYNTHETIC_EMPTY",
             "namespace": "PRIVATE_CONTROL"}, "nonce": "a" * 32, "sequence": sequence,
             "captured_ns": captured, "complete": True, "raw_digest": "b" * 64,
             "before_digest": before, "q_digest": q}
    value["digest"] = g.digest(value)
    return value


def verifier(peer=None):
    return g.ReceiptVerifier(receipt()["binding"], "a" * 32,
                             {"source": "SYNTHETIC_CONTROL"} if peer is None else peer, 0)


def causal():
    # Explicit synthetic metadata. These events are NEVER observations.
    provider = g.contract()["etw"]["file_provider"]
    return {
        "version": 1, "source": "SYNTHETIC_CONTROL", "boot": "SYNTHETIC",
        "qpc_frequency": 10000000, "loss": {"events": 0, "log_buffers": 0,
        "realtime_buffers": 0}, "drained": True,
        "attempt": {"id": "synthetic", "pid": 1, "birth": 1, "tid": 2,
                    "thread_start": 1, "thread_end": 20, "target": "private-id",
                    "entry": 3, "returned": 10, "witness": 6,
                    "pre_entry": 2, "post_return": 11},
        "guard": {"target": "private-id", "acquired": 1, "break": 5,
                  "release": 8, "level": 7, "flags": 1},
        "events": [
            {"provider": provider, "version": 2, "width": 64, "opcode": 64,
             "qpc": 4, "irp": 100, "ttid": 2, "pid": 1, "birth": 1,
             "target": "private-id", "status": None},
            {"provider": provider, "version": 2, "width": 64, "opcode": 76,
             "qpc": 9, "irp": 100, "ttid": None, "pid": None, "birth": None,
             "target": None, "status": 0}],
        "cleanup": dict.fromkeys(("owned_exits", "handles_closed", "guard_released",
                                 "trace_stopped", "independent_q", "deadline_met"), True)}


class PolicyControls(unittest.TestCase):
    def test_default_and_all_proof_modes_refuse(self):
        with self.assertRaisesRegex(g.Refusal, "NOT_AUTHORIZED"):
            g.admission(g.contract())
        for mode in g.PRIVILEGED:
            with self.subTest(mode=mode):
                with self.assertRaisesRegex(g.Refusal, "NOT_AUTHORIZED"):
                    g.admission(dict(g.contract(), mode=mode))

    def test_valid_controls_and_invalid_configurations(self):
        self.assertEqual(g.admission(g.controls_config())["mode"], "CONTROLS")
        invalid = []
        for key, value in (("authorization", "AUTHORIZED"), ("version", True),
                           ("mode", "MAYA"), ("extra", 1)):
            candidate = copy.deepcopy(g.controls_config())
            candidate[key] = value
            invalid.append(candidate)
        candidate = copy.deepcopy(g.controls_config())
        candidate["limits"]["case_seconds"] = 21
        invalid.append(candidate)
        candidate = copy.deepcopy(g.controls_config())
        candidate["privileged"]["approval"] = "self-asserted"
        invalid.append(candidate)
        for candidate in invalid:
            with self.subTest(candidate=candidate):
                with self.assertRaises(g.Refusal):
                    g.admission(candidate)

    def test_strict_serialization(self):
        frame = g.encode_frame(receipt())
        self.assertEqual(g.decode_frame(frame), receipt())
        for bad in (frame[:-1], frame + b"x", b"\0\0\0\0", b"x" * 65537,
                    b'\x0d\0\0\0{"a":1,"a":2}', b'\x09\0\0\0{"a":NaN}'):
            with self.subTest(size=len(bad)):
                with self.assertRaises(g.Refusal):
                    g.decode_frame(bad)
        with self.assertRaises(g.Refusal):
            g.strict_json(b'{"a":1,"a":2}')
        with self.assertRaises(g.Refusal):
            g.strict_json(b'{"x":NaN}')
        with self.assertRaises(g.Refusal):
            g.encode_frame({"large": "a" * 65536})

    def test_receipt_before_after_and_replay(self):
        peer = {"source": "SYNTHETIC_CONTROL"}
        v = verifier()
        first = receipt()
        self.assertFalse(v.accept(g.encode_frame(first), peer, 10)["capability_proof"])
        after = receipt("AFTER", 1, first["digest"], "c" * 64, 11)
        self.assertFalse(v.accept(g.encode_frame(after), peer, 11, "c" * 64)["capability_proof"])
        with self.assertRaisesRegex(g.Refusal, "sequence"):
            v.accept(g.encode_frame(after), peer, 11, "c" * 64)

    def test_recomputed_digest_does_not_authenticate(self):
        forged = receipt()
        forged["binding"] = dict(forged["binding"], namespace="FORGED")
        forged["digest"] = g.digest({k: v for k, v in forged.items() if k != "digest"})
        self.assertEqual(forged["digest"], g.digest({k: v for k, v in forged.items() if k != "digest"}))
        with self.assertRaisesRegex(g.Refusal, "source"):
            verifier().accept(g.encode_frame(forged), {"source": "WRONG"}, 10)
        with self.assertRaisesRegex(g.Refusal, "binding"):
            verifier().accept(g.encode_frame(forged), {"source": "SYNTHETIC_CONTROL"}, 10)

    def test_receipt_negative_bindings(self):
        for change in ({"complete": False}, {"sequence": True}, {"version": True},
                       {"captured_ns": -1}, {"captured_ns": 11}, {"nonce": "c" * 32},
                       {"stage": "AFTER"}, {"raw_digest": "bad"}, {"extra": 1}):
            value = receipt()
            value.update(change)
            value["digest"] = g.digest({k: v for k, v in value.items() if k != "digest"})
            with self.subTest(change=change):
                with self.assertRaises(g.Refusal):
                    verifier().accept(g.encode_frame(value), {"source": "SYNTHETIC_CONTROL"}, 10)
        with self.assertRaisesRegex(g.Refusal, "freshness"):
            verifier().accept(g.encode_frame(receipt()), {"source": "SYNTHETIC_CONTROL"},
                              30_000_000_011)

    def test_pre_entry_and_post_return(self):
        self.assertEqual(g.classify_native(3, 10, 2), "PRE_ENTRY")
        self.assertEqual(g.classify_native(3, 10, 11), "RETURNED_DELIVERY_PENDING")
        self.assertEqual(g.classify_native(3, None, 6), "NATIVE_INTERVAL_UNPROVEN")

    def test_causal_pair_uses_event_time(self):
        value = causal()
        value["events"].reverse()  # Arrival order cannot change timestamp pairing.
        self.assertFalse(g.validate_causal_evidence(value)["capability_proof"])

    def test_wrong_ttid_target_omitted_begin_and_early_completion(self):
        for kind in ("ttid", "target", "missing", "early", "irp", "birth"):
            value = causal()
            if kind == "ttid":
                value["events"][0]["ttid"] = 999
            elif kind == "target":
                value["events"][0]["target"] = "wrong"
            elif kind == "missing":
                value["events"].pop(0)
            elif kind == "early":
                value["events"][1]["qpc"] = 5
            elif kind == "irp":
                value["events"][1]["irp"] = 101
            else:
                value["events"][0]["birth"] = 2
            with self.subTest(kind=kind):
                with self.assertRaises(g.Refusal):
                    g.validate_causal_evidence(value)

    def test_loss_schema_drain_ack_and_cleanup_refuse(self):
        variants = []
        for key in causal()["loss"]:
            value = causal()
            value["loss"][key] = 1
            variants.append(value)
        for key in ("drained",):
            value = causal()
            value[key] = False
            variants.append(value)
        value = causal()
        value["events"][0]["width"] = 32
        variants.append(value)
        value = causal()
        value["guard"]["flags"] = 0
        variants.append(value)
        value = causal()
        value["cleanup"]["independent_q"] = False
        variants.append(value)
        value = causal()
        value["events"] *= 2049
        variants.append(value)
        for value in variants:
            with self.assertRaises(g.Refusal):
                g.validate_causal_evidence(value)

    def test_deadline_and_endpoint_policy(self):
        for seconds in (0, -1, 21, float("nan"), float("inf"), True):
            with self.assertRaises(g.Refusal):
                g.Deadline.after(seconds)
        with self.assertRaises(g.Refusal):
            g.Deadline(time.monotonic() - 1).milliseconds()
        for endpoint in ("", "../owner", r"\\remote\pipe\bad", "A" * 32):
            with self.assertRaises(g.Refusal):
                g.endpoint_name(endpoint)


@unittest.skipUnless(os.name == "nt" and C.sizeof(C.c_void_p) == 8, "Windows amd64 only")
class WindowsControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Explicit first-use control, reported like all other native operations.
        # Windows runtime DLLs retain lazy initialization handles. Establish the
        # total-process baseline after initialization, then require zero delta
        # for every measured control; no per-test leak tolerance.
        win = g.Win()
        win.k.GetProcessHandleCount.restype = g.I32
        win.k.GetProcessHandleCount.argtypes = [g.PTR, g.PTR]
        def count():
            n = g.U32()
            win.check(win.k.GetProcessHandleCount(win.k.GetCurrentProcess(), C.byref(n)))
            return n.value
        before = count()
        root = g.Disposable(g.controls_config())
        child = pipe = None
        try:
            token = win.token()
            win.identity(win.k.GetCurrentProcess())
            pipe = g.ReceiptPipe(win, os.urandom(16).hex(), token["sid"])
            pipe.close()
            child = g.OwnedProcess(win, root)
            child.cleanup()
        finally:
            if pipe is not None:
                pipe.close()
            if child is not None:
                child.cleanup()
            root.cleanup()
        g.OBSERVATIONS.append({"control": "EXPLICIT_FIRST_USE_INITIALIZATION",
                               "initial_handles": before, "baseline_handles": count(),
                               "all_owned_handles_closed": True,
                               "capability_proof": False})

    def setUp(self):
        self.win = g.Win()
        self.win.k.GetProcessHandleCount.restype = g.I32
        self.win.k.GetProcessHandleCount.argtypes = [g.PTR, g.PTR]
        self.root = g.Disposable(g.controls_config())
        self.initial_handles = self.handles()

    def handles(self):
        n = g.U32()
        self.win.check(self.win.k.GetProcessHandleCount(self.win.k.GetCurrentProcess(), C.byref(n)))
        return n.value

    def tearDown(self):
        # Failed/unresolved runs preserve the fixture root and report INCOMPLETE.
        if g.QUARANTINE:
            self.root.preserve = True
        self.root.cleanup()
        final_handles = self.handles()
        g.OBSERVATIONS.append({"control": self.id(), "initial_handles": self.initial_handles,
                               "final_handles": final_handles,
                               "unresolved_io": len(g.QUARANTINE)})
        self.assertEqual(len(g.QUARANTINE), 0, "unresolved native IO")
        self.assertEqual(final_handles, self.initial_handles, "native handle leak")

    def test_fixed_suspended_process_and_retained_handle_cleanup(self):
        child = g.OwnedProcess(self.win, self.root)
        try:
            self.assertTrue(child.ledger["assigned"])
            self.assertFalse(child.wait(g.Deadline.after(0.05)))
            self.assertFalse(child.resumed)
        finally:
            child.cleanup()
        self.assertTrue(child.exited and child.closed)
        with self.assertRaises(g.Refusal):
            child.resume()
        with self.assertRaises(g.Refusal):
            child.wait(g.Deadline.after(1))

    def test_resumed_fixture_bounded_termination(self):
        child = g.OwnedProcess(self.win, self.root)
        try:
            child.resume()
            self.assertFalse(child.wait(g.Deadline.after(0.1)))
        finally:
            child.cleanup()
        self.assertTrue(child.ledger["exit_observed"] and child.ledger["handles_closed"])
        self.assertLess(child.ledger["cleanup_ns"] - child.ledger["registered_ns"],
                        20_000_000_000)

    def test_data_file_rwh_request_break_release(self):
        self.root.file("fixture.bin").write_bytes(b"PRIVATE G4 DATA FIXTURE\n")
        guard = g.RwhGuard(self.win, self.root)
        child = None
        try:
            child = g.OwnedProcess(self.win, self.root, "open")
            child.resume()
            observation = guard.observe_break(g.Deadline.after(3))
            self.assertFalse(observation["capability_proof"])
            if observation["ack_required"]:
                self.assertFalse(child.wait(g.Deadline.after(0.05)))
            guard.close()
            self.assertTrue(child.wait(g.Deadline.after(2)))
            self.assertEqual(child.ledger["exit_code"], 0)
        finally:
            # Barrier release always precedes termination/cleanup.
            guard.close()
            if child is not None:
                child.cleanup()

    def test_pipe_no_client_deadline_cancel_and_close(self):
        token = self.win.token()
        pipe = g.ReceiptPipe(self.win, os.urandom(16).hex(), token["sid"])
        try:
            with self.assertRaisesRegex(g.Refusal, "deadline"):
                pipe.connect(g.Deadline.after(0.05))
        finally:
            pipe.close()

    def exchange(self, wrong_instance=False):
        token = self.win.token()
        parent = self.win.identity(self.win.k.GetCurrentProcess())
        self.root.file("peer.json").write_bytes(g.canonical({"process": parent, "token": token}))
        self.root.file("frame.bin").write_bytes(g.encode_frame(receipt()))
        endpoint = os.urandom(16).hex()
        pipe = g.ReceiptPipe(self.win, endpoint, token["sid"])
        child = None
        try:
            child = g.OwnedProcess(self.win, self.root, "pipe", endpoint)
            child_token = self.win.token(child.process.raw)
            child.resume()
            deadline = g.Deadline.after(3)
            pipe.connect(deadline)
            expected = parent if wrong_instance else child.peer
            if wrong_instance:
                with self.assertRaisesRegex(g.Refusal, "client instance"):
                    pipe.read_authenticated(child.process.raw, expected, child_token, deadline)
                g.OBSERVATIONS.append({"control": "same_token_wrong_instance",
                                       "first_rejection": "client instance",
                                       "capability_proof": False})
            else:
                frame, auth = pipe.read_authenticated(
                    child.process.raw, expected, child_token, deadline)
                self.assertEqual(g.decode_frame(frame), receipt())
                self.assertFalse(verifier(auth).accept(frame, auth, 10)["capability_proof"])
                g.OBSERVATIONS.append({"control": "same_token_pipe",
                                       "authenticated_peer": auth, "capability_proof": False})
            pipe.close()
            self.assertTrue(child.wait(g.Deadline.after(2)))
            self.assertEqual(child.ledger["exit_code"], 0)
        finally:
            pipe.close()
            if child is not None:
                child.cleanup()

    def test_same_token_local_pipe_authentication_control(self):
        self.exchange()

    def test_live_wrong_process_instance_rejection(self):
        self.exchange(wrong_instance=True)



@unittest.skipUnless(os.name == "nt" and C.sizeof(C.c_void_p) == 8, "Windows amd64 only")
class F2SafetyControls(WindowsControls):
    # Suite explicitly selects these three methods, without duplicating F1.
    def test_atomic_job_attribute_rejects_non_job(self):
        event = self.win.event()
        try:
            with self.assertRaises(OSError):
                g.atomic_create(self.win, Path(sys.executable),
                                [sys.executable, "-I", "-S", "-B", "-c", "pass"],
                                self.root.path, [event.raw])
        finally:
            event.close()

    def test_blocking_native_call_independent_stop(self):
        r = g.run_supervised_call(self.win, self.root, "blocking_file")
        self.assertTrue(r["cleanup_complete"] and r["creator_exit_observed"])
        self.assertFalse(r["returned_before_stop"] or r["kernel_pending_proven"])
        self.assertLess((r["cleanup_qpc"] - r["stop_qpc"]) / r["qpc_frequency"], 2)

    def test_returned_call_delivery_hang_independent_stop(self):
        r = g.run_supervised_call(self.win, self.root, "returned_hang")
        self.assertTrue(r["cleanup_complete"] and r["target_creation_time_jobs"])
        self.assertTrue(r["target_exit_observed"] and r["returned_before_stop"])


class F2ImageControl(WindowsControls):
    def test_private_runtime_image_rwh(self):
        self.assertTrue(g.SAFETY_PASSED, "safety controls must pass first")
        runtime = g.PrivateRuntime(self.root)
        child = None
        try:
            before = g.own_handle_types(self.win)
            child = g.OwnedProcess(self.win, self.root, runtime=runtime)
            child.resume()
            self.assertTrue(child.wait(g.Deadline.after(7)))
            self.assertEqual(child.ledger["exit_code"], 0)
            child.cleanup()
            after = g.own_handle_types(self.win)
            additions = [after[h] for h in set(after) - set(before)]
            self.assertTrue(set(before) <= set(after))
            self.assertTrue(all(t == "EtwRegistration" for t in additions),
                            "unexplained handle growth during private runtime validation")
            g.OBSERVATIONS.append({"control": "PRIVATE_RUNTIME_FIRST_USE",
                                   "initial_handles": len(before), "baseline_handles": len(after),
                                   "new_handle_types": additions,
                                   "runtime_handles_retained_until_controller_exit": True})
            # Exact zero-growth measurement starts after recorded initialization,
            # as for F1. Any non-registration growth remains a failure.
            self.initial_handles = self.handles()
            runtime.executed = True
            r = g.run_supervised_call(self.win, self.root, "image", runtime)
            self.assertTrue(r["cleanup_complete"])
            self.assertFalse(r["kernel_pending_proven"])
        finally:
            if child is not None:
                child.cleanup()
            runtime.cleanup()



def raw_etw(opcode=64, version=3, stamp=None, record_id=None, ttid=2, irp=100, path=None):
    path = r"\Device\SYNTHETIC\python.exe" if path is None else path
    stamp = (4 if opcode == 64 else 9) if stamp is None else stamp
    header = {"provider": g.FILEIO_GUID, "version": version, "flags": 0x140,
              "opcode": opcode, "qpc": stamp, "header_pid": 999, "header_tid": 888,
              "boot": "SYNTHETIC_BOOT", "record_id": str(opcode) if record_id is None else record_id,
              "origin": "SYNTHETIC_CONTROL"}
    if opcode == 64:
        layout = "<QQQIII" if version == 2 else "<QQIIII"
        fields = (irp, ttid, 200, 1, 0x80, 7) if version == 2 else (irp, 200, ttid, 1, 0x80, 7)
        payload = struct.pack(layout, *fields) + path.encode("utf-16-le") + b"\0\0"
    else:
        payload = struct.pack("<QQI", irp, 0, 0)
    return header, payload


def decoded_etw(opcode=64, **kwargs):
    return g.decode_file_io(*raw_etw(opcode, **kwargs))


def correlation_inputs():
    attempt = {"id": "SYNTHETIC_ATTEMPT", "entry": 3, "break": 5,
               "witness": 6, "release": 8, "returned": 10}
    thread = {"pid": 1, "birth": 1, "tid": 2, "start": 1, "end": 20, "boot": "SYNTHETIC_BOOT"}
    target = {"volume": 1, "file_id": "b" * 32, "nt_path": r"\Device\SYNTHETIC\python.exe"}
    target["identity_digest"] = g.digest(target)
    return [[decoded_etw(), decoded_etw(76)], attempt, thread, target, {
        "events": 0, "log_buffers": 0, "realtime_buffers": 0}, True, 6]


class F3DecoderControls(unittest.TestCase):
    def test_v2_v3_binary_decoding(self):
        for version in (2, 3):
            e = decoded_etw(version=version)
            self.assertEqual((e["irp"], e["ttid"], e["file_object"]), (100, 2, 200))
            self.assertEqual(e["open_path"], r"\Device\SYNTHETIC\python.exe")
            self.assertEqual((e["header_pid"], e["header_tid"]), (999, 888))
            end = decoded_etw(76, version=version)
            self.assertEqual(end["irp"], e["irp"])
            self.assertIsNone(end["ttid"])
            self.assertIsNone(end["open_path"])

    def test_event_record_adapter_copies_native_layout(self):
        h, raw = raw_etw()
        memory = C.create_string_buffer(raw)
        rec = g.EventRecord()
        rec.header.size, rec.header.flags = 80, h["flags"]
        rec.header.provider.d1, rec.header.provider.d2, rec.header.provider.d3 = (
            0x90cbdc39, 0x4a3e, 0x11d1)
        rec.header.provider.d4[:] = bytes.fromhex("84f40000f80464e3")
        rec.header.descriptor.version, rec.header.descriptor.opcode = 3, 64
        rec.header.timestamp, rec.header.pid, rec.header.tid = 4, 999, 888
        rec.user_length, rec.user_data = len(raw), C.cast(memory, g.PTR)
        copied = g.copy_file_io_record(rec, "SYNTHETIC_BOOT", "adapter", "SYNTHETIC_CONTROL")
        self.assertEqual(copied["ttid"], 2)
        memory[0] = b"x"  # Decoder owns a copy, not a callback buffer reference.
        self.assertEqual(copied["irp"], 100)
        rec.extended_count = 1
        with self.assertRaises(g.Refusal):
            g.copy_file_io_record(rec, "SYNTHETIC_BOOT", "adapter")
        rec.extended_count, rec.user_length = 0, 0
        with self.assertRaises(g.Refusal):
            g.copy_file_io_record(rec, "SYNTHETIC_BOOT", "adapter")

    def test_truncated_unknown_header_and_bad_utf16_refuse(self):
        h, raw = raw_etw()
        for bad in (raw[:-1], raw[:-2], raw[:31], raw[:-2] + b"x\0",
                    raw[:32] + b"\0\0" + raw[32:], raw[:32] + b"\0\xd8\0\0"):
            with self.subTest(payload_bytes=len(bad)):
                with self.assertRaises(g.Refusal):
                    g.decode_file_io(h, bad)
        for change in ({"version": 4}, {"flags": 0x120}, {"flags": 320.0},
                       {"opcode": 64.0}, {"provider": "unreviewed"}, {"qpc": True}):
            with self.subTest(change=change):
                with self.assertRaises(g.Refusal):
                    g.decode_file_io(dict(h, **change), raw)
        with self.assertRaises(g.Refusal):
            g.decode_file_io(h, b"x" * 65537)

    def test_arrival_reordering_is_safe_but_not_capability_proof(self):
        args = correlation_inputs()
        args[0].reverse()
        r = g.correlate_file_io(*args)
        self.assertEqual(r["status"], "CORRELATION_VALIDATED_UNATTESTED")
        self.assertFalse(r["kernel_pending_proven"] or r["capability_proof"])

    def test_missing_create_and_opend_refuse(self):
        for index in (0, 1):
            args = correlation_inputs()
            args[0].pop(index)
            with self.assertRaises(g.Refusal):
                g.correlate_file_io(*args)

    def test_duplicate_records_payloads_and_irp_reuse_refuse(self):
        for index, same_id in ((0, True), (1, True), (0, False), (1, False)):
            args = correlation_inputs()
            extra = dict(args[0][index])
            if not same_id:
                extra["record_id"] += "duplicate"
            args[0].append(extra)
            with self.assertRaises(g.Refusal):
                g.correlate_file_io(*args)
        args = correlation_inputs()
        args[0].append(decoded_etw(64, stamp=7, record_id="reused"))
        with self.assertRaisesRegex(g.Refusal, "IRP"):
            g.correlate_file_io(*args)

    def test_temporally_reordered_events_refuse(self):
        for begin, end in ((7, 9), (4, 2), (4, 7), (4, 11)):
            args = correlation_inputs()
            args[0] = [decoded_etw(stamp=begin), decoded_etw(76, stamp=end)]
            with self.assertRaises(g.Refusal):
                g.correlate_file_io(*args)

    def test_wrong_thread_generation_and_boot_refuse(self):
        args = correlation_inputs()
        args[0][0] = decoded_etw(ttid=777)
        with self.assertRaises(g.Refusal):
            g.correlate_file_io(*args)
        for change in ({"tid": 7}, {"start": 5}, {"end": 7}, {"boot": "other_boot"}):
            args = correlation_inputs()
            args[2].update(change)
            with self.assertRaises(g.Refusal):
                g.correlate_file_io(*args)

    def test_wrong_target_identity_refuses(self):
        args = correlation_inputs()
        args[0][0] = decoded_etw(path=r"\Device\SYNTHETIC\foreign.exe")
        with self.assertRaises(g.Refusal):
            g.correlate_file_io(*args)
        args = correlation_inputs()
        args[3]["file_id"] = "c" * 32  # Digest no longer binds the frozen identity.
        with self.assertRaises(g.Refusal):
            g.correlate_file_io(*args)

    def test_all_loss_counters_and_missing_drain_refuse(self):
        for key in ("events", "log_buffers", "realtime_buffers"):
            args = correlation_inputs()
            args[4][key] = 1
            with self.assertRaisesRegex(g.Refusal, "loss"):
                g.correlate_file_io(*args)
        args = correlation_inputs()
        args = (*args[:5], False, args[6])
        with self.assertRaises(g.Refusal):
            g.correlate_file_io(*args)

    def test_unpaired_irp_and_event_caps_refuse(self):
        args = correlation_inputs()
        args[0][1] = decoded_etw(76, irp=101)
        with self.assertRaises(g.Refusal):
            g.correlate_file_io(*args)
        args = correlation_inputs()
        args[0] *= 2049
        with self.assertRaises(g.Refusal):
            g.correlate_file_io(*args)

    def test_returned_delivery_pending_never_genuinely_pending(self):
        args = correlation_inputs()
        args = (*args[:6], 11)
        r = g.correlate_file_io(*args)
        self.assertEqual(r["native_state"], "RETURNED_DELIVERY_PENDING")
        self.assertFalse(r["kernel_pending_proven"])
        self.assertEqual(g.classify_native(3, 10, 100), "RETURNED_DELIVERY_PENDING")

    def test_version_match_does_not_authorize_f0(self):
        old, pinned = g.runtime_applicability((3, 12, 14)), g.runtime_applicability((3, 13, 15))
        self.assertFalse(old["version_pin_matches"])
        self.assertTrue(pinned["version_pin_matches"])
        self.assertFalse(old["f0_environment_ready"] or pinned["f0_environment_ready"])
        self.assertFalse(g.runtime_applicability((3, 13, 14))["controls_version_admitted"])


class F3WindowsControls(WindowsControls):
    def test_private_file_identity_is_stable(self):
        self.root.file("fixture.bin").write_bytes(b"F3 PRIVATE IDENTITY CONTROL")
        first = g.capture_private_target(self.win, self.root)
        self.assertEqual(first, g.capture_private_target(self.win, self.root))
        self.assertEqual(len(first["file_id"]), 32)
        g.OBSERVATIONS.append({"control": "F3_PRIVATE_TARGET_IDENTITY", "volume": first["volume"],
                               "file_id": first["file_id"], "identity_digest": first["identity_digest"],
                               "nt_path_sha256": g.digest(first["nt_path"]), "nofollow": True})

    def test_actual_return_with_withheld_delivery(self):
        r = g.run_supervised_call(self.win, self.root, "delayed_delivery")
        self.assertGreater(r["native_return_qpc"], r["entry_qpc"])
        self.assertIsNone(r["result_delivery_qpc"])
        self.assertEqual(r["native_state"], "RETURNED_DELIVERY_PENDING")
        self.assertFalse(r["kernel_pending_proven"])
        self.assertGreater(r["creator_tid"], 0)
        self.assertTrue(r["cleanup_complete"] and r["target_exit_observed"])

    def test_controller_death_during_blocking_native_call(self):
        r = g.check_controller_death(self.win, self.root, "blocking_file")
        self.assertTrue(r["controller_exit_observed"] and r["creator_exit_observed"])
        self.assertFalse(r["explicit_descendant_termination"])
        self.assertEqual(r["outer_job_active_final"], 0)

    def test_controller_death_after_returned_target(self):
        r = g.check_controller_death(self.win, self.root, "returned_hang")
        self.assertTrue(r["controller_exit_observed"] and r["creator_exit_observed"]
                        and r["target_exit_observed"])
        self.assertFalse(r["explicit_descendant_termination"])
        self.assertEqual(r["outer_job_active_final"], 0)


class RecordingResult(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.records = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.records.append({"test": test.id(), "status": "PASS"})

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.records.append({"test": test.id(), "status": "FAIL", "first_failure":
                             self._exc_info_to_string(err, test)})

    def addError(self, test, err):
        super().addError(test, err)
        self.records.append({"test": test.id(), "status": "ERROR", "first_failure":
                             self._exc_info_to_string(err, test)})

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.records.append({"test": test.id(), "status": "NOT_RUN", "reason": reason})

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self.records.append({"test": subtest.id(), "status": "FAIL", "first_failure":
                                 self._exc_info_to_string(err, test)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--f2-safety", action="store_true")
    parser.add_argument("--f2-image", action="store_true")
    parser.add_argument("--f3", action="store_true")
    args = parser.parse_args()
    g.admission(g.controls_config())
    g.require(g.runtime_applicability()["controls_version_admitted"], "runtime: unapproved controls version")
    if args.f3:
        args.f2_image = True
    suite = unittest.TestSuite()
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(PolicyControls))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(WindowsControls))
    result = RecordingResult()
    suite.run(result)
    if args.f2_safety or args.f2_image:
        if result.wasSuccessful() and not result.skipped:
            safety = unittest.TestSuite(F2SafetyControls(name) for name in (
                "test_atomic_job_attribute_rejects_non_job",
                "test_blocking_native_call_independent_stop",
                "test_returned_call_delivery_hang_independent_stop"))
            safety.run(result)
        g.SAFETY_PASSED = result.wasSuccessful() and not result.skipped and not g.QUARANTINE
        if args.f2_image and g.SAFETY_PASSED:
            unittest.TestSuite([F2ImageControl("test_private_runtime_image_rwh")]).run(result)
        elif args.f2_image:
            result.records.append({"test": "F2ImageControl", "status": "NOT_RUN",
                                   "reason": "independent creation/STOP safety gate failed"})
    if args.f3:
        unittest.defaultTestLoader.loadTestsFromTestCase(F3DecoderControls).run(result)
        if result.wasSuccessful() and not result.skipped and not g.QUARANTINE:
            unittest.TestSuite(F3WindowsControls(name) for name in (
                "test_private_file_identity_is_stable",
                "test_actual_return_with_withheld_delivery",
                "test_controller_death_during_blocking_native_call",
                "test_controller_death_after_returned_target")).run(result)
    report = {"scope": "G4-F3 NONPRIVILEGED CONTROLS" if args.f3 else "G4-F2 NONPRIVILEGED CONTROLS" if (args.f2_safety or args.f2_image)
              else "G4-F1 NONPRIVILEGED CONTROLS", "capability_proof": False,
              "python": sys.version, "platform": sys.platform, "host": list(sys.getwindowsversion()),
              "executed": result.testsRun, "skipped": len(result.skipped), "records": result.records,
              "observations": g.OBSERVATIONS, "unresolved_io": len(g.QUARANTINE),
              "safety_gate_passed": g.SAFETY_PASSED,
              "runtime_applicability": g.runtime_applicability(),
              "proof_cells": dict.fromkeys(g.PRIVILEGED, "NOT_RUN")}
    print(g.canonical(report).decode("ascii"))
    return 0 if result.wasSuccessful() and not result.skipped and not g.QUARANTINE else 1


if __name__ == "__main__":
    raise SystemExit(main())
