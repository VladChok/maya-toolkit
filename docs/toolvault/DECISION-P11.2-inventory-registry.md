# DECISION P11.2 — ToolVault inventory registry and paged Manager

Status: PROPOSED / DESIGN ONLY / IMPLEMENTATION HOLD / MERGE HOLD / TAKE=0
Date: 2026-10-10
Base: `b98cacdebcae546fc862dff946f743b61be35298`

## Context and decision

P10 serves a synthetic fixture. P11.1 found 16,311 filesystem entries and 4,410 candidate files by suffix. Those counts are not counts of tools. Its full v0.1 projection is 3,951,317 bytes; `Catalog` accepts at most 1,048,576 fixture bytes. The browser currently requests only the first 100 catalog rows.

**Decision:** use a local, versioned SQLite registry for real inventory metadata. Keep the P10 fixture provider as the default and add an explicit local registry provider in a later authorized stage. The server opens one immutable registry generation per request in read-only mode. Catalog queries page **tool families**, not file candidates. Unassigned candidates remain in a separate review queue. No real file becomes a tool merely because its suffix looks relevant.

The registry is local data outside the repository and outside the scanned source root. It contains metadata and opaque evidence references, never source bytes. A local root mapping is configuration outside Git; API responses and committed documentation contain no absolute source paths. P11.1's metadata adapter is an intake prototype, not an API integration.

## Storage choice

| Option | Benefit | Cost / decision |
| --- | --- | --- |
| One indexed JSON document | Simple export and review | Loading the observed projection exceeds the current fixture cap; custom secondary indexes, snapshot switching and atomicity would be needed. Rejected for the live provider. |
| Sharded indexed JSON | Bounded reads | Requires custom index consistency, revision and crash-recovery rules. Deferred as an export format only. |
| SQLite via Python stdlib | Indexed filters/sorts, bounded page reads, foreign keys and transactional offline builds | Requires a versioned local snapshot builder and read-only connection discipline. Selected. No package installation. |

The offline builder creates a new generation in a local staging location, checks schema/foreign keys and integrity, closes it, and atomically switches a small generation pointer. The API never writes a registry, never opens the source root, and opens the selected generation with `mode=ro`, `PRAGMA query_only=ON`, `foreign_keys=ON` and `trusted_schema=OFF`. A writer must not replace an open database in place. Registry generations are immutable; old generations remain until no request uses them. Registry file bytes, source content and local path mappings are not committed.

## Data schema v1 (local registry)

All IDs are opaque, bounded and unique. `UNKNOWN` is a stored state, not an empty string or an inferred claim. The schema separates factual metadata, analyzer conclusions and runtime proof.

| Table | Key fields and constraints | Meaning |
| --- | --- | --- |
| `registry_meta` | `schema_version`, `revision_sha256`, `generation_id`, `built_at`, `root_id`, `record_counts` | One immutable generation. Revision hashes canonical sorted registry content and is domain-separated from fixture revisions. No absolute root path. |
| `file_candidate` | `candidate_id PK`, `root_id`, `relative_path` (local only), `size_bytes`, `mtime_ns`, `suffix`, `inventory_status`, `provenance_id`; unique `(root_id, relative_path)` | Observed file metadata. Candidate ID is path-derived; a rename can change it. This is not a tool identity. No source bytes or automatic verification. |
| `tool_family` | `family_id PK`, `display_name`, `description`, `inventory_status`, `verification_status`, `provenance_id`, `name_key`, `search_key`, `first_category_key` | Reviewed, persistent tool identity independent of a file path. A curator establishes family membership. |
| `family_category` | `(family_id, category_id) PK`, `ordinal` | Ordered categories preserve the existing `category_ids` array and category sort/filter behavior. |
| `tool_package` | `package_id PK`, `family_id FK`, `version_label`, `source_kind`, `license_status`, `provenance_id` | A version or distribution of a family. Unknown version/source/license remain explicit. |
| `package_candidate` | `(package_id, candidate_id) PK`, `assignment_basis`, `evidence_id NULL` | Reviewed many-to-many association. No suffix-only automatic assignment. |
| `provenance` | `provenance_id PK`, `origin_kind`, `local_ref_id`, `observed_at`, `trust_level` | Opaque local reference; resolver and absolute path stay outside the DB/API contract. |
| `evidence` | `evidence_id PK`, `subject_type`, `subject_id`, `grade`, `claim`, `local_ref_id`, `limitations`, `recorded_at` | Grade uses the P10 evidence vocabulary. Original grade is preserved. Subject existence is checked during build. |
| `claim` | `claim_id PK`, `subject_type/id`, `field`, `value`, `claim_class`, `evidence_id NULL` | `FACT`, `ANALYZER_INFERENCE`, `REPORTED` or `RUNTIME_RESULT`; compatibility and dependencies are claims with provenance, not guessed columns. |

Use `CHECK` constraints for status/grade/class values, foreign keys for package/family/candidate links and build-time validation for polymorphic evidence subjects. Index `tool_family(first_category_key, name_key, family_id)`, `tool_family(name_key, family_id)`, `family_category(category_id, family_id)`, `tool_package(family_id)`, `package_candidate(candidate_id)`, and `evidence(subject_type, subject_id)`. `search_key` combines display name, summary and ordered category IDs using Python `casefold()`; query matching keeps P10's stripped, literal substring semantics. An FTS index may be evaluated later without changing results.

