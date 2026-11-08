# ToolVault V1 candidate — current handoff

2026-11-08. Draft PR [#26](https://github.com/VladChok/maya-toolkit/pull/26), stacked on C.4 `f006e636958beb8e72950328ecdc611a2b7d3602`; it does not target main. Native EXP-01/W3.2 and existing Graphite/Registry are retained. PR #2 was inspected only as a source reference, not merged wholesale. Exact donor pins are in [the baseline matrix](V1-BASELINE-AND-GATES.md).

**V1 is not product-complete.** The owner separately authorized the stated isolated G4 scope. The remaining runtime hold is technical: a proved disposable startup/profile boundary, accepted canary/collector/supervisor packet and concrete independently accepted bounded run are unavailable in the checked evidence. Read-only Hyper-V inventory was refused by Windows permissions even outside the sandbox; available VM inventory is unknown. One existing owner Maya process was observed and left untouched. No Maya/mayapy, real shelf callback, user tool or production installation was run by this task.

## Implemented and reviewed

The new `core/local_library.py` supports bounded local Python/MEL discovery, sidecar metadata, source inspection, explicit review, separate permission, favorites and persistent isolated state. Source/sidecar changes invalidate review and permission. Syntax, declared Maya compatibility and available declared dependencies are checked without importing discovered tools; execution rechecks the selected digest and dispatches immutable text.

`maya_local/panel.py` supplies a compact resizable Graphite panel with search/categories, colored language icons, plain-text source/dependencies/status, review/allow/revoke, favorites, confirmed execution and readable output/errors. `panel.invoke(tool_id)` is the shared Shelf/Hotkey/Pie/possible VI entry point and retains permission checks and confirmation. Python/MEL execute only on the Qt GUI thread of the trusted Maya process. No HTTP code execution is introduced.

The existing Native browser catalog is optional. `LaunchResult.created/instance_id` and targeted close under the launcher lock ensure the panel closes only its acquired server, including browser failure. Stale ownership cannot cancel or close a replacement, and its quit hook is preserved. Actual Maya Job/quit/module integration still needs runtime evidence. The dormant `.mod` keyword was corrected to `MAYAVERSION`; it was not installed.

## Observed checks

All product/test/inventory files were frozen at tested SHA **`de1cff194ff6dd00eb16aea283237252a74f848e`**. The subsequent delivery changes are documentation only. The ordinary Windows strict gate recorded:

| Check | Result | Scope |
| --- | --- | --- |
| Required V6 suite | PASS 397/397, 0 skipped/failed/errors, 520.452 s | All 397 required IDs present, no additions; clean tree and unchanged start/end source hashes. |
| P12 JS | PASS 46/46, 0 skipped | Ordinary Node. |
| HTTP gate | PASS 24/24 | Read-only routes/aliases/denial/availability controls. |
| Fixture bytes/preview | PASS | Byte integrity and HTTP preview, not tool execution. |
| LocalLibrary subset | PASS 14/14, included in 397 | Synthetic tools and trusted test callbacks. |
| Panel subset | PASS 8/8, included in 397 | Real offscreen Qt with fake Maya. |
| Independent final panel/Native review | ACCEPT offline scope | Separate agent did not author those files; reviewed ownership code `78b6cda`, identical product bytes at de1; reran panel 8/8. |
| Actual Maya open/close/reopen, Python/MEL/error commands | BLOCKED | Authorization received; technical runtime envelope unproved. |
| Actual Maya scene/profile preservation, real shutdown, screenshots | NOT_RUN | Offline images are labeled Qt/fake Maya, not Maya screenshots. |

Local environment: Windows 10 build 19045 AMD64, ordinary CPython 3.13.15, PySide6 6.11.2, Playwright 1.62.0 and Node 24.19.0. It is not Maya's bundled Python/Qt. Hosted [Windows/Linux CI](https://github.com/VladChok/maya-toolkit/actions/runs/42476989814) tests the same code with the workflow's Playwright 1.56.0 pin; its live result is separate from this local record. The initial 375-test baseline and an intentionally interrupted final attempt are retained separately, not added to the 397 count.

## Real source inspection and next step

Read-only discovery found nine recovered Python originals: zero approved, all blocked by missing sidecars; `GN_Import.py` additionally has a syntax error. At the owner's request, actual user script paths were located: the versioned Maya 2026 scripts folder contains 89 Python and 20 MEL files, and the shared scripts folder contains 29 Python files. These include startup files, package modules and tests, not just standalone tools. No user file was edited, imported or automatically permitted. Detailed private path inventory and evidence are delivered locally to the owner, not copied into the repository.

The local delivery packet contains raw per-test JSON/logs, start/end hashes, fixture hashes, all donor/G4 pins, offline screenshots, a granted-scope draft G4 contract and precise missing environment prerequisites. Use [setup/rollback](V1-INSTALL-ROLLBACK.md) only after the runtime envelope is accepted. Trusted approved code has Maya's full authority; version declarations and static checks do not establish safety, and this V1 is not an arbitrary-code sandbox or package installer.

Remaining acceptance: identify/attest the isolated environment and supervisor/startup controls; execute the finite reviewed fixture campaign independently in real Maya 2026.3; observe result/error, UI lifecycle, settings, scene/profile receipts and child cleanup; capture actual Maya screenshots; then obtain FRIDAY product acceptance. Working-profile changes, production installation and main merge still require separate owner approval.
