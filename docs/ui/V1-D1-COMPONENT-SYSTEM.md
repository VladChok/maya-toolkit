# V1-D1 Component System

**Status:** DESIGN DISCOVERY / PROPOSED CONTRACTS / IMPLEMENTATION HOLD / TAKE=0.  
**Date:** 2026-10-10 (Asia/Krasnoyarsk). **Baseline:** codex/p13-ui-m1-fix-pass@b6487a1aa6076415e1a3eacdc4060f5ccd9499d2.  
Companions: [UX Architecture](V1-D1-UX-ARCHITECTURE.md), [Visual Direction](V1-D1-VISUAL-DIRECTION.md).
[Accepted M1 review](https://github.com/VladChok/maya-toolkit/blob/3e5443f128e1ba157c0ebf8c5f6f6ccdbefc4758/docs/ui/P13-UI-M1-INDEPENDENT-VISUAL-ACCEPTANCE-REPORT.md) remains conditional; [approved UI2-B](https://github.com/VladChok/maya-toolkit/blob/6fd4fea8b98cec8214cc573d3608f4d71f95b3d8/docs/ui/P13-UI2-B-UX-REMEDIATION-SPECIFICATION.md) is preserved.

## 1. Existing library vs proposed components

The checked Maya Toolkit tree contains P10 fixture UI, P13 Registry HTML/CSS/JS, P12 adapter modules and [UI Library Foundation](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/docs/ui/UI-LIBRARY-FOUNDATION-v0.1.md). Foundation is a **contract specification**, not an implemented component package. P13 functions are implemented in one renderer. No exported production ToolCard/CategoryTile kit was found in the inspected refs.

Internal ux-lib/design-engine are documentation/pattern libraries; ux-lib also has standalone HTML probes. They are not installable Maya Toolkit Browser components. A newer private/local library would require its exact source/ref; this discovery cannot claim it exists.

Floot project21bed082-e1bd-4fd9-a6f2-60cc3d333a37, version1791597392564 has an inner vanilla prototype and seeded React components. Its pages/_index.tsx embeds prototype strings in an iframe. Seeded Resizable.tsx imports React, lucide-react and react-resizable-panels; this is not a P13 dependency.

## 2. Reuse strategy

| Layer | Disposition |
| --- | --- |
| [P12 models](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/toolvault/ui/browser/adapters/registry/view-models.js) and [controller](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/toolvault/ui/browser/adapters/registry/request-controller.js) | Reuse unchanged as data/request authority |
| [P13 M1 renderer](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/toolvault/ui/registry-app.js), [HTML](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/toolvault/ui/registry.html), [CSS](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/toolvault/ui/registry.css) | Preserve proven behavior; reorganize presentation only after authorization |
| [Foundation](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/docs/ui/UI-LIBRARY-FOUNDATION-v0.1.md) | Refine contracts below; do not label them already implemented |
| Floot Home/cards/Grid/Compact | Visual/interaction pattern reference; synthetic semantics must not transfer |
| Internal donors | Source-based patterns, not copied code/assets |
| Maya-native PySide6/maya.cmds | Separate implementation family; no direct widget transfer to Browser |

Recommend HTML + vanilla ES modules + scoped CSS, matching P13/P12, without adding dependencies. React/Radix adoption requires a separate stack/license/static-serving/accessibility decision. Visual tokens remain proposals until V1-D2.

Shared rules: frozen accepted models + callbacks; familyId from tool_id; no fetch/database/Maya in cards; complete names/statuses wrap; no nested interactive controls in a selection button; navigation/recovery targets ≥44 px; selection marker independent of hover/focus; text-safe rendering; no unsupported filters or invented totals. Proposed callback/prop names below are design contracts, not current exports.

## 3. Core component contracts

### ToolCard

**Data:** FamilyCard.familyId/displayName/summary/summaryState/categoryIds/versionCount/inventoryStatus/verificationStatus/evidenceGrades/evidenceScope, reviewed taxonomy, selected/busy and activation callback. Raw Catalog: items[].{tool_id,display_name,summary,category_ids,version_count,inventory_status,verification_status,evidence_grades}.

**States/behavior:** idle/hover/focus/selected; empty description/categories, zero registered versions, UNKNOWN; activation selects family and loads detail. Show actual purpose before technical metadata. Category symbol is navigation art, not thumbnail. Card height grows; initial full summary. Detail error belongs to Inspector, not an invented family status.

**Responsive/accessibility:** Grid and Compact use same data/order/selection. Full tokens/status labels wrap at 390/901/1180. Define grid keyboard spatial/DOM order explicitly; don't copy vertical listbox arrows blindly. Native selectable buttons in a list are a viable grid foundation. Back must restore identity/focus in either mode.

**Source/dependency:** P13 catalogRow/renderCatalog; P12 FamilyCard; Floot makeCard/makeCompact layout reference. No new API or framework.

### CategoryTile

**Data:** CategoryTile.categoryId/familyCount/presentation{label,icon,description,reviewed,source}; callback selects one raw category ID. API supplies only category_id/family_count.

**States/behavior:** loading, idle/hover/focus/current, zero count, unreviewed-ID fallback. Display local reviewed label/description and per-category count; click resets category-specific Catalog. Empty category can explain zero published families without hiding its label.

**Responsive/accessibility:** icon+text, complete names; Home2–3 tile columns desktop,1–2 medium,1 mobile as space allows. Neutral fallback remains visible. UI groups are headings, not synthetic server categories or sums.

**Source/dependency:** P12 taxonomy normalization, Floot makeTile/renderHome; reviewed taxonomy is still required. No global total.

### CatalogToolbar

**Data:** current query/category/sort, category presentation, shown count/hasMore, Grid/Compact mode and callbacks.

**States/behavior:** idle/debouncing/loading, ready/no-match, invalid/stale/unavailable. Query≤128, debounce 150 ms, sort name/category, existing server filter only. Mode buttons use pressed state and make no request. Search secondary; current category/All Tools visible.

**Responsive/accessibility:** labelled controls wrap/stack; input focus stable after render. No icon-only search requirement, client-loaded “global” filters, relevance sort or numbered cursor pages.

**Source/dependency:** P13 controls/wiring and P12 allowed parameters; mode is view state.

### StatusIndicator

**Data:** distinct kind/value/scope. Inventory DISCOVERED/METADATA_RECORDED/BLOCKED/UNKNOWN; Verification REPORTED/STATIC_CHECKED/VERIFIED/UNKNOWN; evidence source_located/reported_test/reproduced_test/observed_runtime/verified_runtime.

**States/behavior:** exact recorded value; UNKNOWN explicit. Empty grade set means no family grades, not UNKNOWN Verification. Unavailable is a separate capability/value state. No overall quality meter or generic “ready” score.

**Responsive/accessibility:** full kind/value text wraps; optional semantic symbol never replaces words. Selection color is not Registry status color. Preserve raw authority when adding artist-facing explanation.

**Source/dependency:** P13 dictionaries, P12 enums, Foundation. Floot statusPill appearance only: its package-derived Inventory/grade-like Verification are incompatible.

### InspectorHeader

**Data:** FamilyDetail identity/name/summary/categories/statuses, loading/error identity, selectedId, valid origin and return callback.

**States/behavior:** idle/loading/ready/error/stale; compact summary first, nonmodal detail. Sticky Back≤900; same-context/partial/tall/changed-context policy preserves M1.

**Responsive/accessibility:** complete title/statuses; Back≥44px; programmatic heading focus after mobile entry. Proposed R2.1 wide header sticks inside its pane. No scrim/inert background/focus trap or selection-clearing close behavior.

**Source/dependency:** P13 selectFamily/goBack/runRecovery and header. Floot modal is a comparison, not the contract.

### PackageVersionList

**Data:** FamilyDetail.packages[] packageVersionId/versionLabel/sourceKind/licenseStatus/provenance; raw package_versions[].{package_version_id,version_label,source_kind,license_status,provenance}.

**States/behavior:** zero/one/many, bounded413 detail error. Successful detail is complete within≤30 packages/claims; do not invent unlimited expansion. Empty version label stays empty-recorded copy. Package license doesn't establish family license.

**Responsive/accessibility:** vertical label/value list, selectable wrapping IDs, no wide technical table or install/run/download/preview controls.

**Source/dependency:** P13 renderModel and P12 validated FamilyDetail; no API change.

### EvidenceList

**Data:** FamilyDetail.evidence{scope,items,total,nextCursor}, evidence controller loaded/hasMore/status; EvidencePage. Item: evidenceId/familyId/claim/grade/originRef/recordedAt/limitations. Raw initial evidence_summary/evidence_total/evidence_next_cursor; next items/next_cursor/catalog_revision.

**States/behavior:** empty, initial≤20, loading-more, exhausted/error/unavailable/stale. Family-only scope, dedup and revision controlled by P12. First appended record has persistent New evidence boundary and announcement/focus; grade never sets Verification.

**Responsive/accessibility:** explicit Load next evidence; keyboard outline retained; long claims wrap. Section links change scroll only. No package evidence or donor prohibition overriding cursor continuation.

**Source/dependency:** P13 renderModel/renderInspector and unchanged evidence controller.

### EmptyState

**Data:** reason: empty-library/no-categories/no-match/zero-packages/no-family-evidence; current filters and appropriate action.

**States/behavior:** distinct copy for each accepted absence. All Tools/Clear search/Home/another category only when appropriate. No failed request rendered as empty; no upload/install/scan CTA.

**Responsive/accessibility:** concise region, focusable result target when needed; decorative symbol only. Home must inspect unfiltered Catalog before declaring empty library.

**Source/dependency:** P13 state copy + P12 statuses; Home composition.

### ErrorState

**Data:** AdapterError kind/code/httpStatus/requestId, local/shared resource state, identity and recovery owner/callback.

**States/behavior:**400 invalid,404 absent,409 stale,413 bound,414 URI,503 unavailable, transport/malformed. One shared503 explanation/action; partial failures local; explicit recovery, no fixture fallback, preserve user focus.

**Responsive/accessibility:** readable wrapping text/actions; stable focus destination; principal live announcement. ARIA snapshot is not screen-reader proof.

**Source/dependency:** P13 errorText/sharedUnavailable/runRecovery, P12 error model.

### LoadingState

**Data:** resource/status, validated selected identity, loading vs append, prior loaded count and recovery busy flag.

**States/behavior:** stable reserved region and clear progress copy; focused retry action survives until successor focus exists. No synthetic item/count substitution; keep only valid data as P12 permits.

**Responsive/accessibility:** busy semantics, progress announcements, reduced-motion-safe, no cropping at 390. Back/toolbar location stable. No decorative skeleton as the only signal.

**Source/dependency:** P13 loading paths/P12 lifecycle. Independent M1 loading visual check remains open and must be recorded in V1-A1.

## 4. Supporting compositions

- LibraryHome composes tiles, All Tools and resource states without totals/featured records.
- CatalogCollection owns accepted page presentation, Grid/Compact, selected ID and keyboard/Load More coordination.
- InspectorBody combines packages, claims/provenance, evidence and unavailable fields.
- Claim/ProvenanceRecord exposes scope/field/value/class/evidence identity and recorded origin/trust/date; no new credibility classifier.
- NavigationContext stores familyId, parameter signature, revision, width/mode, row/pane anchor and focus owner. IDs/coordinates only, no stale Registry truth cache.
- PaneShell R2.1 proposes separate scroll with persistent heading and low-height/zoom fallback.
- SemanticIcon maps reviewed UI action/category IDs to coherent safe-rendered assets; no symbol asserts tool compatibility/verification.

## 5. Directly inspected donors

| Source/ref | Examined files | Reusable idea | Transfer limit |
| --- | --- | --- | --- |
| Maya Toolkit @b6487a1 | Registry UI, P12, tokens, Foundation | M1 behavior/data boundaries | Monolithic presentation, not exported component kit; acceptance conditional |
| Floot ID21bed082… v1791597392564 | prototype index/app/style/fixture; pages/_index.tsx; file tree; Resizable.tsx | Home/tiles/Grid/Compact hierarchy | Synthetic status/total/global-filter logic and modal do not transfer; Google font is not required |
| [Graph_UI @23bb4ba2](https://github.com/VladChok/Graph_UI/tree/23bb4ba2b5ec069713f40da2de6d20fa4af34b3e) | lib/display-tree.mjs, ui/styles.css | Projection distinct from domain; scroll regions | No graph mutation/execution/undo, hidden overflow or category-limit5 |
| [ReelGen @987089ae](https://github.com/VladChok/ReelGen/tree/987089ae67d17a4a775aaf3c321f17e40897cac6) | ui/tokens.css, ui/icons/registry.mjs | Semantic tokens/icon IDs/reduced motion | No play/export/remove controls, SVG-string insertion or unlicensed assets |
| [ux-lib @94bd2e3d](https://github.com/VladChok/ux-lib/tree/94bd2e3d251351b4aa1379b0cc25cbf696bad884) | DESIGN.md, tree, PT-04 sparse-table, PT-05 icons | Labelled cues, readable hierarchy, avoid sparse technical tables | Documentation/probes, not package; cannot hide UNKNOWN/zero or remove Load More |
| [design-engine @a7b07c1f](https://github.com/VladChok/design-engine/blob/a7b07c1f90d9579765b48f0deefb7f41d4b999cd/DESIGN.md) | DESIGN.md and tree | Stable actions, position restoration, spacing/type | Document calling itself mandatory isn't Friday adoption; no five-state replacement, forced clamp or game/material metaphor |
| [knowledge_app @86c1717f](https://github.com/VladChok/knowledge_app/blob/86c1717f61584e1d845bfd0d78ff50996fec7997/knowledge_app/ui/search_panel.py) | PySide6 search panel | Debounce/clear-query return | Native widgets, SQLite FTS, truncated22-char titles and HTML delegates not Browser code |

Donor provenance starts from [internal donor catalog](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/contracts/REGISTRY-maya-toolvault-ui-donors-v0.1.json). Licenses/attribution and runtime compatibility for ToolVault remain **NOT AUDITED**; no imports or dependency installation. Other catalog entries were not all re-inspected.

Fresh Floot reads were partly rate-limited. index.html later succeeded at the same version; Badge.tsx/Accordion.tsx and a1500×900 screenshot were rejected by daily limit. No current seeded Badge/Accordion contract or fresh visual acceptance is claimed.

## 6. Proposed structure — not created

```text
toolvault/ui/browser/
  adapters/registry/           existing, unchanged
  components/                 proposed card/tile/status/state/list contracts
  patterns/                   proposed Home/Catalog/Inspector/PaneShell
  navigation/                 proposed view context and focus coordination
  tokens/                     proposed accepted roles after V1-D2
docs/ui/
  component-contracts/
  taxonomy-decisions/
  visual-evidence/
```

C.2 has an exact static allow-list. New component module paths would not automatically be served. First authorized UI slice can preserve the three existing served frontend files and use named internal component boundaries; modular exports later require a separate **static asset serving** decision. No new API endpoint or allow-list edit is proposed/performed here.

## 7. Gates and gaps

V1-D2: approve direction/taxonomy/composition and ownership/licenses of intended assets. V1-I1: implement bounded read-only Home/category/catalog presentation with unchanged P12 and M1 tests; Inspector/R2.1 only under chosen layout. V1-A1: independent six-width, loading/error, text, Back/focus, actual swipe/reader/zoom and large-list review.

Missing inputs: compiled newer UI Library if elsewhere, approved taxonomy, final palette/icon rights, large-library performance evidence. **All ten requested component contracts are specified; no production component or donor code is created by V1-D1.**
