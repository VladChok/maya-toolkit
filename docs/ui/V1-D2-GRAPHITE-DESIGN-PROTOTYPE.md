# V1-D2 · Graphite Visual Design Prototype

**Source design package ready / RUNTIME & VISUAL VERIFICATION BLOCKED / Friday review required / TAKE=0.**

Baseline: codex/p13-ui-m1-fix-pass@b6487a1aa6076415e1a3eacdc4060f5ccd9499d2.
Design input: review/toolvault-v1-d1-design-discovery@9b40482049bee1c98c3dcbb88002666a4b82d7ad.
Direction A selected by Friday's V1-D2 task. Tokens remain proposals pending visual acceptance.

## Deliverable
[Autonomous prototype](../../handoffs/toolvault-v1-d2-prototype/README.md): index.html, styles.css, fixture.js, app.js. Separate review artifact, not production components. No installs or external source imports. Main journey OPEN → EXPLORE → CATEGORY → TOOL → INSPECT.

## Screens and component design
| Screen | Proposal |
|---|---|
| Home | Category navigation with purpose text, per-category synthetic count, All Tools; no global total hero or featured tools |
| Categories | Labelled neutral outline-like symbols, descriptions, hover and focus; taxonomy is synthetic |
| Catalog | Purpose-led cards, full name and categories, registered version count; independent labelled Inventory and Verification; family evidence grade secondary |
| Compact | Same data/order/selection; purpose column and authority column wide, stacked narrow |
| Inspector | Sticky Back and full title/purpose; statuses; registered versions; claims/provenance; family evidence; unavailable properties |
| States | Review selector: loading skeleton/status, empty library, error,409,503,413,UNKNOWN; no-results through search |

Synthetic counts are not actual Registry totals. Zero versions does not mean uninstalled. No compatibility claims or execution controls.

## Density comparison
Comfortable:20px card padding,16px gaps,15px purpose.
Dense:14px padding,10px gaps,14px purpose.
Both retain full names, purpose and labelled statuses; variable-height cards. Compact List is a separate presentation, not a third density. These values need rendered legibility review.

## Responsive proposals and evidence matrix
All results below are **BLOCKED for browser/visual verification**, not PASS.
| Viewport | Proposed behavior | Required capture |
|---|---|---|
|1500×900|Catalog flex width, Inspector410; auto-fit minimum260 cards|Home, categories, both densities, Compact, selected Inspector|
|1180×820|Inspector390; typically2 catalog columns with detail|Long name/status, Compact, evidence|
|901×900|Inspector350,1 catalog column with detail|Independent scroll, full fields, Back|
|900×900|Single document stack, up to2 catalog columns, Inspector below|Threshold transition and context|
|899×900|Same stacked model|No lost selection/content|
|390×844|One card column, wrapped toolbar/navigation/statuses|Home, categories, Cards, Inspector, errors|

Grid uses actual Catalog width; column count is not guaranteed over content. No text clamping, fixed row heights or cropped status footer. Body/font and user zoom can change capacity.

## Independent scrolling proposal R2.1
Above900 AND height≥650: header/review controls → workspace bounded viewport → Catalog overflow-y:auto + Inspector overflow-y:auto. Inspector keeps its own sticky summary; wheel/focus stay within the relevant scroll region; Tab exits normally. Pane gutters reserved.
At≤900 or height<650: document flow; explicit sticky Inspector Back, no modal/scrim/focus trap. Height calculation is provisional and requires actual measurement because wrapped controls may change header height.

```text
WIDE
[header + design scenario controls]
[Catalog scroll region                  | Inspector scroll region]
[category controls / cards / next page   | Back / summary / versions]
[                                       | claims / evidence continuation]

NARROW
[header / nav]
[categories / catalog]
[Inspector Back / summary / detail / evidence]
```

## Navigation and focus proposal
Card click captures origin family, Catalog and document scroll; shows Inspector; focuses its heading. Narrow view reveals Inspector; Back closes detail and restores selected marker, focus and saved context. If origin lies partially outside visible region it is revealed; ordinary fully-visible origin retains saved offset. Tall row aligns top. Escape follows Back.
409/503 clear Inspector; recovery focuses Catalog region. Load More evidence marks first new record with persistent label separate from focus outline. DOM source includes these behaviors; operation is not tested.

## API boundary
Presentation fixture names follow discovery FamilyCard model; familyId corresponds to tool_id through P12. Production uses catalog query/category/sort/cursor/limit; categories ID + family_count (overlap, not summed); expected_revision on detail/evidence; opaque cursors; no global authority filters.
Real detail remains bounded to30 packages/claims;413 is truthful unavailability, not pagination invented for packages. Initial family evidence20 with real continuation cursor. No new routes, package evidence, Registry Source Preview, installed inference or changing P12 semantics.
Prototype revision/error selector is a visual demonstration only; concurrency/stale response behavior requires integration tests in V1-I1.

## Visual language
Graphite background #14171b, surface #1b2026, raised #242b32. Primary text #edf1f5; secondary #b2bdc8. Cool accent #83d9cb is navigation/selection; amber #ffcc79 is keyboard focus. Colors are proposed, not approved contrast measurements. Hover changes surface/border; selected adds persistent label and border; focus independently outlines. Unknown remains explicit text. System fonts, full word wrapping, labelled buttons ≥44px target.

## Outstanding acceptance
Browser run, actual screenshots at all seven widths, horizontal overflow, control wrapping, complete long fields, scroll interaction, Back offsets, pointer/keyboard recovery, light theme, screen reader, real zoom, reduced-motion and large-library performance remain unverified. Light direction is not implemented in this dark design prototype.
No video, PNG or screenshot fabricated. Floot new-project creation was refused by daily build limit; local process and file write failed. Existing Floot UI2-B is unchanged.

## Friday decisions / STOP
Review composition, default Comfortable density, taxonomy naming, new independent-scroll behavior and narrow Inspector model. Once the prototype is executed, capture the specified screens before choosing final tokens or authorizing V1-I1. Source package is ready to open; requested visual verification remains blocked. No implementation, merge or production readiness approval.
