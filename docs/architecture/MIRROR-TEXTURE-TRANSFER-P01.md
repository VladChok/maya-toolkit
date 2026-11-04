# Mirror Texture Transfer P01: design and source audit

## Existing systems inspected

Review date: 2026-11-04. Only `maya-toolkit` is changed.

| Source | Reviewed revision and findings | Decision |
|---|---|---|
| `VladChok/maya-toolkit` | `ef08c952affb1ed90a236ccdf4fe995775ed54b1`; README, knowledge index, P9 component registry/capability matrix, P10 UI architecture, recovered UV picker/ID-map source and recovery reports. No runnable current test suite or geometry-based texture transfer on main. | Extend the existing index and proposed scripts/tests/docs folders. |
| `VladChok/dcc-control-layer` | `ecce36da352a3f4a627deafdca9492fe915c81e6`; README, shared protocol and verification boundary. Main contains contracts, not an extracted Maya texture algorithm or runnable tests. | Reuse the delivery/verification distinction; no new bridge or transport. |
| `VladChok/maya-asset-library` | `939363f7ca8fdb8aae552509d78d767d4fc4ed0c`; README, tree and A4 architecture proposal. Main is research, not a reusable inspector/texture-transfer implementation or test suite. | Follow immutable-snapshot/source-preservation boundaries. No service edits. |
| Local ToolVault development | Existing later checkout `8462d93` has Registry/browser donor experiments, outside current main. | Read only. Do not include its unrelated commits or replace installed-state authority. |
| Previous production work | Local Squid geometry mirror scripts and the Sid Maya work's snapshot/readback pattern. Source paths and private art stay outside Git. | Generalize array transfer and readback; do not import the ad hoc FBX parser, rig code or user assets. |

The recovered ID Map Picker already has `_fill_triangle`, ID-color rasterization,
padding and a PNG writer. Its constant-ID export is not surface color resampling:
it cannot map a destination texel through mirrored triangle corners. Importing
its monolithic Maya UI would also bring unrelated state. P01 uses an independently
tested NumPy sampler with protection masks rather than duplicating that tool or
altering preserved recovery originals. Pillow is limited to lossless PNG I/O and
review images; the geometry core does not need it or Maya. NumPy is used for
immutable mesh arrays, correspondence and barycentric sampling.

## Chosen boundary

`Mesh` carries world-space vertices, actual Maya triangle indices, per-corner UVs,
material identities and authored corner normals. `Plane` can be explicit or found
from centroid displacement, world axes and PCA candidates. All viable candidates
must separate the two regions and pass bijective vertex, exact triangle-topology,
distance and normal tests; multiple fitting planes are a diagnostic.

P01 accepts symmetry within numerical export tolerance, not a configurable broad
approximate match. Different topology, appreciable asymmetry, bad normals or
unproven correspondence produce diagnostics. The prior one-off shorts projection
is not silently generalized into a production nearest-surface solver.

Source UV stacking is reported but can be sampled safely because the source
surface and its corner UVs are already known. Positive-area overlap on the writable
target or between it and another protected region is refused, including overlaps
too small to contain a texel center. Distinct UVs sharing one texel are also refused.
Source bilinear footprints cannot read another protected surface. Zero authored
normals can use paired geometric face normals for orientation checking, with a
warning; nonfinite normals remain errors. No mesh normals are rewritten.

The Maya adapter snapshots all non-intermediate scene meshes and protects their
other regions. This deliberately overprotects unrelated atlases. Multi-UV-set and
instanced shapes are diagnostics in P01. Work on an isolated character scene when
unrelated geometry prevents conservative scope construction; do not weaken the
scope assertion to get a successful result.

Preview generation makes a fresh directory and never assigns a material. Publication
rechecks scene identity, world transforms, evaluated geometry/UV/normals/materials,
selection, frame and scene state, input texture hash and candidate hashes. It writes
only into a fresh destination directory. The published file is ready to be assigned
manually; publication does not mean Maya material state has been changed or verified.

## Evidence boundary

See [the validation record](../../tests/evidence/mirror_texture_transfer_p01.md).
The current original Squid fixture is **DIAGNOSTIC**, not a successful new asset:
the strict continuous check detects a target UV intersection between triangles
680 and 881, area `4.2432001412517906e-08` UV². At 1024² that is roughly 0.0445
square texels. The earlier one-off script checked texel-center conflicts and did
not detect this subpixel overlap. P01 does not silently ignore it or regenerate
the previously delivered artwork. This is a deliberate, tested acceptance limit.

## Next modules

1. UV conflict/padding inspector: mark exact polygons, subpixel overlaps and filter
   footprints; reuse these diagnostics rather than introducing another rasterizer.
2. Nearest-surface transfer for asymmetry/different topology, with BVH, distance and
   normal limits, disconnected-surface ambiguity checks and spatial error heatmaps.
3. Atlas-consumer/material graph inspection to narrow all-scene protection safely.
4. Asset preflight snapshots and non-destructive repair plans, consumable by Asset
   Library after its own integration review.
