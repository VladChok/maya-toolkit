# P13.UI.2-A — Interaction Report

**Under test:** P13 Registry browser @ `d647a5b5557f291086f5d7dfd941bec0f440fe43` (unchanged)
**Totals:** **34 PASS / 19 FAIL / 0 BLOCKED** (53 observations)
**Verdict:** interactive acceptance **FAIL**. Recovery logic and keyboard focus work; navigation, state contrast, focus after recovery and long-text layout do not.

Measurements below come from `interaction-matrix.json`. File names refer to `screenshots/` and `recordings/`.

## A. Mobile and tablet navigation (390×844, 900×900)

Steps: open the 60-family catalog → load the next page → scroll to `family-020` → select it → note where the Inspector is → go back to the row → note actions, scrolls and state.

| ID | Check | 390×844 | 900×900 |
| --- | --- | --- | --- |
| A1 | Inspector visible right after selection | PASS: page scrolls 4200 → 6147, focus on the Inspector heading, heading 444 px from the top | PASS: 3000 → 4082, heading at 500 px |
| A2 | Way back to the selected row | **FAIL**: no back control; 3 wheel steps, 1800 px | **FAIL**: no back control; 2 wheel steps, 1200 px |
| A3 | Selection kept | PASS | PASS |
| A4 | Scroll position restored | **FAIL**: no restore; the user scrolls back by hand | **FAIL**: same |
| A5 | Keyboard way back (Shift+Tab from the Inspector heading) | PASS | PASS |

Inspector scroll after selection works. Getting back to the list does not: the selected row ends 1593 px (390) or 881 px (900) above the viewport, with no link or button to return.
Videos: `A-navigation-390x844.webm`, `A-navigation-900x900.webm`.

## B. Hover, selected and focus (1500×900)

| ID | Check | Result |
| --- | --- | --- |
| B1 | Hover on an unselected row differs from the selected row | **FAIL**: same background `color(srgb 0.8736 0.9159 0.9281)`. Outline, border, weight and shadow do not change either. In `B-3-hover-other-row-while-selected.png` two rows look selected. |
| B2 | Selection stays when the pointer leaves | PASS |
| B3 | Tab from Search reaches the list | PASS |
| B4 | Keyboard focus on a row is visible | PASS: 3 px solid outline |
| B5 | Shift+Tab reverses | PASS |
| B6 | Arrows move focus; Enter and Space select | PASS |
| B7 | Focused and selected row shows both states | PASS |

Video: `B-hover-selected-focus-1500x900.webm`.

## C. Evidence pagination (21 records, 1500×900)

| ID | Check | Mouse | Keyboard |
| --- | --- | --- | --- |
| C1 | Focus moves to record 21 after "Load more" | PASS | PASS |
| C2 | Record 21 visible | PASS | PASS |
| C3 | Visible focus indicator on record 21 | **FAIL**: focus is set, `:focus-visible` is false, no outline | PASS |

A mouse user is not shown where the new record starts.
Videos: `C-evidence-mouse-1500x900.webm`, `C-evidence-keyboard-1500x900.webm`.

## D. Error recovery (1500×900, mouse and keyboard)

| ID | Check | Mouse | Keyboard |
| --- | --- | --- | --- |
| D1 | HTTP 503 explained once | **FAIL**: the 503 detail appears twice | **FAIL**: same |
| D2 | Retry restores catalog, categories and status bar; no fixture requests | PASS: 30 rows, 8 categories, revision shown, 0 fixture requests | PASS |
| D3 | Focus after Retry | **FAIL**: focus falls to `<body>` | **FAIL**: same |
| D4 | 409 discards old data; Reload shows the new revision | PASS: catalog and Inspector cleared with "HTTP 409 · stale_cursor"; Reload shows revision `8943d8100061`; selection `family-001` kept | PASS |
| D5 | Focus after Reload | **FAIL**: `<body>` | **FAIL**: same |

The recovery logic is correct and nothing old comes back without a user action. Focus is lost each time, so keyboard and screen-reader users start again from the top of the page.
Videos: `D-503-retry-*.webm`, `D-409-reload-*.webm`.

## E. Overflow and scrolling

