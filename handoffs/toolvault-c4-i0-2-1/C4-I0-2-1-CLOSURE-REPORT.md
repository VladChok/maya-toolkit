# C4-I0-2-1 — P2 Validator Closure Report

**Implementation status: READY_FOR_INDEPENDENT_REVIEW.**  
**Independent acceptance: PENDING.**  
**STOP FOR FRIDAY REVIEW.**

## Identity and scope

| Item | Value |
|---|---|
| Repository | `VladChok/maya-toolkit` |
| Pinned baseline | `3c0b5825cb2180f529cd1c920a397e71fd83192c` |
| Independent review reference | [`554f20210f93331e4df1b7c76dd4eb98ad96826d`](https://github.com/VladChok/maya-toolkit/blob/554f20210f93331e4df1b7c76dd4eb98ad96826d/handoffs/toolvault-c4-i0-2-a1/C4-I0-2-INDEPENDENT-ACCEPTANCE.md) |
| New implementation branch | `codex/toolvault-c4-i0-2-1-validator-closure` |
| Exact implementation commit | [`8fc6f6f88b10061a27465f9d580d96888ffc6d85`](https://github.com/VladChok/maya-toolkit/commit/8fc6f6f88b10061a27465f9d580d96888ffc6d85) |
| Implementation parent | Pinned baseline, sole parent |
| Separate report branch | `review/toolvault-c4-i0-2-1-closure-report` |
| CI run | [38181837848](https://github.com/VladChok/maya-toolkit/actions/runs/38181837848), workflow_dispatch, attempt 1 |

The implementation addresses exactly the two P2 defect classes. Only `tools/ci/toolvault_c4_acceptance.py` and `tests/test_toolvault_c4_acceptance_policy.py` changed: +257/-30 lines in total. This report branch adds documentation on top of that implementation. Prior commits remain intact.

## Implementation dispositions

| Finding | Implementation result | Evidence |
|---|---|---|
| C4-I0.2-A1-01 — malformed nested evidence | Corrected; independent closure requested | Explicit scalar typing, exact EOL token tuples, finite/nonnegative duration validation, actual integer test counters and attempt 1; reviewed counterexamples return FAIL / 1 |
| C4-I0.2-A1-02 — NUL-bearing raw ZIP path | Corrected; independent closure requested | Original filename checked before normalization, forbidden controls/non-ASCII rejected, exact raw/normalized/approved-name equality; NUL challenge returns FAIL / 1 |

Digest fields use full-string lowercase SHA-256 validation without coercion. Nested gate environment fields have individual type diagnostics; legitimate `worktree_clean=false` and `core.autocrlf="(unset)"` remain valid. Counter typing covers summaries as well as headline tests_run, so float/bool equality cannot substitute for integer counts. Present malformed workload environment scalars are FAIL; absence remains incomplete evidence. Source: [tools/ci/toolvault_c4_acceptance.py:801](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L801-L1030).

Archive validation rejects C0 and DEL controls and non-ASCII names using `ZipInfo.orig_filename` before trusting `filename`. It rejects sanitization changes, then applies the existing duplicate/extra/path rules and reads the member through zipfile, retaining local/central header consistency checks. ZIP and exact member-byte hashes are still recomputed; no extraction is used. Source: [tools/ci/toolvault_c4_acceptance.py:711](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L711-L748).

No rule was relaxed to obtain a pass. The external trust guard remains unchanged: a caller-supplied `synthetic:false` envelope is not authenticated, and ACCEPT remains unreachable.

## Verification

- Full focused acceptance-policy module: **36 tests PASS**, first local execution, Python 3.12.14 / Windows, 66.633 seconds.
- Separate CLI replay at the committed SHA: **16 malformed cases → FAIL / 1**, valid synthetic baseline → **CONTROL_PASS / 3**, claimed-real envelope → **NOT_COMPLETE / 1**.
- Compatibility with the prior independently downloaded Linux/Windows W3 producer JSON: no constituent-validation problems. JS summary was reconstructed from verified logs, not misrepresented as a downloaded JSON member.
- Inventory discovery: **341**, no missing or added IDs.
- Hosted CI: see the exact attempt, jobs, counts, logs and independently verified artifact hashes in [CI evidence](C4-I0-2-1-CI-EVIDENCE.md).

The counterexamples, field-specific diagnostics and expanded committed controls are documented in [regression matrix](C4-I0-2-1-REGRESSION-MATRIX.md). Both OS profile records are covered by actual ZIP/CLI controls; the hosted suites execute those controls on both operating systems.

## Contract preservation

Manifest v3, thresholds v2 and inventory v5 remain byte-identical to baseline. Historical manifest/threshold/inventory versions are unchanged. The 832 mandatory result slots, 416 per OS, 329 vector subcases per OS, 15 limit pairs, 341 required test IDs and existing skip policy are preserved. New controls extend existing required test methods, so no inventory or manifest revision is needed. Exact blob identities and validation rules are in [contract delta](C4-I0-2-1-CONTRACT-DELTA.md).

## Boundaries and handoff

No product, UI, B10, support helper or CI workflow change; no retry, quarantine, timing adjustment or threshold relaxation. No live GitHub collector, workload implementation, B10 diagnostics, live intake, merge to main or change to PR #2.

B10 / W3.2-A1-01 remains **OPEN / DEFERRED P3**. Its historical failures remain evidence; a new successful run does not close them. The previously approved diagnostic stage remains subject to independent closure and Friday's review; this implementation report does not execute or independently authorize it.

Fixture blob-hash pinning and the H-REAL alias-registration integration note remain separate later work. CONTROL_PASS proves validator-control consistency, not C.4 integration or trusted external attestation.

**READY_FOR_INDEPENDENT_REVIEW. STOP FOR FRIDAY REVIEW.**
