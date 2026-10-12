# MAYA TOOLVAULT — NATIVE G4-D1 SECURITY CONTRACT

**D1.1 AMENDMENT:** DESIGN ONLY / TAKE=0. Exact parent: 24797e08c53e38743d0f3e7736e20a541a1b31d1. The complete [independent FAIL report @ b1c0480be9c75265dc9f5d8053bb0fb10ca3e666](https://github.com/VladChok/maya-toolkit/blob/b1c0480be9c75265dc9f5d8053bb0fb10ca3e666/handoffs/toolvault-native-g4-d1-a1/G4-D1-A1-INDEPENDENT-REVIEW.md) was read before editing. All five findings remain PENDING_RENEWED_INDEPENDENT_ASSESSMENT. This amendment supersedes conflicting D1 lifecycle/authority wording; sound controls remain binding. No implementation, process/runtime tests, Maya/mayapy, CI dispatch, merge or runtime authorization.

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
| Owner profile/library/startup data | Only trusted collector's approved read-only inventory; probe cannot access; no mutation/restore |
| Vetted installation/pinned code | Approved probe read/execute set, immutable; no installation/source writes |
| Trusted external collector | Separate approved SID/token/host; read-only roots, private evidence sink; no payload creation/token lending |
| Controller PowerShell | Experiment-owned; no persistent or parent-env edits; separately authorized invocation |
| Ordinary-CPython supervisor + watchdog | Restricted-token processes; payload/Creator Job guards and bounded target-Job duplicates; companion watchdog plus per-attempt creators |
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
| SC-06 | External collector BEFORE receipt verified before probe session writes; complete stable bounded manifests remain outside probe | Authenticated fresh host/root/token/session/pin/digest binding; denied probe access cannot become Missing/equal PASS. Collector errors/caps refuse. |
| SC-07 | Explicit separate GUI environment and empty safe cwd, independent of parent key casing or pollution | Exact approved environment map, token-consistent profile roots, fixed argv/cwd; parent env before/after equal. |
| SC-08 | Production code and writable profile/temp/evidence are separate; all startup defaults reviewed under OS containment | Immutable source hashes, effective-path evidence at runtime, inaccessible owner roots; env labels alone do not prove isolation. |
| SC-09 | Synthetic-only store, accepted TEMP/direct-child/name/ID/revision constraints | Preparation/Creator Jobs and independent watchdog armed before start; bounded creation/generation/output/exit/store seal. No GUI before fully verified; no store in R0. |
| SC-10 | Independent watchdog process is armed before target creation and remains independent of controller/supervisor/GUI/log workers | Retained controller/supervisor handles and identities, companion Job, separate absolute deadlines; controller/supervisor death or freeze causes bounded stop. |
| SC-11 | Preparer/GUI enters its payload Job and Creator Job chain atomically; no resume before outcome, creator exit and membership proof | JOB_LIST/HANDLE_LIST result, KILL_ON_JOB_CLOSE, process handle/image/creation time, IsProcessInJob; unavailable feature is refusal, no late-assign fallback. |
| SC-12 | Payload/Creator Jobs have supervisor/watchdog guards and explicit temporary creator target duplicates; no payload inheritance, unbounded duplicate or breakaway | Handle-list test, companion Job kill-on-close, each helper's crash/freeze closure, nested child Job test; unsupported host chain is BLOCKED. |
| SC-13 | STOP/creation/resume admissions serialized; outstanding attempts and callers explicitly retired before any final exit proof | Registered pre-call identities, escrowed authority, late outcomes, creator-exit and owned verification; unresolved INCOMPLETE, no next launch/cell or cleanup. |
| SC-14 | Termination is bounded and ownership-based | Fixed <=10-second STOP envelope: <=5-second graceful allowance only when safe, retirement requested by +5 seconds, verified exit/authority by +10 or INCOMPLETE. No guarantee timeout means exit. |
| SC-15 | Logs/evidence cannot block safety or mask failures | Independent bounded drains, original + cleanup failures, sequence/time/pins, exit accounting; partial logs explicitly INCOMPLETE. |
| SC-16 | Browser and unrelated processes remain outside cleanup | Warm/cold/browser/broker loss/race/repeated-open/focus proof for every dispatch state; no persistent browser in GUI cleanup. Unknown route blocks all Native stages. |
| SC-17 | Native trust and API/UI behavior is preserved | Native files unchanged plus all existing Native/regression gates; no weakened identity or CI threshold. |
| SC-18 | Runtime cleanup only affects verified owned roots, after reviewed retention | No automatic delete; no production restore, plugin unload/config rewrite or shelf/userSetup reset. |
| SC-19 | Sensitive raw evidence remains private, bounded and identified | No token/nonce dumps, owner script bodies, credentials, full user env or proprietary source publication. Public copies redact paths with private mapping. |
| SC-20 | No runtime PASS from documentation/PE/static/offline proof | Separate actual-build R0 and N matrix evidence; unfinished target INCOMPLETE, unstarted target NOT RUN, unknown behavior NOT PROVEN. |

## 3. Canonical path algorithm and limits

Parse input once into unambiguous local components; reject unsupported syntax before filesystem access. Open each existing ancestor with directory semantics and no-follow reparse handling, then inspect its identity/tag. GetFinalPathNameByHandleW provides handle-derived names; select one normalization form and preserve a volume/file-identity comparison, including case and short-name aliases. Do not strip a device prefix and then treat a raw string prefix as ownership. [Microsoft handle-derived paths](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfinalpathnamebyhandlew).

FILE_FLAG_OPEN_REPARSE_POINT addresses the opened object, not every ancestor; component checks are required. Directory handles require the proper directory opening semantics. [Microsoft CreateFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew). This is a design requirement, not evidence that Path.resolve or GetFullPath is sufficient.

Retain non-delete-sharing ancestor handles or use independently reviewed handle-relative writes. Only after local validation and verification of the trusted external collector's complete BEFORE receipt create the absent session root exclusively, reopen it and validate its identity. All later child/file writes require the same anchored policy. Never create even a failure log under an invalid target. Directory enumeration for canonical validation is read-only. A collector owner-profile read/reparse error refuses the run. Probe protection checks consume approved canonical root identities from the collector; they do not open inaccessible owner roots. Expected probe denial never becomes a manifest.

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

Watchdog crash closes its GUI Job duplicate; the supervisor's retained watchdog handle signals the required owned stop. Supervisor crash closes companion/Creator Job guard chains; watchdog/creator termination must release every bounded target-Job duplicate. Existing two-handle shorthand is superseded by the registered guard/duplicate ledger. Supervisor freeze is handled by the independent watchdog; watchdog freeze by supervisor/controller deadlines. Terminating an attested helper uses its retained handle, never a process-name match. These paths can leave incomplete manifests/logs; keep the session INCOMPLETE until independent exit and post-snapshot evidence is obtained. Complete host/VM failure or simultaneous freeze of all monitors cannot be guaranteed by user-mode code; retain that residual risk and an external human/VM STOP operator. Recovery observes and records; it does not resurrect the experiment, retry a launch or change an incomplete stage to PASS solely because processes disappeared.

## 6. Evidence / failure / rollback contract

Every session records stage/pins, host/token/containment, canonical root identities, executable hashes, environment policy (values privately), controller/helper/GUI PID + creation time + retained-handle evidence, Job configuration/membership, deadlines, sequenced lifecycle events, process exit codes and first failure. Server/listener identity evidence remains separate.

Manifests record files and directories, missing roots and all errors. Before/after equality compares defined filesystem fields, excluding duration/capture-time metadata; JSON-byte equality is not required. Before and after hashes identify the raw ledgers. Any cap/read instability/error makes the comparison INCOMPLETE. Concurrent owner activity is not repaired or misreported as harmless without review.

On forbidden probe owner-profile/library access, any protected-profile/installation write, unapproved code access, wrong image/pin, unexpected startup execution, failed containment, unknown Job/browser ownership, deadline, orphan/listener, evidence loss or required real-library intake: STOP, terminate only verified owned state, retain evidence, return FAIL or INCOMPLETE, and stop for Friday. No arbitrary retry/sleep fix, quarantine, acceptance threshold change or cleanup of unrelated applications.

Rollback restores only experiment-local control state and preserves evidence. Removing owned roots happens only after review, no surviving owner process, canonical/reparse revalidation and no protected overlap. Real preferences/module/shelf files are never restored from manifests or overwritten. Manifests are evidence, not backups.

## 7. Authorization boundary

Approval of this design is not implementation approval; implementation ACCEPT is not R0 permission; R0 PASS is not full G4 permission; full G4 evidence is not merge permission. Separate contracts and exact new pins are required at each boundary. **STOP FOR INDEPENDENT D1.1 REVIEW AND FRIDAY ACCEPTANCE.**

## 8. A1-01 — Creation authority and retirement (normative)

A creation attempt is registered before OS admission with immutable session ID, epoch, unique monotonic attempt ID, role (bootstrap/helper/creator/preparer/GUI), caller PID + creation time + retained process handle, worker/thread ID, target specification/hash, owning Job identities, admission/deadline and independent observer acknowledgment. Registration survives caller/log-worker loss in supervisor/watchdog escrow. Call IDs are never reused and no unregistered call is allowed.

States: REGISTERED -> ADMITTED -> OS_CALL_OUTSTANDING -> RETURNED_SUCCESS/RETURNED_FAILURE -> ACCOUNTED -> SETTLED. Success accounts process/thread handles, assigned Job/image, transfers/duplicates and disposition before settlement. Failure accounts native return/error and absence of unaccounted target. A vanished caller or missing return record is not failure/settlement. Alternative: STOPPED_OUTSTANDING -> RETIRE_REQUESTED -> CREATOR_EXIT_OBSERVED -> RETIRED_VERIFIED, only with independent owned/OS completion evidence; otherwise UNRESOLVED.

A per-attempt creator runs in an atomically assigned no-breakaway kill-on-close Creator Job; only it executes the preparer/GUI OS call. A bounded payload-Job handle duplicate permits atomic assignment, but neither target nor creator receives the Creator Job guard. Supervisor/watchdog own guard lifetime; payload inherits that Job chain. Duplicate ledger contains owner process, access, transfer/close acknowledgment. Normal creator exit is proven before payload resume; retain Creator Job guards for the running payload.

Bootstrap/helper calls, including calls creating a creator, are also tracked before entry. A still-outstanding supervisor/bootstrap call requires retirement of that attested caller by the independent watchdog/controller. No GUI/preparer effect is admitted until safety arming is fully acknowledged. If the only caller/observer is lost or cannot be retired without killing unrelated processes, classify INCOMPLETE and stop; do not invent a bootstrap clean-exit shortcut.

One serialized epoch gate admits new calls/resumes and linearizes STOP. Do not hold its lock across CreateProcessW, blocking IPC, hashing or logs. An admission before STOP remains outstanding even if OS entry occurs later; no new admission after STOP. Supervisor alone resumes a returned target after creator exit/settlement, current epoch and membership proof. STOP preceding that admission refuses it. A pre-STOP in-flight resume is explicitly accounted and stopped, not dropped from exit accounting.

At STOP: revoke admissions; terminate the relevant payload/Creator Job, request attested caller retirement no later than +5 seconds and observe caller process-handle exit/Job/target/endpoint results by +10 seconds. No grace for a creator that can still create. The existing <=5-second graceful allowance applies only to a known running payload when it does not delay retirement. A call or termination not verified by the deadline is INCOMPLETE, not presumed cancelled. Retire a creator process, not merely a thread or queued future.

Quiescence predicate Q requires all registered attempts SETTLED or RETIRED_VERIFIED, no live unaccounted caller/resume authority, every owned creator/payload/descendant handle exited, late-result targets accounted, and owned Job/endpoint verification. Zero current Job processes, closed stdout, expired deadline or TerminateJobObject return cannot substitute. Final CLEAN_EXIT requires Q plus authenticated collector AFTER linked to BEFORE and the quiescence-certificate digest.

A retired caller's signalled process handle is necessary but not sufficient if native completion/target accounting is opaque. Preserve native-return/creation/exit observations, before/after retained Job accounting and final guard-handle closure/disposition. Assignment refusal while a Job is terminating must remain in the OS model; this is not a loophole that permits unknown pending operations to be declared settled. [Microsoft assignment semantics](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-assignprocesstojobobject). TerminateJobObject covers currently associated processes; it does not itself complete the caller ledger. [Microsoft Job termination](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-terminatejobobject).

If Q is unresolved, collector may take diagnostic observations tagged NOT_FINAL, but no final SNAPSHOT_AFTER success, cleanup/delete, next launch, reused store or next R0 cell is allowed. An external auditor can recover read-only evidence; only renewed independent review/Friday disposition releases an unresolved session. Total loss of all monitors remains an explicit residual risk, never a clean-exit assertion.

## 9. A1-02 — Synthetic preparer domain (normative)

ARM_ALL_DOMAINS occurs before any synthetic preparer creation. Preparation has its own no-breakaway kill-on-close Job, per-attempt Creator Job, retained process handles, independent watchdog deadline and the same attempt/Q predicate. Ordinary Python flags are not process ownership. No preparer runs as an unowned subprocess or inside a blocking output-capture call.

Proposed preparation budget for later review: <=30 seconds from its creation-attempt admission including store generation/output/exit; <=40 seconds including the fixed <=10-second stop/retirement envelope. Count preparer/creator/helpers in the resource ledger; no overlap with GUI creation. Drains use bounded frames/spooling/workers and cannot block watchdog; stdout JSON, stderr caps, native exit and pipe closure are separately verified.

Controller/supervisor/watchdog loss, frozen preparer, blocked stdout/stderr, early exit or late creation/output permanently stops GUI admission. Late valid JSON cannot resurrect a stopped session. Partial store remains quarantined/retained, never ingested into a later cell automatically. GenerationStore.create and pinned synthetic_batch only, direct TEMP child and accepted name/ID/revision constraints unchanged.

Before GUI: creator exited, attempt settled/retired verified, preparer and descendants exited, output complete/strict, store identity and published pinned synthetic revision checked, Job/file-writer authority quiescent. No later preparer write is possible under the reviewed proof. Failure/opaque completion is INCOMPLETE or FAIL; no GUI. R0 has no preparer/store, but Native-capable implementation acceptance requires this domain's offline evidence.

## 10. A1-03 — Collector/probe role and receipt protocol (normative)

Trusted external read-only collector and restricted probe are distinct security roles with different approved token identities. Collector uses existing authorized owner-root read access; its code never requests owner write/delete access or executes userSetup/catalog. Write access to a private collector evidence sink is separate from owner-profile permissions. That sink obeys SC-02…SC-05 canonical/reparse/protected-overlap guards before its first write; a trusted token never makes an unsafe sink acceptable. "Read-only" is a capability/code contract unless an actual read-only OS token is independently proven; do not claim env or an owner SID supplies OS write isolation.

Probe controller/supervisor/watchdog/creators/payloads run under the approved restricted account/VM token. Collector cannot invoke the GUI/preparer, impersonate/lend its token, transfer owner root handles or expose arbitrary-root queries. CreateProcessW inherits the calling process token; USERPROFILE replacement is not a security transition. [Microsoft CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw). Same helper file may implement collector mode but mode admission checks SID/host/role and exposes no spawn capability.

Collector alone opens/normalizes/hashes protected owner roots. Probe validates its local owned/source paths and receipt-bound protected-root identities without opening owner contents. Vetted installation/pinned code reads by probe are explicitly allowed; owner-profile/library reads by probe and any protected write are forbidden. Collector authorized reads and those vetted code reads are not STOP triggers. Probe denied/unexposed status is boundary evidence, never Missing/empty/equal owner manifest.

Owner root binding: host identity, namespace (host/guest), volume identity and directory file ID, canonical root/alias policy, root-presence state, manifest completeness/errors/caps, reviewed root-set/policy digest. Guest host-path absence is UNEXPOSED mapping, not evidence of a missing host root. Raw owner names/content ledgers stay in trusted collector storage; probe gets only approved minimal root-binding/status/digest metadata.

BEFORE protocol: probe supplies a new session nonce/epoch and reviewed pins/stage/probe SID/host mapping/owned-parent identity. Collector validates an already approved root-set (no arbitrary path request), captures stable files/directories, and issues a one-use receipt bound to that exact request, capture start/end, collector SID/process creation identity, sequence, raw-ledger SHA-256 and canonical receipt SHA-256. Channel/receipt source must be authenticated by reviewed OS identity/ACLs; SHA-256 alone is not authentication. Probe verifies completeness, pin/root/role binding, nonce, expiry and policy before session writes or payload creation.

Freshness: collector must acknowledge delivery/admission within 30 seconds of its capture completion on its own monotonic clock; host/guest wall-clock mapping may be used only with independently verified <=5-second skew. Replayed receipts/epochs are refused. BEFORE remains bound to that admitted single session; it cannot be reused for another cell. Each new R0 cell requires fresh receipts. Clock/mapping uncertainty blocks admission, not a larger implicit expiry.

AFTER protocol: only after Q, the external observer receives its digest plus caller/owned-exit evidence; collector captures after Q (start no later than 30 seconds after receipt of verified Q), then issues AFTER binding the same root/host/session/pins, BEFORE digest, Q digest and collector freshness. Comparison is performed by collector on complete file/directory/root fields; it publishes MATCH/DIFFERENT/INCOMPLETE metadata, not raw names to probe. Missing/stale/wrong-host/root/token/nonce/digest receipt, denied collector access or any cap/read error refuses or leaves INCOMPLETE.

Probe is never granted owner access to repair a manifest error. Test simulated protected roots with separate tokens; actual account/VM setup remains separately authorized. Full owner preservation also requires external write/access observation: hash equality alone cannot prove no temporary or reverted writes.

## 11. A1-04 — Durable browser capability (normative)

Native activation requires a route property over every later dispatch, not a one-time process-liveness observation. Cases: warm, cold (both browser and broker absent), browser exit, broker exit, both exit, exit between verification and dispatch, repeated open and repeated focus after debounce. The exact actual route/token/default association/browser/broker hashes and lifecycle transitions must be reviewed; change invalidates the capability.

Persistent browser state must always be created/maintained outside GUI/Creator/Preparation cleanup Jobs, including loss races, or the route must refuse without starting any persistent browser inside those Jobs. No owner browser termination by Native cleanup. Fault injection that closes a disposable browser/broker needs a separately authorized external browser-test actor; it never makes that process owned by the GUI.

A pre-dispatch liveness check has a race and after-dispatch Job detection cannot detach a captured process. No broad breakaway, per-descendant detachment, injected replacement opener, BROWSER/env route rewriting, launcher change or ownership reclassification is allowed to satisfy the gate. O-40 I/W surrogates prove oracle/fixture behavior only; separately authorized R evidence and structural route analysis are required.

If the accepted default dispatch cannot guarantee outside-Job/fail-closed behavior for all these states with the unchanged launcher, the contract advertises R0-only capability and disables all Native N stages. Friday must decide whether to authorize a controlled external broker/dispatch architectural amendment with an explicit revised write-set, or retain Native BLOCKED. D1.1 does not make that decision.

## 12. A1-05 — Inventory and authority boundary

T §6 is the literal finite authoritative case registry and layer/capability definition. Future schema/validator lives in the already listed JSON/helper/checks paths. Keep SC-01…SC-20, O-01…O-40, V-1…V-9; D1.1 strengthens their obligations, without renumbering or weakening accepted Native tests. Missing/duplicate/unexpected IDs, wrong layers/host capabilities, injected W substitution or wrong inventory/fixture hash invalidate completeness.

All D1.1 amendments are proposals pending renewed independent assessment and Friday acceptance. **STOP FOR INDEPENDENT D1.1 REVIEW AND FRIDAY ACCEPTANCE.**