| ID | Check | 1500×900 | 1180×820 | 900×900 | 390×844 |
| --- | --- | --- | --- | --- | --- |
| E1 | No horizontal overflow | PASS | PASS | PASS | **FAIL**: page width stays 390, but 20 elements reach x = 608 and are cut off |
| E2 | Long unbroken name stays in its row | PASS | **FAIL**: name ends at 612, row at 519 | PASS | **FAIL**: name ends at 608, row at 381 |
| E3 | Visible controls can be clicked | PASS | PASS | PASS | PASS |
| E4 | Nothing clipped by a box or the pane's scroll area | PASS | **FAIL**: name, categories, status line and the **Verification chip** cut off by 87–93 px | PASS | **FAIL**: same, by 221–227 px |
| E5 | Pane heights and scrolling | **FAIL**: Inspector 2639 px taller than Catalog | **FAIL**: 3838 px taller | PASS: one column, first row at an acceptable height | PASS |

At 1180 and 390, a name with a 66-character word pushes the row's text past the pane edge, and the Verification status is hidden. 120-character names with spaces and 512-character summaries wrap correctly. The Inspector has no own scroll area; on wide screens the page becomes very long and the Catalog column ends early, leaving empty space (`E-*-4-full-page.png`).
Videos: `E-overflow-*.webm`.

## E2 issues: confirmed, refuted, open

| E2 | Topic | UI2-A finding |
| --- | --- | --- |
| E2-03 | Mobile/tablet return path | **Confirmed** (A2, A4). The Inspector part works (A1 PASS); the problem is getting back. |
| E2-05 | Hover looks like selected | **Confirmed** (B1), with computed styles |
| E2-06 | Empty space, unequal panes | **Confirmed** (E5 at 1500 and 1180) |
| E2-07 | Repeated 503 message | **Confirmed** (D1). Focus loss after recovery is new (D3, D5). |
| E2-08 | Focus indicator on new evidence | **Partly confirmed**: mouse path only (C3). Keyboard path shows the ring. |
| — | "Inspector not visible after selection" (if read that way) | **Refuted**: page scrolls to the Inspector and focuses its heading (A1) |
| — | Keyboard focus visibility on rows | **Refuted**: 3 px outline (B4, B7) |
| E2-04 | Read-only badge wraps on small widths | **Confirmed by measurement** (not a scored observation): badge 408×38 px at 1500 and 1180, 369×59 at 900, 153×100 at 390 (`E1-*` measurements) |
| E2-01, E2-02, E2-09, E2-10 | Static visual, content and dark-mode items | **Need other checks**: not interaction questions; not re-tested here. Dark mode, other browsers and screen readers are out of scope. |

## New findings (not in E2)

1. **N1:** A long unbroken name at 1180 and 390 cuts off the row's text, including the **Verification status** (E2, E4). A status that cannot be seen is a Registry-semantics risk.
2. **N2:** Focus goes to `<body>` after Retry (503) and Reload (409) (D3, D5).
3. **N3:** At 390 px, content is cut off rather than causing a page scroll (E1). B16's "no horizontal scroll" passes, but with hidden content.

## Confirmed UX problems (for UI Architect)

1. No return path from the Inspector to the selected row on mobile/tablet, and no scroll restore (A2, A4).
2. Hover and selected rows look identical (B1).
3. No visible focus on the new evidence record for mouse users (C3).
4. 503 detail shown twice (D1).
5. Focus lost after Retry and Reload (D3, D5).
6. Long unbroken names overflow rows and hide the Verification chip at 1180 and 390 (E2, E4, E1-390).
7. Inspector much taller than Catalog on wide layouts, leaving empty space (E5).

## Limitations

- Headless Chromium 141 only. Firefox, Safari, Edge and real devices are NOT PROVEN.
- 390×844 uses touch emulation, but scrolling is done with wheel events. Real swipe and momentum are not tested.
- Synthetic data only. Live Registry and real collections are NOT PROVEN.
- Light color scheme only. No screen reader, zoom or reduced-motion tests.
- Action and scroll counts follow this script's path (600 px wheel steps). A person may need more or fewer, but the missing return control does not depend on step size.
- Interactive acceptance is not claimed. This pack only records behaviour.
