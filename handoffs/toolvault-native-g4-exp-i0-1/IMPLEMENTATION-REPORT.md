# G4-EXP-I0.1 — five QA fixes

Implementation branch: codex/toolvault-native-g4-exp-i0-1-qa-fixes
Exact base: ad9af45f9516bec15becd1a8d469d03b52e64c65
QA source: 6047411a73209f2415b3fc23aefe001c7e54d3af, handoffs/toolvault-native-g4-exp-i0-qa/G4-EXP-I0-QA-INDEPENDENT-REVIEW.md.

The full five-finding review and exact counterexamples were read. Its provenance is a complete Markdown transcription supplied by FRIDAY, not a byte-identical original or rerun reviewer artifact. The prior STOP was honored: no fixes began until that pinned full source was received.

CODE + STATIC VALIDATION ONLY. Unit/model tests, runner, fixture actor, capability discovery, Windows experiments and Maya/mayapy are NOT RUN. No dependency installation, production Native/CI change, push or merge.

Only QA-01…QA-05 are addressed. The 44 experiment IDs and matrix file remain unchanged, including both R1 restart replay oracle-v2 rows. New unittest regressions are not additional Windows campaign IDs. All FAKE/SYNTHETIC/REAL_WINDOWS labels and NOT_RUN statuses are preserved; transport and real campaign still refuse execution.

## Closure matrix

All rows are IMPLEMENTED / REGRESSIONS AUTHORED / RUNTIME NOT RUN / PENDING INDEPENDENT REVIEW. Static success does not close a reviewer finding or grant test acceptance.

| Finding | Implemented correction | New regressions |
|---|---|---|
| QA-01 | Successful return and exact per-attempt target/owned handle are required before resume; failure→ACCOUNTED→SETTLED+caller exit stays non-resumable. | 4 |
| QA-02 | Global monotonic event chronology includes registration, STOP, returns, caller exit and terminal events; post-STOP+10 events reject/latch; cleanup/Q cannot predate ledger events. | 6 |
| QA-03 | Accepted BEFORE creates the one current live ledger. Q carries session/epoch/BEFORE/ledger/cleanup digests and issuer identity; only its live issued object can bind. BEFORE→Q→AFTER is checked and changed ledger revokes finalization. | 7 |
| QA-04 | Recursive normalization is confined to internal ledger snapshots; strict canonical schema/wire validation is unchanged. Late target exit/authority accounting is required before retirement/Q. | 4 |
| QA-05 | TestResult.stop plus a locked startTest deadline gate prevents subsequent cases. The default process-local runner permanently latches INCOMPLETE; late worker completion and repeated invocation cannot reopen admission. | 5 |

QA-01 exact counterexample now records RETURNED_FAILURE, so settlement and caller exit cannot create a resume permit. A successful return stores the exact PID/birth/retained-handle tuple; mismatched/missing ownership cannot receive a permit.

QA-02 exact STOP=0/request=1s/exit=2s/RETIRED=11s timeline rejects the terminal event at STOP+10 and permanently latches INCOMPLETE. Cleanup/Q at 9s cannot repair it. Timely terminal events at 8s also cannot be attested by cleanup at 7s. Chronology is ledger-wide, not only per attempt. Explicit timestamps are required for late returns and observed caller exits. Beyond-budget observations do not certify cancellation; external diagnostic cleanup remains outside this accepting model.

QA-03 BEFORE accepted at 300 cannot bind a Q stamped 50, nor finalize AFTER captured 100–200. Receiver creates a live FAKE Ledger bound to its session, fresh receiver epoch and accepted BEFORE digest/time. Ledger.verify_q returns an immutable QCertificate with those bindings, terminal snapshot digest, complete cleanup digest and verifier/time. Receiver rejects foreign/premature/copied/fabricated Q. Cache identity plus recomputed live snapshot matches issuance; exported or reconstructed fields alone carry no authority. AFTER checks the same current terminal ledger again, and a later ledger change disables allows_finalization. This is model authority only, not cryptographic Windows source authentication.

QA-04 successful late return retains its target tuple internally. Ledger.snapshot recursively normalizes nested tuples and enums to canonical JSON before hashing, including full attempts/history/targets/resource sets. schema.canonical is unchanged and still rejects tuples on the wire. account_late_target records exact owned target exit and authority disposition before RETIRED_VERIFIED; caller retirement alone is insufficient. The new full path covers accepted BEFORE → pending attempt → STOP → late success → target accounting → caller retirement → independent cleanup → Q → AFTER, without canonical_type failure or post-STOP resume.

