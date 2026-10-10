"""Synthetic SQLite generation, publication and recovery tests."""
import json
import os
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

    def test_restart_recovery_and_store_identity(self):
        a = self.store.ingest(synthetic_batch())
        reopened = GenerationStore.open(self.store.root, self.store.store_id)
        self.assertEqual(reopened.recover()["sealed_pending"], ())
        with reopened.pin() as pinned:
            self.assertEqual(pinned.result.generation_id, a.generation_id)
        with self.assertRaises(GenerationError):
            GenerationStore.open(self.store.root, "store-" + "0" * 32)
        with closing(control(self.store)) as db:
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
        for value in (synthetic_batch("op-noop", a.generation_id),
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
