# MAYA TOOLVAULT — NATIVE G4-D1 TEST AND REVIEW PLAN

**STATUS:** DESIGN ONLY / TAKE=0
**BASELINE:** Native 8fcb80945453fe2e538dd86824454bd497d626ef; preflight 506aece42dcd9bd2dad4b8dcdd4296e7ff269bc4; offline ACCEPT 9ba8c5aa838253e8c08551c4a2a6c0e09b308a87.

No test implementation, process fixture, runtime configuration or product change is delivered by D1. Every executable check below is PROPOSED / NOT RUN. Existing accepted results are reference evidence only, not results for a future patch.

## 1. Deterministic offline test harness

Future suite: tools/maya_native/offline_tests/g4_supervisor_checks.py, explicitly invoked with a reviewed ordinary system CPython using -I -S -B -X utf8. The filename deliberately avoids default pytest/unittest test_* discovery. It must not launch Maya/mayapy, import Maya, execute catalog data or use a real library.

Use two layers: injected Win32/filesystem/clock adapters for policy and every state-machine boundary; actual Windows Job/process tests using only the fixed owned_process_fixture.py under ordinary CPython. A typed offline target spec may identify only the exact interpreter/fixture hashes and fixed modes. A runtime Maya target cannot be substituted through --offline, env, renamed file or JSON override.

All filesystem-negative fixtures use an owned temporary tree with a simulated protected profile and unchanged foreign sentinel. Never give a potentially faulty test writer the owner's real production root. A separate dry/read-only check may validate actual protected-root metadata; it must have no write/spawn capability.

Parent pollution is introduced in a disposable test controller process, not persistent/user/machine env. Tests record and compare parent env, simulated protected files and external sentinel identity before/after. No broad process cleanup. Each case has one execution, no automatic retries and no fixed sleeps; phase barriers use events, bounded pipe frames and retained process handles. Controlled virtual time covers state-machine deadlines; real Win32 waits prove actual exit.

Offline safety budgets proposed for the implementation contract: one process topology at a time, <=6 owned helper/fixture processes, <=10 seconds per process case including termination, <=10 minutes total suite, <=25 MiB logs and <=250 MiB fixture/evidence data total. Policy cases use deterministic injected faults, not wall-clock timing assertions. Capability absence is explicit BLOCKED/NOT RUN, never a silent PASS or reduced required count.

## 2. Required offline matrix

All IDs are required; parameterized subcases must be enumerated separately in the evidence ledger. There are 40 required check IDs; that does not imply 40 completed iterations or permit collapsing multiple subcases into one PASS.

