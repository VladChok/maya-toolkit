# P13.UI-E1 — Visual Evidence Pack (P13 Registry Browser)

**Purpose:** real Chromium screenshots of the P13 Registry browser so that the UI Architect can run an independent visual acceptance without a local setup.

**This pack does not claim visual acceptance.** Status: EVIDENCE CAPTURED / VISUAL ACCEPTANCE NOT PROVEN.

| | |
| --- | --- |
| Source | `codex/p13-registry-browser` @ `d647a5b5557f291086f5d7dfd941bec0f440fe43` (product files unchanged in this branch) |
| Evidence branch | `review/p13-ui-visual-evidence` — adds only `handoffs/p13-ui-visual-evidence/` |
| Browser | Playwright 1.56.0, Chromium 141.0.7390.37 (same environment as the 17/17 P13 browser tests), Linux, device scale factor 1, light scheme |
| Server | real C.2 `make_server(provider="registry")` on 127.0.0.1 with the test-only switchable store from the P13 browser tests |
| Data | synthetic Registry v1 files built with repository test helpers; no user library, no Maya runtime, no live intake |
| Images | real viewport screenshots (`full_page=False`), no mock-ups or retouching; pointer moved to (0,0) before each capture |
| Integrity | SHA-256 per PNG in [`manifest.json`](manifest.json) |

## Frames

All 10 frames: **CAPTURED**. Each state was asserted in the page before capture (see `steps` in the manifest).

| # | File | Size | State | Registry | View |
| --- | --- | --- | --- | --- | --- |
| 01 | `01-desktop-catalog.png` | 1500 × 900 | Catalog, 4 families, nothing selected | capture collection | [open](https://github.com/VladChok/maya-toolkit/blob/review/p13-ui-visual-evidence/handoffs/p13-ui-visual-evidence/screenshots/01-desktop-catalog.png) |
| 02 | `02-desktop-inspector.png` | 1500 × 900 | Tool 000 selected: 2 registered packages + family evidence (page scrolled to the packages section) | capture collection | [open](https://github.com/VladChok/maya-toolkit/blob/review/p13-ui-visual-evidence/handoffs/p13-ui-visual-evidence/screenshots/02-desktop-inspector.png) |
| 03 | `03-laptop.png` | 1180 × 820 | Catalog + Inspector, Tool 003 (METADATA_RECORDED / VERIFIED) | capture collection | [open](https://github.com/VladChok/maya-toolkit/blob/review/p13-ui-visual-evidence/handoffs/p13-ui-visual-evidence/screenshots/03-laptop.png) |
| 04 | `04-tablet.png` | 900 × 900 | Single-column breakpoint, Tool 001 selected, top of page | capture collection | [open](https://github.com/VladChok/maya-toolkit/blob/review/p13-ui-visual-evidence/handoffs/p13-ui-visual-evidence/screenshots/04-tablet.png) |
| 05 | `05-mobile.png` | 390 × 844 | Catalog | capture collection | [open](https://github.com/VladChok/maya-toolkit/blob/review/p13-ui-visual-evidence/handoffs/p13-ui-visual-evidence/screenshots/05-mobile.png) |
| 06 | `06-mobile-inspector.png` | 390 × 844 | Tool 001 tapped; focus moved to the Inspector heading | capture collection | [open](https://github.com/VladChok/maya-toolkit/blob/review/p13-ui-visual-evidence/handoffs/p13-ui-visual-evidence/screenshots/06-mobile-inspector.png) |
| 07 | `07-empty.png` | 1500 × 900 | Empty Registry (candidate-only, 0 families) | empty | [open](https://github.com/VladChok/maya-toolkit/blob/review/p13-ui-visual-evidence/handoffs/p13-ui-visual-evidence/screenshots/07-empty.png) |
| 08 | `08-unavailable-503.png` | 1500 × 900 | Registry file missing → real HTTP 503 `catalog_unavailable` | missing file | [open](https://github.com/VladChok/maya-toolkit/blob/review/p13-ui-visual-evidence/handoffs/p13-ui-visual-evidence/screenshots/08-unavailable-503.png) |
| 09 | `09-stale-409.png` | 1500 × 900 | Revision switched during pagination → real HTTP 409 `stale_cursor`, before reload | 35 → 36 families | [open](https://github.com/VladChok/maya-toolkit/blob/review/p13-ui-visual-evidence/handoffs/p13-ui-visual-evidence/screenshots/09-stale-409.png) |
| 10 | `10-evidence-pagination.png` | 1500 × 900 | Tool 000 evidence after "Load more": 21 of 21; focus on record 21 | capture collection | [open](https://github.com/VladChok/maya-toolkit/blob/review/p13-ui-visual-evidence/handoffs/p13-ui-visual-evidence/screenshots/10-evidence-pagination.png) |

Folder: <https://github.com/VladChok/maya-toolkit/tree/review/p13-ui-visual-evidence/handoffs/p13-ui-visual-evidence>

**Capture collection:** the P13 browser-test "main" collection (4 families covering all 4 Inventory and all 4 Verification values, 21 family evidence records on family-000, 2 packages on family-001, 3 package-scoped evidence records) plus 2 packages added on family-000, so that one family shows packages and evidence together. This addition is documented in `capture.py` and the manifest.

## Reproduce

From the repository root at this branch, with Playwright and Chromium installed:

```
PYTHONDONTWRITEBYTECODE=1 python3 handoffs/p13-ui-visual-evidence/capture.py
```

The script rewrites `screenshots/` and `manifest.json`; a frame whose state cannot be reached is written as BLOCKED with its reason, never substituted. Determinism check: across two runs 9 of 10 PNGs were byte-identical; `03-laptop.png` differed only in one 250 × 1 px anti-aliasing row at the bottom edge of a status chip (same content and state).

## Capture notes

- The first capture of frame 03 showed a hover highlight on Tool 001 (the pointer stayed where Tool 003 had been clicked before the page scrolled). It was recaptured with the pointer moved away. The original frame is not kept.
- Frames 02 and 10 are scrolled to the section they document; the header is out of view there.

## Observations for the UI Architect (not fixed — outside this task)

1. Hover and selected rows use the same background, so a hovered row looks selected (the cause of the first frame-03 artifact).
2. At 900 and 390 px the "Read-only …" badge keeps a 999 px radius while wrapping, forming an irregular bubble (frames 04, 05).
3. On HTTP 503 the same error text appears twice: in the categories hint and in the catalog state (frame 08).
4. After "Load more evidence" focus moves to record 21, but no focus ring is visible in the capture, because programmatic focus after a mouse click does not match `:focus-visible` (frame 10).
5. When the Inspector is long, the left column ends early and leaves a large empty area (frames 02, 10).
6. Status chips are text-only without color coding, per Friday decision D3 (palette after visual acceptance).

## Limits

Synthetic data only. Real Registry content, other browsers (Firefox, Safari, Edge), Windows rendering, dark scheme, high-DPI and screen readers are not covered. These images support visual review; they are not a visual acceptance.
