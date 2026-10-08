# IMPORT_H — intake contract for additional Maya Markdown and artifacts

**Status:** READY_FOR_INTAKE; no new user MD files ingested yet.

## Goal
Merge separately supplied Maya development documentation into the private Maya toolkit knowledge base while preserving source history and distinguishing proven code from designs and claims.

## Intake procedure
1. Register each supplied attachment with neutral intake ID (`H-0001`, etc.), safe basename, original format, receipt date, supplied attribution and immutable source hash if bytes are available.
2. Perform a sensitive-content scan before committing: emails, usernames/account identifiers, personal profile details, API keys, private project/client names, license secrets, tokens, local machine paths. Request only essential redaction or keep sensitive content entirely outside GitHub.
3. Preserve the approved original unchanged in `recovery/intake/H-xxxx/`; never silently rewrite source text. Any sanitized derivative is a separate file whose transformations are documented.
4. Extract topics and cross-reference against canonical `contracts/maya_knowledge_index.json`, including existing IDs. When uncertain, create a pending-match record rather than merging.
5. Label independently: `artifact_kind` (code, docs, notes, config, test, reference); `source_status`; `verification_status`; `verification_environment`; `source_provenance`; `dependency_state`.
6. Detect exact duplicates using file hash and near duplicates using controlled textual diff. Record superseded/donor relationships while keeping versions.
7. For scripts, check syntax and local imports offline first; Maya-specific test plans are drafted separately. Do not assert Maya functionality merely from parser checks.
8. Promote to `scripts/` only on explicit review with documented Maya-version and test evidence.
9. Emit one concise intake report with counts, merge/keep decisions, blockers, and potential next tests.

## Review outcomes
- `NEW_CANDIDATE`: separate workstream, add new MAYA ID.
- `MATCH_EXISTING`: same tool, link as a new source/version.
- `RELATED_DONOR`: reusable technique, not the same tool.
- `DUPLICATE_EXACT`: identical content; add reference without copying again.
- `DUPLICATE_NEAR`: keep for manual diff/decision.
- `SENSITIVE_HOLD`: do not commit until approved sanitized source exists.
- `OUT_OF_SCOPE`: log without importing into Maya-specific library.

## Hard boundaries
- Never overwrite `recovery/originals/`.
- No raw conversational transcripts or machine-wide file listings without privacy review.
- Third-party licensed/commercial scripts: store metadata, installation steps and pointers only unless redistribution rights are established.
- Never claim tests or compatibility not directly demonstrated.
- The existing MAYA ID remains stable; deduplication never deletes provenance.
