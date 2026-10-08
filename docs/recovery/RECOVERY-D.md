# RECOVERY_D — GN Import + Maya Checklist checkpoint

Date: 2026-10-08

## Source-text recoveries

| Tool | Path | State |
|---|---|---|
| GN Import historical source | `recovery/originals/GN_Import.py` | SOURCE_RECOVERED; dependencies missing |
| GN Import cleaned historical variant | `recovery/originals/GN_Import_clean.py` | SOURCE_RECOVERED; dependencies missing |
| Project Checklist | `recovery/originals/vlad_project_checklist.py` | SOURCE_RECOVERED; Maya execution not checked |

All three were recovered as historical text via available files. Their byte identity with original attachments is **not verified**.

## GN Import dependency blockers

The imported source references sibling package modules:
- `..GN_source.GN_GetSelection`
- `..GN_source.GN_Print`
- `..GN_source.GN_Name`
- `..GN_source.fbx_utils.get_element`

Do not claim the importer is standalone, installable, or production-ready. More historical variants were detected (`GN_Import(1).py`, `GN_Import(2).py`) but are not imported or compared at this checkpoint. Search for the companion package, export module, plugin bootstrap, and original test records.

## Project Checklist

A Maya 2026 Qt checklist whose data is serialized as JSON on a scene `network` node. Supports PySide6 with PySide2 fallback in code. Its default prompts cover 512 texture padding, head clearance and rig/cape compatibility. Behavior described by source, not reverified by Maya execution here.

## Not yet recovered from targeted search
- The original Python/OGSFX code for a VALUE + ID-mask gradient preview shader.
- V-Ray light/dome automation source, despite historical procedure notes.
- Maya AI Bridge source.
- Original source modules for UV Quick Tools, Smart Hard Edge, UV Padding Visualizer (see RECOVERY_C).

## Verification / next
1. Recover GN source dependency package and compare importer variants.
2. Capture known working Maya 2026.3 test evidence for GN Import and Checklist.
3. Distinguish handwritten workflow recipes (V-Ray HDRI rotation) from script artifacts.
4. Continue recovery of viewport gradient shader designs and experiments.
5. Only move vetted implementations into `scripts/` after review.

## Privacy
No broad raw chat exports. Files were screened for typical machine paths, credentials, and email patterns before upload; future imports need their own review.
