# 04 — Integration Options A/B/C
**Status: architecture proposal only / TAKE=0.** No code import, no branch merge, no changes to B10/C.4 acceptance.

## Side-by-side decision matrix

| Criterion | OPTION A: UI Component Adoption | OPTION B: Shared Frontend Architecture | OPTION C: Independent Web Shell |
|---|---|---|---|
| Proposed scope | Add selected CSS/SVG card/Inspector/control primitives inside existing `registry-app.js` and `registry.css`; extend tests | Extract shared package owning components, tokens, icons, UI contracts to serve ToolVault plus future Maya tools | New separately hosted React/Astro/plain JS shell using existing `/api/v1/` read-only API |
| Benefit | Immediate visual quality, low migration risk, preserves current tested Registry behavior | Future consistency and shared maintenance across multiple DCC UIs | Fast design experiments without touching present ToolVault UI; independent deploy cadence |
| Relative complexity | **LOW–MEDIUM** | **HIGH** | **MEDIUM–HIGH** |
| Relative change volume | **Small:** local UI CSS/DOM + narrow browser tests | **Large:** new package repo/layout, imports, build, versioning, consumers and tests | **Medium–large:** new frontend build, DTO client, auth/origin policies, packaging/browser workflows |
| Runtime/build deps | Existing JS/CSS and Playwright; no mandatory runtime dependency | Package manager, possibly bundler, cross-repo builds, semver/test matrix | New Node/Bun/React/Astro or equivalent runtime *during build*; Python backend unchanged |
| API compatibility | **Strong** if controller and DTO unchanged | Requires source-of-truth for shared DTO + compatibility versions; interface risk | Needs HTTP/transport adapter & security on same-origin/loopback |
| Maya 2026 compatibility | Same existing desktop browser workflow; Qt embed still **UNKNOWN** | Shared components do not solve Qt embed | External browser **possible** but not identical to embedded Maya Qt; Qt remains separate gate |
| Regression/CI | Extend existing Python/Playwright browser suite, keep W3 CI scope | Multi-project versioned compatibility suite and CI complexity | Independent frontend E2E plus contract parity and startup/connection tests |
| License | Local ToolVault UI strongly preferred; cross-repo SVG import only after admission | License provenance across all consuming repos; high | Vibe Apache-2.0 and transitive licenses if copied; website B0 not blanket grant |
| Trust exposure | Lowest: GET only, textContent escape, no script execution | Shared components must be capability-restricted | New frontend is another client; XSS/CSRF/origin/transport risks can expand |
| Incremental adoption | **Best:** one primitive at a time; explicit backout | Only after extracting proven shared needs | Start in isolation with fixture API; later pilot opt-in |
| Recommendation | **PREFERRED A** | **DEFER** | **OPTIONAL EXPERIMENT ONLY** |

## A — Proposed bounded component adoption
- Reuse existing [ToolVault Graphite implementation](https://github.com/VladChok/maya-toolkit/blob/be675a3edb84d76650e2f85b706574bba456912a/toolvault/ui/registry.css) first. Component candidates: `ToolCardShell`, `CategoryRail`, `InspectorSection`, `StateChip`, `IconRegistry`, `CompactListRow`, optional mouse-based context surface.
- Distinguish UI state from claims/evidence metadata. Icons supplement exact labels; no visual badge pretending `VERIFIED` without Registry proof.
- Use Graph_UI `attachInput` only as study material for event-boundaries, not as replacement for native card mouse/keyboard semantics. [Source](https://github.com/VladChok/Graph_UI/blob/23bb4ba2b5ec069713f40da2de6d20fa4af34b3e/ui/editor/input.js).
- A1 pilot could adjust a *single* visual surface in a disposable worktree/branch, without changing `view-models.js`, `request-controller.js`, `read_api.py`, SQL or C.4 tests. This is not authorization for A1.
- Preserve discoverable click targets, focus, `aria-pressed`, Enter/Escape, reduced motion, 1500/1180/901/900/899/390 viewport geometry, long filename containment and catalog selection restoration.
- DnD to reorder favorites or categories is not part of this scope and must not execute scripts. Context menu actions should initially be navigation/copy/open-inspector only, no `Run`.

## B — Shared framework gate
A generic cross-DCC framework would incur abstraction before shared concrete needs. Only consider after **two working independent consumers** reveal identical icon/token/card/Inspector contracts and a specific measured maintenance cost. Shared **pure UI package**, not a shared backend or database:
`@internal/ui-primitives` (tokens/icons/panel containers) with typed versioned props and explicit asset owner. ToolVault remains owner of evidence DTOs and trust interpretation.

Needed new gates: license audit, explicit compatibility semver, shared package security review, screen-reader/keyboard test matrix, rollout rollback, CI ownership and proof that a framework extraction reduces duplicated code. This is not an already implemented package.

## C — Independent browser shell gate
Potential pilot shell presents the **same** catalog records through existing [Python read API](https://github.com/VladChok/maya-toolkit/blob/be675a3edb84d76650e2f85b706574bba456912a/toolvault/backend/read_api.py); no Python/Maya commands, no new filesystem endpoints. For development it can run separately, but same-origin deployment/API proxy and request authorization must be resolved before real use.
- Browser preview/hot reload are development conveniences, not an installed Maya feature.
- Chrome/Edge browsing does **not** imply Maya Qt compatibility.
- React/Astro/Bun introduces dependencies despite existing no-build JS UI. B0 Vibe website test ([receipt](https://github.com/VladChok/structura/blob/10f57240793b93c2883b1d521824ebe5a64b9b69/handoffs/ACCEPTANCE-vibe-b0-archival-donor-2026-10-11.md)) was limited to a static website, not ToolVault's dynamic Registry/Inspector.
- Requirement for future C: all UI states, data validation, errors and revision semantics must match existing Registry integration on synthetic fixtures; side-by-side Playwright proof, zero new mutation endpoints.

## Proposed high-value test design (no run in this research)
1. **Functional DOM:** category/card navigation, back/forward, grid/list, density, category counts, selected tool Inspector and status provenance; zero new routes.
2. **Visual screenshots:** 1500x900, 1180x820, 900x900, 390x844 and boundary widths 899/900/901. Record exact browser, DPR, fonts, color profile and version. Screenshots are review evidence, not automatic design signoff.
3. **Accessibility:** mouse-first ordinary flow, focus-return after inspector, click target coverage, keyboard fallback, screenreader names, hover vs selected contrast.
4. **Security:** sanitize very long unbroken names, markup-looking script content and malicious URLs; no DOM `innerHTML` or executable source; no network outside localhost; no `POST/PUT/PATCH/DELETE`.
5. **Failure states:** 409 stale revisions, 503 registry unavailable, no categories/results, loading/abort race, revived selection, partial evidence and UNKNOWN source.
6. **Regression discipline:** run pre-existing browser tests separately from new A pilot. If Playwright/Chromium unavailable, **SKIP**, never control PASS. W3 workflow branch is documentary context, not proof of CI green in current C.4.

## Decision to Friday/Architect
**Recommend A with design constraints; defer B; keep C as optional feasibility spike, not a replacement.** Require source-proven component licensing and exact non-interference against C.4-I0.2.2 before implementation authorization.

**STOP / TAKE=0.**
