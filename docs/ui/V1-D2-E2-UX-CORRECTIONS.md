# V1-D2.E2 — UX Corrections
**DESIGN SPECIFICATION FOR FRIDAY REVIEW / NOT IMPLEMENTED / TAKE=0 / V1-I1 HOLD.**
Date:2026-10-11, Asia/Krasnoyarsk.
Source:d437ea71ff50130defd9de23f0d6cdfe21f19850.
Evidence:3f500ca9f7f7db075bbe0690ac2962a381e8d5b2.
Companion:[Independent Visual Acceptance](V1-D2-E2-VISUAL-ACCEPTANCE.md) —51 PNG opened,0 WebM played. This specification does not repair the prototype or change P12/API/M1.

## 1. Decisions proposed for approval
- **D1 / P1:** preserve family identity through layout reflow; after Inspector opens in split-scroll mode, minimally reveal the selected card **inside Catalog**, fully if it fits. Do not settle for half visibility.
- **D2 / P1:** explicit Load Next activation hands focus to the **first newly appended family card**, without selecting it or loading its detail. If no unique item arrives, retain a stable continuation/retry/end target.
- Focus ownership, selection ownership, Catalog anchor, Inspector reading anchor and Back origin are separate. A selected card may be offscreen after intentional manual scrolling or explicit navigation to new items; no continuous “selection lock”.
- Existing M1 navigation/recovery requirements and frozen P12 request/revision/cursor authority remain unchanged. These are local presentation/navigation corrections; **no API change required**.

## 2. D1 — selected card visibility

### Evidence and expected behavior
Direct PNG proof: I11 before/after1500/1180/901 at the pinned evidence SHA. Selected Motion Offset is partial at1500 and absent in visible Catalog at1180/901. Executor coordinates are not independent E2 measurements.
Source: app.js#L43 re-renders Catalog and detail, without Catalog reveal after reflow. Grid5→3/4→2/3→1 changes record positions; persistent scrollTop is insufficient.

### State to retain
Design contract, not API fields or current exported modules:
- selectedFamilyId and rendered card IDs keyed by familyId (not array index/label).
- Accepted query/category/sort/revision signature, loaded pages/cursors as controlled by existing P12.
- Back origin: family ID, original Catalog/document scroll and card offset in effective visible region, original view mode/density/width/layout, focus owner.
- Current Catalog browsing anchor and Inspector reading anchor, each stable ID + offset.
- Latest navigation/layout epoch to cancel outdated post-layout reveal.
No recents/localStorage/Registry mutation. Do not overwrite the Back origin with corrected split-pane coordinates.

### Open flow — split-scroll mode
1. Capture original valid origin **before** re-render/layout change.
2. Keep selectedFamilyId. Render Inspector and selection marker without changing query, sort, loaded pages, cursor or evidence scope.
3. After DOM layout commits, resolve the selected card in the new Grid/Compact **by ID**; measure actual Catalog client rectangle and card rectangle. Await settled layout rather than a guessed timeout. Recheck selection/context/epoch before applying a correction.
4. Define effective vertical Catalog interval excluding any overlapping sticky content and reserving **8 CSS px** at its top/bottom for breathing room/focus outline. Actual sticky offsets are measured; no fixed177px header assumption.
5. If card including selection/cue fits interval: do nothing if fully visible; otherwise scroll Catalog by the smallest distance that exposes it completely. Bottom-clipped → bring bottom inside; top-clipped → bring top inside.
6. If card is taller than interval: align its leading edge inside top margin, keeping selected marker, category and full name reachable; leave the remainder normally scrollable. Do not shrink/clamp/remove statuses to satisfy containment.
7. Keep Inspector heading focus/initial reading position per M1 with preventScroll; Catalog visibility adjustment must not steal heading focus, scroll Inspector or move the document in split-scroll mode.
8. Announce Inspector opening once. Do not re-announce selection due solely to geometry repair.

