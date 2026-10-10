# P13 M1 Fix Pass — Browser Test Report

**Code under test:** `codex/p13-ui-m1-fix-pass` (P13 `d647a5b` + M1 changes; product file hashes in [README](README.md))
**Captured:** 2026-10-10 15:35 UTC, Chromium 141.0.7390.37 headless, Playwright 1.56.0, synthetic Registry v1 only.
**Statuses:** PASS / FAIL / BLOCKED / NOT RUN, as required. Nothing BLOCKED or NOT RUN is counted as PASS.

## Summary

| Part | PASS | FAIL | BLOCKED | NOT RUN |
| --- | --- | --- | --- | --- |
| UI2-A replay, 53 checks (baseline was 34 / 19 / 0) | 50 | 3 | 0 | 0 |
| M1 acceptance, 51 checks | 47 | 0 | 2 | 2 |
| Browser unit tests B01–B17 + M01–M14 (soak 10×) | 310 / 310 | 0 | 0 | 0 |

**UI2-A before → after:** 16 checks changed FAIL → PASS: A2/A4 at 390 and 900, B1, D1/D3/D5 for mouse and keyboard, E2/E4 at 1180 and 390, E1 at 390. No check went PASS → FAIL. The remaining three FAILs:

| ID | Why it still fails | Spec position |
| --- | --- | --- |
| C3-mouse | The criterion asks for `:focus-visible` after a pointer click. Focus does move to record 21, but Chromium does not show the keyboard ring for pointer input. | R2.2: a pointer cue "need not pretend to be keyboard focus". The required visible boundary passes (`R2.2-*`, `C-mouse-2-after-load-more.png`). |
| E5-1500x900, E5-1180x820 | Inspector 2599 / 3623 px taller than the Catalog (baseline 2639 / 3838). | R2.1, wide pane scrolling, is deferred to V1 and not part of M1. |

## M1 gate (spec §7) against the results

| Gate item | Result | Where |
| --- | --- | --- |
| Zero clipping at 1500 / 1180 / 900 / 390 and 899 / 900 / 901 | PASS: 0 paneClipped, 0 row overflow, 0 offscreen-x, no pane horizontal scroll; all 60 rows; Inspector scanned top → bottom | R0.1-*, R0.2-*, E1–E4 |
| One-action mobile return with ±4 px anchor | PASS: 0 wheel steps, 0 requests during Back; anchor difference 0.0 px at 390 and 900 | R1.1-back-*, R1.2-anchor-*, A2/A4 |
| Hover / selected / focus distinction | PASS in light and dark: hover has no marker; selected keeps a 6 px inset marker in every combination; 3 px outline; one `aria-selected` | R1.3-states-*, B1–B7 |
| Deterministic recovery focus | PASS: 503 → Catalog results; 409 → selected row (Catalog origin) or Inspector heading (Inspector origin); 404 → detail error heading; empty → empty state; repeated failure → Retry Registry; user focus kept | D3/D5, R1.4-*, M08–M12 |
| One shared 503 detail | PASS: 1 detail, 1 primary action, 1 live region | D1, R1.5-single |
| Mouse evidence boundary, keyboard ring kept | PASS: "New evidence" label on the first new record; keyboard ring kept (C3-keyboard) | R2.2-*, C1–C3 |
| Badge wrap | PASS at 4 widths and 3 equivalent 200 % viewports | R2.3-* |
| Registry protections, no fixture / Maya / install / run requests | PASS: request allow-list asserted in every browser test; 0 fixture requests | B tests, M tests, D2/D4 |

## Measurements worth reading

