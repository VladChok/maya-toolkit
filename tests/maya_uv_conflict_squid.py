"""Reproduce the recorded Squid case in disposable mayapy only. No licensed artwork in Git."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from maya_toolkit.mirror_texture_transfer import Settings
from maya_toolkit.mirror_texture_transfer.files import sha256
from maya_toolkit.mirror_texture_transfer import maya as adapter
from maya_toolkit.uv_conflict_inspector import inspect_scene


FBX = "33dd8946563c4cd5da9928790cc6f765e450f40e889f3020d29c51dc72e72a32"
PNG = "ecd0921bcb8d44f08208114e574289dbbfb6e911c3758ba9dbac0c4b96003b68"


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def save(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)


def run(args):
    import maya.api.OpenMaya as om
    import maya.cmds as cmds
    check(cmds.about(batch=True), "Requires standalone Maya")
    check((sha256(args.mesh), sha256(args.texture)) == (FBX, PNG), "Unexpected fixture bytes")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    cmds.loadPlugin("fbxmaya", quiet=True)
    cmds.file(str(args.mesh.resolve()), i=True, type="FBX", executeScriptNodes=False)
    src, dst = "squid_leg_r", "squid_leg_l"
    opts = Settings(exact_crossing_pair=True)
    grids = [(512, 512), (2048, 2048)]
    baseline = adapter.prepare(src, dst, args.texture, out/"Original_Diagnostic", settings=opts)
    blocked = json.loads((baseline/"Transfer_Report.json").read_text())
    check(blocked["issues"][0]["code"] == "OVERLAPPING_UV" and not list(baseline.glob("*.png")),
          "Original must be blocked even with exact symmetry proof")
    initial = inspect_scene(src, dst, args.texture, settings=opts, comparison_sizes=grids)
    save(out/"UV_Conflict_Original.json", initial)
    overlaps = [v for v in initial["overlaps"] if v["scope"] == "target"]
    check([v["triangles"] for v in overlaps] == [[680, 881], [681, 881], [881, 886]], "Unexpected overlap IDs")
    check([v["shared_centers"] for v in overlaps] == [0, 0, 2] and
          overlaps[-1]["conflicting_write_centers"] == 1, "Unexpected write conflict")

    # The fixture has one protruding boundary corner on the writable chart.
    # Move its existing Maya UV ID away from the opposing edge by 0.30 texel.
    before = adapter.scene_signature()
    dst_path = adapter._shape(dst).fullPathName()
    target = adapter.snapshot(dst)
    old_uv = target.uv[680, 2]
    edge = target.uv[881, 1] - target.uv[881, 0]
    delta = np.array([edge[1], -edge[0]]) / np.linalg.norm(edge) * (.30/1024)
    fn = om.MFnMesh(adapter._shape(dst))
    u, v = fn.getUVs()
    uv_table = np.column_stack((u, v))
    assignments = [list(a) for a in fn.getAssignedUVs()]
    matches = np.flatnonzero(np.all(uv_table == old_uv, axis=1))
    check(len(matches) == 1, "Repair must resolve exactly one existing UV ID")
    corner_mask = np.all(target.uv == old_uv, axis=2)
    check(np.flatnonzero(corner_mask.any(1)).tolist() == [680, 681, 886], "Unexpected affected corners")
    uv_id = int(matches[0])
    fixed_scene = out/"Squid_UV_Repaired.mb"
    cmds.file(rename=str(fixed_scene))
    fn.setUV(uv_id, *map(float, old_uv+delta))
    fn.updateSurface()
    cmds.file(save=True, type="mayaBinary")
    cmds.file(str(fixed_scene), open=True, force=True, executeScriptNodes=False)
    after = adapter.scene_signature()
    fixed = adapter.snapshot(dst)
    check(before["meshes"].keys() == after["meshes"].keys(), "Mesh inventory changed")
    check(all(before["meshes"][k] == after["meshes"][k] for k in before["meshes"] if k != dst_path),
          "A protected mesh changed")
    check(all(before[k] == after[k] for k in ("identities", "transforms")), "Identity or transform changed")
    for key in ("vertices", "triangles", "normals", "materials"):
        check(np.array_equal(getattr(target, key), getattr(fixed, key)), "Target geometry or material changed")
    fn = om.MFnMesh(adapter._shape(dst))
    saved_table = np.column_stack(fn.getUVs())
    check(assignments == [list(a) for a in fn.getAssignedUVs()], "UV connectivity changed")
    check(saved_table.shape == uv_table.shape and
          np.flatnonzero((saved_table != uv_table).any(1)).tolist() == [uv_id], "More than one UV ID changed")
    check(np.array_equal(np.any(fixed.uv != target.uv, axis=2), corner_mask), "Other target corners changed")
    check(np.max(np.abs(fixed.uv[corner_mask]-(old_uv+delta))) < 1e-7, "Unexpected UV offset")
    a = target.uv[:, 1:] - target.uv[:, :1]
    b = fixed.uv[:, 1:] - fixed.uv[:, :1]
    signed = lambda t: t[:, 0, 0]*t[:, 1, 1]-t[:, 0, 1]*t[:, 1, 0]
    check(np.all(signed(a)*signed(b) > 0), "Repair flipped a triangle")
    preview = adapter.prepare(src, dst, args.texture, out/"Preview", settings=opts)
    transfer = json.loads((preview/"Transfer_Report.json").read_text())
    check(transfer["status"] == "READY_FOR_REVIEW", str(transfer["issues"]))
    actual = inspect_scene(src, dst, args.texture, settings=opts, candidate_path=preview/"BaseColor_Preview.png")
    save(out/"UV_Conflict_Repaired.json", actual)
    check(actual["status"] == "INSPECTED" and actual["writes"]["protected_filter"] == 0, "Unsafe writes")
    check(actual["sampling"]["multi_owner_centers_including_edges"] == 0, "Unexpected multiple writes")
    unpadded = inspect_scene(src, dst, args.texture, settings=Settings(exact_crossing_pair=True, padding=0))
    padding_comparison = {str(rep["padding"]): {k: rep["sampling"][k] for k in
                          ("possible_gutter", "gutter_in_protected_filter", "target_filter_outside_surface_and_gutter")}
                          for rep in (unpadded, actual)}
    check((sha256(args.mesh), sha256(args.texture)) == (FBX, PNG), "Original files changed")
    save(out/"Repair_Evidence.json", dict(maya_api=cmds.about(apiVersion=True), source_fbx_sha256=FBX,
        source_png_sha256=PNG, fixed_scene_sha256=sha256(fixed_scene), originals_rehashed_unchanged=True,
        saved_copy_reopened=True, protected_meshes_unchanged=len(before["meshes"])-1,
        target_geometry_normals_materials_unchanged=True, uv_id=uv_id, triangles=[680, 681, 886],
        before_uv=old_uv.tolist(), after_uv=saved_table[uv_id].tolist(),
        displacement_texels=float(np.linalg.norm(saved_table[uv_id]-old_uv)*1024),
        winding_preserved=True, metrics=transfer["metrics"], symmetry=transfer["symmetry"],
        uv_assignments_unchanged=True, padding_comparison=padding_comparison,
        writes=actual["writes"], candidate_sha256=actual["candidate_sha256"],
        visual_qa="PENDING", production="NOT_READY"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("mesh", "texture", "output"):
        parser.add_argument("--"+key, required=True, type=Path)
    args = parser.parse_args()
    import maya.standalone
    maya.standalone.initialize(name="python")
    try:
        run(args)
    finally:
        maya.standalone.uninitialize()
