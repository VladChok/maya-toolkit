# ToolVault P1.4 · native read-only managed bridge

P1.3 remains the ZIP importer, editor and sole persistent writer. This bridge reads an **explicitly selected existing** P1.3 root and displays its actual registered actions in native PySide6 Qt Widgets. No browser, WebEngine, HTTP API, new archive manager, plugin, Shelf registration or Maya startup hook is added.

## Ordinary-Python offline preview

From the reviewed checkout root, using ordinary CPython with the already installed PySide6:

```powershell
python -B -m toolvault.bridge_p14.offline_preview
```

Choose an existing initialized library using **Choose library…**. No root is guessed or initialized. Alternatively supply `--library-root` with an absolute path. This launcher does not import Maya; its visible context says **OFFLINE**. Review/allow/run are disabled with `REAL_MAYA_HOLD`. It does not write library preferences, favorites, metadata or approval records.

The panel shows package title/category/favorite, selected registered PY/MEL entrypoints, source, dependency/compatibility declarations, source/sidecar/content hashes and the complete package manifest. Helpers not registered by P1.3 are not buttons. Favorites and filters are view controls only. Source and metadata render literally, never as executable code or rich text. Explicit Refresh reads a new snapshot; the P1.3 desktop owns updates, rollback, disable and uninstall.

`AVAILABLE` means a verified read-only projection, not compatibility or execution readiness. `EMPTY`, `LOCKED`, `UNAVAILABLE`, `STALE` and `CORRUPT` have no admitted stale actions. Pending staging returns recovery-required: open P1.3 to recover it; the bridge never moves or cleans stages. Disabled package actions remain visible as denied; removed packages disappear.

## Maya entrypoint — prepared, not authorized or run

Real Maya is **HOLD** until the separate CI/G4 boundary and owner permission are accepted. Once those gates are fulfilled, use Maya's existing Python/Qt, never install another PySide into Maya. The manual Script Editor pattern is:

```python
# PREPARED ONLY: reviewed checkout bootstrap, after isolated-Maya authorization.
import sys
sys.path.insert(0, r"ABSOLUTE_REVIEWED_CHECKOUT")
from toolvault.bridge_p14 import panel
panel.show()  # explicit native root chooser; no default library discovery
# Or panel.show(root=r"ABSOLUTE_EXISTING_INITIALIZED_FIXTURE_LIBRARY")
# panel.close() closes only the owned P1.4 window.
```

The bootstrap changes only that explicitly invoked interpreter's source path. Library projection/source inspection never changes `sys.path` or imports payload modules. `show()` checks the existing Qt GUI thread before importing Maya, reads numeric runtime version, parents to the actual main-window pointer and uses a unique ownership stamp. Ordinary import starts nothing. `create_panel(reader, runtime_kind='OFFLINE')` is the testable native-widget factory. No docking, workspaceControl or Shelf state is claimed as tested or installed. Future Shelf/hotkey/pie bindings may select a registered `action_id` via `select_action`; V1 `invoke(pkg-*)` is deliberately not a valid contract.

## Reused source and permission boundary

P1.3 pure path/read/JSON/manifest validators are reused without calling its writable constructor, recovery or public writer methods. The lock is opened `rb` and acquired nonblocking for reads. A snapshot verifies marker, complete objects and hashes, then revalidates state/generation before returning. Neither the managed root nor a V1 profile is initialized.

The exact original V1 `LocalLibrary` at `3351cfb7abebbfbcc6c212c0b1b471a4bb89afb2` is preserved in `vendor/local_library_v1.py` (SHA-256 `eea444221e046d6e4b93f6a088621ef5d47e78019e81de320071d448267a1d78`). A constructor-free facade reuses its inspection and review/approve/execute sequence with memory-only persistence. This is a distinct file ID mapped to an explicit bridge action; `pkg-*` is not passed off as a V1 digest ID.

The optional **offline-test-only** `OfflineReviewSession` accepts only the built-in recorder, never an arbitrary/Maya executor. It records supplied source text without importing, compiling, evaluating or invoking it. Receipts say `RECORDED_NOT_EXECUTED`, simulated, runtime `NOT_RUN`, production `DENY / NOT_GRANTED`. The panel does not expose this test flow. No environment flag or launcher switch enables production dispatch.

Bindings separately include library ID, package ID, version/content closure, registered relative entrypoint, source SHA, sidecar SHA, P1.3 trust revision, generation/state digest and V1 digest. Updates, rollback to old bytes, lifecycle/selection/sidecar/support changes and invalid snapshots revoke offline records. The narrow modeled invocation is a declared, dependency-free standalone literal top-level print fixture; function/procedure declarations alone are never reported as performed. Multi-file/imported/dependent/unknown/oversized actions remain HOLD. Compatibility declarations and supplied version are not actual Maya testing.

Read work runs on one owned daemon reader per panel with queued, epoch-checked GUI results. Closing stops timers and requests, retires only the owned reader, and ignores stale results. Slow OS reads may briefly drain read-only after close; there is no background executor, server or child process. Tests explicitly wait for fixture readers to finish. Read budgets are conservative and cooperative, not a hard OS-I/O cancellation guarantee.

## Validation and limits

Use ordinary Python, never Maya/mayapy, for the offline suites:

```powershell
python -I -B tools/qa/test_p14_bridge.py
python -I -B tools/qa/test_p14_independent.py
python -I -B tools/qa/test_p14_panel.py
python -I -B tools/qa/p14_fixtures.py --out ABSOLUTE_NEW_FIXTURE_DIRECTORY
python -I -B tools/qa/p14_native_e2e.py --fixtures ABSOLUTE_FIXTURE_DIRECTORY --out ABSOLUTE_QA_OUTPUT_DIRECTORY
```

Tests use fresh P1.3 libraries in temporary directories; no owner library or Maya profile. The E2E compares every library byte and file/directory mtime before/after native browsing/locking/reopen. Qt/fake-Maya lifecycle tests are offline simulations, not real Maya evidence. Bridge budgets limit snapshots to 4 MiB state, 128 objects, 1,024 payload files and 64 MiB manifest-declared payload; source preview/static analysis is capped. Complex source/metadata is held or rejected, preserving original P1.3/V1 files. Large libraries may be STALE with an explicit budget reason rather than partially trusted.

Close the offline window to roll back this preview. Return to unchanged P1.3/V1; there are no Maya profile or library changes to undo. See `docs/ui/p14` for exact test receipts, source reuse, independent review and the **prepared-only** isolated Maya gate packet. PR #26 CI/G4, actual Maya open/close/run, docking/Shelf, scene/profile receipts and production acceptance are separate and NOT_RUN here.
