# P12 — Registry Read-Only UI Adapter v0.1

**Status:** IMPLEMENTED / SOURCE REVIEWED / UNIT TESTED / LOCAL SYNTHETIC INTEGRATION PASS / LIVE REGISTRY NOT PROVEN / PRODUCT UI INTEGRATION HOLD

**Branch:** `codex/p12-registry-ui-adapter` from `codex/p10-3-fixture-readonly-manager@70cc285e361f48e5c2dba30b06870e84703be9ce`

**Inputs reviewed against source:** C.1 `toolvault/core/registry_catalog_adapter.py`, C.2 `toolvault/backend/read_api.py`, Registry schema `toolvault/core/inventory_schema_v1.sql`, P10 `toolvault/ui/app.js`, and [UI2-B2 Contract Review](UI2-B2-CONTRACT-REVIEW.md). The code matched the documented contract; no C.1/C.2 change and no new endpoint were needed.

## Data flow and boundary

`Registry → C.1 Catalog Adapter → C.2 HTTP API → P12 UI Adapter → future UI components`

The adapter is plain ES modules with no dependencies. HTTP is injected as `transport(path, { signal }) → Promise<{ status, body }>`. It never touches SQLite, Maya, file roots or Registry internals. It contains no fixture data and no fallback path. It is not served by the C.2 static route list (`/`, `/index.html`, `/app.js`, `/tokens.css`). Wiring it into a page requires a separate decision, because that list lives in C.2.

## Files

| Path | Role |
| --- | --- |
| `toolvault/ui/browser/adapters/registry/view-models.js` | Payload validation and mapping, enums, limits, `AdapterError` |
| `toolvault/ui/browser/adapters/registry/request-controller.js` | Read-only request controller |
| `toolvault/ui/browser/adapters/registry/index.js` | Public entry point |
| `toolvault/ui/browser/package.json` | `{"type":"module"}` only, so Node loads `.js` as ESM |
| `tests/js/registry-ui-adapter/*.mjs` | Synthetic fixtures and `node:test` suites |

## Public API (`index.js`)

- `createRegistryController({ transport, taxonomy = {}, pageLimit = 30, evidenceLimit = 30, maxPages = 1000 })`
  - `catalog.load({ query?, category?, sort? })`, `catalog.loadMore()`, `catalog.restart()`
  - `categories.loadAll()`
  - `detail.select(familyId)`, `detail.clear()`, `detail.restart()`
  - `evidence.loadMore()`
  - `getState()` returns a frozen snapshot of `catalog`, `categories`, `detail` and `evidence`. `subscribe(fn)` returns an unsubscribe function.
- Mappers: `toFamilyCard`, `toCatalogPage`, `toCategoryTile`, `toCategoryPage`, `toFamilyDetail`, `toEvidencePage`, `normalizeTaxonomy`, `categoryPresentation`, `parseErrorEnvelope`.
- Contract constants: `INVENTORY_STATUSES`, `VERIFICATION_STATUSES`, `EVIDENCE_GRADES`, `CLAIM_CLASSES`, `CLAIM_SUBJECTS`, `ORIGIN_KINDS`, `TRUST_LEVELS`, `SOURCE_KINDS`, `LICENSE_STATUSES`, `SORTS`, `LIMITS`, `VALUE_STATE`, `STATUS`, `ROUTE_PARAMETERS`, plus `buildPath` and `AdapterError` (`kind`, `code`, `httpStatus`, `requestId`).

## View models

| Model | Fields | Rules |
| --- | --- | --- |
| `FamilyCard` | `familyId`, `displayName`, `summary`, `summaryState`, `categoryIds`, `versionCount`, `inventoryStatus`, `verificationStatus`, `evidenceGrades`, `evidenceScope="family"` | `familyId` comes only from `tool_id`. Statuses are copied verbatim after an exact enum check, never derived from `version_count` or grades. Grades come back in canonical order. |
| `CategoryTile` | `categoryId`, `familyCount`, `presentation{label, icon, description, reviewed, source}` | Label and icon come only from the injected taxonomy. An unknown ID falls back to `{label: id, icon: "unknown", reviewed: false, source: "fallback"}`. There is no global total. |
| `FamilyDetail` | identity, `summary`, `categoryIds`, `catalogRevision`, `packages[]`, `packagesState`, `inventoryStatus`, `verificationStatus`, `familyProvenance`, `claims[]` (scope/class/provenance), `evidence{scope:"family", items, total, nextCursor, packageScoped:"not_applicable"}`, `unavailable{sources, sourcePreview, compatibility, installedState, license}` | Zero packages gives `packagesState="empty"`, not "not installed". Cross-checks enforced: package IDs, evidence IDs, `evidence_total` against the cursor, claim scopes, ≤30 packages/claims, ≤20 inline evidence. |
| `EvidencePage` | `familyId`, `scope="family"`, `items[]`, `nextCursor`, `catalogRevision` | Items must be family-scoped for the requested family. Evidence grade is a separate concept from family verification. |

