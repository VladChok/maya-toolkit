# TOOLVAULT NATIVE — G4-EXP-I0 implementation

**CODE ONLY / TAKE=0 / NOT EXECUTED. STOP FOR FRIDAY REVIEW.**

Branch: codex/toolvault-native-g4-exp-i0
Exact base: e5931f7dc979d8cebb93bb1e24cb839c5f6b6b9a
Local checkout: .

Pinned inputs read in full: feasibility spec at base SHA; D1.2 security contract and test/review plan at a2dd10c2ec631950e213e8f42476abd62f12bf7b; complete EXP-A/B independent review at a8c00d864dd98e3f2fca60eca27aca0a565d97dd, handoffs/toolvault-native-g4-exp-ab-review/G4-EXP-AB-INDEPENDENT-REVIEW.md. Review is explicitly a transcription with provenance, not an independently rerun original. No moving branch source substituted. The review is not copied into this base or falsely attributed to it; its exact SHA is in all fixture/evidence pins.

Implementation adds only experiments/g4_exp_i0 and this handoff. Production Native, ToolVault installation, owner data, protected roots, existing worktrees and CI policy are untouched. No execution of Maya/mayapy, harness, fixture actor, Windows discovery, pipe, oplock or ETW. No installation/new dependencies, accounts, privileges, push, PR, merge or full campaign.

## Architecture and sources

- schema.py: strict canonical JSON, duplicate-key/type/size rejection, immutable typed process-instance/attempt/independent-cleanup/evidence envelopes; FAKE/SYNTHETIC/REAL_WINDOWS labels; explicit UNKNOWN/INCOMPLETE. Integrity hashes never grant authority.
- lifecycle.py: registered attempts, owned caller/target/Job authority ledger, explicit normal/retirement transitions, monotonic transition times, serialized STOP admissions, late-target accounting, creator-exit-before-resume, sticky INCOMPLETE, independent exact-set cleanup/Q verification.
- protocol.py: FAKE-only authenticated model frames using stdlib HMAC-SHA256, version, bounded length prefix, session/receiver epoch/nonces/sequence, exact host/root/pins/probe binding, monotonic 30s freshness, BEFORE→verified model Q→AFTER association and fresh peer check for every message. No Windows identity accepted from caller labels.
- verification.py: separate offline source/MAC failure and unchanged effect-snapshot/cleanup oracles, plus still-fresh restart oracle. These consume simulated facts and prove model policy only.
- fixtures.py: fixed private model identities/root/pins/key and 16 bounded negative mutations. The conspicuously FAKE key is not a Windows or collector secret. FakeProtectedRoot proves access policy only.
- observer.py: bounded synthetic chronological recorder, process/thread lifetime and file/IRP generation correlation, health/loss/drainage; rejects missing records, unowned target/thread, pre-entry pause, delivery-only delay, and late-delivered OpEnd whose event time precedes STOP. All output records native_pending_proven=false.
- windows.py: reviewed local-only pipe parameters, exact protected owner/DACL masks, one instance/first-instance collision refusal plan, identification-only flags and minimal query/synchronize rights. Explicit optional system-DLL export discovery reports API availability only; NOT EXECUTED and behavior NOT PROVEN.
- transport.py: serialized FAKE transport and Windows skeleton with reciprocal/per-message authentication and checked-reversion obligations. Windows open() always refuses. Reversion failure permanently terminates model worker use; the future OS worker requires independent exit verification.
- fixture_actor.py: benign one-record SYNTHETIC CPython fixture. It creates no process/file/trace/pipe. PID is informational; external retained-handle/birth/image/token/Job attestation and bounded drain are mandatory before later execution.
- runner.py: explicit offline-only unittest entry point with absolute ≤300s model watchdog, INCOMPLETE on timeout and no next run; no process creation/termination authority. CampaignClock models ≤120s setup, ≤20s cases and ≤1000s total; real campaign entry is blocked.
- test_models.py: 72 authored tests, including separate offline counterparts of all 9+35 IDs plus schema, state, framing, STOP/Q, temporal, identity, reversion, association, restart and export countermodels. AUTHORED, NOT RUN.
- static_checks.py: static parser/compiler/inventory/hash checks only; never imports the implementation or tests.
- test-matrix.json / TEST-MATRIX.md / evidence-contract.json: machine-readable versioned 44-case registry, reviewer-readable controls and evidence obligations.
- fixture-manifest.json: deterministic hashes of actual delivered source bytes and JSON contracts, exact IDs/pins, with unknown Windows tuple/actor identities/endpoint/ETW parameters explicitly null → BLOCKED.

