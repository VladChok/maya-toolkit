# ToolVault Native EXP-01 / G4 preflight report

**Disposition: BLOCKED. STOP FOR FRIDAY REVIEW.**
This is a completed preflight, not authorization to launch Maya or mayapy. No Maya-runtime PASS or Native G4 acceptance is issued.

## Pins and scope

- Repository: VladChok/maya-toolkit.
- Reviewed implementation: 8fcb80945453fe2e538dd86824454bd497d626ef.
- Independent offline acceptance: 9ba8c5aa838253e8c08551c4a2a6c0e09b308a87.
- Architecture/security design: 8c8eec798993ae6d998d81f4ff8b61c4e7be4156.
- Review branch: review/toolvault-native-g4-preflight, based directly on the implementation.
- Host observations: 2026-10-12; Windows 10 Pro 22H2, build 19045.4957; PowerShell 7.6.5.
- Read the pinned G4 runbook, runner, architecture, security contract and independent report. Their SHA-256 ledger is E-02 below.

The four reports are the only repository changes. Maya, mayapy, shelf callbacks, catalog scripts, the Native server and a browser were not launched. No production module, shelf, preferences, userSetup, product/API/C.4/B10/Graphite, main or PR #2 was changed. System CPython was used only for read-only inspection and synthetic store construction.

## Prerequisite decisions

PASS means the explicitly described offline prerequisite was demonstrated. FAIL means an observed requirement is unsatisfied. NOT PROVEN means this build's runtime behavior remains unobserved.

| ID | Prerequisite | Result | Evidence and limit |
|---|---|---|---|
| P-01 | Installed Maya identity and executable locations | PASS | Registry, PE versions and hashes below. Running about/version and mayapy interpreter identity remain NOT PROVEN. |
| P-02a | Pinned module syntax conforms to Autodesk 2026 grammar | FAIL | maya_module/ToolVaultNative.mod:1 uses MAYA_VERSION; documented condition is MAYAVERSION. Actual parser consequence is NOT PROVEN. |
| P-02b | Relative module/shelf path arithmetic and file presence | PASS | Module "." maps to maya_module, Python ".." to checkout, shelves to maya_module/shelves. |
| P-02c | Effective module, Python and shelf discovery in installed Maya | NOT PROVEN | Setting the variables is not evidence that only these paths are searched or that the shelf loads. |
| P-03 | MAYA_APP_DIR confines startup, preferences and writes | NOT PROVEN | Documented purpose and installed source inspected; no internalVar or filesystem-write runtime trace. |
| P-04a | Installed Python startup source contains skip guard | PASS | basic.py:62 checks environment-key presence; gui.py:9 invokes this function. |
| P-04b | MAYA_SKIP_USERSETUP_PY suppresses all relevant Python userSetup execution | NOT PROVEN | End-to-end positive/negative canary control required. It does not establish MEL, package or Python-site-hook suppression. |
| P-04c | -noAutoloadPlugins is present and behaves as required | NOT PROVEN | Literal exists in maya.exe; installed behavior and alternate autoload routes not exercised. |
| P-05 | Complete effective startup/pref path closure | NOT PROVEN | Enumerated known installation, profile, module/package, environment and Python hook routes; effective paths and package execution remain unknown. |
| P-06 | Runner safely enforces isolation and bounded cleanup | FAIL | Lexical EvidenceRoot, incomplete environment isolation, inherited working directory, unbounded WaitForExit and no owned GUI Job/watchdog. |
| P-07a | Read-only real-profile before/after evidence | PASS | Valid complete snapshots compare exactly on filesystem fields, 2,843 files / 670 directories; no read errors/reparse points. |
| P-07b | Real-profile preservation during Maya execution | NOT PROVEN | Zero Maya executions. New manifests and write monitoring required at runtime. |
| P-08 | Synthetic GenerationStore requires no real user library | PASS | System Python fixture create/ingest/pin succeeded; no server or Maya. |
| P-09 | N-1 through N-10 preparation reviewed | PASS | Full matrix and special preparation in execution plan. Every runtime row is NOT RUN. |
| P-10a | Rollback and emergency STOP procedure specified | PASS | Risk/STOP matrix defines ownership, deadlines and evidence retention. |
| P-10b | STOP enforced by existing runner, including supervisor failure | FAIL | Existing runner has no enforceable bounded GUI ownership; native child ownership does not own Maya. |

## Installed identity

Registry HKLM:\SOFTWARE\Autodesk\Maya\2026\Setup\InstallPath reports MAYA_INSTALL_LOCATION = E:\apps\Maya_2026\Maya2026\.

| File | PE FileVersion / ProductVersion | Bytes | SHA-256 |
|---|---|---:|---|
| E:\apps\Maya_2026\Maya2026\bin\maya.exe | 26.3.0.3310 | 3,868,504 | 681191b037059d8c2dd824d8d94584aa3c60051ac6ab50311dd36b3c41989e95 |
| E:\apps\Maya_2026\Maya2026\bin\mayapy.exe | 26.3.0.3310 | 34,648 | 26379ed42b138fd9d82d8f0176930a8f2c28db4b8bf8b5ee5f6dd0e57750ba0c |
| E:\apps\Maya_2026\Maya2026\bin\python311.dll | 3.11.9 | 6,146,840 | 075815078cc67a7bcaf2889907810abbf0783426b1517d05911bf55ed630dab0 |

