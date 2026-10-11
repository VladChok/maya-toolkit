# V1-I1.1 — Graphite Library Implementation Report

**Status:** IMPLEMENTED / BROWSER TESTED (Chromium 141, synthetic Registry v1) / READY FOR FRIDAY REVIEW / NOT MERGED / NOT PRODUCTION READY
**Branch:** `codex/toolvault-v1-i1-1-library` from M1 `b6487a1aa6076415e1a3eacdc4060f5ccd9499d2`
**Inputs:**
- Approved design: [V1-D2 prototype @ d437ea7](https://github.com/VladChok/maya-toolkit/tree/d437ea71ff50130defd9de23f0d6cdfe21f19850/handoffs/v1-d2-visual-prototype)
- UX corrections: [V1-D2-E2-UX-CORRECTIONS @ 51a9009](https://github.com/VladChok/maya-toolkit/blob/51a900952c103c71a44d70cb2ac7656fd8e533e3/docs/ui/V1-D2-E2-UX-CORRECTIONS.md)

**Evidence:** [`handoffs/v1-i1-1-library-evidence/`](../../handoffs/v1-i1-1-library-evidence/README.md)

## Diff (product write-set only)

| File | Change |
| --- | --- |
| `toolvault/ui/registry.html` | Library navigation (Home / Categories / All Tools), Library Home, Category Browser, catalog toolbar (Search, Category, Sort, Layout Grid/Compact, Density), skip link. Every M1 id and role is kept. The Inspector pane is hidden until a family is selected. |
| `toolvault/ui/registry.css` | Graphite palette as local overrides of the `--tv-*` properties (this page only); tiles, Graphite cards, Grid / Compact list, Comfortable / Dense, the selected marker and the D2 focus-transfer cue. All M1 rules (containment, states, sticky Back, badge) are kept. |
| `toolvault/ui/registry-app.js` | Views (`#home`, `#categories`, `#catalog` fragment; no query parameters, no new paths), category tiles from P12 `CategoryTile`, Graphite card rendering from P12 `FamilyCard`, local Layout and Density, D1 and D2. M1 Back, recovery, 503 and evidence logic are unchanged. |

Tests changed or added:

- `tests/test_toolvault_registry_browser.py`: helper opens `/#catalog`; B16 measures the layout after selection.
- `tests/test_toolvault_registry_browser_m1.py`: helper opens `/#catalog`; M02/M03 place the origin card fully visible because cards are taller; M04/M06 select before measuring; M07 checks "no inset marker" instead of "no shadow".
- New: `tests/test_toolvault_registry_library_v1.py` (L01–L16).

Unchanged: P12 adapters and controller, C.1/C.2 `read_api.py`, Registry core and schema, P10, `tokens.css`, the static allow-list, Floot, the D2 prototype and `main`. No new endpoints, routes, request parameters or module paths.

## Behaviour

- **Library Home** is the default view. It shows up to 8 category tiles, then "Browse all categories" and "All Tools". Each tile shows the Registry category id, the note "Registry id · no reviewed label yet" and its own family count. Counts are never summed and no global total is shown. The prototype's Modeling / Animation / Rigging / Workflow categories are not used.
- **Category Browser** lists every category from P12 (all pages). A tile opens the catalog with the existing server-side `category` filter.
- **Tool Catalog** uses Graphite cards with every M1 field: name, category ids, summary (or "No summary recorded."), Inventory and Verification chips with exact codes, registered package versions (not installation) and family evidence grades. Layout and Density are local and send no request. Selection, focus and the Inspector are kept when they change.
- **Inspector** is the M1 Inspector, unchanged (V1-I1.2 not started). At widths above 900 px it appears beside the catalog once a family is selected.
- **D1:**
  - When the Inspector column appears and the grid reflows, the selected card is found by family id and revealed with the smallest document scroll that shows it fully inside [8 px, viewport − 8 px]. A card taller than that range is aligned at its leading edge.
  - The scroll owner is the document, because M1 has no independent pane scroll.
  - Focus stays on the card (M1, wide).
  - Layout/Density changes and resizes reveal the selection only if it was on screen before. After the user scrolls away, nothing jumps.
  - The Back origin is captured before the reflow, as in M1.
- **D2:**
  - Explicit Load next (pointer, Enter or Space) keeps the button present and `aria-disabled` while loading.
  - Afterwards focus moves to the first newly appended family id, without selecting it, with a minimal reveal and the announcement "N additional tools loaded." After pointer activation, a dashed focus cue is shown because `:focus-visible` does not apply.
  - An empty page with a continuation keeps focus on Load next ("No additional tools on this page."). An empty final page focuses the end status.
  - 409, 503 or a failed request go through M1 recovery focus, never to an old card.
  - Focus the user moved elsewhere is not taken back.

## Tests

| Suite | PASS | FAIL | BLOCKED | NOT RUN / SKIP |
| --- | --- | --- | --- | --- |
| P12 JS `node --test 'tests/js/**/*.test.mjs'` | 46 | 0 | 0 | 0 |
| Static + page safety | 13 | 0 | 0 | 0 |
| P13 browser B01–B17 | 17 | 0 | 0 | 0 |
| M1 browser M01–M14 | 14 | 0 | 0 | 0 |
| V1-I1.1 browser L01–L16 | 16 | 0 | 0 | 0 |
| Full Python suite (218 run) | 186 | 0 | 0 | 32 SKIP (Windows-only, as on baseline) |
| Soak: B + M1 + L modules 5× | 235 / 235 | 0 | 0 | 0 |
| Evidence capture (`evidence-matrix.json`) | 38 | 6 | 2 | 3 |

L-tests cover:

- Home is the default and uses real category ids, with no demo taxonomy and no global total.
- Home shows at most 8 tiles; the Category Browser shows all 20.
- A tile filters the catalog; All Tools clears the filter.
- Tiles respond to Tab, Enter and Space.
- Layout and Density send no request and keep the selection.
- D1 at 1500, 1180 and 901 in both densities.
- D1 reveals on a layout change, but not after scrolling away.
- D1 reveals on resize.
- D2 by pointer, Enter and Space at 1500, 1180, 901, 900, 899 and 390.
- D2 in Compact and Dense.
- Tab order after the D2 transfer, and Enter selects the focused card.
- D2 does not steal focus.
- D2 with a stale 409 uses recovery focus.
- D2 with an empty page and an empty final page (intercepted responses).
- Shared 503, empty Registry and UNKNOWN.
- No clipping in every view at all six widths.

### The 6 evidence FAILs: D1.1 Inspector heading visibility

E2 D1.1 also expects the Inspector heading and Back to be visible after a card is selected. The card itself passes everywhere (`D1-*`). However, when the selected card is deep in the list, the Inspector heading sits 4,078–9,764 px above the viewport (`D1H-*`). Catalog and Inspector share the document scroll in the M1 layout. Showing both requires independent pane scrolling (V1-I1.3 / R2.1), which this slice must not implement.

### Bounded performance check (headless Chromium, loopback, one run; not a production claim)

| Families (all pages loaded) | First page | Load next (median / last) | Layout toggle | Select last card | DOM nodes | JS heap |
| --- | --- | --- | --- | --- | --- | --- |
| 300 | 187 ms | 134 / 124 ms | 95 ms | 114 ms | 3,011 | 10 MB |
| 1000 | 272 ms | 280 / 486 ms | 183 ms | 261 ms | 9,311 | 10 MB |
| 3000 | 546 ms | 684 / 1,511 ms | 522 ms | 827 ms | 27,311 | 21 MB |

Each Load next rebuilds the whole loaded list, so the cost grows with the number of loaded cards. At 3,000 loaded families a single append takes about 1.5 s. This is a known limitation, not fixed in this slice; a keyed/incremental list update or virtualisation would be future work.

## Preservation gates

| Gate | Evidence |
| --- | --- |
| M1 Back, scroll restoration, focus lifecycle | M01–M14 pass (with documented test adaptations), J-390 journey |
| Inventory ≠ Verification ≠ evidence grade; UNKNOWN stays UNKNOWN | B02, L15, ST-UNKNOWN; chips keep exact codes |
| Registered versions ≠ installed | No "Installed" text anywhere (L15, L16) |
| Revision/cursor and 409 invalidation | B09, B10, M10, L13, ST-409 |
| Single 503 recovery | B11, M08, L15, ST-503-empty |
| Family evidence continuation and New evidence | B08, M13 |
| Read-only; no install, run or scan | Request allow-list asserted in every browser test |

## Remaining limitations

- Inspector heading not visible beside a deep card (D1H, needs V1-I1.3).
- Load next cost grows with loaded size.
- Graphite is dark only (as the prototype); light palette and token approval are Friday's decision.
- Escape-to-close from the prototype is not implemented (the M1 Inspector is unchanged).
- The prototype's design-only Review-state selector is not carried over.
- Real swipe and screen reader are BLOCKED; Firefox, Safari, Edge and a live Registry are NOT RUN.
- Visual acceptance belongs to the UI Architect.