There is no accepting REAL_WINDOWS backend, external guardian implementation, account provisioning or process launch/kill path. This is the authorized isolated feasibility scaffold, not a native experiment or G4-I2 implementation. The actor's stdout could block without its external supervised drain; it is not independently runnable as accepted evidence.

## R1 restart policy and oracle v2

Policy: **unconditionally invalidate all prior session authority**. Restart creates a new receiver key, 256-bit random epoch and BEFORE/AFTER challenge nonces; it does not load consumed state from JSON. Old receiver is stopped permanently. New incarnation starts RESTART_HOLD: independently completed prior cleanup and a fresh approved bootstrap are prerequisites to fresh admission. Unknown prior authority remains INCOMPLETE.

Both O-14.W.before_replay and O-14.W.after_replay retain IDs but explicitly become oracle v2 in matrix v2. Their offline tests accept a frame, reconstruct a restarted receiver and resend the identical frame at the same monotonic time, only 100ns after capture completion. Rejection comes from invalidated authentication authority, not stale age. Additional tests reauthenticate the old body using the current model key to exercise epoch rejection, and separately test ordinary in-memory duplicates, fresh bootstrap gating and archive non-authority.

This fixes the counterexample at the code/model-design level. No test has been run and no real receiver process has been restarted. R1 remains **PENDING_STATIC_AND_RUNTIME_INDEPENDENT_ACCEPTANCE**, not self-closed. The real transport must use trusted fresh bootstrap/epoch/nonce validation and prove these v2 cases through actual authenticated Windows transport; the FAKE MAC is not prescribed as a replacement for D1.2 OS authentication.

## Cleanup, STOP and timing

Model Q checks every attempt terminal, explicit owned process exits, caller/Job/target-handle authority disposition, guard release, owned trace/endpoint closure, unknown-resource absence and complete drainage from a distinct verifier. Termination requests, creator exit alone, zero Job count or missing return cannot certify Q. Late native targets are accounted; no post-STOP admission/resume. Missed retirement/Q deadline permanently latches INCOMPLETE; later exits do not retroactively pass. No auto-delete exists.

Model fake cleanup facts are caller-supplied test records, not independent OS attestations. A real observer/guardian must provide retained owned handles and independent kernel/guard/trace evidence; it is intentionally unimplemented here. An offline watchdog timeout cannot stop an arbitrary stuck Python thread, so it records the outstanding model worker, refuses further tests and leaves native cleanup uncertified. It has no native process authority to leak.

The real schedule remains 120 + 44×20 = 1000s including case transitions, drainage and evidence; no retries or extra calibration. STOP by t0+4; barrier release immediately at STOP; retirement request by STOP+5; Q or INCOMPLETE by STOP+10. Actual Windows cancellation, causal calibration, event loss, token queries, restart duration and cap performance are NOT PROVEN. Stale specimens are aged in common setup; stale AFTER is captured only after valid BEFORE and independently verified benign Q.

## Validation actually performed

