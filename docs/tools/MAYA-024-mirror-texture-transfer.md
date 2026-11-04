# MAYA-024 — Mirror Texture Transfer

Use this tool to mirror existing hand-painted BaseColor from one explicitly chosen
limb/region to its opposite. Different 0–1 UV layouts are supported. Source artistry
is selected by the caller; names or color statistics do not establish which side is
finished. The implementation uses geometry, not image generation or UV flipping.

## Inputs and outputs

- Evaluated source and target mesh paths, or disjoint face-ID lists in one mesh.
- An 8-bit RGB/RGBA BaseColor PNG. Optional explicit plane and bounded settings.
- A complete protected atlas scope. The Maya adapter conservatively snapshots
  every non-intermediate scene mesh and protects everything outside the target.
- New preview and publication directories; existing directories are refused.

Successful analysis emits `BaseColor_Preview.png`, `Changed_Mask.png`,
`Atlas_Comparison.png`, Front/Back/Left_3-4/Right_3-4 comparisons and
`Transfer_Report.json`. Status is `READY_FOR_REVIEW`, never a visual PASS.
A diagnostic run writes only its report and no candidate texture.
Explicit publication copies the reviewed candidate as `BaseColor_Mirrored.png`
along with its report. It does not assign it, import a file, or save the scene.

## Maya invocation

Put the repository's `scripts/` directory on Maya's `sys.path`, or install the
package in a suitable interpreter. Keep the source assets intact.

```python
from maya_toolkit.mirror_texture_transfer import maya as mirror

preview = mirror.prepare(
    source="character:paintedLeg",
    target="character:oppositeLeg",
    texture_path="D:/asset/BaseColor.png",
    preview_directory="D:/review/mirror_run_001",  # must not exist
)
# Read Transfer_Report.json and inspect all four views against the original.
# This call is explicit after review and rechecks scene + input/candidate hashes:
result = mirror.publish_preview(preview, "D:/review/mirror_result_001", reviewed=True)
```

For two regions of one combined object:

```python
preview = mirror.prepare("character:body", "character:body", texture_path, new_preview_dir,
                         source_faces=painted_face_ids, target_faces=opposite_face_ids)
```

Calls run on Maya's main thread. The adapter uses API 2.0 triangulation and
face-corner UVs/normals, not a fan triangulation guess. Missing materials and UVs
are explicit errors. It never changes the active UV set or selection.

## Python / file workflow

```python
from maya_toolkit.mirror_texture_transfer import Mesh, Plane, Settings, transfer
# All arrays are copied into immutable snapshots.
candidate = transfer(source_snapshot, target_snapshot, all_other_regions, rgba_pixels,
                     atlas_complete=True, settings=Settings(padding=4))
print(candidate.report)  # image is None for DIAGNOSTIC
```

Without Maya, supply snapshot JSON containing `source`, `target`, `protected`
and `atlas_complete: true`. Each mesh has `name`, `vertices`, `triangles`,
`uv` shaped T×3×2, `materials` shaped T, and optional `normals` shaped T×3×3.
Optional top-level `plane` is `{normal: [nx,ny,nz], offset: d}` for n·p=d;
`settings` overrides the `Settings` dataclass fields.

```text
python -m maya_toolkit.mirror_texture_transfer snapshot.json BaseColor.png new_preview
```

The CLI exits 0 only when a review candidate was generated, 2 for a diagnostic.
It does not parse arbitrary FBX itself; use the Maya snapshot API for DCC data.

## Limits and failure interpretation

- P01 requires matching triangle topology and mirrored geometry within numerical
  tolerance. Meaningful asymmetry or different triangulation is diagnostic; no
  uncontrolled projection fallback. Scale-relative tolerance defaults to 1e-6,
  absolute 1e-9; the configured tolerance is recorded.
- Single UV tile and single Maya UV set. Instancing is not supported yet.
- Default budgets: 2K² pixels, 4 million vertex pairs, 20 million UV pairs.
  These are conservative CPU tools, not high-poly production accelerators.
- Source UV stacks are reported, but writable target overlaps and shared texels
  with other surfaces are refused. Source sampling footprints are checked too.
- RGBA alpha is preserved; differing mapped source/target opacity is diagnostic.
  PNG palette, 16-bit, EXR, UDIM, tangent-space normal maps and displacement maps
  are outside P01. Additional map semantics must be implemented explicitly.
- Existing source seams remain authored content. Padding up to 4 px by default
  reduces gutter bleed on the destination but does not retouch the source.
- Multiple UV atlases in one Maya scene can be conservatively blocked because
  every mesh is protected. No implicit material graph or UV-placement assumption.
- CPU BaseColor review images are not VP2, V-Ray, Arnold or Roblox verification.
  Review the actual material in the intended host before production use.

The report includes issue codes, UV triangle pair/area for conflicts, detected
plane, distance/normal bounds, source/mesh fingerprints, coverage and protected
write counts. Do not publish a `DIAGNOSTIC` result or widen tolerances simply to
remove a failure. Known original Squid fixture: subpixel target UV overlap is
rejected; see [recorded evidence](../../tests/evidence/mirror_texture_transfer_p01.md).
For complete overlap classification, or an exact pair with a single tip crossing
the midplane, see [MAYA-025 and the Squid repair](MAYA-025-uv-conflict-inspector.md).
The separate repaired asset has its own verification record.

## Validation and safe cancellation

Run `python -m unittest discover -s tests -p "test_*.py" -v` from repository root.
Run `mayapy tests/maya_runtime_smoke.py --output NEW_DIRECTORY` in an isolated
standalone process; do not execute that fixture runner inside a working scene.
The runner deliberately creates and resets its own disposable scene.

Cancel a preview by discarding its new directory. The tool has no scene edits to
undo. After manual assignment of a published PNG, restore the original file-node
path to revert. No automatic deletion of user files or automatic material swap.

Current validation is fixture-scoped Maya standalone execution and headless tests;
production readiness is **NOT_READY**. See evidence for the exact environment,
visual review scope and real-fixture diagnostics, rather than inheriting a PASS
from earlier one-off transfers.
