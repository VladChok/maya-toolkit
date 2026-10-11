# P13 — UI M1 Fix Pass

**Status:** IMPLEMENTED / BROWSER TESTED (Chromium 141, synthetic Registry v1) / READY FOR FRIDAY REVIEW / NOT MERGED
**Branch:** `codex/p13-ui-m1-fix-pass` from `codex/p13-registry-browser@d647a5b5557f291086f5d7dfd941bec0f440fe43`
**Specification:** [P13-UI2-B-UX-REMEDIATION-SPECIFICATION.md @ 6fd4fea](https://github.com/VladChok/maya-toolkit/blob/6fd4fea8b98cec8214cc573d3608f4d71f95b3d8/docs/ui/P13-UI2-B-UX-REMEDIATION-SPECIFICATION.md), stage M1 only: R0.1, R0.2, R1.1–R1.5, R2.2, R2.3.
**Evidence:** [`handoffs/p13-ui-m1-fix-pass/`](../../handoffs/p13-ui-m1-fix-pass/README.md) (report, matrix, capture script, screenshots, recordings).

## Changed files

| File | Change |
| --- | --- |
| `toolvault/ui/registry.html` | Inspector heading row with a native Back button; focusable result/recovery targets (`#catalog-state`, `#registry-status`, `#catalog-title`); one visually hidden announcer (`#announcer`). |
| `toolvault/ui/registry.css` | Scoped M1 overrides: text containment, row states, sticky Inspector heading at ≤900 px, new-evidence boundary, responsive badge. `tokens.css` unchanged. |
| `toolvault/ui/registry-app.js` | View-only return record, Back, recovery focus lifecycle, shared-503 messaging, evidence boundary and announcements. Uses existing P12 controller methods only. |
| `tests/test_toolvault_registry_browser.py` | B11 updated to the R1.5 contract (one 503 explanation, primary action "Retry Registry"). Other B tests unchanged. |
| `tests/test_toolvault_registry_browser_m1.py` | New: M01–M14 Chromium acceptance tests and the shared long synthetic dataset. |

Unchanged: P12 adapter modules and JS tests, C.1, C.2 `read_api.py`, Registry schema, P10 (`index.html`, `app.js`, `tokens.css`), Floot. No new routes, request parameters or static files.

## What M1 does

| Req | Behaviour |
| --- | --- |
| R0.1 | Row grid uses a zero-minimum track; every text child can shrink and wraps with `overflow-wrap: anywhere`. Status chips wrap inside the row. No ellipsis, clamp or hidden overflow. |
| R0.2 | Same containment for Inspector headings, metadata, packages, claims, evidence and unavailable fields. Metadata stacks at ≤900 px. Actions wrap. |
| R1.1 | At ≤900 px, selecting a family places the Inspector at the 16 px inset, then focuses its heading without a second scroll. The heading area is sticky inside the Inspector pane and contains **Back to selected family** (or **Back to Catalog** when no valid origin exists). Loading/error copy names the family when it is in the current list. |
| R1.2 | Catalog-origin activation records family id, query/category/sort signature, revision, row viewport offset and width. These are ids and numbers only, never DOM nodes or Registry data. Back is a view action with no request, page append, selection change or detail refetch. Same context: offset restored (measured 0 px difference). Changed filter, revision or width: row re-anchored at the inset. Row no longer listed: focus on Catalog results plus the announcement "The previous family is not in the current list." |
| R1.3 | Hover is a light surface tint only. Selected has its own surface plus a 6 px inset leading marker (no geometry change), kept while another row is hovered. The 3 px keyboard outline is unchanged and independent. Arrow keys move focus only; Enter/Space select. |
| R1.4 | Retry/Reload run through one recovery lifecycle: duplicate activation is ignored (`aria-disabled`), the action stays present while busy, and focus moves only if the user has not moved it. Destinations follow the spec table: Catalog results, the selected row (Catalog origin), the Inspector heading (Inspector origin), the detail error heading after a 404, the empty-state text, or the persistent Retry action if recovery fails again. Focus removed by a render moves to the region's stable heading, never `body`. |
| R1.5 | When Catalog and Categories share the same unavailable error, the status bar shows one explanation ("Registry unavailable — HTTP 503 · catalog_unavailable") and one primary action, **Retry Registry**. Categories say "Categories unavailable."; the Catalog says "No Registry data shown." Partial failures keep their local messages and actions. Reload restarts Catalog and Categories together, so no partial-failure flash occurs. |
| R2.2 | Load more evidence marks the first new record with a persistent **New evidence** label and top border (pointer and keyboard), moves focus to it, reveals it below the inset (and the sticky heading at ≤900 px), and announces "N new evidence record(s) loaded; X of Y shown." A failed, stale or switched continuation never marks or focuses anything later. |
| R2.3 | At ≤900 px the badge is a bounded rectangle (radius `--tv-radius-sm`); at ≤640 px it sits on its own row under the title. Text and size are unchanged. |

Registry protections are unchanged: Inventory ≠ Verification; grades never set status; package count ≠ installed; UNKNOWN stays UNKNOWN; revision/cursor handling and stale invalidation are P12's; no fixture fallback; read-only, no Maya/install/run requests.

## Verification (2026-10-10)

| Suite | PASS | FAIL | BLOCKED | NOT RUN / SKIP |
| --- | --- | --- | --- | --- |
| P12 JS regression `node --test 'tests/js/**/*.test.mjs'` | 46 | 0 | 0 | 0 |
| Static + page safety `tests.test_toolvault_registry_ui_static` | 13 | 0 | 0 | 0 |
| Browser B01–B17 `tests.test_toolvault_registry_browser` | 17 | 0 | 0 | 0 |
| Browser M01–M14 `tests.test_toolvault_registry_browser_m1` | 14 | 0 | 0 | 0 |
| Full Python suite `unittest discover -s tests` | 170 | 0 | 0 | 32 SKIP (Windows-only, as on baseline) |
| UI2-A replay (53 original checks) | 50 | 3 | 0 | 0 |
| M1 acceptance capture | 47 | 0 | 2 | 2 |

Soak results are in the [handoff report](../../handoffs/p13-ui-m1-fix-pass/m1-report.md).

The three UI2-A replay FAILs are expected under the specification:

- **C3-mouse.** The UI2-A criterion asks for `:focus-visible` after a pointer click. R2.2 states that a pointer-origin cue "need not pretend to be keyboard focus" and requires a visible boundary instead, which passes (R2.2 checks, screenshots).
- **E5 at 1500 and 1180.** The wide Inspector is still much taller than the Catalog. This is R2.1 (viewport-bound pane scrolling), deferred to V1 by the specification and not implemented in M1.

## Open points for Friday

1. **Partly visible origin row.** If the user taps a row that is cut by the viewport edge, Back shows it fully (R1.1 "fully visible if it fits") instead of restoring the exact offset (R1.2 ±4 px). For fully visible origins the offset is restored exactly. Observation `R1.2-partial-origin` records this.
2. **Results heading.** The focusable `#catalog-state` (the existing results/empty/no-match text, a `role=status` paragraph) acts as the "Catalog results heading". The next Tab enters the roving list.
3. **Status bar `#registry-status`** is the stable recovery heading for shared failures.
4. **Contrast** was measured in light and dark (marker vs surface 7.7/8.9; focus outline vs selected 4.95/7.49; text ≥ 9.8). This is input for token review, not palette approval. Hover vs selected background differ only slightly (1.16/1.24); the marker is the distinguishing cue.

## NOT PROVEN / HOLD

Real swipe and momentum (BLOCKED), screen-reader output (BLOCKED; live regions checked in DOM/ARIA snapshot only), Firefox/Safari/Edge (NOT RUN), real browser zoom (NOT RUN; equivalent viewports measured), live Registry. Still on HOLD: R2.1, card grid, taxonomy, V1 redesign, `main`, production Registry UI, live intake, Maya runtime.