- **Return (R1.1/R1.2):** after selecting family-020, the Inspector pane top is at 16 px at both 390 and 900, focus is on the heading, and Back is visible. After scrolling 1800 px into the Inspector, Back is still at the top (sticky). One activation restores the row from 177.1 → 177.1 px (390) and 238.4 → 238.4 px (900).
- **Return variants:** after evidence pagination ±0; when the row is gone, focus goes to `#catalog-state` with the announcement; after a filter change, a new revision or a resize, the row is re-anchored at 16 px; a row taller than the viewport (390×240, family-014) is aligned at 16 px.
- **Contrast (R1.3, input to token review):** light marker vs surface 7.74, focus outline vs selected 4.95, text on selected 12.48. Dark: 8.94, 7.49, 9.78. Hover vs selected background is only 1.16 (light) / 1.24 (dark); the marker is the cue that separates them.
- **Badge (R2.3):** 408×38 at 1500 and 1180 (unchanged pill), 352×59 rectangle at 900, own row 358×59 at 390. Font stays 13.6 px.

## Open points for Friday

1. **Partly visible origin row.** R1.1 ("fully visible if it fits") and R1.2 (±4 px) conflict only when the user taps a row cut by the viewport edge. M1 shows the row fully: origin 732→949 px, returned 627→844 px. Observation `R1.2-partial-origin`. In the first capture run this case was scored against ±4 and FAILed; the rule was then made explicit and the variant split.
2. **Focus targets.** `#catalog-state` (the results/empty text) is the "Catalog results heading", and `#registry-status` is the shared recovery heading. Both are programmatically focusable and show the 3 px ring for keyboard users.
3. **Fixes found by this capture before the final run:** the Inspector landed at 24 px instead of 16 px (minimum height too short, fixed); "New evidence" ran into the grade text (layout fixed); a discarded evidence continuation could later move focus (cleared on discard, test M10).

## Regression

| Suite | Result |
| --- | --- |
| P12 JS `node --test 'tests/js/**/*.test.mjs'` | 46 PASS |
| `tests.test_toolvault_registry_ui_static` | 13 PASS |
| `tests.test_toolvault_registry_browser` (B11 updated to R1.5) | 17 PASS |
| `tests.test_toolvault_registry_browser_m1` | 14 PASS |
| Full suite `unittest discover -s tests` | 202 run: 170 PASS, 32 SKIP (Windows-only, as on baseline) |
| Soak: both browser modules 10× | 10 / 10 OK (310 test runs, 0 failures) |

The pre-existing C.2 `open_pins` flake did not occur in these runs. It is not fixed and is outside this write-set.

## Limits

- **BLOCKED:** real touch swipe and momentum (headless; tap emulated, scrolling by wheel); screen-reader output (live regions checked in the DOM and ARIA snapshot only).
- **NOT RUN:** Firefox, Safari, Windows Edge; real browser zoom (equivalent CSS viewports only).
- Intercepted responses are used only for the 404 after reload and the failed evidence continuation (503). All 409s and the shared 503 are real.
- Synthetic data only; live Registry NOT PROVEN.

## UI2-A replay — all observations

