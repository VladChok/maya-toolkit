# MAYA TOOLVAULT — NATIVE G4-D1 REMEDIATION DESIGN

**D1.2 AMENDMENT (2026-10-13):** DESIGN ONLY / TAKE=0. Exact parent: 89a48a5e181286631bb0f7a492bc7922455fa045; original D1: 24797e08c53e38743d0f3e7736e20a541a1b31d1. The complete [A2 independent FAIL report @ 1cdcc09d21f8d8387c8f3e5717ae65a164e8937c](https://github.com/VladChok/maya-toolkit/blob/1cdcc09d21f8d8387c8f3e5717ae65a164e8937c/handoffs/toolvault-native-g4-d1-1-a2/G4-D1.1-A2-INDEPENDENT-REVIEW.md) was read before editing. Only A2-01/P2 and A2-02/P2 are amended. Both remain PENDING_RENEWED_INDEPENDENT_REVIEW_AND_FRIDAY_ACCEPTANCE. D1.2 supersedes conflicting observer, receipt-authentication and process-case timing wording below; all other D1.1 controls remain binding. No proposed case has been executed. Privileged observer preparation, changed diagnostic budgets and cross-host authentication require separate FRIDAY approval; this document grants none.

**D1.1 AMENDMENT:** DESIGN ONLY / TAKE=0. Exact parent: 24797e08c53e38743d0f3e7736e20a541a1b31d1. The complete [independent FAIL report @ b1c0480be9c75265dc9f5d8053bb0fb10ca3e666](https://github.com/VladChok/maya-toolkit/blob/b1c0480be9c75265dc9f5d8053bb0fb10ca3e666/handoffs/toolvault-native-g4-d1-a1/G4-D1-A1-INDEPENDENT-REVIEW.md) was read before editing. All five findings remain PENDING_RENEWED_INDEPENDENT_ASSESSMENT. This amendment supersedes conflicting D1 lifecycle/authority wording; sound controls remain binding. No implementation, process/runtime tests, Maya/mayapy, CI dispatch, merge or runtime authorization.

**FROM:** MAYA ARCHITECT
**TO:** FRIDAY / INDEPENDENT SECURITY REVIEWER
**STATUS:** DESIGN ONLY / TAKE=0
**DISPOSITION:** DESIGN_PREPARED_FOR_REVIEW; IMPLEMENTATION AND RUNTIME REMAIN BLOCKED

## 1. Exact baseline and scope

Repository VladChok/maya-toolkit. Native implementation: 8fcb80945453fe2e538dd86824454bd497d626ef. G4 preflight: 506aece42dcd9bd2dad4b8dcdd4296e7ff269bc4. Previous independent offline ACCEPT: 9ba8c5aa838253e8c08551c4a2a6c0e09b308a87. The architecture/security contracts at 8c8eec798993ae6d998d81f4ff8b61c4e7be4156 remain applicable.

D1.1 branch: codex/toolvault-native-g4-d1-1-review, based on exact original D1 24797e08c53e38743d0f3e7736e20a541a1b31d1. Only the four existing D1 Markdown files are modified. The independent report/branch is not overwritten. Preflight is an evidence reference, not a claim that its findings have been corrected. Preflight B-01/B-02/B-03 are called G4-B01/G4-B02/G4-B03 here.

The proposal corrects module integration and the external experimental runner. It does not change the Native Launcher, shelf callback, read API, store implementation, Graphite, C.4, B10, CI policy, main or PR #2. No account, VM, ACL, product or runtime change is made by D1. No executable helper, test, config, runner edit or module edit is delivered here.

## 2. G4-B01: one-token module correction

Future patch: replace only MAYA_VERSION:2026 with MAYAVERSION:2026 on maya_module/ToolVaultNative.mod:1:

~~~
+ MAYAVERSION:2026 PLATFORM:win64 ToolVaultNative 0.1 .
PYTHONPATH +:= ..
MAYA_SHELF_PATH +:= shelves
~~~

Keep module name/version, relative root, Python path and shelf path unchanged. Do not install a .mod in the production profile or use userSetup as integration. The documented condition is MAYAVERSION; +:= appends a relative path, and module candidates are not restricted to the .mod extension. [Autodesk 2026 module syntax](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-DEVHELP/files/Distributing-Maya-Plug-ins/DistributingUsingModules/Maya_DEVHELP_Distributing_Maya_Plug_ins_DistributingUsingModules_ModuleDescriptionFiles_html.html).

Static gates establish exact grammar and existing relative targets; they cannot prove Autodesk's parser, effective version selection, Unicode path handling or shelf loading. Those remain NOT PROVEN until a separately authorized post-R0 module probe. No compatibility claim is based solely on Python syntax checks.

## 3. G4-B02: smallest external supervisor

Keep tools/maya_native/run_isolated_maya.ps1 as a thin authorization/parameter wrapper. Replace its mutable parent-env / Start-Process / unbounded WaitForExit implementation with one new ordinary-CPython helper, tools/maya_native/g4_supervisor.py. It contains path policy, stable manifests, explicit child environments and Windows GUI supervision, with supervisor, watchdog, per-attempt creator and read-only collector roles using the same reviewed file in separate processes/tokens. It is outside toolvault/maya_native and must not import or edit the launcher. Use stdlib/ctypes only; launch the ordinary-CPython helper with -I -S -B -X utf8 to avoid user and global site-hook bootstrap. The -S option disables automatic site initialization; it is an ordinary-CPython bootstrap rule, not a Maya flag. [Python 3.13 command-line options](https://docs.python.org/3.13/using/cmdline.html#cmdoption-S). No service, driver, compiled binary, dependency install or product refactor.

PowerShell is the experiment controller. The supervisor helper and independent watchdog are two ordinary-CPython processes outside the GUI Job. Both verify retained controller/supervisor identities and finite deadlines. D1.1 adds per-attempt ordinary-CPython creators, atomically owned in a kill-on-close Creator Job before any preparer/GUI call. A creator holds only a bounded target-Job duplicate, never its own Creator Job handle. Supervisor/watchdog guard its Creator Job for the payload lifetime. The supervisor owns the GUI Job and a separate companion Job containing only the watchdog; both Jobs use kill-on-close. The watchdog is assigned to its companion Job atomically, then receives one explicit non-inheritable GUI Job duplicate with query/terminate rights and the verified supervisor process handle. Neither Job handle enters GUI inheritance.

Controller death causes bounded owned stop. If the supervisor dies, companion and Creator Job guard closure must terminate watchdog/creators and release every registered target-Job duplicate; final target-Job closure then stops the owned tree. Unknown native-call completion still prevents a clean-exit certificate. If the supervisor freezes, the separate watchdog explicitly terminates the GUI Job and the attested supervisor, which also closes the companion Job. If the watchdog dies/freezes, the controller/supervisor's independent deadline path stops the GUI Job. PowerShell retains the supervisor handle and a finite outer completion deadline. A finally block or heartbeat alone is never the safety mechanism.

The existing accepted JobGuard/WindowsChild is a source pattern, not a GUI-spawn API: its hidden/no-window child behavior and product scope must not be reused blindly. The external helper gets its own narrowly reviewed Win32 adapter. The launcher retains its server child Job and all existing identity checks.

### Lifecycle and ordering

| State | Required condition / next action |
|---|---|
| VALIDATE_READ_ONLY | Restricted probe validates local policy/token. Trusted external collector validates owner roots; probe never opens the owner's profile. |
| EXTERNAL_BEFORE_BOUND | Collector completes a stable owner capture and fresh authenticated session/root/token/pin-bound BEFORE receipt. No probe session writes without it. |
| CREATE_OWNED_STATE | Exclusively create/revalidate owned root; persist receipt/digest metadata, never raw owner manifests. |
| ARM_ALL_DOMAINS | Independent watchdog, companion, Creator, Preparation and GUI Job protections/deadlines ready. Attempt registry escrowed before any preparer or GUI creation admission. |
| PREPARER_CREATE_ATTEMPT | Native only: register creator/target attempt before OS entry; atomically Job-owned suspended payload; transfer/attest handles and prove creator exit before resume. R0 skips store preparation. |
| PREPARER_RUN_VERIFY | Bounded generation/output/exit; no descendants/outstanding authority; strict synthetic store seal. Any failure permanently forbids GUI admission. |
| GUI_CREATE_ATTEMPT | Register epoch/attempt, create suspended payload, attest/transfer handles, retire creator. Zero current Job count does not settle an outstanding call. |
| RESUME_SERIALIZED | Supervisor alone admits resume under the STOP/epoch gate after settled creation, verified creator exit and membership. Creators never resume payloads. |
| RUN_BOUNDED | Finite independent waits and logs; accepted Native child ownership unchanged. |
| STOP_AND_RETIRE | Irreversible STOP; revoke creation/resume admission, terminate appropriate payload/Creator Jobs and retire attested caller within fixed stop budget. Never lock STOP across a blocking OS call. |
| AUTHORITY_QUIESCENT | Every attempt SETTLED or RETIRED_VERIFIED, every relevant caller exited and all owned/late-result accounting complete. Unknown remains INCOMPLETE. |
| EXTERNAL_AFTER_BOUND | Only after quiescence/owned exit: collector AFTER links BEFORE and exit-certificate digests. No earlier final unchanged-profile claim. |
| RETAINED | No delete, new launch or next R0 cell while authority, exit or after evidence is unresolved. |

A distinct per-attempt creator can be retired without relying on its eventual OS return. The same helper file supplies this mode; no eighth file. Its payload inherits the Creator Job chain and joins its specific Preparation/GUI Job at creation. Keep Creator Job guards until payload exit, even after normal creator exit.

All runner-owned creation calls, including helper/bootstrap calls, are registered before OS entry. No bootstrap loss may authorize effects or clean exit. An unretirable/unobservable bootstrap caller is INCOMPLETE. STOP revokes new admissions; already admitted calls remain outstanding through late success/error/handle disposal or independently verified retirement. No resume admission after STOP; a pre-STOP in-flight resume remains owned stop work. No call/clock timeout is interpreted as OS completion.

Atomic JOB_LIST creation removes the running-or-suspended create-to-assign orphan window. Unsupported attributes, incompatible inherited/nested Jobs or Job membership failure refuse execution; there is no Start-Process/late-assignment fallback. [Microsoft creation attributes](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute). Job kill-on-close depends on the last handle; account for supervisor/watchdog guards and each temporary creator target-Job duplicate. Creator Job kill-on-close bounds that duplicate; no payload inherits Job handles. Close guards only after authority and owned-exit verification. No target or unrelated process may retain a duplicate. [Microsoft Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects).

A Job is lifecycle supervision, not filesystem/token/network isolation. It cannot by itself protect owner data.

## 4. Paths and production boundary before writes

SC-02…SC-05 in the security contract are normative. The proposed helper admits only local fixed-drive paths under an explicitly approved existing evidence parent. The new session root must be absent; lexical GetFullPath/Resolve-Path/string-prefix checks are insufficient.

Reject drive-relative/relative, UNC/network/device/ADS, wildcard, dot/dot-dot and ambiguous trailing-dot/space components. Preserve valid Unicode, spaces and apostrophes. Check every ancestor and target via no-follow directory/file handles; reject all reparse tags, not just symlinks. Compare volume/file identity and normalized handle-derived components to the approved parent and protected roots. Reject root equality and ancestor/descendant overlap in either direction.

Protected roots include every owner Maya profile discovered through the actual Documents location and approved aliases, owner startup/module/shelf/library paths, installed Maya/third-party sources, unrelated evidence/source checkouts and existing session roots. The source checkout is read-only input, never a cleanup root. In a disposable account, supply the owner's roots explicitly from the external controller; do not infer them from the probe account's Documents folder.

Hold validated ancestor handles with deletion/rename sharing denied, or use reviewed handle-relative operations; revalidate each created component before traversal or writing. Reject hard-linked existing evidence files (link count not one); exclusively create new evidence files rather than overwrite a supplied name. Existing manifest input may be hard-linked: record it, do not modify it. Failure to obtain handles or distinguish identity is STOP, not a lexical fallback.

External collector BEFORE receipt precedes probe session writes. Probe never hashes owner files; validation/receipt failure is reported to the controller only. Never create an error log at an invalid EvidenceRoot. Evidence creation cannot modify owner paths before the before manifest.

## 5. Explicit GUI environment and cwd

Build the environment from an empty map, case-insensitive on Windows. Do not clone and selectively remove inherited keys. System/token identity comes from the approved execution account, not spoofed owner env. All writable account/temporary destinations must belong to the contained probe account/VM.

| Category | Contract |
|---|---|
| OS identity/runtime | Explicit SystemRoot/WINDIR, SystemDrive, approved COMSPEC if needed, and token-consistent USERPROFILE/HOMEDRIVE/HOMEPATH/APPDATA/LOCALAPPDATA. Resolve and validate independently. |
| Search | PATH contains only approved OS dirs and exact reviewed Maya runtime dirs. No cwd, empty element, owner scripts, arbitrary Python site or inherited PATH tail. |
| Profile/writes | MAYA_APP_DIR, MAYA_ENV_DIR, TEMP/TMP, MAYA_PROJECT/MAYA_PROJECTS_DIR, crash/log destinations point to reviewed owned state. Maya.env is absent or an exact reviewed file, never copied from production. |
| Startup suppression | Runtime suppressed stage sets MAYA_SKIP_USERSETUP_PY=1 and passes -noAutoloadPlugins. Positive R0 control deliberately omits both under the separate contract. |
| Native stage | Set three TOOLVAULT_NATIVE keys to exact reviewed checkout and owned synthetic store. Set module/shelf paths to the corrected pinned integration. |
| R0 | No TOOLVAULT_NATIVE keys and no ToolVault module/shelf. Only reviewed probe/canary paths are added. |
| Python | No inherited PYTHONPATH/HOME/STARTUP/USERBASE or unreviewed .pth hook route. If a probe bootstrap Python path is necessary, set only its exact reviewed directory. PYTHONNOUSERSITE=1 may be requested, but its Maya effect is NOT PROVEN until measured. |
| Vendor licensing/display | Only exact separately approved necessities, with a purpose and destination. No wildcard MAYA*/ADSK*/proxy/token forwarding. Missing requirements cause BLOCKED, not environment broadening. |

MAYA_MODULE_PATH, MAYA_SHELF_PATH and MAYA_PACKAGE_PATH are not exclusive-search or package-disable switches. Clearing variables does not remove built-in defaults. Read-only vetted installation/package views and OS containment address this residual route. [Autodesk 2026 path variables](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-EnvVar/files/GUID-228CCA33-4AFE-4380-8C3D-18D23F7EAC72.htm).

Set cwd to a fresh empty owned directory; verify no startup hooks there before launch. Keep immutable code, profile, cwd, temp and evidence in distinct sibling directories. Pass argv through Win32 quoting, with explicit applicationName; no shell command construction, eval or dynamically imported catalog names. Parent process/persistent environment is unchanged.

## 6. Synthetic store and existing trust boundary

Native stages may use only GenerationStore.create and the already accepted synthetic_batch from pinned code, using ordinary CPython with -I -S -B -X utf8, explicitly adding only the pinned checkout for this preparation. The accepted fixture's inspected imports are stdlib/pinned ToolVault; offline checks must prove no site dependency. These flags apply to external experimental helpers/preparation, not to the unchanged Native mayapy child. Verify the resulting store is a direct child of the same TEMP root expected by the unchanged launcher, retains its required toolvault-private-* name, has the expected store-ID form and a published pinned synthetic revision. No library ingestion, owner candidate scan or catalog source execution. R0 skips this phase completely.

Do not pass GUI env wholesale to the native child or bypass its minimal_environment. Preserve launcher-owned process/nonce READY, OS listener ownership/exclusivity, health/static consistency and verified URL checks. GUI/watchdog status is not server identity. Native READY <=10 seconds, accepted cleanup/debounce/scriptJob behavior, API/schema and browser ownership remain unchanged.

## 7. Browser and nested-Job compatibility gate

The outer GUI Job can capture Maya descendants, including a newly spawned browser or helper. That is a potential conflict with the accepted rule that the external browser belongs to the user and is not closed by ToolVault. It is a design risk, not an observed Maya failure.

R0 launches no browser and can use no-breakaway Job containment. Before any Native N-1 authorization, prove durable outside-Job ownership for warm/cold dispatch, browser/broker loss including the verification-to-dispatch race, and every later open/focus after debounce. Warm liveness alone is insufficient; a membership check after capture cannot undo association. Use benign offline dispatch fixtures first, then separately authorized real-browser evidence in the disposable environment.

Do not enable general breakaway, change webbrowser/launcher behavior, detach arbitrary descendants, or weaken server ownership to make the test pass. If the actual route cannot satisfy both GUI containment and browser preservation, keep full Native G4 BLOCKED and request a separate architecture decision. No launcher modification is included in this write-set. The unchanged child Job must also function nested under the GUI Job. [Microsoft nested Jobs](https://learn.microsoft.com/en-us/windows/win32/procthread/nested-jobs).

## 8. Exact future implementation write-set

This is a proposal requiring a new implementation contract. D1 writes none of these files.

| Path | Future action / reason |
|---|---|
| maya_module/ToolVaultNative.mod | One-token condition correction only |
| tools/maya_native/run_isolated_maya.ps1 | Thin explicit wrapper; no env mutation or unbounded GUI start |
| tools/maya_native/G4-RUNBOOK.md | Correct prerequisites, supervisor invocation, evidence/STOP and R0/full-G4 gates |
| tools/maya_native/g4_supervisor.py | New stdlib/Win32 helper with supervisor/watchdog/creator/probe/collector/validator modes; collector cannot spawn payloads or lend its token |
| tools/maya_native/g4_runtime_contract.v1.json | New strict contract/schema: NOT_AUTHORIZED default, attempt retirement, token/root receipts, frozen subcases/layers plus existing pins/budgets |
| tools/maya_native/offline_tests/g4_supervisor_checks.py | New explicitly invoked offline checks; not default test-discovery filename |
| tools/maya_native/offline_tests/owned_process_fixture.py | New benign fixed process fixture: event waits, child, bounded output and optional test listener |

Seven paths only: three modified, four added. No existing tests or CI policies changed. Runtime approval records and R0 control scripts are later separately reviewed artifacts, not implicitly approved template contents or additions to this write-set. Any need to touch toolvault/maya_native, core/backend/UI, shelf code, CI, production scripts or other paths stops implementation for scope review.

The test/review plan defines merge-free, pinned gates and failure evidence. The R0 authorization prerequisites define the separate permission boundary. **STOP FOR INDEPENDENT REVIEW AND FRIDAY ACCEPTANCE.**

## 9. D1.1 proposed finding-disposition matrix

No finding is self-closed. Proposed obligations and coverage are submitted against the exact A1 FAIL pin.

| Finding | Proposed correction | Contract / frozen coverage | Independent status |
|---|---|---|---|
| G4-D1-A1-01 / P1 | Registered creation authority, serialized STOP/resume, bounded creator retirement; no clean proof or next cell while outstanding | S §8; SC-10…15; O-26/27/29 I/W phases, O-31/34/38 | PENDING_RENEWED_INDEPENDENT_ASSESSMENT |
| G4-D1-A1-02 / P2 | Protection before preparer creation; generation/output/exit deadline and store seal before GUI | S §9; SC-09…15; O-21 fault grid, preparer domain O-26/27/29 | PENDING_RENEWED_INDEPENDENT_ASSESSMENT |
| G4-D1-A1-03 / P2 | Trusted external collector and restricted probe; authenticated fresh root/token/pin-bound BEFORE/AFTER | S §10; SC-04/06/08/15/19; O-14/15/17 WIN-TOKEN | PENDING_RENEWED_INDEPENDENT_ASSESSMENT |
| G4-D1-A1-04 / P2 | Browser lifetime gate covers warm/cold, loss, race and repeated debounce calls; no post-capture fix | S §11; SC-16; O-40 I/W and 8 deferred actual R cases | PENDING_RENEWED_INDEPENDENT_ASSESSMENT |
| G4-D1-A1-05 / P3 | Literal finite cases/layers/capabilities; missing/duplicate/unexpected/substitution rejected | T §6; SC-01/15/20; V-3/4/8; O-02 validator negatives | PENDING_RENEWED_INDEPENDENT_ASSESSMENT |

## 10. Assumptions and blockers

Windows caller retirement/kernel completion, Job nesting/handle lifetime/ABI, two-token receipts, host/VM mapping, durable browser dispatch and Maya startup remain NOT PROVEN. A required real native-call-pending capability may be unavailable; injected delay cannot fill its W result. Such a missing capability blocks future acceptance.

Owner concurrency, privileged mutation and total host/VM failure remain external risks; no owner-profile restoration is permitted. Denied probe access is expected containment, not missing/unchanged owner data. Raw owner manifests remain external/private.

Full Native G4 remains BLOCKED unless the unchanged architecture proves lifetime-safe outside-Job dispatch. If this requires a controlled external broker integration or launcher dispatch change, Friday must authorize a separate architecture/write-set decision. No general breakaway, browser detachment, launcher edit or eighth file is allowed here. Seven-file feasibility is conditional design scope, not proof of implementation or independent ACCEPT.

**STOP FOR INDEPENDENT REVIEW AND FRIDAY ACCEPTANCE.**

## 11. D1.2 A2 correction disposition and feasibility decision

The exact A2 FAIL pin is 1cdcc09d21f8d8387c8f3e5717ae65a164e8937c, reviewing D1.1 89a48a5e181286631bb0f7a492bc7922455fa045. Its complete report was read before these four-document edits. A2 recognized the sound preparer ownership, browser gate and frozen registry design; D1.2 preserves those controls and all outstanding-authority/Q/STOP semantics. Historical A1 disposition entries above are original submissions, not new author closure claims.

| A2 finding | Proposed correction and direct review references | Remaining independent status |
|---|---|---|
| A2-01 / P2 — native-pending observation/timing | S §13 selects private-image RWH oplock + built-in NT Kernel Logger correlation, concrete actor/privilege/causal calibration protocol, real witness/negative controls and retirement-winning outcomes. T §7 records all 24 native cases, eight ID replacements and nine observer checks. Explicit unapproved 10-to-20-second case / 40-to-85-minute suite amendment; STOP+5/+10 unchanged. | PENDING_RENEWED_INDEPENDENT_REVIEW_AND_FRIDAY_ACCEPTANCE; native observer feasibility BLOCKED pending privileged architecture preparation and actual calibration. |
| A2-02 / P2 — real receipt authentication | S §14 selects local reverse named pipe with exact DACL/endpoint ownership, per-message identification token/SID/logon/session and retained peer-instance checks. T §7 adds 32 real BEFORE/AFTER negatives, retains three distinct-token/root controls and adds two cross-host policy refusals. | PENDING_RENEWED_INDEPENDENT_REVIEW_AND_FRIDAY_ACCEPTANCE; real token-query/transport behavior NOT PROVEN; VM cross-host delivery BLOCKED. |

Observer recipe is reproducible only after separately approved host preparation and successful causal calibration. Microsoft does not promise the image-open oplock interaction; no asserted installed-host capability fills that gap. Kernel tracing requires administrator/LocalSystem preparation and an independent guardian, with system-wide metadata side effects confined to an approved disposable VM. This is an explicit architectural prerequisite outside current authority. STOP before executing or implementing it. A driver/third-party instrument, eighth source path or changed topology requires another FRIDAY scope decision, never an injected substitution.

The timing correction is explicit rather than silently enlarged: after setup, witness/STOP by t0+4, immediate barrier release, retirement request by STOP+5, Q or INCOMPLETE by STOP+10, independent diagnostic cleanup/evidence within t0+20. No grace extension for production creation authority. Safe verified retirement may prevent a requested late-success/error event; revised W oracles record that branch without claiming the event occurred. Injected late-return/beyond-budget/zero-Job countermodels remain mandatory. An unknown native/owned completion still prohibits CLEAN_EXIT, final AFTER success, cleanup/delete and any next launch/cell.

Authentication uses the kernel's actual pipe client context on each message, not a recomputable digest or self-declared SID. The restricted server inspects a SecurityIdentification thread token only, checks RevertToSelf before effects, and never gets collector primary-token authority or owner-root handles. Denied query blocks the design; no privilege or ACL fallback. Collector authenticates the exact probe server endpoint/instance reciprocally. An invalid BEFORE blocks protected-session writes and new process admission; invalid AFTER blocks clean finalization. Trusted source may send a semantically wrong receipt, so binding/freshness checks remain independent of authentication.

Cross-host host-owner to guest-probe delivery has a separate mutual-TLS/certificate/key/role/mapping prerequisite; local pipe/SID evidence cannot satisfy it. No TLS adapter, certificate provisioning or infrastructure change is authorized. Native browser outside-Job lifetime proof and all R0 startup/canary gates remain separate blockers.

### Seven-file feasibility and permission boundary

The §8 future implementation proposal remains exactly seven paths: three modifications and four additions. No implementation is written. Observer/guardian/guard and collector/authentication modes are proposed within g4_supervisor.py, fixed fixtures within owned_process_fixture.py, registry/config within the existing JSON, checks within the existing check file. This is conditional code-placement feasibility, not proof of working Windows behavior. Privileged VM preparation/trace authority is an external prerequisite; cross-host keys/adapter are not silently declared included. If either needs an eighth tracked file, launcher change, new persistent service, driver or additional transport architecture, STOP for an explicit revised approval. No unconditional seven-file execution readiness is claimed.

The four-document write-set only supplies reviewable contracts. Neither budgets nor actor privileges are granted. No product/API/C.4/B10/Graphite/Native launcher behavior, runner, .mod, CI threshold, production account/profile or independent A1/A2 report is changed. No process, Job, transport, Maya/mayapy or CI test is executed. No main/PR #2 modification or merge.

Remaining assumptions: exact supported ETW schema/event pairing; RWH process-image calibration within four seconds; real event-loss negative reproducibility within caps; guard/guardian cleanup; actual pipe identification token-query/peer metadata rights under approved P/C contexts; trustworthy collector/bootstrap; fixed host/root and clock mapping; data/time caps; nested Job and browser applicability. Every unproved mandatory assumption blocks its gate rather than becoming PASS.

**Disposition: BLOCKED for future native-observer/cross-host execution prerequisites; documentation amendment submitted, both A2 findings PENDING. STOP FOR INDEPENDENT REVIEW AND FRIDAY ACCEPTANCE.**
