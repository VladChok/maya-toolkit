"""Maya face selection, palette and VI_ColorID color set."""

from collections import defaultdict
from contextlib import contextmanager
from dataclasses import asdict
import json
import uuid

from maya import cmds
from maya.api import OpenMaya as om

from . import bake, surface
from .protocol import ColorID, Conflict, is_id, read_colors


COLOR_SET = "VI_ColorID"
LEGACY_SET = "id_by_vlad_chok"
# Compatibility with the recovered ID Map Picker v2 palette.
LEGACY_RGB_NAMES = {
    (0, 0, 128): "B1", (0, 0, 255): "B2", (90, 150, 255): "B3",
    (0, 90, 0): "G1", (0, 255, 0): "G2", (120, 255, 120): "G3",
    (128, 0, 0): "R1", (255, 0, 0): "R2", (255, 130, 130): "R3",
}
PALETTE_NODE = ":VI_ColorIDPalette"
PALETTE_ATTR = PALETTE_NODE + ".viIdPaletteV1"
UV_SET = "map1"
MODES = ("Face", "UV Shell", "Mesh Shell", "Face Loop", "Object")
DEFAULTS = (
    ColorID("01" * 16, "Skin", (222, 153, 121)),
    ColorID("02" * 16, "Metal", (45, 174, 187)),
    ColorID("03" * 16, "Fabric", (119, 80, 200)),
)
INVALID_COLOR = object()


def palette():
    if not cmds.objExists(PALETTE_NODE):
        return None, DEFAULTS
    if not cmds.objExists(PALETTE_ATTR):
        raise Conflict("VI_ColorIDPalette exists without VI ID Painter metadata.")
    data = json.loads(cmds.getAttr(PALETTE_ATTR))
    if not is_id(data["scene_id"]):
        raise Conflict("Invalid VI ID Painter scene identifier.")
    return data["scene_id"], read_colors(data["colors"])


def write_palette(scene_id, colors):
    if not cmds.objExists(PALETTE_NODE):
        node = cmds.createNode("network", name=PALETTE_NODE, skipSelect=True)
        cmds.addAttr(node, longName="viIdPaletteV1", dataType="string")
    data = {"scene_id": scene_id or uuid.uuid4().hex, "colors": [asdict(color) for color in colors]}
    cmds.setAttr(PALETTE_ATTR, json.dumps(data, ensure_ascii=False), type="string")


@contextmanager
def undoable(name):
    if not cmds.undoInfo(query=True, state=True):
        raise Conflict("Enable Maya Undo before editing IDs.")
    title = f"{name} ({uuid.uuid4().hex[:6]})"
    cmds.undoInfo(openChunk=True, chunkName=title)
    try:
        yield
    except Exception:
        cmds.undoInfo(closeChunk=True)
        if cmds.undoInfo(query=True, undoName=True) == title:
            cmds.undo()
        raise
    else:
        cmds.undoInfo(closeChunk=True)


def dag_path(shape):
    return om.MSelectionList().add(shape).getDagPath(0)


def selected_shapes():
    shapes = set()
    for node in cmds.ls(selection=True, long=True, objectsOnly=True) or []:
        if cmds.nodeType(node) == "mesh":
            if not cmds.getAttr(node + ".intermediateObject"):
                shapes.add(node)
        elif cmds.objectType(node, isAType="transform"):
            descendants = cmds.listRelatives(node, allDescendents=True, fullPath=True, type="mesh") or []
            shapes.update(shape for shape in descendants if not cmds.getAttr(shape + ".intermediateObject"))
    return sorted(shapes)


def scene_shapes():
    return cmds.ls(type="mesh", long=True, noIntermediate=True) or []


def set_mode(mode):
    if mode == "Object":
        cmds.selectMode(object=True)
        return
    cmds.selectMode(component=True)
    cmds.selectType(allComponents=False)
    flag = {"Face": "polymeshFace", "UV Shell": "polymeshUV",
            "Mesh Shell": "polymeshFace", "Face Loop": "polymeshEdge"}[mode]
    cmds.selectType(**{flag: True})


