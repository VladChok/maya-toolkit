# MAYA TOOLVAULT — NATIVE G4-D1 SECURITY CONTRACT

**D1.2 AMENDMENT (2026-10-13):** DESIGN ONLY / TAKE=0. Exact parent: 89a48a5e181286631bb0f7a492bc7922455fa045; original D1: 24797e08c53e38743d0f3e7736e20a541a1b31d1. The complete [A2 independent FAIL report @ 1cdcc09d21f8d8387c8f3e5717ae65a164e8937c](https://github.com/VladChok/maya-toolkit/blob/1cdcc09d21f8d8387c8f3e5717ae65a164e8937c/handoffs/toolvault-native-g4-d1-1-a2/G4-D1.1-A2-INDEPENDENT-REVIEW.md) was read before editing. Only A2-01/P2 and A2-02/P2 are amended. Both remain PENDING_RENEWED_INDEPENDENT_REVIEW_AND_FRIDAY_ACCEPTANCE. D1.2 supersedes conflicting observer, receipt-authentication and process-case timing wording below; all other D1.1 controls remain binding. No proposed case has been executed. Privileged observer preparation, changed diagnostic budgets and cross-host authentication require separate FRIDAY approval; this document grants none.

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

Approval of this design is not implementation approval; implementation ACCEPT is not R0 permission; R0 PASS is not full G4 permission; full G4 evidence is not merge permission. Separate contracts and exact new pins are required at each boundary. **STOP FOR INDEPENDENT REVIEW AND FRIDAY ACCEPTANCE.**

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

All D1.1 amendments are proposals pending renewed independent assessment and Friday acceptance. **STOP FOR INDEPENDENT REVIEW AND FRIDAY ACCEPTANCE.**

## 13. A2-01 — Native-pending observation proposal and feasibility gate

### Mechanism, identities and privilege boundary

The selected candidate is an exclusive RWH oplock on a private copied ordinary-CPython executable, correlated with Windows NT Kernel Logger FileIo start/end and process/thread/image records. It is NOT IMPLEMENTED, NOT CALIBRATED and NOT PROVEN for the pinned Windows build. No Windows API documentation guarantees that the CreateProcessW image-open path on that build will wait on this oplock. A pause before entry, a debugger stop, a suspended child or delayed delivery of a completed result cannot satisfy WIN-KERNEL-PENDING.

Microsoft documents oplock break/acknowledgment ordering and overlapped FSCTL_REQUEST_OPLOCK, but this does not establish the required process-image interaction. See [FSCTL_REQUEST_OPLOCK](https://learn.microsoft.com/en-us/windows/win32/api/winioctl/ni-winioctl-fsctl_request_oplock) and [oplock breaks](https://learn.microsoft.com/en-us/windows/win32/fileio/breaking-opportunistic-locks). This is a concrete calibration proposal, not an invented installed-host capability.

Actors and boundaries:

| Actor | Identity, ownership and permitted effects |
|---|---|
| Restricted controller / supervisor / watchdog | Existing D1.1 probe token and registered handles/Jobs. Admit one attempt, linearize STOP/resume, retain escrow. No tracing privilege or access to owner profile. |
| Per-attempt creator | Restricted token; known PID, birth time, TID, image hash and Creator Job; one audited call thread. No intervening target read between its API-enter marker and the actual CreateProcessW invocation. Bootstrap and preparer tracking remain mandatory. |
| Barrier guard | Separately registered restricted fixture actor in its own kill-on-close Observer Job, supervised externally. Holds only the private copied-image handle and overlapped oplock/event. It never holds a production interpreter/image, profile, store or catalog file. |
| Trusted observer / independent guardian | Separately approved privileged disposable-VM context; exact token/process/image identities and code hashes, independent of the actor being faulted. Own bounded trace/control handles and guardian deadline. No GUI/preparer creation authority; no owner-profile access in the test VM. Both remain outside the faulted payload/Creator Jobs. |

RWH acquisition uses CreateFileW with reviewed sharing/access/OVERLAPPED flags and DeviceIoControl(FSCTL_REQUEST_OPLOCK). The break event must report ACK_REQUIRED; a nonblocking level-II break or ordinary sharing violation is not a pending witness. The guard's only blocking resource is the owned copied-image oplock. Closing/releasing it is mandatory on STOP, observer loss or guard deadline. No artificial delay after STOP is allowed to force a late native result.

Kernel logging is not an ordinary-user assumption. Microsoft restricts NT Kernel Logger control to administrators/LocalSystem; its lifetime also outlives a failed controller unless independently stopped. See [StartTraceW](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-starttracew). The proposed observer needs privileged preparation on a disposable VM, an independent trace guardian and explicit FRIDAY architecture approval. This prerequisite is outside the authorized documentation work and current restricted runner authority. STOP before implementation/campaign authorization until resolved. Do not grant the probe that privilege, change groups/ACLs, install a driver, or substitute an unreviewed third-party tool.

The observer must reserve the documented NT Kernel Logger identity, record ownership and refuse a collision with an existing session. Never stop or adopt another session. Its bounded ETL sink is a private evidence path, reviewed before write. Logging exposes system-wide process/file metadata: use a disposable VM without owner data, cap total evidence, and preserve a redacted public summary plus private raw trace. Guard release and stopping the owned trace session are separate independently verified cleanup tasks.

### Observation points and evidence provenance

Required single-attempt chronology:

1. Before admission, stage a hash-verified byte-identical private CPython runtime/image copy and fixed fixture; establish no-follow file identity, read all image/hash metadata and close verification readers. Do not mistake a creator hash read for API I/O. Register attempt, all actor PID/birth/TID/token/hash identities, Job guards, target file identity and absolute deadlines.
2. Arm guardian, trace and barrier; acquire the exclusive RWH oplock with no target process present. Start one immutable creator call thread. Record API-enter immediately before the native call and native-return immediately after it, before result delivery. These markers alone are insufficient.
3. Observe oplock break with ACK_REQUIRED and a kernel FileIo Create event matching the creator TID, target OpenPath/file identity and IRP. Correlate the matching OpEnd by IRP. A witness requires an unfinished synchronous target-open operation attributable to the audited call thread inside that actual call, before its native return. If the image path, event version, attribution or causal relation cannot be established, classify capability NOT PROVEN/BLOCKED.
4. For calibration, release the guard promptly; require matching kernel OpEnd, actual native return and target outcome/accounting in the prescribed order. No result-delivery pause substitutes for this interval. Establish calibration before the 24 fault cases; calibration failure blocks them, with no repeat attempts.
5. In fault cases, fire the exact frozen fault only after the genuine pending witness, issue STOP through the independent surviving actor, release the guard immediately, and apply the unchanged retirement/Q protocol. Capture any actual return/target event separately. Safe creator retirement can win; no creator revival or forced hold across a retirement deadline.
6. Verify creator exit, all owned target/descendant/Job/endpoint identities and guard/trace cleanup. A lost observer, unpaired operation, unknown target or unresolved cancellation leaves Q unresolved. Preserve partial evidence; no CLEAN_EXIT, final AFTER success, removal or next launch/cell.

FileIo Create exposes TTID, IRP, file-object and open-path data; OpEnd carries IRP and status. Both begin/end events must be enabled, parsed at the actual schema/pointer width, and associated with the recorded thread lifetime. See [FileIo event classes](https://learn.microsoft.com/en-us/windows/win32/etw/fileio), [FileIo_Create](https://learn.microsoft.com/en-us/windows/win32/etw/fileio-create) and [FileIo_OpEnd](https://learn.microsoft.com/en-us/windows/win32/etw/fileio-opend). A generic process-start event, absence of a return message, or a guessed timestamp is insufficient.

The future implementation must pin ETW schema/provider/event IDs, flags and QPC clock conversion in its existing contract JSON; capture raw event records, trace-session identity, start/stop acknowledgments, loss/buffer counters, collector code hashes and record digests. Raw kernel event + guard event + audited call trace are the evidence bundle; an observer's status string is not native proof. Require zero relevant event loss and complete actor/IRP/file-identity mapping. Reject unsupported schema, missed begin/end, wrong TID/birth, foreign image, delayed-delivery-only and pre-entry-only intervals. No retry campaign, injected replacement or fallback kernel claim.

This causal calibration is an essential unverified assumption. If built-in ETW/oplocks cannot prove it, or a driver, privileged instrument, additional source file or alternative observer is needed, STOP for an explicit architectural amendment. All required native cases remain NOT RUN/BLOCKED. The seven-file proposal is conditionally sufficient for stdlib/ctypes observer/guard/guardian modes; it does not authorize the external privileged setup or promise feasibility.

### STOP and case-budget reconciliation

Production semantics remain unchanged: revoke admission at STOP, release observation barrier immediately, request caller retirement no later than STOP+5 seconds, and verify Q by STOP+10 seconds or record INCOMPLETE. Termination requests do not prove exit; pending I/O can delay process termination. See [TerminateProcess](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-terminateprocess).

D1.1's <=10-second total process case cannot contain a full STOP+10 envelope plus setup and independent cleanup. D1.2 explicitly proposes <=20 seconds per W/process case and <=85 minutes aggregate offline suite, replacing the unapproved <=10/<=40 proposals only after FRIDAY acceptance. Current authority is not enlarged. Until that amendment and observer preparation are approved, do not start the affected campaign.

Proposed absolute schedule from case admission t0: setup/arming complete by t0+2; genuine pending witness and STOP at ts <= t0+4; barrier release at STOP without deliberate wait; retirement request by ts+5 (<=t0+9); Q verified or INCOMPLETE by ts+10 (<=t0+14); independent guard/trace/owned-resource cleanup observation through t0+19; final evidence envelope by t0+20. Missed setup/witness deadline aborts the single attempt and enters bounded cleanup immediately. Guardian uses retained owned handles and absolute deadlines, never global PID/name killing. Unknown termination at the cap is INCOMPLETE with no next case; a watchdog cannot guarantee Windows cancellation.

The extra interval is independent diagnostic cleanup/evidence time, not added grace for the creator or permission to defer STOP. Q may resolve earlier. After the Q deadline, only external emergency observation/owned cleanup is allowed; do not turn an unresolved target into PASS because it later exits. Evidence is retained, not automatically deleted. Freeze/death of the trace guardian or unverified trace/guard cleanup triggers STOP and an external infrastructure incident.

### Real pending cases and retirement-winning outcomes

All 24 WIN-KERNEL-PENDING identities require the same genuine native interval before fault injection. O-26: GUI/preparer controller exit/freeze (4). O-27: GUI/preparer creator, supervisor or watchdog exit/freeze (12). The independent observer/guardian is never the actor deliberately faulted in these grids. Faults use retained owned handles and predeclared external fixture controls, not guessed delays. A fault before the witness does not satisfy the case.

O-29 has four cases per domain (8), revised explicitly in T's identity delta: pending at the retirement boundary; requested late-success or retirement; requested late-error or retirement; native-pending Q independent of Job count. STOP is issued while genuinely pending, then the barrier is released and retirement runs promptly. A real observed late success must never receive a post-STOP resume permit; a real error must be recorded/accounted. Alternatively verified creator retirement plus complete owned-process/OS accounting and Q satisfies the revised safety oracle without claiming the requested late return occurred. Native failure/success timing is not forcibly guaranteed. Unknown retirement/completion is INCOMPLETE. Never require an operation to survive STOP+10 or require zero Job occupancy as a manufactured state.

The injected O-29 pending-beyond-budget/zero-Job and late success/error countermodels keep their original identities and adversarial semantics. They prove false CLEAN_EXIT rejection in the policy layer only. W proof must still establish the genuine native interval and complete real cleanup; it cannot cite those models as native observations.

Observer negative controls and real layer oracles are frozen in T §7. Observer failure is not permission to reconstruct events from product labels, release metadata, or log ordering alone.

## 14. A2-02 — Local named-pipe receipt source authentication

### Transport and actual boundary

Select a local-only message-mode Windows named pipe with the restricted probe as server and trusted read-only collector as client. This reverses the generic D1.1 channel description without changing who can read the protected roots. The collector never grants its primary token or owner-root handles to the probe. Source authentication is the OS client security context of each message, checked independently of the receipt digest.

Endpoint: \\.\pipe\ToolVault.G4.receipt.v2.<approved-session-endpoint-id>. Trusted bootstrap binds the unpredictable endpoint ID and exact actor identities to the review-approved session. Probe uses one instance, duplex/overlapped message/read-message/WAIT mode, FILE_FLAG_FIRST_PIPE_INSTANCE and PIPE_REJECT_REMOTE_CLIENTS. Refuse first-instance collision; never connect to a guessed alternative or reuse an old pipe. Local kernel pipe creation is an authentication bootstrap effect, not a protected-session filesystem write or payload creation.

Let P be the separately approved restricted probe SID, C the distinct approved collector SID. Required protected DACL/owner: O:<P>G:<P>D:P(D;;GA;;;NU)(A;;0x0012019f;;;<P>)(A;;0x00120083;;;<C>). Resolve actual SIDs; verify actual owner and exact ACEs through GetSecurityInfo, including no inherited/default/null/broad grants. P has server-instance rights; C has only individual read/write data, read attributes, READ_CONTROL and SYNCHRONIZE, with no FILE_CREATE_PIPE_INSTANCE. Generic-write must not be used for C because it also includes instance-creation rights. See [named-pipe security and access rights](https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipe-security-and-access-rights).

Collector opens only that local endpoint with the individual client rights and SECURITY_SQOS_PRESENT | SECURITY_IDENTIFICATION. No SecurityImpersonation/Delegation, primary-token transfer, TOKEN_DUPLICATE or TOKEN_ASSIGN_PRIMARY. Identification is used only to query authenticated identity, not access owner resources. Windows permits client-level constraints through SQOS; the actual ability to query this identification context must be proven in the distinct-token positive control on the supported host, not assumed. See [pipe client impersonation](https://learn.microsoft.com/en-us/windows/win32/ipc/impersonating-a-named-pipe-client).

For every bounded fully read message, before parsing trusted receipt semantics or allowing any protected effect, server verifies GetNamedPipeClientProcessId against the registered collector PID + birth time + reviewed image/code hash + retained live handle. It calls ImpersonateNamedPipeClient, opens only its thread token with OpenThreadToken(TOKEN_QUERY, OpenAsSelf=TRUE), and checks TokenUser SID=C, TokenStatistics AuthenticationId LUID, TokenSessionId and TokenImpersonationLevel=SecurityIdentification against independently approved bootstrap identities. Then checked RevertToSelf is mandatory before parsing, file access or process admission. AuthenticationId denotes the logon session, not a self-declared token string. Receipt-bound probe token also records its independently attested authentication/session identity. Failure to query or revert stops the authentication worker and session; it must never continue effects under an uncertain context.

This is identification-only inspection of the client context, not lending collector write/read authority. Do not widen a collector primary-token DACL, add SeImpersonatePrivilege/SeDebugPrivilege, repair owner ACLs or grant the probe owner-profile access as fallback. If the OS denies this identification query under approved tokens, local capability is BLOCKED pending architecture review. Microsoft requires checking impersonation failure; it does not prove the installed token arrangement. See [ImpersonateNamedPipeClient](https://learn.microsoft.com/en-us/windows/win32/api/namedpipeapi/nf-namedpipeapi-impersonatenamedpipeclient).

Collector reciprocally verifies GetNamedPipeServerProcessId, registered probe PID/birth/code hash/retained handle, actual endpoint owner=P and exact DACL before sending. [Server PID API](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-getnamedpipeserverprocessid) and [client PID API](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-getnamedpipeclientprocessid) provide OS-reported endpoint process IDs, not receipt assertions. Any required query/synchronize rights on newly created authentication actors' process objects must be explicitly reviewed in later token/bootstrap preparation. No account/profile/shared-token ACL change is implied. PID alone is insufficient, and denied metadata verification blocks delivery.

P can create its own endpoint and write a fake frame, but cannot authenticate that frame as C. A different C process is also rejected unless its exact registered instance/logon/session is approved. No inherited/duplicated pipe handles to children or unknown writers. Authenticate every message and connection; do not cache authentication from an earlier BEFORE to accept AFTER. No broad ambient administrator acceptance. Trusted collector code, approved bootstrap and local Windows kernel remain trust assumptions; a malicious trusted collector lying about its raw manifest is outside this authentication guarantee.

### Canonical frames, binding and before-effect/after-exit oracles

Use bounded length-prefixed canonical JSON messages (<=64 KiB), rejecting duplicate keys, unexpected fields, truncation and invalid encoding. Validate OS source first, then canonical digest and all semantic bindings. SHA-256 detects accidental corruption/canonical mismatch; an adversary can recompute it and still must fail source or binding checks.

Valid BEFORE binds authenticated collector instance/logon/host, exact session/epoch/stage/pins/root-set/host namespace, independently attested P SID + AuthenticationId + Windows session, unpredictable fresh nonce, collector sequence and capture start/end/raw-ledger digest/completeness. Freshness remains <=30 seconds from capture completion to collector acknowledged admission, with independently verified <=5-second clock skew when applicable. A collector-authenticated live challenge/acknowledgment binds monotonic capture age; wall-clock timestamps alone do not establish age. No arbitrary-root requests or raw owner names to probe.

Valid AFTER additionally binds the accepted BEFORE digest and independently verified Q certificate, captures after Q under the same trusted root/host identities and existing freshness envelope, and returns complete comparison metadata. AFTER is authenticated afresh, never accepted from an old pipe or cached peer. Replayed sequence/nonce/session epochs and wrong token/logon/namespace/pins/root/host are rejected even with correct digests.

A rejected BEFORE must yield zero protected-session writes and zero new helper/creator/preparer/GUI admission. The pre-existing separately approved authentication bootstrap and kernel pipe endpoint are recorded separately, never smuggled into the protected effect ledger. A rejected AFTER must yield no CLEAN_EXIT/final AFTER success, cleanup/delete or next launch/cell; retain evidence and report INCOMPLETE. Denied collection still never means empty/unchanged.

Actual Windows negative fixtures use only simulated protected roots and two separately approved tokens. Record real pipe security, actual peer PID/birth/token fields, rejection reason and zero-effect/clean-exit oracle. A fake P/unauthorized client submitting an altered receipt with a recomputed digest must fail identity authentication. A registered honest fixture collector sending a recomputed receipt with an incorrect bound root must pass identity checks but fail semantic binding. Do not claim the latter detects all malicious lies by a fully trusted collector; root receipt authority remains external and independently reviewed.

### Cross-host VM boundary

This named pipe is local-only and cannot authenticate a host collector to a guest probe. Local SID/PID/logon comparisons, forwarded SID strings, shared folders and an untrusted proxy are not cross-host authentication. Host-owner manifest receipts must remain BLOCKED until a separately accepted cross-host transport exists.

The selected future prerequisite is mutually authenticated TLS 1.3 with separately pinned collector/probe certificate SPKI identities and explicit role, host/guest/root namespace mapping; keys and approved bootstrap pins must be provisioned outside the restricted guest and bound to session/epoch/nonces and capture-age challenge. Certificate trust, key custody, revocation/freshness and delivery endpoint must undergo independent review. No certificate, key store, proxy or TLS implementation is supplied or authorized here. If setup/adapter/artifact changes need another path or infrastructure authority, STOP for FRIDAY architecture approval with the proposed expanded boundary; do not silently import them into the seven-file proposal.

A local distinct-token campaign does not satisfy VM cross-host receipt prerequisites. R0/Native remain unauthorized, and local source authentication also remains NOT PROVEN until its real positive and negative cases are executed under separate authorization.
