# TOOLVAULT V1-D2.E1 — Browser Evidence Report

**Source:** `d437ea71ff50130defd9de23f0d6cdfe21f19850` · `handoffs/v1-d2-visual-prototype/standalone.html` (SHA-256 `f00789847040e70f…`, unchanged)
**Browser:** Chromium 141.0.7390.37 headless, Playwright 1.56.0, file://, synthetic fixture only.
**Result:** **147 PASS / 4 FAIL / 2 BLOCKED / 3 NOT RUN**; supplementary S07X: 3 PASS (counted separately).
SOURCE PREPARED ≠ **BROWSER TESTED** ≠ VISUALLY ACCEPTED. This report does not accept the design.

## Confirmed defects

| # | Defect | Evidence | Measurements |
| --- | --- | --- | --- |
| D1 | **The selected card leaves the view when the Inspector opens (above 900 px).** The Inspector column takes width, the card grid reflows to fewer columns, and the Catalog scroll position is not adjusted. At 1180 and 901 the card the user just chose is no longer visible; at 1500 it is half cut. | I11-1500x900, I11-1180x820, I11-901x900; also visible in S06-1180x820 and I08 | Visible part of the selected card after opening: 1500 → 175 of 371 px (grid 5→3 columns); 1180 → 0 px (→2 columns, card moved from y=316 to 1331); 901 → 0 px (→1 column, y=421→2993). |
| D2 | **Focus is lost after "Load next synthetic page".** The button is re-rendered (or removed at the end of the list), and focus falls to `<body>`. A keyboard user loses their place. | I05b (I05-1500x900-end-of-catalog.png, video I02-I08) | Focus after the 1st and 2nd load: `['body', 'body']` |

Neither defect was fixed (E1 is evidence only).

## Observations (not scored as defects)

- **Search clears the selection.** Typing in Search closes the Inspector (`selectionAfterSearch: false` in I04). This may be intended; it is recorded for the UI Architect.
- **Long unbroken name breaks mid-word.** It wraps without clipping (G3 PASS at all viewports), but splits as "UnbrokenFamilyNameForR / esponsive…" in cards and in the Inspector. This is expected with `overflow-wrap:anywhere`. See S07-*-1-long-name and I05-1500x900-end-of-catalog.
- **Focus ring on the whole Catalog section.** After a Review state change or recovery, focus moves to the Catalog section (`#catalog`, tabindex −1). Its 3 px ring shows as a thin line under the demo bar (S09b-1180x820).
- **Tab order** from the top of the catalog view: skip link (appears at y=10), brand link, Home/Categories/All Tools, Review state, 5 category buttons, Search, Sort, Grid, Compact List, Density, then the first card. That is 16 Tab presses to reach the first card.
- **Load more evidence** loads 7 records in one step (20 → 27). The "New evidence" label and focus land on record 21 for mouse and keyboard (I06).

## Results by area

| Area | Result | Notes |
| --- | --- | --- |
| Required screens S01–S10 × 6 viewports | 84 / 84 PASS | All expected content present; 163 PNGs |
| G1 horizontal clipping | 6 / 6 PASS | 0 elements beyond the viewport or a clipping/scroll ancestor, on every screen |
| G2 Inventory / Verification fully visible | 6 / 6 PASS | Every rendered value inside its card or Inspector |
| G3 long names / summaries wrap | 6 / 6 PASS | Including the 54-character unbroken token |
| G4 Inspector content reachable | 6 / 6 PASS | Inspector scrolled to its end on every viewport |
| G5 breakpoint 899 / 900 / 901 | 6 / 6 PASS | ≥901 (and ≥650 high): side by side, independent scroll; ≤900: stacked, document scroll |
| G6 click targets | 6 / 6 PASS | No visible target below 44×44 CSS px (the off-screen skip link is excluded) |
| G7 hidden / overlapping | 6 / 6 PASS | Judged on the visible part of each target |
| I01 Home → Category → Tool → Inspector → Back | 6 / 6 PASS | 1500, 900, 390: heading and Back visible after selection; Back sticky; card restored to the same y (0 px difference); focus on the card |
| I02 Grid ↔ Compact | PASS | Selection and Inspector kept |
| I03 Comfortable ↔ Dense | PASS | Card padding 20 → 14 px; selection kept |
| I04 Search and sort | PASS | 11 results for "curve" (name or purpose); category sort ordered |
| I05 Load next synthetic page | a PASS, **b FAIL** | 12 → 24 → 28 and end message; focus lost (D2) |
| I06 Load more evidence | 2 / 2 PASS | Mouse and keyboard |
| I07 Tab / Enter / Space / Escape | PASS | Enter and Space open the Inspector with focus on its heading; Escape closes it and returns focus to the card |
| I08 Hover / selected / focus | PASS | Hover changes surface without the "Selected" label; selected keeps label and 2 px accent border; 3 px focus outline on both selected and unselected cards |
| I09 Independent scroll above 900 px | 3 / 3 PASS | 1500, 1180, 901: wheel scrolls only the pane under the pointer; window stays at 0 even at the Inspector end |
| I10 Document scroll, narrow and low windows | 4 / 4 PASS | 900×900, 390×844, 1180×600, 1500×640: panes are not scroll containers; the page scrolls; the Inspector end is reachable |
| I11 Selected card visible after opening | **3 / 3 FAIL** | D1 |
| S07X long versions / claims / evidence (supplementary) | 3 / 3 PASS | Harness-injected in memory; no clipping while scrolling the Inspector |

