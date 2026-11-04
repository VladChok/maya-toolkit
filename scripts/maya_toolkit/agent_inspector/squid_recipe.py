"""Reviewed Squid-only UV recipe extracted from the MAYA-025 standalone fixture."""
from pathlib import Path
import numpy as np
from ..mirror_texture_transfer import maya as adapter
from ..mirror_texture_transfer.files import sha256

FBX = "33dd8946563c4cd5da9928790cc6f765e450f40e889f3020d29c51dc72e72a32"
PNG = "ecd0921bcb8d44f08208114e574289dbbfb6e911c3758ba9dbac0c4b96003b68"


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


TARGET = "7dcc5e0acc3f31db007888dde44c762abba2be80ab0f59c1d000dd5dcd43f274"


def repair_copy(src, dst, model_copy, texture_copy, fixed_scene):
    import maya.api.OpenMaya as om
    import maya.cmds as cmds
    check(cmds.about(batch=True), "Requires isolated Maya standalone")
    check((sha256(model_copy), sha256(texture_copy)) == (FBX, PNG), "Unregistered asset revision")
    check((src, dst) == ("squid_leg_r", "squid_leg_l"), "Unregistered repair direction")
    fixed_scene = Path(fixed_scene)
    check(not fixed_scene.exists() and fixed_scene.suffix == ".mb", "Requires a new MB path")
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
    check(uv_id == 424 and target.fingerprint() == TARGET, "Unexpected original target fingerprint or UV ID")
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
    return dict(
        saved_copy_reopened=True, protected_meshes_unchanged=len(before["meshes"])-1,
        target_geometry_normals_materials_unchanged=True, uv_id=uv_id, triangles=[680, 681, 886],
        before_uv=old_uv.tolist(), after_uv=saved_table[uv_id].tolist(),
        displacement_texels=float(np.linalg.norm(saved_table[uv_id]-old_uv)*1024),
        winding_preserved=True,
        uv_assignments_unchanged=True)
