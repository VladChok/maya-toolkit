"""Maya operations. Preview uses no DAG nodes. Mutations use native undoable commands."""

from contextlib import contextmanager
from dataclasses import dataclass
from dataclasses import replace as with_fields
from uuid import uuid4

from maya import cmds
from maya.api import OpenMaya as om

from .geometry import AXES, frame, matrix, oriented_box, principal_axes, slot_uvs


def dag(name):
    selected = om.MSelectionList()
    selected.add(name)
    return selected.getDagPath(0)


def xyz(value):
    return value.x, value.y, value.z


@contextmanager
def edit():
    if not cmds.undoInfo(q=True, state=True):
        raise RuntimeError("Enable Maya Undo before editing")
    name = "VI Mesh Stamp " + uuid4().hex[:8]
    cmds.undoInfo(openChunk=True, chunkName=name)
    try:
        yield
    except Exception:
        cmds.undoInfo(closeChunk=True)
        if cmds.undoInfo(q=True, undoName=True) == name:
            cmds.undo()
        raise
    else:
        cmds.undoInfo(closeChunk=True)


def set_matrix(node, m):
    # cmds.xform translations follow the active linear unit.
    m = list(m)
    m[12:15] = [om.MDistance(v, om.MDistance.kCentimeters).asUnits(om.MDistance.uiUnit()) for v in m[12:15]]
    cmds.xform(node, worldSpace=True, matrix=m)


def next_uv_slot():
    # Scene-owned slots survive save/reopen and follow native Undo and Redo.
    attrs = cmds.ls("*.viStampUvSlot", long=True, recursive=True) or []
    used = {cmds.getAttr(attr) for attr in attrs}
    return next(i for i in range(len(used) + 1) if i not in used)


def create(preset, placement, pack_uvs=True):
    slot = next_uv_slot() if pack_uvs else None
    node = cmds.createNode("transform", name="viStamp#", skipSelect=True)
    node = cmds.ls(node, long=True)[0]
    # The undoable transform owns the complete mesh, including its UV and edge data.
    mesh = om.MFnMesh()
    counts = [len(face) for face in preset.faces]
    mesh.create(
        [om.MPoint(*p) for p in preset.points],
        counts,
        [v for face in preset.faces for v in face],
        parent=dag(node).node(),
    )
    uvs = slot_uvs(preset.uvs, slot) if slot is not None else preset.uvs
    u, v = zip(*uvs)
    mesh.setUVs(u, v)
    mesh.assignUVs(counts, [i for face in preset.uv_faces for i in face])
    mesh.setEdgeSmoothings(
        list(range(mesh.numEdges)),
        [tuple(sorted(mesh.getEdgeVertices(i))) in preset.smooth_edges for i in range(mesh.numEdges)],
    )
    mesh.cleanupEdgeSmoothing()
    mesh.updateSurface()
    full_shape = mesh.fullPathName()
    cmds.addAttr(node, longName="viMeshStampP02", attributeType="bool", defaultValue=True)
    if slot is not None:
        cmds.addAttr(node, longName="viStampUvSlot", attributeType="long", defaultValue=slot, hidden=True)
    cmds.sets(full_shape, edit=True, forceElement="initialShadingGroup")
    set_matrix(node, placement)
    return node


def eligible(path):
    name = path.fullPathName()
    node = name.rsplit("|", 1)[0]
    if any(cmds.attributeQuery(tag, node=node, exists=True) for tag in ("viMeshStampP01", "viMeshStampP02")):
        return False
    return not path.isTemplated() and not any(
        cmds.getAttr(n + ".overrideEnabled") and cmds.getAttr(n + ".overrideDisplayType") != 0
        for n in (name, node)
    )


