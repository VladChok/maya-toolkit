# RECOVERY_G — Final audit and closure of initial archive

Date: 2026-10-08
Baseline audited: `main` at `45334e24258e741de6ae62ec422d8c0654e04072`
Scope: **initial archival sweep A–F**, not an assertion that all past chats, local Maya tools, external plugins or local file systems were exhaustively searched.

## Executive verdict

**ARCHIVE BASELINE ACCEPTED — RUNTIME VERIFICATION NOT PROVEN.**

The GitHub repository is private. All nine Python archive paths, three knowledge dossiers, seven prior recovery/inventory documents, two existing contracts and one V-Ray workflow note exist in the audited tree. The metadata index contained 15 unique candidate IDs.

- Candidates: **15** (4 with recovered source, 11 without recovered executable source).
- Source files: **9** distinct historical Python variants representing 4 candidates.
- Knowledge dossiers: **3** (MAYA-002, MAYA-003, MAYA-004), not deployable executables.
- Historical syntax audit: **8 AST PASS / 1 AST FAIL**; see `contracts/recovery_f_audit.json`.
- Live Maya runtime verification performed in this recovery program: **0**.
- Promoted to production `scripts/`: **0**.

## Reconciliation: statuses and source scope

| ID | Candidate | Evidence | Action |
|---|---|---|---|
| MAYA-001 | UV Shell Picker | v19, v21, v23, v27 source | retain all as variant lineage; choose release only after runtime tests |
| MAYA-002 | UV Padding Visualizer | knowledge JSON only | locate executable module and test assets |
| MAYA-003 | UV Quick Tools | knowledge JSON only | locate executable module and test assets |
| MAYA-004 | Smart Hard Edge | knowledge JSON only | locate executable module, mock tests and Maya proof |
| MAYA-005 | GN Import/Export | GN_Import.py and GN_Import_clean.py | old source syntax error; dependencies and exporter absent |
| MAYA-006 | Viewport Gradient Preview | filename lead | recover vlad_value_gradient_preview.py |
| MAYA-007 | V-Ray HDRI Tools | workflow note | do not equate recipe with script |
| MAYA-008 | Maya AI Bridge | discussion-only lead | original implementation unconfirmed |
| MAYA-009 | Modeling Pie Menu | shelf filename lead | recover MEL and source context |
| MAYA-010 | Project Checklist | Python source | runtime test save/load and Qt lifecycle |
| MAYA-011 | Substance Shader Generator | idea/history | boundary review: Substance/Designer vs Maya |
| MAYA-012 | V-Ray Hair Cards | idea/history | locate implementation, material/shader nodes |
| MAYA-013 | Maya Configuration | idea/history | find settings/prefs and redact machine paths |
| MAYA-014 | ID Map Picker + UV Shell Picker | two Python source variants | compare behavior including padding |
| MAYA-015 | RizomUV Bridge | filename lead | locate original Python source |

The 11 candidates without recovered executable source are not all equally empty: three have substantive knowledge JSON and MAYA-007 has a documented workflow.

## Evidence defects discovered in prior notes

1. The original inventory document listed 13 candidates. The structured index now has 15. The inventory must be regenerated or redirected to the index.
2. Old `evidence_note` in the index stated original hashes were not compared; RECOVERY_F subsequently established content equivalence **after specific newline normalization** for 9/9 source texts. Original raw bytes are **not** byte-identical to the GitHub files.
3. Three knowledge JSONs must remain distinct from `source_recovered` executable code.
4. Only *one* source file (`GN_Import.py`) has a documented Python AST failure; the existence of a clean-named variant proves only syntactic readability, not Maya execution.
5. Relative imports in GN Import require a missing package tree; an import attempt from an arbitrary loose script location would be invalid.
6. The document repository contains no releaseable `scripts/` directory or completed Maya smoke-test evidence. This is intentional; do not create empty/pseudo-release placeholders.

## Blockers ordered by priority

### P0 — Runtime readiness
- Maya 2026.3 machine-side tests not executed.
- GN Import package missing `GN_source` dependencies, `GN_scripts/GN_Export.py`, launch/installer context.
- Old `GN_Import.py` has a syntax error at line 300. Preserve historical copy unchanged.

### P1 — Recoverable local artifacts
- `vlad_value_gradient_preview.py`
- `shelf_VLAD_CHOK.mel` and custom shelf scripts
- `RizomUVBridge.py`
- `GN_Export.py`, `GN_ImportExport.mel`, `GN_GetSelection.py`, `GN_Name.py`, `GN_Print.py`, `get_element.py`, `parse_fbx.py`, `data_types.py`, `GN_CheckMeshIntegrity.py`, `GN_FixMeshIntegrity.py`
- UV Quick Tools, Smart Hard Edge, UV Padding Visualizer original Python and their tests.

### P2 — Historical interpretation
- Compare v19/v21/v23/v27 behavior, not only line similarity.
- Confirm renderer/viewport support for the shader design and avoid conflating it with Substance Painter/Designer tooling.
- Map any Maya AI Bridge to the separate reusable `dcc-control-layer`, without blindly copying shared core code.

## Closure decisions

- **Close RECOVERY_G as an archive inventory/audit checkpoint**, not a final certification of all Maya tools.
- Keep originals immutable in `recovery/originals/`.
- Reference the canonical 15-item registry in `contracts/maya_knowledge_index.json`.
- Future user-supplied Markdown belongs in an *IMPORT_H* intake stage with source-preserving import, deduplication review, trust classification and dependency linking. Never silently overwrite archival sources.
- Version selection, repairs and release packaging are distinct follow-up stages requiring Maya runtime proofs.

## Reference documents
- `docs/recovery/RECOVERY-A.md` through `RECOVERY-F.md`
- `contracts/recovery_f_audit.json`
- `docs/recovery/IMPORT-H.md`
