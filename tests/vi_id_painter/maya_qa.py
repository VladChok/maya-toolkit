"""Run isolated Maya executable tests. Arguments are an output folder and optional Clown OBJ."""

import argparse
import json
from pathlib import Path
import struct
import sys
import time
import traceback
import zlib

import numpy as np

from VIIDPainter import bake, maya_scene as scene, protocol
from VIIDPainter.maya_preview import Preview
from maya import cmds, mel
from maya.api import OpenMaya as om


SKIN, METAL, FABRIC = scene.DEFAULTS


def shape(node):
    return cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True, type="mesh")[0]


def select_meshes(nodes):
    cmds.selectMode(object=True)
    cmds.select(nodes, replace=True)


def material(nodes, name):
    shader = cmds.shadingNode("lambert", asShader=True, name=name)
    group = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=f"{name}SG")
    cmds.connectAttr(f"{shader}.outColor", f"{group}.surfaceShader")
    cmds.sets(nodes, edit=True, forceElement=group)


def uv_rectangle(node, u, v, width, height):
    cmds.polyEditUV(f"{node}.map[*]", relative=True, scale=True, pivotU=0, pivotV=0,
                    scaleU=width, scaleV=height)
    cmds.polyEditUV(f"{node}.map[*]", relative=True, uValue=u, vValue=v)


def snapshot(nodes):
    state = {}
    for node in nodes:
        path = scene.dag_path(shape(node))
        mesh = om.MFnMesh(path)
        state[node] = (
            [tuple(point) for point in mesh.getPoints()], tuple(map(tuple, mesh.getVertices())),
            tuple((name, tuple(map(tuple, mesh.getUVs(name))), tuple(map(tuple, mesh.getAssignedUVs(name))))
                  for name in mesh.getUVSetNames()),
            [(om.MFnDependencyNode(shader).name(), list(mesh.getConnectedShaders(path.instanceNumber())[1]))
             for shader in mesh.getConnectedShaders(path.instanceNumber())[0]],
            {name: list(map(tuple, mesh.getFaceVertexColors(name))) for name in mesh.getColorSetNames()
             if name != scene.COLOR_SET},
        )
    return state


def fbx(nodes, path):
    cmds.loadPlugin("fbxmaya", quiet=True)
    select_meshes(nodes)
    mel.eval(f'FBXExport -f "{path.as_posix()}" -s')


def bake_selected(root, name, resolution=512, padding=8):
    targets = scene.material_targets(scene.selected_shapes())
    source, colors, triangles = scene.bake_input(targets[name])
    return bake.export(triangles, colors, scene_id=source, material=name, texture_set=name,
                       uv_set=scene.UV_SET, resolution=resolution, padding=padding, output=root)


def png_pixels(path):
    binary = Path(path).read_bytes()
    size = struct.unpack(">I", binary[16:20])[0]
    offset, pieces = 8, []
    while offset < len(binary):
        length, kind = struct.unpack(">I4s", binary[offset:offset + 8])
        if kind == b"IDAT":
            pieces.append(binary[offset + 8:offset + 8 + length])
        offset += 12 + length
    rows = np.frombuffer(zlib.decompress(b"".join(pieces)), dtype=np.uint8).reshape(size, -1)
    assert not rows[:, 0].any()
    return rows[:, 1:].reshape(size, size, 3)


def exact_rgb(path, manifest):
    pixels = png_pixels(Path(path) / protocol.PNG_NAME)
    keys = pixels[..., 0].astype(np.uint32) * 65536 + pixels[..., 1].astype(np.uint32) * 256 + pixels[..., 2]
    color_keys = set(np.unique(keys).tolist())
    expected = [manifest["background"], *(item["rgb"] for item in manifest["colors"])]
    expected = {r * 65536 + g * 256 + b for r, g, b in expected}
    assert color_keys <= expected
    assert all((r * 65536 + g * 256 + b) in color_keys for r, g, b in
               (row["rgb"] for row in manifest["colors"]))
    return len(color_keys)


def expect_conflict(callback, text):
    try:
        callback()
    except protocol.Conflict as error:
        assert text in str(error), error
        return str(error)
    raise AssertionError(f"Expected a conflict containing {text!r}.")


