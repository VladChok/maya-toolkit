# FRIDAY — Maya ecosystem rebaseline

Date: 2026-11-28
Status: PRESERVED / RESUME WHEN OWNER PRIORITIZES / DOCUMENTATION ONLY.
Scope: read-only inventory of GitHub refs and published reports; no new Maya or Windows runtime tests, code integration, installation, or release approval.

## Purpose and legend

Recover the ToolVault, FORGE/MCP, Asset Library and CLEAR context after the October–November development gap. Preserve both successful and incomplete branches; do not restart or combine them automatically.

Roles: FRIDAY coordinates; Codex implements and runs bounded tests; Architect participates only when a design decision is needed; independent review at final acceptance. Source existence, recorded tests, owner acceptance, runtime capability, and production permission are distinct.

Proposed division of responsibility (not a completed integration):
- ToolVault = source inventory, package versions, managed ZIP library, catalog, review/approval and eventual controlled launch.
- FORGE = scene operations, asset inspection, authorized modeling/repair, execution receipts and Undo; Code Mode/MCP provides the agent-facing interface.
- Mesh Scout = existing bridge/transport and mesh exchange; investigate reuse, not a new listener.
- Asset Library = 3D asset catalog, preview, version/dependency metadata and Open/Import/Reference.
- CLEAR = artist-facing Maya layout, commands and panels.
- STRUCTURA = cross-project orchestration and task/evidence conventions.

## 1. Current repository anchors

GitHub default-branch heads observed on 2026-11-28 (private repositories; not global release certification):

