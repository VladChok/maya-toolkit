# RECOVERY_F — static audit and variant review
Date: 2026-10-08

## Scope and methods
Reviewed all nine source-text artifacts in `recovery/originals/`. Historical raw attachments were materialized separately. Python `ast.parse` ran on the raw source files; **no Maya process was started**. Pairwise line-level comparisons used `difflib.SequenceMatcher(autojunk=False)`. Original raw bytes were compared against GitHub blob SHA using Git blob hashing, allowing only explicitly tested newline normalization.

## Syntax / provenance results

| File | Historical source SHA-256 (first 16) | Raw source Python AST | GitHub copy equivalence |
|---|---|---|---|
| `GN_Import.py` | `1eed8caf11b85d01` | **FAIL**, line 300: missing indentation after `try` at line 299 | CRLF→LF |
| `GN_Import_clean.py` | `af7818d3f31f3487` | PASS | terminal-newline difference |
| `id_map_picker_with_uv_shell_picker.py` | `c078adc1dde19a83` | PASS | terminal-newline difference |
| `id_map_picker_with_uv_shell_picker_padding.py` | `e07269a27f784343` | PASS | terminal-newline difference |
| `uv_shell_picker_v19_overlay_fill.py` | `055378b6c61edc79` | PASS | terminal-newline difference |
| `uv_shell_picker_v21_stable_overlay.py` | `518ce4078ba9f805` | PASS | terminal-newline difference |
| `uv_shell_picker_v23_good_lines.py` | `95f861a33ef792a2` | PASS | terminal-newline difference |
| `uv_shell_picker_v27_lines_truth_no_pulse.py` | `5c7ebe2c92e2aa6c` | PASS | terminal-newline difference |
| `vlad_project_checklist.py` | `05e1c0fea34d74fc` | PASS | terminal-newline difference |

**Provenance finding:** Each GitHub content-blob SHA matches its historical attachment after a newline-only normalization stated above. **None is byte-identical** to the raw attachment. This establishes text-level preservation but does not imply feature behavior, runtime functionality or complete dependency availability.

## Version comparison (line sequence similarity)
| Comparison | Similarity ratio | Added/replaced lines | Removed/replaced lines | Decision |
|---|---:|---:|---:|---|
| UV v19 → v21 | 0.959 | 68 | 32 | retain both |
| UV v21 → v23 | 0.863 | 35 | 268 | retain both |
| UV v23 → v27 | 0.964 | 66 | 8 | retain both |
| ID Picker → ID Picker + padding | 0.947 | 154 | 23 | retain both |
| GN Import → GN Import clean | 0.725 | 215 | 138 | retain both |

The ratios are **text similarity**, not feature equivalence. No pair in this set was identical. Do not select a 'final' version solely from filename or similarity score.

## Critical findings
1. **BLOCKER: GN_Import.py contains a pre-existing syntax error** in the raw historical attachment at line 300; preserve original and make any repair on a separate branch/file.
2. GN Import variants import `..GN_source.GN_GetSelection`, `GN_Print`, `GN_Name`, `GN_source.fbx_utils.get_element`, and `..GN_scripts.GN_Export`. Source package completeness remains unverified.
3. `GN_Import_clean.py` passes a parser check, **not** a Maya install/integration test.
4. UV Picker imports Maya legacy `maya.OpenMaya`; Picker variants have overlapping behavior, but version-level live tests are missing.
5. ID Picker and UV Picker require a real Maya scene and UI test before release.
6. Project Checklist passes a parser check, but scene network-node persistence, save/reopen, and UI destruction/reopen remain untested in this audit.
7. The `RECOVERY_C` knowledge JSONs are documentation, not recovered executable code.

## Current status
- 9 recovered .py files: **8 AST PASS**, **1 AST FAIL**.
- 9/9 code texts matched GitHub after documented newline normalization.
- 0 new Maya runtime validations.
- 0 files promoted from `recovery/originals/` to `scripts/`.
- No originals modified.

## Next verification gates
- `F1`: restore missing dependency package (GN_source, GN_scripts).
- `F2`: record a separate patched GN Import candidate without altering archive.
- `F3`: run controlled Maya 2026.3 smoke tests (viewport selection, ID preview, scene persistence, undo).
- `F4`: reconcile all remaining candidates and missing attachment sources.
- `F5`: only then select promotion candidates and verify production readiness.

See `contracts/recovery_f_audit.json` for machine-readable audit results.
