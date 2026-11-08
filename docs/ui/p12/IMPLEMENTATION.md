# P1.2 implementation and review map

Scope: [issue #29](https://github.com/VladChok/maya-toolkit/issues/29), browser-only presentation over P1.1. Separate stacked branch `codex/toolvault-p1-2-hud-preview`, based on inventory commit `aeac13c46a00188eb645f8f8ae7ff9aba079fc4c`. PR #26 is excluded. Owner UI acceptance remains a separate decision.

## Source and visual decisions

Latest FRIDAY issue comments `6722694085` and `6722787904` lock the supplied industrial HUD reference and request the donor audit. The private reference image is not redistributed. [Reference lock](REFERENCE-LOCK.md) describes composition and safe substitutions; [donor matrix](P1.2-UI-DONOR-REUSE-MATRIX.md) records exact revisions, license findings and reused concepts. Historical DONOR_CORPUS_V1 availability was not assumed: five pinned external repositories were inspected through a narrow 17-file fallback with verified Git blob hashes. Missing local corpus and missing own-project license/exporter evidence remain documented limits, not fabricated availability.

The browser uses eight large colored category tiles, a three-column scrollable card grid on desktop, large right Inspector, dark petrol panels, original engraved frame artwork, scratched texture and gold selection. On tablets categories wrap; on phones selection opens a dedicated Inspector view. Evidence typography takes precedence over fitting exactly nine cards into the viewport. Category symbols are reused across cards and do not impersonate tool-specific screenshots.

## Reused pieces

- P1.1: exact sanitized catalog/sources/top10 Git blobs, unchanged; 83 families plus 16 ancillary records.
- Graphite W3.2 `705020b2f090e4579eaa608542538298a654b1e5`: literal DOM, value/state separation, focus/scroll concepts. No Registry API or execution adapter imported.
- Graph_UI and ReelGen: inspected anatomy, semantic roles, token/motion/icon registry concepts. No unlicensed runtime, fonts, icons or fixed execution-oriented shell copied.
- 98.css `b1d7a907371bbe523d6f64e3af97f714fdbd6d6a`: bevel/inset mechanics adapted; complete MIT notice accompanies the preview. XP.css, os-gui, Retro and Zag remain reference-only. No framework dependency is introduced.
- UI-Skin-Generator: nine-slice design concept; its blocked exporter is not claimed as implemented. UI Library partial import remains a reference limitation.

## Component and Maya handoff contract

The local UI separates immutable model, session state, literal DOM renderer and theme. Stable `tool_id` selects a record; category is a presentation projection with source category preserved. Collection counts do not manufacture installed/tested/approved state. Inspector exposes provenance and historical claims separately.

`toolvault/preview_p12/theme-contract.json` provides semantic colors, spacing, motion, component roles, a 4×2 category atlas and the nine-slice source insets (205 px per side of a 1254 px frame). Browser border widths differ by component. A future PySide6 renderer should draw nine rectangles at logical sizes with device-pixel-ratio handling, retain accessible focus/selection and reduced motion, and consume the same sanitized metadata. That future adapter is not tested or installed here. Shelf, hotkey, Pie and execution integration stay outside P1.2.

## Privacy boundary

Only fixed static assets and sanitized metadata are served on loopback. No arbitrary HTTP execution, filesystem browsing, uploads, approvals, script imports or source resolution. No owner-private mapper is read or packaged. Search/favorites stay in session memory. All displayed strings use textContent; public HTTPS evidence links reject credentials and use noopener/noreferrer. Browser startup is optional and manual. Generated image prompts contain no private catalog or script data. Original owner reference is kept outside version control.

Functional, visual and independent review results are recorded separately; a browser PASS never upgrades any catalog tool's Maya runtime or approval status.
