# MAYA TOOLVAULT — NATIVE G4-D1 SECURITY CONTRACT

**STATUS:** PROPOSED / DESIGN ONLY / TAKE=0
**IMPLEMENTATION:** 8fcb80945453fe2e538dd86824454bd497d626ef
**PREFLIGHT:** 506aece42dcd9bd2dad4b8dcdd4296e7ff269bc4
**INDEPENDENT OFFLINE ACCEPT:** 9ba8c5aa838253e8c08551c4a2a6c0e09b308a87

These are normative requirements for a future separately authorized implementation and review. D1 does not implement or prove them. G4-B01/G4-B02 remain unresolved; G4-B03 is NOT PROVEN.

## 1. Threat and ownership model

Preserve Native EXP-01 security at 8c8eec798993ae6d998d81f4ff8b61c4e7be4156: arbitrary loopback services are untrusted until accepted child/Job/nonce/listener/health/static checks succeed; no existing-server adoption or user-library execution. Same-user malicious code remains outside the product threat model. Do not claim environment/path checks secure against such an adversary.

D1 additionally handles ordinary misconfiguration, reparse/alias mistakes, inherited startup paths, controller crash, helper crash/hang, incomplete evidence and premature GUI exit. OS containment is independently necessary for unknown startup behavior. Jobs supervise processes; explicit env controls search inputs; manifests detect changes. None alone is a sandbox.

| Actor/resource | Ownership / permission |
|---|---|
| Owner profile, shelves, userSetup, modules, library, installation and third-party sources | Protected; read-only preflight inventory only; no mutation or automatic restore |
| Controller PowerShell | Experiment-owned; no persistent or parent-env edits; separately authorized invocation |
| Ordinary-CPython supervisor + watchdog | Experiment-owned separate processes; GUI Job handle and one bounded watchdog duplicate; watchdog in its own companion Job |
| GUI and contained descendants | Experiment-owned only after atomic Job creation, image/creation-time/handle attestation |
| Native server child and its child Job | Unchanged Native launcher ownership; nested-Job compatibility required |
| Browser, foreign listeners, other Maya/Python processes | Not owned; never targeted by cleanup |
| Fresh isolated profile/temp/cwd/store/evidence | Experiment-owned after canonical validation and exclusive creation |
| R0 account/VM and licensing setup | Separate approval; no D1 creation/configuration authorized |

## 2. Mandatory invariants and proof obligations