A file candidate can be `DISCOVERED` based on safe metadata. `source_kind`, version, dependencies, Maya compatibility and verification remain `UNKNOWN` until supported by a specific claim. `VERIFIED` requires a linked `verified_runtime` evidence record and a matching runtime result; neither a filename nor a reported test can promote it. Provenance references never resolve to source content through the public API.

## Pagination, revision and bounds

`GET /api/v1/catalog` returns the existing `items`, `next_cursor`, `catalog_revision` shape. In registry mode it queries families with the existing query/category/sort/limit semantics. Sorting uses precomputed casefold keys and `family_id` as a final tiebreaker. The decoded query remains at most 128 characters, cursor at most 512 characters and page `limit` 1–100 (default 30). An index/offset cursor is acceptable for this bounded registry, with a measured performance gate before scale-up. Do not load all families into Python or the browser.

Keep the current opaque cursor structure and maximum length. Bind it to normalized query/filter/sort and the active registry revision. On a generation change, an old cursor returns **409**; malformed or mismatched cursors return **400**. Each request pins one generation. The next-page check continues to use the original request-target encoding and replaces an existing cursor, as in P10.5.3. The **2,048-character URI** and **256 KiB response** caps remain. Oversized current or continuation URLs return **414** before issuing an unusable cursor. A large detail response is bounded and fails explicitly rather than truncating claims.

A registry revision is the SHA256 of canonical sorted metadata plus a provider/domain tag. It changes on any family/package/claim/evidence change that can affect a response. Fixture and registry revisions cannot collide by construction. The server reads the active generation at request start; it does not continue across generations under one cursor.

## API and UI compatibility matrix

| Surface | P10 behavior | P11 proposal | Compatibility |
| --- | --- | --- | --- |
| `GET /api/v1/catalog` | Fixture summaries, cursor/revision | Same route and response keys; registry mode returns paged **families**. Optional compact inventory/verification badges may be additive. | Existing fixture mode unchanged. |
| `GET /api/v1/tools/{id}` | Tool, packages, compatibility, license, installed state, evidence | Preserve fields; add one `inventory` object with `version`, `source_kind`, provenance ID/kind, compatibility, dependencies, inventory and verification status. Unknown is explicit; installed state is `unknown` until independently observed. | Additive response; no real path. |
| `GET /api/v1/tools/{id}/evidence` | Paged evidence and grade | Same shape; registry-backed evidence retains original grade and limitations. | Compatible. |
| Source preview route | Confined synthetic fixture text | Remains fixture-only. Real registry packages expose no previewable source ID in this phase. | Existing route unchanged; real source preview requires separate security design. |
| `GET /api/v1/health` | Health and revision | Same keys; active provider revision reported. | Compatible. |
| Candidate review queue | None | A separate read-only, paged endpoint/view may be added only after explicit approval. Unassigned candidates do not pollute Catalog. | New optional surface, not in first stage. |

Manager UI adds incremental “Load more” behavior using `next_cursor`, resets pagination on query/filter/sort changes, retains stable selected family ID, and shows `UNKNOWN` and “no evidence” plainly. It never inserts source text as HTML. The existing first-100-only behavior is insufficient for full registry mode.

## Migration and bounded implementation stages

1. **Registry foundation (first implementation authorization):** SQL schema, synthetic builder/reader, revision and validation tests. No live source scan, API route or UI change. Prove immutable read-only open, duplicate/foreign-key rejection, bounded page queries and no path leakage.
2. **Safe intake:** strengthen P11.1 scanner for Windows directory-handle confinement and concurrent mutation; build a local registry snapshot from the authorized root. No source-content reads or execution. Manual family/package assignment remains a separate reviewed step.
3. **Read-only API provider:** explicit local provider selection, registry-backed catalog/detail/evidence, old fixture mode retained, raw request-target cursor checks. Security and contract tests include generation swap and stale cursor.
4. **Manager UI:** incremental paging and inventory fields, responsive/keyboard smoke, no source preview for real entries.
5. **Independent verification gate:** real Windows reparse/race tests, bounded load and response tests, privacy audit, evidence-grade audit and human review of grouping. Merge remains on hold until separately authorized.

**Exact proposed write-set for stage 1:** `toolvault/core/inventory_registry.py`, `toolvault/core/inventory_schema_v1.sql`, `tests/test_toolvault_inventory_registry.py`. Changes to `catalog.py`, `contracts.py`, `read_api.py`, UI, installer or source root require later, separately scoped authorization.

## Safety and STOP criteria

- The source root is read-only. No dependency installation, Maya execution, donor code import, installer/transaction change, or source-byte publication.
- Before any live intake, prove opened-directory/file handles remain under the authorized root and reject symlink/junction/reparse traversal. P11.1's path-based scan is not proof against a concurrent directory swap. If robust Windows handle validation is unavailable, **STOP** live intake.
- Recheck file identity/metadata during snapshot build. On concurrent change, mark candidate stale or abort the generation; never infer runtime status. A generation is published only after complete validation.
- Reject duplicate IDs, unsafe relative paths, unresolved references, claims without provenance, evidence-grade promotion, schema mismatch and any registry output containing absolute local paths.
- Preserve P10 tests and fixture behavior. STOP if page results vary within one revision, old cursors silently resume after a generation change, URI/response limits must be raised without evidence, or an API/UI change exceeds its approved write-set.
- No P8 PR #1 changes and no merge to main under this decision.

This decision authorizes **design review only**. It does not authorize implementation or publishing the local P11.1 commit.