def selection_components(source, conversion, suffix):
    converted = cmds.polyListComponentConversion(source, **{conversion: True}) or []
    by_shape = defaultdict(set)
    nodes = {}
    for component in cmds.ls(converted, flatten=True, long=True) or []:
        node, _, index = component.rpartition(suffix)
        if not node or not index.endswith("]"):
            continue
        if node not in nodes:
            path = dag_path(node)
            if not path.node().hasFn(om.MFn.kMesh):
                path.extendToShape()
            nodes[node] = path.fullPathName()
        by_shape[nodes[node]].add(int(index[:-1]))
    return by_shape


def uv_shell_faces(shape, uv_indices):
    mesh = om.MFnMesh(dag_path(shape))
    if UV_SET not in mesh.getUVSetNames():
        raise Conflict(f"{shape}: missing UV set {UV_SET}.")
    _, shells = mesh.getUvShellsIds(UV_SET)
    selected = {shells[index] for index in uv_indices if index < len(shells)}
    face_counts, face_uvs = mesh.getAssignedUVs(UV_SET)
    faces = set()
    offset = 0
    for face, count in enumerate(face_counts):
        if any(shells[face_uvs[index]] in selected for index in range(offset, offset + count)):
            faces.add(face)
        offset += count
    return faces


def mesh_shell_faces(shape, face_indices):
    polygon = om.MItMeshPolygon(dag_path(shape))
    faces, pending = set(face_indices), list(face_indices)
    while pending:
        polygon.setIndex(pending.pop())
        neighbors = set(polygon.getConnectedFaces()) - faces
        faces.update(neighbors)
        pending.extend(neighbors)
    return faces


def face_loop(shape, edge_indices):
    edges = om.MItMeshEdge(dag_path(shape))
    faces, connected = set(), {}
    for seed in edge_indices:
        ring = cmds.polySelect(shape, edgeRing=seed, noSelection=True) or [seed]
        for edge in ring:
            if edge not in connected:
                edges.setIndex(edge)
                connected[edge] = set(edges.getConnectedFaces())
        if len(ring) == 1:
            faces.update(connected[seed])
        else:
            for first, second in zip(ring, ring[1:]):
                faces.update(connected[first] & connected[second])
    return faces


def selected_faces(mode):
    if mode == "Object":
        return {shape: range(om.MFnMesh(dag_path(shape)).numPolygons) for shape in selected_shapes()}
    components = [item for item in cmds.ls(selection=True, long=True) or [] if "." in item]
    if mode == "UV Shell":
        for shape in selected_shapes():
            if om.MFnMesh(dag_path(shape)).currentUVSetName() != UV_SET:
                raise Conflict(f"{shape}: make {UV_SET} the active UV set to select UV shells.")
        indices = selection_components(components, "toUV", ".map[") if components else {}
        result = {shape: uv_shell_faces(shape, indices[shape]) for shape in indices}
    elif mode == "Face Loop":
        edge_seeds = [item for item in components if ".e[" in item]
        indices = selection_components(edge_seeds, "toEdge", ".e[") if edge_seeds else {}
        result = {shape: face_loop(shape, indices[shape]) for shape in indices}
    else:
        result = selection_components(components, "toFace", ".f[") if components else {}
        if mode == "Mesh Shell":
            result = {shape: mesh_shell_faces(shape, result[shape]) for shape in result}
    return {shape: faces for shape, faces in result.items() if faces}


def ranges(shape, faces):
    indices = iter(sorted(set(faces)))
    start = previous = next(indices, None)
    if start is None:
        return
    for index in indices:
        if index != previous + 1:
            yield f"{shape}.f[{start}]" if start == previous else f"{shape}.f[{start}:{previous}]"
            start = index
        previous = index
    yield f"{shape}.f[{start}]" if start == previous else f"{shape}.f[{start}:{previous}]"


