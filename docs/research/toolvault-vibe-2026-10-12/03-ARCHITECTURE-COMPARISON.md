# 03 — Architecture Comparison: Vibe / Code Engine / ToolVault

**Status:** RESEARCH ONLY / TAKE=0. `VERIFIED`=inspected pinned source, `DOCUMENTED`=stated in review, `PROPOSED`=new design, `UNKNOWN`=unproved.

## Real stack comparison

| Dimension | ToolVault W2 `be675a3e` | Code Engine `bfde8185` | Vibe Astro B0 `66efd313` | Graph_UI / ReelGen |
|---|---|---|---|---|
| Purpose | Read-only browser-based library of Maya script metadata/evidence | Task context, checks, evidence and agent-run orchestration | Website template / standalone Astro static slice | Graph workbench; browser video editor |
| Frontend | Plain JS ES modules + `registry.html` + `registry.css`, Graphite | CLI / library; no web component catalogue verified | Astro static site, Bun, own manifest/lock in B0 (CODEX-reported) | Plain JS, CSS modules/tokens/icons |
| Backend | Python stdlib loopback `make_server`, SQLite RegistryCatalogAdapter | Node >=22, Git, subprocess check execution | B0 site static, no required backend/PostgreSQL/Docker (CODEX-reported) | Node local HTTP/media worker |
| State ownership | Registry generation truth in Python; JS controller/view models only project it | Code model/check/evidence source of truth | Website asset/build contracts, not ToolVault Registry | Graph execution and display separate; ReelGen canonical project and read-only preview |
| API trust | Read-only same-origin GET `/api/v1/`, bounded parameters/DTO | Executes approved checks via child process (not safe for ToolVault unverified files) | Static website; backend/webapp outside tested B0 slice | Mutating graph/editor/media routes, not suitable to adopt |
| UI tests | Python unittest + optional Playwright Chromium on synthetic Registry server; pass/skip distinction | Node built-in tests, snapshots and check pipeline | B0 Chromium four widths and build checks reported, not re-run here | Node tests; ReelGen Chromium test skips without browser |
| Build/dependencies | Native ES modules; Python stdlib server; optional Playwright for tests | Node >=22 with no npm packages listed in its package.json | Bun/Astro with reported 713 packages in B0 website isolate | Graph_UI Node>=22, no npm deps listed; ReelGen Node modules |
| Browser inside Maya Qt | UNKNOWN / not established | Not applicable | UNKNOWN | UNKNOWN |

