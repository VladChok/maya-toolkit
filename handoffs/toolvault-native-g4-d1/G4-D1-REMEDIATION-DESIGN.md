# MAYA TOOLVAULT — NATIVE G4-D1 REMEDIATION DESIGN

**FROM:** MAYA ARCHITECT
**TO:** FRIDAY / INDEPENDENT SECURITY REVIEWER
**STATUS:** DESIGN ONLY / TAKE=0
**DISPOSITION:** DESIGN_PREPARED_FOR_REVIEW; IMPLEMENTATION AND RUNTIME REMAIN BLOCKED

## 1. Exact baseline and scope

Repository VladChok/maya-toolkit. Native implementation: 8fcb80945453fe2e538dd86824454bd497d626ef. G4 preflight: 506aece42dcd9bd2dad4b8dcdd4296e7ff269bc4. Previous independent offline ACCEPT: 9ba8c5aa838253e8c08551c4a2a6c0e09b308a87. The architecture/security contracts at 8c8eec798993ae6d998d81f4ff8b61c4e7be4156 remain applicable.

D1 review branch: codex/toolvault-native-g4-d1-review, based directly on the Native implementation. Only the four D1 Markdown deliverables are added. Preflight is an evidence reference, not a claim that its findings have been corrected. Preflight B-01/B-02/B-03 are called G4-B01/G4-B02/G4-B03 here.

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

