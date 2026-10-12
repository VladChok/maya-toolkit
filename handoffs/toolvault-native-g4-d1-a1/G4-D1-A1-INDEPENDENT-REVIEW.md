# ToolVault Native G4-D1 / A1 — Independent design review

**Reviewer:** Independent Codex security reviewer
**Date:** 2026-10-12
**Mode:** REVIEW ONLY / TAKE=0; publication of this report separately authorized
**Verdict:** **FAIL — amend D1 before adopting it as the G4-I2 implementation contract.**

The design makes substantial, appropriate corrections to the preflight problems. Its module change is narrowly scoped; process ownership, explicit environments, containment and runtime evidence are usefully separated. However, its stop/exit protocol does not close the lifetime of outstanding process-creation operations. Three additional contract gaps affect preparation ownership, cross-account evidence and browser preservation. These are design findings, not observed failures of a new implementation.

No P0 finding. Findings: **one P1, three P2, one P3**. No application code was changed or executed, no Maya/mayapy was started, and no production profile, account, ACL, VM or installation was changed. No CI dispatch, PR or merge was performed.

## 1. Pinned sources and exact diff

Repository: [VladChok/maya-toolkit](https://github.com/VladChok/maya-toolkit).

| Purpose | Exact commit |
|---|---|
| Reviewed D1 | 24797e08c53e38743d0f3e7736e20a541a1b31d1 |
| Native implementation / actual D1 parent | 8fcb80945453fe2e538dd86824454bd497d626ef |
| Separate G4 preflight | 506aece42dcd9bd2dad4b8dcdd4296e7ff269bc4 |
| Previously accepted T1/T2 report | 9ba8c5aa838253e8c08551c4a2a6c0e09b308a87 |
| Referenced original architecture/security | 8c8eec798993ae6d998d81f4ff8b61c4e7be4156 |

Read all four D1 documents, identified below:

- **D:** [G4-D1-REMEDIATION-DESIGN.md](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-REMEDIATION-DESIGN.md#L1-L124).
- **S:** [G4-D1-SECURITY-CONTRACT.md](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-SECURITY-CONTRACT.md#L1-L98).
- **T:** [G4-D1-TEST-AND-REVIEW-PLAN.md](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-TEST-AND-REVIEW-PLAN.md#L1-L103).
- **R:** [G4-D1-R0-AUTHORIZATION-PREREQUISITES.md](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-R0-AUTHORIZATION-PREREQUISITES.md#L1-L109).

Read all four preflight reports at their separate pin: [preflight directory](https://github.com/VladChok/maya-toolkit/tree/506aece42dcd9bd2dad4b8dcdd4296e7ff269bc4/handoffs/toolvault-native-g4-preflight). Also inspected the [prior acceptance report](https://github.com/VladChok/maya-toolkit/blob/9ba8c5aa838253e8c08551c4a2a6c0e09b308a87/handoffs/toolvault-native-exp01-a1/NATIVE-EXP-01-A1-INDEPENDENT-REPORT.md), original architecture/security, current module and runner/runbook, Native launcher/JobGuard/identity code, relevant Native process-death tests, and the synthetic preparation entry points/imports. Previous acceptance and architect statements were treated as historical claims, not new executable proof.

**Independently reproduced Git checks:** retrieved the exact commit records and complete, non-truncated recursive Git trees; compared every existing file blob and mode; reconstructed the four added files from the commit patches and compared those additions with the fetched document text.

| D1 change from Native parent | Result |
|---|---|
| R0 prerequisites | Added, 109 lines |
| Remediation design | Added, 124 lines |
| Security contract | Added, 98 lines |
| Test/review plan | Added, 103 lines |
| Total | **4 files; +434 / -0 lines** |
| Existing files | **121 baseline files unchanged; 125 target files** |
| Code/module/runner/workflow changes | **None** |
| Applicable repository AGENTS.md | None found in the complete implementation or D1 tree |

D1 and preflight are **sibling commits**, both directly parented by the Native implementation. A literal preflight-tree → D1-tree comparison adds four D1 files and removes four preflight files; it is not the D1 implementation diff. The preflight remains accessible at its separate pin. No claim that D1 descended from or modified those preflight reports is made.

## 2. Findings and required amendments

### G4-D1-A1-01 / P1 — Exit proof does not retire outstanding creation authority

**Locations:** D §3 lifecycle and late completion, [D:44–59](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-REMEDIATION-DESIGN.md#L44-L59); S SC-10/13/14 and process protocol, [S:40–44](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-SECURITY-CONTRACT.md#L40-L44), [S:74–84](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-SECURITY-CONTRACT.md#L74-L84); T O-26…O-31, [T:51–56](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-TEST-AND-REVIEW-PLAN.md#L51-L56).

The design correctly requires atomic Job assignment, suspended creation, irreversible STOP and termination of a late returned result. It also correctly says TerminateJobObject alone is not final exit evidence. The remaining gap is narrower: **the exit predicate never explicitly includes outstanding creation attempts and the lifetime of the process/thread that can finish them**.

Counterexample to the specified proof:

1. A creation worker has entered a slow CreateProcessW operation; the independent wait loop remains responsive. The call has not yet produced a process handle visible to the supervisor.
2. Controller death or the deadline latches STOP. TerminateJobObject finishes for the currently assigned processes; the observed Job count can be zero while the creation attempt remains unresolved.
3. VERIFY_EXIT lists returned target handles, Job accounting and listener absence. Those observations alone cannot prove that the unresolved call cannot subsequently add a suspended process.
4. A delayed result can arrive after the nominal verification/snapshot boundary; D1 must account for its success or failure and any associated process. The worker will eventually terminate it under D:57, but that promise neither bounds the outstanding call nor justifies the earlier “owned exit” observation. If the worker never returns, the rule depending on its return cannot finish cleanup.

This is an admitted asynchronous interleaving, **not a claim that it was reproduced in Windows or Maya**. An implementation that treats an unresolved spawn as INCOMPLETE and retires its creator would avoid the false proof; D1 must require that behavior explicitly. A live supervisor wait loop with a stuck creation worker is not the same case as a completely frozen supervisor.

Microsoft documents termination of **currently associated** processes. AssignProcessToJobObject also refuses assignment while a job is terminating; this protection must not be omitted from an implementation model. Neither statement, on its own, settles a still-outstanding caller operation or supplies the missing completion predicate. [Assignment semantics](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-assignprocesstojobobject). [TerminateJobObject](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-terminatejobobject). Job assignment at creation and restricted inheritance do not by themselves establish completion of an outstanding caller operation. [Creation attributes](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute).

**Required amendment:** specify a tracked creation-attempt state from before the OS call through final disposal; a stop/resume serialization rule; a bounded escalation that retires the attested creator when an attempt cannot settle; and the ordering of helper termination, final Job-handle lifetime and external verification. “Zero current Job processes” must not settle a session with outstanding creation authority. SNAPSHOT_AFTER/final cleanup success requires all attempts settled or creator-exit evidence plus verified owned exit. Unproved OS completion remains INCOMPLETE; it must not authorize another cell or cleanup.

**Closure test:** extend O-26/O-27/O-29 with barriers before OS entry, while the call is outstanding, after child assignment but before result delivery, and before resume. Keep the call unresolved past the stop budget while the supervisor loop remains alive. Check that no clean-exit/snapshot-complete result is emitted, escalation targets only retained identities, no late result resumes, and no next launch is admitted. Use injected ordering tests and ordinary-CPython Win32 process/handle tests; do not present a fake delayed return as proof of kernel behavior.

### G4-D1-A1-02 / P2 — Synthetic preparation precedes the safety topology

**Locations:** D §3 PREPARE_SYNTHETIC before ARM_WATCHDOG, [D:44–48](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-REMEDIATION-DESIGN.md#L44-L48), and §6, [D:94–98](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-REMEDIATION-DESIGN.md#L94-L98); S helper/preparer policy, [S:64–68](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-SECURITY-CONTRACT.md#L64-L68); T O-21, [T:46–47](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-TEST-AND-REVIEW-PLAN.md#L46-L47).

The Native-stage preparer is an external ordinary-Python operation with exit/JSON validation. The watchdog and its Jobs are armed only afterwards. D1 does not assign this preparer to a bounded ownership topology or say who reaps it when its parent dies during preparation.

**Counterexample:** pause the preparer after its owned store has been created but before output/exit; kill the supervisor/controller. No GUI exists and the described GUI/companion topology has not been armed. A child can remain alive, hold database/files and produce later writes, while GUI-oriented cleanup reports no target. This does not require malicious catalog code or a real library.

O-21 tests exit and output errors, not parent loss, a blocked preparer or creation failure during this earlier phase. R0 skips preparation, so this finding concerns the proposed Native-capable runner, not an R0 store requirement.

**Required amendment:** explicitly cover preparation and its creation/pipe-drain/exit phases with retained ownership, an independently enforced deadline and stop/reap rules before starting it. Either move safety arming earlier and define the additional owned process domain, or specify another reviewed topology. Do not assume ordinary-Python isolation flags are lifecycle containment. Count the preparer in process budgets and prohibit GUI creation until it has exited and its store identity is validated.

**Closure test:** kill/freeze the controller and preparation owner at start, during store creation and before final output; inject blocked output and a never-returning preparation operation. Require bounded owned stop, retained partial evidence, no GUI, and no writes after verified completion.

### G4-D1-A1-03 / P2 — Snapshot authority conflicts with the dedicated-account boundary

**Locations:** D lifecycle SNAPSHOT_BEFORE and owner roots, [D:44–46](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-REMEDIATION-DESIGN.md#L44-L46), [D:65–73](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-REMEDIATION-DESIGN.md#L65-L73); S manifest/read-error and CreateProcessW rules, [S:36–38](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-SECURITY-CONTRACT.md#L36-L38), [S:54–58](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-SECURITY-CONTRACT.md#L54-L58), [S:74–76](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-SECURITY-CONTRACT.md#L74-L76); R A-04/A-08 and dedicated-account option, [R:23–29](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-R0-AUTHORIZATION-PREREQUISITES.md#L23-L29), [R:37–45](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-R0-AUTHORIZATION-PREREQUISITES.md#L37-L45).

D1 requires the helper to read complete protected-profile manifests before owned writes; a real-profile read error refuses the run. The dedicated account must simultaneously be unable to read the owner's profile. Supplying owner paths from an external controller does not supply a manifest-reading security context.

**Counterexample:** existing ACLs correctly deny the probe account owner-profile reads. Run the helper in that account: SNAPSHOT_BEFORE fails. Run it in the owner account to obtain the manifest: its direct CreateProcessW target uses the caller's security context, violating the required account boundary. Changing USERPROFILE/env is not a token transition. [Microsoft CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw).

This is an **unresolved role/protocol contract**, not proof that separate-account operation is impossible. R A-08 anticipates external manifests, but D1 never defines how that observer's evidence satisfies the helper's mandatory state. A VM likewise needs explicit host-versus-guest root namespaces; a host path missing in the guest is not proof of host-profile absence or equality.

**Required amendment:** define the trusted read-only external manifest collector, probe-token supervisor and evidence handoff, including session/host/root identity, freshness, digest binding and failure handling. Specify which actor performs each before/after capture and which paths are intentionally inaccessible/unexposed to the probe. Do not accept access denied as an empty manifest, and do not solve the conflict by granting the probe owner access. Clarify S:92's “any protected-path access/write” to distinguish authorized observer reads and vetted installation reads from forbidden probe access; the present wording is broader than the approved startup model.

**Closure test:** use simulated protected roots and distinct collector/probe capabilities. Demonstrate that valid collector evidence can precede launch while the probe is denied those roots; stale/wrong-host/wrong-root/missing collector evidence refuses launch. A denied probe read must never become a Missing/equal-PASS owner manifest. The actual account/VM setup and OS access proof remain separately authorized runtime prerequisites.

### G4-D1-A1-04 / P2 — Browser gate proves a route once, not across later dispatch

**Locations:** D §7, [D:100–106](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-REMEDIATION-DESIGN.md#L100-L106); S SC-16, [S:46–46](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-SECURITY-CONTRACT.md#L46-L46); T O-40 and its limit, [T:65–69](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-TEST-AND-REVIEW-PLAN.md#L65-L69); R post-R0 gate, [R:105–107](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-R0-AUTHORIZATION-PREREQUISITES.md#L105-L107). Unchanged [launcher _open_browser/_focus](https://github.com/VladChok/maya-toolkit/blob/8fcb80945453fe2e538dd86824454bd497d626ef/toolvault/maya_native/launcher.py#L246-L263) dispatches again after debounce.

Recognizing the browser/Job conflict and refusing general breakaway is correct. However, “already-running external browser” is presented as an admissible proof before N-1 without requiring that the approved route remain safe when that browser exits before a later call.

**Counterexample:** the external-browser surrogate is alive outside the Job and O-40 passes. It then exits normally. A subsequent N-5 dispatch takes a cold-start route that creates a persistent descendant inside the GUI Job. Cleanup either kills that browser, violating browser ownership, or cannot perform required Job termination. This is a conditional route counterexample, not a claim about the installed browser's observed behavior.

A process already associated with a Job cannot simply be detached later; testing membership after opening the browser cannot undo capture. [Microsoft Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects).

**Required amendment:** require a dispatch route whose external ownership/fail-closed property holds when the prior browser/broker disappears and for every later open/focus call. A pre-dispatch liveness check alone also has a race. Keep all Native stages disabled if that property cannot be established without changing the accepted launcher or seven-file boundary. R0-only capability can remain separately defined. No broad breakaway or silent product change is an acceptable closure.

**Closure test:** expand O-40 to warm and cold dispatch, external-process death between gate and dispatch, and repeated dispatch after debounce. An outside broker must either create only outside-owned browser state or refuse safely when unavailable; an inside-Job persistent route remains BLOCKED. Actual default-browser behavior still needs separately authorized evidence.

### G4-D1-A1-05 / P3 — Mandatory subcase inventory is not yet closed

**Locations:** T §1/§2 and V-3, [T:12–22](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-TEST-AND-REVIEW-PLAN.md#L12-L22), [T:51–69](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-TEST-AND-REVIEW-PLAN.md#L51-L69), [T:75–83](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-TEST-AND-REVIEW-PLAN.md#L75-L83), [T:97–101](https://github.com/VladChok/maya-toolkit/blob/24797e08c53e38743d0f3e7736e20a541a1b31d1/handoffs/toolvault-native-g4-d1/G4-D1-TEST-AND-REVIEW-PLAN.md#L97-L101).

All 40 O IDs exist exactly once, and the plan explicitly forbids collapsing subcases. That is a good rule. However, no authoritative expanded subcase list or machine-checkable expected set is supplied. O-26/O-27/O-29 combine actor, fault, phase and timing; O-08/O-09 depend on host capabilities.

**False-PASS risk:** a ledger can contain 40 PASS rows and enumerate only the author's selected subcases, while omitting an outstanding-call timing or a helper/phase combination. Counting defined IDs and self-reported subcases cannot discover that omission.

**Required amendment:** freeze the finite expected case identities, execution layer and applicable host capabilities in the implementation contract/schema before tests are accepted. Validate missing/duplicate/unexpected records against that set; required unsupported real-Windows cases stay BLOCKED. Add the cases required by findings 01–04. Do not invent a universal total for all possible reparse tags.

**Closure test:** delete a required subcase, duplicate one, substitute an injected result for required Win32 evidence, and supply an unknown ID. Each report must fail completeness validation. This is P3 independently; it does not account for the overall FAIL by itself.

## 3. Contract coverage matrix

“Design adequate” below means the stated obligation is coherent at design level, subject to implementation review. It never means executable PASS. Test links are proposed coverage, not results.

| Contract | Proposed O coverage | Independent disposition |
|---|---|---|
| SC-01 | O-02/20/22 | Design adequate; human authorization cannot be manufactured by a template |
| SC-02 | O-03/04/05/10/13/17 | Design adequate; actual filesystem cases required |
| SC-03 | O-08/09 | Design adequate; no-follow ancestor handling and unavailable capabilities must fail closed |
| SC-04 | O-06/07/09 | Path containment coherent; collector/root namespace needs finding 03 |
| SC-05 | O-10/11/12/38 | Design adequate within stated non-malicious-same-user model |
| SC-06 | O-14/15/16/17 | Manifest oracle sound; actor/authority gap in finding 03 |
| SC-07 | O-13/18/19 | Explicit environment/cwd coherent; not token isolation |
| SC-08 | O-19 + R A-04/A-05 | Offline env proof insufficient by design; finding 03 |
| SC-09 | O-21/22 | Synthetic source boundary coherent; preparer lifecycle missing, finding 02 |
| SC-10 | O-25/26/28 | Separate process/watchdog appropriate; outstanding creator gap, finding 01 |
| SC-11 | O-20/23/24/25 | Atomic Job + suspended attestation supported in principle; pending-call proof still required |
| SC-12 | O-27/32/33/34 | Two GUI handles + supervisor-owned companion is plausible after arming; real fault tests required |
| SC-13 | O-24/26/29 | Incomplete stop/creator/exit ordering, finding 01 |
| SC-14 | O-28/31/32/35/39 | Bounded waits and retained identities correct; cannot equate timeout with exit, finding 01 |
| SC-15 | O-16/27/28/30/36/37 | Evidence-loss rules coherent; complete-exit predicate needs finding 01 |
| SC-16 | O-35/40 | Lifetime of browser-route proof incomplete, finding 04 |
| SC-17 | O-01/33/39 + V-5/V-6 | Baseline blobs unchanged; future regression evidence NOT RUN |
| SC-18 | O-12/38 | Retention/no automatic restore coherent |
| SC-19 | O-36/37 | Private raw/redacted public policy coherent |
| SC-20 | O-01/22/30/36 + V-8/V-9 | Correctly separates static/offline/Maya proof; retain strict completeness |

All O definitions were examined. Additional oracle assessment by contiguous groups, covering O-01…O-40 exactly once:

| IDs | Assessment |
|---|---|
| O-01 | Exact-token regression useful; cannot prove Maya parser |
| O-02…O-07 | Negative authorization/path cases plus valid prefix-sibling control prevent trivial reject-everything success |
| O-08…O-13 | Identity/reparse/race/hardlink and valid Unicode cases relevant; retain real capability evidence, not only mocks |
| O-14…O-17 | Missing versus empty, unstable/error/capped manifests and zero-before-write oracle appropriate; extend for collector role |
| O-18…O-20 | Environment/identity/executable negatives relevant; pin ordinary interpreter and supported host |
| O-21…O-22 | Preparation result/stage restrictions useful; missing lifecycle failures in finding 02 |
| O-23…O-25 | Creation/attestation failures and no-first-user-code marker useful; not complete creator-retirement evidence |
| O-26…O-29 | Essential actor/phase/deadline cases; strengthen for finding 01 and closed subcase inventory |
| O-30…O-31 | Early exit is not readiness; stop deadlines include verification; no OS guarantee of successful termination within five seconds |
| O-32…O-34 | Nested Jobs, inheritance, grandchild and last-handle controls relevant; GUI fixture mode must differ from hidden Native child mode |
| O-35…O-39 | Foreign identities, first failures, logs, cleanup and listener preservation have meaningful negative oracles |
| O-40 | Correctly distinguishes surrogate from real browser; missing route-lifetime failure in finding 04 |

### V-1…V-9

| Gate | Review assessment |
|---|---|
| V-1 | Exact seven future paths specified; no product/CI/test-policy edits allowed |
| V-2 | Appropriate AST/ABI/flags/config review; supported OS/CPython/PowerShell tuple must be pinned before execution |
| V-3 | Real Windows evidence mandatory; needs findings 01–05 reflected in expected cases |
| V-4 | Linux policy evidence correctly cannot replace Windows proof |
| V-5 | Full unchanged Native suite on both platforms required; prior report is not a rerun |
| V-6 | Existing repository gates preserved; no waiver/quarantine or unrelated failure relabeling |
| V-7 | Simulated protected fixtures for faults and real read-only inspection are correctly separated |
| V-8 | Independent candidate review required; no self-ACCEPT |
| V-9 | Runtime/containment/browser unknowns and further authorization remain explicit |

## 4. Independent validation and OS limits

### Mechanically reproduced, read-only

- Parsed normative table definitions: **SC 20/20 unique**, **O 40/40 unique**, **V 9/9 unique**, and **R prerequisites A 10/10 unique**. Each expected numeric range is complete.
- Parsed the O-table SC references, including slash-compressed references. Every referenced SC exists; every SC has at least one O-table reference. This is syntactic coverage, not proof of adequate tests.
- Checked the seven-path proposal: **three existing paths to modify, four new paths to add**. These changes are not present in D1.
- Verified commit ancestry, all file blob/mode identities, added-document patches and counts as recorded in §1.
- Read the accepted Native JobGuard implementation: kill-on-close, JOB_LIST/HANDLE_LIST, suspended creation and membership-before-resume exist in the baseline. Its NO_WINDOW/hidden behavior is a reason to keep the proposed visible GUI adapter separate. Relevant source: [WindowsChild creation](https://github.com/VladChok/maya-toolkit/blob/8fcb80945453fe2e538dd86824454bd497d626ef/toolvault/maya_native/jobguard.py#L121-L175).
- Read the existing suspended-child parent-death test. It kills the parent **after** the child handle/membership have been returned to the test barrier; it does not prove controller death while a new GUI CreateProcessW call is unresolved. [existing suspended-child test](https://github.com/VladChok/maya-toolkit/blob/8fcb80945453fe2e538dd86824454bd497d626ef/tests/test_toolvault_maya_native_launcher.py#L492-L536).

These checks ran as connector/tree/text comparisons and in-memory JavaScript analysis. They were not a local git command, Windows fault campaign or future offline suite. **Windows process/Job tests, PowerShell execution, Native regression reruns, Linux regression reruns, browser dispatch, Maya and mayapy: NOT RUN.** No dependency installation.

### Supported conclusions from primary documentation

- JOB_LIST supports assignment during creation on Windows 10+/Server 2016+. HANDLE_LIST requires inheritable listed handles and bInheritHandles=TRUE; Job handles must be kept out of that inheritance list. Attribute storage must remain valid through its documented lifetime. [Microsoft attributes](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute).
- The proposed companion topology correctly addresses the ordinary post-arming last-handle problem in principle: supervisor death closes its companion Job, watchdog termination releases the second GUI handle. The final GUI-handle closure matters; one surviving duplicate defeats that mechanism. This is a static topology assessment, not measured closure timing. [Microsoft Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects).
- Nested Jobs require a valid hierarchy and compatible restrictions; child processes inherit the parent's Job chain. The unchanged Native child Job is not intrinsically incompatible with a no-breakaway outer GUI Job. Actual host chains, GUI behavior and browser behavior still require testing. [Microsoft nested Jobs](https://learn.microsoft.com/en-us/windows/win32/procthread/nested-jobs).
- No-breakaway Jobs are process-lifecycle control, not universal containment of work delegated to external brokers/services. Owner filesystem/network/token boundaries still need the separate OS design. [Microsoft Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects).
- MAYAVERSION is the documented module condition. The single-token correction is justified; actual Autodesk parsing, shelf loading and paths remain unproved. [Autodesk module syntax](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-DEVHELP/files/Distributing-Maya-Plug-ins/DistributingUsingModules/Maya_DEVHELP_Distributing_Maya_Plug_ins_DistributingUsingModules_ModuleDescriptionFiles_html.html).
- Ordinary CPython -S disables automatic site initialization. This supports the helper bootstrap policy only, not suppression of Maya startup code. [Python command line](https://docs.python.org/3.13/using/cmdline.html#cmdoption-S).

## 5. R0 and seven-file feasibility

The **four-cell R0 plan is sound as a proposed causal test**: C-00 establishes both positive controls, C-10 and C-01 distinguish the switches, C-11 checks their combination. Independent plugin preparation avoids making autoload conditional on Python userSetup. MEL remains a separate observation. First-failure STOP, fresh profiles, bounded completion and no extrapolation to future triggers are appropriate.

A-01…A-10 are real prerequisites, not boxes satisfied by this report. Startup-completion signal, exact canaries, monitor coverage from process creation, disposable installation/host mapping, licensing and vendor exceptions remain unresolved by design and require the later R0 packet. Monitor loss/cap or invalid positive controls cannot yield PASS. Four starts are a proposal; no R0 expansion or execution is authorized here.

The stated seven files are a plausible boundary for a corrected external supervisor, schema, fixed fixtures, runner/runbook and module token. Findings 01–03 can be addressed in those proposed components without product edits, but their topology and evidence rules must be settled before delegating implementation. This review does not prescribe an eighth file.

The browser is the important conditional boundary: if durable outside-Job dispatch cannot be proven with the unchanged launcher and approved environment, full Native G4 cannot be delivered within this write-set. Keep it BLOCKED and seek a separate architecture decision. R0 scripts, monitoring/setup and approval records remain later separately reviewed artifacts, as D1 explicitly states; the seven files alone are not a complete executable R0 campaign.

## 6. Evidence limits and readiness decision

Private preflight raw manifests, installed binaries/startup sources, actual process tokens/ACLs and the real default-browser route were not independently re-measured. Their report descriptions do not establish runtime PASS. The old Native acceptance report was inspected as prior evidence, not used to accept the new GUI supervisor.

The surviving assumptions are actual Job/handle/ABI behavior on the selected Windows host, all fault timing cases, effective filesystem/account boundaries, installed Maya startup ordering, canary discovery, the completion observer, nested Native execution and browser dispatch. Complete host failure or simultaneous loss of every monitor remains the explicitly stated residual risk; evidence loss must remain INCOMPLETE.

**Implementation readiness: reject adoption of D1 as the final G4-I2 contract at this pin.** Resolve P1 finding 01 and P2 findings 02–04 in the contract and test oracles; freeze the subcase evidence set for finding 05. Then submit the corrected exact pin for independent review and Friday's bounded implementation decision.

This is a design **FAIL**, not a rejection merely because Maya has not been run. The positive module/path/environment/R0 portions can be retained. This report grants no implementation, R0, full G4, CI dispatch or merge authorization.

**STOP FOR FRIDAY ACCEPTANCE.**
