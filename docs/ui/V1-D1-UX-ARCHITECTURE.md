# V1-D1 UX Architecture

**Date:** 2026-10-10 (Asia/Krasnoyarsk). **Status:** DESIGN DISCOVERY / PROPOSAL / IMPLEMENTATION HOLD / TAKE=0.  
**Verified baseline:** `codex/p13-ui-m1-fix-pass@b6487a1aa6076415e1a3eacdc4060f5ccd9499d2`. [Accepted M1 review](https://github.com/VladChok/maya-toolkit/blob/3e5443f128e1ba157c0ebf8c5f6f6ccdbefc4758/docs/ui/P13-UI-M1-INDEPENDENT-VISUAL-ACCEPTANCE-REPORT.md) remains PASS WITH CONDITIONS; [UI2-B specification](https://github.com/VladChok/maya-toolkit/blob/6fd4fea8b98cec8214cc573d3608f4d71f95b3d8/docs/ui/P13-UI2-B-UX-REMEDIATION-SPECIFICATION.md) defines preserved M1 behavior and deferred R2.1. V1-D1 closes no runtime/accessibility evidence gap and claims no new visual PASS.

Companion documents: [Component System](V1-D1-COMPONENT-SYSTEM.md), [Visual Direction](V1-D1-VISUAL-DIRECTION.md).

## 1. Source and product model

Reviewed [P13 M1 renderer](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/toolvault/ui/registry-app.js), [page](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/toolvault/ui/registry.html), [CSS](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/toolvault/ui/registry.css), [P12 models](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/toolvault/ui/browser/adapters/registry/view-models.js), [controller](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/toolvault/ui/browser/adapters/registry/request-controller.js), [C.1 catalog](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/toolvault/core/registry_catalog_adapter.py), [Foundation](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/docs/ui/UI-LIBRARY-FOUNDATION-v0.1.md) and pinned internal donors. Floot project21bed082-e1bd-4fd9-a6f2-60cc3d333a37, version1791597392564 is a synthetic source reference, visually unaccepted.

“Tool” is the artist-facing label for one Registry **family**, not a candidate, installed executable or individual file. Packages are registered versions belonging to that family. Discovery should succeed without knowing a name: category gives a workflow context, real summary explains purpose, Inspector shows what is recorded.

If summaries/categories are sparse, visual design cannot manufacture useful descriptions or tags. Improving Registry metadata is an upstream content question outside this research. No generated purpose, compatibility, thumbnail or featured recommendation.

## 2. Information architecture

```mermaid
flowchart LR
  O[Open ToolVault] --> H[Library Home]
  H --> C[Category Catalog]
  H --> A[All Tools]
  C --> T[Select a family]
  A --> T
  T --> I[Inspector]
  I --> B[Back to selected family]
  B --> T
  C --> H
  A --> H
```

| Area | Content/navigation | Authority |
| --- | --- | --- |
| Library Home | Category tiles, All Tools, read-only/revision state, secondary search | Categories and initial unfiltered Catalog state; reviewed local taxonomy |
| Catalog | Category title/breadcrumb, Grid/Compact, query/category/sort, shown count, cards, Load next page | P12 accepted pages, current revision |
| Inspector | Compact family summary, separate statuses, registered versions, claims/provenance, family evidence, unavailable fields | FamilyDetail and EvidencePage |
| Shared request state | Loading, empty/no-match, partial error, stale/unavailable, explicit recovery | P12 lifecycle plus preserved M1 focus policy |

Home/Catalog are proposed presentation states of the existing Registry page, not new API routes. One family is selected at a time.

## 3. Library Home

Home answers “What task are you doing?” through labelled category tiles and visible **All Tools**. Use a restrained title/read-only indicator, reviewed category symbol, label and brief taxonomy description. A tile's count is the API's **per-category family_count**. All Tools has no unverified global count. No hero total, featured tools or fake previews.

P12 already accepts `taxonomy={categoryId:{label,icon,description}}`. These labels/icons/descriptions are **local navigational copy**, not Registry fields or tool claims. Friday must approve their content/ownership. Unknown IDs stay visible with literal ID, neutral icon and “Unreviewed category label”. Do not promote Floot's six fixture categories into actual Registry taxonomy.

Many categories may be arranged under reviewed UI headings. Such groups are presentation only: no summed count and no synthetic category filter. C.1 supports one category ID per request, not OR filtering several IDs. Families can belong to multiple categories; counts overlap. All Tools includes uncategorized families.

### Home states

Open Home with Categories.loadAll and an initial unfiltered Catalog page using existing P12 methods and revision handling. A category click starts that category's Catalog chain. Do not treat “no categories” as an empty library.

| State | Presentation |
| --- | --- |
| Connecting/loading | Reserved tile region and progress text; counts withheld until accepted response |
| Categories ready, families exist | Tiles and All Tools; no global total |
| No categories, families exist | “No categories are recorded” and prominent All Tools |
| Unfiltered Catalog empty | “No tool families are published in this Registry revision”; no install/upload/scan CTA |
| Shared unavailable/missing Registry | One 503 explanation and Retry Registry; frontend cannot diagnose a specific local root beyond error contract |
| Categories alone fail | Local category error; valid All Tools/Catalog remains usable |
| Stale/revision change | P12 discards stale data; explain and explicitly reload, never show old counts as current |

Candidate-only Registry can yield an empty family catalog; candidates are never promoted by the UI.

### Recently viewed — optional local proposal

**Recommend no persistent recents in V1-I1.** A current-tab in-memory shelf can later be labelled “Viewed in this session”, never popular/recommended.

If separately approved, opt-in `sessionStorage` may retain ≤12 family IDs, schema and current revision in recency order. Store no script, path, name, summary, package, claim, evidence or credential data. Provide Clear history and in-memory fallback when storage is denied. Disable by default. Revision change clears the list: same browser origin does not guarantee the same library after a local server source switch.

Display titles only from current validated session models. Clicking uses existing detail selection with expected_revision; 404/stale gives an honest error. Do not fetch the whole library or batch-prefetch detail to fill the shelf. This is a proposal, not an implemented or privacy-audited mechanism; it never writes Registry.

## 4. Catalog

Default **Grid** for purpose-led discovery, with explicit **Compact List** as an alternate presentation of the same accepted dataset, selection, query and order. Switching mode makes no request.

ToolCard shows full name, actual summary (or “No description recorded”), recorded categories via reviewed labels, number of **registered package versions**, separate Inventory and Verification, and separately labelled family evidence grades. Zero versions is valid. Category art is a navigational symbol, not a tool thumbnail.

Cards grow to content; compact mode reduces chrome/spacing without hiding identity/statuses. Initially retain full summaries. Shortened descriptions require a later explicit decision and visible full-description access; no tooltip-only critical content. Normal grid row order follows server/DOM order, not masonry.

### Search, filtering, sorting

C.1 uses `query.casefold().strip()` with substring matching `instr(search_key,needle)>0`. Existing search is not synonym/semantic/typo-tolerant/relevance search. Use “Name or description”; a user can try a task fragment if it exists in stored metadata. Preserve query ≤128, 150ms debounce and stale-response cancellation/discard.

Only one server category and sort **name/category** are supported. No global Inventory/Verification/evidence/license/compatibility filter. Filtering loaded pages must not masquerade as all-library filtering; no suggestions built from an incomplete client list. Search remains secondary to workflow exploration.

### Pagination and large libraries

Keep initial 30 (P12 default), opaque cursor, identical parameters on continuation, server order and explicit **Load next page**. Query/category/sort changes reset the chain. “30 shown · more available” is loaded-state copy, not total library size. No arbitrary numbered-page jumps or hidden fetch-all prerequisite.

Categories.loadAll exhausts categories, while families remain incremental. Server category/search reduces browse volume. Do not preload thousands of families for Home or local status filters.

Performance at hundreds/thousands is NOT PROVEN by M1's60-family evidence. V1-I1 should profile synthetic 300/1000/3000 families and appended pages for request/render latency, DOM growth, keyboard movement and anchors. Virtualization is a later proposal if measured costs require it; variable heights, accessibility and focused-item retention complicate it. Do not prematurely alter P12 or silently evict accepted pages.

## 5. Inspector

Keep a nonmodal contextual panel, with:
1. full family name/purpose/categories and independent Inventory/Verification;
2. registered package versions, license/source kind and recorded provenance;
3. claims with scope/class/value/evidence identity and family provenance;
4. family-scoped evidence, limitations and explicit continuation;
5. unavailable Sources/Source Preview/compatibility/installed state/family license.

Technical IDs/revision remain accessible but subordinate to purpose. Artist-friendly section labels may explain data without upgrading authority. Claim class, provenance trust and evidence grade remain separate concepts.

Zero packages: preserve M1's valid-empty and no-installation-inference copy. More than30 packages/claims gives413; no UI workaround/new endpoint or silently incomplete list. Long descriptions, claims and IDs wrap. Detail embeds ≤20 family evidence records; continuation uses the accepted cursor/revision and dedup rules. Total belongs only to that family's evidence stream; package-scoped evidence remains unavailable here.

Propose section links for long details, scrolling existing content without requests or hidden sections. Avoid an overall “quality”/verified score. Preserve one shared503 explanation and local partial failures.

## 6. Desktop/mobile and R2.1

Above900px, propose compact Home/All Tools/category navigation, Catalog and contextual Inspector. With no selection, Catalog should use useful width rather than reserving half the screen for an idle blank pane; V1-D2 decides collapsed vs reserved detail space.

**R2.1 design proposal:** workspace fits remaining viewport height; Catalog and Inspector scroll independently, with persistent headings/context. Separate anchors, natural wheel/keyboard scrolling and normal Tab exit. Long evidence increases Inspector scroll extent, not whole-page height. Never hide overflow to suppress content. Low-height/zoom layouts fall back to document scroll when bounded panes would be unusable. This is not implemented/accepted by discovery.

At≤900px, retain M1's stacked Catalog→Inspector and sticky explicit Back. Select brings detail to16px inset; Back restores selection/context. No Floot modal scrim, focus trap or selection-clearing close action. At901px, desktop panes must remain readable even with one grid column and no sidebar. Test899/900/901.

### Preserved M1 invariants

- full wrapping of names, both statuses and important fields;
- same-context Back keeps accepted pages/filters/selection and makes no request;
- ordinary fully visible origin restores±4px; **partly visible origin returns fully visible when it fits**, per Friday; oversized target is top-aligned;
- query/revision/width or Grid/Compact geometry changes invalidate old pixel position but preserve valid identity;
- explicit409/503 recovery, fresh focus destination, no body fallback or stealing focus the user moved elsewhere;
- distinct hover/selected/keyboard focus, New evidence boundary and keyboard outline;
- single shared503 message and correct read-only badge.

## 7. State/API boundary

`Registry → C.1 → C.2 GET → unchanged P12 → proposed presentation → DOM`.

View state holds Home/Catalog location, selected family ID, mode, taxonomy, valid scroll/focus origins and optional preferences. It cannot duplicate Registry truth, rewrite statuses or retain stale pages outside P12.

| Existing route | Supported use |
| --- | --- |
| GET /api/v1/catalog | query/category/sort/cursor/limit; items, next_cursor, catalog_revision |
| GET /api/v1/categories | raw IDs/per-category counts; cursor/limit/expected_revision through P12 |
| GET /api/v1/tools/{familyId} | accepted detail/packages/inventory claims/provenance/inline family evidence |
| GET /api/v1/tools/{familyId}/evidence | family-only continuation, cursor/limit/expected_revision |

No new API routes, install/run/scan, script upload, Registry edit, source preview or fixture fallback. **Inventory ≠ Verification ≠ evidence grade; registered versions ≠ installed; UNKNOWN remains UNKNOWN.** Empty, unavailable, no-match and failure remain distinct.

Keep400 rejected request,404 missing family,409 stale revision/cursor,413 bound,414 URI too long,503 unavailable, transport and malformed response distinct. Neither request failure nor missing capability is a new verification grade.

## 8. Scenarios and Friday decisions

| Artist task | Flow | Future acceptance |
| --- | --- | --- |
| Find a purpose without knowing name | Home→category→scan summaries→tool→inspect | Task evaluation using real contract fields |
| Find uncategorized tool | All Tools→optional description fragment search | All families reachable; search limits clear |
| Compare purposes | Grid/Compact switch, same items/order/selection | No request; stable focus and valid anchor |
| Understand recorded authority | Separate statuses, packages, claim class/provenance, evidence | No installation/verification inference |
| Return after long reading | Back to selected card/row | Ordinary/partial/tall/revision/resize cases |
| Registry changes/disappears | Explicit recovery | Current revision, stable focus, no fallback |

V1-D2 must decide direction, taxonomy content/ownership, full-summary density, idle Inspector width, R2.1 scrolling, UI language and optional local preferences/history. V1-I1 then implements only an authorized slice; V1-A1 independently reviews the running result. M1 evidence conditions stay open. **STOP after publishing these research documents.**
