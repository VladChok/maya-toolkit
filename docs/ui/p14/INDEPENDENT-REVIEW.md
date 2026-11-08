# Independent P1.4 review

**Decision: P1.4_OFFLINE_BRIDGE_READY_FOR_REVIEW / REAL_MAYA_HOLD. No open blocking finding in the bounded offline read-only slice.** This is not actual Maya, execution, installation or release acceptance.

The reviewer did not author the bridge, panel or runtime model. The reviewer read [issue #33](https://github.com/VladChok/maya-toolkit/issues/33), the pinned reuse/gate contract, final launcher and prepared Maya packet; independently authored and ran `tools/qa/test_p14_independent.py`; audited source and inspected genuine ordinary-CPython Qt screenshots. Native Qt E2E and combined unit results below were run by the orchestrator and reviewed here, not independently rerun by the reviewer.

## Evidence and scope

| Check | Result |
| --- | --- |
| Independent synthetic projection/binding tests | PASS: 21/21, 12 passing subtests, 9.941 s |
| Independent run source hashes before/after | Identical; no Maya or Qt module imported |
| Root-run actual native Qt E2E reviewed | PASS: 25 checks, source hashes stable, four synthetic packages / five registered actions |
| Root-run core/native units reviewed | PASS: 18/18; Qt and fake-Maya lifecycle scope explicitly separated |
| Read-only library content and file/directory mtime comparisons | Unchanged in independent cases and root native E2E |
| Original P1.3, P1.2 and P1.1 contract paths against baseline `5a002ff` | Unchanged |
| Actual Maya, owner library, payload import/execution, scene/profile/Shelf/plugin operations | NOT_RUN |

Independent cases cover existing writer-lock refusal, unavailable roots without creation, owned pending staging without recovery/quarantine, source/sidecar/support/extra-object corruption, exact V1 vendor identity, separate action/package/V1 identities, full closure and sidecar binding, generation/trust revision including rollback to the same hash, update/disable/remove, unsupported functions/imports/nested calls, wrong supplied Maya version and wrong thread, explicit separate review/allow/record confirmations, arbitrary-executor refusal, memory-only records, parser token budgets and bounded 5,000-level malformed JSON. The recorder captures text only; no fixture source is imported or evaluated.

Library comparisons include exact bytes and file/directory mtimes, excluding access times that readers may change. Fixture preparation deliberately uses the existing P1.3 writer before read-only baselines. No owner's existing library was opened. Local receipts are `outputs/p14/reviewer/independent-core-qa.json`, `review-receipt.json`, `outputs/p14/native-e2e-final/native-e2e.json` and `outputs/p14/final-units/unittest.json`.

The final native overview/source images are readable and visibly say OFFLINE, Maya not queried, execution DENY and REAL_MAYA_HOLD. Registered helpers are not exposed as action buttons. These are actual Qt Widgets captures under ordinary Python, not screenshots of Maya. No docking or actual Maya parenting is claimed from them.

## Findings resolved by the authors

- **P2 — status accuracy:** a nonexistent root initially returned CORRUPT. It now returns UNAVAILABLE without creating anything.
- **P2 — legacy parser boundary:** a 14 KiB source with about 14,000 tokens reached V1's unbudgeted AST branch and raised raw `RecursionError`. P1.4 now preflights analysis and uses metadata-only HOLD for unsupported/over-budget code. The original V1 file remains byte-exact.
- **P2 — malformed JSON:** bounded deeply nested sidecar/state JSON escaped as raw recursion errors, including a repeated metadata fallback. P1.4 boundaries now normalize resource failures to controlled denied/corrupt results without modifying V1 or P1.3. The initial 1,500-depth probe was insufficient on CPython 3.13; the final regression uses 5,000-depth / approximately 10 KiB inputs.
- **P2 — UI handoff/threading:** the first completion-signal design could strand pending reads while the emitting thread was still alive; public refresh also lacked a GUI-thread guard. The author replaced it with an owned GUI timer/queue handoff and added the guard. Root native/unit evidence covers coalesced root changes, stale binding rejection, close/reopen, deferred old-instance cleanup and foreign ownership refusal.

## Boundaries retained

`ReadOnlyLibrary` opens the existing lock read-only, takes a nonblocking shared lock and composes only P1.3 read validators. It does not construct `ManagedLibrary`, recover stages, save favorites/metadata, initialize roots or create V1 profiles. Complete immutable object/file sets are verified and state/generation is revalidated. Pending staging requires the P1.3 writer; it is never silently repaired by the bridge.

Binding fields separately retain library, package, content version, registered relative entrypoint, exact source, full payload closure, sidecar, trust revision, generation/state digest and V1 identity/digest. Old offline approval cannot survive changed support bytes, state or lifecycle. `pkg-*` IDs are not substituted for V1 digest IDs.

The native panel has no HTTP server, WebChannel, WebEngine, writable library API or execution callback. Review/allow/run stay disabled. Background readers touch no Qt; queued results require current ownership/epoch/binding. Closing affects only the owned timer/widget/reader. Slow I/O may drain read-only after close; budgets are cooperative rather than a hard OS-I/O cancellation guarantee.

The separate `OfflineReviewSession` accepts only the built-in recorder and keeps review/allow records in memory. Its receipts remain simulated, runtime NOT_RUN and production DENY/NOT_GRANTED. It is not instantiated by the production panel. No runtime flag turns it into a Maya executor. The original V1 source is pinned to `3351cfb7abebbfbcc6c212c0b1b471a4bb89afb2`, SHA-256 `eea444221e046d6e4b93f6a088621ef5d47e78019e81de320071d448267a1d78`; existing P1.3 licensing remains intact.

## Remaining gate

The real owner-library/Maya scenario remains unproved. PR #26 CI/G4 containment and the concrete owner authorization packet are separate prerequisites; no new Maya launch was authorized or performed here. Actual open/close, GUI-thread dispatch, benign execution/output/error, scene/profile receipts and process cleanup in Maya remain HOLD / NOT_RUN. The prepared packet correctly states that later execution wiring and its independent review are still required; passing offline tests does not enable it. No full screen-reader audit, registry audit or production deployment was performed.

## Exact reviewed identities

Reviewed implementation HEAD: `aef0547d9da9effb3c239f35b00631e7dc263c04` (core `981b4f7`, native panel `5b6a15d`, baseline `5a002ff`). The SHA-256 values below cover exact working-tree bytes. The receipt separately records canonical Git bytes, so CRLF normalization is not mislabeled as a source change. The review-authored harness is added after the reviewed implementation HEAD.

| File | Exact working bytes SHA-256 |
| --- | --- |
| `toolvault/bridge_p14/README.md` | `e878a3eda045af654b7830b78b760f438361ffea9c3c7434168e9d86b2ca7c23` |
| `toolvault/bridge_p14/__init__.py` | `dfea23d2d1e438ec56882c4d5d73cd0d8788daa76eb1e48f7cc3ffb1a28396a8` |
| `toolvault/bridge_p14/binding.py` | `31bccdb4235d1214f499a3a5294c5ee7d71745c0c479034726060ab4c048e987` |
| `toolvault/bridge_p14/offline_preview.py` | `9a99c9ba5350f4647a999b52df2f82f9979cb0ebc50490a0e44eac8a537137a6` |
| `toolvault/bridge_p14/panel.py` | `5c0ed261fbc9f96cde3709aca6547b4fb95a10a3d87b0a551382345d79d2012e` |
| `toolvault/bridge_p14/projection.py` | `b3f99f342217e34914de7a09cd9a59387f75ede389eb998832ff7981de011b76` |
| `toolvault/bridge_p14/vendor/.gitattributes` | `340c82610ffcf69ea8281ab2f470205e5ddb488608e6da8436dbe700a931a5a3` |
| `toolvault/bridge_p14/vendor/__init__.py` | `df227e8e0ccc650f20563f25bd71637d562ea03922d7f5289004222ec5fc6ba2` |
| `toolvault/bridge_p14/vendor/local_library_v1.py` | `eea444221e046d6e4b93f6a088621ef5d47e78019e81de320071d448267a1d78` |
| `toolvault/managed_p13/library.py` | `751b15430637b8a458de8bfab4a49487476f144dd017716bba6cd5c97ec0d88f` |
| `docs/ui/p14/REUSE-AND-GATES.md` | `7a5fc3e52e8bef45dfa4629f930c810aa3d7a819a69d53463edcb24b2f71f48d` |
| `docs/ui/p14/ISOLATED-MAYA-GATE.md` | `274aacc21ee879d4cac51f7a21d1b1daa65735a40e0256640e52784f1f2c81b7` |
| `tools/qa/test_p14_independent.py` | `498c4c4637cd314ef29b5786a711ea146610c9a979c14d32c9cba251803dcce8` |
