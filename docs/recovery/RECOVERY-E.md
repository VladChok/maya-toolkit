# RECOVERY_E — local-file provenance and dependency leads

Date: 2026-10-08

## Evidence boundary
A historical diagnostic inventory lists filenames in an older Maya installation. This is **filename-only evidence**: these files have NOT been recovered, inspected, tested, or established to be current. Only basenames are stored here; absolute paths, usernames and other local identifiers were intentionally excluded.

## GN Import/Export package — expected filenames
- `GN_Import.py` — historical source already recovered in RECOVERY_D
- `GN_Export.py`
- `GN_ImportExport.mel`
- `GN_ImportExportCleanup.py`
- `GN_CheckMeshIntegrity.py`
- `GN_FixMeshIntegrity.py`
- `GN_GetSelection.py`
- `GN_Name.py`
- `GN_Print.py`
- `get_element.py`
- `parse_fbx.py`
- `data_types.py`
- `__init__.py`

A recovered `GN_Import.py` imports GN_source helpers. Their names are corroborated by the directory listing, but their file contents were **not** available in the archive searched.

## Gradient preview
- `vlad_value_gradient_preview.py` — filename observed; original code not available through current file search.
- This is a promising lead for MAYA-006, not proof of successful shader implementation or particular shader architecture.

## Maya UI and DCC utilities
- `shelf_VLAD_CHOK.mel` — candidate custom shelf export.
- `shelf_Custom.mel`, `uvShelf_Custom.mel` — other possible custom command locations, not inspected.
- `RizomUVBridge.py` — potential UV bridge source.
- `bridge.py`, `scriptlist.py` — ambiguous names; no Maya AI Bridge attribution without content evidence.

## Already recovered during RECOVERY_D
- `recovery/originals/GN_Import.py`
- `recovery/originals/GN_Import_clean.py`
- `recovery/originals/vlad_project_checklist.py`

## RECOVERY_E result
New executable code recovered in this pass: **0**.
New independently useful evidence: sanitized list of exact filenames for missing dependency/source targets.

## Next actions
1. Obtain GN_source package, GN_Export.py and GN_ImportExport.mel from original installation, if still available.
2. Obtain vlad_value_gradient_preview.py and custom shelf MEL, compare with architectural notes.
3. Audit recovered GN_Import variants and dependency graph before classifying installability.
4. Do not commit machine-path listings, profiles, credentials, or full unreviewed logs to this private repository.