QA-05 DeadlineResult gates unittest startTest under the runner lock, separately from test-body execution. Timeout sets a stop Event, calls the active TestResult.stop, wakes the controller and permanently latches INCOMPLETE. The default run_offline wrapper reuses one process-local OfflineRunner with no reset API; repeated invocation cannot start another worker or evaluate a suite factory after timeout. The worker cannot overwrite the latch after finishing late. Already admitted code may finish after the cap; an uncooperative Python thread is not forcibly terminated and remains worker_outstanding. No lock is held across test bodies. Fresh isolated runner instances/injected clocks in regressions are explicitly FAKE fixture domains, not a reset of the default runner or real-time Windows proof.

## Changed files and test inventory

Modified:
- experiments/g4_exp_i0/lifecycle.py
- experiments/g4_exp_i0/protocol.py
- experiments/g4_exp_i0/runner.py
- experiments/g4_exp_i0/fixtures.py
- experiments/g4_exp_i0/test_models.py
- experiments/g4_exp_i0/static_checks.py
- experiments/g4_exp_i0/evidence-contract.json

Added:
- experiments/g4_exp_i0/test_qa_regressions.py
- experiments/g4_exp_i0/qa-regressions.json
- handoffs/toolvault-native-g4-exp-i0-1/IMPLEMENTATION-REPORT.md
- handoffs/toolvault-native-g4-exp-i0-1/REGRESSION-INVENTORY.md
- handoffs/toolvault-native-g4-exp-i0-1/fixture-manifest.json
- handoffs/toolvault-native-g4-exp-i0-1/static-checks.json
- handoffs/toolvault-native-g4-exp-i0-1/git-static-checks.json

The former 72 authored tests are retained; existing lifecycle call sites receive the new BEFORE/timestamp arguments and AFTER fixture now obtains live verified model Q. There are 26 new explicit regression methods (4+6+7+4+5), for 98 authored tests total: 66 explicit + 32 generated BEFORE/AFTER negatives. qa-regressions.json and REGRESSION-INVENTORY.md enumerate all methods and identify each exact reviewer counterexample.

QCertificate now belongs to lifecycle and remains re-exported by protocol for experiment-local imports. This deliberately invalidates the old unbound three-field certificate API. Ledger constructors require a BEFORE digest; protocol supplies the actual accepted one. Manual standalone fixtures use explicit FAKE bindings.

The original I0 handoff remains historical baseline evidence at ad9af45. Current I0.1 evidence is in this new handoff directory; static_checks writes only here. It does not rewrite historical I0 reports or replace the matrix.

## Static checks actually run

static-checks.json records STATIC_OK under ordinary CPython 3.13.15:
- 14 Python files parsed and compiled to code objects without exec/import.
- 44 unique matrix IDs, 9+35 split, both replay oracle versions 2 and all NOT_RUN labels.
- 72 baseline + 26 new regressions = 98 authored tests; all references and exact-counterexample rows resolve.
- Evidence contract v2 and unchanged three provenance labels.
- No production Native/Maya/subprocess/multiprocessing imports.
- Deterministic current source/JSON hash manifest with baseline and QA source pins.

git-static-checks.json records the actual final whitespace, scope, privacy, matrix/canonical-schema/Windows-backend immutability and source hash checks. No unit test, runner or experiment was imported or executed. Static compilation does not establish that adversarial tests pass at runtime.

## Remaining limitations

All five fixes still need independent code review and a separately authorized offline model-test run. The timer/worker regressions use bounded Event handshakes and deterministic FAKE clock expiry, with cooperative release and join for their fixture workers; these tests are AUTHORED_NOT_RUN and performance is unproven. In production default runner use, an uncooperative admitted thread cannot be guaranteed to stop. The process-local latch is not durable across starting a different interpreter; a new execution requires a separate reviewed grant.

Cleanup, source identities, Effects snapshots, live Q issuance and bootstrap remain model facts rather than independent OS observations. REAL_WINDOWS backend, native guardian/process/token identity, Named Pipe authentication, actual receiver process restart and ETW/oplock causal witness are unimplemented/unproven. No native process authority was acquired during this task.

R1 remains PARTIAL / model and actual restart tests NOT RUN; its invalidation policy and v2 freshness oracle are preserved. R2 remains OPEN for the future full-suite preparer deadline conflict. No changes here grant G4-I2, Maya, full-suite or publication authority.

STOP FOR FRIDAY REVIEW.