| ID | Check | Viewport | Input | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| A1-390x844 | Inspector visible immediately after selecting a family | 390x844 | touch (tap, has_touch/is_mobile) | **PASS** | [A-390x844-1-before-select.png](screenshots/A-390x844-1-before-select.png), [A-390x844-2-after-select.png](screenshots/A-390x844-2-after-select.png) |
| A2-390x844 | Return from Inspector to the selected catalog row | 390x844 | touch (tap, has_touch/is_mobile) | **PASS** | [A-390x844-3-after-return.png](screenshots/A-390x844-3-after-return.png) |
| A3-390x844 | Selection preserved after returning | 390x844 | touch (tap, has_touch/is_mobile) | **PASS** | [A-390x844-3-after-return.png](screenshots/A-390x844-3-after-return.png) |
| A4-390x844 | Catalog scroll position restored on return | 390x844 | touch (tap, has_touch/is_mobile) | **PASS** | [A-390x844-1-before-select.png](screenshots/A-390x844-1-before-select.png), [A-390x844-3-after-return.png](screenshots/A-390x844-3-after-return.png) |
| A5-390x844 | Keyboard return path from the Inspector heading (Shift+Tab) | 390x844 | keyboard | **PASS** | — |
| A1-900x900 | Inspector visible immediately after selecting a family | 900x900 | mouse | **PASS** | [A-900x900-1-before-select.png](screenshots/A-900x900-1-before-select.png), [A-900x900-2-after-select.png](screenshots/A-900x900-2-after-select.png) |
| A2-900x900 | Return from Inspector to the selected catalog row | 900x900 | mouse | **PASS** | [A-900x900-3-after-return.png](screenshots/A-900x900-3-after-return.png) |
| A3-900x900 | Selection preserved after returning | 900x900 | mouse | **PASS** | [A-900x900-3-after-return.png](screenshots/A-900x900-3-after-return.png) |
| A4-900x900 | Catalog scroll position restored on return | 900x900 | mouse | **PASS** | [A-900x900-1-before-select.png](screenshots/A-900x900-1-before-select.png), [A-900x900-3-after-return.png](screenshots/A-900x900-3-after-return.png) |
| A5-900x900 | Keyboard return path from the Inspector heading (Shift+Tab) | 900x900 | keyboard | **PASS** | — |
| B1 | Hover on an unselected row is distinguishable from the selected row | 1500x900 | mouse | **PASS** | [B-1-hover-unselected-no-selection.png](screenshots/B-1-hover-unselected-no-selection.png), [B-2-selected-pointer-away.png](screenshots/B-2-selected-pointer-away.png) |
| B2 | Persistent selection remains when the pointer leaves | 1500x900 | mouse | **PASS** | [B-2-selected-pointer-away.png](screenshots/B-2-selected-pointer-away.png) |
| B3 | Tab order from Search reaches the catalog list | 1500x900 | keyboard | **PASS** | [B-4-keyboard-tab-into-list.png](screenshots/B-4-keyboard-tab-into-list.png) |
| B4 | Keyboard focus on a row has a visible indicator | 1500x900 | keyboard | **PASS** | [B-4-keyboard-tab-into-list.png](screenshots/B-4-keyboard-tab-into-list.png) |
| B5 | Shift+Tab reverses the order | 1500x900 | keyboard | **PASS** | — |
| B6 | Arrow keys move focus; Enter and Space select | 1500x900 | keyboard | **PASS** | [B-5-keyboard-focus-on-selected-row.png](screenshots/B-5-keyboard-focus-on-selected-row.png) |
| B7 | Focused + selected row shows both states | 1500x900 | keyboard | **PASS** | [B-5-keyboard-focus-on-selected-row.png](screenshots/B-5-keyboard-focus-on-selected-row.png) |
| C1-mouse | Focus moves to evidence record 21 after Load more | 1500x900 | mouse | **PASS** | [C-mouse-1-before-load-more.png](screenshots/C-mouse-1-before-load-more.png), [C-mouse-2-after-load-more.png](screenshots/C-mouse-2-after-load-more.png) |
| C2-mouse | Record 21 is visible in the viewport | 1500x900 | mouse | **PASS** | [C-mouse-2-after-load-more.png](screenshots/C-mouse-2-after-load-more.png) |
| C3-mouse | Visible focus indicator on record 21 | 1500x900 | mouse | **FAIL** | [C-mouse-2-after-load-more.png](screenshots/C-mouse-2-after-load-more.png) |
| C1-keyboard | Focus moves to evidence record 21 after Load more | 1500x900 | keyboard | **PASS** | [C-keyboard-1-before-load-more.png](screenshots/C-keyboard-1-before-load-more.png), [C-keyboard-2-after-load-more.png](screenshots/C-keyboard-2-after-load-more.png) |
| C2-keyboard | Record 21 is visible in the viewport | 1500x900 | keyboard | **PASS** | [C-keyboard-2-after-load-more.png](screenshots/C-keyboard-2-after-load-more.png) |
| C3-keyboard | Visible focus indicator on record 21 | 1500x900 | keyboard | **PASS** | [C-keyboard-2-after-load-more.png](screenshots/C-keyboard-2-after-load-more.png) |
| D1-mouse | HTTP 503 explained once | 1500x900 | mouse | **PASS** | [D-503-mouse-1-unavailable.png](screenshots/D-503-mouse-1-unavailable.png) |
| D2-mouse | Retry restores catalog, categories and status bar without fixture data | 1500x900 | mouse | **PASS** | [D-503-mouse-2-after-retry.png](screenshots/D-503-mouse-2-after-retry.png) |
| D3-mouse | Focus after Retry | 1500x900 | mouse | **PASS** | [D-503-mouse-2-after-retry.png](screenshots/D-503-mouse-2-after-retry.png) |
| D1-keyboard | HTTP 503 explained once | 1500x900 | keyboard | **PASS** | [D-503-keyboard-1-unavailable.png](screenshots/D-503-keyboard-1-unavailable.png) |
| D2-keyboard | Retry restores catalog, categories and status bar without fixture data | 1500x900 | keyboard | **PASS** | [D-503-keyboard-2-after-retry.png](screenshots/D-503-keyboard-2-after-retry.png) |
| D3-keyboard | Focus after Retry | 1500x900 | keyboard | **PASS** | [D-503-keyboard-2-after-retry.png](screenshots/D-503-keyboard-2-after-retry.png) |
| D4-mouse | 409 discards old data; Reload shows the new revision and keeps the selection | 1500x900 | mouse | **PASS** | [D-409-mouse-1-stale.png](screenshots/D-409-mouse-1-stale.png), [D-409-mouse-2-after-reload.png](screenshots/D-409-mouse-2-after-reload.png) |
| D5-mouse | Focus after Reload | 1500x900 | mouse | **PASS** | [D-409-mouse-2-after-reload.png](screenshots/D-409-mouse-2-after-reload.png) |
| D4-keyboard | 409 discards old data; Reload shows the new revision and keeps the selection | 1500x900 | keyboard | **PASS** | [D-409-keyboard-1-stale.png](screenshots/D-409-keyboard-1-stale.png), [D-409-keyboard-2-after-reload.png](screenshots/D-409-keyboard-2-after-reload.png) |
| D5-keyboard | Focus after Reload | 1500x900 | keyboard | **PASS** | [D-409-keyboard-2-after-reload.png](screenshots/D-409-keyboard-2-after-reload.png) |
| E1-1500x900 | No horizontal page overflow with long names, summaries and evidence | 1500x900 | mouse | **PASS** | [E-1500x900-1-top.png](screenshots/E-1500x900-1-top.png), [E-1500x900-2-inspector-long-family.png](screenshots/E-1500x900-2-inspector-long-family.png) |
| E2-1500x900 | Long unbroken family name stays inside its row | 1500x900 | mouse | **PASS** | [E-1500x900-3-unbroken-name-row.png](screenshots/E-1500x900-3-unbroken-name-row.png) |
| E3-1500x900 | Visible controls are hit-testable with the mouse | 1500x900 | mouse | **PASS** | [E-1500x900-1-top.png](screenshots/E-1500x900-1-top.png), [E-1500x900-2-inspector-long-family.png](screenshots/E-1500x900-2-inspector-long-family.png) |
| E4-1500x900 | No content clipped by a box or by a pane's scroll area | 1500x900 | mouse | **PASS** | [E-1500x900-1-top.png](screenshots/E-1500x900-1-top.png), [E-1500x900-2-inspector-long-family.png](screenshots/E-1500x900-2-inspector-long-family.png) |
| E5-1500x900 | Inspector scrolling: page scroll only, no independent pane scroll | 1500x900 | mouse | **FAIL** | [E-1500x900-4-full-page.png](screenshots/E-1500x900-4-full-page.png) |
| E1-1180x820 | No horizontal page overflow with long names, summaries and evidence | 1180x820 | mouse | **PASS** | [E-1180x820-1-top.png](screenshots/E-1180x820-1-top.png), [E-1180x820-2-inspector-long-family.png](screenshots/E-1180x820-2-inspector-long-family.png) |
| E2-1180x820 | Long unbroken family name stays inside its row | 1180x820 | mouse | **PASS** | [E-1180x820-3-unbroken-name-row.png](screenshots/E-1180x820-3-unbroken-name-row.png) |
| E3-1180x820 | Visible controls are hit-testable with the mouse | 1180x820 | mouse | **PASS** | [E-1180x820-1-top.png](screenshots/E-1180x820-1-top.png), [E-1180x820-2-inspector-long-family.png](screenshots/E-1180x820-2-inspector-long-family.png) |
| E4-1180x820 | No content clipped by a box or by a pane's scroll area | 1180x820 | mouse | **PASS** | [E-1180x820-1-top.png](screenshots/E-1180x820-1-top.png), [E-1180x820-2-inspector-long-family.png](screenshots/E-1180x820-2-inspector-long-family.png) |
| E5-1180x820 | Inspector scrolling: page scroll only, no independent pane scroll | 1180x820 | mouse | **FAIL** | [E-1180x820-4-full-page.png](screenshots/E-1180x820-4-full-page.png) |
| E1-900x900 | No horizontal page overflow with long names, summaries and evidence | 900x900 | mouse | **PASS** | [E-900x900-1-top.png](screenshots/E-900x900-1-top.png), [E-900x900-2-inspector-long-family.png](screenshots/E-900x900-2-inspector-long-family.png) |
| E2-900x900 | Long unbroken family name stays inside its row | 900x900 | mouse | **PASS** | [E-900x900-3-unbroken-name-row.png](screenshots/E-900x900-3-unbroken-name-row.png) |
| E3-900x900 | Visible controls are hit-testable with the mouse | 900x900 | mouse | **PASS** | [E-900x900-1-top.png](screenshots/E-900x900-1-top.png), [E-900x900-2-inspector-long-family.png](screenshots/E-900x900-2-inspector-long-family.png) |
| E4-900x900 | No content clipped by a box or by a pane's scroll area | 900x900 | mouse | **PASS** | [E-900x900-1-top.png](screenshots/E-900x900-1-top.png), [E-900x900-2-inspector-long-family.png](screenshots/E-900x900-2-inspector-long-family.png) |
| E5-900x900 | First catalog row position on the narrow layout | 900x900 | mouse | **PASS** | [E-900x900-1-top.png](screenshots/E-900x900-1-top.png) |
| E1-390x844 | No horizontal page overflow with long names, summaries and evidence | 390x844 | touch | **PASS** | [E-390x844-1-top.png](screenshots/E-390x844-1-top.png), [E-390x844-2-inspector-long-family.png](screenshots/E-390x844-2-inspector-long-family.png) |
| E2-390x844 | Long unbroken family name stays inside its row | 390x844 | touch | **PASS** | [E-390x844-3-unbroken-name-row.png](screenshots/E-390x844-3-unbroken-name-row.png) |
| E3-390x844 | Visible controls are hit-testable with the mouse | 390x844 | touch | **PASS** | [E-390x844-1-top.png](screenshots/E-390x844-1-top.png), [E-390x844-2-inspector-long-family.png](screenshots/E-390x844-2-inspector-long-family.png) |
| E4-390x844 | No content clipped by a box or by a pane's scroll area | 390x844 | touch | **PASS** | [E-390x844-1-top.png](screenshots/E-390x844-1-top.png), [E-390x844-2-inspector-long-family.png](screenshots/E-390x844-2-inspector-long-family.png) |
| E5-390x844 | First catalog row position on the narrow layout | 390x844 | touch | **PASS** | [E-390x844-1-top.png](screenshots/E-390x844-1-top.png) |

