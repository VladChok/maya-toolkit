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
