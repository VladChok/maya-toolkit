# P13.UI-M1 / Independent Visual Acceptance Report

**Verdict: PASS WITH CONDITIONS — M1 scope only.**  
**Review date:** 2026-10-10 (Asia/Krasnoyarsk). **Reviewer role:** independent UI Architect.  
**Reviewed implementation:** `codex/p13-ui-m1-fix-pass@b6487a1aa6076415e1a3eacdc4060f5ccd9499d2`.  
**Before:** P13 product `d647a5b5557f291086f5d7dfd941bec0f440fe43`, UI2-A evidence `cd4e39a4e673858ce58d0f402c49dc58723d75e9`.  
**Approved specification:** [UI2-B at 6fd4fea8b98cec8214cc573d3608f4d71f95b3d8](https://github.com/VladChok/maya-toolkit/blob/6fd4fea8b98cec8214cc573d3608f4d71f95b3d8/docs/ui/P13-UI2-B-UX-REMEDIATION-SPECIFICATION.md).  
**TAKE=0:** this review adds only this report to a separate review branch. It authorizes neither production readiness nor merge, V1, Registry/P12 changes, live intake or Maya work.

## 1. What was independently inspected

**61 M1 viewport PNGs and six UI2-A before PNGs were actually opened and visually inspected**, listed in §8. M1 pack contains 101 PNGs and 38 WebM recordings; this review does not claim to have opened the other 40 PNGs. No full-page image was used to claim a new acceptance result.

**Videos actually played: none.** A playback-runtime probe returned `trusted Node process exited unexpectedly; kernel reset, rerun your request`. Recording references and measurement associations were inspected through [m1-matrix.json](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/m1-matrix.json); no WebM viewing is claimed. As Friday permits, dynamic results are attributed to the executor's matrix, supported by before/after images and source inspection. This reviewer did not rerun browser, Python or JS tests, and did not operate a live P13 page.

Evidence capture: headless Chromium 141.0.7390.37 / Playwright 1.56.0, Python 3.13, Linux, device scale 1, synthetic Registry v1 only. Light scheme throughout except R1.3 also captured dark. Touch is tap emulation at 390 px; scrolling is wheel. No real user tools, real swipes, installed state or live Registry is evidenced.

### Evidence-to-commit binding

The matrix says `source_head=d647a5b...` and `product_files_uncommitted=true`, because capture preceded the M1 commit. This was not accepted blindly: the UTF-8 content fetched at **b6487a1aa6076415e1a3eacdc4060f5ccd9499d2** was hashed independently and matches all three capture hashes in [README](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/README.md):

| File | Independently calculated SHA-256 | Match |
| --- | --- | --- |
| `toolvault/ui/registry.html` | `29c289b8ed2a9e9c7d742eea6a8e3ba8a3f98a69bb1acd93fb889d7108dbb59d` | PASS |
| `toolvault/ui/registry.css` | `7807cc703e7608231e97e24716d67f2675cab144e08f042cc8bb22589eebbdf6` | PASS |
| `toolvault/ui/registry-app.js` | `54a8ee85fbbe2c44f8af799b43dc5c6331ec43faeaa3c7dbda6a6665180cc33c` | PASS |

This binds the tested frontend bytes to the requested commit. It does not independently reproduce server execution or recompute every screenshot/video hash. Git compare against the original product baseline shows no Registry API, P12 adapter, shared P10 tokens or Floot changes; the product changes are the three Registry UI files plus tests/documentation.

### Executor results, not independent test runs

[m1-report.md](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/m1-report.md) reports UI2-A replay **50 PASS / 3 FAIL**, M1 acceptance **47 PASS / 0 FAIL / 2 BLOCKED / 2 NOT RUN**, browser soak **310/310**, Python **170 PASS / 32 SKIP**, P12 JS **46 PASS**. These numbers are preserved as executor evidence, not re-labelled independent verification. The verdict below comes from the viewed pixels, comparison and qualified measurement review.

## 2. Viewport/content visibility verdict

PASS here means the inspected Catalog/Inspector frames meet M1 content-visibility requirements in this synthetic capture, supported by reported zero clipping. It does not mean every interaction, browser or theme was independently tested.

| Viewport | P0 verdict | Independent image observation | Matrix support |
| --- | --- | --- | --- |
| 1500 × 900 | **PASS** | Unbroken family name, long category IDs and both status labels are inside the Catalog row; long Inspector metadata, package and claim text wrap. | R0.1/R0.2: no clipped/offscreen descendants or horizontal pane scroll. |
| 1180 × 820 | **PASS** | Previously cut name is now multiline; Verification appears on its own complete line. Inspector frames cover identity/status, package, claims, evidence and unavailable fields. | R0.1/R0.2: all-row scan and three detail scroll steps report no clipping. |
| 901 × 900 | **PASS** | Two columns remain dense but readable; long tokens wrap in both panes. No status is hidden at the Catalog edge. | BP-901: wide layout, row focus; R0 containment passes. |
| 900 × 900 | **PASS** | Single-column detail, separate labels and Back control visible; long text remains within the pane. | BP-900 and R0 pass. |
| 899 × 900 | **PASS** | Same narrow layout and Back as 900; no CSS/JS breakpoint mismatch visible. | BP-899 and R0 pass. |
| 390 × 844 | **PASS** | Full wrapped name, Inventory and Verification visible. Inspector frames show long family/category/package/claim/evidence/limitations values and unavailable fields through ordinary vertical continuation. | R0.1/R0.2: zero paneClipped/rowClipped/offscreen/paneScroll; four detail scroll steps. |

Representative before/after: [1180 before](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-1180x820-3-unbroken-name-row.png) → [1180 after](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-1180x820-1-unbroken-row.png); [390 before](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-390x844-3-unbroken-name-row.png) → [390 after](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-390x844-1-unbroken-row.png). Before Verification ran beyond the pane; after it occupies a complete wrapped line. This is a genuine visible correction, not merely a document-width assertion.

Normal viewport clipping at the top/bottom of a vertically scrollable page is not the previous horizontal content-loss defect. Sticky Inspector headings cover already-scrolled content; successive detail images show that content remains reachable. No confirmed irretrievable field clipping appears in the inspected M1 frames.

## 3. P0 / P1 / P2 acceptance matrix

| Priority / UI2-B requirement | Verdict | Independent visual result and evidence source |
| --- | --- | --- |
| P0 R0.1 Catalog containment | **PASS** | Direct image review at all six widths above. Both statuses retain independent labels and full values; UNKNOWN remains explicit. Reported all-60-row measurements support coverage beyond the representative PNG rows. |
| P0 R0.2 Inspector containment | **PASS** | Direct image review of long fields at six widths, with full section coverage at 1180 and 390. Wrapping changes geometry, not Registry values. |
| P1 R1.1 Back discoverability/entry | **PASS** for captured states | [390 entry](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R1-390x844-2-after-select.png) and [deep detail](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R1-390x844-3-deep-in-inspector.png) show a readable “Back to selected family” action in the sticky heading. 900 equivalents agree. Matrix reports Inspector pane top 16 px and a single Back activation. Temporal travel was not watched. |
| P1 R1.2 Context and ordinary row anchor | **PASS** on supplied measurements + visible result | Before/after PNGs show the same family-020, surrounding rows and selected marker. Matrix: 177.1→177.1 px at 390; 238.4→238.4 at 900; zero requests during Back, 60 loaded families retained, focus family-020. Exact pixels/request counts are executor measurements, not independent live readings. |
| P1 partial-origin Friday decision | **PASS** | [Partial-origin return](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R1v-0-partial-origin-back.png) shows the complete selected row including Verification and metadata. Matrix: origin 732.2–949; returned 627.2–844. The changed offset is correct under Friday's explicit full-visibility priority. Ordinary fully visible rows keep ±4 px rule. |
| P1 invalid/changed context fallback | **PASS** for viewed states + matrix | Row-gone PNG shows current one-family list and “selected family is not in the current list”; Back label changes to Catalog. Filter/new-revision/resize images re-anchor current selected row. Matrix supplies focus/identity validation. Taller-than-viewport row is top-aligned; complete visibility is not falsely promised. |
| P1 R1.3 hover/selected/focus | **PASS** light and dark at 1500 | Hover tint differs from selection; only selected row has persistent leading marker. Keyboard outline remains visibly distinct and can coexist with the marker. [Light combined state](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R13-light-4-hover-other-while-selected.png), [dark focus](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R13-dark-6-keyboard-focus-selected.png). |
| P1 R1.4 409/503 recovery focus | **PASS** for depicted destinations + supplied measurements | Keyboard 503 recovery has a visible ring around results text; keyboard 409 recovery has a ring around selected row. Matrix D3→`catalog-state`, D5→family-001; repeat failure→Retry, user-chosen Search focus preserved, 404→detail message, empty→empty-state text. No independent playback/live race test. |
| P1 R1.5 shared 503 explanation | **PASS** | Viewed failure frame contains one detailed top-level 503 message and one “Retry Registry” action. Categories/Catalog have short local state copy, not duplicate HTTP detail. Matrix reports detailCount=1 and one live region with detail; screen-reader announcement itself is BLOCKED. |
| P1 empty / error clarity | **PASS** for captured states | Empty Registry has explicit no-families copy; 409 explains discard/reload; 503 explains unavailability/retry; 404 names missing family and offers retry. State information is readable and distinct from content. |
| P1 loading / busy visual presentation | **BLOCKED** for independent visual acceptance | No loading/busy frame was among the opened PNGs and WebM could not be played. Source contains loading copy/busy lifecycle and matrix records `aria-disabled`, but these do not independently establish the pending-state appearance. |
| P2 R2.2 New evidence boundary | **PASS** | [Pointer append](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/C-mouse-2-after-load-more.png) shows a separate “New evidence” badge and top border above record 21. [Keyboard append](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/C-keyboard-2-after-load-more.png) also retains the focus ring. Multiple append marks only first new record; selected-family change frame has no stray marker, supported by matrix. |
| P2 R2.3 read-only badge | **PASS** for actual captured widths | Viewed 1500/1180 single-line pill remains coherent; 900 uses bounded rectangle; 390 uses its own full-width header row. Meaning and text size remain readable. Equivalent smaller viewports are not actual 200% zoom proof. |
| P2 typography/readability | **PASS** within M1 | Native type sizes and weight hierarchy remain legible; arbitrary-token wrapping is less elegant but exposes full content as required. Long IDs and status enum text remain technical/dense; no new M1 blocker. |
| P2 theme coverage | **PASS** for light and dark row-state frames; **BLOCKED** elsewhere without theme evidence | Dark text, marker and keyboard ring are visibly readable at 1500. Dark recovery, mobile, evidence and loading are not independently covered by these images. This is not final token/palette approval. |
| R2.1 wide long Inspector | **Deferred to V1** | Not scored as M1 FAIL/BLOCKED. Remaining empty left region and unequal pane lengths are already classified by Friday. |

These are independent review judgments with explicit evidence provenance. They do not reproduce the executor's “47 PASS” count or convert the two BLOCKED/two NOT RUN entries into PASS.

## 4. Before / After comparison

| Topic | UI2-A before | M1 after | Decision |
| --- | --- | --- | --- |
| Long unbroken name and Verification | At 1180/390, name pushes row content beyond pane; Verification partially/mostly hidden. | Wrapped name and categories; complete separate status lines. | P0 correction accepted for capture widths. |
| Mobile navigation | Inspector entered by scroll/focus, with no visible return; user manually scrolled back. | Sticky explicit Back; selected family and Catalog position recovered. | Visible control accepted; one-action/no-request result attributed to matrix. |
| State identity | Hovering another row gives two similar selected-looking backgrounds. | Persistent marker on actual selection; hover has no marker; keyboard outline independent. | Accepted in light/dark frames. |
| Recovery focus | Matrix recorded `body` after Retry/Reload. | Visible result/row focus and measured stable destinations. | Recovery destination correction accepted on supplied evidence. |
| Shared 503 | Full error repeated in categories and Catalog, plus generic banner and competing actions. | One detailed recovery block, one primary action, concise local resource labels. | Accepted. |
| Evidence mouse append | Record 21 visible but no visual boundary. | New evidence label/top border, keyboard ring retained. | R2.2 accepted; old pointer `:focus-visible` requirement superseded. |
| Read-only label | Multiline pill squeezed beside mobile title. | Rectangle at narrow widths, own header row at 390. | Accepted. |
| Catalog summaries / category visual navigation | Absent summary and select-based taxonomy. | Remain outside M1. | V1 backlog; not a new M1 failure. |
| Wide Inspector blank gutter | Long Inspector ends far below Catalog. | Still present. | R2.1 deferred; no M1 blocker. |

Before/after fixtures are not byte-identical: M1 adds long Inspector fields/package/claim evidence to family-003 and 25 evidence records to another family. The comparison uses the same failure classes and named scenarios; it does not attribute changed synthetic package counts to UI behavior.

## 5. Conformance and remaining replay FAILs

The approved M1 subset is **R0.1/R0.2, R1.1–R1.5, R2.2/R2.3**. Frontend source and pixels agree with the minimal repair approach: existing Catalog list and nonmodal Inspector remain, Back is a view action, Registry statuses remain independent and unavailable/zero-package fields do not become inferred installation claims. P12/API files are unchanged by the implementation comparison.

Friday's new partial-row decision takes precedence over the original ±4 px position rule. The inspected partial-origin frame meets that decision, while ordinary-row matrix measurements preserve position exactly.

The three replay FAILs are **not M1 blockers**:
- **C3-mouse:** UI2-A tested keyboard-style `:focus-visible` after pointer input. R2.2 explicitly allows another pointer cue; the independently viewed New evidence label meets that criterion.
- **E5 at 1500/1180:** R2.1 wide pane scrolling is deferred to V1. No redesign is required or authorized by this review.

The result does not approve V1 design, the final palette, a card grid or taxonomy, production rollout, live Registry, other browsers or Maya runtime.

## 6. New visual defects and conditions

**No new confirmed P0/P1 M1 defect was found in the 61 inspected M1 PNGs.** No confirmed new P2 blocker was found. This statement covers the opened states only; it is not a claim of a defect-free product.

Conditions attached to acceptance:
1. **Pending-state visual check remains open:** obtain/view loading, busy Retry/Reload and loading-more frames, or play the corresponding recording, to confirm readable copy and stable focused action while waiting. Source/DOM assertions do not close this visual gap.
2. **Dynamic independence remains limited:** navigation/focus/anchor/race outcomes use executor measurements and image endpoints; direct WebM playback or independent live replay has not been performed by this reviewer.
3. **Keep the declared accessibility/platform gaps open:** real swipe/momentum and screen-reader output BLOCKED; other browsers and actual 200% browser zoom NOT RUN. A smaller CSS viewport is not zoom evidence.
4. **Keep acceptance scoped to M1:** dark row states were inspected, not every dark/mobile/error state; final design-token approval and R2.1/V1 are separate decisions.

The conditions are evidence limits and review follow-ups, not instructions to make unauthorized product changes. Friday can accept the bounded M1 visual repairs while retaining these open checks.

## 7. Limitations

- Static published PNG review, no live UI operation or independent test rerun. Videos actually viewed: **0**.
- Renderer/runtime probe failed for WebM; 38 published recordings are available through the matrix but were not played.
- 61 of 101 M1 PNGs opened; not all full-page/zoom-equivalent or mouse/keyboard duplicate frames reviewed.
- Geometry, exact ±4 px anchors, focus node IDs, request counts, color ratios and live-region counts are **executor measurements**. Pixel appearance and readable labels in opened frames are independent visual observations.
- Capture frontend SHA-256 matches requested commit; synthetic server/fixture execution is reported. Live Registry and user library unproven.
- 404-after-reload and failed evidence continuation use intercepted responses; shared 503 and 409 are reported real C.2 synthetic-server paths.
- Dark evidence is limited to row states at 1500; full theme/platform/assistive coverage unavailable.
- No proof of real swipe, screen-reader output, other browsers, zoom, touch momentum or production readiness is inferred from screenshots.

## 8. Exact images opened

All links below are pinned to their evidence commits. Every listed image was displayed and visually inspected in this review.

### M1 — 61 PNGs at b6487a1aa6076415e1a3eacdc4060f5ccd9499d2

- [M-R0-1500x900-1-unbroken-row.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-1500x900-1-unbroken-row.png)
- [M-R0-1180x820-1-unbroken-row.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-1180x820-1-unbroken-row.png)
- [M-R0-901x900-1-unbroken-row.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-901x900-1-unbroken-row.png)
- [M-R0-900x900-1-unbroken-row.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-900x900-1-unbroken-row.png)
- [M-R0-899x900-1-unbroken-row.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-899x900-1-unbroken-row.png)
- [M-R0-390x844-1-unbroken-row.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-390x844-1-unbroken-row.png)
- [M-R0-1180x820-2-inspector-01.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-1180x820-2-inspector-01.png)
- [M-R0-1180x820-2-inspector-02.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-1180x820-2-inspector-02.png)
- [M-R0-1180x820-2-inspector-03.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-1180x820-2-inspector-03.png)
- [M-R0-1500x900-2-inspector-01.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-1500x900-2-inspector-01.png)
- [M-R0-390x844-2-inspector-01.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-390x844-2-inspector-01.png)
- [M-R0-390x844-2-inspector-02.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-390x844-2-inspector-02.png)
- [M-R0-390x844-2-inspector-03.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-390x844-2-inspector-03.png)
- [M-R0-390x844-2-inspector-04.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-390x844-2-inspector-04.png)
- [M-R0-899x900-2-inspector-01.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-899x900-2-inspector-01.png)
- [M-R0-900x900-2-inspector-01.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-900x900-2-inspector-01.png)
- [M-R0-901x900-2-inspector-01.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R0-901x900-2-inspector-01.png)
- [M-BP-899x900-after-select.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-BP-899x900-after-select.png)
- [M-BP-900x900-after-select.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-BP-900x900-after-select.png)
- [M-BP-901x900-after-select.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-BP-901x900-after-select.png)
- [M-R1-390x844-1-before-select.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R1-390x844-1-before-select.png)
- [M-R1-390x844-2-after-select.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R1-390x844-2-after-select.png)
- [M-R1-390x844-3-deep-in-inspector.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R1-390x844-3-deep-in-inspector.png)
- [M-R1-390x844-4-after-back.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R1-390x844-4-after-back.png)
- [M-R1-900x900-1-before-select.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R1-900x900-1-before-select.png)
- [M-R1-900x900-2-after-select.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R1-900x900-2-after-select.png)
- [M-R1-900x900-3-deep-in-inspector.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R1-900x900-3-deep-in-inspector.png)
- [M-R1-900x900-4-after-back.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R1-900x900-4-after-back.png)
- [M-R1v-0-partial-origin-back.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R1v-0-partial-origin-back.png)
- [M-R13-light-1-idle.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R13-light-1-idle.png)
- [M-R13-light-2-hover.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R13-light-2-hover.png)
- [M-R13-light-4-hover-other-while-selected.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R13-light-4-hover-other-while-selected.png)
- [M-R13-light-5-keyboard-focus-unselected.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R13-light-5-keyboard-focus-unselected.png)
- [M-R13-light-6-keyboard-focus-selected.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R13-light-6-keyboard-focus-selected.png)
- [M-R13-dark-1-idle.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R13-dark-1-idle.png)
- [M-R13-dark-2-hover.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R13-dark-2-hover.png)
- [M-R13-dark-4-hover-other-while-selected.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R13-dark-4-hover-other-while-selected.png)
- [M-R13-dark-5-keyboard-focus-unselected.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R13-dark-5-keyboard-focus-unselected.png)
- [M-R13-dark-6-keyboard-focus-selected.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R13-dark-6-keyboard-focus-selected.png)
- [D-503-keyboard-1-unavailable.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/D-503-keyboard-1-unavailable.png)
- [D-503-keyboard-2-after-retry.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/D-503-keyboard-2-after-retry.png)
- [D-409-keyboard-1-stale.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/D-409-keyboard-1-stale.png)
- [D-409-keyboard-2-after-reload.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/D-409-keyboard-2-after-reload.png)
- [M-R14-2-repeat-503.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R14-2-repeat-503.png)
- [M-R14-3-user-moved-focus.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R14-3-user-moved-focus.png)
- [M-R14-4-404-after-reload.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R14-4-404-after-reload.png)
- [M-R14-5-empty-after-retry.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R14-5-empty-after-retry.png)
- [C-mouse-2-after-load-more.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/C-mouse-2-after-load-more.png)
- [C-keyboard-2-after-load-more.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/C-keyboard-2-after-load-more.png)
- [M-R22-1-multiple-append.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R22-1-multiple-append.png)
- [M-R22-2-failed-continuation.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R22-2-failed-continuation.png)
- [M-R22-3-selection-change.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R22-3-selection-change.png)
- [M-R23-1500x900-header.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R23-1500x900-header.png)
- [M-R23-1180x820-header.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R23-1180x820-header.png)
- [M-R23-900x900-header.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R23-900x900-header.png)
- [M-R23-390x844-header.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R23-390x844-header.png)
- [M-R1v-b-row-gone-back.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R1v-b-row-gone-back.png)
- [M-R1v-c-after-filter-change-back.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R1v-c-after-filter-change-back.png)
- [M-R1v-d-new-revision-back.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R1v-d-new-revision-back.png)
- [M-R1v-e-resize-back.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R1v-e-resize-back.png)
- [M-R1v-f-tall-row-back.png](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/screenshots/M-R1v-f-tall-row-back.png)

### UI2-A Before — six PNGs at cd4e39a4e673858ce58d0f402c49dc58723d75e9

- [E-1180x820-3-unbroken-name-row.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-1180x820-3-unbroken-name-row.png)
- [E-390x844-3-unbroken-name-row.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/E-390x844-3-unbroken-name-row.png)
- [B-3-hover-other-row-while-selected.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/B-3-hover-other-row-while-selected.png)
- [D-503-keyboard-1-unavailable.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/D-503-keyboard-1-unavailable.png)
- [C-mouse-2-after-load-more.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/C-mouse-2-after-load-more.png)
- [A-390x844-2-after-select.png](https://github.com/VladChok/maya-toolkit/blob/cd4e39a4e673858ce58d0f402c49dc58723d75e9/handoffs/p13-ui2a-interaction-evidence/screenshots/A-390x844-2-after-select.png)

### Videos

**Actually played/opened for visual playback: none.** The 38 filenames, hashes, sizes and scenario references are available in [m1-matrix.json](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/m1-matrix.json). This list is not represented as watched media.

## 9. Review handoff / stop

**P13.UI-M1 / INDEPENDENT VISUAL ACCEPTANCE: PASS WITH CONDITIONS.** The visible M1 fixes meet the reviewed specification subset; the specific evidence gaps above remain open. Friday review is the next decision. This review makes no product change, creates no component, implements no V1, changes no Registry/P12 contract and performs no merge.
