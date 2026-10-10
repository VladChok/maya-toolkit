# P13.UI.2 — Proposed Bounded Next Slice

**Status:** DESIGN PROPOSAL / IMPLEMENTATION HOLD / TAKE=0.  
**Input:** independent [visual verdict](P13-UI-VISUAL-VERDICT.md), [issue ledger](P13-UI-ISSUE-LEDGER.md), product source `d647a5b5557f291086f5d7dfd941bec0f440fe43`, evidence `06e23a623ade6981677b51d3465f82c29e518560`. This document authorizes no implementation, Registry API change, live intake, Maya operation or merge.

## Goal and scope

Make the existing **OPEN → BROWSE → CLICK → INSPECT** flow visually discoverable and mouse-first while preserving the P12/C.2 truth boundaries. The bounded slice addresses the verified P1 items first and does not rebuild the Browser Manager from scratch.

| Stage | Scope and expected outcome | Evidence / acceptance gate |
| --- | --- | --- |
| **0. Interaction proof** | Record P13 at 900/390 px: click a catalog family, time/observe scroll to Inspector, return to selected row; capture mouse hover, selected, keyboard focus, evidence Load More focus; inspect 503 retry and 409 reload. | Screen recording or reproducible live session with exact SHA, viewport, browser, input method. Close U3/U7 before selecting the mobile pattern. |
| **1. Catalog hierarchy design** | Design summary-led family item/card from existing `FamilyCard.summary`, separate Inventory and Verification, package count as registered versions, evidence grade visually secondary. Include All Families and optional search; do not make typing the entry path. | Static and interactive design states at 1500/1180/900/390, including UNKNOWN, zero/multiple packages, long names and summaries. No fabricated preview, compatibility or status. |
| **2. Category navigation design** | Define reviewed UI taxonomy for labels/icons and an unknown-ID fallback; show category navigation without summing category counts or inventing global totals. | Friday approves taxonomy content; page and category tiles/controls tested with empty and unreviewed categories. P12 `CategoryTile` data can be reused; no C.2 change needed. |
| **3. Inspector and state polish** | Resolve narrow-screen Catalog↔Inspector return based on Stage 0; distinguish hover/selected/focus; fix badge wrapping; reduce 503 duplicate copy; provide visible evidence-continuation cue; use available width more deliberately for long Inspector. | New screenshots and interaction proof at four widths. Review 0/2 packages, 20→21 evidence, 503/409/413, empty/no-match, text clipping, horizontal overflow, keyboard and screen reader. |
| **4. Visual decision** | Compare the updated P13 design against Floot as a visual reference and decide tokens after light/dark evidence. | Friday design review; do not treat Floot's synthetic logic, assets or code as approved. |

## Contract invariants

- Family identity is `tool_id` via P12 `familyId`; categories use `category_id/family_count`; Catalog remains server-filtered/sorted/cursor-paged, with revision mismatch discard.
- Inventory `DISCOVERED/METADATA_RECORDED/BLOCKED/UNKNOWN` and Verification `REPORTED/STATIC_CHECKED/VERIFIED/UNKNOWN` are independent Registry fields. Evidence grades do not set Verification; package count does not imply installation.
- Zero registered packages is valid. Inspector keeps provenance, bounded package/claim detail, family-scoped evidence continuation and explicit unavailable fields.
- No global total, global status filters, Registry Source Preview, package-scoped evidence, installation action, Maya connection, live Registry or API change in this slice. 400/409/413/414/503 remain distinct error states with explicit recovery.

## Deliverables for a separately authorized P13.UI.2 implementation

A reviewed interaction specification, category taxonomy decision, visual states and responsive designs, then a small Browser-only change set with regression tests. Verification must include exact visual screenshots at 1500×900, 1180×820, 900×900 and 390×844; mouse/keyboard recording; contrast and screen-reader checks; synthetic 0/2-package, UNKNOWN, evidence continuation, empty/no-match, 503/409/413. Record PASS/FAIL per state and keep runtime and visual evidence separate.

## Stop

Friday must choose the design and authorize implementation separately. This proposal does not alter P13, P12/C.2, Floot, Maya, main or any product branch.