def read_mesh_colors(mesh, color_set=COLOR_SET):
    if color_set not in mesh.getColorSetNames():
        return [None] * mesh.numPolygons
    if mesh.getColorRepresentation(color_set) != om.MFnMesh.kRGBA:
        raise Conflict(f"{mesh.fullPathName()}: {color_set} needs RGBA.")
    face_counts, _ = mesh.getVertices()
    corners = mesh.getFaceVertexColors(color_set, om.MColor((-1, -1, -1, -1)))
    result, offset = [], 0
    for count in face_counts:
        colors = set()
        for index in range(offset, offset + count):
            color = corners[index]
            if color.a <= 1e-6:
                colors.add(None)
                continue
            channels = tuple(color)[:3]
            rgb = tuple(round(channel * 255) for channel in channels)
            exact = (abs(color.a - 1) <= 1e-6
                     and all(0 <= byte <= 255 and abs(value - byte / 255) <= 1e-5
                             for value, byte in zip(channels, rgb)))
            colors.add(rgb if exact else INVALID_COLOR)
        result.append(next(iter(colors)) if len(colors) == 1 else INVALID_COLOR)
        offset += count
    return result


def preflight(shapes):
    for shape in shapes:
        mesh = om.MFnMesh(dag_path(shape))
        if mesh.isInstanced() or cmds.referenceQuery(shape, isNodeReferenced=True):
            raise Conflict(f"{shape}: use a local, non-instanced copy for painting.")
        if cmds.lockNode(shape, query=True, lock=True)[0]:
            raise Conflict(f"{shape}: mesh is locked.")
        if COLOR_SET in mesh.getColorSetNames() and mesh.getColorRepresentation(COLOR_SET) != om.MFnMesh.kRGBA:
            raise Conflict(f"{shape}: {COLOR_SET} needs RGBA.")


def write_faces(shape, faces, rgb):
    current = (cmds.polyColorSet(shape, query=True, currentColorSet=True) or [None])[0]
    sets = cmds.polyColorSet(shape, query=True, allColorSets=True) or []
    if COLOR_SET not in sets:
        if rgb is None:
            return
        cmds.polyColorSet(shape, create=True, representation="RGBA", colorSet=COLOR_SET)
    try:
        cmds.polyColorSet(shape, currentColorSet=True, colorSet=COLOR_SET)
        components = cmds.polyListComponentConversion(list(ranges(shape, faces)), fromFace=True,
                                                     toVertexFace=True)
        cmds.polyColorPerVertex(components, rgb=tuple(channel / 255 for channel in (rgb or (0, 0, 0))),
                                alpha=float(rgb is not None))
    finally:
        if current and current != COLOR_SET:
            cmds.polyColorSet(shape, currentColorSet=True, colorSet=current)


def paint(targets, color_id=None):
    if not targets:
        raise Conflict("Select polygons or choose Object mode and select meshes.")
    scene_id, colors = palette()
    color = next((color for color in colors if color.id == color_id), None)
    if color_id is not None and color is None:
        raise Conflict("This Color ID is no longer in the palette.")
    preflight(targets)
    with undoable("Paint Color ID" if color else "Clear Color ID"):
        if color and scene_id is None:
            write_palette(scene_id, colors)
        for shape, faces in targets.items():
            write_faces(shape, faces, color.rgb if color else None)
    return sum(len(faces) for faces in targets.values())


def save_color(color):
    scene_id, colors = palette()
    old = next((item for item in colors if item.id == color.id), None)
    updated = [color if item.id == color.id else item for item in colors] if old else [*colors, color]
    read_colors([asdict(item) for item in updated])
    repaint = {}
    if old and old.rgb != color.rgb:
        for shape in scene_shapes():
            if cmds.referenceQuery(shape, isNodeReferenced=True):
                continue
            mesh = om.MFnMesh(dag_path(shape))
            if COLOR_SET in mesh.getColorSetNames():
                targets = [face for face, rgb in enumerate(read_mesh_colors(mesh)) if rgb == old.rgb]
                if targets:
                    repaint[shape] = targets
        preflight(repaint)
    with undoable("Edit Color ID" if old else "Add Color ID"):
        for shape, faces in repaint.items():
            write_faces(shape, faces, color.rgb)
        write_palette(scene_id, updated)