| ID | Requirement | Required evidence / failure outcome |
|---|---|---|
| SC-01 | Bind stage, exact implementation/helper/config/executable hashes, host/token identity, reviewed human authorization and finite budgets before effects | Strict configuration validation; absent/mismatched approval record refuses launch. A switch/config file cannot grant human authorization. |
| SC-02 | Admit only an approved existing local fixed-drive parent and one fresh absent session child | Parsed canonical components and parent identity. Reject relative/drive-relative, UNC/device/ADS/wildcard/dot/ambiguous components. |
| SC-03 | Reject every reparse point in parent/target/source/exe/protected-root resolution, including directory junctions and mount-point aliases | No-follow handle attributes, tag and volume/file identity for every component; refusal before any filesystem write. No "resolve and trust" fallback. |
| SC-04 | Protected boundaries are explicit, complete for the reviewed host, and disjoint from writable/cleanup roots in both containment directions | Actual Documents roots, owner aliases and source/installation paths; handle-derived comparison, not StartsWith. Unknown alias or root requires review. |
| SC-05 | Preserve validated ancestor identities during effects; exclusive new files; no arbitrary overwrite or hard-linked evidence target | Locked/handle-relative traversal and revalidation; create-new disposition, link-count checks, no symlink-following cleanup. Race/identity change is STOP. |
| SC-06 | Before manifest completes before owned-state writes; manifests are stable, bounded and fail-closed | Root presence, files/directories, identity/size/mtime/attrs/hash, errors/reparse/caps. Incomplete/error cannot become empty/equal PASS. |
| SC-07 | Explicit separate GUI environment and empty safe cwd, independent of parent key casing or pollution | Exact approved environment map, token-consistent profile roots, fixed argv/cwd; parent env before/after equal. |
| SC-08 | Production code and writable profile/temp/evidence are separate; all startup defaults reviewed under OS containment | Immutable source hashes, effective-path evidence at runtime, inaccessible owner roots; env labels alone do not prove isolation. |
| SC-09 | Synthetic-only store, accepted TEMP/direct-child/name/ID/revision constraints | Ordinary CPython isolated flags and strict success record. No store in R0. No real-library inputs or execution. |
| SC-10 | Independent watchdog process is armed before target creation and remains independent of controller/supervisor/GUI/log workers | Retained controller/supervisor handles and identities, companion Job, separate absolute deadlines; controller/supervisor death or freeze causes bounded stop. |
| SC-11 | Target enters GUI Job at creation; no user code resumes before identity/membership proof | JOB_LIST/HANDLE_LIST result, KILL_ON_JOB_CLOSE, process handle/image/creation time, IsProcessInJob; unavailable feature is refusal, no late-assign fallback. |
| SC-12 | GUI Job handles exist only in supervisor and independent watchdog; no target inheritance, unbounded duplicate, breakaway or relaxed nested policy | Handle-list test, companion Job kill-on-close, each helper's crash/freeze closure, nested child Job test; unsupported host chain is BLOCKED. |
| SC-13 | STOP is irreversible; late creation/attestation completion cannot resume a target | Fault-injected phase barrier evidence; no additional target after STOP; all returned owned handles closed after verified exit. |
| SC-14 | Termination is bounded and ownership-based | <=5 seconds graceful close, then TerminateJobObject, <=5 seconds exit verification. Deadline includes stop allowance; no broad PID/name/port kill. |
| SC-15 | Logs/evidence cannot block safety or mask failures | Independent bounded drains, original + cleanup failures, sequence/time/pins, exit accounting; partial logs explicitly INCOMPLETE. |
| SC-16 | Browser and unrelated processes remain outside cleanup | Pre/post external sentinel/process identity; broker/nested-Job proof before N-1. Unknown persistent browser membership blocks full G4. |
| SC-17 | Native trust and API/UI behavior is preserved | Native files unchanged plus all existing Native/regression gates; no weakened identity or CI threshold. |
| SC-18 | Runtime cleanup only affects verified owned roots, after reviewed retention | No automatic delete; no production restore, plugin unload/config rewrite or shelf/userSetup reset. |
| SC-19 | Sensitive raw evidence remains private, bounded and identified | No token/nonce dumps, owner script bodies, credentials, full user env or proprietary source publication. Public copies redact paths with private mapping. |
| SC-20 | No runtime PASS from documentation/PE/static/offline proof | Separate actual-build R0 and N matrix evidence; unfinished target INCOMPLETE, unstarted target NOT RUN, unknown behavior NOT PROVEN. |

## 3. Canonical path algorithm and limits

Parse input once into unambiguous local components; reject unsupported syntax before filesystem access. Open each existing ancestor with directory semantics and no-follow reparse handling, then inspect its identity/tag. GetFinalPathNameByHandleW provides handle-derived names; select one normalization form and preserve a volume/file-identity comparison, including case and short-name aliases. Do not strip a device prefix and then treat a raw string prefix as ownership. [Microsoft handle-derived paths](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfinalpathnamebyhandlew).

FILE_FLAG_OPEN_REPARSE_POINT addresses the opened object, not every ancestor; component checks are required. Directory handles require the proper directory opening semantics. [Microsoft CreateFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew). This is a design requirement, not evidence that Path.resolve or GetFullPath is sufficient.

Retain non-delete-sharing ancestor handles or use independently reviewed handle-relative writes. Only after complete validation and a completed before snapshot create the absent session root exclusively, reopen it and validate its identity. All later child/file writes require the same anchored policy. Never create even a failure log under an invalid target. Directory enumeration for canonical validation is read-only. A real-profile read error/reparse point refuses the run; no attempt is made to normalize, repair or recursively follow it.

No algorithm here grants protection against malicious same-user directory replacement or concurrent privileged modification. OS containment and restricted writable ancestors are essential for R0. A detected ordinary identity change is fail-closed, not silently retried.

## 4. Environment / startup policy

External ordinary-CPython helpers/preparers use -I -S -B -X utf8 and reviewed absolute code paths; no interpreter site-hook bootstrap is allowed before policy validation. Pinned synthetic preparation alone may explicitly add the checkout root. This does not change Native child interpreter flags or claim equivalent suppression in Maya's embedded Python.

Parent env never becomes the child's initial map. Windows key comparisons are case-insensitive; duplicates/mixed-case collisions are rejected. Reject NUL, malformed keys, unapproved search-path elements and uncontrolled working directories. Exact source-specific GUI env is defined in the remediation design; no inherited MAYA*/PYTHON*/proxy/token/Autodesk wildcard allowance.

