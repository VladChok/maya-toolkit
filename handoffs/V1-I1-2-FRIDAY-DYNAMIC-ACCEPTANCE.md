# TOOLVAULT V1-I1.2 — FRIDAY DECISION / INDEPENDENT DYNAMIC ACCEPTANCE

**FROM:** Friday / Maya ToolVault  
**TO:** Independent browser QA / UI verification worker  
**TYPE:** Narrow acceptance verification  
**STATUS:** ISSUED / TEST-ONLY / TAKE=0 / NO PRODUCT WRITES  
**TARGET:** implementation `ba09c7262227e3edc922094c78adb87579da3fe3`  
**BASE:** `d6ed192dc3a66b9cef134716edee2fa7a1b79afb`

## Friday decision

UI Architect returned **CONDITIONAL ACCEPT** based on inspection of 43 screenshots and source files, but reproduced **0 WebM and 0 independent live browser runs**. No confirmed P0/P1 defect was identified in the visual review.

- **P2-01**: Verification below initial fold. **DEFER**; not a merge blocker.
- **P2-02**: Pointer Show all lacks a visible focus-transfer marker. **DEFER** as a small usability enhancement unless the independent dynamic test shows a concrete navigation failure. Do not change UI merely to satisfy aesthetics.
- **MERGE:** **BLOCKED** until one independent dynamic run satisfies the acceptance matrix. Do not change `main`.
- **No new redesign.** Do not modify P12, API, registry schema, taxonomy, icons, or product code.

## Fixed inputs

- Repo `VladChok/maya-toolkit`
- Implementation commit `ba09c7262227e3edc922094c78adb87579da3fe3` (**pin checkout here**, do not mistake the later handoff-only commit for product change).
- `docs/ui/V1-I1-2-GRAPHITE-INSPECTOR.md`
- `handoffs/v1-i1-2-inspector-evidence/README.md`
- `handoffs/v1-i1-2-inspector-evidence/inspector-matrix.json`
- Existing test suite `tests/test_toolvault_registry_inspector_v12.py`
- Synthetic Registry only; no live intake, install, filesystem scanning or Maya runtime.
- Prior UI Architect report supplied to Friday in conversation; its statements are reported evidence, not independent dynamic proof.

## Independent acceptance: one bounded browser session

Use a fresh local checkout/worktree at the pinned commit and actual Chromium/Playwright (or an equivalent browser automation environment). Independently execute and observe the following, not merely replay the old test assertions:

1. **Show all / Show first** at 1500x900 and 390x844: pointer click and keyboard Enter/Space; verify first newly revealed row is scrolled into unobscured view, keyboard focus is visible, collapse returns focus to the toggle. Record if pointer lacks a visual cue; classify it P2 unless it causes actual loss of place.
2. **Tab / Shift+Tab**: traverse into/out of Inspector and between expand controls; no keyboard focus trap or invisible focus.
3. **Resize 901→900→899 and 390→1180** with both Catalog and Inspector active; selected record, sticky identity and reading point remain visible, not obscured by top inset.
4. **Back after list expansion**: selected family remains visible on return, with origin/focus restore.
5. **409 / 503 recovery and 413 bound**: requests, retry and recovery focus; unavailable is not presented as empty, no invented Installed / Compatible / Verified states.
6. **Independent pane scrolling**, evidence continuation and New evidence boundary; verify scrolling one pane does not unexpectedly scroll the other.

Prioritize actual browser interaction and short recordings of the 3 brittle flows: pointer Show all at 390, 901→900 resize, Tab→Back after expand. Use the already-supplied WebM for reference if playable, but **do not count author videos as independently executed scenarios**.

## Evidence contract

Return a concise table with each scenario **PASS / FAIL / BLOCKED / NOT RUN**. For each observed failure provide: reproduction steps, viewport, exact expected vs actual behavior, screenshot or new WebM path, severity P0/P1/P2, and targeted correction.

Record test environment (OS/browser/version/viewport/device scale/commit), source-vs-new evidence attribution and exact test commands. Treat reported CI and older videos as supporting context only. If browser tool again fails with `failed to write kernel assets`, mark **BLOCKED**, supply error and do not substitute screenshots for dynamic proof.

## Exit gate

- **DYNAMIC ACCEPT:** all critical scenarios independently PASS, with no new P0/P1; P2 items may be deferred. Then Friday may authorize a separate merge-ready review, **not an automatic merge**.
- **DYNAMIC FAIL:** any reproduced P0/P1. Stop, identify minimal implementation fix task, rerun relevant regressions.
- **BLOCKED:** no independent functioning browser runner. Keep current CONDITIONAL ACCEPT, no merge. Escalate environment/tooling only, not UI redesign.

## Stop / authorization boundary

**TEST-ONLY / TAKE=0.** Do not commit product changes, alter evidence, create synthetic claims of verification, merge branches or change `main`. Return the dynamic acceptance results to Friday.