| Repository | main |
|---|---|
| [maya-toolkit](https://github.com/VladChok/maya-toolkit) | `52dea3090fd4b5f52d5cd5bf8d37279af418d49b` |
| [maya-asset-library](https://github.com/VladChok/maya-asset-library) | `939363f7ca8fdb8aae552509d78d767d4fc4ed0c` |
| [clear-maya-ui](https://github.com/VladChok/clear-maya-ui) | `6427ffc6e091e6972510c7b5061dc0ccd48b4fa2` |
| [structura](https://github.com/VladChok/structura) | `7e1a39e97adc3afc6d4b20f06d17608c6be6b743` |
| [AI-Texture-Studio](https://github.com/VladChok/AI-Texture-Studio) | `dcd2c5b3a5dc4fff1d10d7e5c494f01c7397313a` |

Historical October main `ef08c952affb1ed90a236ccdf4fe995775ed54b1` is no longer current. Keep exact historical acceptance pins.

## 2. ToolVault — prioritize the newer product line

All four listed PRs were open, unmerged drafts when inspected.

| Stage | Pin | Recorded scope |
|---|---|---|
| [P1.1 / PR28](https://github.com/VladChok/maya-toolkit/pull/28) | `aeac13c46a00188eb645f8f8ae7ff9aba079fc4c` | 83 logical families, 16 ancillary records, 418 provenance records. Existence is not working installation. |
| [P1.2 / PR30](https://github.com/VladChok/maya-toolkit/pull/30) | `e11155f59659b096a9ea63ab96cdb3b8d6b86f4e` | Local industrial HUD, Grid/Compact, search/categories, cards, inspector. 15 Chromium tests / 792 card/layout samples. Owner visual review remains scoped. |
| [P1.3 / PR32](https://github.com/VladChok/maya-toolkit/pull/32) | `5a002ff1e2b0db38f4ae9b08ba0f412045de56eb` | Native PySide6/QtWebEngine managed ZIP intake, persistent library, favorites/categories/icons, hash-based update and rollback. Offline only; no Maya execution permission. |
| [P1.4 / PR34](https://github.com/VladChok/maya-toolkit/pull/34) | `17cc005ab3569b997cd686594d5966d5cfd68891` | Read-only native Qt bridge to P1.3 library. Reported 18 core/Qt + 21 independent + 25 ordinary CPython Qt E2E checks. REAL_MAYA_HOLD; dispatch disabled. |

Visual references: [October Graphite SVG + standalone prototype](https://github.com/VladChok/maya-toolkit/tree/d437ea71ff50130defd9de23f0d6cdfe21f19850/handoffs/v1-d2-visual-prototype), [25 SVG icon study](https://github.com/VladChok/maya-toolkit/tree/fdef042cf7b9965e16cbd38d9776fb8704218bef/handoffs/toolvault-icon-study), [November HUD source](https://github.com/VladChok/maya-toolkit/tree/e11155f59659b096a9ea63ab96cdb3b8d6b86f4e/docs/ui/p12). Owner preference: tool icons/actions dominate; purpose/version/size concise, technical provenance available on demand. Do not regress to a text-heavy administrative table.

## 3. FORGE / Maya MCP — existing working evidence, not a new project

- [RC02 permanent record / PR25](https://github.com/VladChok/maya-toolkit/pull/25), `0a197cca8c3be8d8ed582c07db959a8c0a0e49de`: ACCEPTED_WITH_LIMITS / READY_FOR_QA_INTEGRATION; documentation-only candidate.
- [Code Mode P02 / PR35](https://github.com/VladChok/maya-toolkit/pull/35), `780caacbe4bf7f36851c91a803dcddba2a35013e`: GitHub reports merged; bounded read/plan reducers through existing bridge. Merge does not prove working-profile installation. Source report 214/214; scoped integration 44/44.
- [P03.5 / PR36](https://github.com/VladChok/maya-toolkit/pull/36), `20a0ef115365233223b1ee29924783693d59dad1`: open draft; enrolled client, read grant, main-thread timer, request ID, durable crash recovery/no replay.
- [P03.6 / PR37](https://github.com/VladChok/maya-toolkit/pull/37), `e6c522480392a41d219e66a345cef50819f12ffa`: open design draft, separate from implementation.
- [V1 / PR38](https://github.com/VladChok/maya-toolkit/pull/38), `b44a13ac5ddd3cbc76957c32d4ed05612385c357`: open draft, actual isolated Maya modeling; 135 reported local/Windows CI tests; deterministic Codex app-server planner was not model inference.
- [V1 + T3 stability / PR39](https://github.com/VladChok/maya-toolkit/pull/39), `ee06cf4f8ef3eb16e95ccae4cefc65bc097c2bb8`: latest identified stability candidate, open draft. Reported five actual local devstral:24b/Ollama + T3/OpenCode + Maya 2026.3 scenarios; 60 tool calls, 46 native invocations, 17 edits, complete Undo restoration; local and hosted 147/147. PRODUCTION HOLD; final independent FRIDAY review requested, not established by this inventory.

[Stability handoff and archives](https://github.com/VladChok/maya-toolkit/blob/75f12cc4f682aa1978737f994f7fb45339ea8fd8/docs/evidence/forge-t3-stability/ee06cf4/FRIDAY-HANDOFF.md) · [QA](https://github.com/VladChok/maya-toolkit/blob/ee06cf4f8ef3eb16e95ccae4cefc65bc097c2bb8/docs/architecture/forge/code-mode-v1/stability/QA-REPORT.md) · [Owner guide](https://github.com/VladChok/maya-toolkit/blob/ee06cf4f8ef3eb16e95ccae4cefc65bc097c2bb8/docs/architecture/forge/code-mode-v1/stability/OWNER.md) · [CI](https://github.com/VladChok/maya-toolkit/actions/runs/43476247544).

### MCP source entrypoints at PR39 pin

- `scripts/maya_toolkit/code_mode/mcp_server.py`
- `scripts/maya_toolkit/code_mode/p035/stdio_runner.py` and `stdio_ui.py`
- `scripts/maya_toolkit/code_mode/v1/mcp.py`
- `tools/forge_t3_mcp.py`, `tools/forge_t3.py`, `tools/forge_t3_suite.ps1`
- `Start-FORGE-V1.cmd`

Existing owner guide describes an isolated Maya fixture, then `Start-FORGE-V1.cmd t3-test --scenario B`. This is a reference, not an execution instruction or permission from this record. Check actual local versions and existing listener/profile first. No arbitrary script dispatch, automatic replay of UNKNOWN, or second commandPort. Protect user scenes. Crash trigger after earlier NVIDIA OpenGL/display resets remains unknown; Electron UI, other models and longer continuous runs were outside the reported stability coverage.

## 4. Preserve October ToolVault validator and launcher research

- C.4 offline scoped acceptance: `f006e636958beb8e72950328ecdc611a2b7d3602`; independent report `634d61e17f9678c0c53706066586675937f80aa4`. External trusted collector not accepted.
- B10 diagnostic evidence `e22a1fda5799275e28a9106920b1861ba4d71030`, historical OPEN/DEFERRED P3; do not convert failures into PASS.
- Native EXP-01 offline T1/T2: `8fcb80945453fe2e538dd86824454bd497d626ef` / `9ba8c5aa838253e8c08551c4a2a6c0e09b308a87`. Not Maya runtime.
- G4-D1.2 conditional design: `a2dd10c2ec631950e213e8f42476abd62f12bf7b` / A3 `847676b5b06dd180205bf8ee99cb0d17c66aa7f1`; frozen 497 proposed identities, not test passes.
- Separate [EXP-I0.2](https://github.com/VladChok/maya-toolkit/tree/codex/toolvault-native-g4-exp-i0-2-clean), `32d16d86a6a321e02027dcfdd5284d13a5ad2b2e`: chronology fix, 102 authored tests historically NOT RUN; do not combine with F-series.
- [F3 source and evidence](https://github.com/VladChok/maya-toolkit/tree/f021cc2bc368fa7dbaea72055b0bec5dd3aa8243): two recorded 38/38 non-privileged runs. F4/F5 named branches not found in current search. Real privileged ETW causal calibration, distinct P/C identities, full suite and Maya launcher acceptance remain unproven. R2 full-suite timing conflict remains historical open item, pending new evidence.

Decision proposal: park G4-F4 and EXP-I0.2 until comparing actual requirements against P1.3/P1.4 and FORGE V1. Existing FORGE runtime cannot be assumed equivalent to a general Python/MEL package execution sandbox. Reuse only compatible components/ideas with exact boundaries and tests. Do not delete historical research or weaken security guarantees merely because the owner needs a personal tool.

## 5. Related projects

- Asset Library: [EXP-03H1 activation branch](https://github.com/VladChok/maya-asset-library/tree/52f956aed7961dbbfb3beb74266bbaff89d846a2). Main and experimental branch are separate; runtime authorization/verification not refreshed by this record.
- CLEAR: [PR6](https://github.com/VladChok/clear-maya-ui/pull/6), `202d1f46e091e6972510c7b5061dc0ccd48b4fa2`: open draft; 104 isolated GUI and 55 unit/Qt checks reported; production installation/merge separate.
- VI ID Painter: [PR40](https://github.com/VladChok/maya-toolkit/pull/40), `e14c2aa984ea63353ee55f6e7e0d96b1764ac7f1`: QA_HOLD; target Painter 12.1.2 verification missing. Do not mistake 11.1.1 proof for 12.1.2.
- Source pins above are not proof of installed local builds. Existing working tools remain untouched.

## 6. Research index — 28 November

[FORGE / Maya Asset Library / ToolVault research index](https://docs.google.com/document/d/10i3H-ccivA0WJmL_vKQt_W18l7oj57kG/edit) · [FORGE Drive folder](https://drive.google.com/drive/folders/11bfrb3Y1jzLhIpahBDTVld22f2BCIWVO).

19 candidates read from the index. Suggested mapping:
- Catalog/preview: JAM Asset Manager, Open 3D Library, Universal Asset Browser (HOLD), Maya Asset Import Tool.
- Inspection/format/mesh: Maya Pipeline Inspector, OpenImageIO, Mayflower-glTF (pre-alpha), glTF-Validator, glTF-Transform, meshoptimizer/gltfpack, trimesh, mGear, Maya Asset Validator (deprioritized).
- USD/dependencies: Maya USD, OpenUSD, AYON Maya, AYON USD Resolver, AYON USD, Bifrost USD (exact source unresolved).

First examine JAM, Maya Pipeline Inspector and OpenImageIO against existing FORGE/Asset Library capabilities; evaluate missing functions only. Check actual source/license/CI/version/Windows support before adopting. Do not vendor upstream repos or import dependencies by default. Earlier weekly research history may be incomplete.

## 7. Deferred practical work (not currently authorized)

P00: verify local installed versions, existing ToolVault P1.3 library and P1.4 candidate; identify working/stale variants. Freeze existing configurations.
P01: resume FORGE/MCP on PR39 pin with a short isolated fixture regression and report first real blocker. Confirm status of existing acceptance and no production changes. No new MCP server from scratch.
P02: map ToolVault read-only discovery/metadata and explicit user invocation versus FORGE typed authorized scene operations. Test whether the existing bridge can serve a minimal adapter without adding a second transport, executing unreviewed ZIP content, or conflating package approval with scene grants.
P03: review actual HUD/CLEAR design against saved artwork; keep stable identities and minimal text.
P04: donor experiments one at a time on copies; only then decide whether old G4 tasks are necessary.

No deadline. Keep docs short and test real behavior when owner resumes. Final independent review only on the chosen release candidate. Preserve first failures, exact source hashes, test environment, logs, rollback and explicit HOLD. No automatic VM/ACL, elevated logger, tool installation, Maya session launch, main merge, or release under this documentation record.

## 8. Cross-chat handoff

Send this record to both ToolVault and FORGE/MCP coordinators. Ask them to use the pinned November branches, verify local state when resumed, and report one small concrete next task rather than rebuilding from zero. Asset Library and CLEAR should consume the common inventory, not duplicate the runtime or registry.

STOP — context preserved, no new implementation/execution authorization.
