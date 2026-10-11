PRAGMA foreign_keys = ON;

CREATE TABLE registry_meta (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    schema_version TEXT NOT NULL CHECK (schema_version = '1'),
    revision_sha256 TEXT NOT NULL CHECK (length(revision_sha256) = 64),
    generation_id TEXT NOT NULL,
    built_at TEXT NOT NULL,
    root_id TEXT NOT NULL,
    record_counts TEXT NOT NULL
);

CREATE TABLE provenance (
    provenance_id TEXT PRIMARY KEY,
    origin_kind TEXT NOT NULL CHECK (origin_kind IN ('filesystem_metadata', 'manual_record', 'manifest')),
    local_ref_id TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    trust_level TEXT NOT NULL CHECK (trust_level IN ('FACT', 'REPORTED', 'UNKNOWN'))
);

CREATE TABLE file_candidate (
    candidate_id TEXT PRIMARY KEY,
    root_id TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    size_bytes INTEGER NOT NULL CHECK (size_bytes >= 0),
    mtime_ns INTEGER NOT NULL CHECK (mtime_ns >= 0),
    suffix TEXT NOT NULL,
    inventory_status TEXT NOT NULL CHECK (inventory_status IN ('DISCOVERED', 'METADATA_RECORDED', 'BLOCKED', 'UNKNOWN')),
    provenance_id TEXT NOT NULL REFERENCES provenance(provenance_id),
    UNIQUE (root_id, relative_path)
);

CREATE TABLE tool_family (
    family_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    description TEXT NOT NULL,
    inventory_status TEXT NOT NULL CHECK (inventory_status IN ('DISCOVERED', 'METADATA_RECORDED', 'BLOCKED', 'UNKNOWN')),
    verification_status TEXT NOT NULL CHECK (verification_status IN ('REPORTED', 'STATIC_CHECKED', 'VERIFIED', 'UNKNOWN')),
    provenance_id TEXT NOT NULL REFERENCES provenance(provenance_id),
    name_key TEXT NOT NULL,
    search_key TEXT NOT NULL,
    first_category_key TEXT NOT NULL
);

CREATE TABLE family_category (
    family_id TEXT NOT NULL REFERENCES tool_family(family_id),
    category_id TEXT NOT NULL,
    ordinal INTEGER NOT NULL CHECK (ordinal >= 0),
    PRIMARY KEY (family_id, category_id),
    UNIQUE (family_id, ordinal)
);

CREATE TABLE tool_package (
    package_id TEXT PRIMARY KEY,
    family_id TEXT NOT NULL REFERENCES tool_family(family_id),
    version_label TEXT NOT NULL,
    source_kind TEXT NOT NULL CHECK (source_kind IN ('PURCHASED', 'OWN', 'EXTERNAL', 'UNKNOWN')),
    license_status TEXT NOT NULL CHECK (license_status IN ('cleared', 'restricted', 'unknown')),
    provenance_id TEXT NOT NULL REFERENCES provenance(provenance_id)
);

CREATE TABLE evidence (
    evidence_id TEXT PRIMARY KEY,
    subject_type TEXT NOT NULL CHECK (subject_type IN ('family', 'package', 'candidate')),
    subject_id TEXT NOT NULL,
    grade TEXT NOT NULL CHECK (grade IN ('source_located', 'reported_test', 'reproduced_test', 'observed_runtime', 'verified_runtime')),
    claim TEXT NOT NULL,
    local_ref_id TEXT NOT NULL,
    limitations_json TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    provenance_id TEXT NOT NULL REFERENCES provenance(provenance_id)
);

CREATE TABLE package_candidate (
    package_id TEXT NOT NULL REFERENCES tool_package(package_id),
    candidate_id TEXT NOT NULL REFERENCES file_candidate(candidate_id),
    assignment_basis TEXT NOT NULL CHECK (assignment_basis IN ('MANUAL_REVIEW', 'MANIFEST')),
    evidence_id TEXT REFERENCES evidence(evidence_id),
    PRIMARY KEY (package_id, candidate_id)
);

CREATE TABLE claim (
    claim_id TEXT PRIMARY KEY,
    subject_type TEXT NOT NULL CHECK (subject_type IN ('family', 'package', 'candidate')),
    subject_id TEXT NOT NULL,
    field TEXT NOT NULL,
    value TEXT NOT NULL,
    claim_class TEXT NOT NULL CHECK (claim_class IN ('FACT', 'ANALYZER_INFERENCE', 'REPORTED', 'RUNTIME_RESULT')),
    evidence_id TEXT REFERENCES evidence(evidence_id),
    provenance_id TEXT NOT NULL REFERENCES provenance(provenance_id)
);

CREATE INDEX idx_family_name ON tool_family(name_key, family_id);
CREATE INDEX idx_family_category_sort ON tool_family(first_category_key, name_key, family_id);
CREATE INDEX idx_family_category ON family_category(category_id, family_id);
CREATE INDEX idx_package_family ON tool_package(family_id);
CREATE INDEX idx_package_candidate ON package_candidate(candidate_id);
CREATE INDEX idx_evidence_subject ON evidence(subject_type, subject_id);
CREATE INDEX idx_claim_subject ON claim(subject_type, subject_id);
