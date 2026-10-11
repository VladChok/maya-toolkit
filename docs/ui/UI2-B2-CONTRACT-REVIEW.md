# UI2-B2 Contract Review

**Status:** SOURCE REVIEWED / INTEGRATION NOT PROVEN / UI2-C HOLD  
**Date:** 2026-10-10 (Asia/Krasnoyarsk)  
**Repository:** `VladChok/maya-toolkit`, `review/maya-ui-source-of-truth-v0.1` at `b1696297dd134a3c5ea849d48ac5cd6c871a1417`. The C.1 adapter/test blobs match commit `33dc080474e3f95dd76b83337409bc02c0becf07`; the C.2 HTTP/test blobs match `b943c0382755cf9e09505ac773ca9fece1b69e34`.  
**Floot:** ToolVault UI2-B Static Prototype, project `21bed082-e1bd-4fd9-a6f2-60cc3d333a37`, version `1791597392564`.

## Evidence boundary

This is a source and test-code review. Python tests, live Registry, Maya, and production UI were not run for this document. Floot uses synthetic fixture data. `IMPLEMENTED ≠ SOURCE REVIEWED ≠ TESTED ≠ VISUALLY ACCEPTED`.

Pinned sources: [C.1 adapter](https://github.com/VladChok/maya-toolkit/blob/b1696297dd134a3c5ea849d48ac5cd6c871a1417/toolvault/core/registry_catalog_adapter.py), [C.1 tests](https://github.com/VladChok/maya-toolkit/blob/b1696297dd134a3c5ea849d48ac5cd6c871a1417/tests/test_toolvault_registry_catalog_adapter.py), [C.2 API](https://github.com/VladChok/maya-toolkit/blob/b1696297dd134a3c5ea849d48ac5cd6c871a1417/toolvault/backend/read_api.py), [C.2 tests](https://github.com/VladChok/maya-toolkit/blob/b1696297dd134a3c5ea849d48ac5cd6c871a1417/tests/test_toolvault_read_api.py), [Registry validation](https://github.com/VladChok/maya-toolkit/blob/b1696297dd134a3c5ea849d48ac5cd6c871a1417/toolvault/core/inventory_registry.py), [P10 UI](https://github.com/VladChok/maya-toolkit/blob/b1696297dd134a3c5ea849d48ac5cd6c871a1417/toolvault/ui/app.js). Floot sources inspected: `static/__dev/prototype/{fixture.js,app.js,index.html,styles.css}` and `UI2-B1-REGISTRY-MAPPING.md`.

## Route and field contract

| Registry-mode route | Accepted query parameters | Response paths used by UI |
| --- | --- | --- |
| `GET/HEAD /api/v1/health` | none | `status`, `api_version`, `catalog_revision` |
| `GET/HEAD /api/v1/catalog` | `query`, `category`, `sort`, `cursor`, `limit` | `items[]`, `next_cursor`, `catalog_revision` |
| `GET/HEAD /api/v1/categories` | `cursor`, `limit`, `expected_revision` | `items[].category_id`, `items[].family_count`, `next_cursor`, `catalog_revision` |
| `GET/HEAD /api/v1/tools/{family_id}` | `expected_revision` | `tool`, `package_versions[]`, `inventory`, `evidence_summary[]`, `evidence_total`, `evidence_next_cursor`, `catalog_revision` |
| `GET/HEAD /api/v1/tools/{family_id}/evidence` | `cursor`, `limit`, `expected_revision` | `items[]`, `next_cursor`, `catalog_revision` |

The route retains `/tools/` for P10 compatibility. `items[].tool_id` and `tool.tool_id` are family IDs. Candidate-only Registry yields empty Catalog/Categories; candidate is not promoted to family.

Catalog card paths: `items[].tool_id`, `display_name`, `summary`, `category_ids[]`, `version_count`, `inventory_status`, `verification_status`, `evidence_grades[]`. Compatibility fields are intentionally `kind="unknown"`, `compatibility_verdicts=[]`, `installed_state="unknown"`.

Detail paths: `tool.{tool_id,display_name,summary,category_ids,package_version_ids}`; `package_versions[].{package_version_id,tool_id,version_label,source_kind,license_status,provenance}`; `inventory.{inventory_status,verification_status,family_provenance,claims[]}`. Provenance exposes `provenance_id`, `origin_kind`, `observed_at`, `trust_level`. Claims expose `claim_id`, `subject_type`, `subject_id`, `field`, `value`, `claim_class`, `evidence_id` and `provenance`. Evidence exposes `evidence_id`, `subject_type`, `subject_id`, `claim`, `grade`, `origin_ref`, `recorded_at` and `limitations[]`. Registry detail `sources=[]`, `compatibility=[]`, and top-level installed/license remain unknown; do not infer positive claims from them.

## UI-to-API mismatch matrix

| Topic | UI expectation / P10 behavior | Actual C.1/C.2 behavior | Severity and resolution | API change? |
| --- | --- | --- | --- | --- |
| Family identity | Floot `family.id`; P10 `tool_id` | `tool_id` is family ID; only curated families appear | High: UI adapter names it `familyId`; never join by name or candidate | No |
| Home total | Floot counts complete synthetic array | Catalog computes SQL total but does not return it | High: Friday decision: do not display unverified global total | No for first slice |
| Categories | Floot has labels/icons/descriptions and counts | `category_id` + distinct `family_count` only; paged | High: exhaust category pages, use explicit reviewed UI taxonomy with unknown-ID fallback | No for first slice |
| Cards | Floot description, package count, two statuses | Catalog has `summary`, `version_count` and separate statuses | Medium: map directly; registered package count is not installed state | No |
| Search/sort | Floot client search; P10 sends server query/category/sort and reads one 100-row page | Query ≤128 chars; sort only `name`/`category`; limit 1–100; opaque cursor | High: server query, cancel stale requests, traverse pages; reset cursor on parameter change | No |
| Global status filters | Floot filters full synthetic array | No Inventory/Verification filter parameters | High: Friday decision: HOLD global status filters until server support | Yes if restored globally |
| Inventory | Floot derives “Registered” from package count | Family enum `DISCOVERED`, `METADATA_RECORDED`, `BLOCKED`, `UNKNOWN` | Blocker: render exact family status, separate from package count and installation | No |
| Verification | Floot uses evidence grades as family status | Family enum `REPORTED`, `STATIC_CHECKED`, `VERIFIED`, `UNKNOWN`; `VERIFIED` requires linked runtime claim/evidence gate | Blocker: independent types and labels; never promote `reported_test` | No |
| Inspector packages | Floot supports zero/multiple synthetic packages | `package_versions[]` supports zero; detail rejects >30 packages with 413 | High: zero is valid, no “not installed”; Friday: no >30 expansion in first slice | No for first slice |
| Claims/provenance | Floot synthetic free text | Family and associated package claims, ≤30 total; class `FACT`/`ANALYZER_INFERENCE`/`REPORTED`/`RUNTIME_RESULT` with subject/provenance | High: show class/scope and source-backed provenance; 413 gets a bounded error state | No for first slice |
| Evidence | Floot reveals 20 then more | Detail embeds first 20 family-scoped rows, `evidence_next_cursor`; evidence route continues family scope only | High: seed from detail, load continuation with revision, deduplicate IDs; do not claim package evidence is present | No for first slice |
| Revision | Floot has no network revision; P10 stores catalog revision | Every response has `catalog_revision`; categories/detail/evidence accept `expected_revision`; cursor binds route/filter/revision | Blocker: bind Inspector and continuation to selection revision; on 409 discard pages and restart | No for first slice |
| Source Preview | P10 shows bounded synthetic source | Registry `sources=[]` and preview route 404 | Blocker: Friday decision: no Registry Preview, never substitute fixture data | No |

## Pagination and failure behavior

Catalog has no `expected_revision` parameter on its first request. Categories/detail/evidence accept it. Each HTTP request pins one generation for projection and serialization, but consecutive requests may see different generations. Compare returned revisions and reject mixed-page UI; cursor itself is bound to route, filter signature and generation. Changing search/category/sort starts a new pagination chain. Distinct category counts cannot be summed into an overall family total.

Adapter limit is 1–100. Malformed, wrong-route or changed-filter cursor → `400 bad_cursor`; prior-generation cursor → `409 stale_cursor`; malformed expected revision → `400 bad_parameter`; old expected revision → `409 stale_revision`. Other UI-facing cases: `404 not_found`, `413 detail_too_large` for >30 packages/claims, `413 response_too_large` above 256 KiB, `414 uri_too_long` for request or continuation URI, `503 catalog_unavailable` for missing/corrupt Registry generation. Envelope: `{"error":{"code","message","request_id"}}`. No Registry-to-fixture fallback. The server checks next-page URI length before returning a cursor.

## Friday decisions, separate from source findings

1. Hide unverified Home total.
2. Use explicit UI taxonomy for category labels/icons, with ID fallback.
3. Hold global status filters until server support.
4. Do not expand package evidence or the 30-item detail bounds in the first UI slice.
5. Choose final design tokens only after visual acceptance.
6. Keep Registry Source Preview unavailable; fixture preview must remain marked synthetic.

## Integration gate

A future read-only adapter should expose `FamilyCard`, `CategoryTile`, `FamilyDetail` and `EvidencePage` with explicit revision and opaque cursor. It must not compute inventory/verification from packages or evidence grades. Integration tests should cover zero/multiple packages, Unknown values, 20→21 evidence, category continuation, mixed revisions, 400/409/413/414/503 and Registry preview 404. Production integration remains NOT PROVEN.