## Harness corrections before the final run

The prototype was never modified. The first two runs had errors in **my harness**, corrected before the final run:

1. S07 tried to click the long-name card on the first page, but sorted by name it is not among the first 12. It is now reached through Search (S07 was BLOCKED at first).
2. G7 compared full rectangles of cards scrolled under the header inside the Catalog pane (false overlaps). It now uses the visible part.
3. I04 checked only card names; the prototype searches name and purpose.
4. I08 read the style of a fixed card instead of the element that actually had keyboard focus.
5. I11 was added after visual review of S06-1180x820 showed the selected card off-screen.

## Limits

- **BLOCKED:** real touch swipe and momentum (touch emulation covers taps only); screen-reader output (aria-live text was not checked as speech).
- **NOT RUN:** Firefox, Safari, Edge; light colour scheme (the prototype is dark only); Registry API, real tools, Maya runtime (outside the task).
- Synthetic fixture only. No claim about production data, the P13/M1 product or real Registry behaviour.

## All checks

| ID | Group | Scenario | Viewport | Input | Result | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| S01-1500x900 | screens | Library Home | 1500x900 | mouse | **PASS** | [S01-1500x900.png](screenshots/S01-1500x900.png) |
| S02-1500x900 | screens | Category Browser | 1500x900 | mouse | **PASS** | [S02-1500x900.png](screenshots/S02-1500x900.png) |
| S03-1500x900 | screens | Catalog Grid / Comfortable | 1500x900 | mouse | **PASS** | [S03-1500x900.png](screenshots/S03-1500x900.png) |
| S04-1500x900 | screens | Catalog Grid / Dense | 1500x900 | mouse | **PASS** | [S04-1500x900.png](screenshots/S04-1500x900.png) |
| S05-1500x900 | screens | Compact List | 1500x900 | mouse | **PASS** | [S05-1500x900.png](screenshots/S05-1500x900.png) |
| S06-1500x900 | screens | Catalog + selected Inspector | 1500x900 | mouse | **PASS** | [S06-1500x900.png](screenshots/S06-1500x900.png) |
| S07-1500x900 | screens | Inspector: long name, 3 versions, claims, 27 evidence | 1500x900 | mouse | **PASS** | [S07-1500x900-1-long-name.png](screenshots/S07-1500x900-1-long-name.png), [S07-1500x900-2-after-load-more-evidence.png](screenshots/S07-1500x900-2-after-load-more-evidence.png), [S07-1500x900-3-inspector-end.png](screenshots/S07-1500x900-3-inspector-end.png) |
| S08a-1500x900 | screens | Loading | 1500x900 | mouse | **PASS** | [S08a-1500x900.png](screenshots/S08a-1500x900.png) |
| S08b-1500x900 | screens | Empty library | 1500x900 | mouse | **PASS** | [S08b-1500x900.png](screenshots/S08b-1500x900.png) |
| S08c-1500x900 | screens | No results | 1500x900 | mouse | **PASS** | [S08c-1500x900.png](screenshots/S08c-1500x900.png) |
| S09a-1500x900 | screens | HTTP 409 | 1500x900 | mouse | **PASS** | [S09a-1500x900.png](screenshots/S09a-1500x900.png) |
| S09b-1500x900 | screens | HTTP 503 | 1500x900 | mouse | **PASS** | [S09b-1500x900.png](screenshots/S09b-1500x900.png) |
| S09c-1500x900 | screens | HTTP 413 (detail limit) | 1500x900 | mouse | **PASS** | [S09c-1500x900.png](screenshots/S09c-1500x900.png) |
| S10-1500x900 | screens | UNKNOWN + zero packages | 1500x900 | mouse | **PASS** | [S10-1500x900-1-catalog.png](screenshots/S10-1500x900-1-catalog.png), [S10-1500x900-2-inspector.png](screenshots/S10-1500x900-2-inspector.png) |
| G1-1500x900 | geometry | No horizontal clipping or page overflow | 1500x900 | - | **PASS** | [S03-1500x900.png](screenshots/S03-1500x900.png), [S06-1500x900.png](screenshots/S06-1500x900.png) |
| G2-1500x900 | geometry | Inventory and Verification fully visible | 1500x900 | - | **PASS** | [S03-1500x900.png](screenshots/S03-1500x900.png), [S06-1500x900.png](screenshots/S06-1500x900.png) |
| G3-1500x900 | geometry | Long names and summaries wrap | 1500x900 | - | **PASS** | [S07-1500x900-1-long-name.png](screenshots/S07-1500x900-1-long-name.png) |
| G4-1500x900 | geometry | All Inspector content reachable | 1500x900 | - | **PASS** | [S07-1500x900-3-inspector-end.png](screenshots/S07-1500x900-3-inspector-end.png) |
| G5-1500x900 | geometry | Breakpoint layout | 1500x900 | - | **PASS** | [S06-1500x900.png](screenshots/S06-1500x900.png) |
| G6-1500x900 | geometry | Click target size | 1500x900 | - | **PASS** | [S03-1500x900.png](screenshots/S03-1500x900.png), [S06-1500x900.png](screenshots/S06-1500x900.png) |
| G7-1500x900 | geometry | No hidden or overlapping elements | 1500x900 | - | **PASS** | [S03-1500x900.png](screenshots/S03-1500x900.png), [S06-1500x900.png](screenshots/S06-1500x900.png) |
| S01-1180x820 | screens | Library Home | 1180x820 | mouse | **PASS** | [S01-1180x820.png](screenshots/S01-1180x820.png) |
| S02-1180x820 | screens | Category Browser | 1180x820 | mouse | **PASS** | [S02-1180x820.png](screenshots/S02-1180x820.png) |
| S03-1180x820 | screens | Catalog Grid / Comfortable | 1180x820 | mouse | **PASS** | [S03-1180x820.png](screenshots/S03-1180x820.png) |
| S04-1180x820 | screens | Catalog Grid / Dense | 1180x820 | mouse | **PASS** | [S04-1180x820.png](screenshots/S04-1180x820.png) |
| S05-1180x820 | screens | Compact List | 1180x820 | mouse | **PASS** | [S05-1180x820.png](screenshots/S05-1180x820.png) |
| S06-1180x820 | screens | Catalog + selected Inspector | 1180x820 | mouse | **PASS** | [S06-1180x820.png](screenshots/S06-1180x820.png) |
| S07-1180x820 | screens | Inspector: long name, 3 versions, claims, 27 evidence | 1180x820 | mouse | **PASS** | [S07-1180x820-1-long-name.png](screenshots/S07-1180x820-1-long-name.png), [S07-1180x820-2-after-load-more-evidence.png](screenshots/S07-1180x820-2-after-load-more-evidence.png), [S07-1180x820-3-inspector-end.png](screenshots/S07-1180x820-3-inspector-end.png) |
| S08a-1180x820 | screens | Loading | 1180x820 | mouse | **PASS** | [S08a-1180x820.png](screenshots/S08a-1180x820.png) |
| S08b-1180x820 | screens | Empty library | 1180x820 | mouse | **PASS** | [S08b-1180x820.png](screenshots/S08b-1180x820.png) |
| S08c-1180x820 | screens | No results | 1180x820 | mouse | **PASS** | [S08c-1180x820.png](screenshots/S08c-1180x820.png) |
| S09a-1180x820 | screens | HTTP 409 | 1180x820 | mouse | **PASS** | [S09a-1180x820.png](screenshots/S09a-1180x820.png) |
| S09b-1180x820 | screens | HTTP 503 | 1180x820 | mouse | **PASS** | [S09b-1180x820.png](screenshots/S09b-1180x820.png) |
| S09c-1180x820 | screens | HTTP 413 (detail limit) | 1180x820 | mouse | **PASS** | [S09c-1180x820.png](screenshots/S09c-1180x820.png) |
| S10-1180x820 | screens | UNKNOWN + zero packages | 1180x820 | mouse | **PASS** | [S10-1180x820-1-catalog.png](screenshots/S10-1180x820-1-catalog.png), [S10-1180x820-2-inspector.png](screenshots/S10-1180x820-2-inspector.png) |
| G1-1180x820 | geometry | No horizontal clipping or page overflow | 1180x820 | - | **PASS** | [S03-1180x820.png](screenshots/S03-1180x820.png), [S06-1180x820.png](screenshots/S06-1180x820.png) |
| G2-1180x820 | geometry | Inventory and Verification fully visible | 1180x820 | - | **PASS** | [S03-1180x820.png](screenshots/S03-1180x820.png), [S06-1180x820.png](screenshots/S06-1180x820.png) |
| G3-1180x820 | geometry | Long names and summaries wrap | 1180x820 | - | **PASS** | [S07-1180x820-1-long-name.png](screenshots/S07-1180x820-1-long-name.png) |
| G4-1180x820 | geometry | All Inspector content reachable | 1180x820 | - | **PASS** | [S07-1180x820-3-inspector-end.png](screenshots/S07-1180x820-3-inspector-end.png) |
| G5-1180x820 | geometry | Breakpoint layout | 1180x820 | - | **PASS** | [S06-1180x820.png](screenshots/S06-1180x820.png) |
| G6-1180x820 | geometry | Click target size | 1180x820 | - | **PASS** | [S03-1180x820.png](screenshots/S03-1180x820.png), [S06-1180x820.png](screenshots/S06-1180x820.png) |
| G7-1180x820 | geometry | No hidden or overlapping elements | 1180x820 | - | **PASS** | [S03-1180x820.png](screenshots/S03-1180x820.png), [S06-1180x820.png](screenshots/S06-1180x820.png) |
| S01-901x900 | screens | Library Home | 901x900 | mouse | **PASS** | [S01-901x900.png](screenshots/S01-901x900.png) |
| S02-901x900 | screens | Category Browser | 901x900 | mouse | **PASS** | [S02-901x900.png](screenshots/S02-901x900.png) |
| S03-901x900 | screens | Catalog Grid / Comfortable | 901x900 | mouse | **PASS** | [S03-901x900.png](screenshots/S03-901x900.png) |
| S04-901x900 | screens | Catalog Grid / Dense | 901x900 | mouse | **PASS** | [S04-901x900.png](screenshots/S04-901x900.png) |
| S05-901x900 | screens | Compact List | 901x900 | mouse | **PASS** | [S05-901x900.png](screenshots/S05-901x900.png) |
| S06-901x900 | screens | Catalog + selected Inspector | 901x900 | mouse | **PASS** | [S06-901x900.png](screenshots/S06-901x900.png) |
| S07-901x900 | screens | Inspector: long name, 3 versions, claims, 27 evidence | 901x900 | mouse | **PASS** | [S07-901x900-1-long-name.png](screenshots/S07-901x900-1-long-name.png), [S07-901x900-2-after-load-more-evidence.png](screenshots/S07-901x900-2-after-load-more-evidence.png), [S07-901x900-3-inspector-end.png](screenshots/S07-901x900-3-inspector-end.png) |
| S08a-901x900 | screens | Loading | 901x900 | mouse | **PASS** | [S08a-901x900.png](screenshots/S08a-901x900.png) |
| S08b-901x900 | screens | Empty library | 901x900 | mouse | **PASS** | [S08b-901x900.png](screenshots/S08b-901x900.png) |
| S08c-901x900 | screens | No results | 901x900 | mouse | **PASS** | [S08c-901x900.png](screenshots/S08c-901x900.png) |
| S09a-901x900 | screens | HTTP 409 | 901x900 | mouse | **PASS** | [S09a-901x900.png](screenshots/S09a-901x900.png) |
| S09b-901x900 | screens | HTTP 503 | 901x900 | mouse | **PASS** | [S09b-901x900.png](screenshots/S09b-901x900.png) |
| S09c-901x900 | screens | HTTP 413 (detail limit) | 901x900 | mouse | **PASS** | [S09c-901x900.png](screenshots/S09c-901x900.png) |
| S10-901x900 | screens | UNKNOWN + zero packages | 901x900 | mouse | **PASS** | [S10-901x900-1-catalog.png](screenshots/S10-901x900-1-catalog.png), [S10-901x900-2-inspector.png](screenshots/S10-901x900-2-inspector.png) |
| G1-901x900 | geometry | No horizontal clipping or page overflow | 901x900 | - | **PASS** | [S03-901x900.png](screenshots/S03-901x900.png), [S06-901x900.png](screenshots/S06-901x900.png) |
| G2-901x900 | geometry | Inventory and Verification fully visible | 901x900 | - | **PASS** | [S03-901x900.png](screenshots/S03-901x900.png), [S06-901x900.png](screenshots/S06-901x900.png) |
| G3-901x900 | geometry | Long names and summaries wrap | 901x900 | - | **PASS** | [S07-901x900-1-long-name.png](screenshots/S07-901x900-1-long-name.png) |
| G4-901x900 | geometry | All Inspector content reachable | 901x900 | - | **PASS** | [S07-901x900-3-inspector-end.png](screenshots/S07-901x900-3-inspector-end.png) |
| G5-901x900 | geometry | Breakpoint layout | 901x900 | - | **PASS** | [S06-901x900.png](screenshots/S06-901x900.png) |
| G6-901x900 | geometry | Click target size | 901x900 | - | **PASS** | [S03-901x900.png](screenshots/S03-901x900.png), [S06-901x900.png](screenshots/S06-901x900.png) |
| G7-901x900 | geometry | No hidden or overlapping elements | 901x900 | - | **PASS** | [S03-901x900.png](screenshots/S03-901x900.png), [S06-901x900.png](screenshots/S06-901x900.png) |
| S01-900x900 | screens | Library Home | 900x900 | mouse | **PASS** | [S01-900x900.png](screenshots/S01-900x900.png) |
| S02-900x900 | screens | Category Browser | 900x900 | mouse | **PASS** | [S02-900x900.png](screenshots/S02-900x900.png) |
| S03-900x900 | screens | Catalog Grid / Comfortable | 900x900 | mouse | **PASS** | [S03-900x900.png](screenshots/S03-900x900.png) |
| S04-900x900 | screens | Catalog Grid / Dense | 900x900 | mouse | **PASS** | [S04-900x900.png](screenshots/S04-900x900.png) |
| S05-900x900 | screens | Compact List | 900x900 | mouse | **PASS** | [S05-900x900.png](screenshots/S05-900x900.png) |
| S06-900x900 | screens | Catalog + selected Inspector | 900x900 | mouse | **PASS** | [S06-900x900.png](screenshots/S06-900x900.png) |
| S07-900x900 | screens | Inspector: long name, 3 versions, claims, 27 evidence | 900x900 | mouse | **PASS** | [S07-900x900-1-long-name.png](screenshots/S07-900x900-1-long-name.png), [S07-900x900-2-after-load-more-evidence.png](screenshots/S07-900x900-2-after-load-more-evidence.png), [S07-900x900-3-inspector-end.png](screenshots/S07-900x900-3-inspector-end.png) |
| S08a-900x900 | screens | Loading | 900x900 | mouse | **PASS** | [S08a-900x900.png](screenshots/S08a-900x900.png) |
| S08b-900x900 | screens | Empty library | 900x900 | mouse | **PASS** | [S08b-900x900.png](screenshots/S08b-900x900.png) |
| S08c-900x900 | screens | No results | 900x900 | mouse | **PASS** | [S08c-900x900.png](screenshots/S08c-900x900.png) |
| S09a-900x900 | screens | HTTP 409 | 900x900 | mouse | **PASS** | [S09a-900x900.png](screenshots/S09a-900x900.png) |
| S09b-900x900 | screens | HTTP 503 | 900x900 | mouse | **PASS** | [S09b-900x900.png](screenshots/S09b-900x900.png) |
| S09c-900x900 | screens | HTTP 413 (detail limit) | 900x900 | mouse | **PASS** | [S09c-900x900.png](screenshots/S09c-900x900.png) |
| S10-900x900 | screens | UNKNOWN + zero packages | 900x900 | mouse | **PASS** | [S10-900x900-1-catalog.png](screenshots/S10-900x900-1-catalog.png), [S10-900x900-2-inspector.png](screenshots/S10-900x900-2-inspector.png) |
| G1-900x900 | geometry | No horizontal clipping or page overflow | 900x900 | - | **PASS** | [S03-900x900.png](screenshots/S03-900x900.png), [S06-900x900.png](screenshots/S06-900x900.png) |
| G2-900x900 | geometry | Inventory and Verification fully visible | 900x900 | - | **PASS** | [S03-900x900.png](screenshots/S03-900x900.png), [S06-900x900.png](screenshots/S06-900x900.png) |
| G3-900x900 | geometry | Long names and summaries wrap | 900x900 | - | **PASS** | [S07-900x900-1-long-name.png](screenshots/S07-900x900-1-long-name.png) |
| G4-900x900 | geometry | All Inspector content reachable | 900x900 | - | **PASS** | [S07-900x900-3-inspector-end.png](screenshots/S07-900x900-3-inspector-end.png) |
| G5-900x900 | geometry | Breakpoint layout | 900x900 | - | **PASS** | [S06-900x900.png](screenshots/S06-900x900.png) |
| G6-900x900 | geometry | Click target size | 900x900 | - | **PASS** | [S03-900x900.png](screenshots/S03-900x900.png), [S06-900x900.png](screenshots/S06-900x900.png) |
| G7-900x900 | geometry | No hidden or overlapping elements | 900x900 | - | **PASS** | [S03-900x900.png](screenshots/S03-900x900.png), [S06-900x900.png](screenshots/S06-900x900.png) |
| S01-899x900 | screens | Library Home | 899x900 | mouse | **PASS** | [S01-899x900.png](screenshots/S01-899x900.png) |
| S02-899x900 | screens | Category Browser | 899x900 | mouse | **PASS** | [S02-899x900.png](screenshots/S02-899x900.png) |
| S03-899x900 | screens | Catalog Grid / Comfortable | 899x900 | mouse | **PASS** | [S03-899x900.png](screenshots/S03-899x900.png) |
| S04-899x900 | screens | Catalog Grid / Dense | 899x900 | mouse | **PASS** | [S04-899x900.png](screenshots/S04-899x900.png) |
| S05-899x900 | screens | Compact List | 899x900 | mouse | **PASS** | [S05-899x900.png](screenshots/S05-899x900.png) |
| S06-899x900 | screens | Catalog + selected Inspector | 899x900 | mouse | **PASS** | [S06-899x900.png](screenshots/S06-899x900.png) |
| S07-899x900 | screens | Inspector: long name, 3 versions, claims, 27 evidence | 899x900 | mouse | **PASS** | [S07-899x900-1-long-name.png](screenshots/S07-899x900-1-long-name.png), [S07-899x900-2-after-load-more-evidence.png](screenshots/S07-899x900-2-after-load-more-evidence.png), [S07-899x900-3-inspector-end.png](screenshots/S07-899x900-3-inspector-end.png) |
| S08a-899x900 | screens | Loading | 899x900 | mouse | **PASS** | [S08a-899x900.png](screenshots/S08a-899x900.png) |
| S08b-899x900 | screens | Empty library | 899x900 | mouse | **PASS** | [S08b-899x900.png](screenshots/S08b-899x900.png) |
| S08c-899x900 | screens | No results | 899x900 | mouse | **PASS** | [S08c-899x900.png](screenshots/S08c-899x900.png) |
| S09a-899x900 | screens | HTTP 409 | 899x900 | mouse | **PASS** | [S09a-899x900.png](screenshots/S09a-899x900.png) |
| S09b-899x900 | screens | HTTP 503 | 899x900 | mouse | **PASS** | [S09b-899x900.png](screenshots/S09b-899x900.png) |
| S09c-899x900 | screens | HTTP 413 (detail limit) | 899x900 | mouse | **PASS** | [S09c-899x900.png](screenshots/S09c-899x900.png) |
| S10-899x900 | screens | UNKNOWN + zero packages | 899x900 | mouse | **PASS** | [S10-899x900-1-catalog.png](screenshots/S10-899x900-1-catalog.png), [S10-899x900-2-inspector.png](screenshots/S10-899x900-2-inspector.png) |
| G1-899x900 | geometry | No horizontal clipping or page overflow | 899x900 | - | **PASS** | [S03-899x900.png](screenshots/S03-899x900.png), [S06-899x900.png](screenshots/S06-899x900.png) |
| G2-899x900 | geometry | Inventory and Verification fully visible | 899x900 | - | **PASS** | [S03-899x900.png](screenshots/S03-899x900.png), [S06-899x900.png](screenshots/S06-899x900.png) |
| G3-899x900 | geometry | Long names and summaries wrap | 899x900 | - | **PASS** | [S07-899x900-1-long-name.png](screenshots/S07-899x900-1-long-name.png) |
| G4-899x900 | geometry | All Inspector content reachable | 899x900 | - | **PASS** | [S07-899x900-3-inspector-end.png](screenshots/S07-899x900-3-inspector-end.png) |
| G5-899x900 | geometry | Breakpoint layout | 899x900 | - | **PASS** | [S06-899x900.png](screenshots/S06-899x900.png) |
| G6-899x900 | geometry | Click target size | 899x900 | - | **PASS** | [S03-899x900.png](screenshots/S03-899x900.png), [S06-899x900.png](screenshots/S06-899x900.png) |
| G7-899x900 | geometry | No hidden or overlapping elements | 899x900 | - | **PASS** | [S03-899x900.png](screenshots/S03-899x900.png), [S06-899x900.png](screenshots/S06-899x900.png) |
| S01-390x844 | screens | Library Home | 390x844 | touch emulation (tap) | **PASS** | [S01-390x844.png](screenshots/S01-390x844.png) |
| S02-390x844 | screens | Category Browser | 390x844 | touch emulation (tap) | **PASS** | [S02-390x844.png](screenshots/S02-390x844.png) |
| S03-390x844 | screens | Catalog Grid / Comfortable | 390x844 | touch emulation (tap) | **PASS** | [S03-390x844.png](screenshots/S03-390x844.png) |
| S04-390x844 | screens | Catalog Grid / Dense | 390x844 | touch emulation (tap) | **PASS** | [S04-390x844.png](screenshots/S04-390x844.png) |
| S05-390x844 | screens | Compact List | 390x844 | touch emulation (tap) | **PASS** | [S05-390x844.png](screenshots/S05-390x844.png) |
| S06-390x844 | screens | Catalog + selected Inspector | 390x844 | touch emulation (tap) | **PASS** | [S06-390x844.png](screenshots/S06-390x844.png) |
| S07-390x844 | screens | Inspector: long name, 3 versions, claims, 27 evidence | 390x844 | touch emulation (tap) | **PASS** | [S07-390x844-1-long-name.png](screenshots/S07-390x844-1-long-name.png), [S07-390x844-2-after-load-more-evidence.png](screenshots/S07-390x844-2-after-load-more-evidence.png), [S07-390x844-3-inspector-end.png](screenshots/S07-390x844-3-inspector-end.png) |
| S08a-390x844 | screens | Loading | 390x844 | touch emulation (tap) | **PASS** | [S08a-390x844.png](screenshots/S08a-390x844.png) |
| S08b-390x844 | screens | Empty library | 390x844 | touch emulation (tap) | **PASS** | [S08b-390x844.png](screenshots/S08b-390x844.png) |
| S08c-390x844 | screens | No results | 390x844 | touch emulation (tap) | **PASS** | [S08c-390x844.png](screenshots/S08c-390x844.png) |
| S09a-390x844 | screens | HTTP 409 | 390x844 | touch emulation (tap) | **PASS** | [S09a-390x844.png](screenshots/S09a-390x844.png) |
| S09b-390x844 | screens | HTTP 503 | 390x844 | touch emulation (tap) | **PASS** | [S09b-390x844.png](screenshots/S09b-390x844.png) |
| S09c-390x844 | screens | HTTP 413 (detail limit) | 390x844 | touch emulation (tap) | **PASS** | [S09c-390x844.png](screenshots/S09c-390x844.png) |
| S10-390x844 | screens | UNKNOWN + zero packages | 390x844 | touch emulation (tap) | **PASS** | [S10-390x844-1-catalog.png](screenshots/S10-390x844-1-catalog.png), [S10-390x844-2-inspector.png](screenshots/S10-390x844-2-inspector.png) |
| G1-390x844 | geometry | No horizontal clipping or page overflow | 390x844 | - | **PASS** | [S03-390x844.png](screenshots/S03-390x844.png), [S06-390x844.png](screenshots/S06-390x844.png) |
| G2-390x844 | geometry | Inventory and Verification fully visible | 390x844 | - | **PASS** | [S03-390x844.png](screenshots/S03-390x844.png), [S06-390x844.png](screenshots/S06-390x844.png) |
| G3-390x844 | geometry | Long names and summaries wrap | 390x844 | - | **PASS** | [S07-390x844-1-long-name.png](screenshots/S07-390x844-1-long-name.png) |
| G4-390x844 | geometry | All Inspector content reachable | 390x844 | - | **PASS** | [S07-390x844-3-inspector-end.png](screenshots/S07-390x844-3-inspector-end.png) |
| G5-390x844 | geometry | Breakpoint layout | 390x844 | - | **PASS** | [S06-390x844.png](screenshots/S06-390x844.png) |
| G6-390x844 | geometry | Click target size | 390x844 | - | **PASS** | [S03-390x844.png](screenshots/S03-390x844.png), [S06-390x844.png](screenshots/S06-390x844.png) |
| G7-390x844 | geometry | No hidden or overlapping elements | 390x844 | - | **PASS** | [S03-390x844.png](screenshots/S03-390x844.png), [S06-390x844.png](screenshots/S06-390x844.png) |
| I01a-1500x900 | interaction | Home → Category → Tool → Inspector | 1500x900 | mouse | **PASS** | [I01-1500x900-1-home.png](screenshots/I01-1500x900-1-home.png), [I01-1500x900-2-category-before-select.png](screenshots/I01-1500x900-2-category-before-select.png), [I01-1500x900-3-inspector.png](screenshots/I01-1500x900-3-inspector.png) |
| I01b-1500x900 | interaction | Inspector → Back returns to the tool | 1500x900 | mouse | **PASS** | [I01-1500x900-4-deep-in-inspector.png](screenshots/I01-1500x900-4-deep-in-inspector.png), [I01-1500x900-5-after-back.png](screenshots/I01-1500x900-5-after-back.png), [I01-flow-1500x900.webm](recordings/I01-flow-1500x900.webm) |
| I01a-900x900 | interaction | Home → Category → Tool → Inspector | 900x900 | mouse | **PASS** | [I01-900x900-1-home.png](screenshots/I01-900x900-1-home.png), [I01-900x900-2-category-before-select.png](screenshots/I01-900x900-2-category-before-select.png), [I01-900x900-3-inspector.png](screenshots/I01-900x900-3-inspector.png) |
| I01b-900x900 | interaction | Inspector → Back returns to the tool | 900x900 | mouse | **PASS** | [I01-900x900-4-deep-in-inspector.png](screenshots/I01-900x900-4-deep-in-inspector.png), [I01-900x900-5-after-back.png](screenshots/I01-900x900-5-after-back.png), [I01-flow-900x900.webm](recordings/I01-flow-900x900.webm) |
| I01a-390x844 | interaction | Home → Category → Tool → Inspector | 390x844 | touch | **PASS** | [I01-390x844-1-home.png](screenshots/I01-390x844-1-home.png), [I01-390x844-2-category-before-select.png](screenshots/I01-390x844-2-category-before-select.png), [I01-390x844-3-inspector.png](screenshots/I01-390x844-3-inspector.png) |
| I01b-390x844 | interaction | Inspector → Back returns to the tool | 390x844 | touch | **PASS** | [I01-390x844-4-deep-in-inspector.png](screenshots/I01-390x844-4-deep-in-inspector.png), [I01-390x844-5-after-back.png](screenshots/I01-390x844-5-after-back.png), [I01-flow-390x844.webm](recordings/I01-flow-390x844.webm) |
| I02 | interaction | Grid ↔ Compact keeps the selection | 1500x900 | mouse | **PASS** | [I02-1500x900-1-compact-with-selection.png](screenshots/I02-1500x900-1-compact-with-selection.png), [I02-1500x900-2-grid-with-selection.png](screenshots/I02-1500x900-2-grid-with-selection.png), [I02-I08-1500x900.webm](recordings/I02-I08-1500x900.webm) |
| I03 | interaction | Comfortable ↔ Dense | 1500x900 | mouse | **PASS** | [I03-1500x900-dense.png](screenshots/I03-1500x900-dense.png), [I02-I08-1500x900.webm](recordings/I02-I08-1500x900.webm) |
| I04 | interaction | Search and sort | 1500x900 | mouse+keyboard | **PASS** | [I04-1500x900-1-search-curve.png](screenshots/I04-1500x900-1-search-curve.png), [I04-1500x900-2-sort-category.png](screenshots/I04-1500x900-2-sort-category.png), [I02-I08-1500x900.webm](recordings/I02-I08-1500x900.webm) |
| I05a | interaction | Load next synthetic page | 1500x900 | mouse | **PASS** | [I05-1500x900-end-of-catalog.png](screenshots/I05-1500x900-end-of-catalog.png), [I02-I08-1500x900.webm](recordings/I02-I08-1500x900.webm) |
| I05b | interaction | Focus after Load next page | 1500x900 | mouse | **FAIL** | [I05-1500x900-end-of-catalog.png](screenshots/I05-1500x900-end-of-catalog.png), [I02-I08-1500x900.webm](recordings/I02-I08-1500x900.webm) |
| I06-mouse | interaction | Load more evidence | 1500x900 | mouse | **PASS** | [I06-1500x900-mouse-after-load-more-evidence.png](screenshots/I06-1500x900-mouse-after-load-more-evidence.png), [I02-I08-1500x900.webm](recordings/I02-I08-1500x900.webm) |
| I06-keyboard | interaction | Load more evidence | 1500x900 | keyboard | **PASS** | [I06-1500x900-keyboard-after-load-more-evidence.png](screenshots/I06-1500x900-keyboard-after-load-more-evidence.png), [I02-I08-1500x900.webm](recordings/I02-I08-1500x900.webm) |
| I07 | interaction | Keyboard Tab / Enter / Space / Escape | 1500x900 | keyboard | **PASS** | [I07-1500x900-1-tab-to-first-card.png](screenshots/I07-1500x900-1-tab-to-first-card.png), [I07-1500x900-2-enter-opens-inspector.png](screenshots/I07-1500x900-2-enter-opens-inspector.png), [I07-1500x900-3-escape-closes.png](screenshots/I07-1500x900-3-escape-closes.png) |
| I08 | interaction | Hover, selected and keyboard focus visible and distinct | 1500x900 | mouse+keyboard | **PASS** | [I08-1500x900-1-hover.png](screenshots/I08-1500x900-1-hover.png), [I08-1500x900-2-selected-and-hover.png](screenshots/I08-1500x900-2-selected-and-hover.png), [I08-1500x900-3-keyboard-focus.png](screenshots/I08-1500x900-3-keyboard-focus.png) |
| I09-1500x900 | interaction | Independent Catalog / Inspector scroll | 1500x900 | mouse wheel | **PASS** | [I09-1500x900-both-scrolled.png](screenshots/I09-1500x900-both-scrolled.png), [I09-pane-scroll-1500x900.webm](recordings/I09-pane-scroll-1500x900.webm) |
| I09-1180x820 | interaction | Independent Catalog / Inspector scroll | 1180x820 | mouse wheel | **PASS** | [I09-1180x820-both-scrolled.png](screenshots/I09-1180x820-both-scrolled.png), [I09-pane-scroll-1180x820.webm](recordings/I09-pane-scroll-1180x820.webm) |
| I09-901x900 | interaction | Independent Catalog / Inspector scroll | 901x900 | mouse wheel | **PASS** | [I09-901x900-both-scrolled.png](screenshots/I09-901x900-both-scrolled.png), [I09-pane-scroll-901x900.webm](recordings/I09-pane-scroll-901x900.webm) |
| I10-900x900 | interaction | Document scroll on narrow / low windows | 900x900 | mouse wheel | **PASS** | [I10-900x900-document-end.png](screenshots/I10-900x900-document-end.png) |
| I10-390x844 | interaction | Document scroll on narrow / low windows | 390x844 | touch | **PASS** | [I10-390x844-document-end.png](screenshots/I10-390x844-document-end.png) |
| I10-1180x600 | interaction | Document scroll on narrow / low windows | 1180x600 | mouse wheel | **PASS** | [I10-1180x600-document-end.png](screenshots/I10-1180x600-document-end.png) |
| I10-1500x640 | interaction | Document scroll on narrow / low windows | 1500x640 | mouse wheel | **PASS** | [I10-1500x640-document-end.png](screenshots/I10-1500x640-document-end.png) |
| I11-1500x900 | interaction | Selected card stays visible after the Inspector opens | 1500x900 | mouse | **FAIL** | [I11-1500x900-1-before-select.png](screenshots/I11-1500x900-1-before-select.png), [I11-1500x900-2-after-select.png](screenshots/I11-1500x900-2-after-select.png) |
| I11-1180x820 | interaction | Selected card stays visible after the Inspector opens | 1180x820 | mouse | **FAIL** | [I11-1180x820-1-before-select.png](screenshots/I11-1180x820-1-before-select.png), [I11-1180x820-2-after-select.png](screenshots/I11-1180x820-2-after-select.png) |
| I11-901x900 | interaction | Selected card stays visible after the Inspector opens | 901x900 | mouse | **FAIL** | [I11-901x900-1-before-select.png](screenshots/I11-901x900-1-before-select.png), [I11-901x900-2-after-select.png](screenshots/I11-901x900-2-after-select.png) |
| S07X-1500x900 | supplementary | Inspector with long unbroken versions, claims and evidence (harness-injected) | 1500x900 | mouse | **PASS** | [S07X-1500x900-1.png](screenshots/S07X-1500x900-1.png), [S07X-1500x900-2.png](screenshots/S07X-1500x900-2.png), [S07X-1500x900-3.png](screenshots/S07X-1500x900-3.png) |
| S07X-900x900 | supplementary | Inspector with long unbroken versions, claims and evidence (harness-injected) | 900x900 | mouse | **PASS** | [S07X-900x900-1.png](screenshots/S07X-900x900-1.png), [S07X-900x900-2.png](screenshots/S07X-900x900-2.png), [S07X-900x900-3.png](screenshots/S07X-900x900-3.png) |
| S07X-390x844 | supplementary | Inspector with long unbroken versions, claims and evidence (harness-injected) | 390x844 | touch | **PASS** | [S07X-390x844-1.png](screenshots/S07X-390x844-1.png), [S07X-390x844-2.png](screenshots/S07X-390x844-2.png), [S07X-390x844-3.png](screenshots/S07X-390x844-3.png) |
| X-swipe | limits | Real touch swipe / momentum scrolling | - | - | **BLOCKED** | — |
| X-screen-reader | limits | Screen-reader output (aria-live announcements) | - | - | **BLOCKED** | — |
| X-other-browsers | limits | Firefox, Safari, Windows Edge | - | - | **NOT RUN** | — |
| X-light-scheme | limits | Light colour scheme | - | - | **NOT RUN** | — |
| X-real-data | limits | Registry API, real tools, Maya runtime | - | - | **NOT RUN** | — |