These are installed file resources, not a runtime version query. DLL metadata, syntax parsing and offline acceptance do not prove Maya compatibility. Get-Process observations found zero maya/mayapy processes.

## Blockers and confidence

**B-01, module grammar mismatch (high confidence, static):** the pinned token differs from the Autodesk 2026 module condition. Direct evidence is line 1 and E-02. A parser might reject, ignore or interpret it differently; no such outcome was observed. The older approved design shared this spelling, and offline acceptance explicitly deferred real module loading. Request a separately reviewed integration correction and new pin; none was made here. See [Autodesk 2026 module grammar](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-DEVHELP/files/Distributing-Maya-Plug-ins/DistributingUsingModules/Maya_DEVHELP_Distributing_Maya_Plug_ins_DistributingUsingModules_ModuleDescriptionFiles_html.html).

**B-02, runner containment and supervision gaps (high confidence, static):** lines 17–22 accept a new lexical path and create directories before the manifest; lines 36–58 change only nine environment keys; lines 60–61 start a GUI and wait without a deadline. There is no GUI Job or emergency enforcement. Current benign path/env observations reduce immediate exposure but do not repair these omissions.

**B-03, essential runtime isolation unknown (high confidence in absence of proof):** path redirection and two startup switches do not demonstrate effective import, package, shelf, plugin or write boundaries. Existing production Python/MEL startup scripts and shared modules/packages make the question material. The runbook explicitly says STOP before launch if startup suppression is unproven. Friday must review a contained R0 exception/probe contract; the present contract supplies no such authorization.

## Profile and synthetic evidence

The real root is C:\Users\vladek\Documents\maya. Valid before/after snapshots record relative paths, sizes, mtime_ns, file identity/attributes and SHA-256, plus directory metadata, root state, errors and reparse observations. They hashed 553,587,105 bytes under explicit 50,000-file / 2 GiB / 120-second bounds. Comparison of root, files, directories, reparse, errors and bytes_hashed is equal. JSON digests differ because capture-duration metadata differs.

Before SHA-256: b11f20e72d5c478326b6f00f749ad6b8af35e6f5e524c0adeade11004bae8744.
After SHA-256: 2d056d73d7a92b088ffab59ed302c1af359f4f66458279b5a905c3c2378fae1d.

The first collector ledger was INVALID: Windows DirEntry.stat supplied inode zero while Path.lstat supplied the actual file identity. Size/mtime controls matched; this was not evidence of profile changes. The invalid ledger is retained. Using Path.lstat on both sides produced the valid snapshots. This method correction did not alter the profile.

System CPython 3.13.15 created the existing synthetic fixture with isolated interpreter flags, owned TEMP/TMP, and no real library. Store ID store-d31b27922bc847a0a66a01b9edb69410; pinned revision dc3862ebb1205c8488c11654ef61ecff2b92d45c4081862516be9336fcd9379e. Store retained locally. Maya's Python/runtime execution remains NOT PROVEN.

## Evidence index

All raw evidence is local at C:\Users\vladek\Documents\ChatGPT\MAYA\toolvault-native-g4-preflight-evidence. Private profile names, installed source bodies and third-party script/module content are not published. This limits remote-only reproducibility; Friday can inspect the local originals and digests.

| Ref | Local file(s) | Purpose |
|---|---|---|
| E-01 | installation-and-environment.json; final-offline-checks.json | Registry/PE identity, hashes, host, current environment and process/parse observations |
| E-02 | approved-source-hashes.json | Exact reviewed source/contract hashes |
| E-03 | startup-path-inventory.json; module-search-direct-files-private.json | Existing profile startup paths and known module/package roots, including non-.mod files |
| E-04 | startup-static-facts-private.json; additional-startup-hooks.json | Installed source hash/line markers, AST facts, ancestors, extra direct Python hook search |
| E-05 | real-profile-preflight-before.json; real-profile-preflight-after.json; profile-comparison.json | Valid preservation evidence |
| E-06 | real-profile-first-invalid.json; manifest-validity.json | Rejected first scan and method correction |
| E-07 | synthetic-store-preflight.json | Synthetic-only construction and revision identity |
| E-08 | collect_readonly.py; collect_readonly_corrected.py; collect_after.py | Local collector implementations; never normal test discovery |

Completed: two valid complete profile snapshots; one retained invalid initial scan; one synthetic-store construction. Maya/mayapy launches: 0. N-1…N-10 iterations: 0, all NOT RUN. No arbitrary retry or sleep fix was introduced.

## Review action

Review the three blockers, authorize any runner/module correction separately, repin it, and review the contained R0 plan before granting execution. Existing runner must not be invoked as-is on the owner's account. Deliverable set is complete; readiness is BLOCKED. STOP FOR FRIDAY REVIEW.
