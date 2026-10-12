# MAYA TOOLVAULT — NATIVE G4-D1 R0 AUTHORIZATION PREREQUISITES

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
| A-01 | Friday approves the exact D1 design/security contract and a separate bounded implementation scope | NOT AUTHORIZED |
| A-02 | Future seven-path implementation and exact new SHA independently accepted with V-1…V-8/O-01…O-40 evidence | NOT IMPLEMENTED / NOT PROVEN |
| A-03 | Friday issues an explicit R0 contract resolving the runbook's "STOP before startup if unproven" gate, naming cells, account/VM, exe/hash, fixture hashes, budgets and STOP operator | NOT AUTHORIZED |
| A-04 | Verified disposable containment, owner data inaccessible, production installation protected, vendor licensing lawful/valid, no host production ACL/profile changes | NOT PROVEN |
| A-05 | Read-only vetted Maya/core/plugin/module/package/Python startup view; all necessary third-party startup inputs enumerated or removed only inside disposable copy | NOT PROVEN |
| A-06 | Token-consistent isolated environment/cwd, approved vendor necessities, actual controller/Job/watchdog topology and no uncontrolled writes/breakaway | NOT PROVEN |
| A-07 | Exact reviewed independent canaries and bootstrap/completion observation, with no ToolVault/catalog/library capability | NOT PREPARED / NOT PROVEN |
| A-08 | Fresh external before manifests and write/access monitoring; privacy/resource limits and missing-event handling | NOT PREPARED FOR R0 |
| A-09 | Benign offline rehearsal proves controller failure and separate supervisor/watchdog crash or freeze, suspended creation, late completion, termination and recovery in the exact containment host | NOT RUN |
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

**R0 starts in D1: 0. Maya/mayapy execution: 0. No R0 authorization or runtime PASS. STOP FOR FRIDAY REVIEW.**
