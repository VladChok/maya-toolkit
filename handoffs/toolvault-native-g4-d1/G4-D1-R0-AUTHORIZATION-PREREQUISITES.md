# MAYA TOOLVAULT — NATIVE G4-D1 R0 AUTHORIZATION PREREQUISITES

**D1.2 AMENDMENT (2026-10-13):** DESIGN ONLY / TAKE=0. Exact parent: 89a48a5e181286631bb0f7a492bc7922455fa045; original D1: 24797e08c53e38743d0f3e7736e20a541a1b31d1. The complete [A2 independent FAIL report @ 1cdcc09d21f8d8387c8f3e5717ae65a164e8937c](https://github.com/VladChok/maya-toolkit/blob/1cdcc09d21f8d8387c8f3e5717ae65a164e8937c/handoffs/toolvault-native-g4-d1-1-a2/G4-D1.1-A2-INDEPENDENT-REVIEW.md) was read before editing. Only A2-01/P2 and A2-02/P2 are amended. Both remain PENDING_RENEWED_INDEPENDENT_REVIEW_AND_FRIDAY_ACCEPTANCE. D1.2 supersedes conflicting observer, receipt-authentication and process-case timing wording below; all other D1.1 controls remain binding. No proposed case has been executed. Privileged observer preparation, changed diagnostic budgets and cross-host authentication require separate FRIDAY approval; this document grants none.

**D1.1 AMENDMENT:** DESIGN ONLY / TAKE=0. Exact parent: 24797e08c53e38743d0f3e7736e20a541a1b31d1. The complete [independent FAIL report @ b1c0480be9c75265dc9f5d8053bb0fb10ca3e666](https://github.com/VladChok/maya-toolkit/blob/b1c0480be9c75265dc9f5d8053bb0fb10ca3e666/handoffs/toolvault-native-g4-d1-a1/G4-D1-A1-INDEPENDENT-REVIEW.md) was read before editing. All five findings remain PENDING_RENEWED_INDEPENDENT_ASSESSMENT. This amendment supersedes conflicting D1 lifecycle/authority wording; sound controls remain binding. No implementation, process/runtime tests, Maya/mayapy, CI dispatch, merge or runtime authorization.

**STATUS:** DESIGN ONLY / TAKE=0; R0 NOT AUTHORIZED
**BASELINE:** Native 8fcb80945453fe2e538dd86824454bd497d626ef; preflight 506aece42dcd9bd2dad4b8dcdd4296e7ff269bc4; independent offline ACCEPT 9ba8c5aa838253e8c08551c4a2a6c0e09b308a87.

## 1. Review of the preflight proposal

The preflight correctly identifies that MAYA_APP_DIR/env labels and installed-source markers cannot prove Maya startup isolation. A disposable OS boundary is necessary before measuring unknown startup behavior. It also correctly requires positive canaries: marker absence alone is not suppression evidence.

Refinement: two starts with both switches absent versus both present establish only the combined configuration. They can conflate Python setup and plugin autoload behavior. For independently attributable evidence for each switch, propose a four-cell, fresh-profile matrix below. This is a new request for review, not an approved increase in runtime limits, retry policy or acceptance thresholds. If Friday authorizes only two cells, report the combined result and leave individual-switch behavior NOT PROVEN.

R0 does not use ToolVault, a store, native server, browser, real catalog or scene. Corrected module compatibility is a later module probe. No mayapy invocation is needed in R0, including --version/-help or Python compatibility tests.

## 2. Mandatory authorization packet

Every row is a prerequisite. Current status means status at D1, not a future implementation result.

| ID | Required before any R0 Maya start | Current status |
|---|---|---|
| A-01 | Renewed independent D1.1 assessment followed by Friday acceptance, then a separate bounded implementation scope | NOT AUTHORIZED |
| A-02 | Future seven-path candidate independently accepted with V-1…V-8 and the frozen I/W inventory, creator/preparer authority and collector/probe evidence | NOT IMPLEMENTED / NOT PROVEN |
| A-03 | Friday issues an explicit R0 contract resolving the runbook's "STOP before startup if unproven" gate, naming cells, account/VM, exe/hash, fixture hashes, budgets and STOP operator | NOT AUTHORIZED |
| A-04 | Verified disposable containment, owner data inaccessible, production installation protected, vendor licensing lawful/valid, no host production ACL/profile changes | NOT PROVEN |
| A-05 | Read-only vetted Maya/core/plugin/module/package/Python startup view; all necessary third-party startup inputs enumerated or removed only inside disposable copy | NOT PROVEN |
| A-06 | Token-consistent isolated environment/cwd, approved vendor necessities, actual controller/Job/watchdog topology and no uncontrolled writes/breakaway | NOT PROVEN |
| A-07 | Exact reviewed independent canaries and bootstrap/completion observation, with no ToolVault/catalog/library capability | NOT PREPARED / NOT PROVEN |
| A-08 | Trusted external collector fresh authenticated BEFORE/AFTER receipts, distinct token/root namespaces, Q certificate and monitoring; probe never reads owner profile | NOT PREPARED FOR R0 |
| A-09 | Benign rehearsal proves controller/supervisor/watchdog/creator failure, outstanding native calls and retirement, owned verification and next-cell inhibition in the exact host | NOT RUN |
| A-10 | Human STOP operator, verified handles, retained first-failure evidence, post-stop audit and no automatic production restore | PLAN ONLY |

The old offline ACCEPT is not A-02; G4 preflight equality is not A-08 at runtime; a configuration flag/template cannot satisfy A-03. Missing any essential row leaves R0 BLOCKED.

Installed identity from preflight: E:\apps\Maya_2026\Maya2026\bin\maya.exe, PE version 26.3.0.3310, SHA-256 681191b037059d8c2dd824d8d94584aa3c60051ac6ab50311dd36b3c41989e95. mayapy.exe PE version 26.3.0.3310, hash 26379ed42b138fd9d82d8f0176930a8f2c28db4b8bf8b5ee5f6dd0e57750ba0c. These are reference file pins, not runtime version proof. Any changed binary needs new review.

## 3. Disposable VM versus account

**Preferred: disposable VM.** It contains a reviewed equivalent Maya 2026 build/install and valid licensing; production owner disks/profile/library, host shared folders, drive/clipboard redirection and browser profile are not mounted/exposed. No write-capable connection back to the owner's install or workspace. Transfer only hash-verified reviewed code/fixtures, then verify hashes inside. A disposable installation is permitted only by the later setup contract, not D1.

Protect installed source/executables read-only to the probe; place allowed cache/licensing/profile/temp outputs on explicitly reviewed disposable writable paths. OS/vendor service writes remain inside the VM and are recorded separately from process-owned writes. A driver/service installation or licensing/activation change needs its own approval.

A VM result proves its guest build and containment, not every route in the owner's host installation. Map build/source/module/package differences explicitly. A guest with omitted shared modules cannot be called host startup PASS. Moving to the owner's host requires a further reviewed boundary/probe contract; do not transplant VM readiness onto it.

**Alternative: dedicated ordinary Windows account on the host.** Account separation alone is insufficient: shared packages, globally writable plugin/cache paths, Documents redirects, disks and vendor services can cross it. Verify effective token/SID, no owner/group/admin privileges enabling protected access, owner Documents/profile/library unreadability, no writable production install/shared targets and no unreviewed shared startup code. Never obtain this by changing production ACLs, uninstalling plugins or renaming owner directories.

Use existing access controls and nondestructive effective-access/handle checks. Do not attempt a "negative write" to the real owner profile: a mistakenly permitted test would itself violate the contract. If existing controls cannot prove the boundary without production modifications, select a separately approved VM or stay BLOCKED. Do not claim a Job or env substitution supplies account isolation.

Creation/removal of accounts/VMs, snapshots, mounts, ACLs, licensing, network policy/adapter changes and monitoring-tool installation are NOT authorized by D1. No setup action is performed now.

## 4. Canaries and independent startup observation

Prepare and independently review fixed data/code artifacts with exact hashes inside the disposable session:

- Python userSetup canary: at the expected isolated version scripts location; one synchronous, bounded marker/event write to an exact owned path. No imports of owner modules, library/candidate code, ToolVault or network.
- Benign Python plugin canary: fixed approved name/path; only minimal registration/unregistration and owned marker/events. Autoload configuration is an exact reviewed isolated pluginPrefs fixture, independent of Python userSetup. Never copy production pluginPrefs or change a global plugin setting.
- MEL userSetup canary: harmless owned marker/event solely for observing MEL behavior. Never assume the Python skip switch suppresses it.
- Bootstrap/completion observer: fixed reviewed -command/bootstrap code independent of userSetup/plugin canaries. Record startup-stage provenance and actual completion through a reviewed installed-build signal; no arbitrary sleeps, "two idle frames", label-based readiness or unlimited wait.
- External OS monitor: records process-owned image/file/registry/network access and writes from creation through verified exit, including helper/descendants; owner profile access denied/unexposed. No commandPort or remote-control/network endpoint is added.

Control code may import only necessary Maya APIs and the fixed reviewed control module. It executes no catalog source. Instrumentation is an explicit exception to measuring startup, not a relaxation of the Native no-library/no-dynamic-code boundary. Fixed bootstrap command/code must not interpolate data/user strings or reside on an uncontrolled PYTHONPATH. Monitor capability gaps or missed early events make the target INCOMPLETE.

## 5. Four-cell proposal and causal limits

Each cell uses a fresh isolated profile with equivalent verified fixtures; no state carries forward. Plugin autoload is prepared independently from Python userSetup so its behavior is not caused by that canary.

| Cell | MAYA_SKIP_USERSETUP_PY | -noAutoloadPlugins | Required Python canary | Required plugin canary |
|---|---|---|---|---|
| C-00 positive controls | Key absent | Flag absent | Marker and invocation present | Loaded-plugin identity and marker/invocation present |
| C-10 Python-only suppression | Key present, value 1 | Flag absent | No invocation/marker | Plugin still loads with positive evidence |
| C-01 plugin-only suppression | Key absent | Flag present | Python still executes with positive evidence | Plugin not loaded; no invocation/marker |
| C-11 combined configuration | Key present, value 1 | Flag present | No invocation/marker | Not loaded; no invocation/marker |

Record MEL canary separately in every cell and explain changes rather than classify Python skip as universal startup suppression. Bundled default plugins are distinguished from the benign autoload fixture; a default plugin's presence alone is not failure of the autoload switch.

C-00 must positively establish fixture discoverability first. No negative cell starts after an invalid positive control. Any first unexpected result stops the sequence for review; the remaining cells are NOT RUN. Do not retry cells through failures or replace controls mid-run. Absence is judged only after independently observed startup completion and through the entire recorded bounded startup/stop interval. No claim covers unexercised future/deferred triggers.

The four cells help separate switch effects; they do not prove absence of all startup code. Actual source/import/package/path provenance, OS access/write boundary and all A prerequisites remain required. Unknown or inconsistent startup ordering is INCOMPLETE, not a reason to wait indefinitely.

## 6. Proposed resource and evidence limits

These limits need explicit Friday approval; they are not already-authorized runtime budgets.

| Resource | Proposed R0 bound |
|---|---|
| Starts/concurrency | Four named cells maximum; one GUI at a time; zero retries; no ToolVault/server/browser/mayapy |
| GUI execution | <=120 seconds from creation attempt per cell; total hard window <=130 seconds including <=5 seconds graceful stop + <=5 seconds exit verification |
| GUI total | <=520 seconds for four cells; preparation/manifest phases separately bounded below |
| Profile snapshots | <=50,000 files, <=2 GiB hashed, <=120 seconds per full capture; any cap/read/identity failure refuses or marks INCOMPLETE |
| Logs/trace | <=25 MiB raw log and <=250 MiB trace per cell; monitor/report cap cannot block watchdog |
| Disposable resource budget | Dedicated VM/account disk/RAM/process limits must be named and approved before start; do not infer them from a 120-second clock or impose an unreviewed low Maya memory limit |
| Evidence retention | Retain first-failure logs/frames/manifests/trace; private raw data, redacted digest-linked public report; no automatic delete or crash dump publication |
| Human/OS side effects | No scene save, production profile/install modification, network adapter change, real-library intake or additional vendor startup installation |

New synthetic process tests prove limits offline; actual Maya may fail/timeout within them. That produces FAIL/INCOMPLETE, not an automatic budget extension or product acceptance change. Full N-1…N-10 budgets are a separate authorization question and are not supplied by this R0 envelope.

## 7. Required observed evidence and STOP

Record actual GUI about/API/build, sys.version/sys.executable, internalVar userAppDir/userPrefDir/userScriptDir, effective Maya.env/module/script/shelf/plugin/package paths, sys.path/user-site state, module resolutions and loaded-plugin provenance. Hash reviewed startup sources and control artifacts; do not publish proprietary bodies. Observe shelf-save/preference/log/temp destinations and OS access/write events. A status label is insufficient.

Required invariant: all observed script/module/package activity is in the reviewed disposable code set; no owner profile/library read, script execution or write; no production install/shared-source write; no unexpected process/endpoint; complete owned exit and evidence. Record vendor/system processes separately; do not silently declare them owned or terminate a licensing service.

STOP immediately for failed canary control, unexpected execution/path/write, changed hash/pin, failed OS boundary, missing Job/watchdog, hang/deadline, source-library need, missing evidence or cleanup. Stop only the attested owned GUI Job/children, preserve originals and after evidence, and report remaining targets NOT RUN. Unfinished cleanup is INCOMPLETE and blocks next cell. No auto-restore of owner prefs.

## 8. Handoff after R0

Friday independently reviews the combined and individual-switch results, path/access/write evidence and guest/host applicability. R0 PASS establishes only that reviewed startup envelope. It does not establish .mod parsing, shelf integration, Maya quit/scriptJob semantics, Native server identity, real browser dispatch, Unicode integration or abnormal Native restart cleanup.

Before N-1: separately authorize the corrected module/shelf probe, nested-Job and actual browser-outside-Job gate, then the full unchanged N-1…N-10 matrix including hostile-name data-only preparation. The external user browser is never killed; if containment and browser dispatch conflict, stay BLOCKED and request architecture review rather than general breakaway or launcher edits.

**R0 starts in D1.1: 0. Maya/mayapy execution: 0. No R0 authorization or runtime PASS. STOP FOR INDEPENDENT REVIEW AND FRIDAY ACCEPTANCE.**

## 9. D1.1 authority prerequisites and lifecycle amendment

The A1 report at b1c0480be9c75265dc9f5d8053bb0fb10ca3e666 is a FAIL finding source, not an implementation or runtime acceptance. Every proposed closure remains pending independent reassessment/Friday. The original seven-file future path boundary is unchanged; SC-01…20, O-01…40 and V-1…9 are retained.

### Collector/probe boundary before each cell

Trusted external collector runs under an approved owner-read security context on the actual owner host; restricted controller/supervisor/watchdog/creators/GUI run under the disposable SID/VM context. They may use different modes of the same reviewed helper file, but not one borrowed token. Collector performs approved root snapshots only, never GUI/preparer creation, arbitrary-root service or token/owner-handle transfer.

Record collector SID/process identity/code hash, probe SID/host/guest identity, protected-root volume/directory identities and host↔guest namespace mapping. Vetted installation/source reads are allowed; owner profile/library access by probe is forbidden. Guest denial/unexposed root is not an empty/missing host manifest. No production ACL changes to make the probe a collector.

For C-00, C-10, C-01 and C-11 independently: collector BEFORE is complete, one-use fresh within 30 seconds on its clock and bound to cell/session/epoch/pins/root-set/probe token/digest/authenticated channel. Probe consumes metadata only, with <=5-second verified wall-clock skew if cross-host freshness uses wall time. No raw owner manifest transferred to probe and no launch/session write without valid receipt. Stale/wrong host/root/SID/nonce/digest/completeness is refusal.

After each cell, require authority quiescence Q before requesting final collector AFTER; bind it to BEFORE and Q digest with a fresh capture begun within 30 seconds of verified Q delivery. External collector alone compares complete ledgers. Collector denial is INCOMPLETE; expected probe denial proves boundary only. Hash equality does not prove absence of transient/reverted writes: external access/write monitoring remains essential.

### Outstanding calls and emergency ordering

Every runner/helper/creator/GUI creation attempt has a registered identity before OS entry and a retained caller identity. All admission/resume rights belong to the session epoch. STOP revokes new admission, but an already admitted call can remain outstanding or return late. Current Job zero/process timeout cannot retire that authority.

Use per-attempt creators and independently armed watchdog/Creator/GUI Jobs before creation; only supervisor resumes after creator exit/outcome settlement. At STOP retire the attested caller and stop its owned domain by fixed deadlines, verify caller exit plus every assigned/late target/Job/endpoint and guard closure. If native completion is opaque, report INCOMPLETE even after creator death. Never run the next cell, reuse store, delete evidence or report final preservation while unresolved. Diagnostic NOT_FINAL snapshots are permitted only as observations.

The <=130-second per-cell envelope remains proposed: <=120-second execution plus <=10-second stop/retirement/verification, with retirement requested by STOP+5 seconds and evidence complete by STOP+10 or INCOMPLETE. This bounds attempted escalation; it does not guarantee OS process termination. No automatic extension/retry. Creator/collector/monitor resource budgets and exact existing host capabilities need explicit approval; D1.2's proposed <=85-minute offline inventory budget is separately unapproved and is not an R0 execution allowance.

Synthetic preparer is not used in R0. Nevertheless the future Native-capable candidate must demonstrate ownership before preparer creation, <=30-second preparation plus <=10-second stop envelope, strict output/store seal and no GUI until complete. No R0-only omission can self-accept the preparer gap.

### Browser proof after R0

R0 remains no-browser/no-ToolVault. Before Native activation, the actual route must satisfy all eight frozen O-40.R identities plus structural outside-Job/fail-closed analysis: warm/cold, browser/broker/both death, race between gate and dispatch, repeated post-debounce open and focus. A warm browser observed once or any liveness poll is insufficient; after-capture membership detection cannot detach it.

Each actual-browser campaign needs separate authorization, including any external browser/broker termination by the disposable test actor. Native cleanup never owns those processes. A route change invalidates proof; surrogate/injected results cannot authorize the actual path.

If the unchanged launcher/architecture cannot maintain persistent browser ownership outside cleanup across all transitions, keep every Native N stage BLOCKED. Required architectural decision: separately approve a race-safe controlled external broker/dispatch integration and an explicit revised write-set, or retain R0-only capability. No launcher patch, BROWSER/env routing trick, general breakaway or silent browser ownership change is authorized by D1.1.

### Remaining blockers

Future helper/creator/kernel/Job behavior, receipt authentication and token access, approved real pending-call/alias/reparse capabilities, actual account/VM/licensing/monitor setup, installed Maya startup and browser-route applicability remain NOT PROVEN. Unsupported essential W cases do not become PASS by injected substitution. Renewal of independent design assessment and Friday acceptance are required before implementation is even considered.

**STOP FOR INDEPENDENT REVIEW AND FRIDAY ACCEPTANCE.**

## 10. D1.2 observer/authentication prerequisites before authorization

A2 FAIL 1cdcc09d21f8d8387c8f3e5717ae65a164e8937c remains the finding source. Both A2-01 and A2-02 are PENDING independent reassessment and FRIDAY acceptance. The exact parent is D1.1 89a48a5e181286631bb0f7a492bc7922455fa045. This section does not authorize preparation, execution or account/ACL changes.

| Prerequisite | Required independently reviewable evidence before a future grant | Current classification |
|---|---|---|
| Native observer architecture | Explicit acceptance of private copied-CPython image RWH oplock + NT Kernel Logger recipe, privileged disposable-VM observer/guardian token setup, trace-session ownership, guard release and evidence/privacy caps; S §13. No claim that oplocks guarantee process-image blocking. | BLOCKED / architecture approval required |
| Native causal calibration | Real target/TID/IRP begin-break-release-OpEnd/native-return pairing with zero relevant event loss on exact supported host; negative pre-entry and delayed-delivery controls; bounded real event-loss negative; no driver/tool substitution. | NOT PROVEN / NOT RUN |
| Timing/resource amendment | Explicit disposition of <=20-second W/process case and <=85-minute aggregate, including <=8 restricted actors + collector + 2 separately approved external observer/guardian actors; S §13 and T §7 ledger. STOP+5/+10, prep 30+10 and runtime envelopes unchanged. | NOT APPROVED |
| Local receipt capability | Approved distinct P/C bootstrap identities and local-only reverse named pipe; exact protected endpoint DACL, actual token identification/logon/session/peer instance checks, before-effect and after-clean refusal oracles; S §14. No owner access or privilege repair. | NOT PROVEN / NOT RUN |
| Real authentication tests | Three retained WIN-TOKEN positive/separation cases plus all 32 actual before_/after_ negative IDs in T §7, not injected substitutes; kernel endpoint/token/result/effect evidence, valid distinct-token control. | NOT RUN |
| Host-to-VM receipt delivery | Separately accepted mutual-TLS 1.3 transport, pinned collector/probe certificate roles/SPKI, key custody, host/guest/root and clock/challenge mapping. Local SID or named pipe is insufficient. | BLOCKED / architecture and provisioning approval required |
| Full independent design renewal | Exact four-document commit/diff, canonical 497-case registry/delta/digest, A2 dispositions, seven-file conditional scope and explicit unresolved technical assumptions. | PENDING |

No real owner manifest source is available to a restricted guest merely because a host collector emitted a matching hash. Owner-root collection stays on the trusted host. Guest remains denied/unexposed to owner profile; denial cannot produce Missing/empty/unchanged evidence. Local same-host authenticated receipts may satisfy only the reviewed disposable-account local topology. A VM topology cannot inherit those identity assumptions.

### STOP and rollback boundaries carried into any later packet

Before any preparer/helper/creator/GUI admission or protected-session write, independently approve/authenticate complete fresh BEFORE and token/root/session/pin bindings. Failed source, endpoint, token query, frame, nonce, freshness or completeness means zero protected effects. Authentication bootstrap actor/pipe preparation is a separate prerequisite with its own ownership; it is not hidden authorization to start the product.

At STOP, linearize admission/resume revocation, release any observation barrier immediately, request attested creator retirement no later than +5 seconds and verify all caller/owned/Job/endpoint Q by +10 or mark INCOMPLETE. Later external diagnostic cleanup time never extends creation authority. A requested late return that loses to safe retirement is recorded honestly; opaque completion still blocks next launch/cell, final AFTER, deletion and evidence reuse.

Authenticate AFTER afresh after verified Q and bind BEFORE/Q/root/session/epoch/token/pins/nonce/host/freshness. Invalid AFTER cannot produce CLEAN_EXIT even if the payload exited and digests match. Trusted external read-only recovery can preserve NOT_FINAL evidence; no automated owner-profile restore, account repair, broad kill, endpoint adoption or privileges upgrade.

Trace collision/loss, unverified guard release, guardian failure, unknown target, missing peer identity, unsupported token-query context, cross-host credential/mapping gap, evidence cap or seventh-file boundary breach triggers STOP. A mandatory driver, third-party observer, privileged preparation or extra adapter/artifact requires explicit FRIDAY architecture decision; this contract supplies no such permission.

R0 four cells, startup positive/negative canaries and runtime N-1…N-10 remain unchanged and NOT RUN. R0 no-store/no-browser/no-ToolVault remains binding. Native browser persistence outside cleanup must still be proven across all eight actual browser cases; no breakaway, launcher edit or ownership shift. Architecture/design acceptance itself is not runtime authorization.

**R0/Maya/mayapy starts: 0. Observer/process/Job/transport tests: 0. Both A2 findings PENDING. Future execution is BLOCKED pending these prerequisites. STOP FOR INDEPENDENT REVIEW AND FRIDAY ACCEPTANCE.**
