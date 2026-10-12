# 05 — ARCHIVIST → FRIDAY / MAYA ARCHITECT: ToolVault × Web/Vibe Coding
**Final:** CROSS-PROJECT RESEARCH COMPLETE / RECOMMEND OPTION A / TAKE=0 / C.4 HOLD RESPECTED
**Date:** 2026-10-12. This is a decision proposal, **not implementation approval**.

## Verdict
**Prefer OPTION A (small, locally owned, read-only UI presentation improvements).** ToolVault already has a functional Graphite Registry Browser built on vanilla ES modules and Python read-only backend, including card grid/list, categorized navigation, detailed Inspector, view-model validation, controlled same-origin GET requests, synthetic Registry browser tests and error/focus/scroll handling. Do not substitute Vibe Astro, React/Vite, Graph_UI graph model, or ReelGen editor for an existing, tested ToolVault UI.

Evidence: [ToolVault Registry app](https://github.com/VladChok/maya-toolkit/blob/be675a3edb84d76650e2f85b706574bba456912a/toolvault/ui/registry-app.js), [Graphite CSS](https://github.com/VladChok/maya-toolkit/blob/be675a3edb84d76650e2f85b706574bba456912a/toolvault/ui/registry.css), [Registry model mapping](https://github.com/VladChok/maya-toolkit/blob/be675a3edb84d76650e2f85b706574bba456912a/toolvault/ui/browser/adapters/registry/view-models.js), [C.2 read API](https://github.com/VladChok/maya-toolkit/blob/be675a3edb84d76650e2f85b706574bba456912a/toolvault/backend/read_api.py).

## Priority decisions

| Priority | Proposed deliverable | Reuse source / exact basis | New work (if separately approved) | Proof gate |
|---|---|---|---|---|
| P0 | Inventory/contract freeze | W2 `registry-app.js`, `registry.css`; P12 `request-controller.js`, `view-models.js`; C.4 branch **unchanged** | Only define presentation allowed write-set; ownership and baseline SHA | 0 changes in backend, registry, request routes, C.4 acceptance |
| P1 | UI primitive pilot | Existing ToolVault Graphite CSS + semantic icon pattern [ReelGen icons](https://github.com/VladChok/ReelGen/blob/987089ae67d17a4a775aaf3c321f17e40897cac6/ui/icons/registry.mjs) | One tool card/Inspector section styling and icon consistency, no new framework | Mouse clicks, selected vs hover, readability, 390/900/1180/1500 visual screenshots |
| P2 | Minimal visual regression layer | Existing [ToolVault browser tests](https://github.com/VladChok/maya-toolkit/blob/be675a3edb84d76650e2f85b706574bba456912a/tests/test_toolvault_registry_browser_m1.py) and [ReelGen browser harness](https://github.com/VladChok/ReelGen/blob/987089ae67d17a4a775aaf3c321f17e40897cac6/test/ui-shell.test.mjs) as pattern | Dedicated new visual cases, no replacement or edit of existing acceptance tests | Screenshot baseline with pinned viewport/DPR and human visual judgment, plus DOM geometry checks |
| P3 | Optional Inspector source-preview study | Existing [ToolVault P10 app](https://github.com/VladChok/maya-toolkit/blob/be675a3edb84d76650e2f85b706574bba456912a/toolvault/ui/app.js) and [Registry app](https://github.com/VladChok/maya-toolkit/blob/be675a3edb84d76650e2f85b706574bba456912a/toolvault/ui/registry-app.js) | Only design contract for bounded plain-text source pane; no execution, no raw arbitrary path | Text escaped with textContent; bounded lines and stable source-evidence relation |
| P4 | Optional browser shell exploration | Vibe B0 [archival acceptance](https://github.com/VladChok/structura/blob/10f57240793b93c2883b1d521824ebe5a64b9b69/handoffs/ACCEPTANCE-vibe-b0-archival-donor-2026-10-11.md) | Fixture-only comparative design prototype, after A pilot | Does not outperform A without positive evidence and explicit Architect approval |

## Minimum proof-of-concept proposal — **DESIGN ONLY**
**Project name:** `ToolVault Graphite Component Pilot A0`.
- **Allowed future implementation candidate:** one isolated research/implementation branch based on an Architect-selected immutable UI commit, never the current active C.4-I0.2.2 branch. Only `toolvault/ui/registry.css` plus a narrowly selected `registry-app.js` presentation function *if demonstrated necessary*, and new independent browser evidence tests.
- **Forbid:** edits to `toolvault/backend/read_api.py`, `toolvault/core/*`, `toolvault/ui/browser/adapters/registry/*`, `tests/test_toolvault_*c4*`, B10/P12/P13 existing test contracts, CI policy, main/PRs, any Maya scripts or installed sources.
- **UI flow:** OPEN Library Home → CATEGORY → GRID/LIST → CLICK tool → INSPECT provenance/evidence → BACK preserving selection/scroll. Text input optional for browsing. Code preview, drag-to-run and new mutations not in pilot.
- **Evidence:** exact pinned SHA, source diff, screenshot dimensions, screenshot hashes, DOM geometry/scroll/focus, no unexpected browser/network errors, old test suite unmodified and separately run by authorized worker.
- **Acceptance:** Graphite visual improvement is judged from captured screenshots; all functional/mouse/keyboard/error cases preserved; no source/trust status changes, no new POST or script evaluation.
- **Rollback:** discard only pilot branch/its generated artifacts after approved review; no effect on current C.4 work.
- **Dependency/license:** no new runtime dependency or external code import in minimal pilot; any cross-repo SVG or CSS copy needs explicit ownership/rights review. Preserve local ToolVault Graphite canon.

## Five questions requiring Maya Architect answer
1. Which **exact** ToolVault UI commit is the new visual-pilot baseline after C.4 and V1/W3 branch reconciliation? Do not infer merge status from code presence in branches.
2. Is current `registry.css` Graphite contract canonical for ToolVault, regardless of divergent `design-engine`/`ux-lib` global guidance?
3. Are tool thumbnails allowed only with established preview provenance, and what fallback/UNKNOWN labeling is mandatory?
4. Should P10 source preview remain separate from Registry Inspector, or be exposed through a new **read-only** versioned API DTO after another bounded contract task?
5. Does the owner want independent browser navigation only, or a later authenticated Maya Qt embedded view? The latter cannot be called compatible without isolated Maya 2026 runtime proof.

## Guardrails / unresolved evidence
- Source inspected and commit pinned **does not imply** production or Maya 2026 runtime proof.
- Visual acceptance has mixed historical states across separate branches; no new screenshots generated by this research.
- W3 CI workflow exists only as pinned source evidence; green CI on active current C.4 branch **UNKNOWN** here.
- C.4-I0.2.2 active work is excluded. No changed acceptance tests or registry trust model permitted.
- Global design-contract precedence and cross-project donor licenses remain **UNKNOWN / REVIEW REQUIRED**.
- `SkinPack` proposed format, automatic context menus/DnD, Qt embedding, Vite hot reload and shared cross-DCC UI package are **not implemented** by this research.

## Decision request to Friday
Approve **A0 as a separately authorized design/visual pilot**, only after Architect selects baseline and write-set. Do **not** approve option B framework extraction or C frontend replacement on current evidence. No automatic donor TAKE.

### Research package
- [01 Discovery](01-REPOSITORY-DISCOVERY.md)
- [02 Component Inventory](02-COMPONENT-INVENTORY.md)
- [03 Architecture Comparison](03-ARCHITECTURE-COMPARISON.md)
- [04 Integration Options](04-INTEGRATION-OPTIONS.md)
- [05 Archivist Recommendation](05-ARCHIVIST-RECOMMENDATION.md)

**STOP FOR FRIDAY REVIEW — RESEARCH ONLY / DONOR TAKE=0 / NO MAYA, NO MERGE, NO CODE IMPORT.**
