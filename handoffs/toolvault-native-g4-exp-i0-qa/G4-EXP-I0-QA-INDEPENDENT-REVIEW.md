# TOOLVAULT NATIVE — G4-EXP-I0-QA INDEPENDENT CODE REVIEW

**Verdict: FAIL — internal consistency of the model scaffold.** Windows isolation is preserved, but five P2 defects were found in lifecycle, Q and offline-runner stopping. No P0/P1 in reviewed scope.

**Provenance:** This is a Markdown transcription of the complete independent QA review supplied by FRIDAY in conversation, not a byte-identical original reviewer artifact. The counterexamples and source references below are from that report. No code or tests were executed in preparing this handoff.

## Pinned source

- [Full diff e5931f7 → ad9af45](https://github.com/VladChok/maya-toolkit/compare/e5931f7dc979d8cebb93bb1e24cb839c5f6b6b9a...ad9af45f9516bec15becd1a8d469d03b52e64c65)
- Target SHA: `ad9af45f9516bec15becd1a8d469d03b52e64c65`
- Baseline: `e5931f7dc979d8cebb93bb1e24cb839c5f6b6b9a`
- [EXP-A/B independent feasibility review](https://github.com/VladChok/maya-toolkit/blob/a8c00d864dd98e3f2fca60eca27aca0a565d97dd/handoffs/toolvault-native-g4-exp-ab-review/G4-EXP-AB-INDEPENDENT-REVIEW.md)

All 20 added files, the pinned feasibility specification and review were examined. Counterexamples are from code reading, **NOT RUN**.

## QA-01 / P2 — Resume permitted after failed creation

`can_resume()` checks SETTLED, absence of STOP and caller exit, but not successful creation or an owned target. [lifecycle.py lines 139–142](https://github.com/VladChok/maya-toolkit/blob/ad9af45f9516bec15becd1a8d469d03b52e64c65/experiments/g4_exp_i0/lifecycle.py#L139-L142).

**Counterexample:** `RETURNED_FAILURE → ACCOUNTED → SETTLED → record_caller_exit(True)` yields `can_resume() == True`.

**Required:** record success and exact target associated with each attempt; add a negative full-failure-path regression ensuring resume remains forbidden.

## QA-02 / P2 — Q accepts late completion using retroactive verification time

`verify_q()` compares cleanup time with STOP but not latest ledger events. RETIRED after STOP+10 does not independently latch INCOMPLETE. [lifecycle.py 92–109](https://github.com/VladChok/maya-toolkit/blob/ad9af45f9516bec15becd1a8d469d03b52e64c65/experiments/g4_exp_i0/lifecycle.py#L92-L109), [144–161](https://github.com/VladChok/maya-toolkit/blob/ad9af45f9516bec15becd1a8d469d03b52e64c65/experiments/g4_exp_i0/lifecycle.py#L144-L161).

**Counterexample:** STOP=0, retirement request=1s, creator exit=2s, RETIRED=11s. Cleanup and `verify_q()` then receive time 9s; with matching resource sets, code yields Q.

**Required:** validate global chronology across STOP, terminal events, retirement, cleanup and Q; cleanup cannot predate events it attests; latch INCOMPLETE after deadline and never turn it into Q. Add deterministic regression for the above timeline and sticky INCOMPLETE.

## QA-03 / P2 — Q not bound to current session and BEFORE

`QCertificate` contains digest, time and verifier string. `bind_q()` accepts it without checking session/epoch/BEFORE or matching terminal ledger. AFTER compares digest with the same supplied object. [protocol.py 59–70](https://github.com/VladChok/maya-toolkit/blob/ad9af45f9516bec15becd1a8d469d03b52e64c65/experiments/g4_exp_i0/protocol.py#L59-L70), [151–155](https://github.com/VladChok/maya-toolkit/blob/ad9af45f9516bec15becd1a8d469d03b52e64c65/experiments/g4_exp_i0/protocol.py#L151-L155), [197–204](https://github.com/VladChok/maya-toolkit/blob/ad9af45f9516bec15becd1a8d469d03b52e64c65/experiments/g4_exp_i0/protocol.py#L197-L204).

**Counterexample:** accept BEFORE at 300; bind Q timestamped 50; accept AFTER with capture 100–200 at time 400. Checks pass although AFTER predates accepted BEFORE. Interface also fails to distinguish Q from another session.

**Required:** verifiable model Q binding to current session/epoch/accepted BEFORE and terminal ledger; BEFORE → Q → AFTER chronology; reject foreign Q and Q before BEFORE; invalid Q must never enable `allows_finalization`.

## QA-04 / P2 — Successful late return breaks Q serialization

`record_late_return()` stores a nested tuple `target_key`. The Q history converter changes only the outer tuple to list; strict `canonical()` rejects nested tuple. [lifecycle.py 112–120](https://github.com/VladChok/maya-toolkit/blob/ad9af45f9516bec15becd1a8d469d03b52e64c65/experiments/g4_exp_i0/lifecycle.py#L112-L120), [162–167](https://github.com/VladChok/maya-toolkit/blob/ad9af45f9516bec15becd1a8d469d03b52e64c65/experiments/g4_exp_i0/lifecycle.py#L162-L167), [schema.py 51–63](https://github.com/VladChok/maya-toolkit/blob/ad9af45f9516bec15becd1a8d469d03b52e64c65/experiments/g4_exp_i0/schema.py#L51-L63).

**Counterexample:** successful accounted late return and complete timely cleanup cause Q computation to throw `ValueError("canonical_type")`.

**Required:** canonical nested history representation; end-to-end regression late success → target accounting → retirement → cleanup → Q. Do not weaken strict canonical schema validation.

## QA-05 / P2 — Timeout returns a no-next-case flag but does not enforce it

On deadline, `run_offline()` returns INCOMPLETE and `next_case_allowed=False` but neither signals the running unittest suite to stop nor forbids another call to the runner. [runner.py 39–64](https://github.com/VladChok/maya-toolkit/blob/ad9af45f9516bec15becd1a8d469d03b52e64c65/experiments/g4_exp_i0/runner.py#L39-L64).

**Counterexample:** the first case finishes after timeout; its daemon worker may start further tests while the interpreter remains alive. Daemon flag only concerns interpreter exit; `unittest.TestResult.stop` is a separate mechanism. [Python threading](https://docs.python.org/3.13/library/threading.html#thread-objects), [TestResult.stop](https://docs.python.org/3.13/library/unittest.html#unittest.TestResult.stop).

**Required:** stop signal before the next case and permanent INCOMPLETE latch forbidding another runner invocation. Unfinished worker remains INCOMPLETE. Regression: first case released after deadline, second never begins. Do not claim forcible termination of an uncooperative Python thread.

## R1 restart replay and evidence integrity

**R1 = PARTIAL.** Static reading confirms old receiver stop, new key/epoch/nonces and RESTART_HOLD. Both replay cases accept a frame and replay it after a model restart at **100 ns** age; rejection is required due to invalidated authentication authority, not expiry. An extra test checks old epoch even with a current MAC. [protocol.py 105–149](https://github.com/VladChok/maya-toolkit/blob/ad9af45f9516bec15becd1a8d469d03b52e64c65/experiments/g4_exp_i0/protocol.py#L105-L149), [test_models.py 262–281](https://github.com/VladChok/maya-toolkit/blob/ad9af45f9516bec15becd1a8d469d03b52e64c65/experiments/g4_exp_i0/test_models.py#L262-L281).

Model tests and actual process restart: **NOT RUN**. Bootstrap approval and independent cleanup are fixture assertions, not verified Windows facts.

Canonical framing, rejection of duplicate/unexpected fields, MAC, sequence/nonce and message bindings are implemented. REAL_WINDOWS peer is rejected; archive export cannot restore authority. QA-02/03 prevent accepting correct Q/finalization guarantee.

Zero-effect oracle compares caller-provided `Effects()` snapshots, and cleanup compares model facts; neither observes actual side effects.

## Scope and inventory

| Check | Static review result |
|---|---|
| Diff | 20 added files, 2631 lines, no changes/deletions to existing files |
| Scope | Only `experiments/g4_exp_i0/` and matching handoff |
| Campaign IDs | 44 unique, matching pinned inventory |
| Split | 9 observer + 35 transport = 3 positive + 32 negative |
| Authored tests | 72: 40 explicit methods + 32 dynamically generated |
| Matrix → tests | All 44 resolve uniquely |
| Manifest | All 15 SHA-256 match published files |
| Pins | Specification, contract and review consistent |
| Runtime | All 44 NOT_RUN; offline counterparts AUTHORED_NOT_RUN |

No accepting Windows backend: `transport.open()` and real campaign refuse. Offline import does not call capability discovery, ETW/oplock, Named Pipes, process creation or production Native. `CampaignClock.finish()` forbids next case after unverified cleanup. Boundaries preserved.

## FRIDAY recommendation from reviewer

At `ad9af45`, **defer offline model-test acceptance grant** until QA-01…QA-05 are corrected and new SHA reviewed. The blocker is identified defects, not merely absence of authorized execution.

After corrections, the minimum separately authorized run is experimental offline model tests only, with pinned ordinary CPython, explicit test module, timeout and verifiable runner termination. Fixture actor, capability discovery and Windows experiments stay outside scope.

Real process/token identity, bootstrap, guardian cleanup, ETW/oplock, Named Pipe authentication and actual STOP deadlines remain future runtime prerequisites. R2 full suite remains OPEN.

No project code imported or executed. Tests, Windows discovery and experiments: **NOT RUN**. Repository unchanged by reviewer.

**STOP FOR FRIDAY REVIEW.**
