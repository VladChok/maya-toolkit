# G4 runtime execution plan

**Prepared only. Status: BLOCKED. No execution authorized.**
Pinned implementation 8fcb80945453fe2e538dd86824454bd497d626ef; independent offline acceptance 9ba8c5aa838253e8c08551c4a2a6c0e09b308a87. Existing G4-RUNBOOK.md remains binding, including STOP before launch if startup suppression is unproven. This plan does not override that gate.

## Review gates

G0: Friday reviews all four preflight reports and the retained evidence. Authorize any module/runner integration corrections separately, review them independently and record their new implementation SHA. The present .mod grammar FAIL, path/env containment FAIL and GUI-supervision FAIL must be resolved before a startup probe. No correction was made during preflight.

G1: Review a dedicated startup-probe contract that explicitly addresses the runbook's unproven-startup STOP. Use a verified disposable Windows account or VM with the owner's profile inaccessible, a reviewed installation/shared-module view, and valid licensing. Establish this boundary without modifying the owner's production profile, shelves, prefs or scripts. Creating the account/VM, changing ACL/licensing, installing a monitor and executing Maya are not authorized now. If containment cannot be established, stay BLOCKED.

G2: After separately authorized R0 establishes the build's startup/path behavior, Friday reviews its evidence before authorizing ToolVault module/shelf verification and the complete N matrix. Do not call the launcher or use a status label as readiness proof.

## Smallest safe installed-build startup probe: R0

No ToolVault module, shelf, catalog, GenerationStore, native server, browser or scene file is used in R0. Only fixed reviewed control code and benign isolated canaries are allowed. The GUI executable must match the recorded E: installation and hash, or be re-reviewed if transferred/updated. No mayapy launch is necessary for this GUI-startup question.

Two short GUI starts provide the minimum positive/negative comparison for both suppression mechanisms:

| Start | Isolated setup / flags | Required evidence |
|---|---|---|
| R0-A positive control | Fresh owned profile; PY skip key absent; autoload suppression flag absent. Reviewed harmless userSetup.py writes an owned marker. Reviewed harmless Python plugin has only controlled registration/marker behavior and is configured for autoload in this isolated profile. | Both canaries demonstrably discover/load. Positive-control failure makes the test INCOMPLETE; marker absence cannot prove suppression. |
| R0-B suppressed case | Different fresh owned profile with equivalent reviewed fixtures; MAYA_SKIP_USERSETUP_PY=1 and -noAutoloadPlugins. | Python userSetup marker absent; benign plugin absent from loaded-plugin list and no plugin marker. Compare startup provenance to R0-A. Record MEL behavior separately; never assert the Python key covers MEL. |

Preparing pluginPrefs/canaries is permitted only inside these separately authorized disposable profiles. Never copy the owner's prefs/pluginPrefs/userSetup. Default product/bundled plugins must be distinguished from autoload canaries; an unrelated bundled plugin's presence alone does not refute suppression. Use reviewed startup instrumentation that is independent of userSetup suppression, with observed ordering and bounded output. Do not add arbitrary retries or fixed sleeps.

During each start, record actual about/API/build identity, sys.version/sys.executable, internalVar userAppDir/userPrefDir/userScriptDir, effective Maya.env/module/shelf/script/plugin/package paths, module list/resolved paths, sys.path/site state and loaded-plugin/startup provenance. Allowlist metadata; do not dump real user script bodies or environment secrets. An OS write/read-boundary trace is required because a query after startup cannot detect/prevent all earlier escapes. Compare new real-owner profile manifests where accessible from the external supervisor, without exposing them to the disposable process.

Proposed R0 resource limits for Friday review: one GUI at a time, two starts total, 120 seconds per start including startup/evidence, five seconds graceful stop then owned-handle termination. No automatic retry. Cap raw logs at 25 MiB/start and trace evidence at 250 MiB/start; cap/error means INCOMPLETE. Profile scans retain 50,000-file / 2 GiB / 120-second bounds and fail on incomplete, unstable or unreadable entries. These are proposed safety budgets, not revised acceptance thresholds. The watchdog must survive controller failure.

R0 passes only with valid positive controls, exact suppressed-case evidence, expected isolated effective paths, no owner reads/writes/exec routes, complete exit proof, and complete bounded evidence. Any escape/hang/incomplete control stops the sequence. Lack of path access under OS containment must be recorded as boundary evidence, not silently ignored runtime errors.

A subsequent reviewed module/shelf probe must use the corrected, newly pinned module and controlled shelf, record moduleInfo path/name and exact imported ToolVault root, and observe shelf loading/save destinations. ToolVault browser/server opening begins only at N-1 after authorization. Remaining Native quit/scriptJob, browser and abnormal-termination compatibility is not inferred from R0.

