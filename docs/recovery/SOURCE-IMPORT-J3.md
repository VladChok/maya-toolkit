# SOURCE_IMPORT_J3 — portable source preparation

Date: 2026-10-09  
Status: **LOCAL PACKAGE READY / GITHUB PUSH PENDING**  
Baseline: J2 files already confirmed on `recovery/local-intake`.

## Scope
Prepared seven Python scripts from the full local 163-file Maya ZIP, preserving the original archive unchanged.

| Tool | Portable derivative | Edits | Python AST |
|---|---|---|---|
| VALUE Gradient Preview (MAYA-006) | `vlad_value_gradient_preview.py` | 3 local-path/example replacements | PASS |
| Clipping Checker (MAYA-022) | `clipping_checker.py` | 3 path/default/debug replacements | PASS |
| Clipping Launcher | `launch_clipping_checker.py` | 1 fallback path replacement | PASS |
| Modeling Pie (MAYA-009) | `vlad_modeling_pie.py` | 1 icon directory replacement | PASS |
| UV Padding (MAYA-002) | `maya_uv_padding_fullscreen.py` | None | PASS |
| UV Padding (MAYA-002) | `maya_uv_padding_texture_checker.py` | None | PASS |
| UV Padding (MAYA-002) | `maya_uv_padding_viewer.py` | None | PASS |

The prepared derivative sources are in a local package named `maya-source-import-J3-ready.zip`, with SHA-256 values and transformation descriptions in `manifest.json`. Package includes a PowerShell Git importer that targets only `recovery/local-intake`, checks hashes, refuses conflicting overwrites, and does not touch `main`.

**Important:** These files have **not been pushed to GitHub** as part of this note. Do not set `source_recovered` on the basis of a local package alone.

## Critical functional finding
`vlad_value_gradient_preview.py` is a stage-1 tool:
`grayscale VALUE → 3/4-point gradient → generated PNG → Lambert → Maya Viewport 2.0`.
**No ID mask or three independent RGB gradient groups** are implemented in this source. Do not label this a finished combined VALUE/ID shader.

## Remaining blockers
- No live Maya smoke tests; AST passes are parser-only evidence.
- Clipping Checker folder path must be configured (environment variable `MAYA_CLIPPING_HEADS_FOLDER` or UI folder choice).
- Modeling Pie icon assets are not distributed in this package pending rights and path review.
- GN Import/Export package contains FBX helper code with Assimp/Blender authorship/licensing notices; provenance/license compatibility must be resolved before repo import.
- The seven portable files are derived copies. Full original text remains in the local user ZIP; do not overwrite recovery/originals.

## Next
1. Run local `import_j3.ps1` from extracted package.
2. Verify all seven new files by reading GitHub branch and record commit SHA.
3. Review and resolve missing icon/dependency paths.
4. Run actual Maya 2026.3 per-tool tests before any promotion/merge.

## J3 GitHub verification — CLOSED (2026-10-09)

- User confirmed `git push` of `980bbd9`.
- Independent GitHub compare `3255d99...980bbd9` confirms one commit containing **seven added source files** in `intake/own/portable/`:
  - `clipping_checker.py`
  - `launch_clipping_checker.py`
  - `maya_uv_padding_fullscreen.py`
  - `maya_uv_padding_texture_checker.py`
  - `maya_uv_padding_viewer.py`
  - `vlad_modeling_pie.py`
  - `vlad_value_gradient_preview.py`
- The earlier heading `GITHUB PUSH PENDING` is superseded: **J3 SOURCE IMPORT COMPLETE**.
- In combination with the nine J2 script files, the review branch now contains **16 imported Python source files**.
- Import != verified runtime. Maya tests, dependencies, asset/icon paths, and upstream code rights still need separate verification.
- Original source ZIP remains preserved locally and no files were copied into production `scripts/`.
