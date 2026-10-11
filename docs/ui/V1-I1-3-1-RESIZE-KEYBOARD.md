# V1-I1.3.1 — Resize & Keyboard Hardening Report

**Status:** BOUNDED CORRECTION / BROWSER TESTED (Chromium 141, synthetic Registry v1) / READY FOR FRIDAY REVIEW / NOT MERGED / NOT PRODUCTION READY
**Branch:** `codex/toolvault-v1-i1-3-1-resize-keyboard` from V1-I1.3 `7b5d94d73268c1f411605694866b853e41239b7a`
**Source review:** `docs/ui/V1-I1.3-A1-INDEPENDENT-VISUAL-ACCEPTANCE.md` @ `47bf36a` (A1.3-02)
**Evidence:** [`handoffs/v1-i1-3-1-hardening-evidence/`](../../handoffs/v1-i1-3-1-hardening-evidence/README.md)

## A1.3-02: before and after

Scenario: family-020 (a card 821 px tall) is selected in split mode at 901×900. The Catalog is the active region. The window is then resized.

| Step | 7b5d94d: selected card top | I1.3.1: selected card top / bottom (viewport 900) |
| --- | --- | --- |
| 901→900 (document mode) | **−204 px** (leading edge hidden) | 8 / 829 px, fully visible |
| 900→899 | not checked | 8 / 829 px, fully visible |
| →901→900→1180×600→1500 (test r01) | not checked | placed correctly at every step (in its pane in split mode, in the viewport in document mode) |

Rule: if the selected card was visible before a resize, it is revealed again in the new layout. It is shown fully if it fits; otherwise its leading edge is shown. In split mode its owner is the Catalog pane.

In document mode the rule applies **only while the Catalog is the active region**. If the Inspector is active, its reading anchor is kept and the page does not jump to the card. R-inspector-active, 901→900: the anchor ("Family id") is at 133 px, under the Inspector heading at 130 px. Focus stays on `h2#inspector-title`.

## Second defect found by the new checks

**Shift+Tab onto a tall card in document mode left its leading edge at −11 px** (K-backward-900x900). The I1.3 `focusin` safety net was limited to split mode.

It now also applies in document mode, Catalog view only, for keyboard or programmatic focus. Pointer focus is still excluded. Elements inside a sticky heading are skipped because they are always visible.

k05 asserts that every step of both routes is visible. It fails on the previous JS and passes now.

## Diff

| File | Change |
| --- | --- |
| `toolvault/ui/registry-app.js` | The resize handler reveals the selected card according to the active region, as described above. The focused element's leading edge is kept in its own scroll owner, except for controls in sticky headings. The `focusin` safety net is extended to document mode. |
| `tests/test_toolvault_registry_scroll_v131.py` | New: k01–k05 (keyboard routes), r01–r02 (resize series). |
| `handoffs/v1-i1-3-1-hardening-evidence/` | Capture script, `hardening-matrix.json`, 53 PNG, 9 WebM, README. |

Unchanged:

- `registry.html` and `registry.css`;
- P12, Registry API and backend, `tokens.css`;
- Inspector content, icons, taxonomy, M1 Back rules, revision/cursor, read-only, `main`.

No I1.2 work.

## Keyboard routes (Playwright, exact)

Routes and outcome:

- Every step records the active element, region, owner, bounds, visibility, `selectedFamily`, scroll offsets and direction (in the matrix).
- No step lands under a sticky heading or outside its owner.
- No focus trap: forward Tab leaves the document, and Shift+Tab reaches the header.

| Viewport | Mode | Tab (forward) | Shift+Tab (backward) |
| --- | --- | --- | --- |
| 1500×900, 1180×820, 901×900 | split | selected card → `catalog-more` → `evidence-more` → leaves document | `evidence-more` → `catalog-more` → selected card → density → layout-compact → layout-grid → sort → category → search → `nav-catalog` (header) |
| 900×900, 390×844 | document | `inspector-title` → `inspector-back` → `evidence-more` → leaves document | `evidence-more` → `inspector-back` → `catalog-more` → selected card → … → search → `nav-catalog` |

Arrow, Home and End keys over tall cards never leave focus under the sticky heading (k04).

## Other checks rerun (all PASS)

| Area | Checks |
| --- | --- |
| D1H | 1500, 1180, 901 |
| Independent scroll | ×3; document scroll stays 0 |
| D2 focus transfer | pointer, Enter and compact-dense at each wide width |
| Evidence | Load More by pointer and Enter |
| M1 Back | ordinary origin at 390 and 900; partial origin; tall card at 390×240 |
| Recovery | 409 stale → Reload; 503 |
| Low-height fallback | 1180×600, 1500×640 |
| Containment | at 3 widths |
| Transitions | 900→899→901→1180→1500→1180×600→1180×820 |

## Tests

| Suite | PASS | FAIL | BLOCKED | NOT RUN / SKIP |
| --- | --- | --- | --- | --- |
| P12 JS | 46 | 0 | 0 | 0 |
| Browser: static + B + M1 + L + S + v131 | 76 | 0 | 0 | 0 |
| v131 new (k01–k05, r01–r02) | 7 | 0 | 0 | 0 |
| Soak B + M1 + L + S + v131, 5× | 315 / 315 | 0 | 0 | 0 |
| Full Python suite (234 run) | 202 | 0 | 0 | 32 SKIP (Windows-only, as on baseline) |
| Evidence capture (`hardening-matrix.json`) | 41 | 0 | 2 | 3 |

Note: one full-suite run had one failure in the C.2 test `test_all_routes_zero_package_and_private_data` (`open_pins` 1 != 0). It is a timing race in a test outside the write-set; the test touches no UI file. On rerun it passed 3× on this branch and 3× on the baseline, and the full suite passed: 234 run, 0 failures.

Negative controls:

- r01 fails on the 7b5d94d JS with top −204 px, reproducing A1.3-02.
- k05 fails on the JS without the document-mode safety net.

## Remaining limitations

- BLOCKED: real swipe/momentum in panes; screen reader.
- NOT RUN: real browser zoom, Firefox/Safari/Edge, live Registry.
- In document mode with the Inspector active, the selected card is intentionally not pulled into view on resize (Inspector reading anchor has priority).
- A1 P2 items (A1-02, A1-03, A1-04, A1-07) remain out of scope.
- Visual acceptance belongs to the UI Architect. Production readiness is not claimed.