## N-1…N-10 matrix and special preparation

All rows are currently **NOT RUN; completed iterations = 0**. This preserves the full approved matrix without changing acceptance thresholds or product behavior.

| ID | Approved runtime target | Special preparation and direct evidence |
|---|---|---|
| N-1 | Isolated module/shelf loads; external Graphite Registry opens; owned child/Job/listener/health/static | New reviewed implementation pin and synthetic store revision; actual module/shelf/import paths. Capture child PID + creation time/executable, Windows Job proof, exact exclusive loopback endpoint, health response and static response, browser URL/screenshot and GUI log. A label or successful opener alone is insufficient. |
| N-2 | Missing store/unavailable generation gives explicit message; no browser or orphan | Separate controlled missing, invalid and unpublished synthetic-store scenarios as applicable to the accepted contract. Observe error, opener not called/no new browser action, child exit and no owned listener. Preserve first failure. |
| N-3 | Foreign8765 untouched; own dynamic port; endpoint exclusive, wildcard detected | Independently owned harmless fixture listener on 8765, with pre/post identity. Use approved effective-endpoint conflict/wildcard fixture and exact bind evidence. Never change or kill an unrelated real listener. |
| N-4 | Ten clicks produce one child and one quit scriptJob | Fixed ten-click sequence; record initial/final and per-click child identities/counts and listJobs. Await observed state transitions within approved bounds, no sleeps/retries hiding races. |
| N-5 | Focus uses same verified URL after debounce | Observe opener calls/time/URL and accepted debounce behavior. New browser tabs are allowed and recorded. User browser is not owned or closed by the launcher. |
| N-6 | Normal Quit, owned forced termination, restart leave no old child/listener | Separate sessions/phase boundaries and independent GUI watchdog. Verify owned Maya identity before kill, child Job/exit/listener closure and fresh restart. Run destructive phase last, with explicit stage authorization; do not terminate owner's ordinary Maya. |
| N-7 | Unicode root/profile/TEMP; spaces, apostrophe, Cyrillic | Review copied/staged source identity and synthetic fixture paths; cover all named path classes. Begin only after simpler controlled R0 startup evidence. Capture exact path resolution and no quoting/env leakage. |
| N-8 | Loopback-only access | Observe endpoints/network activity under reviewed monitor. Physical network disconnect or adapter change requires separate user approval; otherwise that subcase is NOT RUN, not PASS. |
| N-9 | Exact real-user manifests; no global module/shelf installation | Fresh stable file and directory snapshots, root/absence/error/reparse states, before/after comparison and write trace. Any mismatch STOP. Offline preflight equality is not runtime N-9 evidence. |
| N-10 | Hostile-looking synthetic names display as text; no execution | Separately reviewed synthetic Batch with data-only adversarial-looking labels; no real script/candidate/catalog execution. Browser/GUI screenshot, rendered-text check and execution-negative instrumentation. Default fixture alone does not cover this case. |

Suggested order after Friday authorizes full G4: N-1, N-2, N-3, N-4, N-5, N-7, N-8, N-10, normal-Quit/forced/restart N-6, with N-9 boundaries around every session. Friday must approve full-stage runtime/resource/evidence budgets; the R0 proposal above does not supply them. Stop each stage on its first failure; do not quarantine, retry through or patch product behavior.

## Evidence contract and handoff

For every runtime stage record reviewed SHA, installed build/hash, ordinary-Python identity, GUI-reported Python identity, browser identity, environment policy, canonical owned paths, fixture/store revision where applicable, session/phase identifier, exact process ownership, lifecycle times, commands, bounded logs, screenshots and exit/boundary evidence. Store raw user/path information privately, publish redacted references and digests. Keep the first failure and original trace before any separately authorized follow-up.

Each N row receives PASS/FAIL/BLOCKED/NOT RUN with direct artifacts. If a target begins but evidence, control, resource budget or cleanup is unfinished, annotate INCOMPLETE explicitly and never PASS. Distinguish "not started" from "started but incomplete." Missing Job/TCP proof, imports outside review, profile differences, endpoint co-binding, failed Maya hooks or real-library intake are STOP triggers.

Use the reviewed ownership-based STOP/rollback procedure from G4-RISK-AND-STOP-MATRIX.md. No broad process-name kill, browser closure, production profile restoration or source fix during verification.

## Current completion

Preflight deliverables: complete. Runtime starts: 0. N-1…N-10: 0 iterations, NOT RUN. Essential runtime behavior remains NOT PROVEN, so **BLOCKED** is the current authorization-readiness result. STOP FOR FRIDAY REVIEW.