Primary source anchors: [ToolVault registry-app.js](https://github.com/VladChok/maya-toolkit/blob/be675a3edb84d76650e2f85b706574bba456912a/toolvault/ui/registry-app.js), [controller](https://github.com/VladChok/maya-toolkit/blob/be675a3edb84d76650e2f85b706574bba456912a/toolvault/ui/browser/adapters/registry/request-controller.js), [API](https://github.com/VladChok/maya-toolkit/blob/be675a3edb84d76650e2f85b706574bba456912a/toolvault/backend/read_api.py), [Code Engine README](https://github.com/VladChok/code-engine/blob/bfde8185d6171d6e68ba8390d865117b79cadede/README.md), [Code Engine checks](https://github.com/VladChok/code-engine/blob/bfde8185d6171d6e68ba8390d865117b79cadede/engine/checks.mjs), [Vibe archival acceptance](https://github.com/VladChok/structura/blob/10f57240793b93c2883b1d521824ebe5a64b9b69/handoffs/ACCEPTANCE-vibe-b0-archival-donor-2026-10-11.md).

## Compatibility points

1. **Browser-first visual library already exists (VERIFIED).** `registry-app.js` renders home/categories/catalog/Inspector; `registry.css` supports Graphite cards and responsive splits; no Astro port necessary.
2. **Pure UI projection and typed boundary (VERIFIED).** `view-models.js` validates and maps Registry statuses; `request-controller.js` creates read-only bounded requests; preserves C.2/C.4 evidence semantics.
3. **CSS/token discipline (VERIFIED).** ToolVault `--tv-*` variables can receive new Graphite component tokens in a *future approved patch*. ReelGen icon/token pattern is useful but importing its root styles would collide with existing namespaces. [ToolVault tokens](https://github.com/VladChok/maya-toolkit/blob/be675a3edb84d76650e2f85b706574bba456912a/toolvault/ui/tokens.css), [ReelGen tokens](https://github.com/VladChok/ReelGen/blob/987089ae67d17a4a775aaf3c321f17e40897cac6/ui/tokens.css).
4. **Testing practice (VERIFIED source / DOCUMENTED historical results).** ToolVault's own Playwright+Python browser suite already checks 899/900/901 breakpoint, selected card and scroll return context, 409/503 and long tokens. Vibe B0 supplies a useful width/reduced-motion/SEO concept, not runnable replacement tests. [M1 test](https://github.com/VladChok/maya-toolkit/blob/be675a3edb84d76650e2f85b706574bba456912a/tests/test_toolvault_registry_browser_m1.py).
5. **Agent check provenance (VERIFIED).** Code Engine `inputsDigest` and check results provide a process-level pattern for auditable design/test tasks; do not wire it to untrusted script execution. [engine/checks.mjs](https://github.com/VladChok/code-engine/blob/bfde8185d6171d6e68ba8390d865117b79cadede/engine/checks.mjs).

## Incompatibilities / STOP conditions

**C1: Framework mismatch.** `Astro/Bun` website framework vs existing plain JS page/stdlib Python server. Porting introduces a lockfile, compiler/build dependency, and routing changes for no demonstrated need. B0 Astro SEO is mainly for public web sites, not a localhost DCC tool.

**C2: Registry authority.** Graph_UI `display-tree` owns graph visual projection and mutable graph display state. It cannot replace ToolVault generation pointer, Registry statuses, trust classifications or revision protocol. ToolVault alone owns data meaning and publication.

**C3: Execution boundary.** Code Engine's authorized check subprocess and Graph_UI/ReelGen executable backends are **not** candidates for ToolVault script preview/action execution. UI must never turn user-provided `.py`, `.mel`, source `<script>`, drag/drop or menu item into JS/Python eval, subprocess, import, or URL fetch outside allowlist.

**C4: Test/CI false promotion.** W3 CI [workflow](https://github.com/VladChok/maya-toolkit/blob/81bd68b3aaf37c38207733fd09eb37efcc6ee635/.github/workflows/toolvault-ci.yml) exists in separate branch; it is not evidence that the currently active C.4 branch or Maya live integration passes. ToolVault's Visual Acceptance history includes screenshots blocked in some prototypes, and later Graphite browser-tested improvements. Do not aggregate across unpinned branches.

**C5: Browser ≠ Maya Qt.** A loopback page can open in a normal browser without proving QWebEngine compatibility, CSP/cache/cookie behavior, JS bridge security, installation integration or lifecycle inside Maya 2026. Treat embedding as separate optional engineering gate.

**C6: CSS/UX canon.** [design-engine](https://github.com/VladChok/design-engine/blob/a7b07c1f90d9579765b48f0deefb7f41d4b999cd/DESIGN.md) and [ux-lib](https://github.com/VladChok/ux-lib/blob/94bd2e3d251351b4aa1379b0cc25cbf696bad884/DESIGN.md) are not globally reconciled. Do not override ToolVault's locally approved Graphite UI spec as a side effect of introducing shared tokens.

## Preserve existing ToolVault invariants
- Same origin + loopback; GET-only Registry UI; no direct disk traversal from browser.
- No source execution in previews, no foreign binary/script imports through UI.
- Statuses are copied from Registry, not inferred from button styles.
- Explicit limits/cursors/error envelopes (including 409 and 503), no silent fixture fallback.
- Existing B10, C.2, P12, P13, V1 and C.4 acceptance tests/contracts remain unchanged.
- No new mandatory cloud service and no Maya Qt assumptions.

## Architecture decision (PROPOSED)
First extend local `toolvault/ui/registry.css` and existing `registry-app.js` with **isolated presentation primitives** under `--tv-*`, preserving controllers/API. Abstract to shared frontend only after proof that a second consumer needs identical contracts. An independent web shell can be a later **optional** viewport and must use the same read API, not a parallel Registry.

No code is changed by this report.
