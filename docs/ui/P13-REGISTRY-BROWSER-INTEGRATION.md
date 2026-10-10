# P13 — Registry Browser Integration v0.1

**Status:** IMPLEMENTED / SOURCE REVIEWED / BROWSER TESTED (Chromium, synthetic Registry v1) / LIVE REGISTRY NOT PROVEN / VISUAL ACCEPTANCE NOT PROVEN / PRODUCTION ROLLOUT HOLD

**Branch:** `codex/p13-registry-browser` from `codex/p12-registry-ui-adapter@6e78c57253aa712cb1d8f664c9aba6e8e14dea8b`

**Friday decisions applied:** D1 Registry mode `/` and `/index.html` → `registry.html`; D2 static block only in C.2; D3 reuse `tokens.css`; D4 Playwright → SKIP when missing; D5 English copy; D6 P12 contracts unchanged + conditions ledger; D7 P10 Registry-mode defects recorded below.

## What changed

| File | Change |
| --- | --- |
| `toolvault/backend/read_api.py` | Static serving only: exact `FIXTURE_STATIC` (identical P10 routes) and `REGISTRY_STATIC` allow-lists, MIME by suffix. API routes, CSP, headers, HEAD and error handling unchanged. |
| `toolvault/ui/registry.html` | Registry browser page: one module script, labelled controls, status bar, Catalog and Inspector panes, no tabs. |
| `toolvault/ui/registry-app.js` | Renders P12 controller snapshots; same-origin GET-only transport to `/api/v1/`; `textContent`-only DOM. |
| `toolvault/ui/registry.css` | Layout only; colors and type come from `tokens.css`. |
| `tests/test_toolvault_registry_ui_static.py` | HTTP allow-list, fixture compatibility, headers, HEAD, page safety (stdlib). |
| `tests/test_toolvault_registry_browser.py` | Chromium via Playwright against the real C.2 server; SKIP when unavailable. |

Unchanged: P10 (`app.js`, `index.html`, `tokens.css`), P12 adapter modules and tests, C.1, Registry schema, existing tests.

## Static allow-lists

- **Fixture mode:** `/`, `/index.html` → P10 `index.html`; `/app.js`; `/tokens.css`. Byte-for-byte as before. All Registry assets → 404.
- **Registry mode:** `/`, `/index.html`, `/registry.html` → `registry.html`; `/registry-app.js`; `/registry.css`; `/tokens.css`; `/browser/adapters/registry/{index,view-models,request-controller}.js`. `/app.js` → 404.
- Exact match only. `package.json`, directories, traversal (`..`, `%2e%2e`), case variants and unknown files → 404. Query parameters on static files → 400. Mutation methods → 405. Python 3.12+ `http.server` collapses a leading `//` to `/`, so `//registry.html` is the same allow-listed file. This is stdlib behaviour, identical on baseline.

## Registry browser behaviour

- **Status bar** shows the revision; a stale state ("The Registry changed…") and an unavailable Registry each have their own message. The **Reload from current Registry** button appears only then and restarts catalog, categories and the selection explicitly.
- **Catalog:** server-side search (150 ms debounce), category and sort. "Load next page of families (adds to this list)". Separate texts for loading / empty Registry / no match / errors with HTTP status and code. No global total.
- **Catalog rows:** separate `Inventory:` and `Verification:` chips with word + exact enum. "Registered package versions: N". "Family evidence grades". No installed state.
- **Categories:** all pages loaded; labels come from the (empty) taxonomy, so every option is shown as the Registry id marked "unreviewed label". Counts are per category and are not summed.
- **Inspector:** family id, categories, separate Inventory/Verification fields, family provenance, revision. Zero packages → "No package versions are registered for this family. This does not mean the tool is missing or not installed." Claims show scope, class, evidence link and provenance. Sources, source preview, compatibility, installed state and family license are listed as "Unavailable in Registry mode".
- **Evidence:** "Family-scoped evidence", "Load more evidence (20 of 21 shown)". Focus moves to the first new record. Package-scoped evidence is not shown.
- **Discarded data is never restored automatically.** Stale or failed responses clear lists and records; only an explicit user action reloads them.
- **Keyboard and mobile:** listbox navigation (arrows, Home, End, Enter, Space), visible focus, `aria-busy`, `aria-live`. Below 900 px the page is a single column (Inspector under Catalog), with no horizontal scroll; selecting a family moves focus to the Inspector.
- **No** install, run, scan or Maya action; no fixture data; no dynamic import, `innerHTML` or `eval`.

## P12 conditions ledger (gate before implementation)

The exact text of Friday's "P12 accepted with conditions" was not available. The ledger below is derived from the P12 report; closure of Friday's own conditions is **not** claimed.

