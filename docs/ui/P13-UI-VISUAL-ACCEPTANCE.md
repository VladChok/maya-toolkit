# P13 UI Visual Acceptance v0.1

**Decision:** SOURCE/DOM REVIEW COMPLETE — VISUAL ACCEPTANCE BLOCKED  
**Review date:** 2026-10-10 (Asia/Krasnoyarsk)  
**Product source:** `VladChok/maya-toolkit`, `codex/p13-registry-browser@d647a5b5557f291086f5d7dfd941bec0f440fe43`.  
**Environment:** remote GitHub source and test-code inspection. Local workspace process failed before launch with `helper_unknown_error: setup refresh had errors`; the computer/browser session failed with `trusted Node process exited unexpectedly; kernel reset`. No P13 page was run in this review. Browser and OS for a new P13 visual session: **not available**.  
**Historical runtime evidence:** [P13 integration report](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/docs/ui/P13-REGISTRY-BROWSER-INTEGRATION.md) reports Playwright 1.56 / Chromium 141, 17/17 tests against a local C.2 server and synthetic Registry v1. This is a report and inspected test code, not a rerun by this reviewer. No live Registry or Maya was used.

## Evidence boundary

The inspected [page](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry.html), [renderer](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry-app.js), [layout CSS](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/registry.css), [tokens](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/tokens.css), [browser tests](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/tests/test_toolvault_registry_browser.py), and [P12 adapter](https://github.com/VladChok/maya-toolkit/blob/d647a5b5557f291086f5d7dfd941bec0f440fe43/toolvault/ui/browser/adapters/registry/request-controller.js) support a source-level assessment. The browser test file describes optional screenshots via `TOOLVAULT_SCREENSHOT_DIR`, stored outside the repository. The integration report says screenshots were made but not published. Friday confirmed there is no accessible P13 URL or published verified screenshot. **No screenshot is attached to this review.** DOM assertions and test reports do not establish visual appearance, text clipping, contrast, hit target size, panel scroll experience, or aesthetic acceptance.

`IMPLEMENTED ≠ SOURCE REVIEWED ≠ REPORTED BROWSER TESTED ≠ VISUALLY ACCEPTED`.

## Required viewport matrix

| Viewport | Required states | Current evidence | Visual result |
| --- | --- | --- | --- |
| 1500 × 900 | Catalog, category/search/sort, selected Inspector, evidence | CSS defines two columns above 900 px; historical tests default to 1280 × 900. No image at 1500. | **BLOCKED** |
| 1180 × 820 | Catalog and Inspector; long names, claims, evidence | CSS defines two columns. No image or 1180 px visual run. | **BLOCKED** |
| 900 × 900 | One-column breakpoint and Inspector order | `@media (max-width: 900px)` is source-reviewed; no 900 px screenshot. | **BLOCKED** |
| 390 × 844 | Catalog → Inspector, focus/scroll, overflow | Test B16 asserts one-column geometry, no document horizontal scroll, focus on Inspector title at 390 × 844. No image. | **BLOCKED** |

The 390 px geometry result is a **reported test assertion**, not a screenshot review. Text truncation and visual panel order remain unproven at every requested width.

## Interaction and state matrix

| State / action | Source or reported browser-test evidence | Review result |
| --- | --- | --- |
| Open → browse → click → inspect | The page loads Catalog and Inspector; a row button selects a family. B01/B07 cover load and click in Chromium. | SOURCE REVIEWED; historical TEST PASS; visual BLOCKED |
| Search/category/sort | Native controls call server-backed P12 controller; 150 ms search debounce. B04–B06, B14 cover behavior. | SOURCE REVIEWED; historical TEST PASS; visual BLOCKED |
| Inventory and Verification | Separate chips copy exact Registry enums; evidence grade is separate. B02 asserts all values and no installed claim. | SOURCE REVIEWED; historical TEST PASS; visual BLOCKED |
| Empty Registry / no match / loading | Distinct copy, `aria-busy`, reserved pane height. B03–B04. | SOURCE REVIEWED; historical TEST PASS; visual BLOCKED |
| Zero / multiple packages; UNKNOWN | Zero-package copy explicitly disclaims an installation conclusion; B07 covers 0 and 2 packages and Unknown. | SOURCE REVIEWED; historical TEST PASS; visual BLOCKED |
| Evidence continuation | Family-scoped, initial 20 → 21; focus moves to first new record. B08 excludes package-scoped rows. | SOURCE REVIEWED; historical TEST PASS; visual BLOCKED |
| 503, 409, 413 | B09/B10 real stale responses, B11 real unavailable response and retry, B12 real detail bound. | SOURCE REVIEWED; historical TEST PASS; visual BLOCKED |
| Keyboard and focus | Arrows/Home/End/Enter/Space, `focus-visible`; B15. B16 checks focus transfer on narrow screens. Inspector is a persistent pane, so there is no close/focus-return action. | SOURCE REVIEWED; historical TEST PASS; screen-reader and visual focus BLOCKED |
| Mouse target and scrolling | Rows and actions have CSS minimum heights; no measured pointer target rectangles or actual scroll video/image. | SOURCE REVIEWED; UX quality NOT PROVEN |
| Horizontal overflow / clipping | B16 checks document width only at 390 px; no other requested viewport or screenshot. | 390 px geometry REPORTED PASS; visual BLOCKED |

B13's 404/400/414 response checks are **intercepted HTTP responses**, not real server-path integration. The test suite uses synthetic Registry v1 files; none of its tool names or claims represent the user's library.

## Capture protocol for Friday's requested evidence

Run the exact P13 commit with synthetic Registry only, record browser name/version, OS, viewport, date, Registry fixture and revision, state, and screenshot filename. Capture full-page plus visible-viewport images for the four sizes, including ordinary multi-family catalog, empty Registry, no-match, zero and multiple packages, UNKNOWN, evidence before/after continuation, and 503/409/413. At 390 px, inspect where the click lands, whether Inspector is visible without confusing scroll, and the way back to Catalog. Measure document and pane `scrollWidth/clientWidth`; inspect long text and focus outlines in the images. Keep synthetic-data labels and omit tokens/private paths. A reviewer then records PASS/FAIL per image and interaction.

## Decision

**Visual acceptance BLOCKED.** No design-token approval or production rollout follows from this source review. Friday will request the missing visual artifacts from Maya Architect. The minimum next review step is to inspect those exact-version screenshots and repeat any unclear interaction in a running P13 page.
