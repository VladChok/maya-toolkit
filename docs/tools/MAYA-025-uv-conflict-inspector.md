# MAYA-025 · UV Conflict Inspector

Use this read-only inspection when a mirror bake reports an overlap or when checking which parts of an atlas a candidate could change. It uses the MAYA-024 scene snapshot, clipping, rasterization, sampling and padding rules. MAYA-001 picks shells interactively and MAYA-002 documents a padding viewer. Neither exposes this per-pixel comparison.

## Run in Maya

Put the repository's `scripts/` on Maya's Python path. Work in an isolated scene containing every consumer of the atlas. For a combined mesh, pass disjoint `source_faces` and `target_faces` as in MAYA-024.

```python
from maya_toolkit.uv_conflict_inspector import inspect_scene
from maya_toolkit.mirror_texture_transfer import Settings

report = inspect_scene("paintedLeg", "oppositeLeg", "D:/asset/BaseColor.png",
                       comparison_sizes=[(512, 512), (2048, 2048)])
print(report["status"], report["issues"])
```

The API returns a JSON-compatible report. To audit a proposed PNG, also pass `candidate_path`. The inspector never edits UVs, assigns a material, or publishes a texture. The full scene and file hashes are rechecked on return. The standalone equivalent is `inspect(source, target, protected, image, atlas_complete=True, candidate=None)`.

## Read the evidence

- `overlaps` lists positive areas, triangle IDs, clipped polygons, area in UV² and square texels, center counts, shared bilinear support, and affected target shell boundaries. Source-only stacking is explicitly read-only. Triangle IDs index the snapshot's triangulation. Shell identifiers are local labels derived from shared geometric edges and identical corner UV coordinates. Distinct Maya UV IDs at coincident coordinates can share a label. Conflict and write tests use the actual triangle UVs independently of those labels.
- `duplicate_writes` compares all multiply covered target texel centers, including touches without positive area. Pixel coordinates use a top-left origin. It compares rounded RGB/RGBA from the same bilinear source lookup used by MAYA-024. A differing witness proves ambiguity. Agreement at a finite set of points cannot certify an entire overlapping chart.
- `sampling` gives target center coverage, contact with each protected consumer, possible writes into the configured gutter, and filter support outside the writable region. Each texel's base-level bilinear support is a square of radius one around its center. Triangle–square separating-axis tests conservatively include boundary contacts. Adjacent triangles can legitimately share filter taps. For a candidate, `writes` compares actual changed pixels with the protected read footprint, allowed surface/gutter mask, and original alpha.
- `comparison_sizes` recomputes overlap center/support counts on up to three different grids. It makes no color claims at hypothetical resolutions. Run again with a different `Settings(padding=...)` to compare gutter behavior.
- `ISSUES_FOUND` and `DIAGNOSTIC` stop automated publication. Budget exhaustion, degenerate UVs, missing materials and invalid scopes have explicit diagnostics. The geometry check can be unavailable while the report still shows UV evidence. `INSPECTED` describes the requested UV/write checks only. MAYA-024 must still verify correspondence, coverage and normal/alpha constraints.

The reported area threshold is MAYA-024's existing 1e-12 UV². The separate texel-center check also covers contacts below this area threshold. Single 0–1 tile, one Maya UV set, RGB/RGBA8 PNG, clamped base-level sampling. Mips, anisotropy, wrap and material-node UV transforms are outside the proof. Use the target application's own QA for those modes. Inspection budgets cover pixel count, total region pairs, 64M raster-box samples and up to 256 detailed overlaps. A truncated analysis returns a diagnostic.

## Squid and safe repair

The first reported pair (680/881) covers 0.04449 texel² at 1024² with no shared center. The full scan found two more pairs. Triangles 881/886 cover two common centers and request different red values at pixel (856, 426). The original remains `OVERLAPPING_UV` even with the exact symmetry proof enabled.

On a new Maya Binary copy, moving target UV ID 424 by 0.30001 texel separates all three pairs. The source UVs, UV indexing, polygon winding, geometry, material assignments and the other eleven meshes were checked after reopening the file. The repaired target has 79,277 singly owned texels. The 1024² bake changes no protected base-level texture taps. At padding 4, three potential target filter taps remain outside the guarded gutter and keep their original color. No threshold, triangle list or transfer-region exclusion was changed for the asset.

One vertex of each leg crosses the midplane. For a case like this, `Settings(exact_crossing_pair=True)` enables a separate bounded geometry proof for MAYA-024 and MAYA-025. It requires opposite centroids, at most one crossing beyond normal numerical tolerance per side, penetration at most 0.01% of projected pair span, and **exact equality** of every reflected vertex with a unique partner. Full topology, winding and normal checks still apply. Ordinary runs retain the original strict separation rule. A UV overlap still blocks both modes.

Reproduce the case in a disposable Maya standalone process, providing the original fixture and a new output directory.

```text
mayapy tests/maya_uv_conflict_squid.py --mesh Squid_1.fbx --texture tex.png --output NEW_DIRECTORY
```

The fixture checks both input hashes before using its recorded corner and edge. Its repair coordinates belong only to this asset. For another character, inspect first and review a new repair on a separate copy. Cancel by discarding the new scene/texture pair or reopening the original. See the [execution record](../../tests/evidence/uv_conflict_inspector_squid.json) for the reviewed candidate hash and view evidence.

## Maya Agent Inspector handoff

1. **INSPECT** the original with complete atlas scope and a real texture. Retain fingerprints, resolution, padding and filtering assumptions.
2. **ISSUE** records the regions, triangle IDs, continuous areas, shared texels and a conflicting color witness if available. Keep all unresolved issues actionable.
3. **TOOL SELECTION** chooses separate-copy UV repair for ambiguous writes. Source-only stacks can remain read-only. A mismatched geometry proof needs its own investigation.
4. **FIX** only the reviewed target corners in a new asset. Reopen it and compare all other mesh data, assignments and original file hashes.
5. **VALIDATE** with a fresh inspector run and MAYA-024 preview. Re-inspect with the candidate PNG, review four views and publish a new file only after acceptance. Track unit tests, Maya runtime, visual scope and production independently.