| # | Condition | Status | Evidence |
| --- | --- | --- | --- |
| V1 | No status derived from package count or grades | VERIFIED | P12 unit tests + mutation; P13 B02 |
| V2 | Stale responses ignored | VERIFIED | P12 tests + mutation; probe: late `loadMore` after stale restores nothing; P13 B14 (real abort) |
| V3 | 409/stale invalidates Inspector and evidence; explicit restart only | VERIFIED | P12 tests; P13 B09, B10 |
| V4 | Catalog lacks `expected_revision`; mixing detected client-side | VERIFIED | P12 tests; P13 B09 (real 409 `stale_cursor`) |
| V5 | No fixture fallback; allow-listed parameters | VERIFIED | P12 tests; P13 B11, request allow-list asserted in every browser test |
| R1 | P12 local integration 12/12 | REPORTED | one-off run, not committed |
| U1 | Browser runtime | **closed by P13 tests** (synthetic Registry) | B01–B17 |
| U2 | Live Registry with a real collection | NOT PROVEN | — |
| U3 | Reviewed category taxonomy | OPEN | fallback labels shown as "unreviewed" |
| U4 | Friday's exact P12 condition text | UNKNOWN | — |

## Verification (2026-10-10)

| Suite | Command | PASS | FAIL | SKIP |
| --- | --- | --- | --- | --- |
| P12 JS regression | `node --test 'tests/js/**/*.test.mjs'` | 46 | 0 | 0 |
| Static serving + page safety | `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_toolvault_registry_ui_static` | 13 | 0 | 0 |
| Chromium browser (Playwright 1.56, Chromium 141) | `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_toolvault_registry_browser` | 17 | 0 | 0 |
| Full Python suite | `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py'` | 156 | 0 | 32 (Windows-only ABI/NTFS, as on baseline) |
| Without Playwright (simulated) | browser module loaded with `playwright` blocked | 0 | 0 | 17 |

Browser matrix (real C.2, genuine synthetic Registry v1 files; B13 uses intercepted responses):

| Test | Proves |
| --- | --- |
| B01 | All 7 static assets 200, no console errors, revision shown |
| B02 | Exact Inventory/Verification for all four values each; grades never promote status; no "Installed" |
| B03 | Loading text + `aria-busy`; panes keep reserved height |
| B04 | Empty Registry vs no-match are different texts |
| B05 | 30 → 35 pagination; sort change resets pagination, no stale cursor |
| B06 | Paged categories, unreviewed labels, no summed total, server-side category filter |
| B07 | Zero packages ≠ not installed; 5 unavailable fields; packages; VERIFIED claim with RUNTIME_RESULT |
| B08 | Evidence 20 → 21, family scope only (3 package records excluded), focus moved |
| B09 | Revision switch during pagination → real 409 `stale_cursor`, everything discarded, no auto-restore, explicit reload |
| B10 | Detail against an old revision → real 409 `stale_revision`; reload recovers |
| B11 | Missing Registry → real 503, no data, no fallback; Retry recovers catalog, categories and status bar |
| B12 | Real 413 `detail_too_large` (31 packages), bounded message |
| B13 | **Intercepted** 404 / 400 / 414 rendering only |
| B14 | Slow older search never overwrites the newer result (request aborted) |
| B15 | Keyboard navigation, visible focus, selection state |
| B16 | 390 px: single column, no horizontal scroll, no tabs, focus to Inspector |
| B17 | Fixture mode: P10 renders in the browser; `registry.html` 404 |

Defect found and fixed during testing: after a 503 recovery, the catalog Retry reloaded only the catalog, while categories and the status bar stayed "unavailable". Retry now also reloads categories that are not ready; B11 asserts this and fails on the previous code.

Stability checks after publication of the first P13 commit (fresh clone from GitHub):

- **P13 test flake, fixed:** string predicates in `page.wait_for_function` are evaluated via `eval`, which the page CSP (`script-src 'self'`) occasionally refused after a second navigation. All waits now use Playwright `expect()` (utility world, no `eval`); the CSP is not bypassed. Soak: 32 consecutive runs of the browser module, all OK.
- **Pre-existing C.2 test flake, not fixed (outside the write-set):** `test_toolvault_read_api.RegistryHTTPTests.test_all_routes_zero_package_and_private_data` asserts `store.open_pins == 0` right after reading a response, while the server thread releases the pin after writing it. Measured on baseline `6e78c57` with the same test file: 2 failures in 92 runs of `RegistryHTTPTests`. Seen once in 16 full-suite runs on P13. Fixing it needs a separate decision to change an existing C.2 test.

Screenshots were taken from the synthetic test environment and kept outside the repository. **Visual acceptance: NOT PROVEN.**

## Known issues and limitations

1. **P10 in Registry mode (D7, not fixed).** Before P13, Registry mode served P10 at `/`. P10 showed "fixture/synthetic" labels, did not display Inventory/Verification, inferred "Verification unknown" from missing evidence, showed "Installed: unknown", merged empty and unknown into "Unknown", and read a single 100-row page without revision handling. P13 removes P10 from Registry mode (D1); P10 itself is unchanged.
2. No reviewed category taxonomy; all categories use the fallback label.
3. Tokens and palette are P10's (D3); status chips are text only, not color-coded, pending visual acceptance.
4. 404 for a selected family and 400/414 rendering are proven only with intercepted responses.
5. Live Registry, real collection data, other browsers (Firefox, Safari, Windows Edge), screen-reader behaviour and performance with large catalogs are NOT PROVEN.

## Remaining HOLD

Production rollout · merge to `main` · C.3 production UI decisions · UI2-B.1 visual acceptance (BLOCKED) · UI library implementation · global totals and status filters · package-scoped evidence · Registry Source Preview · live intake · Maya runtime.
