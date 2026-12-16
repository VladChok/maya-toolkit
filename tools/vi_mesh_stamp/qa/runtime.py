"""Run only via the 'trial' module in a fresh, private mayapy process."""

import hashlib
import json
import math
import statistics
import time
from pathlib import Path

from maya import cmds
from maya.api import OpenMaya as om

from .. import scene
from ..geometry import Settings, dot, frame, oriented_box, slot_uvs
from ..library import make_preset, presets


def snapshot(shape):
    path = scene.dag(shape)
    fn = om.MFnMesh(path)
    groups, assigned = fn.getConnectedShaders(path.instanceNumber())
    transform = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
    edges = om.MItMeshEdge(path)
    edge_data = []
    while not edges.isDone():
        edge_data.append((edges.vertexId(0), edges.vertexId(1), edges.numConnectedFaces(), edges.isSmooth))
        edges.next()
    bad_faces = []
    faces = om.MItMeshPolygon(path)
    while not faces.isDone():
        if faces.zeroArea() or not faces.hasValidTriangulation():
            bad_faces.append(faces.index())
        faces.next()
    shader_names = []
    for group in groups:
        name = om.MFnDependencyNode(group).name()
        shader_names.append((name, sorted(cmds.listConnections(name + ".surfaceShader", plugs=True) or [])))
    return {
        "degenerate_faces": bad_faces,
        "points": [scene.xyz(p) for p in fn.getPoints()],
        "vertices": fn.numVertices,
        "edges": edge_data,
        "faces": list(map(list, fn.getVertices())),
        "triangles": list(map(list, fn.getTriangles())),
        "normals": [scene.xyz(n) for n in fn.getNormals()],
        "normal_ids": list(map(list, fn.getNormalIds())),
        "uv": {
            uv: (list(map(list, fn.getUVs(uv))), list(map(list, fn.getAssignedUVs(uv))))
            for uv in fn.getUVSetNames()
        },
        "active_uv": fn.currentUVSetName(),
        "materials": (shader_names, list(assigned)),
        "world": list(path.inclusiveMatrix()),
        "local": cmds.xform(transform, q=True, matrix=True, objectSpace=True),
        "pivots": cmds.xform(transform, q=True, pivots=True, worldSpace=True),
    }


def evidence(meshes):
    def digest(value):
        payload = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
        return hashlib.sha256(payload.encode()).hexdigest()

    return {
        name: {
            "vertices": data["vertices"],
            "edges": len(data["edges"]),
            "faces": len(data["faces"][0]),
            "triangles": sum(data["triangles"][0]),
            "open_edges": sum(e[2] == 1 for e in data["edges"]),
            "nonmanifold_edges": sum(e[2] > 2 for e in data["edges"]),
            "degenerate_faces": data["degenerate_faces"],
            "world": data["world"],
            "local": data["local"],
            "pivots": data["pivots"],
            "uv_sha256": digest(data["uv"]),
            "material_assignment_sha256": digest(data["materials"]),
            "normals_sha256": digest([data["normals"], data["normal_ids"]]),
            "snapshot_sha256": digest(data),
        }
        for name, data in meshes.items()
    }


def count():
    return len(cmds.ls(type="mesh", noIntermediate=True, long=True) or [])


def inventory(originals):
    return {p: snapshot(p) for p in originals}


def node_for(last):
    (node,) = cmds.ls(last.uid, long=True)
    return node


def check_surface(shape, data, preset, slot):
    assert not data["degenerate_faces"] and max(data["faces"][0]) <= 4
    assert all(e[2] in (1, 2) for e in data["edges"])
    rim = [e for e in data["edges"] if e[2] == 1]
    assert len(rim) == sum(p[2] == 0 for p in preset.points)
    assert all(preset.points[i][2] == 0 for edge in rim for i in edge[:2])
    assert om.MFnMesh(scene.dag(shape)).getUvShellsIds()[0] == 1
    coords, assignment = data["uv"]["map1"]
    assert assignment == data["faces"]
    expected = preset.uvs if slot is None else slot_uvs(preset.uvs, slot)
    observed = list(zip(*coords))
    assert len(observed) == len(expected)
    assert all(math.dist(a, b) < 1e-6 for a, b in zip(observed, expected))