Keep tools/maya_native/run_isolated_maya.ps1 as a thin authorization/parameter wrapper. Replace its mutable parent-env / Start-Process / unbounded WaitForExit implementation with one new ordinary-CPython helper, tools/maya_native/g4_supervisor.py. It contains path policy, stable manifests, explicit child environments and Windows GUI supervision, with supervisor and watchdog roles in separate processes using the same reviewed file. It is outside toolvault/maya_native and must not import or edit the launcher. Use stdlib/ctypes only; launch the ordinary-CPython helper with -I -S -B -X utf8 to avoid user and global site-hook bootstrap. The -S option disables automatic site initialization; it is an ordinary-CPython bootstrap rule, not a Maya flag. [Python 3.13 command-line options](https://docs.python.org/3.13/using/cmdline.html#cmdoption-S). No service, driver, compiled binary, dependency install or product refactor.

PowerShell is the experiment controller. The supervisor helper and independent watchdog are two ordinary-CPython processes outside the GUI Job. Both verify retained controller/supervisor identities and finite deadlines. The supervisor owns the GUI Job and a separate companion Job containing only the watchdog; both Jobs use kill-on-close. The watchdog is assigned to its companion Job atomically, then receives one explicit non-inheritable GUI Job duplicate with query/terminate rights and the verified supervisor process handle. Neither Job handle enters GUI inheritance.

Controller death causes bounded owned stop. If the supervisor dies, OS closure of its companion Job kills the watchdog; closure of both GUI Job handles then kills the GUI tree. If the supervisor freezes, the separate watchdog explicitly terminates the GUI Job and the attested supervisor, which also closes the companion Job. If the watchdog dies/freezes, the controller/supervisor's independent deadline path stops the GUI Job. PowerShell retains the supervisor handle and a finite outer completion deadline. A finally block or heartbeat alone is never the safety mechanism.

The existing accepted JobGuard/WindowsChild is a source pattern, not a GUI-spawn API: its hidden/no-window child behavior and product scope must not be reused blindly. The external helper gets its own narrowly reviewed Win32 adapter. The launcher retains its server child Job and all existing identity checks.

### Lifecycle and ordering

| State | Required condition / next action |
|---|---|
| VALIDATE_READ_ONLY | Bind reviewed stage, implementation/hash, exe/hash, ordinary Python, host/token, resource policy, protected roots and allowed evidence parent. Resolve paths and controller identity. No filesystem write or target process creation. |
| SNAPSHOT_BEFORE | Read bounded, stable protected-profile manifests into memory; fail on reparse/read/identity/cap errors or incomplete enumeration. Missing root is an explicit state. |
| CREATE_OWNED_STATE | Exclusively create a fresh session root under the verified parent; reopen/revalidate identity before each write. Create isolated profile/temp/cwd/log/env/project directories. Persist before evidence. |
| PREPARE_SYNTHETIC | For approved Native stages only, build the accepted synthetic fixture with ordinary Python -I -S -B -X utf8 and the same owned TEMP/TMP. R0 has no store. Validate exit, strict output, store root/ID/revision. |
| ARM_WATCHDOG | Create/verify GUI and watchdog-companion Jobs; atomically start watchdog, transfer minimal explicit handles, complete bounded identity handshake. Arm independent controller/supervisor/watchdog deadlines and STOP; no GUI yet. |
| CREATE_SUSPENDED | Create target with explicit application path, environment and cwd using STARTUPINFOEXW + JOB_LIST + restricted HANDLE_LIST + CREATE_SUSPENDED. Assign to the GUI Job at creation, not afterwards. |
| ATTEST_BEFORE_RESUME | Verify returned process image, creation time and Job membership; check latched STOP/controller liveness/deadline; preserve target identity. No ResumeThread on failure. |
| RUN_BOUNDED | Resume once; wait on owned handles/events with remaining deadline. Drain bounded logs independently; no block on user input, pipe EOF or worker join. |
| STOPPING | Latch STOP permanently, reject new launches/resumes/clicks, attempt reviewed owned-window graceful close for at most 5 seconds, then terminate the owned GUI Job. |
| VERIFY_EXIT | Wait at most 5 additional seconds on target handles and query Job accounting; prove no owned descendants/listener. Unproved cleanup is INCOMPLETE, never successful exit. |
| SNAPSHOT_AFTER | Only after owned exit: fresh stable profile comparison and evidence finalization under bounds. Retain originals and all failure causes. |
| RETAINED | No automatic deletion. Controlled cleanup requires separate review and canonical ownership revalidation. |

Watchdog is armed before process creation. Any slow creation/attestation/log worker runs outside its deadline wait loop. STOP remains latched across a late CreateProcess result: the worker must terminate that result, never resume it. The watchdog must not share a thread/interpreter/GIL with the supervisor. It keeps minimal private stop evidence before terminating owned state without delaying safety. Supervisor crash closes its companion Job; companion termination closes the GUI Job duplicate, completing kill-on-close. Missing final evidence is recovered by an external read-only auditor, not by assuming finally ran.

Atomic JOB_LIST creation removes the running-or-suspended create-to-assign orphan window. Unsupported attributes, incompatible inherited/nested Jobs or Job membership failure refuse execution; there is no Start-Process/late-assignment fallback. [Microsoft creation attributes](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute). Job kill-on-close depends on the last handle; account for exactly the supervisor handle and one reviewed watchdog duplicate, whose lifetime is bounded by the separate companion Job. No target or unrelated process may retain a duplicate. [Microsoft Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects).

A Job is lifecycle supervision, not filesystem/token/network isolation. It cannot by itself protect owner data.

## 4. Paths and production boundary before writes

SC-02…SC-05 in the security contract are normative. The proposed helper admits only local fixed-drive paths under an explicitly approved existing evidence parent. The new session root must be absent; lexical GetFullPath/Resolve-Path/string-prefix checks are insufficient.

Reject drive-relative/relative, UNC/network/device/ADS, wildcard, dot/dot-dot and ambiguous trailing-dot/space components. Preserve valid Unicode, spaces and apostrophes. Check every ancestor and target via no-follow directory/file handles; reject all reparse tags, not just symlinks. Compare volume/file identity and normalized handle-derived components to the approved parent and protected roots. Reject root equality and ancestor/descendant overlap in either direction.

Protected roots include every owner Maya profile discovered through the actual Documents location and approved aliases, owner startup/module/shelf/library paths, installed Maya/third-party sources, unrelated evidence/source checkouts and existing session roots. The source checkout is read-only input, never a cleanup root. In a disposable account, supply the owner's roots explicitly from the external controller; do not infer them from the probe account's Documents folder.

Hold validated ancestor handles with deletion/rename sharing denied, or use reviewed handle-relative operations; revalidate each created component before traversal or writing. Reject hard-linked existing evidence files (link count not one); exclusively create new evidence files rather than overwrite a supplied name. Existing manifest input may be hard-linked: record it, do not modify it. Failure to obtain handles or distinguish identity is STOP, not a lexical fallback.

Snapshot first, then create/write; validation failure produces structured status to the controller only. Never create an error log at an invalid EvidenceRoot. Evidence creation cannot modify owner paths before the before manifest.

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

R0 launches no browser and can use no-breakaway Job containment. Before any Native N-1 authorization, independently prove the chosen default-browser dispatch uses an already-running external browser/approved OS broker outside the GUI Job, without capturing a persistent browser process. Use benign offline dispatch fixtures first, then separately authorized real-browser evidence in the disposable environment.

Do not enable general breakaway, change webbrowser/launcher behavior, detach arbitrary descendants, or weaken server ownership to make the test pass. If the actual route cannot satisfy both GUI containment and browser preservation, keep full Native G4 BLOCKED and request a separate architecture decision. No launcher modification is included in this write-set. The unchanged child Job must also function nested under the GUI Job. [Microsoft nested Jobs](https://learn.microsoft.com/en-us/windows/win32/procthread/nested-jobs).

## 8. Exact future implementation write-set

This is a proposal requiring a new implementation contract. D1 writes none of these files.

| Path | Future action / reason |
|---|---|
| maya_module/ToolVaultNative.mod | One-token condition correction only |
| tools/maya_native/run_isolated_maya.ps1 | Thin explicit wrapper; no env mutation or unbounded GUI start |
| tools/maya_native/G4-RUNBOOK.md | Correct prerequisites, supervisor invocation, evidence/STOP and R0/full-G4 gates |
| tools/maya_native/g4_supervisor.py | New external stdlib/Win32 path/environment/manifest helper with separate supervisor/watchdog process modes |
| tools/maya_native/g4_runtime_contract.v1.json | New strict contract template/schema vocabulary; defaults NOT_AUTHORIZED, explicit stage/pins/budgets/protected roots |
| tools/maya_native/offline_tests/g4_supervisor_checks.py | New explicitly invoked offline checks; not default test-discovery filename |
| tools/maya_native/offline_tests/owned_process_fixture.py | New benign fixed process fixture: event waits, child, bounded output and optional test listener |

Seven paths only: three modified, four added. No existing tests or CI policies changed. Runtime approval records and R0 control scripts are later separately reviewed artifacts, not implicitly approved template contents or additions to this write-set. Any need to touch toolvault/maya_native, core/backend/UI, shelf code, CI, production scripts or other paths stops implementation for scope review.

The test/review plan defines merge-free, pinned gates and failure evidence. The R0 authorization prerequisites define the separate permission boundary. **STOP FOR FRIDAY REVIEW.**
