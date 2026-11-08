# Independent P1.3 review

**Decision: P1.3_OFFLINE_READY_FOR_OWNER_REVIEW. No open blocking findings in the bounded offline ZIP/library slice.** Maya execution and release acceptance are outside this decision.

The reviewer did not author the core, host or UI. The reviewer authored and ran `tools/qa/test_p13_independent.py`, read issue [#31](https://github.com/VladChok/maya-toolkit/issues/31) and [FRIDAY's donor decision](https://github.com/VladChok/maya-toolkit/issues/31#issuecomment-6723850177), reviewed the source and inspected real Qt captures. Native end-to-end evidence was produced by the orchestrator, not independently executed by this reviewer.

## Evidence

| Check | Result |
| --- | --- |
| Independently run synthetic core tests | PASS: 28/28, 69 passing subtests; CPython 3.13.15 |
| Orchestrator-run actual Qt/WebChannel end-to-end evidence reviewed | PASS: 53 checks, stable before/after source hashes |
| Product mutation of source ZIPs or outside sentinel in independent scratch cases | None observed |
| Reviewer-owned lock-test child | Completed with exit 0; lock released |
| Original P1.2 UI and P1.1 contracts compared against base `e11155f` | Unchanged |
| Maya, installed tools, plugins, donor execution, working profile installation | NOT_RUN |

Independent tests cover exact raw backslash/NUL names, Windows reserved aliases/ADS/device names, duplicate/case/file-directory collisions, link/reparse metadata, actual NTFS hardlinks, nested/native/hook restrictions, count/depth/size/ratio limits, bad CRC/DEFLATE/encryption/headers, source snapshot substitution, explicit confirmation, dedupe and restart, metadata/preferences, update/rollback/disable/remove/restore, registered source reads, corrupted payload/trust refusal, category/state limits, analysis budgets, injected precommit/write/replace/postcommit failures, ownership marker and interprocess locking. Payload source is literal inert fixture data; it is never imported or executed.

The native run covers ZIP preview and entrypoint selection, actual managed import, literal hostile HTML metadata, category/favorite/search persistence after reopen, PNG decoding/copy, update and rollback, explicit PY/MEL actions excluding support modules, disable/remove, fixed assets/origin restrictions and owned server shutdown. Its confirmations and native file selections are scripted test answers, not evidence of an owner's execution grant. Offscreen Qt QA reads existing system fonts in-process so the preview is readable; it does not install or redistribute fonts.

Receipts: `outputs/p13/reviewer/core-qa.json`, `outputs/p13/reviewer/review-receipt.json` and `outputs/p13/desktop-e2e-accepted/desktop-e2e.json`. The settled native preview and desktop captures were visually inspected. Opaque custom icons are contained and no longer hide card/Inspector identity text; hostile HTML remains literal text.

## Findings addressed by the authors

- **P2:** Windows reserved aliases and DOS reparse metadata needed stricter rejection. Corrected in `_name` / ZIP preflight; adversarial tests pass.
- **P2:** category edits could commit a 129-entry registry that failed on reopen. Common commit validation now refuses it without changing state.
- **P2:** postcommit receipt/quarantine failure falsely reported installation failure. The committed result now remains successful with a maintenance warning; restart can recover the retained receipt. This is not a claim of rollback after commit.
- **P2:** serialized state could exceed its own bounded reader. Size is now checked before atomic replacement.
- **P2:** corrupt DEFLATE escaped as raw `zlib.error`, breaking the error protocol. It now becomes a controlled library error. Static Python analysis also has byte/token budgets and controlled parser failures.
- **P2:** custom `all` category conflicted with the universal filter, switching roots could retain inconsistent selection, and native confirmations allowed rich-text interpretation. Authors reserved the sentinel, restored selection/settings together and forced literal native text.
- Readable offscreen-font QA, native QBuffer backing-data lifetime and opaque-icon identity overlap were corrected and rechecked. The native icon crash was found by the orchestrator; the reviewer identified the font/identity failures from actual captures.

## Security and licensing boundaries

ZIP bytes are bounded and captured before preview; installation uses that exact immutable snapshot rather than re-reading changed source content. Explicit entrypoints and install confirmation are required. Strict allowlisted extraction writes only staged managed objects; one atomic state replacement publishes the transaction. Cached files are digest-verified, marked DENY / NOT_GRANTED and never imported. Install, metadata changes, update and removal grant no execution approval. Removed registrations retain history and owner preferences; immutable archives and transaction receipts are intentionally retained rather than silently purged.

The native bridge accepts opaque package/version IDs and bounded metadata. File paths come from native choosers; source viewing selects only recorded managed members. The visible exact local page is required. HTTP serves a fixed GET/HEAD asset map and offers no mutation or execution API; navigation/request guards and an off-record Qt profile narrow the page boundary. DOM and native source views render literal text. This is a personal same-account store, not a hostile concurrent directory-replacement defense or a penetration-test certification.

The narrow GT Tools size-loop adaptation is attributed to its pinned source and carries the complete MIT notice. Carton and drag/drop installers remain reference-only; no unsupported Carton permission text, installer hooks, profile writes or donor imports are introduced.

## Remaining gates and limits

This accepts synthetic offline ZIP intake and managed persistence only. Folder/single-file intake, native plugin/module distribution, real tool compatibility, Maya dispatch and production installation are not accepted here. P1.3D remains blocked on the separate V1 PR #26 CI/G4 gate and its required owner authorization. No real user tool was demonstrated working. Power-loss durability, a full registry/filesystem audit, screen-reader certification and final owner product acceptance were not performed. No working Maya scene/profile was opened or modified.

## Exact reviewed identities

Reviewed HEAD: `075565771b41a922ddc358b46415e276230cd370`; baseline `e11155f`, core implementation `8b0a62f`. Hashes below identify exact working-tree bytes. The local receipt separately records canonical Git bytes for files present at reviewed HEAD, accounting for CRLF normalization; the review-authored harness may be added after that HEAD. This report itself is subsequent evidence, not part of its own source hash set.

| File | Working bytes SHA-256 |
| --- | --- |
| `toolvault/managed_p13/README.md` | `ee5e33dfe4d1cbf5048c367cd9ad70dc7ec9c54af05956082d5b930fc8cb4254` |
| `toolvault/managed_p13/RUN_DESKTOP.ps1` | `6d4228f062f748f30d7a4e1b465f0925c9a183949b57351f7cb95cc1b2f6003b` |
| `toolvault/managed_p13/THIRD_PARTY_NOTICES.md` | `b72764ac0bc81565ccc7d301ae2c7b282025ec6c088133d9a736b7b0c39bea15` |
| `toolvault/managed_p13/__init__.py` | `bc4848fa440dd629f6ccd6ba627a4c973adba6e3bd87cf9e56f5932f1dc7b9c8` |
| `toolvault/managed_p13/desktop.py` | `13486c8a28de4c8a9c51e1e6fbbe7036bd7fa3a1bd00a0d2a6bcaa70f24576d8` |
| `toolvault/managed_p13/library.py` | `a45dc6a5d276a8aa7002c06dcbfea1d9c9a2d0445c5467f60dd386143d1839ff` |
| `toolvault/managed_p13/ui/app.js` | `ac330bf683209ac3b9388f0ee475e4db745ab9da569009510b881fccc90d90de` |
| `toolvault/managed_p13/ui/index.html` | `ed406ba3cf95cbec61e394e8d221cd409cd0025c32c5288b025e62d0982d902a` |
| `toolvault/managed_p13/ui/styles.css` | `b1179abbd7667fcba078693b1c3b4def8275ddd227d204dc24da25045c8cf6a3` |
| `docs/ui/p13/P1.3-DONOR-REUSE-MATRIX.md` | `f2ae63a6ea9c4e324ff66dc6b1d4ef17e3a5dc47b5d9d3e6f5ad6363e98c7a1c` |
| `tools/qa/test_p13_independent.py` | `28a5bd7a49e690e440d11d04a8b6570d145fe733d72b06f632163b7c5a4df0bb` |
