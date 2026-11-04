---
name: maya-mirror-texture-transfer
description: Mirror existing hand-painted BaseColor between Maya mesh regions using verified geometric correspondence, including different UV layouts. Use for symmetric limb texture transfer and its diagnostics; not for texture generation or automatic mesh repair.
---

Use the implementation registered as `MAYA-024` in this repository's
`contracts/maya_knowledge_index.json`. Read
[the tool card](../../docs/tools/MAYA-024-mirror-texture-transfer.md) for inputs,
Maya calls, limits and publication. Run existing code rather than writing another
FBX parser, flipping a UV rectangle, or generating a replacement painting.

Choose source and target from the user's direction or visible finished artwork;
ask only if their artistic intent is ambiguous. Do not infer quality from L/R names.
Require the mesh, BaseColor and full protection scope for other atlas consumers.
Use Maya API snapshots on the host main thread; keep geometry algorithms outside
Maya. The adapter protects all scene meshes, so an isolated asset scene may be
needed when unrelated UV atlases prevent a conservative result.

Generate a new preview directory with `maya.prepare`. Inspect its JSON diagnostics
before any candidate PNG and review Front, Back and both 3/4 views against the
source artwork. `READY_FOR_REVIEW` is an analysis result, not visual verification.
Do not override a target UV conflict, missing material, normal mismatch or uncertain
geometry correspondence by broadening tolerances. Return the diagnostic and its
triangle IDs/error bounds when P01 cannot establish a safe transfer.
Route a writable overlap to [MAYA-025](../maya-uv-conflict-inspector/SKILL.md)
before selecting a separate-copy repair. Re-run both tools on the saved copy.

Publish through `maya.publish_preview(..., reviewed=True)` only after actual review
within the user's authorized scope; it rechecks the scene, input and preview hashes.
Publication writes a new PNG and does not assign materials. Respect a separate
request before changing a working scene. Undo is restoring the original texture
path after any manual assignment, or discarding the newly generated files.

Report unit tests, Maya runtime, visual QA and production readiness separately,
with fixture/version scope. Current evidence is linked from the tool card. Never
promote an earlier one-off asset result to validation of this implementation.
