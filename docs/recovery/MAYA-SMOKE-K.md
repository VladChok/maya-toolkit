# MAYA_SMOKE_K — first guarded Maya 2026.3 verification

Date: 2026-10-09  
Status: **HARNESS COMMITTED / MAYA RUN NOT YET OBSERVED**  
Branch: `recovery/local-intake`

## What was implemented
`tests/maya_smoke_k.py` is an opt-in diagnostics script for the **Maya Python Script Editor**, not a production plugin and not an automated Maya startup script.

The harness:
- Checks Python AST syntax of 10 staged J2/J3 script paths.
- Checks availability of `maya`, `PySide6`, `shiboken6`, `numpy`, `PIL` without importing them.
- Performs one actual Center Pivot operation on a uniquely named temporary cube, checks the world pivot against the cube position, removes the cube, and attempts to restore the prior selection.
- Does not open or save scene files, run scripts other than the selected Center Pivot module, create persistent hotkeys, install shelves, alter user preferences, or load external references.
- Writes JSON to the OS temporary folder as `maya_smoke_k_YYYYMMDD_HHMMSS.json`. Does not upload diagnostics.

## Windows / Maya launch
First update the local J3 clone from PowerShell:

```powershell
git -C "$env:USERPROFILE\Downloads\maya-source-import-J3-ready\maya-toolkit" pull --ff-only origin recovery/local-intake
```

Then paste into **Maya 2026.3 → Script Editor → Python**:

```python
import runpy, os
p = os.path.join(os.environ["USERPROFILE"], "Downloads", "maya-source-import-J3-ready",
                 "maya-toolkit", "tests", "maya_smoke_k.py")
runpy.run_path(p, run_name="__main__")
```

Upload just the JSON report for review. Before running, save important work or open a disposable blank scene; the harness creates a temporary cube and deletes it but cannot guarantee recovery from host exceptions/crashes.

## Interpretation
`PASS` on AST and dependency presence is preliminary only. Center Pivot `PASS` is a single scoped runtime check. Other plugins remain **UNVERIFIED IN MAYA**. Missing Pillow/NumPy or PySide6 must be reported, not automatically installed or altered.

## Follow-on K2 manual UI matrix
- Live Thickness: blank throwaway scene / select cube faces / UI `show()` / create, update, remove, apply separately; verify undo, history and cleanup.
- Gradient Preview: grayscale fixture texture / UI `show_ui()` / generation and viewport assigned Lambert / verify gradient colors; full ID-mask mode is **not present** in this historical MVP.
- UV Padding: textured UV cube / UI `show_ui()` / view overlay and close `close_ui()`; check restore of UV Editor interaction.
- Clipping Checker: user-chosen test geometry/head library; verify scoped import and cleanup.
- Modeling Pie: non-destructive menu preview only; **do not call the hotkey installer** in first smoke run.

## STOP criteria
Any crash, unexpected scene mutation, persistent hotkey change, undo stack anomaly, reference deletion, unclosed UI/selection callback, or uncontrolled file write => stop and record exact action and Maya console output.

No test has been run inside Maya by ChatGPT; user-provided report is needed to classify per-tool runtime status.


## K1 — User-executed Maya evidence (2026-10-09, 17:35 local)

Evidence type: user-pasted Maya Script Editor output from `maya_smoke_k.py`; JSON file itself not uploaded. Do not mark output as independently reviewed from JSON.

**17/17 printed checks PASS**:
- Dependency presence (5): PIL, PySide6, maya, numpy, shiboken6.
- Sources AST (10): Center Pivot local original + repo variant, Clipping Checker + launcher, Gradient Preview, Live Thickness, Modeling Pie, UV Padding fullscreen/texture checker/viewer.
- Runtime (1): `runtime_center_pivot_original` PASS — temp cube.
- Scene-path check (1): `scene_path_unchanged` PASS.

Report was written locally to `maya_smoke_k_20261009_173529.json` in Windows Temp. Output gives no evidence of runtime behavior for the other nine source modules or full functional QA. No automatic production promotion or merge into `main`.

