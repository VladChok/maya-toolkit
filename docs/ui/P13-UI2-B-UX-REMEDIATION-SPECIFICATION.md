# P13.UI.2-B UX Remediation Specification

**Status:** DESIGN SPECIFICATION / READY FOR FRIDAY REVIEW / IMPLEMENTATION HOLD / TAKE=0  
**Date:** 2026-10-10 (Asia/Krasnoyarsk)  
**Product baseline:** `VladChok/maya-toolkit@d647a5b5557f291086f5d7dfd941bec0f440fe43` (`codex/p13-registry-browser`).  
**Evidence:** `review/p13-ui2a-interaction-evidence@cd4e39a4e673858ce58d0f402c49dc58723d75e9`. [Report](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/interaction-report.md), [matrix](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/interaction-matrix.json), [capture script](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/capture_interactions.py). Git comparison shows only the evidence handoff folder was added to the baseline.  
**Previous review:** [P13.UI-E2 ledger](https://github.com/VladChok/maya-toolkit/blob/8bdc87b987fc5e354ca61bd28ba5ea3fa51fbf34/docs/ui/P13-UI-ISSUE-LEDGER.md).

## 1. Evidence and specification boundary

The pack contains **39 PNGs, 13 WebM recordings and 53 observations (34 PASS / 19 FAIL / 0 BLOCKED)**. The observations are the capture author's measurements; this review did not rerun P13. All 35 viewport PNGs were opened and visually inspected. The four very tall full-page PNGs were fetched but the image renderer returned “image content omitted because it could not be processed”; their geometry is assessed from the matrix and viewport frames, not independent full-page visual inspection.

The 13 recording paths, sizes, declared SHA-256 values and generating scenarios were inspected. **Direct WebM playback was unavailable**: the available runtime returned `trusted Node process exited unexpectedly; kernel reset`. No claim of watching the videos is made. Dynamic behavior below is supported by the report, matrix, capture script and before/after viewport images. The asset appendix explicitly records these limits; independent video playback remains an evidence check, not a reason to invent a different navigation result.

Environment: headless Chromium 141.0.7390.37, Playwright 1.56.0, Python 3.13, Linux, scale 1, light scheme, synthetic 60/61-family Registry v1 and missing-file 503. Mobile uses touch emulation for tap but **wheel scrolling**, not real swipes. Long data include 120-character names, a 66-character unbroken word, 512-character summaries/claims and six long category IDs. No real user library or installation state is tested.

This document specifies **future Browser presentation changes only**. P0/P1/P2 follow Friday's priorities. The P0 clipping is a loss of visible identity/status; the evidence does not demonstrate corruption of Registry data. Product code, P12 adapter, Registry API and Floot receive no changes in this task.

## 2. Findings that determine the fix

| Evidence IDs | Established result | Remediation consequence |
| --- | --- | --- |
| E2/E4 at 1180 and 390; E1 at 390 | Unbroken name enlarges the row's intrinsic width. At 1180, name ends x=612 beyond row x=519; at 390, x=608 beyond x=381. Verification is cut by about 87/221 px. Document width can still equal viewport width. | P0 must check descendants and pane clipping, not only document horizontal scroll. |
| A1–A5 at 390/900 | Inspector becomes visible and heading is focused. Selection survives. No return button; manual return takes 3/2 wheel steps (1800/1200 px), without original scroll restoration. | Preserve working entry; add explicit return and context restoration. |
| B1–B7 | Hover and selected backgrounds identical; other style cues also identical. Keyboard row focus already has a 3 px outline; arrows/Enter/Space work. | Distinguish hover/selected without regressing working keyboard focus. |
| C1–C3 mouse/keyboard | Both paths focus and reveal evidence 21. Keyboard ring is visible; mouse ring absent. | Add a visible “new evidence starts here” cue for pointer activation, retain keyboard behavior. |
| D1–D5 mouse/keyboard | 503 detailed message repeats twice. Retry correctly restores 30 rows, eight categories and revision with no fixture requests; 409 clears old data and reloads the new revision. Focus after either recovery is `body`. | Fix view focus lifecycle and duplicate messaging; keep recovery/data logic intact. |
| E5 at 1500/1180 | Inspector taller than Catalog by 2639/3838 px in measured state. | Redesign wide reading layout after the critical fix pass. |
| E badge geometry | Badge is 408×38 at 1500/1180, 369×59 at 900, 153×100 at 390. Viewport PNGs show the uneven multiline pill. | Responsive badge layout correction, without approving a new palette. |

Primary clipping frames: [1180](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-1180x820-3-unbroken-name-row.png), [390](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-390x844-3-unbroken-name-row.png). State frames: [hover + selected](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/B-3-hover-other-row-while-selected.png), [keyboard focus](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/B-5-keyboard-focus-on-selected-row.png), [mouse evidence](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/C-mouse-2-after-load-more.png), [keyboard evidence](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/C-keyboard-2-after-load-more.png), [503](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/D-503-keyboard-1-unavailable.png).

## 3. Required changes and acceptance criteria

### R0.1 — P0: contain catalog text and preserve both statuses

**Scope:** row button, its grid children, category text, status-line and chips, package/evidence metadata; Inspector headings, metadata, packages, claims and evidence receive the same safe text-containment rules.

**Required behavior:** full family name wraps naturally, including unbroken tokens. Row height grows with content. Inventory and Verification each retain their complete label and exact value and may occupy separate lines. The minimum fix has no name/status ellipsis, fixed-height crop, line clamp, tooltip-only substitute or horizontal scrolling requirement. Preserve original text/IDs; visual wrapping must not alter values or accessible names.

**Implementation guidance for a later worker:** address intrinsic sizing with zero-minimum grid tracks, shrinkable children (`min-inline-size: 0`), available-width constraints and `overflow-wrap: anywhere` where needed. A status chip must itself be allowed to wrap within its parent. Scope overrides to P13 `registry.css`; P10 shares `tokens.css`. Do not hide overflow as the repair: hiding makes the current failure harder to detect.

**Acceptance R0.1:** at 1500×900, 1180×820, 900×900 and 390×844, inspect all loaded rows in the synthetic long fixture, including family-003 and repeated unbroken names. Every name, category, Inventory label/value, Verification label/value, count and grade must fit its containing row/pane. Descendant bounds may exceed a container by no more than 1 CSS px for rounding; text/content widths must not require horizontal pane scrolling. Complete names and values remain in DOM/accessibility output and visually available through ordinary vertical scrolling. Zero `paneClipped` entries and zero offscreen-x offenders; document width alone is insufficient. Captured row screenshots must show full Verification, not just its leading “V”.

### R0.2 — P0: protect important mobile detail fields

**Required behavior:** Inspector family title/ID, categories, both statuses, provenance, package identifiers/labels, claim scope/class/value, evidence claim/limitations and unavailable-field labels remain readable at 390 px. Long tokens wrap; label/value metadata stacks vertically. Actions can wrap text and grow vertically. Ordinary continuation below the viewport is valid; cutting text at a box edge is not.

**Acceptance R0.2:** test long synthetic tokens in each listed field, not only family names; review Inspector screenshots from top through unavailable fields at 390 px and 1180 px. No horizontal clipped descendants, overlap, fixed-height text loss or font-size reduction to force fit. Entire fields are reachable via vertical scroll. This extends the confirmed catalog failure defensively; the current pack does not prove every Inspector field is broken.

### R1.1 — P1: explicit mobile/tablet return

**Minimal design:** retain P13's stacked Catalog→Inspector layout at ≤900 px. Add a native **“Back to selected family”** button to the Inspector heading area; when no valid row origin exists use **“Back to Catalog”**. It remains reachable while reading the Inspector via a sticky Inspector heading/return area constrained to that pane. No modal, backdrop, focus trap, new tabs or router is required for the fix pass.

**On selection:** capture current catalog context immediately before activating the family. After the detail pane has rendered its loading/ready shell, place its heading immediately below the available viewport top inset (target 16 px), then focus the heading without a second browser-driven scroll. Show the selected family's identity in loading/error detail copy when safely available from the current revision.

**On Back:** one click/tap or Enter/Space activation returns to the originating row, restores its prior viewport offset and focuses that row. Keep query/category/sort, loaded pages and selected ID. Returning is a view action: it must not reload Catalog, append pages, clear selection or refetch detail. Keep Inspector data in the existing P12 state; no stale payload is retained in a separate view cache.

**Acceptance R1.1:** reproduce A at both 390/900 with family-020 and after catalog pagination. After selection, Inspector heading and Back button are visible without manual scroll. From deep within Inspector, return takes one action and no wheel steps. The selected row has `aria-selected=true`, activeElement is its option button and the row is fully visible if its height fits the viewport. Touch tap and real swipe scrolling require a fresh verification; wheel evidence does not prove swipe behavior.

### R1.2 — P1: restore context and scroll anchor safely

View-only return record:

| Value | Purpose |
| --- | --- |
| `familyId`, query/category/sort signature, catalog revision | Validate identity and whether the same browsing context still exists. |
| Origin row's viewport top offset; document/pane scroll offset | Restore perceived position even if Inspector's height changed. |
| Focus target kind and stable ID; input method | Restore DOM identity and choose focus cue. Store IDs, not detached node references. |

Same-revision return restores the row anchor within **±4 CSS px** of its recorded viewport offset after layout settles, with scroll clamped to legal bounds. Focus uses `preventScroll` after anchor positioning so default focus scrolling cannot undo restoration. If the row is taller than the viewport, align its top below the inset rather than claiming the whole row fits.

Changing query/category/sort invalidates the old position snapshot. A revision change invalidates old pixel/page context; preserve only intended family identity for explicit reload. If the row no longer exists in currently loaded pages, do not fetch additional pages solely to manufacture a focus target: focus Catalog heading/results state and announce “The previous family is not in the current list.” If no families exist, focus the empty-state heading. Resize/orientation preserves the origin ID, but repositions it using a valid anchor in the new layout instead of applying stale pixels.

**Acceptance R1.2:** A4 must pass with measured before/after anchor offset; repeat with evidence pagination, very tall row, filter change, resize, removed selection and a new revision. No stale record is displayed and no hidden node or `body` becomes the restoration target.

### R1.3 — P1: distinct hover, selection and keyboard focus

- **Idle:** normal surface.
- **Hover:** subtle surface change only, with no persistent selection marker.
- **Selected:** persistent leading marker or reserved-border treatment plus selected surface; remains recognizable after pointer leaves. The marker must not shift text geometry or cover labels.
- **Keyboard focus:** preserve a visible outline at least as strong as the current 3 px indicator, independent of selected surface. Focused-and-selected and focused-but-unselected remain distinct.
- **Selected + hover:** retains selected marker; hovering another row never creates a second apparent selection. Arrow focus alone does not select a family; Enter/Space does.

Exact palette remains a visual decision. Do not encode Registry enum values into hover/selected state colors.

**Acceptance R1.3:** repeat B1–B7, capture all six combinations above, and verify only one `aria-selected=true` row. Hover and selected differ by a non-color persistent cue; keyboard outline is not cropped by a pane or row. Light and dark screenshots and contrast checks must precede token approval.

### R1.4 — P1: deterministic focus after 503/409 recovery

Recovery is a view lifecycle, layered over **unchanged P12 methods**. Capture the recovery intent and interaction owner when the user activates Retry/Reload. Keep the action or a stable recovery heading present while busy; announce progress once. Do not remove a focused action before selecting its successor. Use stable IDs and completed controller states, not a fixed timer.

| Result | Focus destination if the action still owns the interaction |
| --- | --- |
| 503 Catalog Retry succeeds with no selected detail intent | Catalog results heading, made programmatically focusable; next Tab enters the existing roving list option. |
| 409 Reload succeeds and intended family detail is revalidated | Inspector heading if recovery originated in Inspector; current selected row if it originated in Catalog and that row is loaded; otherwise Catalog results heading. |
| Previous family absent or detail returns 404 | Detail error heading when Inspector was the origin, with Back/Retry reachable; otherwise Catalog heading. Announce absence without inventing a replacement family. |
| Empty/no-match recovery | Corresponding result heading, followed by available controls. |
| Recovery fails again | Persistent Retry/Reload action, or its error heading if no action remains; the user can immediately retry or navigate away. |
| User deliberately moves focus elsewhere during request | Preserve their new focus; announce completion without stealing it. |
| Original focused node is discarded on entering stale/unavailable state | Transfer to the matching stable error/recovery heading before detaching it; do not leave focus on a dead row or `body`. |

Preserve filters and intended identity through explicit reload. Recovery may restart page 1 and reselect the intended family using existing methods; **do not revive old cursors, old pages, old evidence or old scroll coordinates across revisions**. A same-revision retry may restore a still-valid row anchor; across revisions the destination uses freshly rendered content only.

**Acceptance R1.4:** D3/D5 mouse and keyboard activeElement must be the specified stable destination, never `body` or a disconnected node. Keyboard-triggered recovery has a visible focus indicator and logical next Tab. Test repeated 503, 404 selection after reload, empty Registry, interrupted request, late responses and user navigation during recovery. D2/D4 data safeguards stay passing: current revision, no automatic stale restore and zero fixture requests.

### R1.5 — P1: one 503 explanation

When Catalog and Categories share the same Registry-unavailable failure, render one prominent document recovery block containing **“Registry unavailable — HTTP 503 · catalog_unavailable”**, readable explanation and one primary **Retry Registry** action. Reuse the existing reload-all path to restart the allowed resources. The category area may say “Categories unavailable” and the Catalog may say “No Registry data shown”, but must not repeat the full HTTP error or offer competing primary retry actions.

Do not collapse different partial failures: if Categories alone fail while Catalog is valid, show a local category error/action. Only identical shared unavailable failures are consolidated. Preserve technical codes as text; do not turn errors into an empty Registry.

**Acceptance R1.5:** D1 counts exactly one visible detailed 503 explanation and one document-level primary recovery action for the shared failure. A screen-reader check confirms one main announcement rather than duplicate detailed live-region announcements. Recovery restores Catalog, Categories and revision, including existing selected detail recovery when applicable, with no fixture fallback.

### R2.1 — P2: wide Inspector reading layout

Defer viewport-bound dual-pane scrolling to the visual redesign, not the critical fix. Proposed wide-screen pattern: at >900 px, keep Catalog and Inspector side by side in a workspace fitted to the remaining viewport height. Each pane has a persistent heading and a clearly scrollable content region; Catalog controls/results and Inspector Back/context actions remain reachable. Long evidence changes Inspector scroll extent, not whole-page height. Maintain separate pane scroll anchors. Wheel/touchpad over a pane scrolls that pane; keyboard focus scrolls only its relevant pane, and Tab can leave it normally.

For short viewport height, zoom or when fixed headers consume too much space, fall back to natural document scrolling. Never create a focus trap or a content region with an unusably small visible area. Candidate layout must be reviewed before selecting fixed heights or scroll-chain policy.

**Acceptance R2.1:** replay E at 1500/1180 with 21 long evidence records; Catalog remains reachable while Inspector is scrolled to the end. Headings and focus indicators remain visible; all records are reachable; no horizontal clipping. Validate wheel/trackpad, PageDown and keyboard exit, and a zoomed/short-height fallback. Equal content height is not a requirement; continued access and usable reading width are.

### R2.2 — P2: explicit Evidence Load More outcome

Retain family scope, opaque cursor/revision rules, deduplication and focus to the first newly appended evidence record. On success, announce “1 new evidence record loaded; 21 of 21 shown” (counts computed from the accepted controller state). For both mouse and keyboard, add a visible persistent **“New evidence”** boundary label to the first new record; keyboard focus retains its outline. A pointer-origin highlight need not pretend to be keyboard focus. The boundary stays until another append or family change; do not rely on a short animation.

If the record exceeds viewport height, bring its top into view with the heading inset and permit vertical reading. On failure show the existing evidence error/recovery path and preserve correct controller disposal policy. A stale response invalidates the view; no new-marker must attach to old evidence.

**Acceptance R2.2:** C1/C2 continue passing for both methods, C3-keyboard remains passing, and mouse screenshot visibly identifies where the new page begins. Repeat 20→21, multiple added records, exhausted list, failed continuation and selection change during a request. No scope/grade/status change.

### R2.3 — P2: responsive read-only label

At ≤900 px, use a bounded rectangular badge with normal wrapping; at 390 px place it on its own header row beneath the brand/title instead of forcing both into two narrow columns. Preserve all existing read-only/no-Maya/no-run text. At wide widths the single-line label may remain compact. Do not reduce text size or preserve a 999 px pill radius around a tall paragraph.

**Acceptance R2.3:** screenshots at 1500/1180/900/390 show a coherent badge, no overlap, no offscreen text and no intrusion into title/subtitle. Repeat with 200% text/zoom where supported. This is a local P13 responsive override, not final token approval.

## 4. Navigation and focus scheme

| State/transition | View and scroll | Focus |
| --- | --- | --- |
| Browse, unselected | Catalog stays in its current location; Inspector idle. | User-controlled controls/list focus. |
| Select at >900 px | Inspector updates beside Catalog; Catalog anchor preserved. | Keep row focus for mouse/keyboard activation; announce detail loading/ready. |
| Select at ≤900 px | Save origin; align Inspector heading/Back below top inset. | Inspector heading after shell render, without a second scroll. |
| Back, same valid context | Restore recorded Catalog row offset; preserve pages/filters/selection. | Origin row, with roving tabindex updated. |
| Back, context invalid | Show fresh current Catalog position; announce missing prior row when needed. | Catalog results/empty heading. |
| Evidence append | Scroll first new record into readable view; show boundary marker. | First new record, existing keyboard focus treatment preserved. |
| 409/503 onset | Show stable recovery state, discard data according to P12. | Preserve surviving focus; if removed, recovery heading. |
| Explicit Retry/Reload | Busy action survives until state transition completes. | Destination from R1.4, unless user moved elsewhere. |

The fix pass uses native buttons and a nonmodal Inspector. There is no requirement to trap Tab or globally hijack Escape. “Back” is a visible control, not browser history navigation. Same-family reselection must not overwrite the saved Catalog origin with an Inspector position. The view context record is replaced only on a new Catalog-origin activation.

## 5. Responsive layout contract

| Width | Fix pass | Later redesign |
| --- | --- | --- |
| 1500 × 900 | Existing two columns; shrinkable row/text/status tracks; full labels. | Viewport workspace and separate accessible pane scroll. |
| 1180 × 820 | Existing two columns; Verification always wraps into available width; no intrinsic-width push. | Same wide reading pattern, reviewed minimum pane widths. |
| 900 × 900 | Single column; explicit sticky Inspector return; saved Catalog anchor; wrapped badge. | Consider dedicated mobile detail view only after fix-pass evidence. |
| 390 × 844 | Single column; metadata label/value stacked; statuses each wrap; full-width header label and actions. | Summary-led card/category browsing; no new semantics. |

Breakpoint remains `max-width: 900px` for the fix pass; test **899/900/901 px** to avoid CSS/JS mismatch. Numeric widths are acceptance viewports, not four separate stylesheets. Layout must respond to actual container width. Preserve whole-row click targets and no overlapping hit areas. Back/recovery actions require at least 44 CSS px block size and a visible accessible name.

## 6. Component-level change map for a future worker

| Component / exact baseline source | Proposed change | Layer / limits |
| --- | --- | --- |
| [Catalog item / renderCatalog](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry-app.js#L153-L218) | R0 text-safe row; R1 distinct selected identity; ID-based return/focus coordination. | Browser view; retain FamilyCard fields, roving listbox and server data. |
| [P13 layout/status CSS](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry.css) | Containment overrides, state combinations, return header, badge and new-evidence marker; later pane scroll. | Scope selectors to Registry UI; no shared P10 token edit in fix pass. |
| [Registry page shell](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry.html) | Inspector Back control, stable focusable results/recovery headings, consolidated shared-error location. | HTML semantics and presentation only; native actions. |
| [selectFamily / reloadAll](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry-app.js#L87-L99) | Capture view intent/anchor, coordinate post-render focus and Back. | Invoke existing controller methods only; no new routes or cursor policy. |
| [renderStatus / renderCategories](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry-app.js#L102-L149) | R1.5 shared unavailable messaging; retain independent partial errors. | View state aggregation, no API change. |
| [Inspector rendering](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry-app.js#L240-L362) | Long-field containment; stable Back/heading; visible new-evidence boundary; recovery focus target. | Render accepted model exactly; no derived verification or installed state. |
| [Event wiring](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry-app.js#L374-L412) | Explicit return/recovery intent; guard focus against user movement and duplicate activation. | Browser event lifecycle; no P12 mutation. |
| [Shared tokens](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/tokens.css) | Reference existing palette/type/focus; override locally where P13 behavior differs. | Shared P10 baseline remains outside the minimal change set. |
| P12 Registry modules, C.1/C.2, Floot | No changes proposed for remediation. | Keep transport, schema, validation, revision, pagination and Registry semantics. |
| Future browser tests and evidence capture | Verify rows/descendant clipping, anchors, focus identities and screenshots/videos after authorized implementation. | No tests or product code are added by this specification. |

## 7. Bounded delivery stages and gates

**Minimal fix pass (M1):** R0.1/R0.2, R1.1–R1.5, R2.2/R2.3. Repair truthful visibility, return/context, state differentiation, focus lifecycle, repeated 503 and the small local evidence/badge defects. Keep existing Catalog list, category select, P12 contracts and page routing. No card grid, Home, new palette, package-evidence expansion or API request changes are required.

**Visual redesign (V1), separately approved:** R2.1 plus summary-led selectable cards/optional compact list, explicit reviewed category taxonomy/navigation and a more compact browse header. These respond to earlier E2-01/E2-02; UI2-A did not evaluate their desirability. Floot supplies reference patterns only; do not copy its synthetic status logic, totals, filters or source code. New tokens require light/dark visual acceptance.

**M1 release gate:** zero clipping at all four viewports plus 899/900/901; one-action mobile return with ±4 px anchor restoration; hover/selected/focus distinction; deterministic recovery focus; one shared 503 detail; mouse evidence boundary and preserved keyboard ring; correct badge wrap. Repeat synthetic 0/2 packages, UNKNOWN, long strings, six category IDs, 20→21 evidence, empty/no-match, 409/503/413 and interrupted requests. Check both visible pixels and DOM state. Preserve revision/cursor tests and absence of fixture/Maya/install/run requests. PNG/video capture, keyboard, real swipe and screen-reader checks must record outcomes separately. Unavailable checks are BLOCKED, never assumed PASS.

## 8. Claims that this evidence does not establish

| Claim | Disposition |
| --- | --- |
| Inspector is invisible after selection | **Refuted** by A1: heading is focused and scrolled into view. Fix return, not a nonexistent entry failure. |
| Catalog keyboard focus is invisible or arrow activation broken | **Refuted** by B4/B6/B7 and inspected PNGs. Preserve working behavior. |
| Keyboard evidence 21 lacks an outline | **Refuted** by C3-keyboard and its PNG; pointer cue is the actual gap. |
| 409/503 recovery data logic is broken | **Refuted** by D2/D4 measurements; focus and duplicate messaging are defects. |
| No document horizontal scroll proves no clipping | **Refuted** by E1/E4; nested pane clipping hides status content. |
| All long names, all Inspector fields or all widths are broken | **Not established**. Unbroken-token catalog failures are confirmed at 1180/390; spaced names and summaries wrap, and 1500/900 geometry passes. R0.2 extends safeguards with new required cases. |
| Registry status values are computed incorrectly | **Not established**. The captured failure hides valid status text; no API value corruption is demonstrated. |
| Exact wheel counts equal real-user effort | **Not established**. Script uses 600 px steps; control absence and anchor loss are reliable observations. |
| Real swipes, touch momentum, Windows/Edge/Firefox/Safari, screen-reader/zoom/reduced-motion or dark mode work | **NOT PROVEN** by this light headless-Chromium pack. |
| Users confuse evidence grades with Verification; a new palette/card grid/category taxonomy is accepted | **NOT PROVEN**. Separate content/design/usability review required. |
| Every Inspector field is readable from the four full-page PNGs | **BLOCKED for independent image inspection**; the image renderer could not display those files. |
| This reviewer independently watched all 13 WebM files | **BLOCKED** by runtime playback access. Recording links and declared integrity are retained below; dynamic conclusions cite measurements/script, not claimed video viewing. |

## 9. Evidence asset inventory

35 viewport PNGs were visually reviewed. Four full-page PNGs are inventoried but their direct display was blocked. The file count and recorded hashes come from the pinned matrix; no independent local SHA-256 recomputation is claimed.

| PNG | Review status |
| --- | --- |
| [A-390x844-1-before-select.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/A-390x844-1-before-select.png) | VISUALLY INSPECTED |
| [A-390x844-2-after-select.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/A-390x844-2-after-select.png) | VISUALLY INSPECTED |
| [A-390x844-3-after-return.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/A-390x844-3-after-return.png) | VISUALLY INSPECTED |
| [A-900x900-1-before-select.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/A-900x900-1-before-select.png) | VISUALLY INSPECTED |
| [A-900x900-2-after-select.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/A-900x900-2-after-select.png) | VISUALLY INSPECTED |
| [A-900x900-3-after-return.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/A-900x900-3-after-return.png) | VISUALLY INSPECTED |
| [B-1-hover-unselected-no-selection.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/B-1-hover-unselected-no-selection.png) | VISUALLY INSPECTED |
| [B-2-selected-pointer-away.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/B-2-selected-pointer-away.png) | VISUALLY INSPECTED |
| [B-3-hover-other-row-while-selected.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/B-3-hover-other-row-while-selected.png) | VISUALLY INSPECTED |
| [B-4-keyboard-tab-into-list.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/B-4-keyboard-tab-into-list.png) | VISUALLY INSPECTED |
| [B-5-keyboard-focus-on-selected-row.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/B-5-keyboard-focus-on-selected-row.png) | VISUALLY INSPECTED |
| [C-keyboard-1-before-load-more.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/C-keyboard-1-before-load-more.png) | VISUALLY INSPECTED |
| [C-keyboard-2-after-load-more.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/C-keyboard-2-after-load-more.png) | VISUALLY INSPECTED |
| [C-mouse-1-before-load-more.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/C-mouse-1-before-load-more.png) | VISUALLY INSPECTED |
| [C-mouse-2-after-load-more.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/C-mouse-2-after-load-more.png) | VISUALLY INSPECTED |
| [D-409-keyboard-1-stale.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/D-409-keyboard-1-stale.png) | VISUALLY INSPECTED |
| [D-409-keyboard-2-after-reload.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/D-409-keyboard-2-after-reload.png) | VISUALLY INSPECTED |
| [D-409-mouse-1-stale.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/D-409-mouse-1-stale.png) | VISUALLY INSPECTED |
| [D-409-mouse-2-after-reload.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/D-409-mouse-2-after-reload.png) | VISUALLY INSPECTED |
| [D-503-keyboard-1-unavailable.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/D-503-keyboard-1-unavailable.png) | VISUALLY INSPECTED |
| [D-503-keyboard-2-after-retry.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/D-503-keyboard-2-after-retry.png) | VISUALLY INSPECTED |
| [D-503-mouse-1-unavailable.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/D-503-mouse-1-unavailable.png) | VISUALLY INSPECTED |
| [D-503-mouse-2-after-retry.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/D-503-mouse-2-after-retry.png) | VISUALLY INSPECTED |
| [E-1180x820-1-top.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-1180x820-1-top.png) | VISUALLY INSPECTED |
| [E-1180x820-2-inspector-long-family.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-1180x820-2-inspector-long-family.png) | VISUALLY INSPECTED |
| [E-1180x820-3-unbroken-name-row.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-1180x820-3-unbroken-name-row.png) | VISUALLY INSPECTED |
| [E-1180x820-4-full-page.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-1180x820-4-full-page.png) | DISPLAY BLOCKED; geometry from matrix |
| [E-1500x900-1-top.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-1500x900-1-top.png) | VISUALLY INSPECTED |
| [E-1500x900-2-inspector-long-family.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-1500x900-2-inspector-long-family.png) | VISUALLY INSPECTED |
| [E-1500x900-3-unbroken-name-row.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-1500x900-3-unbroken-name-row.png) | VISUALLY INSPECTED |
| [E-1500x900-4-full-page.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-1500x900-4-full-page.png) | DISPLAY BLOCKED; geometry from matrix |
| [E-390x844-1-top.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-390x844-1-top.png) | VISUALLY INSPECTED |
| [E-390x844-2-inspector-long-family.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-390x844-2-inspector-long-family.png) | VISUALLY INSPECTED |
| [E-390x844-3-unbroken-name-row.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-390x844-3-unbroken-name-row.png) | VISUALLY INSPECTED |
| [E-390x844-4-full-page.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-390x844-4-full-page.png) | DISPLAY BLOCKED; geometry from matrix |
| [E-900x900-1-top.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-900x900-1-top.png) | VISUALLY INSPECTED |
| [E-900x900-2-inspector-long-family.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-900x900-2-inspector-long-family.png) | VISUALLY INSPECTED |
| [E-900x900-3-unbroken-name-row.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-900x900-3-unbroken-name-row.png) | VISUALLY INSPECTED |
| [E-900x900-4-full-page.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-900x900-4-full-page.png) | DISPLAY BLOCKED; geometry from matrix |

The 13 recordings correspond to A navigation ×2, B state distinction, C evidence ×2, D recovery ×4 and E overflow ×4. Each generating scenario was source-inspected; direct playback was unavailable.

| WebM | Declared bytes | Declared SHA-256 |
| --- | --- | --- |
| [A-navigation-390x844.webm](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/recordings/A-navigation-390x844.webm) | 931316 | `944e437d25ba932beece67af113d94f0086b2d3079201ab9380bc44de731fcce` |
| [A-navigation-900x900.webm](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/recordings/A-navigation-900x900.webm) | 1076161 | `37b43fef43e44d8282a32f2548123113d4270b331919f4ef35a861793435eb44` |
| [B-hover-selected-focus-1500x900.webm](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/recordings/B-hover-selected-focus-1500x900.webm) | 1333922 | `2080e48fbb9b88c97e23d44393d0f8e6a21eebc1f14ee38fdcb8618ad7735b6d` |
| [C-evidence-mouse-1500x900.webm](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/recordings/C-evidence-mouse-1500x900.webm) | 445900 | `1aa8662acc3e12d3b3e75970a860d672feaca98e36126c78a334ad63f00be3fc` |
| [C-evidence-keyboard-1500x900.webm](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/recordings/C-evidence-keyboard-1500x900.webm) | 764240 | `7d1cdd05e6ac556fda3f814e1d4b1f8d90ed9c082f9a44be781e6a8585c7c92e` |
| [D-503-retry-mouse-1500x900.webm](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/recordings/D-503-retry-mouse-1500x900.webm) | 267436 | `b25131ee1c7aaac1f0890f78e464dc8a4e31472d863b054876bf9fc0af968677` |
| [D-503-retry-keyboard-1500x900.webm](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/recordings/D-503-retry-keyboard-1500x900.webm) | 335167 | `10f0ce1170ef6c58e726bf4cdfb0fee600d6cb55e533c46e09ff08e0459a9802` |
| [D-409-reload-mouse-1500x900.webm](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/recordings/D-409-reload-mouse-1500x900.webm) | 397358 | `fa47d25293a0af3f5595f690ad846576ce02522ab4445072959968230c5834d3` |
| [D-409-reload-keyboard-1500x900.webm](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/recordings/D-409-reload-keyboard-1500x900.webm) | 489817 | `7b01f4cff8a28f5736b009220bfaf55fc082849bb2c7867994cdf1aa4b693bf8` |
| [E-overflow-1500x900.webm](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/recordings/E-overflow-1500x900.webm) | 923191 | `d18e043427d6b18be141be22b72befcb7b06e1564dcd190c39a76c9e62250f66` |
| [E-overflow-1180x820.webm](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/recordings/E-overflow-1180x820.webm) | 707055 | `b36c0c478d4ac5445147649760f5d2017d1431c7b81c29ae9132ba1fb6d3f6fa` |
| [E-overflow-900x900.webm](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/recordings/E-overflow-900x900.webm) | 529736 | `465eb499965658ced4529079bf770f0387eb02f885c431ae3b5f3673d57d1e3d` |
| [E-overflow-390x844.webm](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/recordings/E-overflow-390x844.webm) | 347910 | `de37e86afa3a2ada1429e91de971bb8a0655de7111d0aae90b15669ef1a2ab79` |

## 10. Friday review / stop

This specification is the review deliverable. Friday should approve M1 scope and acceptance targets before any product work, then decide V1 after M1 evidence. No implementation, merge, Registry/P12/Floot change or Maya operation is performed. **P13.UI.2-B UX REMEDIATION SPECIFICATION — READY FOR FRIDAY REVIEW / TAKE=0.**
