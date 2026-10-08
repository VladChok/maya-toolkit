# IMPORT_H — archive intake checkpoint (2026-10-08)

## Received
Two user-supplied ZIP files: `MAYA.zip`, `Maya(1).zip`.
Their SHA-256 and source-member references are registered in `contracts/import_h_manifest.json`. The ZIPs contain 78 entries in total, including directory entries and `desktop.ini`; 15 topic-specific L3 JSON cards, one long Maya programming knowledge Markdown file, one Clipping Checker knowledge JSON, three potentially duplicated larger technical knowledge JSONs, library standard documents, memory snapshots and project inventory metadata.

## Outcome
**PARTIAL IMPORT COMPLETED — safe curated metadata and method only.**
- 17 useful source records mapped in `contracts/import_h_manifest.json`.
- 7 new tool candidates added: MAYA-016–MAYA-022.
- 22 total candidate tools in the master registry after intake.
- Previously known material mapped to existing IDs: Maya UI/hotkeys, Smart Hard Edge, UV Quick Tools, Modeling Pie, UV checker interoperability, Maya configuration.
- A new reusable technical note created: `docs/maya-api/viewport_selection_patterns.md`.
- Three large JSON dossiers that appear also in `recovery/knowledge/` are **duplicate candidates**, not claimed byte-identical until source-hash comparison.
- No additional executable `.py`, `.mel` or `.ogsfx` was present in these ZIP contents.
- 0 current live Maya verification tests were conducted.

## New candidates
| ID | Name | Evidence |
|---|---|---|
| MAYA-016 | Custom UV Snapshot | historical L3 JSON card |
| MAYA-017 | One-click Maya Screenshots | historical L3 JSON card |
| MAYA-018 | Rig Ref Loader | historical L3 JSON card |
| MAYA-019 | Center Pivot | historical L3 JSON card |
| MAYA-020 | Final Uber Shader Tool | historical L3 JSON card |
| MAYA-021 | Live Thickness | historical L3 JSON card |
| MAYA-022 | Clipping Checker | historical technical knowledge JSON |

**Important distinction:** Final Uber Shader Tool is the historical material assignment tool; the separate VALUE + ID gradient viewport preview remains MAYA-006.

## Hold / privacy and provenance review
- Do not add original ZIPs, raw user profile files, memory dumps, unfiltered absolute file paths, or client/project identifiers to GitHub without line-by-line review.
- `rig-ref-loader`, `uv-quick-tools` and several other L3 cards include old local paths or project-specific strings. The summary manifest retains only neutral topic descriptions.
- The long `maya_tool_dev_knowledge.md` passed preliminary pattern checks for emails/Windows paths but is held for full source provenance review. Its reusable principles were curated in the method note.
- Prior library standard copies were **not** used to redefine Maya's runtime contracts; their relationship to the external library-standard project must be evaluated separately.
- The three large previously-known dossiers remain in the earlier archive and were not re-uploaded.
- Historic source fields such as `status: active` or `runtime_verified_by_author_report` are claims made by the source, not a new verification event.

## Acceptance / next
1. Resolve duplicate dossier hashes and check material differences.
2. If a full-document archive is desired, perform targeted redaction and store separate, transformed copies with a change log.
3. Recover original executable Maya scripts from the workstation when made accessible.
4. Update human-readable inventory for 22 candidates and prepare Maya 2026.3 smoke tests.
5. Mark `IMPORT_H` as partial intake; not production acceptance.

No original historical source files were modified.