**K1 verdict: PASS (bounded).** Proceed to **K2 controlled UI/runtime verification** in throwaway scenes; avoid installing Modeling Pie hotkeys or modifying production scenes.

## K2 / Gradient Preview UI first result — 2026-10-09

User confirmed that `vlad_value_gradient_preview.show_ui()` opened the UI in Maya without error. **Result: UI_OPEN PASS (user-observed)**. This does not establish successful VALUE texture loading, gradient generation, material assignment, viewport appearance, or scene-save behavior. Continue with a disposable scene and a non-production grayscale fixture. No runtime tests for those downstream operations have yet been reported.

## K2 / Gradient Preview historical functional verification

User reports that the Gradient Preview worked in previous hands-on testing and **its code has not been changed since those tests**. Current-session observation: `show_ui()` opened without error.

Evidence classification:
- UI open: **PASS / CURRENT USER OBSERVED**.
- Gradient/texture generation and overall tool functioning: **HISTORICALLY VERIFIED / USER REPORTED**.
- Current Maya 2026.3 full functional cycle including PNG output + material assignment + Viewport 2.0: **NOT RE-EXECUTED IN THIS SESSION**.
- Decision: **KEEP AS BASELINE**, do not refactor preemptively. Future additions (ID masks, RGB group gradients) must be implemented in separate feature branches, retaining this stable MVP.
- No automatic promotion to production based only on historical verification.

## K2 / UV Padding Viewer — UI_OPEN PASS

User reports `maya_uv_padding_viewer.show_ui()` successfully opens the UI inside Maya. Evidence: current user observation. **UI_OPEN PASS**; actual UV drawing, live overlays, docking behavior, padding measurement, teardown and scene stability are **NOT YET TESTED** in this session. Do not promote to functional PASS or production-ready based on UI opening alone.

## K2 / UV Padding — corrected functional scope

User clarification (2026-10-09):
- UV Padding Viewer window opens in Maya, but the interactive overlay in the native UV Editor was **not completed to a satisfactory level**. Classify as **EXPERIMENTAL / UI_OPEN PASS / FUNCTIONAL INCOMPLETE** rather than a stable padding viewer.
- The workflow shifted toward **generating a diagnostic texture** that depicts padding and highlights seam/join problem areas in red.
- Treat `maya_uv_padding_texture_checker.py` as the **preferred direction**, **not as current-session runtime PASS**; specific generated output still needs to be validated when prioritised.
- Native UV Editor overlay/replacement remains an optional independent research track. It is **deferred**, not a blocker for Maya Toolkit recovery.
- Do not refactor or promise complete UV Editor replacement as part of K2.
- Next priority: test the `live_thickness_tool.py` UI, followed by controlled geometry operations in a disposable Maya scene.

## K2 / Live Thickness — promising prototype, needs refinement

User tested the Live Thickness tool directly in Maya and reports that the **core thickness preview/display principle works**, but usability and functionality require further development.

Evidence classification:
- Thickness visualisation concept: **WORKING IN USER TEST**.
- Overall quality: **PROTOTYPE / NEEDS REFINEMENT**, not production-ready.
- Precise create/update/apply/remove outcomes, undo/history correctness, scene cleanup and regression suite: **NOT VERIFIED**.
- Decision: **PRESERVE CURRENT SOURCE AS REFERENCE; DEFER REFACTORING**. Avoid treating early working behavior as a full PASS.

## Deferred intake / purchased scripts

User has a separate folder containing purchased Maya scripts and plugins for future examination. That folder has not yet been supplied or inventoried. Scope it as a *separate vendor/third-party intake*, not automatically as first-party sources.

Purchased licenses commonly allow usage but do not automatically grant public or private GitHub redistribution. Inspect per-package license, author, attribution, dependencies, Python/Maya version and potential reusable patterns. Retain original packages as local backups and share only permissions-cleared code or derived documentation in repo.

Next: continue bounded runtime triage of remaining existing staged utilities; do not block progress on UV overlay or Live Thickness polish.
