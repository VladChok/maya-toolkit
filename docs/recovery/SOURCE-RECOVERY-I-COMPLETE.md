# SOURCE_RECOVERY_I — Complete local archive audit

Audit date: 2026-10-09  
Input: `maya-complete-20261009-163616.zip`  
Outcome: **FULL LOCAL COPY RECEIVED / CLASSIFICATION COMPLETE / REPO CODE IMPORT NOT STARTED**

## Integrity
- Collector report: 163 candidates, all 163 copied.
- ZIP entries: 165, consisting of 163 candidate files, 1 review CSV and 1 directory record.
- Contents: **54 .py, 41 .mel, 68 .png**.
- SHA256 cross-check: **163/163 matched** `review.csv`, with 0 mismatches.
- Total uncompressed ZIP payload: approx. 2.45 MB.
- `review.csv`: 81 with no advisory flag, 68 flagged `MANUAL_LICENSE_OR_PATH_REVIEW`, 14 flagged `POSSIBLE_SENSITIVE_CONTENT`.
- Filename-content hash duplicates exist among several empty `__init__.py` modules; do not deduplicate package markers by deletion.

## Python 3 static syntax
- **50 PASS / 4 FAIL**, across 54 Python files.
- Legacy print syntax: `scripts/colorizer.py`, `scripts/Match01.py`, `scripts/ml_utilities.py`.
- Unexpected indentation: `scripts/contextConnector/Qt.py`.
- Syntax checks do not import, evaluate or test the scripts in Maya.

## Recoverable first-party candidates (ownership and sensitive content require per-file review)
- `scripts/vlad_value_gradient_preview.py` — MAYA-006
- `scripts/clipping_checker.py` and `scripts/launch_clipping_checker.py` — MAYA-022
- `scripts/live_thickness_tool.py` — MAYA-021
- `scripts/vlad_modeling_pie.py` — MAYA-009
- `scripts/center_pivot_fast.py` — MAYA-019
- `scripts/maya_uv_padding_viewer.py`, `maya_uv_padding_fullscreen.py`, `maya_uv_padding_texture_checker.py` — MAYA-002
- `scripts/by_vlad_chok_measure_cylinder_tool.py` and `test_by_vlad_chok_measure_cylinder_tool.py` — **new candidate; provisional MAYA-023**.
- `scripts/select_missing_single_hard_edges.py`, `single_hard_edges.py`, `double_hard_edges.py` — additional hard-edge candidates or MAYA-004 related helpers, pending comparison.
- `scripts/vlad_project_checklist.py` — MAYA-010, compare against archived copy.

## Dependencies and third-party inventory (do not blindly publish)
- `scripts/GN_ImportExport/` includes launcher, `GN_Export.py`, `GN_Import.py`, cleanup modules, selection/name/print helpers, mesh-integrity functions and FBX parsing modules. This fills the previous package-dependency filename gap, but external project authorship/redistribution rights must be reviewed.
- `scripts/RizomBridge/` includes bridge source, script list and package metadata; permissions must be checked before GitHub transfer.
- Third-party source signatures found in Morgan Loomis, creatureRigs, controller creator, parent/constrain tools, freeze group, snap and other community scripts.
- `files/icons/` contains 68 PNGs, many likely bundled with third-party scripts. Preserve in local backup; separately review licenses and provenance before GitHub.
- `files/shelves/` contains 27 MEL shelf files (including stock/render/third-party shelves), so avoid mass-importing them as original personal code.

## Sensitive information review
- Current broad heuristics flagged 23 text sources for emails, local absolute paths, external links or potential secrets. Most email hits appear to be upstream authors' attribution/contact headers; this is not proof of credentials.
- Pay special attention to local machine paths in `clipping_checker.py`, `launch_clipping_checker.py`, `userSetup.py`, `vlad_modeling_pie.py`; and personal or third-party contact details in custom shelves and community MEL scripts.
- Original archives should not be uploaded to a remote Git host wholesale just because the destination is private.
- The user wishes to keep the entire collection: the local complete ZIP is the source-of-truth backup. GitHub should receive a rights/privacy-reviewed subset plus metadata for held components.

## Import gates
1. Classify per file: OWN / THIRD_PARTY / STOCK / UNKNOWN.
2. For OWN: keep original code in a review branch, explicitly redact any local paths or identifiers into **separate derivative files** when needed.
3. For THIRD_PARTY: retain full local original, store metadata and upstream/license link in the repository unless distribution is permitted.
4. Run static AST + module import checks on the reviewed source subset.
5. Only promote verified Maya tools into production `scripts/` after a repeatable Maya 2026.3 test.

**No .py/.mel/.png source from this ZIP was committed to GitHub in this audit.**
