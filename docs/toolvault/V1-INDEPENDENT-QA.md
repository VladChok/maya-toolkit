# ToolVault V1 — separate-agent code QA and offline boundary checks

Date: 2026-11-08. Reviewer: separate orchestration audit agent. Scope: Native/G4 source audit, independent inspection of the new core library, source review of authored fixtures, real Qt widget smoke with fake Maya boundaries, and regression corrections to the local panel. The reviewer also authored the panel corrections below; this report therefore does not replace an independent final panel review or FRIDAY product acceptance. **Actual Maya 2026.3 QA remains BLOCKED.**

## Reviewed material

- Native EXP-01 `8fcb80945453fe2e538dd86824454bd497d626ef`, D1.2 `a2dd10c2ec631950e213e8f42476abd62f12bf7b` and conditional A3 design review `847676b5b06dd180205bf8ee99cb0d17c66aa7f1`; exact source matrix is in `V1-BASELINE-AND-GATES.md`.
- Core implementation commit `a53a678` and final `toolvault/core/local_library.py` as tested, SHA-256 `eea444221e046d6e4b93f6a088621ef5d47e78019e81de320071d448267a1d78`.
- `toolvault/maya_local/panel.py` and `tests/test_toolvault_local_panel.py` in this change. The local executor is deliberately outside `maya_native`, whose historical read-only AST/no-execution boundary remains intact.
- Authored fixtures from `d8aa99c`: Python/MEL version query markers and a deliberate Python error. Static review found no scene, preference, file, subprocess or network writes in these three fixtures. The MEL query declares a variable in its evaluation scope. No fixture was executed in Maya; none is automatically approved.

## Findings and corrections

| Finding | Correction and validation |
| --- | --- |
| Marketing version string alone can miss update/patch compatibility | Runtime `about(majorVersion/minorVersion/patchVersion)` components are required, numeric validation fails closed. Documented flags checked against [Autodesk 2026 about](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Tech-Docs/CommandsPython/about.html). Mock test preserves 2026.3.0 and refuses unknown values; actual Maya query NOT_RUN. |
| Explicit state directory could overlap active Maya profile | Refuse containment/ancestor overlap with runtime userAppDir/userPrefDir and MAYA_APP_DIR before constructing the writable library. Preserve the original supplied path so core still rejects symlink/reparse components. Two regression tests cover refusal and original-path preservation. This is not OS containment. |
| Relative `__file__` could break scripts locating sibling assets | Core callback receives the absolute trusted source filename while execution uses freshly read, approved source text. Independent core tests PASS. |
| Reentrant execution could deadlock / selection could become stale | Core uses nonblocking execution lock and optional expected digest. Panel passes the selected digest. Core regression covers nested refusal and changed selection. |
| Undocumented Maya thread utility was not a defensible runtime dependency | Replaced it with documented [Qt QThread.currentThread](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QThread.html) compared with the existing QApplication object's thread. No GUI application fails closed. Both show() and execution refuse a worker thread before Maya queries or widgets; the real Qt test proves main/worker behavior without Maya. |
| Closing the local panel could leak a new server after browser failure, kill an externally replaced server, or retain hidden widgets | Native LaunchResult gains additive created=False and instance_id=None fields. A fresh verified acquisition returns created=True and its opaque per-spawn token even after browser failure; focus is not an acquisition. Panel targeted close uses that exact token; mismatch is NOT_OWNED without cancellation/state change, and the Shelf replacement's quit hook is retained. The comparison is under the launcher lock before targeted cancellation. Regressions cover fresh/preexisting browser failure, stale token/same-PID refusal, STARTING cancellation order and hook preservation. Cleanup failure refuses close; Escape also cleans up. WA_DeleteOnClose, singleton reset and deferred-deletion checks prevent hidden-widget accumulation. No real Maya lifecycle claim. |
| No visible permission revocation or stable binding identity | Added Revoke action and selectable Tool ID/source digest metadata. `invoke(tool_id)` accepts only 64 lowercase hex, selects an existing approved tool and retains confirmation. Success returns ExecutionResult; cancellation returns None. Boundary and real-widget tests PASS. |
| Five horizontal actions were unsuitable at compact width | Two-column grid verified with real Qt at width 440. User folder text uses PlainText, not QLabel HTML autodetection. |

