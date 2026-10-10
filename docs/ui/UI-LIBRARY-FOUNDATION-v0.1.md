# UI Library Foundation v0.1

**Status:** ARCHITECTURE SPECIFICATION / IMPLEMENTATION HOLD  
**Date:** 2026-10-10 (Asia/Krasnoyarsk)  
**Source ref:** `VladChok/maya-toolkit@b1696297dd134a3c5ea849d48ac5cd6c871a1417`. C.1 adapter blob matches `33dc080474e3f95dd76b83337409bc02c0becf07`; C.2 HTTP blob matches `b943c0382755cf9e09505ac773ca9fece1b69e34`. Floot project `21bed082-e1bd-4fd9-a6f2-60cc3d333a37`, version `1791597392564`.

## Evidence and architecture boundary

The [P10 Browser Manager](https://github.com/VladChok/maya-toolkit/tree/b1696297dd134a3c5ea849d48ac5cd6c871a1417/toolvault/ui) is implemented on the feature/review branch as HTML, CSS and vanilla JS; it is absent from `main`. The Floot UI2-B.1 inner prototype is also vanilla HTML/CSS/JS with synthetic data inside a React-hosted iframe. Its seeded React/Radix kit is not imported by ToolVault. Source inspection does not establish visual acceptance. The [Registry adapter](https://github.com/VladChok/maya-toolkit/blob/b1696297dd134a3c5ea849d48ac5cd6c871a1417/toolvault/core/registry_catalog_adapter.py) and [HTTP API](https://github.com/VladChok/maya-toolkit/blob/b1696297dd134a3c5ea849d48ac5cd6c871a1417/toolvault/backend/read_api.py) define data boundaries; UI components do not read SQLite, Maya or file roots.

The first library is a set of component **contracts**, not newly implemented components. `UNKNOWN`, empty, unavailable and not applicable remain different concepts. Package registration does not prove installation; evidence grade does not equal family verification.

## Browser component contracts

### 1. Design Tokens

- **Purpose:** one semantic visual vocabulary for Browser UI.
- **Inputs:** theme, spacing scale, typography, surface/text/border/focus/status roles, breakpoint and reduced-motion preference.
- **States/behavior:** normal, hover, active, selected, disabled, focus-visible, loading. No state should rely only on color.
- **Accessibility:** contrast review at accepted viewports; visible focus; reduced motion; readable status text.
- **Dependencies:** CSS custom properties; no required component framework.
- **Sources:** [P10 tokens.css](https://github.com/VladChok/maya-toolkit/blob/b1696297dd134a3c5ea849d48ac5cd6c871a1417/toolvault/ui/tokens.css), Floot `static/__dev/prototype/styles.css`.
- **Evidence/reuse boundary:** both sources read; Floot screenshots unavailable. Friday reserves final token selection until visual acceptance. Do not silently mix palettes.

### 2. Status / Unknown Display

- **Purpose:** display a value and its authority/scope without upgrading a claim.
- **Inputs:** `kind` (`inventory`, `verification`, `evidence`), exact enum value, subject scope/ID, optional explanatory text.
- **States/behavior:** known value, `UNKNOWN`, unavailable. Inventory family enum: `DISCOVERED`, `METADATA_RECORDED`, `BLOCKED`, `UNKNOWN`. Verification family enum: `REPORTED`, `STATIC_CHECKED`, `VERIFIED`, `UNKNOWN`. Evidence grade is separately `source_located`, `reported_test`, `reproduced_test`, `observed_runtime` or `verified_runtime`.
- **Accessibility:** visible full label; assistive text includes kind and scope; no color-only meaning.
- **Dependencies:** Registry view model; no direct database access.
- **Sources:** [inventory_registry.py](https://github.com/VladChok/maya-toolkit/blob/b1696297dd134a3c5ea849d48ac5cd6c871a1417/toolvault/core/inventory_registry.py), C.1 adapter; Floot `statusPill` is visual reference only.
- **Evidence/reuse boundary:** source-reviewed enums and validation; runtime rendering not proven. Can be used across Browser screens; Maya-native uses same semantic contract with separate widgets.

### 3. Loading / Error / Empty State

- **Purpose:** distinguish request lifecycle from content absence.
- **Inputs:** state `loading`, `empty-catalog`, `no-match`, `stale`, `unavailable` or `detail-too-large`; API error code; retry/clear callback.
- **Behavior:** 409 clears mixed-revision pages; 503 offers retry but no fixture fallback; 413 gives bounded detail error; empty Catalog and zero search results have distinct copy.
- **Accessibility:** live announcement on transition, focusable action, no repeated noisy announcements.
- **Dependencies:** read-only request controller.
- **Sources:** P10 `message`/`loadCatalog`, Floot `updateResults`, C.2 error envelope.
- **Evidence/reuse boundary:** Floot states are synthetic controls, not Registry error proof. Browser pattern only; native Maya dialogs need separate UX.

### 4. Catalog Item / Selection

- **Purpose:** selectable family card or compact row.
- **Inputs:** `familyId`, name, summary, category IDs/labels, registered package count, independent inventory/verification values, selected/busy flags.
- **States/behavior:** normal, hover, focus, selected, loading, unavailable. Mouse click opens Inspector once; keyboard activation works. Selection persists by ID across rerender when family remains valid.
- **Accessibility:** native button or equivalent fully specified listbox pattern; visible focus and selected state, meaningful accessible name.
- **Dependencies:** read-only FamilyCard model and accepted UI taxonomy. No source preview or install action.
- **Sources:** P10 `renderCatalog` and Floot `makeCard`/`makeCompact`.
- **Evidence/reuse boundary:** P10 source-reviewed and prior test report; Floot DOM-checked but not visually accepted. Do not reuse P10 installed-state line for Registry inventory.

### 5. Inspector Shell

- **Purpose:** contextual family detail panel.
- **Inputs:** family ID, detail payload, revision, origin trigger, close callback, loading/error state.
- **States/behavior:** closed/open/loading/error; sections for categories, 0–30 packages, provenance, 0–30 claims and family evidence. Close by button, Escape or backdrop; restore focus to trigger, with stable fallback after rerender.
- **Accessibility:** dialog name, focus containment, inert background, keyboard close, scrollable content with clear headings.
- **Dependencies:** detail adapter; no Maya execution or Registry source preview.
- **Sources:** P10 `renderInspector`; Floot `openInspector`/`closeInspector`.
- **Evidence/reuse boundary:** Floot focus and dialog DOM behavior checked; visual acceptance unavailable. Package limit/error behavior is from C.1 source, not tested here.

### 6. Evidence List / Pagination

- **Purpose:** show family-scoped evidence and continuation.
- **Inputs:** `evidence_summary[]`, `evidence_total`, `evidence_next_cursor`, `catalog_revision`; later `items[]` and `next_cursor`.
- **States/behavior:** initial up to 20, loading next, exhausted, stale, error. Preserve API order (`recorded_at`, `evidence_id`); deduplicate on `evidence_id`; discard continuation on 409. Do not label family stream as package evidence.
- **Accessibility:** explicit Load More button, busy and result-count announcements, focus on newly revealed content or action.
- **Dependencies:** evidence API and revision-aware request controller.
- **Sources:** C.1 `detail`/`evidence` and tests; Floot `renderEvidence`.
- **Evidence/reuse boundary:** source-reviewed C.1; Floot 20→23 DOM check on synthetic fixture. Friday holds package-scoped expansion.

### 7. Search / Filter Controls

- **Purpose:** optional search and category/sort controls without making keyboard typing the primary navigation path.
- **Inputs:** query ≤128 characters, category ID, sort `name` or `category`; pagination reset callback.
- **States/behavior:** input, pending, invalid, no-match. On change, cancel/discard older response, reset cursor, then request page 1. Global Inventory/Verification controls are held until server support.
- **Accessibility:** visible labels, native keyboard behavior, results live region, no focus loss after rerender.
- **Dependencies:** Catalog route and explicit UI category taxonomy.
- **Sources:** P10 controls; Floot search/filters as interaction reference; C.1/C.2 Catalog parameters.
- **Evidence/reuse boundary:** C.1 source reviewed; Floot search DOM checked. Floot currently has no sort control, so sorting design is not visually accepted.

## Browser and Maya-native separation

The [recovered Maya scripts](https://github.com/VladChok/maya-toolkit/tree/b1696297dd134a3c5ea849d48ac5cd6c871a1417/recovery/originals) contain `maya.cmds` windows and a PySide6/PySide2 checklist dialog. They are separate product tools with scene/viewport callbacks. Their behavior may inform UX research; their widgets are not Browser components and cannot be imported into this library without dependency, ownership, license and Maya lifecycle review. No Maya runtime check was performed.

## Proposed structure — not created

```text
ui/browser/tokens/
ui/browser/primitives/{status,state,focus}/
ui/browser/patterns/{catalog-item,inspector-shell,evidence-list,search-controls}/
ui/browser/adapters/{fixture,registry}/
ui/maya-native/{references,contracts}/
docs/ui/{components,decisions,screens,references}/
```

Component records should include purpose, exact source ref/path, owner/license, input contract, states, behavior, accessibility, dependencies, source-review status, runtime-test status, visual-acceptance status and reuse boundary.

## Friday decisions and next gate

Home hides unverified total; categories use explicit UI taxonomy; global status filters stay on hold; package evidence and >30-item detail expansion stay outside the first slice; tokens await visual acceptance; Registry Source Preview stays unavailable. These are decisions following the source findings, not retroactive claims about current code. Implementation remains HOLD.