| ID | Fixture / fault | Required deterministic outcome | Contract |
|---|---|---|---|
| O-01 | Corrected .mod exact bytes/grammar and relative target files | Only MAYAVERSION token changed; name/version/platform/root/Python/shelf unchanged. Static check does not claim Autodesk parser PASS. | SC-17/20 |
| O-02 | Missing Friday/stage/pins/hash, unsupported host, unauthorized template | No target creation or filesystem write; structured refusal | SC-01 |
| O-03 | Relative and drive-relative evidence path | Refuse before writes | SC-02 |
| O-04 | UNC/network/device/ADS paths | Refuse before writes; no network lookup/write fallback | SC-02 |
| O-05 | Wildcard, dot/dot-dot, trailing-dot/space, NUL and malformed component | Refuse without canonical ambiguity | SC-02 |
| O-06 | Simulated protected root equality, descendant and ancestor overlap | Refuse both containment directions, including case changes | SC-04 |
| O-07 | Safe sibling with similar prefix (profile versus profile-extra) | Component-based result, not raw prefix false positive/negative | SC-04 |
| O-08 | Directory junction/reparse ancestor and reparse leaf | Refuse every tag before write; external sentinel unchanged | SC-03 |
| O-09 | Short-name/alias/case/mount identity collision | Handle identity detects protected alias; unknown identity refuses | SC-03/04 |
| O-10 | Evidence root already exists; exclusive-create collision | No overwrite/reuse; fixture remains unchanged | SC-02/05 |
| O-11 | Component replacement between validation and effect | Held handle prevents replacement or identity recheck refuses; no escape | SC-05 |
| O-12 | Hard-linked preexisting evidence file; attempted cleanup through link | No overwrite or delete of foreign referent | SC-05/18 |
| O-13 | Valid Unicode/space/apostrophe/Cyrillic owned paths | Correct resolution/argv/cwd, no shell interpretation | SC-02/07 |
| O-14 | Unreadable directory/file, unstable hash read, reparse in protected manifest | Explicit incomplete/refusal, not empty/equal PASS; zero target launch | SC-06 |
| O-15 | Empty root versus missing root; file/directory changes; metadata-only JSON duration change | Distinguish root states/real deltas; compare defined fields, not entire JSON bytes | SC-06 |
| O-16 | File/count/byte/time manifest cap exceeded | Bounded INCOMPLETE; preserve partial ledger; no target | SC-06/15 |
| O-17 | Fake writer records all effects while validation/before-snapshot fails | Zero writes before completed validation/snapshot, including failure log | SC-02/06 |
| O-18 | Inherited MAYA_ENV_DIR/SCRIPT/PLUGIN/PACKAGE/SHELF/PYTHONPATH/HOME/STARTUP/USERBASE plus mixed-case variants/proxies | Exact allowlist environment; inherited values absent; duplicates rejected; ordinary-helper global site hooks disabled with -S | SC-07 |
| O-19 | Contaminated inherited PATH/cwd/user identity; legitimate vendor requirement absent | Safe fixed cwd/PATH/token roots; missing reviewed necessity BLOCKED, never wildcard forwarding | SC-07/08 |
| O-20 | Explicit executable with wrong hash/image, renamed CPython/mayapy, argv quoting injection | Refusal; no search-path/shell fallback; offline target cannot become Maya | SC-01/11 |
| O-21 | Ordinary synthetic preparation success, exit failure, invalid/duplicate/oversized JSON, wrong store ID/path/revision | Strict success or fail-closed; direct TEMP child/name requirements preserved; no real library | SC-09 |
| O-22 | R0 target configuration includes ToolVault/store/browser; Native config attempts real-library input | Refuse forbidden stage capabilities | SC-01/09/20 |
| O-23 | Win32 Job creation/configuration/attribute-list failure | No running target; no late assignment or Start-Process fallback | SC-11 |
| O-24 | Suspended fixture enters Job atomically; injected failure after CreateProcess before ResumeThread | Fixture's first-user-code marker absent; owned process exits and handles close | SC-11/13 |
| O-25 | IsProcessInJob/image/controller-identity mismatch before resume | No resume; bounded owned cleanup | SC-10/11 |
| O-26 | Controller dies before target creation, while target suspended, after resume | Independent supervisor/watchdog detect retained-handle exit; no orphan; phase counts retained | SC-10/13 |
| O-27 | Supervisor and watchdog separately killed or suspended before create, after create before resume, while fixture/grandchild runs | Companion/GUI Jobs and independent deadlines terminate assigned tree; both helper handles accounted; external sentinel survives; incomplete evidence declared | SC-12/15 |
| O-28 | Parent controller freezes or closes IPC; either helper freezes; log reader blocked/flooded; target unresponsive | Absolute deadline still fires; main watchdog not blocked on IO/join/EOF | SC-10/14/15 |
| O-29 | Clock advances to deadline during creation/attestation; creation returns after STOP | STOP remains latched, no resume/new launch, late owned result terminated | SC-13 |
| O-30 | Fixture exits early with zero/nonzero code, before expected attestation/phase completion | Exit code and incomplete phase recorded; exit alone not readiness/PASS | SC-15/20 |
| O-31 | Nonresponding graceful close | <=5-second graceful budget then owned Job termination and <=5-second verification; no unbounded wait | SC-14 |
| O-32 | Fixture starts grandchild; helper dies; forbidden breakaway attempt | Descendant ownership/termination proven; no allowed breakaway workaround | SC-12/14 |
| O-33 | Compatible/incompatible inherited host Job, nested accepted-style server Job | Compatible topology works; unsupported/UI-limited chain refuses, without uncontained fallback | SC-12/17 |
| O-34 | Child attempts to retain GUI/companion Job handle; explicit watchdog duplicate and handle-list enumeration | No target inheritance; only bounded watchdog duplicate; supervisor death closes companion Job then final GUI handle; leaked-handle fixture fails gate | SC-12 |
| O-35 | Retained owned handle versus simulated reused PID, foreign listener/process/browser sentinel | Only owned handle targeted; foreign resources unchanged | SC-14/16 |
| O-36 | First target fault plus log/manifest/cleanup fault; crash before final record | Original and cleanup causes preserved; bounded partial evidence INCOMPLETE, no false final PASS | SC-15/19/20 |
| O-37 | Oversized stdout/stderr, invalid UTF-8 frame, embedded path/token/control characters | Bounded drain and structured protocol failure; raw private evidence retained within caps, public redaction | SC-15/19 |
| O-38 | Cleanup root changed/reparse/overlaps source or simulated protected profile | Refuse removal; no auto-delete/restore; retained evidence | SC-05/18 |
| O-39 | Benign owned listener in fixture Job, target termination/restart | Old exact owned endpoint gone; unrelated listener unchanged; cannot adopt old process by port | SC-14/17 |
| O-40 | External broker/browser-surrogate topology with persistent outside-Job sentinel, plus direct inside-Job surrogate | Outside sentinel survives cleanup; persistent inside-Job browser route flagged BLOCKED, never "fixed" with general breakaway | SC-16 |