Value states stay distinct: Registry `UNKNOWN` stays a verbatim enum value; `empty` means the API returned an empty value or list; `unavailable` means Registry mode does not provide the data; `not_applicable` means the concept does not apply to this scope. Payloads are strictly validated: required fields, types, enums, ID and revision patterns, cursor shape, limits and duplicates. Unknown extra fields are ignored and never propagated.

## Request controller behaviour

- Parameters are allow-listed per route. Inventory/verification filters, `limit` or `cursor` overrides and unknown keys are rejected with `invalid_request` before any request. Query must be ≤128 characters, sort is `name` or `category`, IDs are pattern-checked.
- Catalog: server-side query, category and sort. Pagination uses an opaque cursor and resends the same parameters in a fixed encoding. Any `load()` resets the chain. Each page must carry the chain revision.
- Categories: `loadAll()` follows every page and sends `expected_revision` on continuations.
- Detail: sends `expected_revision` set to the catalog revision when a catalog is loaded. Evidence is seeded from the detail's 20 items; `loadMore()` continues with the cursor, `limit` and `expected_revision`, and deduplicates by `evidence_id`.
- Stale responses: each resource keeps a request counter and its own `AbortController`. Older responses are dropped, including evidence for a previous selection.
- Cursor safety: a repeated or self-referencing cursor gives `cursor_cycle`; a family or category repeated across pages gives `duplicate_id`; more than `maxPages` pages gives `page_limit`.
- Revision safety: on `409 stale_revision`/`stale_cursor` or a revision mismatch, accumulated pages are dropped, the Inspector and evidence selection are invalidated, and the state becomes `stale` with `recoverable: true`. Recovery is only by explicit `restart()`. A newer revision in one view marks older views stale, so mixed revisions are never shown as one result.
- Errors: 400 → `invalid_request`, 404 → `not_found`, 409 → `stale` (other 409 codes → `http_error`), 413 → `too_large`, 414 → `uri_too_long`, 503 → status `unavailable`; transport failure → `transport`; a bad 200 payload → `malformed`; a broken error envelope → `malformed_error`. Errors are never turned into empty results and there is no fixture fallback.

## Verification (2026-10-10)

| Level | Command | Result |
| --- | --- | --- |
| UNIT TESTED | `node --test 'tests/js/**/*.test.mjs'` (Node 22.22) | **46/46 PASS** (18 view-model, 28 controller) |
| Test strength | 5 deliberate defects injected into a scratch copy | 4 killed directly; the stale-response guard is two-layer (request counter + abort) and is killed when both layers are removed |
| LOCAL SYNTHETIC INTEGRATION | ad hoc, not committed: real C.2 `make_server(provider="registry")` over genuine synthetic Registry v1 files built with existing test helpers, adapter via `fetch` | **12/12 PASS**: 3 catalog pages, paged categories, zero/two packages, 20→21 evidence, package evidence kept out of the family stream, 404, revision switch → 409 `stale_cursor` and 409 `stale_revision`, missing Registry → 503 without fallback |
| Regression | `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py'` | **158 tests OK** (32 skipped: Windows-only ABI/NTFS proofs, as on baseline) |

**NOT PROVEN:** a live, real Registry inventory; browser runtime (no page loads the module); production UI; Windows/browser `fetch` and `AbortController` behaviour; accessibility; visual acceptance.

## Known limitations

1. The category taxonomy is empty by default, so every category uses the fallback. Reviewed labels and icons are a separate product decision.
2. There is no global family total, no global status filters, no package-scoped evidence, no Registry Source Preview and no expansion beyond 30 packages/claims, as decided by Friday.
3. Catalog has no `expected_revision`, so mixed catalog pages are detected by comparing revisions after the response, not prevented by the server.
4. Extra unknown payload fields are tolerated (ignored), not rejected.
5. Serving the module to a browser needs a separate change to the C.2 static file allow-list.
