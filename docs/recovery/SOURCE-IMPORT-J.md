# SOURCE_IMPORT_J — initial own-code staging

Status: **PARTIAL — review branch opened, initial source staged.**
Date: 2026-10-09

## Inputs
`maya-complete-20261009-163616.zip` contained 163 candidate files and passed 163/163 SHA-256 manifest checks per `SOURCE-RECOVERY-I-COMPLETE.md`.

## GitHub branch
`recovery/local-intake` is a separate review branch; `main` is unchanged by SOURCE_IMPORT_J.

### Code imported to GitHub
- `intake/own/scripts/center_pivot_fast.py` — historical source text, AST-readable; runtime not tested.

### Local review subset (not committed in GitHub)
Eight source files were selected based on filename/first-party characteristics and conservative pattern checks, passed Python AST, and bundled into a separate local review ZIP:
- `by_vlad_chok_measure_cylinder_tool.py`
- `center_pivot_fast.py`
- `live_thickness_tool.py`
- `select_missing_single_hard_edges.py`
- `single_hard_edges.py`
- `double_hard_edges.py`
- `test_by_vlad_chok_measure_cylinder_tool.py`
- `vlad_project_checklist.py`

The full local ZIP (163 files) is preserved as the user's source-of-truth collection, not put into GitHub.

## On hold for explicit sanitized derivative / attribution review
- `clipping_checker.py`, `launch_clipping_checker.py`, `vlad_value_gradient_preview.py`, `vlad_modeling_pie.py`, UV Padding scripts: local absolute path patterns.
- `GN_ImportExport`, `RizomBridge`, third-party scripts and 68 PNG icons: authorship and redistribution checks.
- Third-party shelves and internal Maya/system shelves: preserve local archive, avoid mass import.

## Quality gates
- An AST PASS demonstrates parser acceptance only.
- No Maya 2026.3 runtime/viewport tests were executed.
- Do not merge this review branch until further code sources are staged and reviewed.
- For any path normalization, preserve an unchanged original in local archive and commit derivative separately with a change log.

## Intended next operation
Transfer the eight-file local reviewed subset using authenticated local git (or individual connector writes), then submit branch review. No assertion that these eight files are currently all uploaded to GitHub.
