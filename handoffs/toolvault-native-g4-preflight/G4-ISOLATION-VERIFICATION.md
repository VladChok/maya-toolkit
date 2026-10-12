# G4 isolation verification

**Overall isolation: NOT PROVEN. Existing runner enforcement: FAIL.**
Implementation 8fcb80945453fe2e538dd86824454bd497d626ef; offline acceptance 9ba8c5aa838253e8c08551c4a2a6c0e09b308a87. Evidence refs E-01…E-08 are defined in G4-PREFLIGHT-REPORT.md. No Maya/mayapy execution took place.

## Module and environment semantics

Pinned maya_module/ToolVaultNative.mod:1 has MAYA_VERSION:2026. Autodesk documents MAYAVERSION:2026. This is a documentation-conformance FAIL; parser acceptance, version restriction and resulting module name/path are NOT PROVEN. Module paths may be relative to the description file, and the +:= operator appends a relative path. Module discovery is not limited to the .mod extension. [Autodesk 2026 module descriptions](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-DEVHELP/files/Distributing-Maya-Plug-ins/DistributingUsingModules/Maya_DEVHELP_Distributing_Maya_Plug_ins_DistributingUsingModules_ModuleDescriptionFiles_html.html).

Static arithmetic in this checkout resolves "." to maya_module, ".." to the checkout root and "shelves" to maya_module/shelves. These targets exist: PASS for presence/arithmetic only. Runtime moduleInfo, effective PYTHONPATH/sys.path, shelf discovery and shelf-save paths: NOT PROVEN.

Autodesk describes MAYA_APP_DIR as the user-data root set before startup; MAYA_ENV_DIR can redirect Maya.env. Module and shelf path variables add search locations alongside defaults; MAYA_PACKAGE_PATH supplies package discovery and PYTHONPATH/MAYA_SCRIPT_PATH affect imports/script lookup. Setting a ToolVault path is therefore not proof that other routes are excluded. [Autodesk 2026 file-path variables](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-EnvVar/files/GUID-228CCA33-4AFE-4380-8C3D-18D23F7EAC72.htm).

Module processing can add scripts, plugins, icons and other resource paths even when explicit path variables point to ToolVault. [Autodesk 2026 module installation](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-DEVHELP/files/Distributing-Maya-Plug-ins/DistributingUsingModules/Maya_DEVHELP_Distributing_Maya_Plug_ins_DistributingUsingModules_InstallingModules_html.html).

Current process, user and machine environment inspections found no relevant MAYA*, PYTHON* or TOOLVAULT_NATIVE* overrides. Process TEMP/TMP point to C:\Users\vladek\AppData\Local\Temp. This is a current-host observation, not an enforced environment policy. The runner changes only MAYA_APP_DIR, MAYA_MODULE_PATH, MAYA_SHELF_PATH, MAYA_SKIP_USERSETUP_PY, three TOOLVAULT_NATIVE keys and TEMP/TMP. It leaves other inherited settings and its working directory uncontrolled.

## Installed startup guards

Read, hash and AST inspection only; none of the following sources was imported or executed.

| Installed source under E:\apps\Maya_2026\Maya2026 | Evidence | Decision |
|---|---|---|
| Python\Lib\site-packages\maya\app\startup\basic.py | SHA-256 6923f9bb5e2c442d4c49fee4c4729e5ba996fe8a8eb484753937a62fb731407e; executeUserSetup:49, skip guard:62 | PASS: guard checks absence of MAYA_SKIP_USERSETUP_PY before Python userSetup search. Runtime suppression NOT PROVEN. |
| Python\Lib\site-packages\maya\app\startup\gui.py | SHA-256 b34fa40642383cf4c92f1caa2afa1e067a64c0573f6cbf516f5d974552065fc0; executeUserSetup call:9 | PASS: source calls guarded function. Actual startup ordering NOT PROVEN. |
| Python\Lib\site-packages\distutils-precedence.pth | SHA-256 2638ce9e2500e572a5e0de7faed6661eb569d1b696fcba07b0dd223da5f5d224; executable import statement exists | PASS: another startup-hook category exists. Whether/when used by Maya NOT PROVEN. |
| scripts\startup\initialPluginLoad.mel | SHA-256 5a5350b7fd176d13059eeb1e9e4722cab37e0997e2ae85377ea2551f01b06af3; autoLoader references:199,201 | Plugin startup source inspected. Installed command-line suppression and alternate routes NOT PROVEN. |

basic.py derives script paths from internalVar(userPrefDir/userScriptDir/userAppDir), adding preference, version and shared script/site-package locations to sys.path. Those actual destinations were not queried. Its safe-mode optionVar lookup/creation precedes the Python skip guard: skip is not a no-preference-write guarantee. Presence of the environment key, including value "1", is source-consistent; interpreting it as a universal boolean startup kill switch is unsupported.

