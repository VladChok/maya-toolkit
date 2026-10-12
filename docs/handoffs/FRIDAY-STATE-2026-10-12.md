# FRIDAY — Maya ToolVault transfer snapshot
Date: 2026-10-12 (Asia/Ho_Chi_Minh). Purpose: bootstrap a new Friday chat. **This is a historical handoff, not a claim that branches remain at these HEADs.**
Repo: https://github.com/VladChok/maya-toolkit

## Product and scope
Maya ToolVault aims to become a visual library/manager for scripts and tools in Autodesk Maya 2026. Implemented foundations include Graphite Registry Browser, Grid/List, category navigation, Inspector, versioned read-only API and controller; safe source/provenance/CI validation work exists across separate branches. Future install/update/execute operations are not accepted as product-ready. **Do not confuse ToolVault with the distinct Maya Asset Library for 3D geometry.**

## Roles
USER owns direction. FRIDAY = supervisor/acceptance authority. MAYA ARCHITECT = design/contracts. CODEX IMPLEMENTATION WORKER = builds code in bounded branches. INDEPENDENT REVIEWER = independently challenges pinned code. SEARCHER = deep donor/source audit. ARCHIVIST = cross-project research and historical synthesis. See `docs/roles/FRIDAY.md`.

## Track A — C.4 acceptance and B10
**Accepted offline validator I0.2.3:** implementation `f006e636958beb8e72950328ecdc611a2b7d3602`, independent ACCEPT review `634d61e17f9678c0c53706066586675937f80aa4`; report `handoffs/toolvault-c4-i0-2-3-a1/C4-I0-2-3-INDEPENDENT-ACCEPTANCE.md`. Reviewer ran 185 independent CLI cases; the two I0.2.2 findings (Unicode safe structured output, hard STOP vs incompleteness precedence) are CLOSED. CI `38195807693` attempt 1 Linux 309 PASS / 32 approved SKIP and Windows 341 PASS. **Offline contract only; external runtime ACCEPT impossible until authenticated evidence collector.** Manifest v3 832 mandatory slots (416/OS), inventory v5 341 IDs, thresholds v2 15 limit pairs remain unchanged.

**B10 diagnosis:** implementation/product baseline `f006e636...`; diagnostic commit `c27d694978924adc0bc2b9b3c0826f71be4b6911`; reports at `e22a1fda5799275e28a9106920b1861ba4d71030/handoffs/toolvault-c4-i0-3-b10/`; hosted diagnostic CI `38202504931`. Three reproduced Windows failures classified TEST_DEFECT with high confidence for **those traces only**. B10 switches Registry after Catalog A loads while Categories remains pending, gets revision B, removes A cards, and Playwright click target detaches before click. Linux E-01/E-04 each 200/200; E-02/E-03/E-05 each 1/1. Windows E-01 156/200 (153 pass, 3 failures, stopped after trace budget); hosted Windows E-02/E-03/E-04/E-05 INCOMPLETE, not passing. **B10 OPEN / DEFERRED P3**. Friday authorized `C.4-I0.3-W1`: bounded missing Windows E-02/E-03/E-04 (200 proven-ready iterations)/E-05 diagnostic, no product or B10 change. Then, subject to Friday review, narrow test readiness barrier before switching revision; no sleeps/timeouts/quarantine. `C.4-I1` trusted collector separately authorized in future, not implemented.

**L14 browser:** one historical Linux L14 FAIL in Native development CI `38240678731`, later passed unchanged; underlying cause **P3 OPEN**, not B10 evidence.

## Track B — Native launcher for Maya
Searcher reviewed 18 donor projects; Friday chose shelf → external browser rather than immediate PySide6 dock or QWebEngine. Architect design branch `review/toolvault-native-exp01-design@8c8eec798993ae6d998d81f4ff8b61c4e7be4156`, docs `handoffs/toolvault-native-exp01/`. Decisions D-1..D-6: externally opened browser; launcher-owned child only; Windows exclusive effective endpoint before bind; OS-assigned port; registry-only synthetic isolated store; isolated `.mod` + `MAYA_SHELF_PATH` without userSetup.py modifications.

