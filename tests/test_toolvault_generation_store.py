"""Synthetic SQLite generation, publication and recovery tests."""
import ctypes
import json
import os
import queue
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from dataclasses import asdict, replace
from pathlib import Path
from unittest import mock

from toolvault.core.generation_store import GenerationError, GenerationStore
from toolvault.core.inventory_intake import (
    Batch, FILETIME_UNIX_EPOCH, IntakeError, Observation, Provenance, validate_batch,
)
from toolvault.core.inventory_registry import InventoryRegistry, RegistryError


def synthetic_batch(operation="op-a", parent=None, size=10):
    provenance = (
        Provenance("prov-gen", "GENERATION", "fixture-source", "fixture-root",
                   "manual_record", "ref-gen", "UNKNOWN", "UNKNOWN"),
        Provenance("prov-file", "SOURCE", "fixture-source", "fixture-root",
                   "manual_record", "ref-file", "UNKNOWN", "UNKNOWN"),
    )
    observations = (
        Observation("obs-dir", 0, "fixture-source", "fixture-root", "nested",
                    "DIRECTORY", 42, "1" * 32, 0, FILETIME_UNIX_EPOCH, "prov-file"),
        Observation("obs-file", 1, "fixture-source", "fixture-root", "nested/tool.py",
                    "FILE", 42, "2" * 32, size, FILETIME_UNIX_EPOCH + 100,
                    "prov-file"),
    )
    return Batch("fixture-source", "fixture-root", operation, parent,
                 "SYNTHETIC_FIXTURE", "synthetic-v1", "prov-gen",
                 provenance, observations)


def control(store):
    return sqlite3.connect(store.control_path)


# Test-only child scripts. READY is emitted only after reaching the named phase;
# the parent terminates that exact child, then a different process reopens SQLite.
CRASH_CHILD = r"""
import json, sys, threading
from pathlib import Path
from toolvault.core.generation_store import GenerationStore
from toolvault.core.inventory_intake import Batch
store = GenerationStore.open(Path(sys.argv[1]), sys.argv[2])
batch = Batch.from_mapping(json.loads(sys.argv[3]))
phase = sys.argv[4]
def stop_at(name):
    if name == phase:
        print('READY:' + name, flush=True)
        threading.Event().wait()
if phase == 'before_build':
    original = store._seal
    def before_build(*args):
        stop_at('before_build')
        return original(*args)
    store._seal = before_build
elif phase == 'after_verified_file':
    original = store._verify_file
    reached = [False]
    def after_verified_file(row):
        result = original(row)
        if row['state'] == 'SEALED' and not reached[0]:
            reached[0] = True
            stop_at('after_verified_file')
        return result
    store._verify_file = after_verified_file
store.ingest(batch, fault=stop_at)
"""

PINNED_READER_CHILD = r"""
import json, sys
from pathlib import Path
from toolvault.core.generation_store import GenerationStore
store = GenerationStore.open(Path(sys.argv[1]), sys.argv[2])
with store.pin() as pinned:
    print('READY:' + pinned.result.generation_id, flush=True)
    if sys.stdin.readline().strip() != 'CONTINUE':
        raise SystemExit(3)
    size = pinned.registry.connection.execute(
        'SELECT size_bytes FROM file_candidate').fetchone()[0]
    print(json.dumps({'generation_id': pinned.result.generation_id,
                      'revision': pinned.registry.revision, 'size': size}),
          flush=True)
"""

REJECTED_READER_CHILD = r"""
import json, sys
from pathlib import Path
from toolvault.core.generation_store import GenerationStore
store = GenerationStore.open(Path(sys.argv[1]), sys.argv[2])
try:
    with store.pin():
        result = 'UNEXPECTED_READ'
except Exception as exc:
    result = type(exc).__name__
print(json.dumps({'result': result}), flush=True)
"""

RESTART_CHILD = r"""
import json, sqlite3, sys
from contextlib import closing
from pathlib import Path
from toolvault.core.generation_store import GenerationStore
store = GenerationStore.open(Path(sys.argv[1]), sys.argv[2])
report = store.recover()
with closing(sqlite3.connect(store.control_path)) as db:
    pointer = db.execute('SELECT generation_id,epoch FROM active_pointer').fetchone()
    rows = db.execute('SELECT state,count(*) FROM generation GROUP BY state').fetchall()
    event_count = db.execute('SELECT count(*) FROM generation_event').fetchone()[0]
    generations = db.execute(
        'SELECT generation_id,parent_id,registry_revision,content_sha256,state '
        'FROM generation ORDER BY created_at,generation_id').fetchall()
    publications = db.execute(
        "SELECT generation_id,pointer_epoch FROM generation_event "
        "WHERE event_kind='PUBLISHED' ORDER BY event_id").fetchall()
    integrity = db.execute('PRAGMA integrity_check').fetchone()[0]
    foreign_keys = db.execute('PRAGMA foreign_key_check').fetchall()
with closing(store._connect()) as db:
    journal_mode = db.execute('PRAGMA journal_mode').fetchone()[0]
    synchronous = db.execute('PRAGMA synchronous').fetchone()[0]
with store.pin() as pinned:
    selected = pinned.result.generation_id
sidecars = sorted(entry.name for entry in store.root.iterdir()
                  if entry.name.endswith(('-journal', '-wal', '-shm')))
print(json.dumps({'pointer': pointer, 'states': rows, 'events': event_count,
                  'generations': generations, 'publications': publications,
                  'journal_mode': journal_mode,
                  'synchronous': synchronous, 'sidecars': sidecars,
                  'integrity': integrity, 'foreign_keys': foreign_keys,
                  'selected': selected, 'recovery': report}), flush=True)
"""


HOT_JOURNAL_CHILD = r"""
import sqlite3, sys, threading
from pathlib import Path
db = sqlite3.connect(Path(sys.argv[1]), isolation_level=None)
db.execute('PRAGMA foreign_keys=ON')
db.execute('PRAGMA journal_mode=DELETE')
db.execute('PRAGMA synchronous=EXTRA')
db.execute('PRAGMA cache_size=1')
db.execute('PRAGMA cache_spill=ON')
db.execute('BEGIN IMMEDIATE')
for index in range(1500):
    db.execute(
        'INSERT INTO generation_event(generation_id,operation_id,event_kind,'
        'expected_parent_id,input_receipt_sha256,content_sha256,pointer_epoch) '
        'VALUES(?,?,?,?,?,?,?)',
        (sys.argv[2], 'hot-' + str(index), 'STAGED', None, '0' * 64,
         '0' * 64, None))
print('READY:hot', flush=True)
threading.Event().wait()
"""


