PRAGMA foreign_keys=ON;
PRAGMA user_version=1;

CREATE TABLE control_meta (
    singleton INTEGER PRIMARY KEY CHECK(singleton=1),
    schema_version INTEGER NOT NULL CHECK(schema_version=1),
    store_id TEXT NOT NULL,
    root_device TEXT NOT NULL,
    root_file_id TEXT NOT NULL,
    control_device TEXT NOT NULL,
    control_file_id TEXT NOT NULL,
    content_hash_version INTEGER NOT NULL CHECK(content_hash_version=2)
);
CREATE TABLE generation (
    generation_id TEXT PRIMARY KEY,
    parent_id TEXT REFERENCES generation(generation_id),
    operation_id TEXT NOT NULL UNIQUE,
    action TEXT NOT NULL CHECK(action IN ('INTAKE','ROLLBACK')),
    state TEXT NOT NULL CHECK(state IN
        ('STAGING','SEALED','ACTIVE','RETIRED','ABORTED','QUARANTINED')),
    source_id TEXT NOT NULL,
    root_id TEXT NOT NULL,
    input_receipt_sha256 TEXT NOT NULL CHECK(length(input_receipt_sha256)=64),
    content_sha256 TEXT NOT NULL CHECK(length(content_sha256)=64),
    registry_revision TEXT CHECK(registry_revision IS NULL OR length(registry_revision)=64),
    file_sha256 TEXT CHECK(file_sha256 IS NULL OR length(file_sha256)=64),
    file_device TEXT,
    file_id TEXT,
    file_name TEXT NOT NULL UNIQUE,
    batch_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX generation_parent ON generation(parent_id);
CREATE TABLE observation (
    generation_id TEXT NOT NULL REFERENCES generation(generation_id),
    ordinal INTEGER NOT NULL CHECK(ordinal>=0),
    observation_id TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('FILE','DIRECTORY')),
    volume_serial_hex TEXT NOT NULL CHECK(length(volume_serial_hex)=16),
    file_id TEXT NOT NULL CHECK(length(file_id)=32),
    size_bytes INTEGER NOT NULL CHECK(size_bytes>=0),
    mtime_ticks INTEGER NOT NULL CHECK(mtime_ticks>=0),
    source_provenance_id TEXT NOT NULL,
    PRIMARY KEY(generation_id,ordinal),
    UNIQUE(generation_id,observation_id),
    UNIQUE(generation_id,relative_path),
    UNIQUE(generation_id,volume_serial_hex,file_id)
);
CREATE TABLE active_pointer (
    singleton INTEGER PRIMARY KEY CHECK(singleton=1),
    generation_id TEXT REFERENCES generation(generation_id),
    epoch INTEGER NOT NULL DEFAULT 0 CHECK(epoch>=0)
);
INSERT INTO active_pointer(singleton,generation_id,epoch) VALUES(1,NULL,0);
CREATE TABLE generation_event (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    generation_id TEXT REFERENCES generation(generation_id),
    operation_id TEXT NOT NULL,
    event_kind TEXT NOT NULL CHECK(event_kind IN
        ('STAGED','SEALED','PUBLISHED','RETIRED','ABORTED','QUARANTINED','NOOP')),
    expected_parent_id TEXT,
    input_receipt_sha256 TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    pointer_epoch INTEGER,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX noop_operation ON generation_event(operation_id)
    WHERE event_kind='NOOP';
-- INSERT OR REPLACE can bypass DELETE triggers when recursive_triggers is OFF.
-- Reject colliding INSERTs before SQLite can replace immutable rows.
CREATE TRIGGER control_meta_singleton_insert BEFORE INSERT ON control_meta
WHEN EXISTS(SELECT 1 FROM control_meta)
BEGIN SELECT RAISE(ABORT,'control metadata singleton already exists'); END;
CREATE TRIGGER control_meta_no_update BEFORE UPDATE ON control_meta
BEGIN SELECT RAISE(ABORT,'control metadata is immutable'); END;
CREATE TRIGGER control_meta_no_delete BEFORE DELETE ON control_meta
BEGIN SELECT RAISE(ABORT,'control metadata is immutable'); END;
CREATE TRIGGER pointer_singleton_insert BEFORE INSERT ON active_pointer
WHEN EXISTS(SELECT 1 FROM active_pointer)
BEGIN SELECT RAISE(ABORT,'active pointer singleton already exists'); END;
CREATE TRIGGER pointer_no_delete BEFORE DELETE ON active_pointer
BEGIN SELECT RAISE(ABORT,'active pointer cannot be removed'); END;
CREATE TRIGGER generation_no_replace BEFORE INSERT ON generation
WHEN EXISTS(SELECT 1 FROM generation WHERE generation_id=NEW.generation_id
    OR operation_id=NEW.operation_id OR file_name=NEW.file_name)
BEGIN SELECT RAISE(ABORT,'generation lineage is append-only'); END;
CREATE TRIGGER generation_no_delete BEFORE DELETE ON generation
BEGIN SELECT RAISE(ABORT,'generation lineage is append-only'); END;
CREATE TRIGGER observation_no_replace BEFORE INSERT ON observation
WHEN EXISTS(SELECT 1 FROM observation WHERE generation_id=NEW.generation_id
    AND (ordinal=NEW.ordinal OR observation_id=NEW.observation_id
         OR relative_path=NEW.relative_path
         OR (volume_serial_hex=NEW.volume_serial_hex AND file_id=NEW.file_id)))
BEGIN SELECT RAISE(ABORT,'observations are immutable'); END;
CREATE TRIGGER event_no_replace BEFORE INSERT ON generation_event
WHEN (NEW.event_id IS NOT NULL AND EXISTS(
          SELECT 1 FROM generation_event WHERE event_id=NEW.event_id))
  OR (NEW.event_kind='NOOP' AND EXISTS(
          SELECT 1 FROM generation_event
          WHERE operation_id=NEW.operation_id AND event_kind='NOOP'))
BEGIN SELECT RAISE(ABORT,'events are append-only'); END;
CREATE TRIGGER event_no_update BEFORE UPDATE ON generation_event
BEGIN SELECT RAISE(ABORT,'events are append-only'); END;
CREATE TRIGGER event_no_delete BEFORE DELETE ON generation_event
BEGIN SELECT RAISE(ABORT,'events are append-only'); END;
CREATE TRIGGER observation_no_update AFTER UPDATE ON observation
BEGIN SELECT RAISE(ABORT,'observations are immutable'); END;
CREATE TRIGGER observation_no_delete BEFORE DELETE ON observation
BEGIN SELECT RAISE(ABORT,'observations are immutable'); END;
CREATE TRIGGER generation_state_guard BEFORE UPDATE OF state ON generation
WHEN NOT (
    (OLD.state='STAGING' AND NEW.state IN ('SEALED','ABORTED','QUARANTINED')) OR
    (OLD.state='SEALED' AND NEW.state IN ('ACTIVE','ABORTED','QUARANTINED')) OR
    (OLD.state='ACTIVE' AND NEW.state IN ('RETIRED','QUARANTINED')) OR
    (OLD.state='RETIRED' AND NEW.state='QUARANTINED')
)
BEGIN SELECT RAISE(ABORT,'invalid generation transition'); END;
CREATE TRIGGER observation_staging_only BEFORE INSERT ON observation
WHEN (SELECT state FROM generation WHERE generation_id=NEW.generation_id)!='STAGING'
BEGIN SELECT RAISE(ABORT,'observations require staging'); END;
CREATE TRIGGER pointer_active BEFORE UPDATE OF generation_id ON active_pointer
WHEN NEW.generation_id IS NOT NULL AND
     (SELECT state FROM generation WHERE generation_id=NEW.generation_id)!='ACTIVE'
BEGIN SELECT RAISE(ABORT,'pointer requires active generation'); END;

CREATE TRIGGER generation_identity_immutable BEFORE UPDATE ON generation
WHEN NEW.generation_id IS NOT OLD.generation_id
  OR NEW.parent_id IS NOT OLD.parent_id
  OR NEW.operation_id IS NOT OLD.operation_id
  OR NEW.action IS NOT OLD.action
  OR NEW.source_id IS NOT OLD.source_id
  OR NEW.root_id IS NOT OLD.root_id
  OR NEW.input_receipt_sha256 IS NOT OLD.input_receipt_sha256
  OR NEW.content_sha256 IS NOT OLD.content_sha256
  OR NEW.file_name IS NOT OLD.file_name
  OR NEW.batch_json IS NOT OLD.batch_json
  OR NEW.created_at IS NOT OLD.created_at
BEGIN SELECT RAISE(ABORT,'generation identity is immutable'); END;
CREATE TRIGGER generation_seal_immutable BEFORE UPDATE ON generation
WHEN OLD.state!='STAGING' AND
     (NEW.registry_revision IS NOT OLD.registry_revision
      OR NEW.file_sha256 IS NOT OLD.file_sha256
      OR NEW.file_device IS NOT OLD.file_device
      OR NEW.file_id IS NOT OLD.file_id)
BEGIN SELECT RAISE(ABORT,'generation seal is immutable'); END;
CREATE TRIGGER pointer_epoch_monotonic BEFORE UPDATE ON active_pointer
WHEN NEW.epoch!=OLD.epoch+1
BEGIN SELECT RAISE(ABORT,'invalid pointer epoch'); END;

CREATE TRIGGER generation_insert_staging BEFORE INSERT ON generation
WHEN NEW.state!='STAGING'
BEGIN SELECT RAISE(ABORT,'generation must start staging'); END;

CREATE TRIGGER pointer_never_clear BEFORE UPDATE OF generation_id ON active_pointer
WHEN NEW.generation_id IS NULL
BEGIN SELECT RAISE(ABORT,'published pointer cannot be cleared'); END;