Use pane-specific scroll adjustment. A global scrollIntoView without a chosen scroll owner can disturb document/Inspector and is not the contract. Layout observers must ignore scroll-only events and stale epochs, avoiding observer loops.

### Reflow events and user intent
|Event|Required anchor/focus policy|
|---|---|
|Inspector opening wide|Selected family is required visibility anchor; original Back snapshot preserved|
|Grid↔Compact / Comfortable↔Dense with selected card currently visible|Reveal same family after layout; focused mode/density control remains focus owner; Inspector reading anchor preserved|
|Resize while selected card is visible in split mode|Reveal same family after dimensions settle; do not refocus/reload detail|
|Mode/resize after user intentionally scrolled away from selected card|Preserve current browsing anchor instead of teleporting to selection. Selection and Inspector persist; Back remains explicit route to selected family|
|Stacked→split899/900→901|Restore Inspector reading anchor if detail active; reveal selected family in Catalog. Keep current focus owner; reset document scroll only as required by new shell, with visible focused target|
|Split→stack901→900/899|Convert active pane anchor to document flow. If reading Inspector keep visible detail record/heading and Back; if browsing Catalog keep its card anchor. Do not require both panes simultaneously on a narrow viewport|
|Low-height fallback|Use actual active scroll owner, not width alone. Preserve relevant document anchor; explicit Inspector entry/Back as M1. Do not assert independent panes below height650|
|Back same context/geometry|Close Inspector, restore original context/scroll, focus originating card preventScroll, then verify visible rectangle|
|Back with changed geometry/mode|Resolve originating family ID in current collection; reveal it, without claiming raw saved pixel coordinates remain valid|
|Origin missing / invalid revision/filter|Use existing M1 valid fallback/recovery target; no invented fetch or stale family resurrection|

When source card was partly hidden, **full visibility if it fits takes priority over ±4px**, per Friday. Ordinary fully-visible origin in unchanged context preserves position±4px. Tall card leading edge aligned. Browser movement/programmatic focus must not cause extra second scroll.
Manual Catalog/Inspector wheel events never trigger selection reveal on their own. If a pending resize repair is overtaken by user scrolling/navigation, latest user intent wins.

### D1 acceptance tests for future authorized slice
|ID|Setup / action|Expected result|
|---|---|---|
|D1.1|Select end-of-loaded-page family at1500×900,1180×820,901×900, both densities|Selected ID unchanged; card fully within effective Catalog interval if fits; Inspector heading/Back visible; no document or unintended Inspector scroll|
|D1.2|First/middle/last selected families; Grid↔Compact↔Grid, Comfortable↔Dense|No ID/index drift; visible selected anchor remains visible; mode/density focus stays; Inspector scroll anchor retained|
|D1.3|Resize1180→901→900→899→901→1500 during detail reading and Catalog browsing|Correct owner/anchor converted; selection retained; no automatic focus theft; no hidden focused node/body due rendering|
|D1.4|Back after reveal/reading, normal and partially hidden origin|Original normal offset±4px; partial fully exposed; tall top aligned; correct family focus/selection|
|D1.5|Very long card taller than available pane;650/649 height boundary|Leading marker/name visible, all text scrollable; measured owner changes; no false full-containment assertion|
|D1.6|User scrolls away then changes mode/width; another selection overtakes reveal|Latest browsing/selection intent respected; no stale callback jumps back|
|D1.7|Filter/revision changes while selection/reflow scheduled|Existing P12/M1 stale handling; no old ID reintroduced; explicit stable fallback|

Measurements must be captured by implementation/independent reviewer: actual card/pane rectangles, margin/cue bounds, activeElement, before/after Catalog/Inspector/document scroll, selected ID, context signature, viewport. PNG adds visible proof, not a substitute for timing/offset assertions.

## 3. D2 — Load Next focus

