# C4-I0-2-2 — Contract Delta

The implementation corrects violations of existing field domains. It does not introduce a new acceptance contract, collector, threshold, workload, result identity or inventory version.

| Existing requirement | Corrected behavior |
|---|---|
| Windows-only 32 unique leaf test identities, PASS, partition 19/13 | Require kind=test on every row; recompute leaf counters and normalized identity partition; compare the exact inventory list. |
| Integer versions, counts and exit code | Reject equivalent floats and booleans before equality. |
| Walk boolean flags and integer census | Check each domain before comparing the required walk object. |
| Schedule integer census and switch positions | Strict cleanup counters, per-worker counts and switch_after elements; guard revision arrays before hashing. |
| Privacy hit census | Require integer zero, rejecting 0.0 and false. |
| Required workload environment/measurement data | Missing data retains the existing caller rule; present wrong types for environment, values, value entry, warmup and JSON-body bound give FAIL. |
| W3 PASS/approved SKIP or failure outcomes | Reject unknown raw constituent outcomes even when summaries agree with them. |
| Supplied collector envelope | An explicit JSON null is malformed present evidence, not absent evidence, with or without archives. |
| Field diagnostics and fresh output | Guard malformed members and metadata before dereferencing/sorting/hashing; identify fields and replace stale output. |

Manifest v3, thresholds v2, inventory v5 and every historical contract JSON remain byte-identical Git blobs. The census remains 832 unique mandatory slots (416/OS), 341 required Python identities, 36 policy identities, 15 numerical threshold pairs and the historical Linux/Windows skip policy.

Wrong but well-typed sample/warmup counts retain NOT_COMPLETE. Missing values/value entries/body bound retain NOT_COMPLETE. Missing assertion/schedule/privacy/walk evidence retains historical FAIL. Optional unused fields, extra-key policy and metadata formats are not redefined. The field-domain matrix records questions for Friday, including any future full inventory/partition pin; none is silently implemented.

Complete synthetic evidence gives CONTROL_PASS / 3. Unauthenticated claimed-real evidence remains NOT_COMPLETE / 1. Runtime ACCEPT remains unavailable. Green CI is implementation evidence, not independent acceptance.

STOP FOR FRIDAY REVIEW.