Static checks returned STATIC_OK under ordinary CPython 3.13.15: 13 Python files parsed and compiled without execution, 44 unique pinned case IDs (9+35), 72 authored model tests mapped, and deterministic source/contract hashes generated. See static-checks.json for the exact checks and actual result. These checks compile code objects without executing/importing experiment modules. Git staged diff whitespace and production-scope checks are recorded in git-static-checks.json. Unit tests, offline runner, fixture actor, Windows capability discovery and all real cases remain NOT RUN. No runtime PASS exists in the I0 outcome enum.

The Windows sandbox failed setup refresh; authorized local source reads/writes/static checks used an approval-reviewed PowerShell fallback. This did not grant any experiment execution.

## Dependencies, privileges and blockers

Implemented code uses only CPython stdlib. No dependency has been installed. Python >=3.10 is needed for the delivered annotations/static tooling; a precise CPython build/ABI must still be pinned independently.

Future EXP-B needs a disposable Windows VM, two prepared distinct approved P/C accounts/tokens, protected local endpoint bootstrap, reviewed minimum process query/synchronize and identification TOKEN_QUERY rights, exact actual owner/DACL and approved fixture-only protected roots. No SeDebug/SeImpersonate privilege or token/owner ACL repair fallback is allowed.

Future EXP-A needs separately approved external privileged observer/guardian for the owned NT Kernel Logger, pinned ETW schema/pointer width/QPC/buffer flags/caps and private copied CPython RWH oplock fixture. The probe never receives tracing privileges. No driver or intrusive instrumentation is provided. Real pending causality, stable target identity attribution and bounded actual loss production remain unproven. Trace collision blocks execution without adopting/stopping a foreign trace.

R1: design/code countermeasure and tests authored; offline tests and actual still-fresh process-restart replay evidence plus independent acceptance outstanding.
R2: OPEN, future full-suite O-21 preparer deadline conflict (30+10 vs 20s). Not changed or closed by this 44-case implementation; full suite/85-minute grant remains HOLD.
Cross-host custody, signatures/TLS/key provisioning, host↔VM receipts and archive authentication remain separately unaccepted. Local evidence cannot certify them.

## Proposed execution approval checklist

1. Independently review this exact local implementation commit, manifest hashes, source/ABI, full pinned review and oracle-v2 delta; authorize offline model tests separately if desired. Static checks are not test PASS.
2. Resolve R1 acceptance prerequisites with the reviewer; pin actual receiver restart/bootstrap/epoch invalidation and still-fresh replay recipe for both phases. Actual Windows replay tests remain conditional on a separate scoped grant.
3. Pin exact Windows/CPython build, disposable VM, private roots/fixtures and protected simulation-only boundaries, actor SID/logon/session/birth/image/retained handles, minimal rights and all owned Jobs/duplicates. No owner data.
4. Review/implement the disabled native backends under separate scope: ETW/oplock/independent guardian and real pipe read→identity→reversion serialization, reciprocal actual DACL/instance authentication and failed-reversion external shutdown.
5. Pin ETW schemas/flags/QPC/loss fixture and oplock parameters, trace collision refusal, causal calibration and strict release→OpEnd→native-return accounting. If unavailable, BLOCKED/INCOMPLETE, no substitutions or retries.
6. Approve ordered 44 IDs with replay oracle v2, ≤120s setup/≤20s cases/≤1000s campaign, ≤25MiB logs/≤250MiB total, ≤8 restricted actors + collector + ≤2 separately privileged observer/guardian actors. Include bounded stale AFTER setup and restart/drainage/evidence time.
7. Provide independent emergency STOP/owned cleanup, verified deadlines, exact effect ledgers and evidence custody/redaction/sink checks. Unexpected failure or unresolved authority stops the set; no next case/final AFTER/delete.
8. Issue a separate explicit execution grant for those pinned prerequisites/cases only. This report does not request or authorize full G4, G4-I2, Maya, ToolVault installation, push or merge. Resolve R2 through future full-suite review before any such grant.

**STOP FOR FRIDAY REVIEW.**
