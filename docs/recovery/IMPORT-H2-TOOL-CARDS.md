# IMPORT_H2 — Maya tool-card consolidation

Date: 2026-10-08  
Origin: user-uploaded `MAYA.zip` and `Maya(1).zip`  
Form: **curated technical reconstruction**, not raw archive copies or recovered code. Descriptions preserve functional requirements without original local paths, profiles, client-specific assets or machine identifiers.

## UI, workflow and automation

### MAYA-013 — UI, hotkeys, viewport
Sources: `maya_GPT/full/maya-ui-hotkeys.json`, `MAYA_cloude/full/maya-ui-hotkeys-icons-001.json`, `maya_GPT/full/viewport-wireframe-clipping.json`.
- Distinguish default Maya transient press-and-hold modes from saved custom hotkeys.
- Capture shelf icon sizes and correct toolkit icon resolution; verify high-DPI behavior independently.
- Orthographic wireframe presentation requires reviewing selection highlighting, X-ray and depth clipping instead of blindly changing scene geometry.
- Restore changed UI preferences rather than assuming all Maya installations share the same layout.

### MAYA-016 — Custom UV Snapshot
Source: `maya_GPT/full/custom-uv-snapshot.json`.
- Snapshot styling should expose UV line width, UV-shell border width, tile-frame width, foreground/background colors.
- Shell-border detection and QImage/QPainter processing can be isolated from Maya commands, enabling offline image tests.
- Changes to border drawing and snapshot output must be tested with overlapping UV islands and non-default image sizes.
- Historic completion/repair statements are not accepted as a fresh Maya verification.

### MAYA-017 — One-click Maya Screenshots
Source: `maya_GPT/full/one-click-screenshots.json`.
- Single shelf action captures current viewport to a timestamped PNG in a selected output directory.
- Shift+click selects/changes the remembered target folder; ordinary click writes without another dialog.
- Validate file-write errors, viewport selection, UI chrome inclusion and HiDPI output on the actual Maya version.

### MAYA-018 — Rig Ref Loader
Source: `maya_GPT/full/rig-ref-loader.json`.
- Temporarily import an FBX reference mesh as a partially transparent, non-selectable preview against the active rig.
- Imported reference should be isolated from production hierarchy and safely removable without disturbing the existing rig or controls.
- Verify selection visibility, undo, repeated load/unload, and restoration of scene state.

### MAYA-019 — Center Pivot
Source: `MAYA_cloude/full/maya-center-pivot-001.json`.
- Compact shortcut/tool command to center the pivot on selected objects.
- Check support for multiple meshes, transforms and undo behavior; no standalone source script was supplied.

### MAYA-021 — Live Thickness
Source: `MAYA_cloude/full/maya-live-thickness-001.json`.
- Keep editable source surface separate from protected, nonselectable solid-thickness preview.
- Changes to the input surface should refresh the thickness preview without destructive duplication of source geometry.
- Verify dependency graph lifecycle and cleanup of preview objects before production promotion.

## Modeling / UV

### MAYA-003 — UV Quick Tools
Source: `maya_GPT/full/uv-quick-tools.json`.
- Compact Maya 2026.3 / PySide6 tool exposing frequent UV Toolkit operations.
- Commands should use native Maya functionality; UI and command dispatch should be separate.
- Cross-reference existing knowledge dossier, not duplicate the 58 KB content.

### MAYA-004 — Smart Hard Edge
Source: `maya_GPT/full/smart-hard-edges.json`.
- Geometry-aware logical Smart Loop for character topology with triangles and poles.
- Edge chain preview must remain separate from explicit Hard/Soft assignment; ambiguous continuations should stop rather than guess.
- Preserve distinct evidence for tests run with mocks versus live Maya.

### MAYA-002 — UV Checker interoperability
Source: `MAYA_cloude/full/maya-uv-checker-interop-001.json`.
- Checker mode should temporarily override the target's existing material assignment and restore it exactly when disabled.
- Preserve multiple-object and per-face assignments, shader group associations, and references where possible.
- This is an interoperability requirement, **not** the executable UV Padding Visualizer source.

### MAYA-009 — Modeling Pie Menu
Source: `MAYA_cloude/full/maya-modeling-pie-001.json`.
- Two-stage interaction: Alt+A arms a modeling radial popup, subsequent left mouse press selects an option.
- Diagnose hotkey interference and active tool contexts; cleanly cancel when dismissed.
- No `.mel` shelf implementation supplied in these ZIPs.

## Shader/material workflow

### MAYA-020 — Final Uber Shader Tool
Source: `MAYA_cloude/full/maya-final-shader-tool-001.json`.
- UI-assisted assignment of material variants following folder and texture naming conventions.
- Handle category/variant and optional maps without assuming all maps exist.
- Original tool source absent. This is distinct from `MAYA-006` VALUE + ID gradient viewport preview.

### MAYA-020 — Material naming conventions
Source: `MAYA_cloude/full/maya-uber-conventions-001.json`.
- Parse a neutral asset stem into category, quality tier and variant for material/texture lookup.
- Preserve explicit suffix conventions for basecolor, masks and optional emission.
- Treat source's historical studio-specific naming as contextual only; no private project or asset names are reproduced here.

## Research / methodology

### AI-assisted Artist Environment
Source: `maya_GPT/full/custom-artist-environment.json`.
- Build small task-focused artist utilities atop Maya rather than a monolithic replacement UI.
- Reuse adapters, evidence-backed command mapping, safe undo and rollback behavior.
- Keep shared DCC-control ideas in the separate cross-application core.

## Sources not promoted
- Full original L3 JSON cards remain in the uploaded archive, not copied verbatim.
- Maya programming methodology was previously summarized in `docs/maya-api/viewport_selection_patterns.md`.
- Memory snapshots, private conversation dumps, personal profiles, system folder listings, and copied general Library Standard documents are outside this import.

## Evidence rule
Every bullet here is an imported **historical design/workflow claim**. No fresh live Maya tests were performed during H2.
