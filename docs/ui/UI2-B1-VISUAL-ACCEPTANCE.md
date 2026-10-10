# UI2-B.1 Visual Acceptance

**Status:** VISUAL ACCEPTANCE BLOCKED; FUNCTIONAL DOM CHECKS PARTIAL PASS  
**Checked:** 2026-10-10 (Asia/Krasnoyarsk)  
**Floot project:** ToolVault UI2-B Static Prototype, ID `21bed082-e1bd-4fd9-a6f2-60cc3d333a37`, project version `1791597392564`. Source: `static/__dev/prototype/{index.html,styles.css,fixture.js,app.js}`. No project file was changed.  
**Baseline Git ref:** `VladChok/maya-toolkit@b1696297dd134a3c5ea849d48ac5cd6c871a1417`.

## Capture result and evidence boundary

The Floot `screenshot_preview` call at 1500×900 retried three times and failed: `Screenshot failed: Authentication required`. There is no screenshot URL or image to publish. The inspected Floot project file list contains no Desktop/Mobile screenshot. **Do not mark visual acceptance PASS.** An alternative reviewer check is to open this existing Floot project in the Floot editor, bring its preview to the foreground, inspect the live page at the listed widths, and record screenshots with viewport, date and version. A token-bearing preview URL must not be committed to GitHub.

The live-preview DOM was inspected with Floot `run_code_in_browser`. That tool can verify structure, interaction and measured geometry, but cannot prove appearance, typography, contrast or clipping from an image. Prior `UI2-B1-VERIFICATION.md` checks are reported history; the matrix below records this review's fresh DOM observations. `SOURCE REVIEWED ≠ RUNTIME TESTED ≠ VISUALLY ACCEPTED`.

## Viewport matrix

For the DOM geometry check, the preview iframe was temporarily set to the requested width, then restored. The inner document client width was 14 px less because of its scrollbar. `scrollWidth` equaled `clientWidth` in the tested states. These are **DOM/geometry PASS**, while corresponding visual states remain **BLOCKED** pending screenshots.

| Requested viewport | Required views checked in live DOM | Measured client/scroll width | Grid columns | Visual result |
| --- | --- | --- | --- | --- |
| 1500×900 Desktop | Home (6 tiles), Modeling category, Cards (8 initial), Inspector | 1486 / 1486 px | 4 | BLOCKED: no screenshot |
| 1180×900 Desktop | Cards, Compact List (8 rows), Inspector | 1166 / 1166 px | 3 | BLOCKED: no screenshot |
| 900×900 Medium | Home, category, Cards, Inspector | 886 / 886 px | 2 | BLOCKED: no screenshot |
| 600×900 Mobile | Home, category, Cards, Inspector | 586 / 586 px | 1 | BLOCKED: no screenshot |
| 390×900 Mobile | Home, Cards, Inspector | 376 / 376 px | 1 | BLOCKED: no screenshot |

No horizontal document overflow was measured at these widths. The CSS column counts and DOM presence were checked; readable typography, complete content visibility and aesthetic acceptance are NOT PROVEN.

## Interaction matrix

| Interaction | Live DOM observation | Functional result | Visual result / limit |
| --- | --- | --- | --- |
| Home → Category → Card → Inspector | Modeling tile reported 2 families; category title became Modeling; Facet Align card opened titled Inspector with 2 package rows | PASS | BLOCKED: no screenshot |
| Inspector close | Close button, Escape and backdrop closed panel; focus returned to opening card/compact row; background inert while open and released on close | PASS | BLOCKED |
| Keyboard containment | Tab from last Inspector button wrapped to first; Shift+Tab from first wrapped to last | PASS | Visible focus styling NOT PROVEN |
| Search | Input “Pose Atlas” returned one matching family | PASS | BLOCKED |
| Inventory filter | Unknown returned Control Markers and Collection Map | PASS, synthetic semantics only | Registry mapping differs; global filter HOLD |
| Verification filter | `reported_test` returned Shell Map and Curve Timing | PASS, synthetic semantics only | Registry family status differs; global filter HOLD |
| Sorting | No sort control exists in Floot UI2-B.1; P10 has name/category sorting | NOT IMPLEMENTED in prototype | No visual acceptance claim |
| Compact List | Toggle displayed 12 rows after Catalog Load More and retained focus | PASS | BLOCKED |
| Catalog Load More | 8 initial cards → 12 synthetic families | PASS | BLOCKED |
| Evidence Load More | First family 20 initial entries → 23 after Load More | PASS count | No screenshot; uniqueness/visual placement not proven |
| Loading / Empty / Error | 4 skeletons; distinct empty and error boxes; Retry returned to results | PASS, synthetic controls | Not a live Registry error test |
| Unknown / zero packages | Control Markers showed 0 package rows, explicit no-registered-packages text and Unknown | PASS | BLOCKED |
| Horizontal overflow | `documentElement.scrollWidth === clientWidth` at all five requested widths in tested states | PASS geometry only | Visual clipping NOT PROVEN |

## Remaining visual acceptance checklist

Capture real images for 1500 Home/Categories/Cards/Inspector; 1180 Cards/Compact List; 900 responsive layout; 600 Home/Categories/Cards; 390 Home/Cards/Inspector. Also capture Unknown/zero packages, Evidence before/after Load More, and Loading/Empty/Error. Reviewer should inspect legibility, spacing, hover/selected/focus, status text independent of color, drawer fit, long text, no content clipping and mouse-first clarity. Each screenshot needs source project ID, Floot version, viewport, date, state, result and reviewer. Screenshots are not available in this package.

## Decision

**Visual acceptance: BLOCKED by capture authentication and missing image evidence.** The live DOM interaction and responsive geometry checks provide functional evidence, not a visual sign-off. Prototype source remained unchanged. Design tokens remain undecided until reviewer visual acceptance.
