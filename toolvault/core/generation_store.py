"""Synthetic-only private SQLite generation store. No source-tree access.

The store is created in a fresh OS temporary directory. Its directory and
database identities are checked on each open; same-privilege hostile replacement
between a path check and sqlite3's path open is outside this synthetic proof.
The separately verified Python file handle does not bind SQLite's path-based
connection to that same object. Checks before and after the SQLite open detect
observed identity changes, but a same-account writer can race between checks or
replace the path after the final check. Pinned reads are not a security boundary
against that writer.
SQLite transactions provide control-pointer atomicity. Separate-file and
power-loss durability are not proven by this module.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import stat
import tempfile
import time
import uuid
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Callable

from toolvault.core.inventory_intake import (
    AcceptedBatch, Batch, to_registry_records, validate_batch,
)
from toolvault.core.inventory_registry import (
    TABLES, InventoryRegistry, RegistryError, build_registry,
)

SCHEMA = Path(__file__).with_name("generation_control_v1.sql")
CONTROL_NAME = "control.sqlite"
LOCK_NAME = "writer.lock"
BUSY_SECONDS = 5
MAX_PRIVATE_ENTRIES = 50_000
MAX_GENERATIONS = 128
MAX_EVENTS = 4096
IMMUTABILITY_TRIGGERS = frozenset({
    "control_meta_singleton_insert", "control_meta_no_update",
    "control_meta_no_delete", "pointer_singleton_insert", "pointer_no_delete",
    "generation_no_replace", "generation_no_delete", "observation_no_replace",
    "observation_no_delete", "event_no_replace", "event_no_update",
    "event_no_delete",
})


class GenerationError(ValueError):
    """Invalid, conflicted, unavailable or untrusted generation store."""


@dataclass(frozen=True)
class GenerationResult:
    """Historical publication evidence, not a promise that its file is readable."""

    generation_id: str
    registry_revision: str
    content_sha256: str
    pointer_epoch: int
    no_op: bool = False


class PinnedGeneration:
    """Keep separate file and SQLite handles open for a complete synthetic read."""

    def __init__(self, file_handle, registry: InventoryRegistry, result: GenerationResult):
        self.file_handle = file_handle
        self.registry = registry
        self.result = result

    def close(self):
        self.registry.close()
        self.file_handle.close()

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()


def _identity(path: Path, *, directory: bool = False) -> tuple[int, int]:
    try:
        info = path.lstat()
    except OSError as exc:
        raise GenerationError("private store entry missing") from exc
    if (stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_file_attributes", 0)
            & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
            or (not stat.S_ISDIR(info.st_mode) if directory else not stat.S_ISREG(info.st_mode))):
        raise GenerationError("private store entry is not a regular object")
    return info.st_dev, info.st_ino


def _private_path(root: Path, name: str) -> Path:
    if not name or "/" in name or "\\" in name or name in {".", ".."}:
        raise GenerationError("invalid private entry")
    return root / name


def _sha256_file(handle) -> str:
    handle.seek(0)
    digest = hashlib.sha256()
    while True:
        block = handle.read(1024 * 1024)
        if not block:
            break
        digest.update(block)
    return digest.hexdigest()


@contextmanager
def _writer_lock(path: Path):
    # A persistent, never-unlinked lock file avoids a split lock after a crash.
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    acquired = False
    try:
        deadline = time.monotonic() + BUSY_SECONDS
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
                break
            except OSError as exc:
                if time.monotonic() >= deadline:
                    raise GenerationError("writer busy") from exc
                time.sleep(0.02)
        yield
    finally:
        try:
            if acquired:
                if os.name == "nt":
                    import msvcrt
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


class GenerationStore:
    def __init__(self, root: Path, store_id: str):
        self.root = Path(root)
        temporary_parent = Path(tempfile.gettempdir()).resolve(strict=True)
        if (not self.root.is_absolute()
                or self.root.parent.resolve(strict=True) != temporary_parent
                or not re.fullmatch(r"toolvault-private-[a-z0-9_]+", self.root.name)):
            raise GenerationError("store is outside the synthetic private location")
        self.store_id = store_id
        self.root_identity = _identity(self.root, directory=True)
        self.control_path = _private_path(self.root, CONTROL_NAME)
        self.control_identity = _identity(self.control_path)
        with closing(self._connect(read_only=True)) as db:
            row = db.execute("SELECT * FROM control_meta WHERE singleton=1").fetchone()
            if (row is None or row["schema_version"] != 1 or row["store_id"] != store_id
                    or row["content_hash_version"] != 2
                    or (row["root_device"], row["root_file_id"]) != tuple(
                        f"{part:x}" for part in self.root_identity)
                    or (row["control_device"], row["control_file_id"]) != tuple(
                        f"{part:x}" for part in self.control_identity)):
                raise GenerationError("private store identity or hash version mismatch")
            self._check_control(db)

    @classmethod
    def create(cls) -> "GenerationStore":
        root = Path(tempfile.mkdtemp(prefix="toolvault-private-"))
        try:
            os.chmod(root, 0o700)
            root_identity = _identity(root, directory=True)
            control = root / CONTROL_NAME
            with control.open("xb"):
                pass
            store_id = "store-" + uuid.uuid4().hex
            db = sqlite3.connect(control)
            try:
                db.executescript(SCHEMA.read_text(encoding="utf-8"))
                db.execute("PRAGMA journal_mode=DELETE")
                db.execute("PRAGMA synchronous=EXTRA")
                db.execute("INSERT INTO control_meta VALUES (1,1,?,?,?,?,?,2)",
                           (store_id, *(f"{part:x}" for part in root_identity),
                            *(f"{part:x}" for part in _identity(control))))
                db.commit()
            finally:
                db.close()
            # Keep lock name reserved; do not remove it on close or recovery.
            with (root / LOCK_NAME).open("xb") as lock:
                lock.write(b"0")
                lock.flush()
                os.fsync(lock.fileno())
            return cls(root, store_id)
        except BaseException:
            # An incomplete new store is never adopted automatically.
            raise

    @classmethod
    def open(cls, root: Path, store_id: str) -> "GenerationStore":
        if not isinstance(store_id, str) or not store_id.startswith("store-"):
            raise GenerationError("expected opaque store identity")
        return cls(root, store_id)

    def _check_entries(self):
        if _identity(self.root, directory=True) != self.root_identity:
            raise GenerationError("private directory identity changed")
        if _identity(self.control_path) != self.control_identity:
            raise GenerationError("control database identity changed")
        _identity(self.root / LOCK_NAME)

    def _connect(self, *, read_only: bool = False) -> sqlite3.Connection:
        self._check_entries() if hasattr(self, "control_identity") else None
        mode = "ro" if read_only else "rw"
        db = sqlite3.connect(self.control_path.as_uri() + "?mode=" + mode,
                             uri=True, timeout=BUSY_SECONDS, isolation_level=None)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA busy_timeout=5000")
            if read_only:
                db.execute("PRAGMA query_only=ON")
            else:
                db.execute("PRAGMA journal_mode=DELETE")
                db.execute("PRAGMA synchronous=EXTRA")
            self._check_entries()
            return db
        except BaseException:
            db.close()
            raise

    @staticmethod
    def _check_control(db):
        present = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='trigger'")}
        if not IMMUTABILITY_TRIGGERS.issubset(present):
            raise GenerationError("control schema lacks immutability guards")
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise GenerationError("control database corrupt")
        if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise GenerationError("control foreign key violation")
        pointer = db.execute(
            "SELECT generation_id,epoch FROM active_pointer WHERE singleton=1").fetchone()
        if pointer is None or (pointer[0] is None and pointer[1] != 0):
            raise GenerationError("active pointer missing or cleared")
        active = db.execute("SELECT generation_id FROM generation WHERE state='ACTIVE'").fetchall()
        if len(active) > 1 or (active[0][0] if active else None) != pointer[0]:
            raise GenerationError("active pointer/state mismatch")
        if active:
            event = db.execute(
                "SELECT generation_id,pointer_epoch FROM generation_event "
                "WHERE event_kind='PUBLISHED' ORDER BY event_id DESC LIMIT 1").fetchone()
            epoch = db.execute("SELECT epoch FROM active_pointer WHERE singleton=1").fetchone()[0]
            if event is None or (event[0], event[1]) != (pointer[0], epoch):
                raise GenerationError("publication ledger mismatch")

    @contextmanager
    def _write(self):
        self._check_entries()
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            if db.in_transaction:
                db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def _active(db):
        return db.execute(
            "SELECT g.*,p.epoch FROM active_pointer p LEFT JOIN generation g "
            "ON g.generation_id=p.generation_id WHERE p.singleton=1").fetchone()

    @staticmethod
    def _result(row, epoch: int, no_op: bool = False):
        return GenerationResult(row["generation_id"], row["registry_revision"],
                                row["content_sha256"], epoch, no_op)

    @staticmethod
    def _event(db, row, kind: str, epoch=None):
        db.execute(
            "INSERT INTO generation_event(generation_id,operation_id,event_kind,"
            "expected_parent_id,input_receipt_sha256,content_sha256,pointer_epoch) "
            "VALUES(?,?,?,?,?,?,?)",
            (row["generation_id"], row["operation_id"], kind, row["parent_id"],
             row["input_receipt_sha256"], row["content_sha256"], epoch))

    def _file_path(self, row) -> Path:
        name = row["file_name"]
        if name != row["generation_id"] + ".sqlite":
            raise GenerationError("generation file name mismatch")
        return _private_path(self.root, name)

    def _verify_file(self, row) -> tuple[object, InventoryRegistry]:
        """Reject detectable replacement; separate handles cannot prove object binding."""
        if row["state"] not in {"SEALED", "ACTIVE", "RETIRED"}:
            raise GenerationError("generation is not sealed")
        if not row["registry_revision"] or not row["file_sha256"]:
            raise GenerationError("missing generation seal")
        try:
            accepted = validate_batch(Batch.from_mapping(json.loads(row["batch_json"])))
        except (ValueError, TypeError, KeyError) as exc:
            raise GenerationError("stored batch invalid") from exc
        if (accepted.input_receipt_sha256 != row["input_receipt_sha256"]
                or accepted.content_sha256 != row["content_sha256"]
                or accepted.batch.root_id != row["root_id"]
                or accepted.batch.source_id != row["source_id"]
                or accepted.batch.operation_id != row["operation_id"]
                or accepted.batch.expected_parent_id != row["parent_id"]):
            raise GenerationError("stored batch seal mismatch")
        path = self._file_path(row)
        before = _identity(path)
        if (row["file_device"], row["file_id"]) != tuple(
                f"{part:x}" for part in before):
            raise GenerationError("generation file identity mismatch")
        if any((self.root / (path.name + suffix)).exists()
               for suffix in ("-wal", "-journal", "-shm")):
            raise GenerationError("live generation sidecar")
        handle = path.open("rb")
        try:
            if (os.fstat(handle.fileno()).st_dev, os.fstat(handle.fileno()).st_ino) != before:
                raise GenerationError("generation file replaced during open")
            if _sha256_file(handle) != row["file_sha256"]:
                raise GenerationError("generation file digest mismatch")
            registry = InventoryRegistry(path)
            try:
                meta = registry.connection.execute(
                    "SELECT record_counts FROM registry_meta WHERE singleton=1"
                ).fetchone()
                expected = {name: registry.connection.execute(
                    f"SELECT count(*) FROM {name}").fetchone()[0] for name in TABLES}
                if (registry.generation_id != row["generation_id"]
                        or registry.root_id != row["root_id"]
                        or registry.revision != row["registry_revision"]
                        or json.loads(meta[0]) != expected
                        or expected["file_candidate"] != sum(
                            o.kind == "FILE" for o in accepted.batch.observations)
                        or _identity(path) != before
                        or _sha256_file(handle) != row["file_sha256"]):
                    raise GenerationError("generation identity, counts or revision mismatch")
                return handle, registry
            except BaseException:
                registry.close()
                raise
        except BaseException:
            handle.close()
            raise

    def pin(self) -> PinnedGeneration:
        with closing(self._connect(read_only=True)) as db:
            db.execute("BEGIN")
            self._check_control(db)
            row = self._active(db)
            if row is None or row["generation_id"] is None:
                raise GenerationError("no published generation")
            snapshot = dict(row)
            db.commit()
        handle, registry = self._verify_file(snapshot)
        return PinnedGeneration(handle, registry, self._result(snapshot, snapshot["epoch"]))

    def _validate_active_for_write(self):
        with closing(self._connect(read_only=True)) as db:
            self._check_control(db)
            active = self._active(db)
            if active["generation_id"] is None:
                return
            snapshot = dict(active)
        handle, registry = self._verify_file(snapshot)
        registry.close()
        handle.close()

    def _existing_operation(self, db, accepted: AcceptedBatch):
        batch = accepted.batch
        row = db.execute("SELECT * FROM generation WHERE operation_id=?",
                         (batch.operation_id,)).fetchone()
        if row is not None:
            if (row["input_receipt_sha256"] != accepted.input_receipt_sha256
                    or row["parent_id"] != batch.expected_parent_id):
                raise GenerationError("operation ID reused with different input")
            return row
        event = db.execute(
            "SELECT * FROM generation_event WHERE operation_id=? AND event_kind='NOOP'",
            (batch.operation_id,)).fetchone()
        if event is not None:
            if (event["input_receipt_sha256"] != accepted.input_receipt_sha256
                    or event["expected_parent_id"] != batch.expected_parent_id):
                raise GenerationError("operation ID reused with different input")
            return event
        return None

    def _reserve(self, accepted: AcceptedBatch, action: str):
        batch = accepted.batch
        with self._write() as db:
            existing = self._existing_operation(db, accepted)
            active = self._active(db)
            active_id = active["generation_id"]
            if existing is not None:
                if "action" in existing.keys() and existing["action"] != action:
                    raise GenerationError("operation action mismatch")
                if "event_kind" in existing.keys() and action != "INTAKE":
                    raise GenerationError("no-op operation cannot be rollback")
                if "event_kind" in existing.keys():
                    prior = db.execute("SELECT * FROM generation WHERE generation_id=?",
                                       (existing["generation_id"],)).fetchone()
                    if prior is None:
                        raise GenerationError("no-op target missing")
                    return dict(prior, epoch=existing["pointer_epoch"]), "RETRY_NOOP"
                return existing, "EXISTING"
            if active_id != batch.expected_parent_id:
                raise GenerationError("expected parent conflict")
            event_count = db.execute(
                "SELECT count(*) FROM generation_event").fetchone()[0]
            if action == "INTAKE" and active_id is not None:
                current = db.execute("SELECT * FROM generation WHERE generation_id=?",
                                     (active_id,)).fetchone()
                if current["content_sha256"] == accepted.content_sha256:
                    if event_count + 1 > MAX_EVENTS:
                        raise GenerationError("generation event limit reached")
                    db.execute(
                        "INSERT INTO generation_event(generation_id,operation_id,event_kind,"
                        "expected_parent_id,input_receipt_sha256,content_sha256,pointer_epoch) "
                        "VALUES(?,?,?,?,?,?,?)",
                        (active_id, batch.operation_id, "NOOP", active_id,
                         accepted.input_receipt_sha256, accepted.content_sha256, active["epoch"]))
                    return current, "NOOP"
            if event_count + 4 > MAX_EVENTS:
                raise GenerationError("generation event limit reached")
            if db.execute("SELECT count(*) FROM generation").fetchone()[0] >= MAX_GENERATIONS:
                raise GenerationError("generation retention limit reached")
            generation_id = "gen-" + uuid.uuid4().hex
            filename = generation_id + ".sqlite"
            db.execute(
                "INSERT INTO generation(generation_id,parent_id,operation_id,action,state,"
                "source_id,root_id,input_receipt_sha256,content_sha256,file_name,batch_json) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (generation_id, active_id, batch.operation_id, action, "STAGING",
                 batch.source_id, batch.root_id, accepted.input_receipt_sha256,
                 accepted.content_sha256, filename,
                 json.dumps(asdict(batch), ensure_ascii=False, sort_keys=True,
                            separators=(",", ":"))))
            for o in batch.observations:
                db.execute(
                    "INSERT INTO observation VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (generation_id, o.ordinal, o.observation_id, o.relative_path,
                     o.kind, f"{o.volume_serial:016x}", o.file_id, o.size_bytes,
                     o.mtime_ticks, o.source_provenance_id))
            row = db.execute("SELECT * FROM generation WHERE generation_id=?",
                             (generation_id,)).fetchone()
            self._event(db, row, "STAGED")
            return dict(row), "NEW"

    def _seal(self, row, accepted: AcceptedBatch, fault: Callable[[str], None] | None):
        path = self._file_path(row)
        try:
            revision = build_registry(path, to_registry_records(accepted),
                                      generation_id=row["generation_id"],
                                      root_id=row["root_id"])
            if fault:
                fault("after_build")
            with path.open("rb+") as handle:
                os.fsync(handle.fileno())
                digest = _sha256_file(handle)
            file_identity = tuple(f"{part:x}" for part in _identity(path))
            provisional = dict(row, state="SEALED", registry_revision=revision,
                               file_sha256=digest, file_device=file_identity[0],
                               file_id=file_identity[1])
            handle, registry = self._verify_file(provisional)
            registry.close()
            handle.close()
            if fault:
                fault("before_seal")
            with self._write() as db:
                current = db.execute("SELECT * FROM generation WHERE generation_id=?",
                                     (row["generation_id"],)).fetchone()
                if current["state"] != "STAGING":
                    raise GenerationError("staging state changed")
                db.execute(
                    "UPDATE generation SET state='SEALED',registry_revision=?,file_sha256=?,"
                    "file_device=?,file_id=? WHERE generation_id=?",
                    (revision, digest, *file_identity, row["generation_id"]))
                self._event(db, current, "SEALED")
            if fault:
                fault("after_seal")
        except BaseException:
            with self._write() as db:
                current = db.execute("SELECT * FROM generation WHERE generation_id=?",
                                     (row["generation_id"],)).fetchone()
                if current["state"] == "STAGING":
                    db.execute("UPDATE generation SET state='ABORTED' WHERE generation_id=?",
                               (row["generation_id"],))
                    self._event(db, current, "ABORTED")
            raise

    def _publish_sealed(self, row, fault: Callable[[str], None] | None):
        handle, registry = self._verify_file(row)
        registry.close()
        handle.close()
        with self._write() as db:
            current = db.execute("SELECT * FROM generation WHERE generation_id=?",
                                 (row["generation_id"],)).fetchone()
            if current["state"] != "SEALED":
                raise GenerationError("not a sealed publication intent")
            active = self._active(db)
            if active["generation_id"] != current["parent_id"]:
                raise GenerationError("expected parent conflict")
            epoch = active["epoch"] + 1
            if active["generation_id"] is not None:
                old = db.execute("SELECT * FROM generation WHERE generation_id=?",
                                 (active["generation_id"],)).fetchone()
                db.execute("UPDATE generation SET state='RETIRED' WHERE generation_id=?",
                           (old["generation_id"],))
                self._event(db, old, "RETIRED", epoch)
            db.execute("UPDATE generation SET state='ACTIVE' WHERE generation_id=?",
                       (current["generation_id"],))
            db.execute("UPDATE active_pointer SET generation_id=?,epoch=? WHERE singleton=1",
                       (current["generation_id"], epoch))
            self._event(db, current, "PUBLISHED", epoch)
            if fault:
                fault("before_pointer_commit")
        if fault:
            fault("after_pointer_commit")
        return self._result(current, epoch)

    def ingest(self, batch: Batch, *, action: str = "INTAKE",
               fault: Callable[[str], None] | None = None) -> GenerationResult:
        """Publish or return historical evidence for an identical completed operation.

        A retry validates the current active generation but does not verify the
        retired operation's file. Call pin() to verify current read availability.
        """
        if action != "INTAKE":
            raise GenerationError("use rollback for rollback publication")
        accepted = validate_batch(batch)
        with _writer_lock(self.root / LOCK_NAME):
            self._check_entries()
            self._validate_active_for_write()
            row, disposition = self._reserve(accepted, action)
            if disposition == "NOOP":
                with closing(self._connect(read_only=True)) as db:
                    epoch = self._active(db)["epoch"]
                return self._result(row, epoch, True)
            if disposition == "RETRY_NOOP":
                return self._result(row, row["epoch"], True)
            if disposition == "EXISTING":
                if row["state"] in {"ACTIVE", "RETIRED"}:
                    with closing(self._connect(read_only=True)) as db:
                        event = db.execute(
                            "SELECT pointer_epoch FROM generation_event "
                            "WHERE generation_id=? AND event_kind='PUBLISHED' "
                            "ORDER BY event_id DESC LIMIT 1",
                            (row["generation_id"],)).fetchone()
                        if event is None:
                            raise GenerationError("published operation lacks event")
                    return self._result(row, event[0])
                if row["state"] != "SEALED":
                    raise GenerationError("operation requires recovery or is terminal")
            else:
                self._seal(row, accepted, fault)
            with closing(self._connect(read_only=True)) as db:
                sealed = db.execute("SELECT * FROM generation WHERE generation_id=?",
                                    (row["generation_id"],)).fetchone()
            return self._publish_sealed(sealed, fault)

    def rollback(self, generation_id: str, operation_id: str,
                 expected_parent_id: str) -> GenerationResult:
        with closing(self._connect(read_only=True)) as db:
            row = db.execute("SELECT * FROM generation WHERE generation_id=?",
                             (generation_id,)).fetchone()
            if row is None or row["state"] not in {"ACTIVE", "RETIRED"}:
                raise GenerationError("rollback source unavailable")
            batch = Batch.from_mapping(json.loads(row["batch_json"]))
        replacement = replace(batch, operation_id=operation_id,
                              expected_parent_id=expected_parent_id)
        accepted = validate_batch(replacement)
        with _writer_lock(self.root / LOCK_NAME):
            self._validate_active_for_write()
            source_handle, source_registry = self._verify_file(row)
            source_registry.close()
            source_handle.close()
            result, disposition = self._reserve(accepted, "ROLLBACK")
            if disposition == "EXISTING":
                if result["state"] in {"ACTIVE", "RETIRED"}:
                    with closing(self._connect(read_only=True)) as db:
                        event = db.execute(
                            "SELECT pointer_epoch FROM generation_event "
                            "WHERE generation_id=? AND event_kind='PUBLISHED' "
                            "ORDER BY event_id DESC LIMIT 1",
                            (result["generation_id"],)).fetchone()
                        if event is None:
                            raise GenerationError("published rollback lacks event")
                        return self._result(result, event[0])
                if result["state"] != "SEALED":
                    raise GenerationError("rollback operation requires recovery")
            elif disposition == "NEW":
                self._seal(result, accepted, None)
            else:
                raise GenerationError("rollback cannot be a no-op")
            with closing(self._connect(read_only=True)) as db:
                sealed = db.execute("SELECT * FROM generation WHERE generation_id=?",
                                    (result["generation_id"],)).fetchone()
            return self._publish_sealed(sealed, None)

    def quarantine(self, generation_id: str) -> None:
        """Explicitly quarantine a non-active generation; never change the pointer."""
        with _writer_lock(self.root / LOCK_NAME):
            self._validate_active_for_write()
            with self._write() as db:
                row = db.execute("SELECT * FROM generation WHERE generation_id=?",
                                 (generation_id,)).fetchone()
                if row is None or row["state"] not in {"STAGING", "SEALED", "RETIRED"}:
                    raise GenerationError("generation cannot be quarantined")
                db.execute("UPDATE generation SET state='QUARANTINED' WHERE generation_id=?",
                           (generation_id,))
                self._event(db, row, "QUARANTINED")

    def recover(self) -> dict[str, tuple[str, ...]]:
        """Inspect private ledger; abort incomplete staging and report sealed intents.

        Never guesses whether a sealed intent should be published. The caller may
        retry its exact operation after checking the active pointer.
        """
        with _writer_lock(self.root / LOCK_NAME):
            self._validate_active_for_write()
            with self._write() as db:
                self._check_control(db)
                if db.execute("SELECT count(*) FROM generation").fetchone()[0] > MAX_GENERATIONS:
                    raise GenerationError("generation retention limit exceeded")
                if db.execute("SELECT count(*) FROM generation_event").fetchone()[0] > MAX_EVENTS:
                    raise GenerationError("generation event limit exceeded")
                staging = db.execute(
                    "SELECT * FROM generation WHERE state='STAGING' ORDER BY generation_id"
                ).fetchall()
                for row in staging:
                    db.execute("UPDATE generation SET state='ABORTED' WHERE generation_id=?",
                               (row["generation_id"],))
                    self._event(db, row, "ABORTED")
                sealed = db.execute(
                    "SELECT * FROM generation WHERE state='SEALED' "
                    "ORDER BY generation_id").fetchall()
            valid_pending, invalid_pending = [], []
            for row in sealed:
                try:
                    handle, registry = self._verify_file(row)
                    registry.close()
                    handle.close()
                    valid_pending.append(row["generation_id"])
                except (GenerationError, RegistryError, OSError, sqlite3.Error, ValueError):
                    invalid_pending.append(row["generation_id"])
            # Inspect only this private store; unknown files are reported, not deleted.
            known = {CONTROL_NAME, LOCK_NAME}
            with closing(self._connect(read_only=True)) as db:
                known.update(row[0] for row in db.execute("SELECT file_name FROM generation"))
            unknown_names = []
            for count, entry in enumerate(self.root.iterdir(), 1):
                if count > MAX_PRIVATE_ENTRIES:
                    raise GenerationError("private store entry limit exceeded")
                if entry.name not in known and entry.name not in {
                        CONTROL_NAME + "-journal", CONTROL_NAME + "-wal",
                        CONTROL_NAME + "-shm"}:
                    unknown_names.append(entry.name)
            unknown = tuple(sorted(unknown_names))
            return {"aborted": tuple(row["generation_id"] for row in staging),
                    "sealed_pending": tuple(valid_pending),
                    "invalid_sealed": tuple(invalid_pending),
                    "unknown_files": unknown}
