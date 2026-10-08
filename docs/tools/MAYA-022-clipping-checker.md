# MAYA-022 — Clipping Checker (recovered design dossier)

**Provenance:** `Maya(1).zip / vlad_chok_maya_clipping_checker_tool_knowledge.json`, version indicated by source: **0.7**.  
**Evidence level:** KNOWLEDGE_RECOVERED, not SOURCE_RECOVERED. This document is a technical summary; no original executable source was supplied and no Maya process was run during this intake.

## Goal
Given an artist-selected hair, beard, helmet or other accessory mesh, batch-check intersections against a folder of FBX head variants. Report affected vertex count per head, support viewing a problematic head with scalp, and select original offending vertices for manual correction.

## Key contract
- **Non-destructive:** read vertex positions; do not alter the original artist mesh.
- **Transient head imports:** use per-import namespaces, clear temporary heads and unused shading nodes after each check and preview.
- **Scalp allowance:** a small natural penetration zone around a specially named `_scalp` mesh is valid; deeper penetration or penetration outside that zone is a violation.
- The head test considers both solid-inside collision and the root/scalp exception; raw intersections alone are not sufficient.
- Each result row binds to the original FBX path. Sorting must never desynchronize a visible row from its source result.
- Provide the affected *original mesh* vertex selection as the correction target.

## Architecture recovered from knowledge
- `MeshQuery`: mesh DAG, cached acceleration parameters, bounding-box prefilter, inside/outside ray-cast parity, closest-point surface distance.
- `_ResultTableItem`: typed/numeric sort keys rather than lexicographic display-string ordering.
- `ClippingCheckerUI`: folder, configurable epsilon/root tolerance, batch CHECK ALL HEADS, results, progress, worst-head action, viewport preview controls, vertex selection.

## Source-described v0.7 behavior
- Shallow-root allowance and scalp logic restored.
- Depth computed internally for allowed-root decisions; standalone depth table column removed.
- Numeric sorting on vertex counts; selection and preview lookup by FBX path.
- Default folder name `Head_scalps` is only a convention, not a verified machine path.

## Historical test evidence (source claims; not repeated)
The source dossier reports Python static analysis, Qt offscreen table-sort checks, Maya-stub UI smoke tests, and synthetic geometry cases. This does **not** establish end-to-end execution on real Maya 2026.3 with production FBX files.

## Known blockers and risks
1. No actual `clipping_checker.py` module or original test fixtures were included.
2. Incorrect or missing `_scalp` names invalidate the root allowance; missing collision meshes are errors.
3. Open collision meshes can break parity-based inside/outside checks.
4. Epsilon affects several tolerances simultaneously (hit merging, bbox padding, scalp boundary).
5. Temporary import cleanup and references require live Maya testing; a sandbox stub cannot prove scene cleanliness.
6. Qt sorting, repeated previews and selecting offending vertices must be tested after resorting tables.
7. Preserve per-head diagnostic evidence before promoting this tool to production.

## Proposed live acceptance
Import 3 known head variants with one scalp each; run batch check on a test hair mesh, inspect counted violations, sort in both directions, preview middle/worst head, select offending original vertices, clear preview and verify namespace/material cleanup. Record Maya version and log.

**Decision:** keep MAYA-022 as LEAD + RECOVERED_KNOWLEDGE; no production code or runtime proof.