def synthetic(root):
    cmds.file(new=True, force=True)
    a = cmds.polyPlane(name="Demo_A", width=3.4, height=2.6, sx=2, sy=1, ch=True)[0]
    b = cmds.polyPlane(name="Demo_B", width=2.1, height=2.6, sx=1, sy=1, ch=False)[0]
    c = cmds.polyPlane(name="Demo_Independent_Set", width=1.6, height=2.6, sx=1, sy=1, ch=False)[0]
    cmds.setAttr(f"{a}.translateX", -1.5)
    cmds.setAttr(f"{b}.translateX", 1.4)
    cmds.setAttr(f"{c}.translateX", 3.5)
    cmds.polyNormalPerVertex(a, unFreezeNormal=True)
    nodes = [a, b, c]
    material([a, b], "VI_Synthetic")
    material(c, "VI_Independent")
    uv_rectangle(a, 0.08, 0.15, 0.51, 0.7)
    uv_rectangle(b, 0.65, 0.2, 0.27, 0.6)
    cmds.polyColorSet(shape(a), create=True, representation="RGBA", colorSet="ExistingPaint")
    cmds.polyColorPerVertex(f"{a}.vtx[*]", rgb=(0.18, 0.22, 0.33), alpha=1.0)
    old = snapshot(nodes)

    cmds.select(f"{a}.f[0]")
    assert len(scene.selected_faces("Face")[shape(a)]) == 1
    assert len(scene.selected_faces("UV Shell")[shape(a)]) == 2
    assert len(scene.selected_faces("Mesh Shell")[shape(a)]) == 2
    cmds.select(f"{a}.e[0]")
    assert len(scene.selected_faces("Face Loop")[shape(a)]) >= 1

    select_meshes([a, b])
    assert scene.paint(scene.selected_faces("Object"), SKIN.id) == 3
    cmds.select(f"{a}.f[1]")
    assert scene.paint(scene.selected_faces("Face"), FABRIC.id) == 1
    assert scene.pick(scene.selected_faces("Face")).id == FABRIC.id
    cmds.select(b, replace=True)
    scene.paint(scene.selected_faces("Object"), METAL.id)
    scene.paint(scene.selected_faces("Object"))
    select_meshes([a, b])
    targets = scene.material_targets(scene.selected_shapes())["VI_Synthetic"]
    assert scene.coverage(targets) == (2, 1, 0)
    unpainted = expect_conflict(lambda: scene.bake_input(targets), "1 unpainted")
    # Native selection also uses Maya's undo queue. Prepare a stable undo checkpoint.
    cmds.select(b, replace=True)
    scene.paint(scene.selected_faces("Object"), METAL.id)
    cmds.undo()
    assert scene.coverage(targets) == (2, 1, 0)
    cmds.redo()
    assert scene.coverage(targets) == (3, 0, 0)
    select_meshes([a, b])
    scene.select_by_id(FABRIC.id)
    assert scene.selected_faces("Face") == {shape(a): {1}}

    preview = Preview()
    original_set = om.MFnMesh(scene.dag_path(shape(a))).currentColorSetName()
    original_display = cmds.getAttr(shape(a) + ".displayColors")
    preview.show([shape(a), shape(b)])
    assert cmds.getAttr(shape(a) + ".displayColors")
    assert om.MFnMesh(scene.dag_path(shape(a))).currentColorSetName() == scene.COLOR_SET
    preview.restore()
    assert cmds.getAttr(shape(a) + ".displayColors") == original_display
    assert om.MFnMesh(scene.dag_path(shape(a))).currentColorSetName() == original_set
    assert snapshot(nodes) == old

    select_meshes([a, b])
    timings = []
    for size, pad in ((512, 4), (1024, 8), (2048, 16), (4096, 16)):
        start = time.perf_counter()
        output, manifest = bake_selected(root, "VI_Synthetic", size, pad)
        elapsed = time.perf_counter() - start
        colors = exact_rgb(output, manifest)
        timings.append({"size": size, "padding": pad, "rgb_count": colors,
                        "seconds": round(elapsed, 3), **manifest["statistics"]})
        if size == 512:
            initial = output
    # Check writer and bridge independently from mesh export color sets.
    fbx(nodes, root / "Synthetic.fbx")
    select_meshes([a, b])
    cmds.file(rename=str(root / "Synthetic_Initial.ma"))
    cmds.file(save=True, type="mayaAscii")

    # Explicit read-only migration from the historical color set.
    cmds.polyColorSet(shape(c), create=True, representation="RGBA", colorSet=scene.LEGACY_SET)
    cmds.polyColorPerVertex(f"{c}.vtx[*]", rgb=(0, 1, 0), alpha=1)
    assert scene.migrate_legacy([shape(c)]) == 1
    assert scene.migrate_legacy([shape(c)]) == 0
    mesh = om.MFnMesh(scene.dag_path(shape(c)))
    assert scene.read_mesh_colors(mesh, scene.LEGACY_SET) == [(0, 255, 0)]

    scene.save_color(protocol.ColorID(SKIN.id, "Skin Warm", (229, 145, 98)))
    scene.save_color(protocol.ColorID(FABRIC.id, "Fabric", (96, 71, 174)))
    rubber = protocol.ColorID.new("Rubber", (58, 98, 191))
    scene.save_color(rubber)
    select_meshes(b)
    scene.paint(scene.selected_faces("Object"), rubber.id)
    select_meshes([a, b])
    updated, manifest = bake_selected(root, "VI_Synthetic")
    assert {row["name"] for row in manifest["colors"]} == {"Skin Warm", "Fabric", "Rubber"}
    exact_rgb(updated, manifest)
    cmds.file(rename=str(root / "Synthetic_Updated.ma"))
    cmds.file(save=True, type="mayaAscii")
    cmds.file(str(root / "Synthetic_Updated.ma"), open=True, force=True)
    select_meshes([a, b])
    _, reopened = bake_selected(root, "VI_Synthetic")
    assert reopened["sha256"] == manifest["sha256"]
    return {"initial": str(initial), "updated": str(updated), "resolutions": timings,
            "unpainted_conflict": unpainted, "checks": [
                "selection in all five modes", "multiple meshes", "edit and pick", "preview restoration",
                "undo and redo", "geometry, UVs, material bindings and existing color sets",
                "legacy copy", "exact PNG bytes", "Maya save/reopen",
            ]}


