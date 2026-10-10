# V1-D1 Visual Direction

**Status:** DESIGN DISCOVERY / OPTIONS FOR V1-D2 / IMPLEMENTATION HOLD / TAKE=0.  
**Date:** 2026-10-10 (Asia/Krasnoyarsk). **Baseline:** codex/p13-ui-m1-fix-pass@b6487a1aa6076415e1a3eacdc4060f5ccd9499d2.
Companions: [UX Architecture](V1-D1-UX-ARCHITECTURE.md), [Component System](V1-D1-COMPONENT-SYSTEM.md).

## 1. Visual evidence boundary

[Accepted M1 review](https://github.com/VladChok/maya-toolkit/blob/3e5443f128e1ba157c0ebf8c5f6f6ccdbefc4758/docs/ui/P13-UI-M1-INDEPENDENT-VISUAL-ACCEPTANCE-REPORT.md) and [M1 light/dark evidence](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass/README.md) describe the existing baseline, not V1. M1 remains accepted with conditions.

Floot project21bed082-e1bd-4fd9-a6f2-60cc3d333a37, version1791597392564 is synthetic and visually unaccepted. Successful index/app/style/fixture/page reads support source/layout comparison. A fresh1500×900 screenshot attempt returned a daily-action-limit error, producing no image. Seeded Badge/Accordion reads were also blocked; no repeated capture loop.

Below are **structural visual directions**, not rendered screens or running-app screenshots. The text schemes are labelled proposals. No V1 visual PASS or final token approval is claimed. Rendered V1 visual evaluation is pending V1-D2/V1-A1; source discovery is complete within the inspected scope.

## 2. Inputs compared

| Input | Useful basis | Limitation |
| --- | --- | --- |
| P13 M1 | Honest separate statuses, full names, explicit recovery, Back/context, New evidence, light/dark CSS | Text list doesn't expose purpose; select-only categories; long Inspector leaves blank opposite region |
| Floot UI2-B | Home→category→card, purpose-led Grid/Compact, dark DCC hierarchy | Synthetic global count/status inference/client filters cannot transfer; modal differs from M1 |
| ux-lib/design-engine | Stable controls, readable labelled cues, spacing/type, spatial memory | No donor five-state replacement for Registry, hidden UNKNOWN, forced clamp or ban on cursor Load More |
| Graph_UI/ReelGen | Independent panel scroll patterns and semantic token/icon boundary | No graph/media operations, palette meaning, dependency or hidden-overflow import |

P13 supplies authority/behavior; Floot and internal sources supply candidate composition patterns. See Component System for exact pinned donor refs and source/license boundaries.

## 3. Direction A — Graphite Library Workspace (recommended)

An artist-oriented library beside a DCC: layered graphite surfaces, restrained cool accent, clear category art and purpose-led cards. Selection uses a persistent marker and keyboard focus an independent outline; status meaning is written, not a color score.

Home gives category label/description/count and All Tools without a global-number hero. Catalog defaults to Grid with Compact alternative and secondary search. Inspector summarizes purpose/status first, then registered versions and recorded authority. Independent wide scroll is R2.1 proposal.

Good balance for unfamiliar names and varied tools. Risk: too many technical status lines could weaken purpose hierarchy; test visual weight without removing values.

```text
PROPOSED HOME
[ToolVault] [Home / All Tools]                 [Read-only / Registry state]
[Explore workflows]
[category tile] [category tile] [category tile]  counts are per category
[All Tools ->]                                  no global total

PROPOSED WIDE CATALOG
[Home > Category] [Grid | Compact] [Search] [Sort]
[category nav] [purpose-led tool cards] | [Inspector summary / heading]
               [cards / Load next page]| [versions / claims / evidence]
               scroll region           | scroll region
```

Symbols represent category UI, not thumbnails of actual tools.

## 4. Direction B — Quiet Library Canvas

Reading-focused soft-neutral/light surfaces, clear type and restrained charcoal detail, with a dark counterpart for DCC users. Category tiles feel like library navigation; cards emphasize actual description; Inspector provides a calm readable column.

Best for onboarding and long purposes. Risks: fewer visible items and a less DCC-like mood; too much whitespace can reproduce today's inefficient blank pane. This direction can evolve from P13's light readability but is not identical to current tokens.

```text
PROPOSED
[ToolVault] [Home] [All Tools]                 [Read-only]
[workflow categories / descriptions]
[Category title] [Grid | Compact]
[wide purpose card] [wide purpose card] | [reading-oriented Inspector]
[wide purpose card] [wide purpose card] | [vertical evidence]
```

## 5. Direction C — Compact DCC Workbench

Dark-neutral compact shell for repeated browsing. Smaller labelled categories, restrained boundaries, prominent Compact alternative. Each row keeps purpose in the main region, registered versions/categories as metadata, separate statuses to the side or below when space is narrow.

Good for experienced users scanning many families. Risk: it can remain an administrative list if enum/provenance chrome dominates; density isn't success by itself. “Compact” must not mean fixed36px rows or hidden full names/statuses.

```text
PROPOSED
[ToolVault | Home | All Tools | Category] [Grid | Compact] [Search / Sort]
[tool full name / purpose                Inventory / Verification]
[tool full name / purpose                versions / family grades]
[catalog scrolling]                    | [Inspector scrolling]
```

No execution controls, pie-menu or graph workflow is implied.

## 6. Comparative choice

Ratings are design judgments, not measured usability/visual PASS.

| Criterion | A Graphite Workspace | B Quiet Canvas | C Compact Workbench |
| --- | --- | --- | --- |
| Discovery without names | Strong category/purpose hierarchy | Strong description reading | Moderate unless purpose protected |
| DCC familiarity | Strong | Moderate | Strong |
| Browse density | Moderate–high with Compact | Moderate | High within full-content limits |
| Long descriptions | Good with growing cards | Strong | Requires restraint |
| Mobile continuity | Tiles + M1 Back | Spacious vertical flow | Requires most simplification |
| Main risk | Overloaded status footer | Excess whitespace | Developer-facing technical chrome |
| Floot fit | Strong layout reference | Selective | Grid/list reference |

**Recommend A for V1-D2**, retaining Compact as a presentation inside the same system. Do not merge several palettes. B is a useful counterexample if A feels heavy; C informs density, not a shortcut to artist usability.

## 7. Grid and density proposals

Use Catalog **container width**, not viewport alone: a visible Inspector reduces card capacity. Complete fields take precedence over any column count.

| Viewport | Candidate Grid | Inspector/navigation |
| --- | --- | --- |
| 1500×900 | ~4 without detail, ~3 with detail; card260–300px usable width | Provisional nav160px, detail400px |
| 1180×820 | ~3 without detail, ~2 with detail | Detail~360px, compact category navigation |
| 901×900 | One comfortable card column beside detail | No wide category sidebar; labelled strip/select |
| 900/899×900 | At most2 columns when text fits | M1 stacked detail + sticky Back |
| 390×844 | One card/compact stack | Full-width wrapped controls, single detail region |

These are design targets, not rigid styles. No fixed card heights, masonry, thumbnail gallery or breakpoint change merely to gain columns. Candidate spacing scale4/8/12/16/24/32px; gaps12–16, margins16 mobile/24 desktop; navigation/recovery targets ≥44 px. Empty Home shouldn't reserve a giant idle Inspector.

Compact reduces chrome/spacing while preserving purpose and both statuses. Initially keep full summaries; any excerpt needs a separately accepted visible full-text path and must not reintroduce M1 clipping. Variable height is preferable to losing recorded meaning.

## 8. Typography and visual roles

System font first, using the existing P13 stack. Floot's Google-hosted IBM Plex is a reference, not a required dependency/font import.

Candidate sizes: page24–28, section18–20, card name16–18 semibold, purpose15–16, metadata13–14; body line-height1.4–1.5. Exact values require rendered comparison. Tabular numbers for counts; monospace limited to IDs, not all artist-facing copy.

Name/purpose lead the card. Inventory, Verification and family evidence remain labelled and readable. No “Ready” replacement, score, inferred installation or compatibility. Arbitrary long tokens wrap; mobile metadata/statuses stack rather than shrinking fonts.

Category icons come from reviewed taxonomy; neutral fallback. A coherent semantic icon set can follow internal donor principles, but assets/code must be separately cleared. Small outline Floot icons are not automatically approved. No category icon alone replaces its label or asserts a tool preview.

Theme recommendation for consideration: system preference with accessible light/dark variants. Final colors, accent and default are V1-D2 decisions. M1 row-state acceptance is not approval of new V1 tokens.

## 9. Inspector/R2.1 visual proposal

Top answers “Which tool and what purpose?” then exposes independent recorded statuses. Versions use readable label/value records; claims show scope/class; provenance explains recorded origin/trust/date; evidence shows claim/grade/date/limitations. IDs/revision remain available without becoming the main visual object.

Propose section links near the heading: Versions, Claims/Provenance, Evidence, Unavailable. They scroll existing content, not new requests or hidden tabs. Counts must come from actual response.

Above900px, Catalog and Inspector scroll separately with stable headings and separate anchors. Wheel/focus scroll their relevant region; Tab exits normally. In short-height/zoom contexts fall back to document scrolling rather than unusable clipped panes. At≤900 preserve M1's stack and sticky Back. Never hide overflow to create a visually tidy but incomplete screen.

No >30 package/claim expansion, package evidence or source preview.413 keeps a bounded truthful error. New evidence badge remains persistent and visually distinct from keyboard focus.

## 10. V1-D2 evaluation and open decisions

Prepare design-review artifacts at 1500/1180/901/900/899/390 using labelled synthetic fixtures and real contract fields: Home tiles, no categories/uncategorized family, Grid/Compact, Inspector, long name/status/claim text, empty/no-match, loading,409/503/413 and evidence append. Static illustrations must be called design proposals; only executed UI can receive runtime evidence in V1-A1.

Compare A/B/C with identical metadata and no attractive fake thumbnails/totals. Ask an artist to find a purpose without knowing the name, then interpret recorded authority separately from aesthetics. Large-library performance and true swipe/reader/zoom/browsers remain separate verification.

Friday decisions:
1. A/B/C direction and theme/palette.
2. Category labels/icons/ownership; no automatic fixture-taxonomy adoption.
3. Summary density, Grid/Compact hierarchy and idle Inspector space.
4. R2.1 scroll regions and low-height/zoom fallback.
5. Language and terminology: Tool=family; registered version≠installed.
6. Optional local recents/preferences; recommend no recents for initial slice.

**V1-D1 structured visual proposals are ready; rendered V1 visual evidence is not created/accepted. V1-D2 selection, V1-I1 implementation and V1-A1 acceptance require separate Friday decisions.**
