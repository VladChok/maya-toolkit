# C4-I0-2-2 — Closure Report

**Status: READY_FOR_INDEPENDENT_REVIEW.**

**STOP FOR FRIDAY REVIEW. No final ACCEPT is declared.**

## Exact source and scope

| Item | Identity |
|---|---|
| Repository | VladChok/maya-toolkit |
| Pinned implementation baseline | 8fc6f6f88b10061a27465f9d580d96888ffc6d85 |
| Prior FAIL review | a07f8fcce7d76d9640d4cb20eb1feffc7183aa88 |
| Implementation | ba7646bd23c26cb49ee1161d6c2d35de12657f82 |
| Implementation branch | codex/toolvault-c4-i0-2-2-field-domains |
| Reports branch | codex/toolvault-c4-i0-2-2-review |
| First hosted CI | [38189402554, attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38189402554/attempts/1) |
| Report date | 2026-10-12 (Asia/Krasnoyarsk) |

One implementation commit changes three files: the aggregate validator (+161/-37), existing policy tests (+30/-6) and a new non-discovered field-domain helper (+247). The actual final git diff is authoritative; no product/UI/gate/workflow/contract/B10 file is changed. Required identities stay 341, including the same 36 policy methods. No main merge, PR #2 modification, Maya installation change, collector, retry/quarantine or threshold relaxation occurred.

## Corrections and bounded audit

C4-I0.2.1-A1-01: Windows-only rows require kind=test, PASS and the exact 32 unique normalized inventory identities. Leaf counters and the 19/13 membership partition are recomputed rather than trusting reported values.

C4-I0.2.1-A1-02: walk counts are strict integers; walk flags are strict booleans. Schedule cleanup counters and switch_after positions reject equivalent floats and booleans before equality. The audit also closed integer payload/contract versions, process exit-code floats, privacy-hit floats and warmup floats; safe string/list guards prevent unhashable raw-result/profile/revision values from degrading to generic exceptions. Inventory count/list domains and nested HTTP fields receive explicit diagnostics.

C4-I0.2.1-A1-03: absent required workload environment retains NOT_COMPLETE; a present malformed environment gives FAIL. Present malformed measured-value objects/entries/warmup/body-size fields follow the same distinction while preserving each existing absence rule. An explicit null collector envelope is now malformed present evidence even without archives; genuine absence retains its binding/trust policy.

The audit additionally found a full-suite unknown-outcome bypass: an unknown raw outcome with coherent reported counters could pass W3 recheck. Aggregate constituent rows now require the existing PASS/SKIP/failure outcome enum; Linux/Windows skip policy is unchanged.

The separate field-domain matrix enumerates 827 typed representative JSON/container/element paths plus three required schema-only metadata keys and records accepted domains, values, missing rules, checker, coverage and unresolved contract-format questions. No stricter timestamp/event/repository/version-string/full-inventory pin or extra-key rule is invented.

## Verification already complete

- Final focused policy suite: 36 PASS, 276.173 s; 5,744 actual JSON/ZIP/CLI negative probes, all independently asserted; 5,710 FAIL / 1 and 34 policy-preserving missing-evidence NOT_COMPLETE / 1. Fresh-output protection checked for every case.
- Local full Windows Python gate on implementation SHA: 341 PASS / 0 SKIP, 446.313 s runner time; exact inventory membership, 36 policy, 77 Chromium and 32 Windows-only identities.
- Local fixture/HTTP/JS first runs: PASS, HTTP 24/0, JS 46/0; local standalone Windows-only: 32 PASS with 19/13 partition. Those earlier standalone producer records identify the baseline checkout; final hosted gate records will identify the implementation SHA.
- Twenty-two paired pinned-baseline CLI probes: baseline had 21 false CONTROL_PASS and one malformed-environment NOT_COMPLETE; implementation rejects all 22 with FAIL / 1 and field diagnostics.
- Previously downloaded genuine producer records inserted unchanged into a synthetic aggregate: CONTROL_PASS / 3. Workload/JS/envelope remain synthetic; this is shape compatibility, not real aggregate acceptance.
- Every historical/current contract JSON Git blob unchanged; 832 unique mandatory slots, 416/OS, 341 required IDs and 15 threshold pairs preserved.

Hosted first-attempt CI is complete and successful: Linux 309 PASS / 32 approved SKIP; Windows 341 PASS / 0 SKIP; both exact inventories, all 36 policy and 77 Chromium identities, HTTP 24/0 and JS 46/0; Windows standalone 32/32 with 19/13 partition. Both ZIPs and all members were byte/hash verified. Unchanged current producer constituents also gave CONTROL_PASS / 3 through the real aggregate CLI. See CI-EVIDENCE for job IDs, hashes, logs and the two Windows request-read connection-reset diagnostics. No runtime ACCEPT is claimed. Complete synthetic evidence remains CONTROL_PASS / 3; unauthenticated claimed-real evidence remains NOT_COMPLETE / 1.

## Failed attempts and operational limits

First development attempts are retained separately: initial 11 subtest failures; a host-wide environment interruption with 2,387 persisted cases and an empty buffered log; a complete 220 diagnostic-spelling failure run; a single old null-as-absence diagnostic expectation failure; then the passing focused run. See the negative matrix and retained metadata/logs. No failed CI attempt is replaced with a rerun.

Raw input bundles are retained locally (approximately 198 MB each) rather than committed to Git. Compact case/results and failure logs are retained in the local evidence snapshot `8ffc297ea0e99161d76d85befcd7e39d07e3f6c4` on `codex/toolvault-c4-i0-2-2-review-evidence-local`. Only the five requested Markdown reports are published; raw hosted logs/artifacts remain accessible through the CI links. The checked-in deterministic harness reproduces every serialized probe. A hosted collector/authentication boundary remains unimplemented and unauthorized.

## Handoff boundary

This is the implementation worker's report, not independent acceptance. Friday and a separate reviewer retain the decision. The matrix's format/identity questions are explicit and unchanged by this patch. B10/W3.2-A1-01 remains open/deferred and was not diagnosed.

Implementation and review/report branches are published separately. Source: [ba7646bd23c26cb49ee1161d6c2d35de12657f82](https://github.com/VladChok/maya-toolkit/commit/ba7646bd23c26cb49ee1161d6c2d35de12657f82). Reports: [codex/toolvault-c4-i0-2-2-review](https://github.com/VladChok/maya-toolkit/tree/codex/toolvault-c4-i0-2-2-review/handoffs/toolvault-c4-i0-2-2).

The initial combined push/CI action was rejected by automatic approval review for insufficient destination/payload authorization. Read-only checks confirmed the user-provided task explicitly named this repository and requested implementation publication and Linux/Windows CI; the three-file code-only push and workflow dispatch were subsequently allowed. No rejection was bypassed or external destination substituted. A later raw-evidence review push was rejected because the approval reviewer required more specific export authorization for logs/artifacts/ledgers. The authorized publication was narrowed to these five Markdown reports from a fresh branch based directly on the implementation commit; the raw-evidence commit is preserved locally and is not an ancestor of the published report branch.

STOP FOR FRIDAY REVIEW.
