# ToolVault · Graphite icon study v0.1
**DESIGN ASSETS ONLY / TAKE=0 / NOT INTEGRATED.** Date:2026-10-11.

[Visual board](icon-board.svg) · [HTML comparison gallery](gallery.html) · [25 individual SVGs](svg/) · [Semantic manifest](manifest.json).

Board and gallery are original design artifacts, not running-app screenshots or accepted production UI. Open gallery.html locally to compare sizes16/20/24/32 and dark/light surfaces; it embeds all drawings, with no server, dependencies, external fonts or network.

## Research scope
- ReelGen@987089ae67d17a4a775aaf3c321f17e40897cac6:ui/icons/registry.mjs —9 filled action icons and semantic ID boundary. No direct SVG transfer.
- Graph_UI@23bb4ba2b5ec069713f40da2de6d20fa4af34b3e:ui/icon.svg — application mark, not a general toolkit.
- ux-lib@94bd2e3d251351b4aa1379b0cc25cbf696bad884:patterns/PT-05-icons-small-size.md — size/legibility guidance.
- maya-toolkit@b6487a1aa6076415e1a3eacdc4060f5ccd9499d2 tree: no file paths matching icon or.svg in this inspected product ref.
- Indexed GitHub searches “icons”/“svg” for VladChok returned no results. This is not an exhaustive search of all repos/branches.
ReelGen/Graph_UI repo metadata license=null; pinned inspected trees have no named LICENSE/NOTICE attribution file. Permission/third-party origin therefore not cleared for copying. No legal conclusion about ownership implied. Their code/assets were not copied into this set.

## Design rule
20–24px controls,32px category art.16px comparison only: scaled2px stroke is1.33px at16, so no tiny-size acceptance is claimed. A separate simplified small-size pass may be needed.
Symbols use a consistent neutral outline, currentColor,24-unit canvas, round ends, no bitmap previews or gradients. category icons are local UI taxonomy proposals, not API fields.
Default unselected glyph neutral; accent belongs to navigation/selection; focus independently visible. Text always remains. No emoji as production icons.

Verification glyph is a neutral shield with a bar, not “Verified” check. Evidence is document+inspection, not verification. Inventory is metadata clipboard, not installation. versions=registered versions. UNKNOWN keeps explicit text. There are no play/run/install/scan/download signs.
filter is only a proposal for supported category/query filtering; it does not authorize global status filters. close is for dismissible messages, not replacing M1 Inspector Back.

## Accessibility / integration boundary
These are assets, not production components. Adjacent text: SVG decorative aria-hidden=true, control gets its visible label; symbol does not replace name/status. Icon-only controls require separately reviewed accessible name and focus treatment. Target≥44px, glyph20–24.
Individual SVG title IDs are file-local. If adopted inline, make IDs instance-unique or use decorative SVG without title; avoid injecting arbitrary SVG strings or duplicate title IDs. No source SVG from untrusted Registry content.
Original path data authored here; no external license carried into files. Project maintainer decides licensing/release; no fabricated project-license declaration.

## Review questions
1. Outline Graphite style or separately developed solid micro-icons?
2. Confirm category modeling/animation/rigging/workflow symbols with an artist; labels stay regardless.
3.20px or24px default? What locations actually need16px?
4. Approve neutral data symbols and local taxonomy mapping.
5. Review source drawings in browser before adoption.

No browser render, PNG export, small-size accessibility test or production installation was performed. Existing local/browser environment blocker persists from this session; this is a design-only asset delivery.
