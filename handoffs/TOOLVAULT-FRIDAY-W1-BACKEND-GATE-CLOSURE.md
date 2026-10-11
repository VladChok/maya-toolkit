# TOOLVAULT — FRIDAY P1 GATE CLOSURE / STAGE W1

**FROM:** Friday  
**TO:** Backend QA / Maya Architect  
**TYPE:** Evidence recovery + independent verification, NO product implementation  
**STATUS:** ISSUED / TAKE=0 / REVIEW ONLY  
**BASELINE TO TEST:** `2d12d361726f7fb79c6255a7372b59eff2c59f01` (PR #2 review head)  
**PR:** https://github.com/VladChok/maya-toolkit/pull/2 (DRAFT / DO NOT MERGE)

## Friday's decision

Accept Architect's **Route C** audit as the current gating evidence. The Inspector end state passed scoped synthetic Registry Chromium checks; the cumulative P10/P11/C.1/C.2 backend **has no adequate independent acceptance record**. PR #2 includes 487 PNG/WebM binaries (~97 MB) and must not be merged wholesale. There are no independently evidenced code P0 defects in the audit, but missing verification is **not** an implicit PASS.

The next work is **Stage W1: recover backend evidence and execute the 32 Windows-only tests**. Do not create a replacement integration branch until these gates are resolved.

## Task A — Windows-only test proof

1. Use ordinary local Windows PowerShell and the existing isolated Python environment, or another documented Windows Python 3 setup. Clone/check out the exact `2d12d36...` commit in a clean worktree, preferably distinct from the previously used `ba09c72` UI QA checkout.
2. Identify the exact test modules/methods marked Windows-only, partitioned as **17 Windows handle-walker** and **15 NTFS Generation Store recovery** checks. Record test names, environment, run command, commit and output. Do **not** merely claim '32 expected' without identifying what ran.
3. Run the Windows-only subset and the complete Python test suite on the pinned SHA; collect a machine-readable or raw console report and counts **PASS/FAIL/SKIP**.
4. Before tests, make a disposable scratch directory; ensure no production Maya files, customer data, personal folders or untrusted plugins are scanned or modified. Tests must remain on synthetic fixtures/temporary paths.
5. Any Windows driver/service or destructive filesystem operation must be halted and escalated; do not elevate permissions or change security settings just to pass tests.
6. If 32/32 cannot be executed, distinguish **FAIL** from **BLOCKED**, list every remaining skip and the reason; do not turn a skipped proof into PASS.

## Task B — Backend acceptance provenance

Locate concrete existing review records from GitHub review branches and drafts for:
- P10.3 read-only fixture intake and its `Merge: HOLD` condition.
- P11 Registry v1, Windows handle walker, typed synthetic metadata intake, immutable generation storage, crash recovery / rollback.
- C.1 Catalog Adapter, C.2 HTTP Registry integration: obtain the cited `PASS WITH CONDITIONS` handoffs and identify which conditions are met, open, or untestable.

Record each gate as **ACCEPT / CONDITIONAL / FAIL / BLOCKED / UNKNOWN**, with link + immutable SHA, *specific evidence* and outstanding conditions. If the handoff cannot be found, mark UNKNOWN; do not reconstruct its claimed acceptance from commit messages.

## Deliverables

In a new **review-only handoff branch** (or return as a standalone report if writes are not available), publish:
- `WINDOWS-TEST-REPORT.md`: pinned SHA, Windows/Python versions, exact commands, per-module counts, raw logs location, observed side effects.
- `BACKEND-GATE-MATRIX.md`: P10.3/P11/C.1/C.2 claim-by-claim gate status and provenance.
- `W1-FRIDAY-RECOMMENDATION.md`: blockers resolved/open, conditions to accept synthetic-only backend, and whether a **code/test/docs-only integration branch** may now be assembled.

**No product, test assertion, CI, API or core source edits.** Never rewrite test expectations to get a green report. No PR merge/ready-for-review toggles and no changes to `main`.

## Exit criteria

**W1 PASS:** all required Windows proofs actually executed with no unexplained failures, P10.3/P11/C.1/C.2 independently classified with supported evidence, conditions either closed or explicitly accepted as scope limitations by Friday.

**W1 CONDITIONAL/BLOCKED:** missing evidence or unavailable Windows test remains. Preserve Route C and return exact blockers.

## Later, not in this task

- Stage W2: build a fresh integration branch from `main` containing only the 60 code/tests/docs paths and refreshed gate records (no review PNG/WebM), after W1 passes.
- Stage W3: minimal CI and final full-stack regression/Friday release approval.