class Targets:
    def __init__(self, paths):
        self.paths = [
            (path, om.MFnMesh(path), om.MFnMesh.autoUniformGridParams()) for path in paths if eligible(path)
        ]

    def hit(self, origin, direction, allowed=None):
        """Choose nearest hit in world space even under mirrored, scaled parents."""
        closest = None
        for path, fn, accel in self.paths:
            if (
                not path.isValid()
                or not path.isVisible()
                or (allowed is not None and path.fullPathName() not in allowed)
            ):
                continue
            result = fn.closestIntersection(
                om.MFloatPoint(origin.x, origin.y, origin.z),
                om.MFloatVector(direction.x, direction.y, direction.z),
                om.MSpace.kWorld,
                closest[0] if closest else 1e10,
                False,
                accelParams=accel,
            )
            if not result:
                continue
            point, distance, face, triangle = result[:4]
            ids = fn.getPolygonTriangleVertices(face, triangle)
            a, b, c = [fn.getPoint(i, om.MSpace.kWorld) for i in ids]
            normal = (b - a) ^ (c - a)
            if normal.length() < 1e-12:
                continue
            normal.normalize()
            if normal * direction > 0:
                normal = -normal
            closest = distance, xyz(point), xyz(normal)
        return closest


def selection_target():
    selected = cmds.ls(selection=True, long=True) or []
    if len(selected) != 1 or cmds.nodeType(selected[0].split(".")[0]) != "transform" or "." in selected[0]:
        raise ValueError("Select one mesh transform in Object mode")
    node = selected[0]
    children = cmds.listRelatives(node, children=True, fullPath=True) or []
    shapes = cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True) or []
    if (
        len(shapes) != 1
        or cmds.nodeType(shapes[0]) != "mesh"
        or any(cmds.objectType(n, isAType="transform") for n in children)
    ):
        raise ValueError("Select a single mesh without child transforms")
    return node, dag(shapes[0])


@dataclass
class Placement:
    axes: tuple
    anchor: tuple
    fit: tuple = None
    pivot: bool = False

    def matrix(self, preset, settings):
        unit_cm = om.MDistance(1.0, om.MDistance.uiUnit()).asCentimeters()
        internal = with_fields(
            settings,
            depth=settings.depth * unit_cm,
            size=settings.size if self.fit else settings.size * unit_cm,
        )
        return matrix(preset, self.axes, self.anchor, internal, self.fit, self.pivot)


@dataclass
class Last:
    uid: str
    preset: object
    placement: Placement

    def adjust(self, settings):
        nodes = cmds.ls(self.uid, long=True) or []
        if len(nodes) != 1:
            raise ValueError("Last stamp unavailable in this scene")
        with edit():
            set_matrix(nodes[0], self.placement.matrix(self.preset, settings))


def stamp(preset, settings, placement):
    with edit():
        node = create(preset, placement.matrix(preset, settings), settings.pack_uvs)
    return Last(cmds.ls(node, uuid=True)[0], preset, placement)


def replace(preset, settings, pivot=False, axis="Auto", flip=False):
    node, path = selection_target()
    attr = node + ".visibility"
    if (
        not eligible(path)
        or dag(node).isInstanced()
        or not path.isVisible()
        or not cmds.getAttr(attr, settable=True)
        or cmds.referenceQuery(node, isNodeReferenced=True)
    ):
        raise ValueError("Replacement requires a visible editable non-instanced transform")
    pts = [xyz(p) for p in om.MFnMesh(path).getPoints(om.MSpace.kWorld)]
    transform = path.inclusiveMatrix()
    reference = [xyz(om.MVector(*v) * transform) for v in AXES]
    basis = frame(reference[2], reference[0])
    if axis == "Auto":
        axes = principal_axes(pts, basis)
    else:
        normal = reference["XYZ".index(axis)]
        axes = frame(normal, reference[2 if axis == "X" else 0])
    if flip:
        axes = frame(tuple(-a for a in axes[2]), axes[0])
    center, fit = oriented_box(pts, axes)
    if pivot:
        center = xyz(om.MFnTransform(dag(node)).rotatePivot(om.MSpace.kWorld))
    placement = Placement(axes, center, fit, pivot)
    with edit():
        new = create(preset, placement.matrix(preset, settings), settings.pack_uvs)
        cmds.setAttr(attr, False)
    return Last(cmds.ls(new, uuid=True)[0], preset, placement)