def first_face_ray(path):
    fn = om.MFnMesh(path)
    ids = fn.getPolygonTriangleVertices(0, 0)
    a, b, c = (fn.getPoint(i, om.MSpace.kWorld) for i in ids)
    center = a + ((b - a) + (c - a)) / 3
    normal = ((b - a) ^ (c - a)).normal()
    return center + normal * 0.01, -normal, center


def exercise(source, room):
    cmds.file(
        str(source), open=True, force=True, executeScriptNodes=False, loadReferenceDepth="none", prompt=False
    )
    originals = sorted(cmds.ls(type="mesh", noIntermediate=True, long=True))
    before = inventory(originals)
    preset = make_preset("Buckle_4")
    initial = count()
    path = scene.dag(originals[0])
    source_node = cmds.listRelatives(originals[0], parent=True, fullPath=True)[0]
    source_visibility = cmds.getAttr(source_node + ".visibility")
    ray = scene.Targets([path])
    origin, direction, expected = first_face_ray(path)
    timings = []
    for _ in range(101):
        start = time.perf_counter_ns()
        hit = ray.hit(origin, direction)
        timings.append((time.perf_counter_ns() - start) / 1e6)
    assert hit and math.dist(hit[1], scene.xyz(expected)) < 1e-4
    assert dot(hit[2], scene.xyz(direction)) < -0.999
    placement = scene.Placement(frame(hit[2], (1, 0, 0)), hit[1])
    last = scene.stamp(preset, Settings(), placement)
    assert count() == initial + 1
    node = node_for(last)
    (shape,) = cmds.listRelatives(node, shapes=True, fullPath=True)
    saved = snapshot(shape)
    expected_edges, _ = preset.edges()
    assert (saved["vertices"], len(saved["edges"]), len(saved["faces"][0]), sum(saved["triangles"][0])) == (
        len(preset.points),
        len(expected_edges),
        len(preset.faces),
        sum(len(f) - 2 for f in preset.faces),
    )
    check_surface(shape, saved, preset, 0)
    assert saved["faces"][1] == [i for f in preset.faces for i in f]
    local_z = om.MVector.kZaxisVector * scene.dag(shape).inclusiveMatrix()
    assert dot(scene.xyz(local_z.normal()), hit[2]) > 0.99999
    for observed, expect in zip(saved["points"], preset.points):
        assert math.dist(observed, expect) < 1e-6
    cmds.undo()
    assert count() == initial and not cmds.objExists(node)
    cmds.redo()
    assert count() == initial + 1 and snapshot(shape) == saved
    last.adjust(Settings(size=1.4, depth=0.03, rotation=15, thickness=0.8))
    changed = snapshot(shape)
    assert changed["world"] != saved["world"] and count() == initial + 1
    assert changed["uv"] == saved["uv"]
    cmds.undo()
    assert snapshot(shape) == saved
    cmds.redo()
    assert snapshot(shape) == changed
    if source.stem in {"high-poly-buttons", "oriented-buckles", "offset-pivot", "scaled"}:
        for orig in originals:
            target = cmds.listRelatives(orig, parent=True, fullPath=True)[0]
            cmds.select(target, replace=True)
            prior_count = count()
            use_pivot = source.stem == "offset-pivot"
            repl = scene.replace(preset, Settings(), pivot=use_pivot)
            replacement = node_for(repl)
            assert count() == prior_count + 1 and not cmds.getAttr(target + ".visibility")
            (replacement_shape,) = cmds.listRelatives(replacement, shapes=True, fullPath=True)
            check_surface(replacement_shape, snapshot(replacement_shape), preset, prior_count - initial)
            verts = om.MFnMesh(scene.dag(replacement_shape)).getPoints(om.MSpace.kWorld)
            center, dims = oriented_box([scene.xyz(p) for p in verts], repl.placement.axes)
            expected_pts = om.MFnMesh(scene.dag(orig)).getPoints(om.MSpace.kWorld)
            expected_center, expected_dims = oriented_box(
                [scene.xyz(p) for p in expected_pts], repl.placement.axes
            )
            if use_pivot:
                pivot = cmds.xform(target, q=True, rotatePivot=True, worldSpace=True)
                assert (
                    math.dist(cmds.xform(replacement, q=True, rotatePivot=True, worldSpace=True), pivot)
                    < 1e-5
                )
                expected_center = tuple(
                    p + n * expected_dims[2] / 2 for p, n in zip(pivot, repl.placement.axes[2])
                )
            assert math.dist(center, expected_center) < 1e-5 and math.dist(dims, expected_dims) < 1e-5
            cmds.undo()
            assert count() == prior_count and cmds.getAttr(target + ".visibility") == source_visibility
            cmds.redo()
            assert count() == prior_count + 1 and not cmds.getAttr(target + ".visibility")
    if source.stem == "combined-shells":
        cmds.select(source_node + ".f[0]", replace=True)
        try:
            scene.replace(preset, Settings())
        except ValueError:
            pass
        else:
            raise AssertionError("Component replacement changed the combined mesh")
        assert count() == initial + 1 and cmds.getAttr(source_node + ".visibility") == source_visibility
    if source.stem == "plane":
        library = presets(include_extras=True)
        full = scene.stamp(library[0], Settings(pack_uvs=False), placement)
        (full_shape,) = cmds.listRelatives(node_for(full), shapes=True, fullPath=True)
        check_surface(full_shape, snapshot(full_shape), library[0], None)
        cmds.undo()
        assert scene.next_uv_slot() == 1
        for i in range(100):
            item = library[i % len(library)]
            placed = scene.stamp(item, Settings(), placement)
            (part_shape,) = cmds.listRelatives(node_for(placed), shapes=True, fullPath=True)
            actual = snapshot(part_shape)
            check_surface(part_shape, actual, item, i + 1)
            if i < len(library):
                assert len(actual["points"]) == len(item.points)
                assert all(math.dist(p, q) < 1e-6 for p, q in zip(actual["points"], item.points))
                assert actual["faces"][1] == [v for face in item.faces for v in face]
                assert sum(actual["triangles"][0]) == sum(len(face) - 2 for face in item.faces)
                assert {tuple(sorted(e[:2])) for e in actual["edges"] if e[3]} == item.smooth_edges
        assert count() == initial + 101
    assert inventory(originals) == before
    after_shapes = sorted(cmds.ls(type="mesh", noIntermediate=True, long=True))
    after = inventory(after_shapes)
    vis = {p: scene.dag(p).isVisible() for p in after_shapes}
    output = room / (source.stem + "-after.mb")
    cmds.file(rename=str(output))
    cmds.file(save=True, type="mayaBinary")
    cmds.file(str(output), open=True, force=True, executeScriptNodes=False, loadReferenceDepth="none")
    assert sorted(cmds.ls(type="mesh", noIntermediate=True, long=True)) == after_shapes
    assert inventory(after_shapes) == after
    assert scene.next_uv_slot() == len(after_shapes) - initial
    assert {p: scene.dag(p).isVisible() for p in after_shapes} == vis
    return {
        "input": source.name,
        "after": output.name,
        "exact_source_match": True,
        "reopen_match": True,
        "meshes_before": initial,
        "meshes_after": len(after),
        "before_geometry": evidence(before),
        "after_geometry": evidence(after),
        "visibility_after": vis,
        "ray_ms": {
            "cold": timings[0],
            "median": statistics.median(timings[1:]),
            "p95": sorted(timings[1:])[94],
        },
    }


def run(room):
    from .fixtures import SCENES

    if (
        Path(cmds.internalVar(userAppDir=True)).resolve() != room / "profile"
        or cmds.about(apiVersion=True) != 20260300
    ):
        raise RuntimeError("Private Maya 2026.3 profile required")
    cmds.undoInfo(state=True)
    results = [exercise(f, room) for f in sorted(SCENES.glob("*.ma"))]
    (room / "exact.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
