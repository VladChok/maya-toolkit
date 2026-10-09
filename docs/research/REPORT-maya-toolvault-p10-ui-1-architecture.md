# ToolVault P10.UI.1 — Internal/External UI Donor Comparison and Architecture

**Status:** RESEARCH + DESIGN ONLY / PARTIAL REGISTRATION / TAKE=0
Date: 2026-10-10

## External donor source gate
The task references `TOOLVAULT-P10-UI-EXTERNAL-DONOR-RESEARCH-v0.1.md` with **19 candidates**, but that report was not located in checked accessible GitHub trees or Project file search. Therefore **0/19 external candidate records are individually admitted**. External catalog is intentionally an empty array with `BLOCKED_SOURCE_NOT_LOCATED`; no invented URLs, commits, licenses, attribution or rankings. Request the report's exact GitHub URL/ref or attach the document before external admission.

## Internal source-level findings
The [UI donor catalog](../contracts/REGISTRY-maya-toolvault-ui-donors-v0.1.json) pins 14 candidate file paths to checked repository tree commits (Git tree ref resolving to main at review). These are source-located only; no P10 runtime tests were run.

| Function | Internal source | Classification | Limitation |
|---|---|---|---|
| Catalog tree / display filters | [Graph_UI display-tree](https://github.com/VladChok/Graph_UI/blob/23bb4ba2b5ec069713f40da2de6d20fa4af34b3e/lib/display-tree.mjs) | ADAPT | Graph-node identity != file/tool identity |
| Client state and API | [Graph_UI editor store](https://github.com/VladChok/Graph_UI/blob/23bb4ba2b5ec069713f40da2de6d20fa4af34b3e/ui/editor/store.js) | PATTERN ONLY | Includes mutation and undo |
| Three-panel shell | [Graph_UI styles](https://github.com/VladChok/Graph_UI/blob/23bb4ba2b5ec069713f40da2de6d20fa4af34b3e/ui/styles.css) | ADAPT | Layout/theme must be reconciled |
| Semantic zoom | [Graph_UI layout](https://github.com/VladChok/Graph_UI/blob/23bb4ba2b5ec069713f40da2de6d20fa4af34b3e/ui/editor/layout.js) | REFERENCE | Not needed in first slice |
| Design tokens | [ReelGen tokens](https://github.com/VladChok/ReelGen/blob/987089ae67d17a4a775aaf3c321f17e40897cac6/ui/tokens.css) | ADAPT | Competes with Graph_UI palette |
| Semantic icons | [ReelGen registry](https://github.com/VladChok/ReelGen/blob/987089ae67d17a4a775aaf3c321f17e40897cac6/ui/icons/registry.mjs) | ADAPT | Limited icons; rights not audited |
| Read-only view separation | [ReelGen preview](https://github.com/VladChok/ReelGen/blob/987089ae67d17a4a775aaf3c321f17e40897cac6/preview/app.mjs) | PATTERN ONLY | Reel-specific renderer |
| Search engine | [knowledge_app FTS5](https://github.com/VladChok/knowledge_app/blob/86c1717f61584e1d845bfd0d78ff50996fec7997/knowledge_app/context/search.py) | ADAPT | Media-specific schema |
| Search UX | [knowledge_app Qt search](https://github.com/VladChok/knowledge_app/blob/86c1717f61584e1d845bfd0d78ff50996fec7997/knowledge_app/ui/search_panel.py) | REFERENCE | PySide6 not browser |
| Review UX | [knowledge_app review](https://github.com/VladChok/knowledge_app/blob/86c1717f61584e1d845bfd0d78ff50996fec7997/knowledge_app/ui/review_board.py) | REFERENCE | KEEP/MAYBE/REJECT must not map to install status |
| UI canon | [design-engine](https://github.com/VladChok/design-engine/blob/a7b07c1f90d9579765b48f0deefb7f41d4b999cd/DESIGN.md) / [ux-lib](https://github.com/VladChok/ux-lib/blob/94bd2e3d251351b4aa1379b0cc25cbf696bad884/DESIGN.md) | REFERENCE | Design contract precedence to decide |

## P10.0 architecture input
P10.0 authoritative design document not independently located in inspected sources. The following is a **P10.UI.1 PROPOSAL**, not a claim that P10.0 has already accepted these module boundaries.

### Proposed browser UI modules
1. `ToolCatalogView` — read-only tree/list of tool records, sort/filter/search state, stable IDs, empty/error/loading.
2. `ToolInspectorView` — selected tool metadata, source fingerprints, compatibility, evidence, license state and unknown fields.
3. `SourcePreviewView` — escaped text preview, line numbers and bounded file excerpt, no evaluation, no plugin loading, no executable HTML.
4. `UIState` — selection, view preferences, keyboard navigation; ephemeral and independent of installed-state authority.
5. `ToolVaultReadAPI` — typed read-only projection boundary; source data supplied by backend, never direct unrestricted filesystem access.
6. `UITheme` — canonical tokens, semantic icon IDs, accessibility states; no competing token namespaces.
7. `EvidenceStatus` — source-verified/tested/runtime/rights distinctions with links to source and proof, no automatic promotion.

### Proposed component registry schema
`component_id, source_repo, source_commit, source_path, framework, category, interface_contract, dependencies, license_spdx, attribution, evidence_refs, test_status, reuse_verdict, admission_state, take`.
Store `UNKNOWN` explicitly, require exact source commit and license gate before importing code. External and internal components share schema, but remain separate origin sets. No unverified external row.

### Layout proposal
Three columns: **Catalog** (tree/search/filters) → **Inspector** (metadata, evidence, compatibility) → **Code Preview** (escaped bounded text with source line references). On narrow screens, collapse inspector/preview into a navigable detail view without losing context. Keyboard: arrows, Enter, Escape and Ctrl+F only where they do not override native text editing. No automatic install controls in first slice.

### API proposal (design-only)
`GET /api/v1/catalog?query=&category=&cursor=&limit=` returns `{items,next_cursor,revision}`.
`GET /api/v1/tools/{tool_id}` returns `{tool,source,evidence,compatibility,license,status,revision}`.
`GET /api/v1/tools/{tool_id}/source?offset=&limit=` returns bounded `{source_id,revision,lines:[{line,text}],truncated}`.
`GET /api/v1/health` returns read-only service health.
No `POST/PUT/PATCH/DELETE` endpoints in the first vertical slice. All file paths backend-confined, IDs opaque, output escaped; max page sizes and source-size bounds. Versioned errors: `{code,message,request_id}` with no sensitive absolute paths.

### Proposed minimal UI stack
**Vanilla browser JS modules + CSS variables + local read-only HTTP JSON**. This is the smallest demonstrated internal pattern (Graph_UI/ReelGen) without adopting a third-party component framework prematurely. Design-engine L1 is a *candidate* token authority subject to Architect reconciliation; ReelGen icon registry is a donor pattern, not approved copy. Search may start with bounded server filtering; FTS5 only after catalog semantics/scale are known.

### Read-only first vertical slice — proposed, NOT ISSUED
Fixture-backed catalog list/tree → select tool → inspector evidence/status → source preview (plain escaped text). Prove stable selection, deterministic filtering, no filesystem traversal, no executable source, no mutation API, no status promotion, keyboard access and empty/error states. Do not connect Maya or P8 installer. Implement only after a separately approved task.

## Collision/ownership gates
- Graph_UI projection is not a real file tree; adapt model contract, not graph executor.
- Graph_UI CSS and ReelGen tokens overlap; Architect chooses one canonical token namespace.
- Qt review/search widgets are behavioral references, not browser components.
- Graph_UI and ReelGen servers have unrelated mutation/execution features; do not import their servers into read-only ToolVault.
- License and attribution **NOT AUDITED** for every donor. No code import permitted.
- Installed-state authority remains outside UI; UI is a read-only consumer.
- External donor comparison **INCOMPLETE** until the 19-candidate report is supplied.

## Architect decision points
1. Supply pinned P10.0 architecture and external donor report, reconcile rather than invent.
2. Approve canonical tokens/icon policy and read-only API projection.
3. Decide catalog identity and evidence status mapping (no false PROVEN).
4. Choose license admission criteria for any future code import.
5. Issue separate implementation task only after review.

**STOP: P10.UI.1 RESEARCH + DESIGN / TAKE=0.**
