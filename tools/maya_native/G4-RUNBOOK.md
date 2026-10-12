# Native EXP-01 — prepared G4 runbook

PREPARED ONLY. I-1 authorizes T1/T2; do not execute this script, Maya,
mayapy, or an actual shelf callback without separate Friday G4 authorization.
T1/T2 establish no Maya-runtime PASS, Maya compatibility, or final ACCEPT.

## Pins and prerequisites

Record reviewed implementation SHA, baseline `705020b2f090e4579eaa608542538298a654b1e5`
and design `8c8eec798993ae6d998d81f4ff8b61c4e7be4156`.
Require independent I-1 review. Record Windows build, Maya 2026 exact build,
mayapy version (G4-only), system Python and browser version.
Verify Autodesk's current module syntax, shelf discovery, quitApplication,
scriptJob, MAYA_SKIP_USERSETUP_PY and -noAutoloadPlugins before launch.
If startup suppression cannot be proven, STOP before Maya starts.

## Isolated session

After separate G4 authorization, invoke `run_isolated_maya.ps1` with explicit
`-MayaExe`, `-SystemPython` (ordinary CPython), new `-EvidenceRoot`, and
`-FridayAuthorizedG4`. The switch is a scope guard, not human authorization.
The script sets a Unicode MAYA_APP_DIR, TEMP/TMP, module and shelf paths,
and creates only a synthetic GenerationStore. Do not install the module
in the user's Maya profile or use a real library.
Before/after manifests record names, sizes, UTC mtimes and SHA-256 under
the default Documents/maya profile, including shelves and userSetup.
Unexpected profile paths or reparse points need review. Retain the isolated
store/evidence for Friday; later cleanup must verify the exact owned path.

## Actual Maya runtime matrix

| ID | Evidence to record independently in Maya |
|---|---|
| N-1 | Shelf loads via isolated module; external Graphite Registry opens; owned child PID/Job/listener/health/static; screenshot and log |
| N-2 | Missing store/unavailable generation give explicit messages; no browser or orphan process |
| N-3 | Foreign8765 listener untouched; own dynamic port; same effective endpoint exclusive, wildcard detected |
| N-4 | Ten clicks: one child and one quit scriptJob; compare listJobs |
| N-5 | Focus uses same verified URL after debounce; new browser tab is allowed and recorded |
| N-6 | Normal Quit, forced termination of this isolated Maya PID, restart: no old child/listener |
| N-7 | Unicode root/profile/TEMP, spaces, apostrophe and Cyrillic |
| N-8 | Observe only loopback access; physical network disconnect requires separate user approval, otherwise NOT RUN |
| N-9 | User manifests exactly equal; no global shelf/module installation |
| N-10 | Hostile-looking synthetic names display as text; no script execution |

Label each row PASS/FAIL/BLOCKED/NOT RUN with artifacts. Keep first failures.
Browser belongs to the user and is not closed by the launcher.
For N-10 prepare a separately reviewed synthetic Batch containing hostile-looking
names; never use a real candidate/script. The script's default fixture alone
does not prove this visual runtime case.

## STOP and assumptions

STOP for prefs changes, imports outside the reviewed root, missing Job/TCP proof,
co-binding the effective endpoint, failed Maya hooks, or required live intake.
No product/API/UI corrections are authorized by this runbook.
Maya imports, mayapy availability/flags/Python version, module relative paths,
shelf loading, scriptJob quit/close semantics, browser opening from Maya, and
abnormal Maya termination remain NOT PROVEN pending G4.
Submit evidence for Friday review; no runtime PASS or final ACCEPT is issued here.