class GenerationStoreTests(unittest.TestCase):
    def setUp(self):
        self.store = GenerationStore.create()
        root = self.store.root

        def cleanup():
            resolved = root.resolve()
            temp = Path(tempfile.gettempdir()).resolve()
            self.assertEqual(resolved.parent, temp)
            self.assertTrue(resolved.name.startswith("toolvault-private-"))
            shutil.rmtree(resolved)
        self.addCleanup(cleanup)

    def active_id(self):
        with closing(control(self.store)) as db:
            return db.execute("SELECT generation_id FROM active_pointer").fetchone()[0]

    def rows(self):
        with closing(control(self.store)) as db:
            return db.execute(
                "SELECT generation_id,parent_id,state,content_sha256,registry_revision "
                "FROM generation ORDER BY created_at,generation_id").fetchall()

    def _require_windows_ntfs_fixture(self):
        if os.name != "nt":
            self.skipTest("Windows NTFS process proof")
        root = self.store.root.resolve(strict=True)
        self.assertEqual(root.parent, Path(tempfile.gettempdir()).resolve())
        filesystem = ctypes.create_unicode_buffer(64)
        volume = ctypes.create_unicode_buffer(128)
        serial = ctypes.c_ulong()
        maximum = ctypes.c_ulong()
        flags = ctypes.c_ulong()
        ok = ctypes.windll.kernel32.GetVolumeInformationW(
            str(root.anchor), volume, len(volume), ctypes.byref(serial),
            ctypes.byref(maximum), ctypes.byref(flags), filesystem,
            len(filesystem))
        self.assertTrue(ok, "fixture filesystem could not be identified")
        if filesystem.value.upper() != "NTFS":
            self.skipTest("disposable fixture is not on NTFS")

    def test_fresh_process_after_first_publication_d01(self):
        self._require_windows_ntfs_fixture()
        a = self.store.ingest(synthetic_batch())
        snapshot = self._fresh_process_snapshot(self.store)
        self.assertEqual(snapshot["pointer"], [a.generation_id, 1])
        self.assertEqual(snapshot["states"], [["ACTIVE", 1]])
        self.assertEqual(snapshot["events"], 3)
        self.assertEqual(snapshot["publications"], [[a.generation_id, 1]])
        self.assertEqual(snapshot["generations"], [[
            a.generation_id, None, a.registry_revision,
            a.content_sha256, "ACTIVE"]])

    def test_fresh_process_after_every_lineage_publication_d10(self):
        self._require_windows_ntfs_fixture()
        a = self.store.ingest(synthetic_batch())
        after_a = self._fresh_process_snapshot(self.store)
        self.assertEqual(after_a["pointer"], [a.generation_id, 1])
        self.assertEqual(after_a["generations"], [[
            a.generation_id, None, a.registry_revision,
            a.content_sha256, "ACTIVE"]])
        b = self.store.ingest(synthetic_batch("op-b", a.generation_id, 20))
        after_b = self._fresh_process_snapshot(self.store)
        self.assertEqual(after_b["pointer"], [b.generation_id, 2])
        self.assertEqual({row[0]: row[1:] for row in after_b["generations"]}, {
            a.generation_id: [None, a.registry_revision, a.content_sha256,
                              "RETIRED"],
            b.generation_id: [a.generation_id, b.registry_revision,
                              b.content_sha256, "ACTIVE"],
        })
        a2 = self.store.ingest(synthetic_batch("op-a2", b.generation_id, 10))
        after_a2 = self._fresh_process_snapshot(self.store)
        self.assertEqual(after_a2["pointer"], [a2.generation_id, 3])
        self.assertEqual(len({row[0] for row in after_a2["generations"]}), 3)
        self.assertEqual({row[0]: row[1:] for row in after_a2["generations"]}, {
            a.generation_id: [None, a.registry_revision, a.content_sha256,
                              "RETIRED"],
            b.generation_id: [a.generation_id, b.registry_revision,
                              b.content_sha256, "RETIRED"],
            a2.generation_id: [b.generation_id, a2.registry_revision,
                               a2.content_sha256, "ACTIVE"],
        })
        self.assertEqual(a.content_sha256, a2.content_sha256)
        self.assertNotEqual(a.registry_revision, a2.registry_revision)
        self.assertEqual(after_a2["publications"], [
            [a.generation_id, 1], [b.generation_id, 2], [a2.generation_id, 3]])

    def test_first_publication_and_registry_v1_projection(self):
        first = self.store.ingest(synthetic_batch())
        self.assertEqual(first.pointer_epoch, 1)
        self.assertEqual(self.active_id(), first.generation_id)
        with self.store.pin() as pinned:
            self.assertEqual(pinned.result, first)
            self.assertEqual(pinned.registry.generation_id, first.generation_id)
            self.assertEqual(pinned.registry.revision, first.registry_revision)
            self.assertEqual(pinned.registry.catalog()["items"], [])
            self.assertEqual(pinned.registry.connection.execute(
                "SELECT count(*) FROM file_candidate").fetchone()[0], 1)
            self.assertEqual(pinned.registry.connection.execute(
                "PRAGMA query_only").fetchone()[0], 1)
        with closing(control(self.store)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM observation").fetchone()[0], 2)
            self.assertEqual(db.execute(
                "SELECT state FROM generation").fetchone()[0], "ACTIVE")

    def test_a_b_a2_lineage_and_revision(self):
        a = self.store.ingest(synthetic_batch())
        b = self.store.ingest(synthetic_batch("op-b", a.generation_id, 20))
        a2 = self.store.ingest(synthetic_batch("op-a2", b.generation_id, 10))
        self.assertEqual(len({a.generation_id, b.generation_id, a2.generation_id}), 3)
        self.assertEqual(a.content_sha256, a2.content_sha256)
        self.assertNotEqual(a.registry_revision, a2.registry_revision)
        with closing(control(self.store)) as db:
            lineage = db.execute(
                "SELECT parent_id,state FROM generation WHERE generation_id=?",
                (a2.generation_id,)).fetchone()
            self.assertEqual(lineage, (b.generation_id, "ACTIVE"))
            self.assertEqual(db.execute(
                "SELECT state FROM generation WHERE generation_id=?",
                (a.generation_id,)).fetchone()[0], "RETIRED")
        self.assertEqual(self.active_id(), a2.generation_id)

    def test_semantic_noop_and_operation_retry(self):
        a_batch = synthetic_batch()
        a = self.store.ingest(a_batch)
        again = self.store.ingest(a_batch)
        self.assertEqual(again, a)
        no_op_batch = synthetic_batch("op-noop", a.generation_id)
        noop = self.store.ingest(no_op_batch)
        self.assertTrue(noop.no_op)
        self.assertEqual(noop.generation_id, a.generation_id)
        self.assertEqual(self.store.ingest(no_op_batch), noop)
        with closing(control(self.store)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM generation").fetchone()[0], 1)
            self.assertEqual(db.execute(
                "SELECT count(*) FROM generation_event WHERE event_kind='NOOP'"
            ).fetchone()[0], 1)
        b = self.store.ingest(synthetic_batch("op-b", a.generation_id, 20))
        self.assertEqual(self.store.ingest(a_batch), a)
        self.assertEqual(self.store.ingest(no_op_batch), noop)
        self.assertNotEqual(b.generation_id, a.generation_id)

    def test_historical_retry_does_not_claim_retired_file_availability(self):
        a_batch = synthetic_batch()
        a = self.store.ingest(a_batch)
        b = self.store.ingest(synthetic_batch("op-b", a.generation_id, 20))
        path = self.store.root / (a.generation_id + ".sqlite")
        original = path.read_bytes()
        path.write_bytes(original + b"corrupt")
        self.assertEqual(self.store.ingest(a_batch), a)
        path.unlink()
        self.assertEqual(self.store.ingest(a_batch), a)
        replacement = self.store.root / "retired-replacement.tmp"
        replacement.write_bytes(original)
        os.replace(replacement, path)
        self.assertEqual(self.store.ingest(a_batch), a)
        with self.store.pin() as pinned:
            self.assertEqual(pinned.result.generation_id, b.generation_id)

    def test_operation_reuse_and_expected_parent_conflict(self):
        a = self.store.ingest(synthetic_batch())
        with self.assertRaisesRegex(GenerationError, "different input"):
            self.store.ingest(synthetic_batch(size=11))
        with self.assertRaisesRegex(GenerationError, "parent conflict"):
            self.store.ingest(synthetic_batch("op-bad", None, 20))
        self.assertEqual(self.active_id(), a.generation_id)
        with closing(control(self.store)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM generation").fetchone()[0], 1)

    def test_invalid_batch_does_not_reserve(self):
        invalid = replace(synthetic_batch("invalid"),
                          observations=(replace(synthetic_batch().observations[0],
                                                relative_path="../escape"),))
        with self.assertRaises(IntakeError):
            self.store.ingest(invalid)
        self.assertIsNone(self.active_id())
        with closing(control(self.store)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM generation").fetchone()[0], 0)

    def test_build_failure_aborts_and_keeps_pointer(self):
        a = self.store.ingest(synthetic_batch())
        with mock.patch("toolvault.core.generation_store.build_registry",
                        side_effect=RegistryError("injected build failure")):
            with self.assertRaises(RegistryError):
                self.store.ingest(synthetic_batch("op-b", a.generation_id, 20))
        self.assertEqual(self.active_id(), a.generation_id)
        with closing(control(self.store)) as db:
            self.assertEqual(db.execute(
                "SELECT state FROM generation WHERE operation_id='op-b'"
            ).fetchone()[0], "ABORTED")

    def test_seal_failure_aborts_and_retains_known_file(self):
        def fault(phase):
            if phase == "before_seal":
                raise RuntimeError("injected seal failure")
        with self.assertRaisesRegex(RuntimeError, "seal failure"):
            self.store.ingest(synthetic_batch(), fault=fault)
        self.assertIsNone(self.active_id())
        with closing(control(self.store)) as db:
            row = db.execute(
                "SELECT state,file_name FROM generation").fetchone()
        self.assertEqual(row[0], "ABORTED")
        self.assertTrue((self.store.root / row[1]).is_file())

    def test_pointer_transaction_rollback_and_uncertain_result(self):
        a = self.store.ingest(synthetic_batch())
        b_batch = synthetic_batch("op-b", a.generation_id, 20)
        def before(phase):
            if phase == "before_pointer_commit":
                raise RuntimeError("injected pointer failure")
        with self.assertRaises(RuntimeError):
            self.store.ingest(b_batch, fault=before)
        self.assertEqual(self.active_id(), a.generation_id)
        with closing(control(self.store)) as db:
            self.assertEqual(db.execute(
                "SELECT state FROM generation WHERE operation_id='op-b'"
            ).fetchone()[0], "SEALED")
        b = self.store.ingest(b_batch)
        self.assertEqual(self.active_id(), b.generation_id)
        c_batch = synthetic_batch("op-c", b.generation_id, 30)
        def after(phase):
            if phase == "after_pointer_commit":
                raise RuntimeError("response lost")
        with self.assertRaisesRegex(RuntimeError, "response lost"):
            self.store.ingest(c_batch, fault=after)
        c = self.store.ingest(c_batch)
        self.assertEqual(self.active_id(), c.generation_id)
        self.assertEqual(c.pointer_epoch, 3)

    def test_fresh_process_rejects_damaged_sealed_intent_d17(self):
        self._require_windows_ntfs_fixture()
        a = self.store.ingest(synthetic_batch())
        batch = synthetic_batch("op-b", a.generation_id, 20)
        def stop(phase):
            if phase == "before_pointer_commit":
                raise RuntimeError("synthetic interruption")
        with self.assertRaisesRegex(RuntimeError, "synthetic interruption"):
            self.store.ingest(batch, fault=stop)
        with closing(control(self.store)) as db:
            generation_id, name = db.execute(
                "SELECT generation_id,file_name FROM generation "
                "WHERE operation_id='op-b'").fetchone()
        path = self.store.root / name
        path.write_bytes(path.read_bytes() + b"damaged-sealed-fixture")
        snapshot = self._fresh_process_snapshot(self.store)
        self.assertEqual(snapshot["pointer"], [a.generation_id, 1])
        self.assertEqual(snapshot["selected"], a.generation_id)
        self.assertEqual(snapshot["recovery"]["invalid_sealed"], [generation_id])
        self.assertEqual(snapshot["recovery"]["sealed_pending"], [])
        self.assertEqual(snapshot["events"], 5)
        self.assertEqual(snapshot["publications"], [[a.generation_id, 1]])
        with self.assertRaises(GenerationError):
            self.store.ingest(batch)
        self.assertEqual(self.active_id(), a.generation_id)

    def test_recovery_reports_corrupt_sealed_intent_without_publishing(self):
        a = self.store.ingest(synthetic_batch())
        def fault(phase):
            if phase == "before_pointer_commit":
                raise RuntimeError("injected")
        with self.assertRaises(RuntimeError):
            self.store.ingest(synthetic_batch("op-b", a.generation_id, 20),
                              fault=fault)
        with closing(control(self.store)) as db:
            row = db.execute(
                "SELECT generation_id,file_name FROM generation "
                "WHERE operation_id='op-b'").fetchone()
        path = self.store.root / row[1]
        path.write_bytes(path.read_bytes() + b"tampered")
        report = self.store.recover()
        self.assertEqual(report["invalid_sealed"], (row[0],))
        self.assertEqual(report["sealed_pending"], ())
        self.assertEqual(self.active_id(), a.generation_id)
        with self.assertRaises(GenerationError):
            self.store.ingest(synthetic_batch("op-b", a.generation_id, 20))

    def test_reader_pins_old_generation_during_publication(self):
        a = self.store.ingest(synthetic_batch())
        with self.store.pin() as pinned:
            b = self.store.ingest(synthetic_batch("op-b", a.generation_id, 20))
            self.assertEqual(pinned.registry.revision, a.registry_revision)
            self.assertEqual(pinned.result.generation_id, a.generation_id)
            self.assertEqual(pinned.registry.connection.execute(
                "SELECT size_bytes FROM file_candidate").fetchone()[0], 10)
        with self.store.pin() as pinned:
            self.assertEqual(pinned.result.generation_id, b.generation_id)
            self.assertEqual(pinned.registry.connection.execute(
                "SELECT size_bytes FROM file_candidate").fetchone()[0], 20)

    def test_missing_corrupt_and_replaced_generation_fail_closed(self):
        a = self.store.ingest(synthetic_batch())
        path = self.store.root / (a.generation_id + ".sqlite")
        original = path.read_bytes()
        path.write_bytes(original + b"corruption")
        with self.assertRaises(GenerationError):
            self.store.pin()
        path.write_bytes(original)
        path.unlink()
        with self.assertRaises(GenerationError):
            self.store.pin()
        path.symlink_to(self.store.control_path)
        with self.assertRaises(GenerationError):
            self.store.pin()

    def test_same_byte_file_replacement_is_rejected_by_identity(self):
        a = self.store.ingest(synthetic_batch())
        path = self.store.root / (a.generation_id + ".sqlite")
        replacement = self.store.root / "replacement.tmp"
        replacement.write_bytes(path.read_bytes())
        os.replace(replacement, path)
        with self.assertRaisesRegex(GenerationError, "identity mismatch"):
            self.store.pin()

    def test_replacement_before_sqlite_open_is_detected(self):
        a = self.store.ingest(synthetic_batch())
        path = self.store.root / (a.generation_id + ".sqlite")
        actual_registry = InventoryRegistry
        replaced = []

        def replace_then_open(candidate):
            replacement = self.store.root / "during-open.tmp"
            replacement.write_bytes(candidate.read_bytes())
            os.replace(replacement, candidate)
            replaced.append(True)
            return actual_registry(candidate)

        with mock.patch("toolvault.core.generation_store.InventoryRegistry",
                        side_effect=replace_then_open):
            with self.assertRaises((GenerationError, OSError)) as raised:
                self.store.pin()
        if replaced:
            self.assertIsInstance(raised.exception, GenerationError)
            self.assertIn("identity", str(raised.exception))

    def test_replacement_after_sqlite_open_is_detected(self):
        a = self.store.ingest(synthetic_batch())
        actual_registry = InventoryRegistry
        replaced = []

        def open_then_replace(candidate):
            registry = actual_registry(candidate)
            replacement = self.store.root / "after-open.tmp"
            replacement.write_bytes(candidate.read_bytes())
            try:
                os.replace(replacement, candidate)
                replaced.append(True)
            except BaseException:
                registry.close()
                raise
            return registry

        with mock.patch("toolvault.core.generation_store.InventoryRegistry",
                        side_effect=open_then_replace):
            with self.assertRaises((GenerationError, OSError)) as raised:
                self.store.pin()
        if replaced:
            self.assertIsInstance(raised.exception, GenerationError)
            self.assertIn("identity", str(raised.exception))

    def test_post_open_identity_mismatch_fails_closed(self):
        a = self.store.ingest(synthetic_batch())
        path = self.store.root / (a.generation_id + ".sqlite")
        actual_registry = InventoryRegistry
        from toolvault.core import generation_store as module
        actual_identity = module._identity
        opened = []

        def open_then_mark(candidate):
            registry = actual_registry(candidate)
            opened.append(True)
            return registry

        def changed_identity(candidate, *, directory=False):
            identity = actual_identity(candidate, directory=directory)
            if opened and candidate == path:
                return identity[0], identity[1] + 1
            return identity

        with mock.patch("toolvault.core.generation_store.InventoryRegistry",
                        side_effect=open_then_mark), mock.patch(
                            "toolvault.core.generation_store._identity",
                            side_effect=changed_identity):
            with self.assertRaisesRegex(GenerationError, "identity"):
                self.store.pin()
        self.assertTrue(opened)

    def test_same_byte_control_replacement_is_rejected(self):
        self.store.ingest(synthetic_batch())
        replacement = self.store.root / "replacement.tmp"
        replacement.write_bytes(self.store.control_path.read_bytes())
        os.replace(replacement, self.store.control_path)
        with self.assertRaises(GenerationError):
            GenerationStore.open(self.store.root, self.store.store_id)

    def test_concurrent_writers_only_one_publishes(self):
        a = self.store.ingest(synthetic_batch())
        gate = threading.Barrier(3)
        results = []
        def worker(op, size):
            gate.wait()
            try:
                results.append(self.store.ingest(
                    synthetic_batch(op, a.generation_id, size)))
            except GenerationError as exc:
                results.append(exc)
        left = threading.Thread(target=worker, args=("op-b", 20))
        right = threading.Thread(target=worker, args=("op-c", 30))
        left.start()
        right.start()
        gate.wait()
        left.join(10)
        right.join(10)
        self.assertFalse(left.is_alive() or right.is_alive())
        self.assertEqual(sum(isinstance(item, GenerationError) for item in results), 1)
        self.assertEqual(sum(not isinstance(item, GenerationError) for item in results), 1)
        self.assertEqual(len([row for row in self.rows() if row[2] == "ACTIVE"]), 1)

    def test_multiprocess_writers_conflict_without_duplicate_publication(self):
        a = self.store.ingest(synthetic_batch())
        child = (
            "import json,sys,time\n"
            "from pathlib import Path\n"
            "from toolvault.core.generation_store import GenerationStore,GenerationError\n"
            "from toolvault.core.inventory_intake import Batch\n"
            "s=GenerationStore.open(Path(sys.argv[1]),sys.argv[2])\n"
            "b=Batch.from_mapping(json.loads(sys.argv[3]))\n"
            "go=Path(sys.argv[4])\n"
            "while not go.exists(): time.sleep(0.01)\n"
            "try: s.ingest(b)\n"
            "except GenerationError: sys.exit(42)\n"
        )
        gate = self.store.root / "writer-gate"
        processes = []
        for op, size in (("proc-b", 20), ("proc-c", 30)):
            value = synthetic_batch(op, a.generation_id, size)
            processes.append(subprocess.Popen(
                [sys.executable, "-B", "-c", child, str(self.store.root),
                 self.store.store_id, json.dumps(asdict(value)), str(gate)],
                cwd=Path(__file__).resolve().parents[1],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
        gate.write_text("go", encoding="ascii")
        results = [process.communicate(timeout=20) for process in processes]
        codes = [process.returncode for process in processes]
        self.assertEqual(sorted(codes), [0, 42], results)
        with closing(control(self.store)) as db:
            self.assertEqual(db.execute(
                "SELECT count(*) FROM generation WHERE state='ACTIVE'").fetchone()[0], 1)
            self.assertEqual(db.execute(
                "SELECT epoch FROM active_pointer").fetchone()[0], 2)

    def test_rollback_creates_new_generation_even_when_identical(self):
        a = self.store.ingest(synthetic_batch())
        b = self.store.ingest(synthetic_batch("op-b", a.generation_id, 20))
        reverted = self.store.rollback(a.generation_id, "op-rollback", b.generation_id)
        self.assertNotEqual(reverted.generation_id, a.generation_id)
        self.assertEqual(reverted.content_sha256, a.content_sha256)
        self.assertNotEqual(reverted.registry_revision, a.registry_revision)
        self.assertEqual(self.store.rollback(
            a.generation_id, "op-rollback", b.generation_id), reverted)

    def test_append_only_events_and_invalid_transition(self):
        self.store.ingest(synthetic_batch())
        db = control(self.store)
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("DELETE FROM generation_event")
            db.rollback()
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE generation_event SET event_kind='NOOP'")
            db.rollback()
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE generation SET state='STAGING'")
            db.rollback()
        finally:
            db.close()

    def test_read_only_registry_rejects_all_mutations_d22(self):
        self.store.ingest(synthetic_batch())
        with self.store.pin() as pinned:
            connection = pinned.registry.connection
            self.assertEqual(connection.execute("PRAGMA query_only").fetchone()[0], 1)
            statements = (
                "INSERT INTO file_candidate SELECT * FROM file_candidate",
                "UPDATE file_candidate SET size_bytes=size_bytes",
                "DELETE FROM file_candidate",
            )
            for statement in statements:
                with self.subTest(statement=statement):
                    with self.assertRaisesRegex(sqlite3.OperationalError, "readonly"):
                        connection.execute(statement)
            self.assertEqual(connection.execute(
                "SELECT count(*) FROM file_candidate").fetchone()[0], 1)

    def test_direct_sql_immutability_and_replace_guards(self):
        a = self.store.ingest(synthetic_batch())
        with closing(control(self.store)) as db:
            statements = (
                "DELETE FROM active_pointer",
                "DELETE FROM control_meta",
                "DELETE FROM generation",
                "DELETE FROM observation",
                "UPDATE control_meta SET store_id='other'",
                "INSERT OR REPLACE INTO active_pointer "
                "SELECT * FROM active_pointer",
                "INSERT OR REPLACE INTO control_meta "
                "SELECT * FROM control_meta",
                "INSERT OR REPLACE INTO generation "
                "SELECT * FROM generation",
                "INSERT OR REPLACE INTO observation "
                "SELECT * FROM observation",
                "INSERT OR REPLACE INTO generation_event "
                "SELECT * FROM generation_event",
            )
            for statement in statements:
                with self.subTest(statement=statement):
                    with self.assertRaises(sqlite3.IntegrityError):
                        db.execute(statement)
                    db.rollback()
            self.assertEqual(db.execute(
                "SELECT generation_id FROM active_pointer").fetchone()[0],
                a.generation_id)
            self.assertEqual(db.execute(
                "SELECT count(*) FROM observation").fetchone()[0], 2)

    def test_open_rejects_missing_sql_immutability_guard(self):
        self.store.ingest(synthetic_batch())
        with closing(control(self.store)) as db:
            db.execute("DROP TRIGGER generation_no_delete")
            db.commit()
        with self.assertRaisesRegex(GenerationError, "immutability guards"):
            GenerationStore.open(self.store.root, self.store.store_id)

    def test_restart_recovery_and_store_identity(self):
        a = self.store.ingest(synthetic_batch())
        reopened = GenerationStore.open(self.store.root, self.store.store_id)
        self.assertEqual(reopened.recover()["sealed_pending"], ())
        with reopened.pin() as pinned:
            self.assertEqual(pinned.result.generation_id, a.generation_id)
        with self.assertRaises(GenerationError):
            GenerationStore.open(self.store.root, "store-" + "0" * 32)
        with closing(control(self.store)) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE control_meta SET content_hash_version=1")
            db.rollback()
            # Simulate a damaged control DB after explicitly removing the guard.
            db.execute("DROP TRIGGER control_meta_no_update")
            db.execute("PRAGMA ignore_check_constraints=ON")
            db.execute("UPDATE control_meta SET content_hash_version=1")
            db.commit()
        with self.assertRaises(GenerationError):
            GenerationStore.open(self.store.root, self.store.store_id)

    def test_content_hash_v2_and_no_absolute_path_leak(self):
        a = self.store.ingest(synthetic_batch())
        self.assertEqual(a.content_sha256, validate_batch(synthetic_batch()).content_sha256)
        with closing(control(self.store)) as db:
            self.assertEqual(db.execute(
                "SELECT content_hash_version FROM control_meta").fetchone()[0], 2)
        data = self.store.control_path.read_bytes()
        data += (self.store.root / (a.generation_id + ".sqlite")).read_bytes()
        self.assertNotIn(str(self.store.root).encode(), data)
        self.assertNotIn(b"C:\\Users", data)
        with closing(control(self.store)) as db:
            self.assertEqual(db.execute(
                "SELECT count(*) FROM generation WHERE state='ACTIVE'").fetchone()[0], 1)

    def _externally_kill_at_phase(self, store, batch, phase):
        process = subprocess.Popen(
            [sys.executable, "-B", "-c", CRASH_CHILD, str(store.root),
             store.store_id, json.dumps(asdict(batch)), phase],
            cwd=Path(__file__).resolve().parents[1],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        messages = queue.Queue(maxsize=1)
        reader = threading.Thread(target=lambda: messages.put(process.stdout.readline()),
                                  daemon=True)
        reader.start()
        try:
            line = messages.get(timeout=12).strip()
            self.assertEqual(line, "READY:" + phase)
            self.assertIsNone(process.poll())
            self.assertGreater(process.pid, 0)
            process.kill()  # On Windows this terminates only this test-owned child.
            _, stderr = process.communicate(timeout=12)
            self.assertNotEqual(process.returncode, 0, stderr)
            reader.join(timeout=2)
            self.assertFalse(reader.is_alive())
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate(timeout=12)
            process.stdout.close()
            process.stderr.close()

    def _fresh_process_snapshot(self, store):
        result = subprocess.run(
            [sys.executable, "-B", "-c", RESTART_CHILD, str(store.root),
             store.store_id], cwd=Path(__file__).resolve().parents[1],
            capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        snapshot = json.loads(result.stdout)
        self.assertEqual(snapshot["integrity"], "ok")
        self.assertEqual(snapshot["foreign_keys"], [])
        self.assertEqual(snapshot["journal_mode"], "delete")
        self.assertEqual(snapshot["synchronous"], 3)
        self.assertFalse(any(name.endswith(("-wal", "-shm"))
                             or (name.endswith("-journal")
                                 and name != "control.sqlite-journal")
                             for name in snapshot["sidecars"]))
        self.assertEqual(snapshot["selected"], snapshot["pointer"][0])
        return snapshot

    def _exercise_external_crash(self, phase, expected_state):
        self._require_windows_ntfs_fixture()
        a = self.store.ingest(synthetic_batch())
        batch = synthetic_batch("op-b", a.generation_id, 20)
        self._externally_kill_at_phase(self.store, batch, phase)
        snapshot = self._fresh_process_snapshot(self.store)
        self.assertEqual(snapshot["states"].count(["ACTIVE", 1]), 1)
        self.assertEqual(snapshot["events"], 7 if expected_state == "ACTIVE" else 5)
        self.assertEqual(snapshot["publications"][-1], snapshot["pointer"])
        self.assertEqual(len(snapshot["publications"]),
                         2 if expected_state == "ACTIVE" else 1)
        if expected_state == "ACTIVE":
            self.assertEqual(snapshot["pointer"][1], 2)
            self.assertNotEqual(snapshot["pointer"][0], a.generation_id)
            b = self.store.ingest(batch)
            self.assertEqual(b.generation_id, snapshot["pointer"][0])
            self.assertEqual(b.pointer_epoch, 2)
            with closing(control(self.store)) as db:
                self.assertEqual(db.execute(
                    "SELECT count(*) FROM generation WHERE operation_id='op-b'"
                ).fetchone()[0], 1)
                self.assertEqual(db.execute(
                    "SELECT count(*) FROM generation_event WHERE "
                    "operation_id='op-b' AND event_kind='PUBLISHED'"
                ).fetchone()[0], 1)
        else:
            self.assertEqual(snapshot["pointer"], [a.generation_id, 1])
            self.assertEqual(snapshot["states"].count([expected_state, 1]), 1)
            if expected_state == "ABORTED":
                self.assertEqual(len(snapshot["recovery"]["aborted"]), 1)
                with closing(control(self.store)) as db:
                    name = db.execute(
                        "SELECT file_name FROM generation WHERE operation_id='op-b'"
                    ).fetchone()[0]
                self.assertEqual((self.store.root / name).exists(),
                                 phase != "before_build")
                with self.assertRaisesRegex(GenerationError, "recovery or is terminal"):
                    self.store.ingest(batch)
            else:
                self.assertEqual(len(snapshot["recovery"]["sealed_pending"]), 1)
                published = self.store.ingest(batch)
                self.assertEqual(published.pointer_epoch, 2)
                self.assertEqual(self.active_id(), published.generation_id)

    def test_external_kill_before_build_d02(self):
        self._exercise_external_crash("before_build", "ABORTED")

    def test_external_kill_after_build_d03(self):
        self._exercise_external_crash("after_build", "ABORTED")

    def test_external_kill_after_file_verification_d05(self):
        self._exercise_external_crash("after_verified_file", "ABORTED")

    def test_external_kill_after_seal_d06(self):
        self._exercise_external_crash("after_seal", "SEALED")

    def test_external_kill_during_pointer_transaction_d08(self):
        self._exercise_external_crash("before_pointer_commit", "SEALED")

    def test_external_kill_after_pointer_commit_d09(self):
        self._exercise_external_crash("after_pointer_commit", "ACTIVE")

    def test_file_flush_failure_rolls_back_without_publication_d04(self):
        a = self.store.ingest(synthetic_batch())
        batch = synthetic_batch("op-b", a.generation_id, 20)
        with mock.patch("toolvault.core.generation_store.os.fsync",
                        side_effect=OSError("injected file flush failure")):
            with self.assertRaisesRegex(OSError, "flush failure"):
                self.store.ingest(batch)
        self.assertEqual(self.active_id(), a.generation_id)
        with closing(control(self.store)) as db:
            self.assertEqual(db.execute(
                "SELECT state FROM generation WHERE operation_id='op-b'"
            ).fetchone()[0], "ABORTED")
            self.assertEqual(db.execute(
                "SELECT count(*) FROM generation_event WHERE "
                "operation_id='op-b' AND event_kind IN ('SEALED','PUBLISHED')"
            ).fetchone()[0], 0)
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_multiprocess_reader_stays_pinned_d11(self):
        self._require_windows_ntfs_fixture()
        a = self.store.ingest(synthetic_batch())
        process = subprocess.Popen(
            [sys.executable, "-B", "-c", PINNED_READER_CHILD,
             str(self.store.root), self.store.store_id],
            cwd=Path(__file__).resolve().parents[1], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        messages = queue.Queue(maxsize=1)
        reader = threading.Thread(target=lambda: messages.put(process.stdout.readline()),
                                  daemon=True)
        reader.start()
        try:
            self.assertEqual(messages.get(timeout=12).strip(),
                             "READY:" + a.generation_id)
            self.assertIsNone(process.poll())
            b = self.store.ingest(synthetic_batch("op-b", a.generation_id, 20))
            process.stdin.write("CONTINUE\n")
            process.stdin.flush()
            output, error = process.communicate(timeout=12)
            self.assertEqual(process.returncode, 0, error)
            pinned = json.loads(output)
            self.assertEqual(pinned,
                             {"generation_id": a.generation_id,
                              "revision": a.registry_revision, "size": 10})
            with self.store.pin() as current:
                self.assertEqual(current.result.generation_id, b.generation_id)
                self.assertEqual(current.registry.connection.execute(
                    "SELECT size_bytes FROM file_candidate").fetchone()[0], 20)
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate(timeout=12)
            reader.join(timeout=2)
            process.stdin.close()
            process.stdout.close()
            process.stderr.close()

    def test_missing_and_truncated_active_fail_on_fresh_process_d13_d14(self):
        self._require_windows_ntfs_fixture()
        a = self.store.ingest(synthetic_batch())
        path = self.store.root / (a.generation_id + ".sqlite")
        original = path.read_bytes()
        for mutation in ("truncated", "missing"):
            with self.subTest(mutation=mutation):
                if mutation == "missing":
                    path.unlink()
                else:
                    path.write_bytes(original[:128])
                result = subprocess.run(
                    [sys.executable, "-B", "-c", REJECTED_READER_CHILD,
                     str(self.store.root), self.store.store_id],
                    cwd=Path(__file__).resolve().parents[1],
                    capture_output=True, text=True, timeout=12)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["result"],
                                 "GenerationError")
                with closing(control(self.store)) as db:
                    self.assertEqual(db.execute(
                        "SELECT generation_id FROM active_pointer"
                    ).fetchone()[0], a.generation_id)
                    self.assertEqual(db.execute(
                        "PRAGMA integrity_check").fetchone()[0], "ok")
                path.write_bytes(original)

    def test_damaged_hot_journal_on_disposable_copies_d18(self):
        """Damage only copies of a proven hot journal; observe raw SQLite."""
        self._require_windows_ntfs_fixture()
        a = self.store.ingest(synthetic_batch())
        process = subprocess.Popen(
            [sys.executable, "-B", "-c", HOT_JOURNAL_CHILD,
             str(self.store.control_path), a.generation_id],
            cwd=Path(__file__).resolve().parents[1],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        messages = queue.Queue(maxsize=1)
        reader = threading.Thread(target=lambda: messages.put(process.stdout.readline()),
                                  daemon=True)
        reader.start()
        try:
            self.assertEqual(messages.get(timeout=12).strip(), "READY:hot")
            self.assertIsNone(process.poll())
            self.assertGreater(process.pid, 0)
            process.kill()
            _, stderr = process.communicate(timeout=12)
            self.assertNotEqual(process.returncode, 0, stderr)
            reader.join(timeout=2)
            self.assertFalse(reader.is_alive())
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate(timeout=12)
            process.stdout.close()
            process.stderr.close()
        journal = self.store.root / "control.sqlite-journal"
        self.assertTrue(journal.is_file())
        journal_bytes = journal.read_bytes()
        self.assertGreater(len(journal_bytes), 512)
        self.assertEqual(journal_bytes[:8], bytes.fromhex("d9d505f920a163d7"))
        # The killed child is reaped; no connection opens the original here.
        # A copied control DB fails GenerationStore's identity check, so the
        # damaged-copy observations below are SQLite evidence only.
        with tempfile.TemporaryDirectory(prefix="toolvault-journal-copy-") as temp:
            copy_root = Path(temp).resolve(strict=True)
            self.assertEqual(copy_root.parent,
                             Path(tempfile.gettempdir()).resolve())
            for mutation in ("intact", "truncated", "damaged_header"):
                with self.subTest(mutation=mutation):
                    case = copy_root / mutation
                    case.mkdir()
                    shutil.copy2(self.store.control_path,
                                 case / "control.sqlite")
                    copy_journal = case / "control.sqlite-journal"
                    if mutation == "intact":
                        copy_journal.write_bytes(journal_bytes)
                        self.assertEqual(copy_journal.read_bytes(), journal_bytes)
                    elif mutation == "truncated":
                        copy_journal.write_bytes(
                            journal_bytes[:len(journal_bytes) // 2])
                        self.assertNotEqual(copy_journal.read_bytes(), journal_bytes)
                    else:
                        copy_journal.write_bytes(
                            b"\x00" * 8 + journal_bytes[8:])
                        self.assertNotEqual(copy_journal.read_bytes(), journal_bytes)
                    try:
                        with closing(sqlite3.connect(
                                case / "control.sqlite")) as db:
                            integrity = db.execute(
                                "PRAGMA integrity_check").fetchone()[0]
                            foreign_keys = db.execute(
                                "PRAGMA foreign_key_check").fetchall()
                            pointer = db.execute(
                                "SELECT generation_id,epoch FROM active_pointer"
                            ).fetchone()
                            states = db.execute(
                                "SELECT state,count(*) FROM generation "
                                "GROUP BY state").fetchall()
                            publications = db.execute(
                                "SELECT count(*) FROM generation_event "
                                "WHERE event_kind='PUBLISHED'"
                            ).fetchone()[0]
                            event_count = db.execute(
                                "SELECT count(*) FROM generation_event"
                            ).fetchone()[0]
                    except sqlite3.DatabaseError:
                        if mutation == "intact":
                            raise
                        print("D18 damaged copy", mutation, "SQLite rejected")
                        continue
                    print("D18 copy", mutation, "integrity", integrity,
                          "events", event_count)
                    self.assertEqual(integrity, "ok")
                    self.assertEqual(foreign_keys, [])
                    self.assertEqual(pointer, (a.generation_id, 1))
                    self.assertEqual(states, [("ACTIVE", 1)])
                    self.assertEqual(publications, 1)
                    self.assertEqual(event_count, 3)

    def test_missing_and_truncated_control_fail_on_reopen_d18(self):
        self._require_windows_ntfs_fixture()
        self.store.ingest(synthetic_batch())
        path = self.store.control_path
        original = path.read_bytes()
        for mutation in ("truncated", "missing"):
            with self.subTest(mutation=mutation):
                if mutation == "missing":
                    path.unlink()
                else:
                    path.write_bytes(original[:128])
                with self.assertRaises((GenerationError, sqlite3.DatabaseError)):
                    GenerationStore.open(self.store.root, self.store.store_id)
                if path.exists():
                    self.assertEqual(path.read_bytes(), original[:128])
                    path.unlink()
                path.write_bytes(original)

    def test_process_crashes_before_seal_after_seal_and_during_pointer(self):
        child = (
            "import json,os,sys\n"
            "from pathlib import Path\n"
            "from toolvault.core.generation_store import GenerationStore\n"
            "from toolvault.core.inventory_intake import Batch\n"
            "s=GenerationStore.open(Path(sys.argv[1]),sys.argv[2])\n"
            "b=Batch.from_mapping(json.loads(sys.argv[3]))\n"
            "phase=sys.argv[4]\n"
            "s.ingest(b,fault=lambda p: os._exit(91) if p==phase else None)\n"
        )
        a = self.store.ingest(synthetic_batch())
        parent = a.generation_id
        for number, phase in enumerate(("after_build", "after_seal",
                                        "before_pointer_commit"), 1):
            candidate = synthetic_batch(f"crash-{number}", parent, 10 + number)
            proc = subprocess.run(
                [sys.executable, "-B", "-c", child, str(self.store.root),
                 self.store.store_id, json.dumps(asdict(candidate)), phase],
                cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True,
                timeout=15)
            self.assertEqual(proc.returncode, 91, proc.stderr)
            self.store = GenerationStore.open(self.store.root, self.store.store_id)
            self.assertEqual(self.active_id(), parent)
            report = self.store.recover()
            if phase == "after_build":
                self.assertEqual(len(report["aborted"]), 1)
            else:
                self.assertEqual(len(report["sealed_pending"]), number - 1)
            with self.store.pin() as pinned:
                self.assertEqual(pinned.result.generation_id, parent)
        candidate = synthetic_batch("crash-committed", parent, 40)
        proc = subprocess.run(
            [sys.executable, "-B", "-c", child, str(self.store.root),
             self.store.store_id, json.dumps(asdict(candidate)), "after_pointer_commit"],
            cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True,
            timeout=15)
        self.assertEqual(proc.returncode, 91, proc.stderr)
        self.store = GenerationStore.open(self.store.root, self.store.store_id)
        committed = self.store.ingest(candidate)
        self.assertNotEqual(committed.generation_id, parent)
        self.assertEqual(self.active_id(), committed.generation_id)
        with closing(control(self.store)) as db:
            self.assertEqual(db.execute(
                "SELECT count(*) FROM generation WHERE operation_id='crash-committed'"
            ).fetchone()[0], 1)

    def test_corrupt_active_blocks_noop_and_next_publication(self):
        a = self.store.ingest(synthetic_batch())
        path = self.store.root / (a.generation_id + ".sqlite")
        path.write_bytes(path.read_bytes() + b"tampered")
        for value in (synthetic_batch(),
                      synthetic_batch("op-noop", a.generation_id),
                      synthetic_batch("op-b", a.generation_id, 20)):
            with self.subTest(operation=value.operation_id):
                with self.assertRaises(GenerationError):
                    self.store.ingest(value)
        with closing(control(self.store)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM generation").fetchone()[0], 1)

    def test_corrupt_rollback_source_fails_closed(self):
        a = self.store.ingest(synthetic_batch())
        b = self.store.ingest(synthetic_batch("op-b", a.generation_id, 20))
        path = self.store.root / (a.generation_id + ".sqlite")
        path.write_bytes(path.read_bytes() + b"tampered")
        with self.assertRaises(GenerationError):
            self.store.rollback(a.generation_id, "op-rollback", b.generation_id)
        self.assertEqual(self.active_id(), b.generation_id)

    def test_quarantine_nonactive_and_sql_immutability(self):
        a = self.store.ingest(synthetic_batch())
        b = self.store.ingest(synthetic_batch("op-b", a.generation_id, 20))
        with self.assertRaisesRegex(GenerationError, "cannot be quarantined"):
            self.store.quarantine(b.generation_id)
        self.store.quarantine(a.generation_id)
        self.assertEqual(self.active_id(), b.generation_id)
        with closing(control(self.store)) as db:
            self.assertEqual(db.execute(
                "SELECT state FROM generation WHERE generation_id=?",
                (a.generation_id,)).fetchone()[0], "QUARANTINED")
            for statement in (
                    "UPDATE generation SET content_sha256='0' WHERE generation_id="
                    f"'{b.generation_id}'",
                    "UPDATE generation SET file_sha256='0' WHERE generation_id="
                    f"'{b.generation_id}'",
                    "UPDATE active_pointer SET epoch=0 WHERE singleton=1",
                    "UPDATE active_pointer SET generation_id=NULL,epoch=3 "
                    "WHERE singleton=1"):
                with self.subTest(statement=statement):
                    with self.assertRaises(sqlite3.IntegrityError):
                        db.execute(statement)
                    db.rollback()

    def test_retention_and_event_limits_fail_closed(self):
        a = self.store.ingest(synthetic_batch())
        with mock.patch("toolvault.core.generation_store.MAX_GENERATIONS", 1):
            with self.assertRaisesRegex(GenerationError, "retention limit"):
                self.store.ingest(synthetic_batch("op-b", a.generation_id, 20))
        with closing(control(self.store)) as db:
            current_events = db.execute(
                "SELECT count(*) FROM generation_event").fetchone()[0]
        with mock.patch("toolvault.core.generation_store.MAX_EVENTS", current_events):
            with self.assertRaisesRegex(GenerationError, "event limit"):
                self.store.ingest(synthetic_batch("op-noop", a.generation_id))
        self.assertEqual(self.active_id(), a.generation_id)

    def test_unknown_private_file_is_reported_not_deleted(self):
        extra = self.store.root / "unexpected.bin"
        extra.write_bytes(b"fixture")
        report = self.store.recover()
        self.assertEqual(report["unknown_files"], ("unexpected.bin",))
        self.assertEqual(extra.read_bytes(), b"fixture")


if __name__ == "__main__":
    unittest.main()