## Executed evidence

Ordinary Windows CPython 3.13.15 at `C:/Users/vladek/AppData/Local/Programs/Python/Python313/python.exe`, PySide6 6.11.2; `-B` enabled. No Maya/mayapy binary, real Maya module, shelf callback, HTTP execution route or user script was invoked by these checks.

| Check | Status | Actual result / scope |
| --- | --- | --- |
| `python -B -m unittest discover -s tests -p test_toolvault_local_library.py -v` | PASS | 14 tests, zero failures/skips. Independent rerun after inspection. Includes hash invalidation, metadata/dependencies/version gates, immutable captured text, explicit trust, bounded output/error, persistence, reentrancy and path checks. Synthetic tools and trusted test callbacks only. |
| `python -B -m unittest discover -s tests -p test_toolvault_local_panel.py -v` | PASS | 8 tests, zero failures/skips. Seven stdlib boundary checks plus one real offscreen Qt lifecycle with fake Maya modules and fake catalog result objects. Missing Qt is a failure, not a skip. |
| `python -B -m unittest discover -s tests -p test_toolvault_maya_native_launcher.py -v` | PASS | 34 tests, zero failures/skips. Real ordinary-CPython owned children and Windows Job/listener controls, synthetic stores and fake browser/Maya boundary. Includes acquired-instance browser failure, stale instance protection and Shelf-hook retention; not a Maya/mayapy run. |
| Real offscreen Qt lifecycle | PASS | Discover/search, inspect, manual review/allow, favorite, invoke success/cancel/refusal/missing ID, revoke, close/reopen persisted settings, 440px resize, owned cleanup failure/escape and preexisting-catalog preservation. No real Maya APIs or child process. |
| Offline screenshot render and visual inspection | PASS | Local work screenshots at 900x670 and 440x560. Both display OFFLINE/fake Maya and Maya runtime NOT_RUN text. Windows fonts loaded by the scratch renderer after the initial offscreen font-less capture; latest images are readable. These are not screenshots of Maya. |
| `git diff --check` | PASS | No whitespace errors at audit time. |
| Current full repository/CI inventory | NOT_RUN by this reviewer | Integration validation agent owns the full run and strict manifest gate; its independent ledger is authoritative. This row is not a failure or a claim of full-suite PASS. |
| Real recovered user tools executed | NOT_RUN | Discovery is not approval; no synthetic result establishes real tool usability. |
| Maya open/close/reopen, Python/MEL markers and expected runtime error | BLOCKED | Separate runtime authorization and containment prerequisites remain unsatisfied. |
| Maya scene/profile preservation and owned real child cleanup | NOT_RUN | No Maya session started. Fake Qt/child tests do not prove these properties. |
| Actual Maya interface screenshots | NOT_RUN | No actual Maya interface was opened. |

Core inspection confirms the intended personal same-account boundary: discovery never imports candidates; review and execution permission separately bind exact source/sidecar bytes; compatibility/dependency checks repeat at execution; source text is captured before dispatch; no subprocess or network execution is added. Static syntax and declared dependencies do not prove safety. An approved script runs with Maya's full authority and can change the scene/profile or start arbitrary work; no sandbox or timeout guarantee is claimed.

Remaining acceptance work is the separately authorized real Maya campaign, independent final product review and FRIDAY acceptance. Startup suppression, OS containment, real module/shelf loading, actual Qt/Maya parent integration, MEL output routing, scene/profile preservation and real shutdown behavior remain unproved. See the baseline gate document before any runtime start. V1 must not be labelled complete on the basis of this offline report.