def clown(root, obj):
    cmds.file(new=True, force=True)
    original_hash = protocol.digest(obj)
    copied = root / "Clown_Import.obj"
    copied.write_text("".join("g " + line[2:] if line.startswith("o ") else line
                              for line in obj.read_text(encoding="utf-8").splitlines(keepends=True)), encoding="utf-8")
    cmds.loadPlugin("objExport", quiet=True)
    cmds.file(str(copied), i=True, type="OBJ", options="mo=1", returnNewNodes=True)
    shapes = scene.scene_shapes()
    nodes = [cmds.listRelatives(mesh, parent=True, fullPath=True)[0] for mesh in shapes]
    assert len(nodes) == 5, nodes
    material(nodes, "VI_Clown")
    old = snapshot(nodes)
    by_part = {"head": SKIN, "body": FABRIC, "leg": FABRIC, "arm": SKIN, "key": METAL}
    for node in nodes:
        color = by_part[node.rsplit("|", 1)[-1]]
        select_meshes(node)
        scene.paint(scene.selected_faces("Object"), color.id)
    assert snapshot(nodes) == old
    fbx(nodes, root / "Clown_Copy.fbx")
    initial, first = bake_selected(root, "VI_Clown", 2048, 8)
    exact_rgb(initial, first)
    cmds.file(rename=str(root / "Clown_Initial.ma"))
    cmds.file(save=True, type="mayaAscii")
    accent = protocol.ColorID.new("Accent", (216, 171, 50))
    scene.save_color(accent)
    select_meshes(next(node for node in nodes if node.endswith("|key")))
    scene.paint(scene.selected_faces("Object"), accent.id)
    select_meshes(nodes)
    updated, second = bake_selected(root, "VI_Clown", 2048, 8)
    exact_rgb(updated, second)
    assert snapshot(nodes) == old and protocol.digest(obj) == original_hash
    cmds.file(rename=str(root / "Clown_Updated.ma"))
    cmds.file(save=True, type="mayaAscii")
    cmds.file(str(root / "Clown_Updated.ma"), open=True, force=True)
    select_meshes(nodes)
    _, reopened = bake_selected(root, "VI_Clown", 2048, 8)
    assert reopened["sha256"] == second["sha256"]
    return {"initial": str(initial), "updated": str(updated), "input_sha256": original_hash,
            "initial_manifest": first, "updated_manifest": second, "checks": [
                "preserved topology, UVs, material bindings and input OBJ", "Maya save/reopen", "exact PNG bytes",
            ]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--clown", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    report = {"maya": cmds.about(installedVersion=True), "python": sys.version,
              "numpy": np.__version__, "cases": {}}
    for name, test in (("synthetic", lambda: synthetic(output)), ("clown", lambda: clown(output, args.clown))):
        if name == "clown" and args.clown is None:
            continue
        try:
            report["cases"][name] = {"pass": True, **test()}
        except Exception:
            report["cases"][name] = {"pass": False, "error": traceback.format_exc()}
    protocol.write_json(output / "maya_qa.json", report)
    print(json.dumps(report, indent=2))
    return 0 if all(row["pass"] for row in report["cases"].values()) else 1


if __name__ == "__main__":
    import maya.standalone
    maya.standalone.initialize()
    try:
        exit_code = main()
    finally:
        maya.standalone.uninitialize()
    raise SystemExit(exit_code)