Profiles, Maya.env, project, crash/log, TEMP/TMP and APPDATA roots must be owned/contained. License/display necessities need named review exceptions and private redaction. The Native server child still receives its accepted minimal environment; GUI allowances do not flow automatically into it.

Do not represent empty module/package/shelf variables as disabling defaults. UserSetup Python skip guard does not cover MEL, .pth, sitecustomize, package startup, plugin scripts or deferred module code. A missing canary without a successful positive control is not proof. Installed source/PE markers remain static observations.

## 5. Process handles, Job and watchdog

Use explicit applicationName and reviewed argv/cwd/environment with CreateProcessW; never rely on search-path executable resolution. [Microsoft CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw). The GUI is visible only after runtime authorization; the helper is hidden. Test fixtures remain ordinary CPython.

Controller identity is captured before helper startup; helper acquires a real process handle and verifies creation time. A reused PID, lost parent handle or failed nonce-framed controller session refuses launch. Read/creation/log workers have finite protocols. Separate watchdog main loop waits on verified controller/supervisor/target/STOP and its own absolute deadline without blocking on them. The supervisor separately waits on watchdog/target/controller and a finite deadline; PowerShell also retains a finite supervisor completion wait.

A configured GUI Job is passed through JOB_LIST when the process is created suspended. HOLD/ATTEST/RESUME is one reviewed state machine. No GUI/companion Job handle is inherited by the target. Only an explicit DuplicateHandle transfer gives the separate watchdog limited GUI Job query/terminate access. Its companion Job is configured/assigned at watchdog creation and owned only by the supervisor; watchdog death/crash closes its GUI duplicate. Standard-stream/control handles are tightly enumerated. No UI restrictions or breakaway flags are permitted as speculative workarounds. A native child remains governed by its accepted nested Job and the outer experiment lifecycle.

TerminateJobObject terminates assigned processes but is not by itself final exit evidence; wait on owned process handles and verify accounting/listener closure. [Microsoft Job termination](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-terminatejobobject). Job notification absence is not proof that no process/event exists.

Graceful closing targets only a current window whose PID corresponds to the retained owned process identity; use nonblocking request, not unbounded SendMessage or broad window enumeration commands. Save prompts/hangs do not extend the deadline. No new scene, user document or catalog is opened during probes.

Watchdog crash closes its GUI Job duplicate; the supervisor's retained watchdog handle signals the required owned stop. Supervisor crash closes the companion Job, terminating watchdog and closing both GUI Job handles. Supervisor freeze is handled by the independent watchdog; watchdog freeze by supervisor/controller deadlines. Terminating an attested helper uses its retained handle, never a process-name match. These paths can leave incomplete manifests/logs; keep the session INCOMPLETE until independent exit and post-snapshot evidence is obtained. Complete host/VM failure or simultaneous freeze of all monitors cannot be guaranteed by user-mode code; retain that residual risk and an external human/VM STOP operator. Recovery observes and records; it does not resurrect the experiment, retry a launch or change an incomplete stage to PASS solely because processes disappeared.

## 6. Evidence / failure / rollback contract

Every session records stage/pins, host/token/containment, canonical root identities, executable hashes, environment policy (values privately), controller/helper/GUI PID + creation time + retained-handle evidence, Job configuration/membership, deadlines, sequenced lifecycle events, process exit codes and first failure. Server/listener identity evidence remains separate.

Manifests record files and directories, missing roots and all errors. Before/after equality compares defined filesystem fields, excluding duration/capture-time metadata; JSON-byte equality is not required. Before and after hashes identify the raw ledgers. Any cap/read instability/error makes the comparison INCOMPLETE. Concurrent owner activity is not repaired or misreported as harmless without review.

On any protected-path access/write, wrong image/pin, unexpected startup execution, failed containment, unknown Job/browser ownership, deadline, orphan/listener, evidence loss or required real-library intake: STOP, terminate only verified owned state, retain evidence, return FAIL or INCOMPLETE, and stop for Friday. No arbitrary retry/sleep fix, quarantine, acceptance threshold change or cleanup of unrelated applications.

Rollback restores only experiment-local control state and preserves evidence. Removing owned roots happens only after review, no surviving owner process, canonical/reparse revalidation and no protected overlap. Real preferences/module/shelf files are never restored from manifests or overwritten. Manifests are evidence, not backups.

## 7. Authorization boundary

Approval of this design is not implementation approval; implementation ACCEPT is not R0 permission; R0 PASS is not full G4 permission; full G4 evidence is not merge permission. Separate contracts and exact new pins are required at each boundary. **STOP FOR FRIDAY REVIEW.**
