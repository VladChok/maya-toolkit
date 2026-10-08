# Maya scripting patterns — extracted from uploaded reference material
Source lead: `Maya(1).zip / maya_tool_dev_knowledge.md`
Status: **CURATED TECHNICAL SUMMARY — not source transcription; no Maya runtime test in this import**.

## A. Viewport and selection architecture
- Distinguish `maya.cmds`, API 1.0 and `maya.api.OpenMaya` API 2.0. Only use `maya.OpenMaya` where an older API feature (e.g. screen picking) specifically demands it.
- Screen picking, viewport occlusion and projected selection need dedicated scene tests, especially with overlapped meshes.
- `selectMode`, `selectType` and `hilite` are global context-sensitive states. Snapshot and restore deliberately; avoid resetting them on every mouse move.
- `cmds.refresh()` may race selection/highlight changes; separate internal state from drawing and schedule updates carefully.
- `scriptJob("ToolChanged")` is not sufficient evidence that a tool was intentionally dismissed; guard context transitions.
- `draggerContext` callbacks and command strings require namespace-safe references, lifecycle cleanup and an explicit stop action.
- Maya component conversions and selection representations need normalization: face, edge, vertex and owner mesh have different state semantics.
- Keep a temporary outline/geometry layer for explicit visual feedback when Maya's default component highlight is ambiguous.
- Split `selection/model state`, `Maya adapter`, `drawing/UI`, and `export` into separately testable modules.
- Mock tests outside Maya cover pure logic only; reserve real viewport, context, selection and undo verification for a Maya session.

## B. ID-map workflow
- Store technical ID by mesh face or equivalent stable data, not by transient paint/selection UI.
- Keep a two-stage choice of color family and tone (e.g. B/G/R × three tonal slots).
- Enforce assignment validation and explicit color-set/face ownership checks.
- Export routines must specify resolution, map layout, color semantics and errors for missing/ambiguous data.

## C. UV-shell picker
- Clicking a visible face should resolve the intended connected UV-shell instance, not merely any geometric connected shell.
- Modifier semantics differ between press, drag, add and subtract actions; test independently.
- Identically shaped/touching/overlapping UV shells can still be distinct shell instances.
- Overlay and Maya native hilite are independent feedback channels. Temporary feedback geometry must be cleaned up.
- Apply operations should use controlled internal selection state, not assume the visible highlight accurately represents it.

## Verification requirements
1. Build synthetic meshes covering occlusion, touching UV islands, overlapping shells and component conversion cases.
2. Test lifecycle: start/stop, tool change, undo/redo, switching objects, scene reload, repeated UI open/close.
3. Record Maya version, Python/Qt version and screenshot/log of each behavior.
4. Treat source's historic 'working' language as provenance only until retested.

## Privacy boundary
Curated summary intentionally excludes user profiles, workstation paths, private projects and all historical raw chat snapshots. Review the uploaded source before deciding whether to store a redacted full-length version in the repository.