def add_colors(proposals):
    scene_id, colors = palette()
    used = {color.rgb for color in colors}
    names = {color.name.casefold() for color in colors}
    added = []
    for name, rgb in sorted(proposals.items()):
        if rgb in used:
            continue
        candidate = name
        counter = 2
        while candidate.casefold() in names:
            candidate = f"{name} {counter}"
            counter += 1
        added.append(ColorID.new(candidate, rgb))
        used.add(rgb)
        names.add(candidate.casefold())
    if added:
        with undoable("Import Palette"):
            write_palette(scene_id, [*colors, *added])
    return len(added)


def migrate_legacy(shapes):
    scene_id, colors = palette()
    colors = list(colors)
    used = {color.rgb for color in colors}
    names = {color.name.casefold() for color in colors}
    edits = {}
    for shape in shapes:
        mesh = om.MFnMesh(dag_path(shape))
        if LEGACY_SET not in mesh.getColorSetNames():
            continue
        groups = defaultdict(list)
        for face, (old, new) in enumerate(zip(read_mesh_colors(mesh, LEGACY_SET), read_mesh_colors(mesh))):
            if new is None and old is not None:
                if old is INVALID_COLOR:
                    raise Conflict(f"{shape}.f[{face}]: legacy ID corners disagree.")
                groups[old].append(face)
        if groups:
            edits[shape] = groups
    if not edits:
        return 0
    preflight(edits)
    new_colors = sorted({rgb for groups in edits.values() for rgb in groups} - used)
    for rgb in new_colors:
        hex_id = "#" + "".join(f"{channel:02X}" for channel in rgb)
        name = "Legacy " + LEGACY_RGB_NAMES.get(rgb, hex_id)
        if name.casefold() in names:
            name = "Legacy " + hex_id
        if name.casefold() in names:
            raise Conflict(f"Rename the existing palette entry {name!r} before copying legacy IDs.")
        colors.append(ColorID.new(name, rgb))
        names.add(name.casefold())
    with undoable("Copy Legacy Color IDs"):
        write_palette(scene_id, colors)
        for shape, groups in edits.items():
            for rgb, faces in groups.items():
                write_faces(shape, faces, rgb)
    return sum(len(faces) for groups in edits.values() for faces in groups.values())


def pick(targets):
    _, colors = palette()
    samples = set()
    for shape, faces in targets.items():
        rgb = read_mesh_colors(om.MFnMesh(dag_path(shape)))
        samples.update(rgb[face] for face in faces)
    if len(samples) == 1:
        for color in colors:
            if color.rgb in samples:
                return color
    raise Conflict("Pick one painted polygon or a selection with a single Color ID.")


def select_by_id(color_id):
    _, colors = palette()
    color = next((color for color in colors if color.id == color_id), None)
    if color is None:
        raise Conflict("Choose an ID in the palette.")
    components = []
    for shape in selected_shapes() or scene_shapes():
        ids = read_mesh_colors(om.MFnMesh(dag_path(shape)))
        components.extend(ranges(shape, (face for face, rgb in enumerate(ids) if rgb == color.rgb)))
    if not components:
        raise Conflict(f"No polygons with {color.name} in this selection scope.")
    set_mode("Face")
    cmds.select(components, replace=True)


def material_targets(shapes):
    """Generate one bake scope per Maya material used by the selected meshes."""
    result = defaultdict(dict)
    for shape in shapes:
        path = dag_path(shape)
        mesh = om.MFnMesh(path)
        shader_sets, indices = mesh.getConnectedShaders(path.instanceNumber())
        names = []
        for shader_set in shader_sets:
            group = om.MFnDependencyNode(shader_set).name()
            shaders = cmds.listConnections(group + ".surfaceShader", source=True, destination=False) or []
            names.append(shaders[0] if shaders else None)
        per_material = defaultdict(list)
        for face, index in enumerate(indices):
            material = names[index] if index >= 0 else None
            if material:
                per_material[material].append(face)
        for material, faces in per_material.items():
            result[material][shape] = faces
    return dict(result)