## M1 acceptance — all observations

| ID | Check | Viewport | Input | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| R0.1-1500x900 | All 60 rows: names, categories, both statuses, counts fit row and pane | 1500x900 | mouse | **PASS** | [M-R0-1500x900-1-unbroken-row.png](screenshots/M-R0-1500x900-1-unbroken-row.png) |
| R0.2-1500x900 | Inspector long fields readable, wrapped, reachable by vertical scroll | 1500x900 | mouse | **PASS** | [M-R0-1500x900-2-inspector-01.png](screenshots/M-R0-1500x900-2-inspector-01.png) |
| R0.1-1180x820 | All 60 rows: names, categories, both statuses, counts fit row and pane | 1180x820 | mouse | **PASS** | [M-R0-1180x820-1-unbroken-row.png](screenshots/M-R0-1180x820-1-unbroken-row.png) |
| R0.2-1180x820 | Inspector long fields readable, wrapped, reachable by vertical scroll | 1180x820 | mouse | **PASS** | [M-R0-1180x820-2-inspector-01.png](screenshots/M-R0-1180x820-2-inspector-01.png), [M-R0-1180x820-2-inspector-02.png](screenshots/M-R0-1180x820-2-inspector-02.png) |
| R0.1-901x900 | All 60 rows: names, categories, both statuses, counts fit row and pane | 901x900 | mouse | **PASS** | [M-R0-901x900-1-unbroken-row.png](screenshots/M-R0-901x900-1-unbroken-row.png) |
| R0.2-901x900 | Inspector long fields readable, wrapped, reachable by vertical scroll | 901x900 | mouse | **PASS** | [M-R0-901x900-2-inspector-01.png](screenshots/M-R0-901x900-2-inspector-01.png) |
| R0.1-900x900 | All 60 rows: names, categories, both statuses, counts fit row and pane | 900x900 | mouse | **PASS** | [M-R0-900x900-1-unbroken-row.png](screenshots/M-R0-900x900-1-unbroken-row.png) |
| R0.2-900x900 | Inspector long fields readable, wrapped, reachable by vertical scroll | 900x900 | mouse | **PASS** | [M-R0-900x900-2-inspector-01.png](screenshots/M-R0-900x900-2-inspector-01.png) |
| R0.1-899x900 | All 60 rows: names, categories, both statuses, counts fit row and pane | 899x900 | mouse | **PASS** | [M-R0-899x900-1-unbroken-row.png](screenshots/M-R0-899x900-1-unbroken-row.png) |
| R0.2-899x900 | Inspector long fields readable, wrapped, reachable by vertical scroll | 899x900 | mouse | **PASS** | [M-R0-899x900-2-inspector-01.png](screenshots/M-R0-899x900-2-inspector-01.png) |
| R0.1-390x844 | All 60 rows: names, categories, both statuses, counts fit row and pane | 390x844 | touch | **PASS** | [M-R0-390x844-1-unbroken-row.png](screenshots/M-R0-390x844-1-unbroken-row.png) |
| R0.2-390x844 | Inspector long fields readable, wrapped, reachable by vertical scroll | 390x844 | touch | **PASS** | [M-R0-390x844-2-inspector-01.png](screenshots/M-R0-390x844-2-inspector-01.png), [M-R0-390x844-2-inspector-02.png](screenshots/M-R0-390x844-2-inspector-02.png) |
| BP-899 | CSS layout, Back control and JS focus agree at the breakpoint | 899x900 | mouse | **PASS** | [M-BP-899x900-after-select.png](screenshots/M-BP-899x900-after-select.png) |
| BP-900 | CSS layout, Back control and JS focus agree at the breakpoint | 900x900 | mouse | **PASS** | [M-BP-900x900-after-select.png](screenshots/M-BP-900x900-after-select.png) |
| BP-901 | CSS layout, Back control and JS focus agree at the breakpoint | 901x900 | mouse | **PASS** | [M-BP-901x900-after-select.png](screenshots/M-BP-901x900-after-select.png) |
| R1.1-entry-390x844 | After selection the Inspector heading and Back are visible without scrolling | 390x844 | touch (tap) | **PASS** | [M-R1-390x844-1-before-select.png](screenshots/M-R1-390x844-1-before-select.png), [M-R1-390x844-2-after-select.png](screenshots/M-R1-390x844-2-after-select.png) |
| R1.1-back-390x844 | One action returns to the selected row from deep in the Inspector | 390x844 | touch (tap) | **PASS** | [M-R1-390x844-3-deep-in-inspector.png](screenshots/M-R1-390x844-3-deep-in-inspector.png), [M-R1-390x844-4-after-back.png](screenshots/M-R1-390x844-4-after-back.png) |
| R1.2-anchor-390x844 | Row anchor restored within ±4 px of its offset before selection | 390x844 | touch (tap) | **PASS** | [M-R1-390x844-1-before-select.png](screenshots/M-R1-390x844-1-before-select.png), [M-R1-390x844-4-after-back.png](screenshots/M-R1-390x844-4-after-back.png) |
| R1.1-entry-900x900 | After selection the Inspector heading and Back are visible without scrolling | 900x900 | mouse | **PASS** | [M-R1-900x900-1-before-select.png](screenshots/M-R1-900x900-1-before-select.png), [M-R1-900x900-2-after-select.png](screenshots/M-R1-900x900-2-after-select.png) |
| R1.1-back-900x900 | One action returns to the selected row from deep in the Inspector | 900x900 | mouse | **PASS** | [M-R1-900x900-3-deep-in-inspector.png](screenshots/M-R1-900x900-3-deep-in-inspector.png), [M-R1-900x900-4-after-back.png](screenshots/M-R1-900x900-4-after-back.png) |
| R1.2-anchor-900x900 | Row anchor restored within ±4 px of its offset before selection | 900x900 | mouse | **PASS** | [M-R1-900x900-1-before-select.png](screenshots/M-R1-900x900-1-before-select.png), [M-R1-900x900-4-after-back.png](screenshots/M-R1-900x900-4-after-back.png) |
| R1.2-partial-origin | Origin row only partly visible: returned row is fully visible | 390x844 | touch | **PASS** | [M-R1v-0-partial-origin-back.png](screenshots/M-R1v-0-partial-origin-back.png) |
| R1.2-evidence-pagination | Anchor restored after Inspector evidence pagination | 390x844 | touch | **PASS** | [M-R1v-a-after-evidence-pagination-back.png](screenshots/M-R1v-a-after-evidence-pagination-back.png) |
| R1.2-row-gone | Back when the origin row is not in the current list | 390x844 | touch | **PASS** | [M-R1v-b-row-gone-back.png](screenshots/M-R1v-b-row-gone-back.png) |
| R1.2-filter-change | After a filter change the row is re-anchored at the inset | 390x844 | touch | **PASS** | [M-R1v-c-after-filter-change-back.png](screenshots/M-R1v-c-after-filter-change-back.png) |
| R1.2-new-revision | After a revision change Back uses fresh content and a new anchor | 390x844 | touch | **PASS** | [M-R1v-d-new-revision-back.png](screenshots/M-R1v-d-new-revision-back.png) |
| R1.2-resize | After a resize the row is re-anchored and fully visible | 900→390 | mouse | **PASS** | [M-R1v-e-resize-back.png](screenshots/M-R1v-e-resize-back.png) |
| R1.2-tall-row | A row taller than the viewport is aligned at the inset | 390x240 | mouse | **PASS** | [M-R1v-f-tall-row-back.png](screenshots/M-R1v-f-tall-row-back.png) |
| R1.3-states-light | Six row states distinct; one selection; marker is a non-colour cue | 1500x900 | mouse+keyboard | **PASS** | [M-R13-light-1-idle.png](screenshots/M-R13-light-1-idle.png), [M-R13-light-2-hover.png](screenshots/M-R13-light-2-hover.png) |
| R1.3-contrast-light | Contrast of state cues (input to token review, not token approval) | 1500x900 | computed | **PASS** | [M-R13-light-3-selected.png](screenshots/M-R13-light-3-selected.png) |
| R1.3-states-dark | Six row states distinct; one selection; marker is a non-colour cue | 1500x900 | mouse+keyboard | **PASS** | [M-R13-dark-1-idle.png](screenshots/M-R13-dark-1-idle.png), [M-R13-dark-2-hover.png](screenshots/M-R13-dark-2-hover.png) |
| R1.3-contrast-dark | Contrast of state cues (input to token review, not token approval) | 1500x900 | computed | **PASS** | [M-R13-dark-3-selected.png](screenshots/M-R13-dark-3-selected.png) |
| R1.5-single | Shared 503: one explanation, one primary action, one live region with the detail | 1500x900 | - | **PASS** | [M-R14-1-shared-503.png](screenshots/M-R14-1-shared-503.png) |
| R1.4-repeat-503 | Recovery fails again: the persistent Retry action keeps focus | 1500x900 | mouse | **PASS** | [M-R14-2-repeat-503.png](screenshots/M-R14-2-repeat-503.png) |
| R1.4-user-moves | Duplicate activation ignored; focus the user chose is preserved | 1500x900 | mouse | **PASS** | [M-R14-3-user-moved-focus.png](screenshots/M-R14-3-user-moved-focus.png) |
| R1.4-404-after-reload | Previous family returns 404 after Reload (Inspector origin) | 1500x900 | mouse | **PASS** | [M-R14-4-404-after-reload.png](screenshots/M-R14-4-404-after-reload.png) |
| R1.4-empty | Recovery into an empty Registry focuses the empty-state heading | 1500x900 | keyboard | **PASS** | [M-R14-5-empty-after-retry.png](screenshots/M-R14-5-empty-after-retry.png) |
| R2.2-multiple | Several records in one append: one boundary at the first new record; list exhausted | 1500x900 | mouse | **PASS** | [M-R22-1-multiple-append.png](screenshots/M-R22-1-multiple-append.png) |
| R2.2-failed | Failed continuation: error and recovery shown, no boundary marker | 1500x900 | mouse | **PASS** | [M-R22-2-failed-continuation.png](screenshots/M-R22-2-failed-continuation.png) |
| R2.2-selection-change | Selection change during a continuation: no marker on the new family | 1500x900 | mouse | **PASS** | [M-R22-3-selection-change.png](screenshots/M-R22-3-selection-change.png) |
| R2.3-1500x900 | Read-only badge coherent: no overlap, no offscreen text | 1500x900 | - | **PASS** | [M-R23-1500x900-header.png](screenshots/M-R23-1500x900-header.png) |
| R2.3-1180x820 | Read-only badge coherent: no overlap, no offscreen text | 1180x820 | - | **PASS** | [M-R23-1180x820-header.png](screenshots/M-R23-1180x820-header.png) |
| R2.3-900x900 | Read-only badge coherent: no overlap, no offscreen text | 900x900 | - | **PASS** | [M-R23-900x900-header.png](screenshots/M-R23-900x900-header.png) |
| R2.3-390x844 | Read-only badge coherent: no overlap, no offscreen text | 390x844 | - | **PASS** | [M-R23-390x844-header.png](screenshots/M-R23-390x844-header.png) |
| R2.3-750x450-1500@200% | Read-only badge coherent: no overlap, no offscreen text | 750x450 (1500@200% equivalent) | - | **PASS** | [M-R23-750x450-header.png](screenshots/M-R23-750x450-header.png) |
| R2.3-450x450-900@200% | Read-only badge coherent: no overlap, no offscreen text | 450x450 (900@200% equivalent) | - | **PASS** | [M-R23-450x450-header.png](screenshots/M-R23-450x450-header.png) |
| R2.3-195x422-390@200% | Read-only badge coherent: no overlap, no offscreen text | 195x422 (390@200% equivalent) | - | **PASS** | [M-R23-195x422-header.png](screenshots/M-R23-195x422-header.png) |
| X-swipe | Real touch swipe and momentum scrolling | - | - | **BLOCKED** | — |
| X-screen-reader | Screen-reader announcement of recovery and evidence messages | - | - | **BLOCKED** | — |
| X-other-browsers | Firefox, Safari, Windows Edge | - | - | **NOT RUN** | — |
| X-real-zoom | Browser zoom 200 % (not viewport emulation) | - | - | **NOT RUN** | — |
