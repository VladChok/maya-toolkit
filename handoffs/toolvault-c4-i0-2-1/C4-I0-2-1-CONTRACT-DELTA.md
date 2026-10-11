# C4-I0-2-1 — Contract Delta

**Implementation:** `8fc6f6f88b10061a27465f9d580d96888ffc6d85`  
**Baseline:** `3c0b5825cb2180f529cd1c920a397e71fd83192c`  
**Status:** implementation evidence for independent review, not independent acceptance.

## Version decision

No manifest, threshold, inventory or producer-payload revision is introduced. This correction enforces the already required typed evidence and exact ZIP-member identity in manifest v3 / payload v3 / envelope v1. It changes validation of malformed values; it does not change result-slot identities, producer field sets, the evidence-class model, required test IDs, numerical limits or the external trust boundary.

New regressions extend already mandatory test methods rather than adding untracked test IDs. Inventory v5 remains 341 unique required IDs, preserving all preceding IDs. Local `inventory-diff` returned PASS, discovered 341, missing [], added [].

## Exact implementation write set

Only two files differ from the pinned baseline:

- `tools/ci/toolvault_c4_acceptance.py`
- `tests/test_toolvault_c4_acceptance_policy.py`

No product/UI/support-helper/B10/workflow file changed. The workflow was explicitly dispatched on the new branch, so no branch-trigger edit was required. The implementation is one new commit with the pinned baseline as its sole parent; prior implementation/review commits were not rewritten.

## Validation delta

| Field / boundary | Corrected rule |
|---|---|
| SHA-256 | Actual lowercase hex string of length 64, full-string match. Integer/list/bool coercion and trailing newline are rejected. Existing lowercase restriction remains. The same helper is used for fixtures, ZIP/member digests, dataset digests and revision maps. |
| EOL | A string whose token tuple is exactly `("w/lf",)` (existing compact synthetic control) or `("i/lf","w/lf","attr/-text")` (downloaded Git producer). Spaces/tabs from producer padding are insignificant. Duplicate, contradictory, substituted or unknown tokens fail. |
| Gate environment | All eight fields checked individually: seven nonempty strings; `worktree_clean` is boolean. Existing SHA/OS/run/runner binding still applies. False is legitimate; `core.autocrlf="(unset)"` is legitimate. |
| Workload environment | Required present strings / positive integers are typed. Absent fields remain NOT_COMPLETE; present malformed values now FAIL with field names. No workload ran. |
| Raw row duration | Finite numeric value ≥0, never boolean. Strict JSON continues to reject NaN/Infinity/overflow. |
| Test counters | Actual nonnegative integers for suite/Windows-only tests_run, outcome counts, inventory counts and skipped-by-kind, Windows partition, and all six JS counters. Recomputed value/identity checks remain. |
| Attempt binding | Run and job `run_attempt` are actual integers equal to 1. Boolean, float and string substitutes fail. Referenced run/job IDs are also integer-checked before lookup. |
| ZIP member | Original `orig_filename` must be ASCII, contain no C0/DEL controls, equal ZipInfo.filename without any sanitization change, and equal the approved member path. Existing duplicate/extra/directory/traversal checks and zipfile's local/central header check remain. No extraction. |
| Trust | Synthetic positive → CONTROL_PASS / 3. Claimed real → NOT_COMPLETE / 1. Malformed → FAIL / 1. ACCEPT remains unreachable. |

Sources: [tools/ci/toolvault_c4_acceptance.py:124](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L124-L140), [tools/ci/toolvault_c4_acceptance.py:595](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L595-L761), [tools/ci/toolvault_c4_acceptance.py:768](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L768-L1030).

## Unchanged contract evidence

Git blob identities were compared directly between baseline and implementation, not merely decoded JSON equality.

| File | Identical Git blob at both commits |
|---|---|
| `tools/ci/toolvault_c4_manifest.v1.json` | `7c75b6faf21fd3017cf9b8226f7e212bc4d6d967` |
| `tools/ci/toolvault_c4_manifest.v2.json` | `e2f36273aab3e9f2ea636187c2c60e2173bf100c` |
| `tools/ci/toolvault_c4_manifest.v3.json` | `ecd2317de70617cddc3d682efaa38d2e5969fc9b` |
| `tools/ci/toolvault_c4_thresholds.v1.json` | `ef8f59c8492813a9a0c7d4a34b2768feb54c2d9c` |
| `tools/ci/toolvault_c4_thresholds.v2.json` | `a8042546bd18cf011d02935afa843985582eeccb` |
| `tools/ci/toolvault_required_tests.v1.json` | `4d237391e297d88475a3e09d021052d1df94a608` |
| `tools/ci/toolvault_required_tests.v2.json` | `7844e8b78aee43735b24e8cd9692922fce35f0f1` |
| `tools/ci/toolvault_required_tests.v3.json` | `1733860685e43aafb369c2130ce357e32f2115e0` |
| `tools/ci/toolvault_required_tests.v4.json` | `d43764b8de4618d8e288c69002329ef42cec12ab` |
| `tools/ci/toolvault_required_tests.v5.json` | `6b532bf3cc63a1b7afade6c18ae4b40e5c0a3d62` |

Current canonical JSON hashes:

- Manifest v3: `ac8091aba30d2594967a33903a2a9b56e742020d4331a57223a0c6cce18ca373`.
- Thresholds v2: `c9a78e451150d608c3a30cc93566012a1352554cad5aeb41e32a784aa4205362`.
- Inventory v5 whole JSON: `b70c4210c1257b42690880a1723a3831e99f50cdbc62914503dd27a2785bc7d5`.
- Inventory v5 newline-joined required-ID digest: `8c645145a02d1b8fa914b396d87aba384aa1bd486e7a92455be5decdf00af336`.

Mandatory slots remain **832 = 416 per OS**, with each OS retaining 380 fast +36 workload slots. Vector subcases remain **329 per OS**, not 329 HTTP requests. They were enumerated from the unchanged manifest: A-01 86, A-05 75, A-06 7, A-07 9, A-09 36, D-03 44, D-06 58, D-07 14.

All 15 limit pairs and all STOP limits are byte-preserved in thresholds v2:

| Metric | Linux | Windows |
|---|---:|---:|
| T1 | 120 | 180 |
| T2 | 100663296 | 100663296 |
| T3-F | 1500 | 2500 |
| T3-R | 3000 | 4500 |
| T4 | 2000 | 3000 |
| T5 | 2500 | 3500 |
| T6 | 2000 | 3000 |
| T7 | 600 | 900 |
| T8 | 536870912 | 536870912 |
| T9 | 262144 | 262144 |
| T10 | 180 | 240 |
| T10-RB | 180 | 240 |
| T11 | 67108864 | 67108864 |
| T12a | 5000 | 7000 |
| T12b | 3000 | 5000 |

Units/statistics retain their threshold-v2 definitions; this table reports no performance measurement.

## Deferred work

The recommendation to pin the two approved fixture blob hashes is retained for a later authorized contract revision. This patch checks exact fixture paths and correctly typed hash agreement without introducing a new fixture-content policy.

No live collector, B10 diagnostics, family-bearing GenerationStore integration, performance workload or product change is included. The prior P3 H-REAL alias-registration integration note is unchanged.

**STOP FOR FRIDAY REVIEW.**