The noAutoloadPlugins literal was found in the installed maya.exe without executing it. Older Autodesk command-line documentation describes suppression of plugin autoload, but is not installed-build proof and does not establish suppression of every module/package/startup script. [Autodesk command-line reference, 2022](https://help.autodesk.com/cloudhelp/2022/ENU/Maya-GettingStarted/files/GUID-2E5D1D43-DC3D-4CB2-9A35-757598220F22.htm).

Python userSetup placement is documented separately. There is an existing MEL userSetup too; Python skip cannot be assumed to cover it. [Autodesk 2026 Python initialization](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Scripting/files/GUID-640C1383-3FB8-410F-AE18-987A812B5914.htm).

## Startup and write-boundary inventory

| Route | Read-only observation | Required runtime evidence |
|---|---|---|
| Real C:\Users\vladek\Documents\maya, shared and versions 2022/2024/2025/2026 | Full file/directory manifest; 2026 Maya.env defines MAYA_SHADER_PATH; Python userSetup inserts a sys.path; MEL userSetup sources scripts; userPrefs/pluginPrefs exist | No owner-profile imports, source execution or writes; actual internalVar destinations |
| Shared real-profile modules | mGear.mod has a 2026 Windows declaration; modules\scripts\userSetup.py imports maya, maya.utils and mgear.menu | No production module startup in controlled session |
| Actual install modules | Seven direct description candidates: ATF, BonusTools, CamD.txt, fbx, MASH, sweep, xgen | Effective module list and resolved resource paths; unexpected plugin/module behavior evaluated |
| Shared C:\Program Files\Common Files\Autodesk Shared\Modules\Maya\2026 | Eight descriptions: Bifrost, LookdevX, MayaUSD, Arnold, PhoenixFD.module, Substance, VNN, VRayForMaya.module | Whether default search remains active after supplied variables |
| ApplicationPlugins roots | Program Files and ProgramData roots exist; ProgramData has ngskintools2 and zi_rail PackageContents.xml; zi_rail includes AutoLoad/PYTHONPATH metadata | Package processing, startup/load commands and import changes observed; no assumption that plugin switch disables package scripts |
| Per-user ApplicationPlugins and version modules | AppData\Roaming\Autodesk\ApplicationPlugins and real-profile 2026\modules absent; nominal C:\Program Files\Autodesk\Maya2026\modules absent because install is on E: | Confirm effective runtime discovery, not just nominal default paths |
| User Python site | C:\Users\vladek\AppData\Roaming\Python\Python311\site-packages exists | sys.path and user-site enablement, .pth/sitecustomize/usercustomize behavior |
| Installation Python/site paths | Installed .pth contains a startup import; installation startup sources exist | Loaded startup/import provenance |
| Inherited environment/current directory | No additional direct .pth/sitecustomize/usercustomize/userSetup hook in inspected user site, checkout/workspace cwd or install bin; no relevant inherited env overrides today | Explicit reviewed GUI environment and empty owned cwd; record effective paths |
| Project, log, crash, temporary and shelf-save locations | Existing runner controls TEMP/TMP and app dir, not all redirection variables or external facilities | Allowlisted destination observation and OS write monitoring, including outside real profile |

The direct module inventory contains 16 files, regardless of extension. The earlier recursive extension/package inventory has 37 entries but alone would miss CamD.txt. These are enumerations of inspected roots, not proof of the complete effective runtime namespace. Third-party module targets, deferred code, Python/package initialization and compiled startup can introduce additional paths. Path closure is NOT PROVEN.

All inspected ancestors of install root, real profile, implementation checkout and local evidence root had no reparse attributes. Valid profile snapshots had no reparse entries. This PASS observation does not substitute for runner checks at launch or stop races outside the stated same-user non-adversarial threat model.

## Required smallest runtime verification

No permissible offline action can establish actual internalVar resolution, startup dispatch, module/shelf discovery, quit hooks or write behavior. The smallest defensible installed-build startup test is a reviewed pair of short GUI starts with harmless positive/negative startup and autoload canaries, no ToolVault and no catalog. Run only in verified disposable OS containment, after runner review and separate Friday authorization. R0 details, bounds and controls are in G4-RUNTIME-EXECUTION-PLAN.md.

A single start with absent marker files is inconclusive: the controls might not have been discoverable. Querying paths after startup also cannot prevent an earlier escape. The current owner's-account runner is not adequate for these unknowns. Actual corrected module/shelf verification is a subsequent separately reviewed gate, not implicit authorization here.

## Boundary conclusion

Offline checks establish installed identity, source guard presence, current path metadata and preflight profile preservation. They do not establish installed Maya startup isolation. Essential isolation remains NOT PROVEN; known runner and module requirements FAIL. STOP FOR FRIDAY REVIEW.