def complete_material_targets(material):
    selected = set(selected_shapes())
    meshes = cmds.ls(dag=True, allPaths=True, type="mesh", long=True, noIntermediate=True) or []
    targets = material_targets(meshes).get(material, {})
    if not selected.intersection(targets):
        raise Conflict("Select the Maya meshes and material to bake.")
    missing = targets.keys() - selected
    if missing:
        components = [f"{shape}.f[{face}]" for shape in sorted(missing) for face in targets[shape]]
        names = ", ".join(shape.rsplit("|", 1)[-1] for shape in sorted(missing)[:3])
        raise Conflict(f"Incomplete material {material!r}. Missing meshes ({len(missing):,}) include "
                       f"{names}. Select Errors adds their faces to the selection.", components, add_to_selection=True)
    return targets


def select_components(components, keep_selection=False):
    grouped = defaultdict(set)
    for component in components:
        shape, marker, index = component.rpartition(".f[")
        if marker and index.endswith("]") and index[:-1].isdecimal():
            grouped[shape].add(int(index[:-1]))
    selection = []
    for shape, faces in grouped.items():
        if cmds.objExists(shape) and cmds.nodeType(shape) == "mesh":
            mesh = om.MFnMesh(dag_path(shape))
            selection.extend(ranges(shape, (face for face in faces if face < mesh.numPolygons)))
    if not selection:
        raise Conflict("Those polygons are no longer present. Bake again to refresh diagnostics.")
    set_mode("Face")
    if keep_selection:
        cmds.select(selection, add=True)
    else:
        cmds.select(selection, replace=True)


def coverage(targets):
    _, colors = palette()
    valid = {color.rgb for color in colors}
    painted = unpainted = invalid = 0
    for shape, faces in targets.items():
        ids = read_mesh_colors(om.MFnMesh(dag_path(shape)))
        for face in faces:
            rgb = ids[face]
            painted += rgb in valid
            unpainted += rgb is None
            invalid += rgb is not None and rgb not in valid
    return painted, unpainted, invalid


def bake_input(targets):
    scene_id, colors = palette()
    if not scene_id:
        raise Conflict("Paint the unpainted polygons before baking.",
                       (f"{shape}.f[{face}]" for shape, faces in targets.items() for face in faces))
    palette_by_rgb = {color.rgb: color.id for color in colors}
    triangles, surface_faces = [], []
    issues = defaultdict(list)
    for shape, faces in targets.items():
        path = dag_path(shape)
        mesh = om.MFnMesh(path)
        points = mesh.getPoints(om.MSpace.kWorld)
        polygon = om.MItMeshPolygon(path)
        rgb_values = read_mesh_colors(mesh)
        uv_counts, _ = mesh.getAssignedUVs(UV_SET) if UV_SET in mesh.getUVSetNames() else ((), ())
        for face in faces:
            name = f"{shape}.f[{face}]"
            rgb = rgb_values[face]
            if rgb not in palette_by_rgb:
                issues["unpainted" if rgb is None else "mixed or unknown ID"].append(name)
                continue
            polygon.setIndex(face)
            vertices = polygon.getVertices()
            if not uv_counts or uv_counts[face] != len(vertices):
                issues[f"missing {UV_SET} UVs"].append(name)
                continue
            uv = {vertex: tuple(polygon.getUV(local, UV_SET)) for local, vertex in enumerate(vertices)}
            _, indices = polygon.getTriangles(om.MSpace.kObject)
            if not indices:
                issues["cannot triangulate"].append(name)
                continue
            surface_faces.append(surface.Face(name, tuple(
                (points[index].x, points[index].y, points[index].z, *uv[index]) for index in vertices
            )))
            for start in range(0, len(indices), 3):
                triangles.append(bake.Triangle(name, tuple(uv[index] for index in indices[start:start + 3]),
                                               palette_by_rgb[rgb]))
    if issues:
        details = ["{} {} ({})".format(len(faces), issue, ", ".join(faces[:3]))
                   for issue, faces in issues.items()]
        raise Conflict("Bake blocked: " + " | ".join(details),
                       (face for faces in issues.values() for face in faces))
    return scene_id, colors, triangles, surface_faces