### Evidence and status
E1 I05b records mouse-triggered focus=['body','body'] after two loads. PNG I05-end shows loaded content only; it cannot identify activeElement. E2 source reviewed renderResults innerHTML replacement (#L27) and Load Next handler (#L46), which has no successor-focus.
**Source contract FAIL / independent runtime BLOCKED.** Keyboard variants must be tested, not inferred from that mouse run.

### Primary policy
Explicit activation of Load Next by pointer, Enter or Space means “continue browsing new records”.
1. Keep a stable native continuation control while loading; expose busy/aria-disabled state and suppress duplicate activation. Do not remove or unfocus it before a valid successor exists. Avoid blindly native-disabling the focused control.
2. Snapshot accepted context/revision, already-rendered family ID set, pagination activation identity and focus owner. Use existing P12 controller/opaque cursor; do not recalculate endpoints, totals or pagination from fixture counts.
3. Only accepted, current-context, deduplicated records are appended in the server/adapter order. Previously loaded IDs/order/selection/Inspector remain intact.
4. After layout, resolve first appended unique family ID in **final DOM order**. Native card button becomes focus target with preventScroll, then minimal Catalog-only reveal (or document reveal in document-flow mode).
5. Full focus outline remains visibly inside effective viewport. Use an explicit transient focus-transfer cue while this node owns focus if pointer-triggered programmatic focus would suppress :focus-visible. Cue differs from teal selected marker and is removed on blur; do not reclassify a focused family as selected.
6. Announce “N additional tools loaded” from actual unique append count once. Do not announce global total. Enter/Space on the focused new card then opens Inspector through existing selection flow; merely focusing never selects.
7. If a later continuation control remains, it is in natural DOM order after the appended cards. Final-page removal of Load Next occurs only when a successor/end target can own focus.

**Priority:** after pagination activation the first new focus target takes precedence over keeping an old selected card onscreen. Selection ID/Inspector remain unchanged. D1 does not fight this deliberate browsing navigation. Do not scroll Inspector when revealing a new Catalog card.

### Fallback and asynchronous outcomes
|Outcome|Focus / content contract|
|---|---|
|Accepted page with ≥1 unique family|First new card; visible cue; old selected family not changed|
|Accepted empty/deduplicated page, continuation exists|Same stable Load Next control; announce “No additional tools on this page”; update opaque cursor only as P12 allows|
|Accepted empty final page|Stable end-of-results status target tabindex=-1 with visible programmatic cue, once; no fake family/no clickable disabled dead-end|
|Request error, loaded valid data retained|Stable continuation/retry control; adjacent scoped error/status, no focus loss; do not treat error as exhausted/empty|
|409 / invalidated revision|M1 recovery owner receives focus; discard invalid append/cursor per P12. No first-item focus on stale data|
|Shared503|Single existing unavailable/recovery owner; no duplicate error panel or invented status|
|User moves focus elsewhere before response / navigates / resizes into another active view|Do not steal focus back. Preserve current owner/anchor; announce valid append if still same view. If current owner node is rebuilt, restore its stable successor rather than body|
|Response from outdated selection/query/revision epoch|P12 rejects/ignores; no DOM append or focus movement|
|Background refresh not explicitly activated as pagination|No first-new-card autofocus|

Body may be active because the user deliberately moved focus outside the app; this is distinct from focus lost by replacing a focused DOM node. Acceptance checks must establish activation provenance and unchanged user intent.

Prefer preserving existing rendered nodes keyed by familyId. A full rebuild is acceptable only with explicit stable owner restoration and post-layout successor policy; no duplicated positive tabindex, rogue aria-selected synthesis or keyboard-order shuffle.

### D2 acceptance tests
|ID|Scenario|Expected|
|---|---|---|
|D2.1|Pointer,Enter,Space Load Next in Grid/Compact, both densities, all six target widths|First unique appended card focus, visible independent cue; not body; selected ID/Inspector unchanged|
|D2.2|Intermediate and final nonempty page (synthetic12→24→28 for reproduction only)|Same transfer policy when control survives or disappears; no body gap after commit; no fake API page-size change|
|D2.3|Shift+Tab / Tab / Enter after transfer|Predictable DOM reading order, no trap; Enter opens focused new family intentionally; Tab reaches subsequent cards then continuation|
|D2.4|Empty/dedup page, final empty page, partial error|Stable continuation/retry/end target; truthful messages/count; no accidental selection|
|D2.5|Slow response; user tabs elsewhere; changed query/revision; repeated activation|No focus theft/stale append/duplicate request; P12 authority unchanged|
|D2.6|Long appended card, Inspector open, mobile/short height|Focus cue and leading text visible; correct owner scroll; no hiding both statuses to satisfy fit|
|D2.7|409/503 before/after append decision|M1 recovery focus, single503, no stale first-item focus|

Capture firstNewFamilyId, unique appended IDs, selectedId before/after, activeElement before/request/after, keyboard modality, cue rectangle/style, scroll owners, page cursor/revision and epoch validity. Do not reuse E1 matrix as proof of passing new policy.

## 4. Component-level map — proposed future changes only
|Boundary|Required change|Protected behavior/data|
|---|---|---|
|CatalogCollection|Identity-keyed reconciliation; new-item delta; layout-ready anchor resolution|Order, accepted pages, selection and no global totals|
|PaneShell|Measured effective viewport and correct Catalog/document scroll owner|Independent Inspector scroll; narrow nonmodal flow|
|NavigationContext|Separate Back origin/current browsing/detail reading anchors; epochs|M1 ordinary/partial/tall/context fallback; no stored Registry truth|
|ToolCard / Compact row|Stable family ID and focus successor; visible transfer cue|Full name/purpose/statuses; focus≠selection|
|CatalogToolbar|Mode/density changes preserve anchor/control focus|Search/sort/query semantics unchanged|
|Continuation control|Stable loading/retry identity and successor/end policy|Opaque cursor/P12 request controller unchanged|
|InspectorHeader|Keep heading focus/Back and current reading anchor while Catalog repairs|No modal/trap; family statuses unchanged|
|Recovery owner|Coordinate focus precedence over stale append/reflow callbacks|409/503 M1 policy; single unavailable message|

No extraction into new served module paths is authorized by E2. Static allow-list, dependencies, API routes, P12 contracts and production files stay unchanged.

## 5. Optional visual refinements / evidence gaps
P2 only, independent of D1/D2 mandatory gates:
- Remove design-only review HUD from a future production shell; do not silently transplant demo state controls.
- Review mobile toolbar grouping so first tool is reached with less preliminary scroll; keep optional Search and all labels.
- Neutral EmptyState styling; readable Compact density; concise stable recovery target cue.
- Local taxonomy icons/labels and Graphite tokens still need Friday decisions; no donor asset transfer or new API fields.
- Availability copy for absent installed/compatibility capabilities should express that Registry does not provide them, never claim tested installation.

Evidence does **not** confirm: real swipe/momentum, screen-reader speech, continuous resize, correction behavior, keyboard Load Next, full Dense/Compact mobile body, real200% zoom, light palette, multi-browser/OS, large-library performance, live Registry integration, real tools or Maya. New item focus/scroll policy remains a proposal, not fixed behavior.

## 6. Bounded next slice and STOP
Friday may authorize **V1-I1.1**: Home/categories/Grid/Compact over unchanged P12 plus D1/D2 navigation policy in acceptance tests. First preserve existing M1 behavior; no Library redesign, new Registry filters/totals, install/run/scan, source upload or live intake.
V1-I1.1 implementation, tests and write-set require a separate explicit task. Current review writes only:
- docs/ui/V1-D2-E2-VISUAL-ACCEPTANCE.md
- docs/ui/V1-D2-E2-UX-CORRECTIONS.md

**STOP after publication for Friday review.**
