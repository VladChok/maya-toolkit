# V1-I1.3 — Independent Pane Scroll & Context Report

**Status:** IMPLEMENTED / BROWSER TESTED (Chromium 141, synthetic Registry v1) / READY FOR FRIDAY REVIEW / NOT MERGED / NOT PRODUCTION READY
**Branch:** `codex/toolvault-v1-i1-3-scroll-context` from V1-I1.1 `dc68319c7fd54e673707da1851f204fb7552fee5`
**Source of truth:**
- [A1 review @ 37b3e75](https://github.com/VladChok/maya-toolkit/blob/37b3e75dbba453b5f7eae99932ecfa61dc9161d7/docs/ui/V1-I1-1-A1-VISUAL-ACCEPTANCE-REPORT.md) (D1H, §9)
- [R2.1 @ 6fd4fea](https://github.com/VladChok/maya-toolkit/blob/6fd4fea8b98cec8214cc573d3608f4d71f95b3d8/docs/ui/P13-UI2-B-UX-REMEDIATION-SPECIFICATION.md)

**Evidence:** [`handoffs/v1-i1-3-scroll-evidence/`](../../handoffs/v1-i1-3-scroll-evidence/README.md)

## D1H: before and after

| Width | I1.1 (dc68319): Inspector heading top, comfortable / dense | I1.3: Inspector heading top | I1.3: selected card in the Catalog pane |
| --- | --- | --- | --- |
| 1500×900 | −5,364 / −4,078 px (above the viewport) | 186 px (visible) | Fully inside the pane in all 4 layout × density combinations |
| 1180×820 | −6,825 / −5,349 px | 241 px | Fully inside, 4 / 4 |
| 901×900 | −9,764 / −8,133 px | 241 px | Fully inside, 4 / 4 |

At every one of the 12 deep-selection cases (card 30 of 30; Grid/Compact × Comfortable/Dense), all of the following hold:

- the document scroll is 0;
- the Inspector pane opens at scrollTop 0, with the sticky heading naming the family ("Tool 029 · family-029");
- focus stays on the selected card (M1 wide behaviour).

## Diff

| File | Change |
| --- | --- |
| `toolvault/ui/registry.css` | Split block `@media (min-width: 901px) and (min-height: 650px)` on `body.view-catalog`: the page is 100dvh, header and status bar keep their natural height, and the workspace takes the rest. Each pane has `overflow: auto`, `overscroll-behavior: contain` and `overflow-anchor: none`. Only the pane headings stick (Catalog heading, Inspector heading with Back and identity); the Catalog toolbar scrolls. Identity line style. Compact rows beside the Inspector at 901–1100 px stack their status column (they were too narrow to read). |
| `toolvault/ui/registry-app.js` | `owner(region)` returns the scroll owner and its effective interval. In split mode that is the Catalog or Inspector pane below its sticky heading; otherwise it is the document (M1). Selection, D1 reveal, D2 pagination, Load-next end target, evidence reveal, Layout/Density reveal, arrow-key navigation and resize all use it. Per-pane anchors are stored as ids and offsets, captured on scroll (capture phase) and after render, and frozen during resize, then restored in the new owners: both panes in split mode, the active region in document mode. `scroll-padding-top` is measured from the sticky headings, so native focus scrolling never parks focus under them. A `focusin` safety net (keyboard/programmatic focus only) applies the D1 placement rule. The Inspector scroll resets to its start on a new selection. The identity line is rendered. |
| `toolvault/ui/registry.html` | `#inspector-identity` inside the sticky Inspector heading. |
| `tests/test_toolvault_registry_library_v1.py` | D1/D2 placement measured against the actual scroll owner (Catalog pane below its heading in split mode), not the viewport; L07 also checks the Catalog pane does not jump. |
| `tests/test_toolvault_registry_scroll_v13.py` | New: S01–S09. |

Unchanged: P12, Registry API/backend, P10, `tokens.css`, the static allow-list, Inspector content (I1.2), icons, taxonomy, performance, Maya runtime and `main`. No new API, path or request.

## Mandatory acceptance

| Requirement | Result | Evidence |
| --- | --- | --- |
| Card and Inspector heading visible together at 1500/1180/901, Grid/Compact × Comfortable/Dense | PASS 12 / 12 | `A-*`, S01 |
| Selected card fully visible if it fits in the Catalog pane | PASS (top-aligned when taller, as specified) | `A-*`, L06, S01 |
| Catalog scroll does not move the Inspector and vice versa | PASS at 3 widths; no chaining past the Inspector end; document stays at 0 | `B-*`, S02 |
| D2 focuses the first new card without selecting it | PASS: pointer/Enter/Space × 3 widths plus Compact/Dense; Inspector scroll unchanged | `C-*`, S03, L09, L10 |
| Back keeps M1 rules | PASS: ordinary 120.5→120.5 px (390), 54.9→54.9 px (900); partial origin 1,018 px → fully visible at 113 px; tall card top-aligned at 15.9 px (390×240) | `E-back-*`, M02/M03/M05/M06 |
| 409/503, New evidence, pagination, keyboard do not regress | PASS | `H-409/503-split`, `D-evidence-*`, `I-keyboard`, B/M1/L suites |
| No focus traps, hidden content or horizontal clipping | PASS | `I-keyboard`, `J-*`, S05, S09, L16, M01 |
| 899/900/901 and resize transitions | PASS: 901→900→899→901→1180→1500→1180×600→1180×820, correct mode at every step, selection kept, focus never on body | `F-transitions`, S06 |
| Low windows use document scrolling (M1/I1.1) | PASS 1180×600, 1500×640 | `G-low-*`, S07 |
| Loading and generic-error states (A1-06) | PASS at all six widths (generic HTTP 500 is intercepted) | `H-*-loading-error` |

## Tests

| Suite | PASS | FAIL | BLOCKED | NOT RUN / SKIP |
| --- | --- | --- | --- | --- |
| P12 JS | 46 | 0 | 0 | 0 |
| Static + page safety | 13 | 0 | 0 | 0 |
| P13 browser B01–B17 | 17 | 0 | 0 | 0 |
| M1 browser M01–M14 | 14 | 0 | 0 | 0 |
| V1-I1.1 browser L01–L16 | 16 | 0 | 0 | 0 |
| V1-I1.3 browser S01–S09 (new) | 9 | 0 | 0 | 0 |
| Full Python suite (227 run) | 195 | 0 | 0 | 32 SKIP (Windows-only, as on baseline) |
| Soak B + M1 + L + S, 5× (before the final CSS fix) + 3× (after) | 448 / 448 | 0 | 0 | 0 |
| Evidence capture (`scroll-matrix.json`) | 48 | 0 | 2 | 3 |

## Defects found and fixed during this slice

1. **Focus parked under the sticky heading.** Native focus scrolling (arrow keys, focus after 409 Reload) put a card's top under the sticky pane heading (y=197 and 172 against a pane top of 338 and 284). Fixed with measured `scroll-padding-top`, D1-rule arrow navigation, and a keyboard/programmatic `focusin` safety net.
2. **Pointer focus cancelled the Layout reveal.** The safety net first undid the reveal of the selected card after a Layout click (the clicked toggle was re-revealed). Pointer-initiated focus is now excluded, once per press.
3. **Unreadable Compact rows at 901–1100 px beside the Inspector** (mid-word breaks in a narrow text column). The status column now stacks.

The harness also had errors (state delay reset, an "ordinary" Back origin that was actually partial at 900 px). These were corrected before the final capture. All three product fixes are covered by tests: S05, S08, L07, and `A-901x900-compact-*` visually.

## Remaining limitations

- Real swipe/momentum in panes and screen reader are BLOCKED. Real 200 % zoom, Firefox/Safari/Edge and a live Registry are NOT RUN.
- In the low-height fallback (<650 px) the Inspector heading is not kept beside a deep card. This is by specification (document scrolling).
- A1 P2 items are not addressed here: tall-row stretch (A1-02), mobile toolbar fold (A1-03), authority/ID weight (A1-04), Load-next cost with large loaded lists (A1-07).
- The toolbar scrolls inside the Catalog pane. Reaching it can move a deep selection off screen; per E2 that selection is then not pulled back (focus stays on the control).
- Visual acceptance belongs to the UI Architect (A1 replay). Production readiness is not claimed.