Native implementation `8fcb80945453fe2e538dd86824454bd497d626ef` on `codex/toolvault-native-exp01` from accepted W3.2 baseline `705020b2f090e4579eaa608542538298a654b1e5`; **exact 11 new files, no edits to existing files**. Evidence/report `review/toolvault-native-exp01-report@2a294518a2a8607032d121c8d870e1c008d4085d`, `handoffs/toolvault-native-exp01-i1/`. Final CI `38241581162` attempt 1, 34 Native PASS/OS, 77 browser PASS/OS, JS 46 PASS/OS, HTTP 24 PASS/OS, fixtures pass. Historic CI `38239890348` and `38240678731` failed on earlier SHA and remain recorded. Independent scoped T1/T2 **ACCEPT** report `9ba8c5aa838253e8c08551c4a2a6c0e09b308a87`, path `handoffs/toolvault-native-exp01-a1/NATIVE-EXP-01-A1-INDEPENDENT-REPORT.md`. Windows Job Object ownership before execution, nonce/PID/port/listener, effective socket endpoint and cleanup were independently challenged with ordinary Windows Python. Still **NOT PROVEN in Maya/mayapy 2026**.

**Current Friday authorization:** `G4-PREFLIGHT` only, to Maya Architect/runtime verifier. Read `tools/maya_native/G4-RUNBOOK.md` and `tools/maya_native/run_isolated_maya.ps1` at Native SHA. Verify actual Maya build, module syntax, shelf discovery, isolated MAYA_APP_DIR, startup suppression, user-profile read-only before/after manifests, no reparse/symlink escapes, temp synthetic GenerationStore, N-1..N-10 matrix and emergency STOP. Do not launch Maya or mayapy yet. Preflight deliverables: `G4-PREFLIGHT-REPORT.md`, `G4-ISOLATION-VERIFICATION.md`, `G4-RISK-AND-STOP-MATRIX.md`, `G4-RUNTIME-EXECUTION-PLAN.md`. Maya runtime G4 requires separate authorization; no production shelf/prefs changes allowed.

## Track C — Graphite Web/Vibe
Archivist research `review/toolvault-vibe-web-cross-project-2026-10-12@7cdf969bfec3c60777bec58a3af4344bb1a0c48d`, docs `docs/research/toolvault-vibe-2026-10-12/`. Several donors: `code-engine` Node AI checks/evidence, `structura` + upstream `di-sukharev/vibe` Astro/Bun website patterns, `Graph_UI`, `ReelGen` real JS/CSS donors; `cloudberry` and `UI-Skin-Generator` design proposals. ToolVault already has vanilla JS Graphite Catalog, Grid/List, Inspector, request controller, browser tests. **Friday accepted Option A** local minimal presentation changes; B shared frontend framework deferred; C external shell optional experiment only. Graphite A0 at Maya Architect for pinned UI baseline, design tokens, allowed write-set and visual regression spec. No A1 implementation approval on snapshot.

## Donor research security
Source-level warnings: Plugget destructive copy/uninstall lacks rollback; AniKin alters userSetup.py and has inconsistent versions; Studio Library walker followlinks=True. Do not transplant these behaviors. Do not copy donor source without license audit.

## Current state/next handoffs
1. Native launcher: scoped A-1 T1/T2 ACCEPT. **Next: Maya Architect G4 preflight** (no Maya execution). Wait for its report before authorizing actual G4.
2. C.4: offline validator I0.2.3 independently accepted. **Next: B10 Windows readiness W1 diagnostics** (already authorized), then consider test-only fix and independent review.
3. Graphite: A0 design at Maya Architect. Keep separate branches/write-sets.
4. L14 P3 stays open; do not mask or mark fixed based on green rerun.
5. Do not start C.4 trusted collector, merge, production install, Maya runtime, script-execute API, or shared frontend extraction without explicit new permission.

## Operational transfer instructions
New Friday: read this snapshot and role profile, validate the current Github branches/commits/reports before taking action; ask user for the **latest worker report** only if not provided in the new conversation. Continue with Friday verdict and scoped next handoff. All historical CI attempts preserved; do not treat branch names as immutable. Prefer commit pins. Latest completed milestone at snapshot is Native EXP-01 independent offline T1/T2 ACCEPT. This handoff branch contains documentation only and is not a merge proposal.