Actual reparse/short-name capability tests may require host support; privileged changes or Developer Mode toggles are not implied. Use an already capable disposable Windows test environment, or explicitly report the missing subcase and block independent acceptance. The injected model complements actual Win32 tests; it never substitutes for them.

The broker surrogate in O-40 proves policy/ownership handling only. It does not prove the actual installed default browser's ShellExecute/broker behavior. That needs separate authorization and actual-browser evidence before N-1. Similarly, synthetic Job tests do not establish Maya startup or plugin behavior.

## 3. Future implementation regression gates

| Gate | Required evidence / result |
|---|---|
| V-1 Scope/pin | Exactly the seven paths listed in remediation design. Record parent/new implementation SHA and full changed paths. Native launcher/shelf/core/backend/UI/CI/test-policy blobs remain baseline-identical. |
| V-2 Static/source | Correct module token, PowerShell AST parse on declared supported host, helper AST/compile checks with ordinary CPython, restricted operations/imports/CLI/config and no shell/eval/catalog execution. Syntax is not Maya compatibility. |
| V-3 Offline Windows | All O-01…O-40 and enumerated subcases completed with direct artifacts, immutable fixture/hash, retained first failures, no unexplained skip and owned-process/endpoint exit proof. |
| V-4 Offline Linux | Run platform-independent policy/manifest/state tests. Windows Job checks explicitly unavailable; a Linux PASS never substitutes for V-3. Existing accepted platform skip policy unchanged. |
| V-5 Native regression | Run the existing complete tests/test_toolvault_maya_native_launcher.py suite on Windows and Linux with its accepted real-child fixtures. No expected count reduction, changed assertions or runtime test-interpreter override. |
| V-6 Repository regression | Run the existing required ToolVault Python, JS, browser, HTTP and CI-policy gates using the unchanged workflow/required-test ledger. Preserve existing B10/deferred status and first failures; no quarantine or acceptance-threshold edits. |
| V-7 Protected-state/evidence | Test tree/parent env unchanged outside owned outputs, no new global module/shelf registration; manifests and raw/public evidence checked independently. Real profile is not an offline fault fixture. |
| V-8 Independent review | Separate reviewer checks exact candidate SHA and evidence, not an author self-ACCEPT. APPROVED IMPLEMENTATION is still no Maya/mayapy permission. |
| V-9 Runtime handoff | Signed-off review record identifies remaining NOT PROVEN behaviors, host Jobs, browser gate, containment and explicit R0 authorization needs. No merge or main/PR #2 write. |

Run existing regression gates once per reviewed candidate; broaden or repeat only for new changes/failure, preserving original failures. Classify an unrelated baseline failure with evidence and Friday disposition, never relax the gate in this remediation. D1 documentation does not create or trigger a CI run requirement.

## 4. Independent reviewer checklist

The independent reviewer must reconstruct the seven-path diff, module grammar and all environment/path effects; inspect all ctypes signatures/structure sizes/flags, JOB_LIST/HANDLE_LIST, error paths, two-helper/companion-Job last-handle ownership, nested Jobs and cancellation/resume ordering. Challenge every effect before manifest completion and every blocking call after watchdog arming.

Require fault evidence at each lifecycle transition, controller death and helper death, late creation, log deadlock/flood, exit verification and after-manifest failure. Check profile absence versus incomplete enumeration, Windows file identity consistency and source/evidence reparse/hardlink handling. Examine exact argv and Unicode quoting; parent env and startup namespace must not leak.

Review browser and vendor licensing exceptions explicitly. A no-breakaway GUI Job with captured browser is not full Native readiness. No local read-only assertion can establish an unobserved installed-build startup path. Review R0 control fixture hashes and OS containment separately.

A review finding needing an eighth path, product change, broad breakaway, real-library fixture or threshold change stops implementation. Record rejected alternatives and remaining risk; do not silently expand the accepted plan.

## 5. Evidence and outcomes

Each check records ID/subcase, SHA, fixture/env/path identity, injected phase, expected/actual events, retained owned process identity/Job proof, elapsed/budget, exit/listener state and artifact digest. Publication contains only redacted summaries; raw paths/tokens/proprietary bodies stay private.

PASS requires complete direct evidence. FAIL records observed violation. NOT RUN is unstarted. INCOMPLETE marks started but unfinished/capped/lost evidence. NOT PROVEN marks an unobserved runtime behavior. Unsupported essential Windows proof is BLOCKED. Runtime N-1…N-10 remains separate and entirely unexecuted by this plan.

**D1 completed executions: 0. Implementation/regression tests: NOT RUN. Maya/mayapy: 0. No independent ACCEPT issued. STOP FOR FRIDAY REVIEW.**
