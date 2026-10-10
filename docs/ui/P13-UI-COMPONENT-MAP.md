# P13 UI Component Map v0.1

**Status:** PRELIMINARY SOURCE MAP / VISUAL ACCEPTANCE BLOCKED / IMPLEMENTATION HOLD  
**P13 ref:** `VladChok/maya-toolkit@d647a5b5557f291086f5d7dfd941bec0f440fe43`. **Floot ref:** `ToolVault UI2-B Static Prototype`, project `21bed082-e1bd-4fd9-a6f2-60cc3d333a37`, version `1791597392564`; source paths `static/__dev/prototype/{index.html,styles.css,fixture.js,app.js}`. Floot is synthetic and visually unaccepted. Source read does not grant permission to copy code or adopt tokens.

## Flow and component crosswalk

| P13 component / source | Floot analog | Registry dependency and reuse boundary | Evidence/status |
| --- | --- | --- | --- |
| Page shell, read-only banner, revision/status bar — [HTML](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry.html), [renderer](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry-app.js#L101-L116) | Rail, topbar, synthetic label | C.2 static route, P12 revision and resource states. Reuse read-only and revision messaging; no global total. | P13 SOURCE REVIEWED; browser test B01/B09–B11 reported PASS; VISUAL BLOCKED |
| Catalog controls — [HTML](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry.html#L30-L38), [wiring](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry-app.js#L374-L389) | Search and client filters; Floot lacks sort | `GET /api/v1/catalog?query&category&sort&cursor&limit`; server query ≤128; sort `name/category`. Inventory/Verification global filters unsupported. | P13 source + B04–B06/B14; visual BLOCKED |
| Category selector — [renderer](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry-app.js#L119-L149) | Home category tiles | `GET /api/v1/categories` pages: `items[].category_id`, `family_count`; P12 taxonomy injected separately. Current P13 taxonomy empty, so IDs are marked unreviewed. Counts are per category and cannot be summed to a global total. | Source + B06; Floot tile style PROTOTYPE only |
| Catalog item and selection — [renderer](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry-app.js#L153-L173) | `makeCard` / `makeCompact` | P12 `FamilyCard`: `familyId←items[].tool_id`, `displayName`, `summary`, `categoryIds`, `versionCount`, `inventoryStatus`, `verificationStatus`, `evidenceGrades`. P13 does not render summary. Count means registered package versions only. | P13 source + B02/B15; Floot layout NOT ACCEPTED |
| Catalog list/pagination/state — [renderer](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry-app.js#L175-L218) | Card Grid, Load More, empty/loading/error | `next_cursor`, `catalog_revision`, P12 controller; 30 per page by default. Distinguish empty Registry from no match. 409 discards accumulated data; 503 never falls back to fixture. | Source + B03–B05/B09/B11/B14 |
| Inspector shell — [HTML](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry.html#L47-L53), [renderer](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry-app.js#L240-L362) | Floot modal Inspector / scrim | `GET /api/v1/tools/{family_id}?expected_revision`; persistent P13 pane vs Floot dialog. P13 has no close action, so Floot focus restoration is not directly transferable. | Source + B07/B10/B12/B16; visual BLOCKED |
| Package versions / provenance / claims — [renderer](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry-app.js#L256-L284) | Synthetic package/claim sections | `package_versions[]`, `inventory.family_provenance`, `inventory.claims[]`. Zero packages valid; up to 30 packages/claims detail bound; 413 `detail_too_large`. Show scope/class, no installation inference. | Source + B07/B12 |
| Inventory / Verification / Unknown — [renderer](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry-app.js#L7-L20) | Floot status pills | Exact independent enums: Inventory `DISCOVERED/METADATA_RECORDED/BLOCKED/UNKNOWN`; Verification `REPORTED/STATIC_CHECKED/VERIFIED/UNKNOWN`. Grades are separate family evidence metadata. Never derive statuses from count or grade. | P12 strict model + B02; Floot status semantics INCOMPATIBLE |
| Evidence list / continuation — [renderer](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry-app.js#L286-L324) | Synthetic Evidence Load More | Detail embeds first ≤20 family rows and `evidence_total/evidence_next_cursor`; `GET /api/v1/tools/{family_id}/evidence?cursor&limit&expected_revision` continues family scope. P12 validates IDs/revision and deduplicates. Package evidence excluded. | Source + B08/B09 |
| Unavailable fields — [renderer](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry-app.js#L326-L329) | Floot may display synthetic source/compatibility-like information | Registry sources, Source Preview, compatibility, installed state, family license are explicitly unavailable. Do not fill from P10 fixture or Floot data. | Source + B07 |
| CSS tokens/layout/focus — [P13 CSS](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry.css), [P10 tokens](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/tokens.css) | Floot dark tokens, icons, hover/selected styling | Browser-only visual layer. P13 switches two columns→one at ≤900 px. Token adoption requires visual acceptance and license review for any external assets. | SOURCE REVIEWED; B15/B16 geometry reported; visual BLOCKED |

## Candidate library contracts, not components to create now

1. **FamilyCard/SelectableItem:** accepted P12 card data, whole-item mouse target, separate status labels, selected/focus states, summary and category presentation. Visual card versus compact row requires acceptance.
2. **CategoryNavigation:** paged category ID/count plus reviewed local taxonomy; unknown-ID fallback and direct All Families path. No fabricated labels or total.
3. **StatusAndUnknown:** family Inventory, family Verification and evidence grade as three distinct types; explicit `UNKNOWN`, empty and unavailable states.
4. **InspectorShell:** read-only detail, revision, provenance, 0–30 packages/claims, unavailable fields; responsive pane behavior to be selected after screenshots. Floot modal is only an interaction reference.
5. **EvidenceContinuation:** family-only list, first 20 + cursor pages, focus to new records, stale handling and error state.
6. **AsyncState/Controls:** loading, empty Registry, no match, 400/409/413/414/503; query/category/sort and retry/reload; server-backed pagination.

These extend the earlier [UI Library Foundation](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/docs/ui/UI-LIBRARY-FOUNDATION-v0.1.md) as a source map. Maya-native PySide/maya.cmds widgets remain a separate implementation family; none is carried into the Browser UI.

## Missing modules and decisions

- Reviewed UI category taxonomy and Home/All Families navigation are absent in P13. P12 accepts taxonomy injection; C.2 does not supply labels/icons.
- A summary-led card grid, optional compact view and a narrow-screen return/navigation affordance are absent in P13; their need and visual form await acceptance.
- Floot's global Inventory/Verification filters have no C.2 query parameters. Server support would be required for genuine global filtering; **HOLD**.
- No global family total, Registry Source Preview, package-scoped evidence stream, installation state or compatibility verdict is exposed for this screen. Do not infer or synthesize them.
- P13 and Floot screenshots are absent from this review. P13 source/runtime-test reports and Floot prototype source are different evidence classes.

## Stop

The smallest next activity is screenshot and interaction evidence review at the four required viewports. Friday must authorize any subsequent design implementation. No Browser Manager, Registry API, Floot, Maya or production code was changed in this review.
