# ToolVault Icon Study v0.1
**DESIGN REVIEW / PRODUCTION IMPLEMENTATION HOLD / TAKE=0.**
Date:2026-10-11, Asia/Krasnoyarsk.

## Found in user's GitHub
|Source|Finding|Decision|
|---|---|---|
|[ReelGen registry](https://github.com/VladChok/ReelGen/blob/987089ae67d17a4a775aaf3c321f17e40897cac6/ui/icons/registry.mjs)|9 filled playback/history/create/export/remove glyphs; semantic ID→asset boundary|Useful architecture, not suitable copied controls for read-only ToolVault; license/provenance not cleared|
|[Graph_UI app icon](https://github.com/VladChok/Graph_UI/blob/23bb4ba2b5ec069713f40da2de6d20fa4af34b3e/ui/icon.svg)|64px node-graph app mark|Brand/reference only; not a reusable icon system|
|[ux-lib small-size pattern](https://github.com/VladChok/ux-lib/blob/94bd2e3d251351b4aa1379b0cc25cbf696bad884/patterns/PT-05-icons-small-size.md)|Guidance on silhouettes, spacing, filled vs outline and captions|Reference; no blanket adoption of donor instructions or code|
|maya-toolkit product@b6487a1|Tree path search found no icon/.svg asset files|Does not rule out embedded glyphs or other refs|

Indexed “icons”/“svg” searches were empty; bounded pinned source inspection followed. This is not a claim that all user repositories have been audited.
ReelGen/Graph_UI current repo metadata returned license=null, and inspected pinned trees contain no named license/notice assets. Reuse permission and third-party origin remain unverified. No imported donor SVG.

## Original proposal
[Asset handoff](../../handoffs/toolvault-icon-study/README.md) includes25 original SVGs, visual board, standalone gallery and manifest.
Semantic families:
- Navigation:home/library/categories/back/close/chevron-down/load-more.
- Presentation/search:grid/list/search/filter/sort.
- UI taxonomy:modeling/animation/rigging/workflow.
- Data:versions/inventory/verification/evidence/provenance.
- States:unknown/error/empty/loading.

24-unit outline2px; currentColor; proposed size20–24 controls and32 categories.16 included for comparison only; full legibility not accepted. External reference favors solid small shapes; this proposal deliberately keeps Graphite outline at larger glyph sizes rather than asserting donor16px conformance.

## Rules
Inventory ≠ Verification ≠ evidence grade. Count≠installed. No icon-derived status. Neutral shield is Verification field, not VERIFIED. Glyphs accompany written meaning. All Tools count/global total not added.
No install/run/scan/download controls. Filter does not enable unsupported Registry filters. Inspector retains M1 Back; close is not a modal redesign. Category pictograms remain UI-owned reviewed taxonomy, not Registry data or fake thumbnails.
Hover/selected/focus conventions from M1/Graphite remain. Glyphs alone do not provide click-target sizing or screen-reader names.

## Next decision
Approve visual family, category metaphors and20/24px usage; actual browser comparison and16px simplification pending. Asset adoption requires a future authorized UI slice and static-serving decision; no new components, P12/API/Maya or product edits now.
