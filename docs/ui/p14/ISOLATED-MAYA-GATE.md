# P1.4 isolated Maya packet · PREPARED ONLY

**REAL_MAYA_HOLD. No Maya/mayapy, installed tool, Shelf callback or working scene/profile was invoked for P1.4.** The owner's GO authorizes assembly and offline tests; it is not a new real-Maya execution grant. Historical V1 authorization does not waive the current issue's CI/G4 conditions.

## Preconditions before any real Maya invocation

1. Record the final P1.4 candidate SHA and offline receipts, P1.3 `5a002ff1e2b0db38f4ae9b08ba0f412045de56eb`, V1 `3351cfb7abebbfbcc6c212c0b1b471a4bb89afb2` and the immutable V1 vendor SHA-256. Independently approve this exact candidate.
2. Close the separately tracked PR #26 hosted CI failures. [Recorded run 42476989814](https://github.com/VladChok/maya-toolkit/actions/runs/42476989814) remains failed in the read-only gate audit; Linux libEGL dependency and Windows path-alias assertion are reported blockers. P1.4 does not fix or reinterpret them.
3. Obtain an accepted disposable Maya startup/profile boundary, owned-process supervisor and independent before/after collector, following the existing V1 [G4 runbook](https://github.com/VladChok/maya-toolkit/blob/3351cfb7abebbfbcc6c212c0b1b471a4bb89afb2/tools/maya_native/G4-RUNBOOK.md). A new MAYA_APP_DIR alone is not containment proof. Prove startup suppression and plugin/userSetup/module/Shelf isolation before launch. No working session reuse, automatic account/VM/ACL/license changes or unreviewed runner.
4. Independently pin the actual Maya 2026.3 executable/build, startup environment, approved fixture ZIP/library hashes, empty isolated evidence/profile roots and collectors. Prior binary/PID observations are historical, not fresh launch receipts.
5. Obtain **separate explicit owner authorization** for the concrete read-only P1.4B invocation packet. Keep P1.4C execution out of that grant unless separately specified. Do not prompt for launch approval while the technical prerequisites are still unresolved.

## Benign library preparation, outside Maya

Use `tools/qa/p14_fixtures.py` with ordinary CPython to create fresh synthetic ZIPs. Through existing P1.3, explicitly install `readonly-print.zip` / `readonly-mel.zip` into a newly initialized isolated managed root, selecting only their declared entrypoints. Do not use the owner's current library or copy anything into Maya scripts/modules. Record package IDs, current versions, entrypoint/source/sidecar/full-manifest hashes and DENY/NOT_GRANTED. The unsupported function-only and multi-file fixtures are negative controls; they are never executed.

This preparation was exercised in temporary roots by the offline native E2E. A future runtime root must be separately pinned; no current production library was located, copied or opened by this task.

## P1.4B read-only Maya acceptance matrix

| Step | Required fresh evidence |
| --- | --- |
| Before launch | Accepted containment/supervision packet, fresh profile/scene/library manifests and canaries; exact owned process identities and startup flags. |
| Open panel | Invoke the reviewed `panel.show()` manually on Maya's GUI thread; choose only the pinned isolated library. Actual native screenshot, runtime version and log. No persistent Shelf/userSetup/module installation. |
| Verify projection | Same P1.3 package/version/action/source/full-closure hashes, selected registered entrypoints only; no helpers as tools. Literal source/dependency inspection; all review/allow/run controls disabled with REAL_MAYA_HOLD. |
| Negative states | Owned fixture writer lock, missing/corrupt fixture copy or stale selection fail closed without scene operations, UI lockup or implicit recovery. Never tamper with a working library to produce a negative case. |
| Lifecycle | Close/reopen the owned panel; delayed old-reader results cannot alter a new instance. No other Maya window, listener or process is closed. No browser/server or source payload is started. |
| Before/after and shutdown | Independent library/profile manifests unchanged; scene/node/selection state unchanged; owned reader threads drained. Supervised shutdown of only the isolated Maya process and verified child cleanup. Capture failures as FAIL/HOLD, never substitute fake-Qt images. |

## P1.4C later execution

Current production dispatch is deliberately absent/disabled: closing gates does not toggle it on. A later narrowly reviewed adapter must connect the already-existing V1 GUI-thread dispatcher to the complete package/action binding, preserve separate manual review and allow, and accept only immutable freshly checked source. It must not introduce a new engine or arbitrary command/path API. Obtain a separate exact execution grant after this wiring and containment are accepted.

Then, and only then, the isolated print fixture can demonstrate result/output/error capture, accurate top-level invocation, a second unapproved action being denied, revocation on update/rollback/support/sidecar/disable/uninstall, and unchanged scene/profile. Function-only declarations must not be called or reported as performed automatically. Production rollout, public installer and main merge remain unauthorized.

Present status: **P1.4_OFFLINE_BRIDGE_READY_FOR_REVIEW / REAL_MAYA_HOLD**. The packet is complete enough for the next gate review; it is not an executable authorization token or actual runtime PASS.
