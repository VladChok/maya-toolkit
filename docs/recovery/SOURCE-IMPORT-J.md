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


## SOURCE_IMPORT_J2 — review package (2026-10-09)

**State: LOCAL PACKAGE PREPARED; GitHub push of remaining seven files NOT YET EXECUTED.**

The pre-existing review branch contains `intake/own/scripts/center_pivot_fast.py`. A ready-to-import package was built locally with **eight historical files**, SHA256 manifest and `import_to_github.ps1`, targeting this exact branch. The importer verifies SHA256, requires a clean Git worktree, refuses overwriting different existing files, and only creates a commit when something changed.

Source paths:
- `scripts/by_vlad_chok_measure_cylinder_tool.py`
- `scripts/center_pivot_fast.py`
- `scripts/live_thickness_tool.py`
- `scripts/select_missing_single_hard_edges.py`
- `scripts/single_hard_edges.py`
- `scripts/double_hard_edges.py`
- `scripts/test_by_vlad_chok_measure_cylinder_tool.py`
- `scripts/vlad_project_checklist.py`

All eight package sources passed Python 3 syntax parsing and 8/8 package content hashes matched the embedded manifest. **No Maya runtime test performed.** Original content was not modified. This pass does not certify copyright ownership or redistribution rights.

The separate uploaded full 163-file Maya ZIP remains the archival source. Third-party scripts, icon packs and files with paths/credentials stay outside this GitHub import.

**Next step:** extract `maya-source-import-J2-ready.zip` locally and run `import_to_github.ps1` to push the seven still-missing source files into `recovery/local-intake`. Verify the PR diff before any merge.

## J2 verified completion — 2026-10-09

The previously pending local import **was executed and pushed** by the user.

- User-reported pushed commit: `a8c1b51` (`recovery J2: preserve original Maya tools`).
- GitHub read-back independently confirmed the existence of **all nine** files under `intake/own/scripts/`: eight historical originals including `center_pivot_fast_local_original.py`, plus the previously staged `center_pivot_fast.py`.
- Eight files were added in this commit; earlier `center_pivot_fast.py` was preserved unchanged.
- `center_pivot_fast.py` and `center_pivot_fast_local_original.py` differ and must be compared before any promotion.
- Git line-ending warnings are not push errors. Do not infer byte identity of working-tree files from Git normalization.
- The earlier section stating the seven files are pending is superseded by this completion record.
- No live Maya tests were conducted; the review branch must not be merged automatically.
