"""
ID Map Picker — by vlad chok
=============================

Maya tool (v2) for fast face-based ID assignment feeding a Substance
Painter / shader pipeline. See chat cse_01PR5eS3s5SbpnZtRoUM4NjT for the
full pipeline spec. Summary:

    9 fixed technical IDs, stored per-face (face-vertex color, NOT material):

        B1 B2 B3   (blue group:  1 shadow / 2 main / 3 light)
        G1 G2 G3   (green group)
        R1 R2 R3   (red group)

    Source of truth  = Maya color set "id_by_vlad_chok" on the mesh.
    Export           = one flat PNG per texture set (material), named
                        "<texture_set>_id.png" (+ optional _id3 / _id9
                        variants), ready for the Substance "id" slot.
                        Exports now include bake-style padding: fixed pixels
                        or extreme dilation until island colors meet.

Artist-facing workflow is staged in two steps instead of 9 raw buttons:

    Stage 1 — Group:  BLUE / GREEN / RED   -> writes the group's main
                       tone (B2 / G2 / R2).
    Stage 2 — Tone:   1 Shadow / 2 Main / 3 Light  -> keeps each face's
                       existing group and only changes the tone. Faces
                       with no group yet fall back to the UI's active
                       group.

Compatible with Maya 2026 (Python 3, maya.api.OpenMaya 2.0).
No external dependencies (no PIL / numpy required).

Usage inside Maya:

    import id_map_picker
    id_map_picker.show_ui()
"""

from __future__ import division

import json
import os
import struct
import zlib
from functools import partial

import maya.cmds as cmds
import maya.api.OpenMaya as om2


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

COLOR_SET_NAME = "id_by_vlad_chok"

ID_VALUES = [
    "B1", "B2", "B3",
    "G1", "G2", "G3",
    "R1", "R2", "R3",
]

# 0-255 RGB. Placeholder values — swap for final approved colors later,
# structure (9 fixed IDs) must stay the same.
ID_PALETTE = {
    "B1": (0, 0, 128),
    "B2": (0, 0, 255),
    "B3": (90, 150, 255),

    "G1": (0, 90, 0),
    "G2": (0, 255, 0),
    "G3": (120, 255, 120),

    "R1": (128, 0, 0),
    "R2": (255, 0, 0),
    "R3": (255, 130, 130),
}

GROUPS = ("B", "G", "R")
TONES = (1, 2, 3)

GROUP_OF = {
    "B1": "B", "B2": "B", "B3": "B",
    "G1": "G", "G2": "G", "G3": "G",
    "R1": "R", "R2": "R", "R3": "R",
}

TONE_OF = {
    "B1": 1, "B2": 2, "B3": 3,
    "G1": 1, "G2": 2, "G3": 3,
    "R1": 1, "R2": 2, "R3": 3,
}

GROUP_LABEL = {"B": "BLUE", "G": "GREEN", "R": "RED"}
TONE_LABEL = {1: "1 Shadow", 2: "2 Main", 3: "3 Light"}

# Representative color used for the collapsed id3 map = the "main tone" (2)
# of each group. Change here if a different representative is preferred.
GROUP_PALETTE = {
    "B": ID_PALETTE["B2"],
    "G": ID_PALETTE["G2"],
    "R": ID_PALETTE["R2"],
}

# Maya convention: an unauthored per-vertex/face-vertex color has alpha -1.
# We rely on this to detect "never assigned" faces. We always write alpha
# 1.0 on assignment so the two states are unambiguous.
UNASSIGNED_ALPHA_THRESHOLD = 0.0

# Max normalized (0-1) RGB distance to still consider a stored color a
# valid match for one of the 9 palette IDs. Anything worse is "unknown".
ID_MATCH_TOLERANCE = 0.08

DEFAULT_EXPORT_RESOLUTION = 1024
DEFAULT_EXPORT_PADDING = 16
DEFAULT_EXPORT_EXTREME_PADDING = True


# ---------------------------------------------------------------------------
# Small utils
# ---------------------------------------------------------------------------

def _norm(rgb255):
    return (rgb255[0] / 255.0, rgb255[1] / 255.0, rgb255[2] / 255.0)


def _dist2(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2


def nearest_id(rgb_norm):
    """Return (id_name, distance) for the closest palette match."""
    best_id, best_d = None, None
    for id_name, rgb255 in ID_PALETTE.items():
        d = _dist2(rgb_norm, _norm(rgb255))
        if best_d is None or d < best_d:
            best_id, best_d = id_name, d
    return best_id, best_d ** 0.5


def _long_name(node):
    ls = cmds.ls(node, long=True) or []
    return ls[0] if ls else node


def _mesh_shape(transform_or_shape):
    """Return the (non-intermediate) mesh shape full path for a transform
    or shape node."""
    node = _long_name(transform_or_shape)
    if cmds.objExists(node) and cmds.nodeType(node) == "mesh":
        return node
    shapes = cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True) or []
    shapes = [s for s in shapes if cmds.nodeType(s) == "mesh"]
    return shapes[0] if shapes else None


def _mesh_transform(shape):
    parents = cmds.listRelatives(shape, parent=True, fullPath=True) or []
    return parents[0] if parents else shape


def _dag_path(node_name):
    sel = om2.MSelectionList()
    sel.add(node_name)
    return sel.getDagPath(0)


def _all_scene_mesh_transforms():
    shapes = cmds.ls(type="mesh", long=True, noIntermediate=True) or []
    transforms = sorted(set(_mesh_transform(s) for s in shapes))
    return transforms


def _target_meshes():
    """Meshes to operate on for preview/select/validate/export: works
    whether the user has the whole object selected OR just some face
    components selected (or nothing, in which case every mesh in the
    scene is used).

    `objectsOnly=True` is the key fix: it resolves component selections
    (e.g. "pCube1.f[0:5]") down to their owning object, exactly the same
    way it resolves a plain object selection — so callers don't need to
    special-case face vs. object selection.
    """
    sel = cmds.ls(selection=True, long=True, objectsOnly=True) or []
    meshes = set()
    for node in sel:
        shape = _mesh_shape(node)
        if shape:
            meshes.add(_mesh_transform(shape))
    if meshes:
        return sorted(meshes)
    return _all_scene_mesh_transforms()


# ---------------------------------------------------------------------------
# Color set
# ---------------------------------------------------------------------------

def create_color_set(mesh):
    """Ensure the id_by_vlad_chok color set exists on `mesh` and make it
    current. `mesh` can be a transform or shape name."""
    shape = _mesh_shape(mesh)
    if not shape:
        cmds.warning("ID Map Picker: '%s' has no mesh shape, skipped." % mesh)
        return None

    existing = cmds.polyColorSet(shape, query=True, allColorSets=True) or []
    if COLOR_SET_NAME not in existing:
        cmds.polyColorSet(shape, create=True, colorSet=COLOR_SET_NAME, representation="RGBA")
    cmds.polyColorSet(shape, currentColorSet=True, colorSet=COLOR_SET_NAME)
    return shape


# ---------------------------------------------------------------------------
# Selection helpers (face components, API2)
# ---------------------------------------------------------------------------

def _get_selected_faces_by_mesh():
    """Returns { mesh_transform_fullpath: [face_index, ...] } for
    whatever is currently selected — object/mesh selection, face
    selection, edge/vertex selection, or UV (UV shell) selection are all
    resolved down to face components via polyListComponentConversion,
    the same conversion Maya's own "Convert Selection > To Faces" uses.

    This means assignment works no matter how the artist selected
    geometry: by picking the whole mesh, by marquee-selecting faces, or
    by selecting a UV shell in the UV editor.
    """
    sel = cmds.ls(selection=True, long=True) or []
    if not sel:
        return {}
    try:
        converted = cmds.polyListComponentConversion(sel, toFace=True) or []
    except Exception:
        converted = []
    face_comps = cmds.filterExpand(converted, selectionMask=34, expand=True) or []

    result = {}
    for comp in face_comps:
        if ".f[" not in comp:
            continue
        obj_name, idx_part = comp.rsplit(".f[", 1)
        idx_part = idx_part.rstrip("]")
        if ":" in idx_part:
            lo, hi = idx_part.split(":")
            indices = range(int(lo), int(hi) + 1)
        else:
            indices = (int(idx_part),)
        shape = _mesh_shape(obj_name)
        transform = _mesh_transform(shape) if shape else obj_name
        result.setdefault(transform, []).extend(indices)
    return result


def _face_components(mesh, indices):
    """Build compact face component strings, e.g. mesh.f[3] / mesh.f[10:20]."""
    if not indices:
        return []
    indices = sorted(set(indices))
    comps = []
    start = prev = indices[0]
    for i in indices[1:]:
        if i == prev + 1:
            prev = i
            continue
        comps.append((start, prev))
        start = prev = i
    comps.append((start, prev))
    out = []
    for a, b in comps:
        out.append("%s.f[%d:%d]" % (mesh, a, b) if a != b else "%s.f[%d]" % (mesh, a))
    return out


def _write_id_to_faces(mesh, indices, id_name):
    r, g, b = _norm(ID_PALETTE[id_name])
    shape = create_color_set(mesh)
    if not shape:
        return False
    comps = _face_components(mesh, indices)
    if not comps:
        return False
    cmds.polyColorPerVertex(comps, r=r, g=g, b=b, a=1.0, colorRGB=(r, g, b), alpha=1.0)
    # Any write immediately turns on ID-color viewport preview for this
    # mesh — no need to separately press "Show ID preview" every time.
    if _PREVIEW_STATE["enabled"]:
        _enable_preview_on_mesh(shape)
    return True


# ---------------------------------------------------------------------------
# Reading: single generic pass over a mesh's authored ID colors
# ---------------------------------------------------------------------------

# MItMeshPolygon.getColor()'s exact call signature has been observed to
# differ between Maya API builds — some accept
# getColor(vertexIndex, colorSetName) positionally, others only accept
# the color set as a keyword, or only take a colorSet with no explicit
# vertex index (Maya 2026 raised "takes at most 1 argument (2 given)" on
# the plain 2-positional-arg form). Rather than hard-coding one signature,
# try the common shapes once and cache whichever one actually works.
_GETCOLOR_ATTEMPTS = (
    lambda it, lv, cs: it.getColor(lv, cs),
    lambda it, lv, cs: it.getColor(lv, colorSet=cs),
    lambda it, lv, cs: it.getColor(colorSet=cs),
    lambda it, lv, cs: it.getColor(cs),
)
_getcolor_style = [None]


def _read_corner_color(it, lv, color_set):
    """Read one face-vertex color from the current MItMeshPolygon face,
    trying multiple known-possible call signatures (see note above)."""
    order = range(len(_GETCOLOR_ATTEMPTS)) if _getcolor_style[0] is None else (_getcolor_style[0],)
    last_err = None
    for i in order:
        try:
            c = _GETCOLOR_ATTEMPTS[i](it, lv, color_set)
        except TypeError as e:
            last_err = e
            continue
        _getcolor_style[0] = i
        return c
    raise RuntimeError("ID Map Picker: no working MItMeshPolygon.getColor() signature "
                        "found (%s)" % last_err)


def _average_face_color(mesh, face_index):
    """Read the (averaged) face-vertex color of one face from the id
    color set. Returns MColor-like tuple (r,g,b,a) or None."""
    shape = _mesh_shape(mesh)
    if not shape:
        return None
    if COLOR_SET_NAME not in (cmds.polyColorSet(shape, query=True, allColorSets=True) or []):
        return None

    dag_path = _dag_path(shape)
    it = om2.MItMeshPolygon(dag_path)
    it.setIndex(face_index)
    n = it.polygonVertexCount()
    r = g = b = a = 0.0
    count = 0
    for lv in range(n):
        try:
            c = _read_corner_color(it, lv, COLOR_SET_NAME)
        except RuntimeError:
            continue
        r += c.r
        g += c.g
        b += c.b
        a += c.a
        count += 1
    if count == 0:
        return None
    return (r / count, g / count, b / count, a / count)


def _iter_face_colors(meshes=None):
    """Yield (mesh, face_index, color_or_None) for every face of every
    target mesh that HAS the id color set (meshes without the color set
    are skipped entirely — callers that care, e.g. validate_unassigned,
    handle that case separately). color is (r,g,b,a) 0-1 or None if the
    face has no authored corners at all."""
    meshes = meshes if meshes is not None else _target_meshes()
    for mesh in meshes:
        shape = _mesh_shape(mesh)
        if not shape:
            continue
        if COLOR_SET_NAME not in (cmds.polyColorSet(shape, query=True, allColorSets=True) or []):
            continue
        dag_path = _dag_path(shape)
        it = om2.MItMeshPolygon(dag_path)
        while not it.isDone():
            face_index = it.index()
            n = it.polygonVertexCount()
            r = g = b = a = 0.0
            count = 0
            for lv in range(n):
                try:
                    c = _read_corner_color(it, lv, COLOR_SET_NAME)
                except RuntimeError:
                    continue
                r += c.r
                g += c.g
                b += c.b
                a += c.a
                count += 1
            it.next()
            if count == 0:
                yield mesh, face_index, None
            else:
                yield mesh, face_index, (r / count, g / count, b / count, a / count)


def _color_to_id(color):
    """(r,g,b,a) -> (id_name_or_None, dist_or_None). None if unassigned
    or color doesn't match any palette entry within tolerance."""
    if color is None or color[3] < UNASSIGNED_ALPHA_THRESHOLD:
        return None, None
    id_name, dist = nearest_id(color[:3])
    if dist > ID_MATCH_TOLERANCE:
        return None, dist
    return id_name, dist


# ---------------------------------------------------------------------------
# Stage 1 — Group assignment (writes the group's main tone, e.g. B2)
# ---------------------------------------------------------------------------

def assign_group_main_tone(group):
    """BLUE/GREEN/RED button: assign the group's main tone (B2/G2/R2) to
    the selected faces. This is the fast first pass over the model."""
    if group not in GROUPS:
        cmds.warning("ID Map Picker: unknown group '%s'." % group)
        return False
    return assign_id_to_selected_faces("%s2" % group)


# ---------------------------------------------------------------------------
# Stage 2 — Tone assignment (preserves each face's existing group)
# ---------------------------------------------------------------------------

def assign_tone_to_selected_faces(tone, active_group=None):
    """1 Shadow / 2 Main / 3 Light button.

    For each selected face:
      - if it already has a recognized ID, keep its GROUP and switch only
        the tone (e.g. B2 + tone 1 -> B1).
      - if it has no ID yet (or an unrecognized color), fall back to
        `active_group` (the group currently active in the UI).
      - if there's no existing group AND no active_group, the face is
        skipped with a warning (nothing sensible to assign).
    """
    if tone not in TONES:
        cmds.warning("ID Map Picker: unknown tone '%s'." % tone)
        return False

    faces_by_mesh = _get_selected_faces_by_mesh()
    if not faces_by_mesh:
        cmds.warning("ID Map Picker: select some polygon faces first.")
        return False

    # target_id -> { mesh: [face_index, ...] }
    by_target = {}
    skipped = 0
    for mesh, indices in faces_by_mesh.items():
        for face_index in indices:
            color = _average_face_color(mesh, face_index)
            id_name, _dist = _color_to_id(color)
            group = GROUP_OF[id_name] if id_name else active_group
            if not group:
                skipped += 1
                continue
            target_id = "%s%d" % (group, tone)
            by_target.setdefault(target_id, {}).setdefault(mesh, []).append(face_index)

    if skipped:
        cmds.warning("ID Map Picker: %d face(s) skipped — no existing group and no "
                      "active group selected (pick BLUE/GREEN/RED first)." % skipped)

    if not by_target:
        return False

    for target_id, mesh_map in by_target.items():
        for mesh, indices in mesh_map.items():
            _write_id_to_faces(mesh, indices, target_id)
    return True


# ---------------------------------------------------------------------------
# Direct / exact assignment (kept for scripting + used by Stage 1/2 above)
# ---------------------------------------------------------------------------

def assign_id_to_selected_faces(id_name):
    """Assign an exact id_name (e.g. "B2") to the currently selected
    polygon faces, writing a flat face-vertex color into COLOR_SET_NAME."""
    if id_name not in ID_PALETTE:
        cmds.warning("ID Map Picker: unknown id '%s'." % id_name)
        return False

    faces_by_mesh = _get_selected_faces_by_mesh()
    if not faces_by_mesh:
        cmds.warning("ID Map Picker: select some polygon faces first.")
        return False

    ok = False
    for mesh, indices in faces_by_mesh.items():
        if _write_id_to_faces(mesh, indices, id_name):
            ok = True
    return ok


def pick_id_from_selected_face():
    """Read the ID of the first selected face. Returns id_name or None."""
    faces_by_mesh = _get_selected_faces_by_mesh()
    if not faces_by_mesh:
        cmds.warning("ID Map Picker: select a face first.")
        return None
    mesh, indices = next(iter(faces_by_mesh.items()))
    if not indices:
        return None
    color = _average_face_color(mesh, indices[0])
    id_name, dist = _color_to_id(color)
    if id_name is None:
        if color is None or color[3] < UNASSIGNED_ALPHA_THRESHOLD:
            cmds.warning("ID Map Picker: selected face has no ID assigned yet.")
        else:
            cmds.warning("ID Map Picker: face color doesn't cleanly match a known ID "
                          "(dist %.3f)." % (dist or 0.0))
    return id_name


def select_faces_by_id(id_name):
    """Select every face (across target meshes) whose stored color matches
    id_name exactly."""
    if id_name not in ID_PALETTE:
        cmds.warning("ID Map Picker: unknown id '%s'." % id_name)
        return

    to_select = []
    for mesh, face_index, color in _iter_face_colors():
        got, dist = _color_to_id(color)
        if got == id_name:
            to_select.append("%s.f[%d]" % (mesh, face_index))

    if not to_select:
        cmds.warning("ID Map Picker: no faces found with ID '%s'." % id_name)
        cmds.select(clear=True)
        return
    cmds.select(to_select, replace=True)


def select_faces_by_group(group):
    """Select every face (across target meshes) belonging to a group,
    regardless of tone (B1/B2/B3 all count as BLUE, etc.)."""
    if group not in GROUPS:
        cmds.warning("ID Map Picker: unknown group '%s'." % group)
        return

    to_select = []
    for mesh, face_index, color in _iter_face_colors():
        got, dist = _color_to_id(color)
        if got and GROUP_OF[got] == group:
            to_select.append("%s.f[%d]" % (mesh, face_index))

    if not to_select:
        cmds.warning("ID Map Picker: no faces found in group '%s'." % group)
        cmds.select(clear=True)
        return
    cmds.select(to_select, replace=True)


# ---------------------------------------------------------------------------
# Preview (viewport vertex colors)
# ---------------------------------------------------------------------------

# Global toggle state: True = viewport shows ID colors (default, and
# auto-forced on by every assignment write), False = viewport shows the
# normal shaded material (artist explicitly flipped the toggle to check
# the real shader/material look).
_PREVIEW_STATE = {"enabled": True}


def _enable_preview_on_mesh(shape):
    cmds.polyColorSet(shape, currentColorSet=True, colorSet=COLOR_SET_NAME)
    cmds.polyOptions(shape, colorMaterialChannel="none", colorShadedDisplay=True)
    cmds.setAttr(shape + ".displayColors", 1)


def show_vertex_color_preview():
    for mesh in _target_meshes():
        shape = _mesh_shape(mesh)
        if not shape:
            continue
        if COLOR_SET_NAME not in (cmds.polyColorSet(shape, query=True, allColorSets=True) or []):
            continue
        _enable_preview_on_mesh(shape)


def hide_vertex_color_preview():
    for mesh in _target_meshes():
        shape = _mesh_shape(mesh)
        if not shape:
            continue
        try:
            cmds.setAttr(shape + ".displayColors", 0)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate_unassigned_faces(meshes=None):
    """Returns { mesh: [face_index, ...] } for faces with no ID color
    authored yet (alpha < 0, Maya's "unset" convention, or no id color
    set on the mesh at all)."""
    meshes = meshes if meshes is not None else _target_meshes()
    report = {}
    have_colorset_meshes = []
    for mesh in meshes:
        shape = _mesh_shape(mesh)
        if not shape:
            continue
        if COLOR_SET_NAME not in (cmds.polyColorSet(shape, query=True, allColorSets=True) or []):
            face_count = cmds.polyEvaluate(shape, face=True) or 0
            if face_count:
                report[mesh] = list(range(face_count))
        else:
            have_colorset_meshes.append(mesh)

    for mesh, face_index, color in _iter_face_colors(have_colorset_meshes):
        if color is None or color[3] < UNASSIGNED_ALPHA_THRESHOLD:
            report.setdefault(mesh, []).append(face_index)

    if report:
        total = sum(len(v) for v in report.values())
        cmds.warning("ID Map Picker: %d face(s) without an assigned ID across %d mesh(es)." %
                      (total, len(report)))
    return report


def validate_unknown_ids(meshes=None):
    """Returns { mesh: [(face_index, distance), ...] } for faces whose
    authored color doesn't cleanly match one of the 9 palette IDs."""
    report = {}
    for mesh, face_index, color in _iter_face_colors(meshes):
        if color is None or color[3] < UNASSIGNED_ALPHA_THRESHOLD:
            continue
        got, dist = nearest_id(color[:3])
        if dist > ID_MATCH_TOLERANCE:
            report.setdefault(mesh, []).append((face_index, dist))

    if report:
        total = sum(len(v) for v in report.values())
        cmds.warning("ID Map Picker: %d face(s) with an unrecognized ID color across %d mesh(es)." %
                      (total, len(report)))
    return report


# ---------------------------------------------------------------------------
# Texture set (material) detection
# ---------------------------------------------------------------------------

def get_face_material_map(mesh):
    """Returns (material_name_per_face_index: dict, face_count: int) for
    the given mesh transform, resolving per-face shading engine
    assignments (handles both whole-object and face-level assignment)."""
    shape = _mesh_shape(mesh)
    if not shape:
        return {}, 0
    face_count = cmds.polyEvaluate(shape, face=True) or 0
    result = {}

    sgs = cmds.listSets(object=shape, type=1) or []
    all_sgs = cmds.ls(type="shadingEngine")
    for sg in all_sgs:
        members = cmds.sets(sg, query=True) or []
        if not members:
            continue
        relevant = [m for m in members if m == shape or m == mesh or m.startswith(shape + ".") or m.startswith(mesh + ".")]
        if not relevant and sg not in sgs:
            continue

        mat_conn = cmds.listConnections(sg + ".surfaceShader", source=True, destination=False) or []
        mat_name = mat_conn[0] if mat_conn else sg

        if shape in relevant or mesh in relevant or (not relevant and sg in sgs):
            for f in range(face_count):
                result[f] = mat_name
            continue

        for m in relevant:
            expanded = cmds.filterExpand(m, selectionMask=34, expand=True) or [m]
            for comp in expanded:
                if ".f[" not in comp:
                    continue
                idx_part = comp.split(".f[")[1].rstrip("]")
                if ":" in idx_part:
                    lo, hi = idx_part.split(":")
                    for i in range(int(lo), int(hi) + 1):
                        result[i] = mat_name
                else:
                    result[int(idx_part)] = mat_name

    return result, face_count


def get_texture_sets_in_scene():
    """Convenience listing for the UI: all material names driving at
    least one mesh in the scene."""
    names = set()
    for mesh in _all_scene_mesh_transforms():
        mat_map, _ = get_face_material_map(mesh)
        names.update(mat_map.values())
    return sorted(names)


# ---------------------------------------------------------------------------
# Rasterization (pure Python, no numpy/PIL) + minimal PNG writer
# ---------------------------------------------------------------------------

def _fill_triangle(buf, width, height, p0, p1, p2, rgba):
    min_x = max(int(min(p0[0], p1[0], p2[0])), 0)
    max_x = min(int(max(p0[0], p1[0], p2[0])) + 1, width)
    min_y = max(int(min(p0[1], p1[1], p2[1])), 0)
    max_y = min(int(max(p0[1], p1[1], p2[1])) + 1, height)
    if min_x >= max_x or min_y >= max_y:
        return

    denom = (p1[1] - p2[1]) * (p0[0] - p2[0]) + (p2[0] - p1[0]) * (p0[1] - p2[1])
    if abs(denom) < 1e-9:
        return

    r, g, b, a = rgba
    for y in range(min_y, max_y):
        py = y + 0.5
        for x in range(min_x, max_x):
            px = x + 0.5
            w0 = ((p1[1] - p2[1]) * (px - p2[0]) + (p2[0] - p1[0]) * (py - p2[1])) / denom
            w1 = ((p2[1] - p0[1]) * (px - p2[0]) + (p0[0] - p2[0]) * (py - p2[1])) / denom
            w2 = 1.0 - w0 - w1
            if w0 >= -1e-6 and w1 >= -1e-6 and w2 >= -1e-6:
                idx = (y * width + x) * 4
                buf[idx] = r
                buf[idx + 1] = g
                buf[idx + 2] = b
                buf[idx + 3] = a


def _pad_rasterized_id_map(buf, width, height, padding=DEFAULT_EXPORT_PADDING, extreme=False):
    """Dilate authored UV pixels into transparent background pixels.

    The rasterizer marks real face coverage with alpha=255 and untouched
    background with alpha=0. Padding grows only into alpha=0 pixels, so real
    black/unassigned faces stay protected instead of being overwritten.

    extreme=True behaves like bake-tool extreme padding: every empty pixel is
    filled by the nearest already-authored island color, so color fronts meet
    each other instead of fading to black gutters.
    """
    if not buf or width <= 0 or height <= 0:
        return buf

    try:
        padding = int(padding)
    except Exception:
        padding = 0

    if not extreme and padding <= 0:
        return buf

    total = width * height
    dist = [-1] * total
    queue = []

    for pix in range(total):
        if buf[pix * 4 + 3] != 0:
            dist[pix] = 0
            queue.append(pix)

    # Nothing authored: leave it black/transparent; caller will make it opaque.
    if not queue:
        return buf

    qi = 0
    while qi < len(queue):
        pix = queue[qi]
        qi += 1
        d = dist[pix]
        if (not extreme) and d >= padding:
            continue

        x = pix % width
        y = pix // width
        src = pix * 4
        r, g, b = buf[src], buf[src + 1], buf[src + 2]

        for oy in (-1, 0, 1):
            ny = y + oy
            if ny < 0 or ny >= height:
                continue
            row = ny * width
            for ox in (-1, 0, 1):
                if ox == 0 and oy == 0:
                    continue
                nx = x + ox
                if nx < 0 or nx >= width:
                    continue
                npix = row + nx
                if dist[npix] != -1:
                    continue
                dist[npix] = d + 1
                ni = npix * 4
                buf[ni] = r
                buf[ni + 1] = g
                buf[ni + 2] = b
                buf[ni + 3] = 255
                queue.append(npix)

    return buf


def _make_opaque(buf):
    for i in range(3, len(buf), 4):
        buf[i] = 255
    return buf


def _rasterize(width, height, faces, padding=DEFAULT_EXPORT_PADDING, extreme_padding=DEFAULT_EXPORT_EXTREME_PADDING):
    """faces: list of (uv_list, (r,g,b) 0-1). Returns opaque RGBA bytearray.

    Export padding is applied after rasterizing the real UV islands. The
    background starts transparent internally, then colored pixels are dilated
    into it, and the final PNG is made opaque.
    """
    # Internal alpha=0 means "empty gutter/background". Real faces write alpha=255.
    buf = bytearray([0, 0, 0, 0]) * (width * height)
    for uvs, color in faces:
        n = len(uvs)
        if n < 3:
            continue
        r = int(round(max(0.0, min(1.0, color[0])) * 255))
        g = int(round(max(0.0, min(1.0, color[1])) * 255))
        b = int(round(max(0.0, min(1.0, color[2])) * 255))
        px = [(u * width, (1.0 - v) * height) for (u, v) in uvs]
        for i in range(1, n - 1):
            _fill_triangle(buf, width, height, px[0], px[i], px[i + 1], (r, g, b, 255))

    _pad_rasterized_id_map(buf, width, height, padding=padding, extreme=extreme_padding)
    return _make_opaque(buf)


def _write_png(path, width, height, rgba_bytes):
    """Minimal dependency-free 8-bit RGBA PNG writer."""

    def chunk(tag, data):
        c = tag + data
        return struct.pack("!I", len(data)) + c + struct.pack("!I", zlib.crc32(c) & 0xffffffff)

    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack("!IIBBBBB", width, height, 8, 6, 0, 0, 0)  # color type 6 = RGBA
    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)  # filter type: None
        raw.extend(rgba_bytes[y * stride:(y + 1) * stride])
    idat = zlib.compress(bytes(raw), 9)
    with open(path, "wb") as f:
        f.write(sig)
        f.write(chunk(b"IHDR", ihdr))
        f.write(chunk(b"IDAT", idat))
        f.write(chunk(b"IEND", b""))


# ---------------------------------------------------------------------------
# Preview toggle icons (small generated PNGs, no external image assets)
# ---------------------------------------------------------------------------

def _generate_ball_icon(path, mode):
    """32x32 icon: a simple shaded sphere. mode="id" -> a blue/green/red
    tri-band gradient ball (ID preview is ON). mode="shader" -> a plain
    gray ball (normal shaded material view, ID preview is OFF)."""
    size = 32
    buf = bytearray([0, 0, 0, 0]) * (size * size)
    cx = cy = size / 2.0
    radius = size / 2.0 - 1.5
    for y in range(size):
        for x in range(size):
            dx = (x + 0.5) - cx
            dy = (y + 0.5) - cy
            dist = (dx * dx + dy * dy) ** 0.5
            if dist > radius:
                continue
            shade = max(0.35, 1.0 - (dist / radius) * 0.55)
            if mode == "id":
                t = (y + 0.5) / size
                if t < 0.33:
                    base = (0, 90, 230)
                elif t < 0.66:
                    base = (40, 200, 70)
                else:
                    base = (220, 55, 55)
            else:
                base = (175, 175, 175)
            r = int(min(255, base[0] * shade))
            g = int(min(255, base[1] * shade))
            b = int(min(255, base[2] * shade))
            idx = (y * size + x) * 4
            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b
            buf[idx + 3] = 255
    _write_png(path, size, size, buf)


_ICON_CACHE = {}


def _icon_paths():
    if "id" in _ICON_CACHE and "shader" in _ICON_CACHE:
        return _ICON_CACHE["id"], _ICON_CACHE["shader"]
    try:
        tmp_dir = cmds.internalVar(userTmpDir=True)
    except Exception:
        tmp_dir = os.environ.get("TMPDIR", "/tmp/")
    tmp_dir = tmp_dir.rstrip("/\\")
    id_path = tmp_dir + "/id_map_picker_icon_id.png"
    shader_path = tmp_dir + "/id_map_picker_icon_shader.png"
    if not os.path.exists(id_path):
        _generate_ball_icon(id_path, "id")
    if not os.path.exists(shader_path):
        _generate_ball_icon(shader_path, "shader")
    _ICON_CACHE["id"] = id_path
    _ICON_CACHE["shader"] = shader_path
    return id_path, shader_path


def _collect_faces_for_export(mesh, wanted_face_indices, uv_set=None):
    """Yields (id_name_or_None, uv_list, face_index) for the requested
    faces of `mesh`, reading UVs + the id color set via MItMeshPolygon."""
    shape = _mesh_shape(mesh)
    if not shape:
        return
    has_colorset = COLOR_SET_NAME in (cmds.polyColorSet(shape, query=True, allColorSets=True) or [])
    dag_path = _dag_path(shape)
    it = om2.MItMeshPolygon(dag_path)
    wanted = set(wanted_face_indices) if wanted_face_indices is not None else None
    active_uv_set = uv_set or cmds.polyUVSet(shape, query=True, currentUVSet=True)
    active_uv_set = active_uv_set[0] if active_uv_set else None

    while not it.isDone():
        face_index = it.index()
        if wanted is not None and face_index not in wanted:
            it.next()
            continue
        n = it.polygonVertexCount()
        uvs = []
        ok = True
        for lv in range(n):
            try:
                u, v = it.getUV(lv, active_uv_set) if active_uv_set else it.getUV(lv)
            except RuntimeError:
                ok = False
                break
            uvs.append((u, v))
        if not ok or n < 3:
            it.next()
            continue

        id_name = None
        if has_colorset:
            r = g = b = a = 0.0
            count = 0
            for lv in range(n):
                try:
                    c = _read_corner_color(it, lv, COLOR_SET_NAME)
                except RuntimeError:
                    continue
                r += c.r
                g += c.g
                b += c.b
                a += c.a
                count += 1
            if count and (a / count) >= UNASSIGNED_ALPHA_THRESHOLD:
                candidate, dist = nearest_id((r / count, g / count, b / count))
                if dist <= ID_MATCH_TOLERANCE:
                    id_name = candidate

        yield id_name, uvs, face_index
        it.next()


def export_id_maps(output_dir, resolution=DEFAULT_EXPORT_RESOLUTION,
                    write_final=True, write_id3=False, write_id9=False,
                    meshes=None, texture_sets=None,
                    padding=DEFAULT_EXPORT_PADDING,
                    extreme_padding=DEFAULT_EXPORT_EXTREME_PADDING):
    """Core export.

    write_final -> "<texture_set>_id.png"   (9-color, for Substance ID slot)
    write_id9   -> "<texture_set>_id9.png"  (same content, explicit debug name)
    write_id3   -> "<texture_set>_id3.png"  (collapsed 3-group map)

    Returns { texture_set_name: {"id": path_or_None, "id3": path_or_None,
                                  "id9": path_or_None} }.
    """
    if not output_dir:
        cmds.warning("ID Map Picker: choose an output folder first.")
        return {}

    meshes = meshes or _target_meshes()
    if not meshes:
        cmds.warning("ID Map Picker: no meshes to export.")
        return {}

    per_set_faces = {}  # texture_set -> list of (id_name, uvs)
    for mesh in meshes:
        mat_map, _ = get_face_material_map(mesh)
        if not mat_map:
            cmds.warning("ID Map Picker: '%s' has no material assignment, skipped." % mesh)
            continue
        for id_name, uvs, face_index in _collect_faces_for_export(mesh, None):
            mat_name = mat_map.get(face_index)
            if mat_name is None:
                continue
            if texture_sets and mat_name not in texture_sets:
                continue
            per_set_faces.setdefault(mat_name, []).append((id_name, uvs))

    results = {}
    for tex_set, entries in per_set_faces.items():
        results[tex_set] = {"id": None, "id3": None, "id9": None}

        missing = [1 for (idn, _uvs) in entries if idn is None]
        if missing:
            cmds.warning("ID Map Picker: %d face(s) in texture set '%s' have no valid ID "
                          "and will export as black." % (len(missing), tex_set))

        if write_final or write_id9:
            id9_faces = [(uvs, _norm(ID_PALETTE[idn]) if idn else (0.0, 0.0, 0.0))
                         for (idn, uvs) in entries]
            buf = _rasterize(resolution, resolution, id9_faces, padding=padding, extreme_padding=extreme_padding)
            if write_id9:
                path9 = "%s/%s_id9.png" % (output_dir.rstrip("/"), tex_set)
                _write_png(path9, resolution, resolution, buf)
                results[tex_set]["id9"] = path9
            if write_final:
                path_final = "%s/%s_id.png" % (output_dir.rstrip("/"), tex_set)
                _write_png(path_final, resolution, resolution, buf)
                results[tex_set]["id"] = path_final

        if write_id3:
            id3_faces = [(uvs, _norm(GROUP_PALETTE[GROUP_OF[idn]]) if idn else (0.0, 0.0, 0.0))
                         for (idn, uvs) in entries]
            buf3 = _rasterize(resolution, resolution, id3_faces, padding=padding, extreme_padding=extreme_padding)
            path3 = "%s/%s_id3.png" % (output_dir.rstrip("/"), tex_set)
            _write_png(path3, resolution, resolution, buf3)
            results[tex_set]["id3"] = path3

    return results


def export_all_maps(output_dir, resolution=DEFAULT_EXPORT_RESOLUTION, meshes=None, texture_sets=None, padding=DEFAULT_EXPORT_PADDING, extreme_padding=DEFAULT_EXPORT_EXTREME_PADDING):
    """Main artist-facing export: final 9-color '<set>_id.png' for
    Substance + collapsed '<set>_id3.png' helper map. No debug id9 file."""
    return export_id_maps(output_dir, resolution, write_final=True, write_id3=True,
                           write_id9=False, meshes=meshes, texture_sets=texture_sets,
                           padding=padding, extreme_padding=extreme_padding)


def export_final_id_only(output_dir, resolution=DEFAULT_EXPORT_RESOLUTION, meshes=None, texture_sets=None, padding=DEFAULT_EXPORT_PADDING, extreme_padding=DEFAULT_EXPORT_EXTREME_PADDING):
    return export_id_maps(output_dir, resolution, write_final=True, write_id3=False,
                           write_id9=False, meshes=meshes, texture_sets=texture_sets,
                           padding=padding, extreme_padding=extreme_padding)


def export_id3_only(output_dir, resolution=DEFAULT_EXPORT_RESOLUTION, meshes=None, texture_sets=None, padding=DEFAULT_EXPORT_PADDING, extreme_padding=DEFAULT_EXPORT_EXTREME_PADDING):
    return export_id_maps(output_dir, resolution, write_final=False, write_id3=True,
                           write_id9=False, meshes=meshes, texture_sets=texture_sets,
                           padding=padding, extreme_padding=extreme_padding)


def export_id9_debug_only(output_dir, resolution=DEFAULT_EXPORT_RESOLUTION, meshes=None, texture_sets=None, padding=DEFAULT_EXPORT_PADDING, extreme_padding=DEFAULT_EXPORT_EXTREME_PADDING):
    return export_id_maps(output_dir, resolution, write_final=False, write_id3=False,
                           write_id9=True, meshes=meshes, texture_sets=texture_sets,
                           padding=padding, extreme_padding=extreme_padding)


# Kept for spec/API compatibility (see chat's "Useful functions" list).
def export_id9_maps(output_dir, resolution=DEFAULT_EXPORT_RESOLUTION, meshes=None, texture_sets=None, padding=DEFAULT_EXPORT_PADDING, extreme_padding=DEFAULT_EXPORT_EXTREME_PADDING):
    return export_id9_debug_only(output_dir, resolution, meshes=meshes, texture_sets=texture_sets,
                                 padding=padding, extreme_padding=extreme_padding)


def export_id3_maps(output_dir, resolution=DEFAULT_EXPORT_RESOLUTION, meshes=None, texture_sets=None, padding=DEFAULT_EXPORT_PADDING, extreme_padding=DEFAULT_EXPORT_EXTREME_PADDING):
    return export_id3_only(output_dir, resolution, meshes=meshes, texture_sets=texture_sets,
                           padding=padding, extreme_padding=extreme_padding)


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

_WIN = "idMapPickerWin_by_vlad_chok"
_STATE = {"group": None, "tone": None}


def _refresh_status():
    if not cmds.text("idmp_statusText", exists=True):
        return
    g = _STATE.get("group")
    t = _STATE.get("tone")
    if g and t:
        label = "Active: %s / %s   (id %s%d)" % (GROUP_LABEL[g], TONE_LABEL[t], g, t)
    elif g:
        label = "Active group: %s   tone: —" % GROUP_LABEL[g]
    else:
        label = "Active group: —   tone: —"
    cmds.text("idmp_statusText", edit=True, label=label)


def _on_group(group, *_args):
    assign_group_main_tone(group)
    _STATE["group"] = group
    _STATE["tone"] = 2
    _refresh_status()


def _on_tone(tone, *_args):
    assign_tone_to_selected_faces(tone, active_group=_STATE.get("group"))
    _STATE["tone"] = tone
    _refresh_status()


def _on_pick(*_args):
    id_name = pick_id_from_selected_face()
    if id_name:
        _STATE["group"] = GROUP_OF[id_name]
        _STATE["tone"] = TONE_OF[id_name]
        _refresh_status()


def _on_select_same_group(*_args):
    g = _STATE.get("group")
    if not g:
        cmds.warning("ID Map Picker: no active group yet — assign BLUE/GREEN/RED "
                      "or Pick from a face first.")
        return
    select_faces_by_group(g)


def _on_select_exact(*_args):
    g, t = _STATE.get("group"), _STATE.get("tone")
    if not g or not t:
        cmds.warning("ID Map Picker: no active ID yet — assign or Pick from a face first.")
        return
    select_faces_by_id("%s%d" % (g, t))


def _refresh_preview_icon():
    if not cmds.iconTextButton("idmp_previewToggle", exists=True):
        return
    id_path, shader_path = _icon_paths()
    cmds.iconTextButton(
        "idmp_previewToggle", edit=True,
        image=id_path if _PREVIEW_STATE["enabled"] else shader_path,
        annotation="ID color preview is ON — click to see the normal shader"
        if _PREVIEW_STATE["enabled"] else
        "Normal shader view — click to show ID colors")


def _on_toggle_preview(*_args):
    _PREVIEW_STATE["enabled"] = not _PREVIEW_STATE["enabled"]
    if _PREVIEW_STATE["enabled"]:
        show_vertex_color_preview()
    else:
        hide_vertex_color_preview()
    _refresh_preview_icon()


def _open_export_panel(*_args):
    if cmds.frameLayout("idmp_exportFrame", exists=True):
        cmds.frameLayout("idmp_exportFrame", edit=True, collapse=False)


def _on_validate(*_args):
    unassigned = validate_unassigned_faces()
    unknown = validate_unknown_ids()
    if not unassigned and not unknown:
        if hasattr(cmds, "inViewMessage"):
            cmds.inViewMessage(amg="ID Map Picker: all faces OK.", pos="topCenter", fade=True)
        print("ID Map Picker: validation OK, no issues found.")


def _get_output_dir():
    return cmds.textField("idmp_outDir", query=True, text=True) if \
        cmds.textField("idmp_outDir", exists=True) else ""


def _browse_output_dir(*_args):
    res = cmds.fileDialog2(fileMode=3, caption="ID Map Picker — choose export folder")
    if res:
        cmds.textField("idmp_outDir", edit=True, text=res[0])


def _get_resolution():
    if cmds.intField("idmp_resolution", exists=True):
        return cmds.intField("idmp_resolution", query=True, value=True)
    return DEFAULT_EXPORT_RESOLUTION


def _get_export_padding():
    if cmds.intField("idmp_padding", exists=True):
        return cmds.intField("idmp_padding", query=True, value=True)
    return DEFAULT_EXPORT_PADDING


def _get_extreme_padding():
    if cmds.checkBox("idmp_extremePadding", exists=True):
        return bool(cmds.checkBox("idmp_extremePadding", query=True, value=True))
    return DEFAULT_EXPORT_EXTREME_PADDING


def _selected_texture_set_filter():
    val = cmds.optionMenu("idmp_texSetMenu", query=True, value=True) if \
        cmds.optionMenu("idmp_texSetMenu", exists=True) else "auto from selected"
    if val == "auto from selected":
        return None
    return [val]


def _refresh_texture_sets(*_args):
    if not cmds.optionMenu("idmp_texSetMenu", exists=True):
        return
    items = cmds.optionMenu("idmp_texSetMenu", query=True, itemListLong=True) or []
    for it in items:
        cmds.deleteUI(it)
    cmds.menuItem(parent="idmp_texSetMenu", label="auto from selected")
    for name in get_texture_sets_in_scene():
        cmds.menuItem(parent="idmp_texSetMenu", label=name)


def _report_export(results):
    if not results:
        return
    print("ID Map Picker: exported -> " + json.dumps(results, indent=2))
    if hasattr(cmds, "inViewMessage"):
        cmds.inViewMessage(amg="ID Map Picker: export done (%d texture set(s))." % len(results),
                            pos="topCenter", fade=True)


def _on_export_all(*_args):
    out_dir = _get_output_dir()
    if not out_dir:
        cmds.warning("ID Map Picker: choose an output folder first.")
        return
    res = _get_resolution()
    tex_sets = _selected_texture_set_filter()
    _report_export(export_all_maps(out_dir, resolution=res, texture_sets=tex_sets,
                                   padding=_get_export_padding(),
                                   extreme_padding=_get_extreme_padding()))


def _on_export_final_only(*_args):
    out_dir = _get_output_dir()
    if not out_dir:
        cmds.warning("ID Map Picker: choose an output folder first.")
        return
    _report_export(export_final_id_only(out_dir, resolution=_get_resolution(),
                                         texture_sets=_selected_texture_set_filter(),
                                         padding=_get_export_padding(),
                                         extreme_padding=_get_extreme_padding()))


def _on_export_id3_only(*_args):
    out_dir = _get_output_dir()
    if not out_dir:
        cmds.warning("ID Map Picker: choose an output folder first.")
        return
    _report_export(export_id3_only(out_dir, resolution=_get_resolution(),
                                    texture_sets=_selected_texture_set_filter(),
                                    padding=_get_export_padding(),
                                    extreme_padding=_get_extreme_padding()))


def _on_export_id9_debug(*_args):
    out_dir = _get_output_dir()
    if not out_dir:
        cmds.warning("ID Map Picker: choose an output folder first.")
        return
    _report_export(export_id9_debug_only(out_dir, resolution=_get_resolution(),
                                          texture_sets=_selected_texture_set_filter(),
                                          padding=_get_export_padding(),
                                          extreme_padding=_get_extreme_padding()))


def show_ui():
    if cmds.window(_WIN, exists=True):
        cmds.deleteUI(_WIN)

    cmds.window(_WIN, title="ID Map Picker — by vlad chok", widthHeight=(320, 700), sizeable=True)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=6, columnAlign="center")

    cmds.frameLayout(label="Texture Set", collapsable=False, marginWidth=6, marginHeight=4)
    cmds.rowLayout(numberOfColumns=2, adjustableColumn=1, columnAttach2=("both", "both"))
    cmds.optionMenu("idmp_texSetMenu")
    cmds.menuItem(label="auto from selected")
    cmds.button(label="Refresh", command=_refresh_texture_sets, width=70)
    cmds.setParent("..")
    cmds.setParent("..")

    # --- Stage 1: pick the big group ------------------------------------
    cmds.frameLayout(label="Stage 1: Group ID  (works on selected faces, "
                            "whole meshes, or UV shells)",
                      collapsable=False, marginWidth=6, marginHeight=6)
    cmds.rowColumnLayout(numberOfColumns=3, columnWidth=[(1, 96), (2, 96), (3, 96)], columnSpacing=[(1, 2), (2, 2), (3, 2)])
    for group in GROUPS:
        r, g, b = _norm(GROUP_PALETTE[group])
        cmds.button(label=GROUP_LABEL[group], height=36, backgroundColor=(r, g, b),
                    command=partial(_on_group, group))
    cmds.setParent("..")
    cmds.setParent("..")

    # --- Preview toggle, right next to assignment ------------------------
    cmds.rowLayout(numberOfColumns=2, adjustableColumn=2, columnAlign2=("center", "left"),
                    columnAttach2=("both", "both"), columnWidth2=(48, 220))
    id_icon, _shader_icon = _icon_paths()
    cmds.iconTextButton("idmp_previewToggle", style="iconOnly", image=id_icon,
                         width=42, height=42, command=_on_toggle_preview,
                         annotation="ID color preview is ON — click to see the normal shader")
    cmds.text(label="ID preview  (click ball to compare vs. shader)", align="left")
    cmds.setParent("..")

    # --- Selection helpers, right after the color pass, below the ball ---
    cmds.frameLayout(label="Select by ID", collapsable=False, marginWidth=6, marginHeight=6)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=4)
    cmds.button(label="Select same group", command=_on_select_same_group)
    cmds.button(label="Select same exact ID", command=_on_select_exact)
    cmds.setParent("..")
    cmds.setParent("..")

    # --- Stage 2: refine tone --------------------------------------------
    cmds.frameLayout(label="Stage 2: Tone inside selected group", collapsable=False, marginWidth=6, marginHeight=6)
    cmds.rowColumnLayout(numberOfColumns=3, columnWidth=[(1, 96), (2, 96), (3, 96)], columnSpacing=[(1, 2), (2, 2), (3, 2)])
    tone_shades = {1: (0.35, 0.35, 0.35), 2: (0.6, 0.6, 0.6), 3: (0.85, 0.85, 0.85)}
    for tone in TONES:
        cmds.button(label=TONE_LABEL[tone], height=32, backgroundColor=tone_shades[tone],
                    command=partial(_on_tone, tone))
    cmds.setParent("..")
    cmds.text("idmp_statusText", label="Active group: —   tone: —", align="left")
    cmds.setParent("..")

    cmds.frameLayout(label="Tools", collapsable=False, marginWidth=6, marginHeight=6)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=4)
    cmds.button(label="Pick ID from selected face", command=_on_pick)
    cmds.button(label="Validate", command=_on_validate)
    cmds.button(label="Export Maps...", command=_open_export_panel)
    cmds.setParent("..")
    cmds.setParent("..")

    cmds.frameLayout("idmp_exportFrame", label="Export", collapsable=True, collapse=True,
                      marginWidth=6, marginHeight=6)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=4)
    cmds.rowLayout(numberOfColumns=3, adjustableColumn2=2, columnAttach3=("both", "both", "both"))
    cmds.text(label="Output folder:")
    cmds.textField("idmp_outDir")
    cmds.button(label="...", command=_browse_output_dir, width=30)
    cmds.setParent("..")
    cmds.rowLayout(numberOfColumns=2, adjustableColumn2=2, columnAttach2=("both", "both"))
    cmds.text(label="Resolution:")
    cmds.intField("idmp_resolution", value=DEFAULT_EXPORT_RESOLUTION, minValue=64, maxValue=8192)
    cmds.setParent("..")
    cmds.rowLayout(numberOfColumns=2, adjustableColumn2=2, columnAttach2=("both", "both"))
    cmds.text(label="Padding px:")
    cmds.intField("idmp_padding", value=DEFAULT_EXPORT_PADDING, minValue=0, maxValue=4096)
    cmds.setParent("..")
    cmds.checkBox("idmp_extremePadding", label="Extreme padding / grow until islands meet",
                  value=DEFAULT_EXPORT_EXTREME_PADDING)
    cmds.button(label="Export All", height=32, command=_on_export_all)

    cmds.frameLayout(label="Advanced (debug exports)", collapsable=True, collapse=True,
                      marginWidth=6, marginHeight=4)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=4)
    cmds.button(label="Export final _id.png only", command=_on_export_final_only)
    cmds.button(label="Export _id3.png only", command=_on_export_id3_only)
    cmds.button(label="Export debug _id9.png only", command=_on_export_id9_debug)
    cmds.setParent("..")
    cmds.setParent("..")

    cmds.setParent("..")
    cmds.setParent("..")

    cmds.showWindow(_WIN)
    _refresh_texture_sets()
    _refresh_preview_icon()



# ---------------------------------------------------------------------------
# Integrated UV Shell Picker (embedded v27 good-line picker)
# ---------------------------------------------------------------------------

import sys as _idmp_sys
import types as _idmp_types

_EMBEDDED_UV_SHELL_PICKER_MODULE = "by_vlad_chok_embedded_uv_shell_picker_v27"
_UV_SHELL_PICKER_SOURCE = '# -*- coding: utf-8 -*-\n"""\nUV Shell Picker — by vlad chok\n================================\n\nv24 restored-good-lines rewrite of the viewport UV-shell picker with an X-Ray Lines toggle.\n\nGoal:\n    Start a closed picker mode, click/drag over a mesh in the Maya viewport,\n    collect whole UV shells, then apply one of 9 ID colors to the picked shells.\n\nv27 note:\n    Removed the experimental select-tool pulse. Native Maya red face highlight is\n    not treated as reliable feedback inside this draggerContext; yellow curve\n    outlines are the visual source of truth. A debug checkbox can still mirror\n    picked shells into Maya selection when needed.\n\nImportant design decisions:\n    - Picking stays on the working legacy Maya API 1.0 path:\n        maya.OpenMaya.MGlobal.selectFromScreen\n      Do not switch this back to maya.api.OpenMaya.\n\n    - Picking is two-stage:\n        1. object pick under cursor;\n        2. hilite that owner transform;\n        3. face/component pick at the same screen point.\n\n    - _STATE["shell_faces"] is the source of truth.\n      Maya selection is only a viewport/sync convenience.\n\n    - cmds.hilite() must receive object/transform names only.\n      Never pass face components to hilite. This was the main reason the\n      viewport looked unsynced even while the internal face list was correct.\n\n    - View feedback does not rely only on Maya face-selection highlight.\n      It also draws temporary yellow NURBS-curve line segments over the picked\n      shell borders. The curves are offset slightly toward the active camera\n      to reduce z-fighting with the mesh.\n    - v23 intentionally restores the old curve-only feedback path.\n      No duplicate-face fill overlay is created here: the fill versions made the\n      viewport noisy/black-wired. This version uses the “good yellow line” system\n      from uv_shell_picker_rewrite_clean.py as the visual truth.\n\n\nUsage in Maya:\n    import sys, importlib\n    sys.path.insert(0, r"E:\\\\Opens\\\\limbnheim\\\\Scripts\\\\UV_shell_picker")\n    import uv_shell_picker_rewrite_clean as p\n    importlib.reload(p)\n    p.show_ui()\n"""\n\nfrom __future__ import division\n\nimport math\nimport maya.cmds as cmds\nimport maya.mel as mel\nimport maya.OpenMaya as om1\n\n\n# ---------------------------------------------------------------------------\n# Constants\n# ---------------------------------------------------------------------------\n\nCTX_NAME = "by_vlad_chok_UVShellPickerCtx"\nWIN_NAME = "uvShellPickerWin_by_vlad_chok_v23_good_lines"\n\nFACE_SELECTION_MASK = 34\nEDGE_SELECTION_MASK = 32\nVERTEX_SELECTION_MASK = 31\nUV_SELECTION_MASK = 35\n\nCOLOR_SET_NAME = "id_by_vlad_chok"\nID_VALUES = ["B1", "B2", "B3", "G1", "G2", "G3", "R1", "R2", "R3"]\nID_PALETTE = {\n    "B1": (0, 0, 128), "B2": (0, 0, 255), "B3": (90, 150, 255),\n    "G1": (0, 90, 0), "G2": (0, 255, 0), "G3": (120, 255, 120),\n    "R1": (128, 0, 0), "R2": (255, 0, 0), "R3": (255, 130, 130),\n}\n\nPREVIEW_ROOT_GRP = "by_vlad_chok_uvShellPreviewRootGrp"\nOUTLINE_PREFIX = "by_vlad_chok_uvShellPicked_"\nOUTLINE_COLOR = (1.0, 0.9, 0.0)  # all lines yellow\nOUTLINE_WIDTH = 5.0\n\n_STATE = {\n    "shell_faces": set(),\n    "shell_of_face": {},\n    "shell_instance_counter": 0,\n    "last_shell_key": None,\n    "is_picking": False,\n    "watch_check_pending": False,\n    "visual_sync_pending": False,\n    # v27: Maya native face highlight is unreliable inside draggerContext.\n    # Keep it optional; yellow curve outlines are the visual source of truth.\n    "sync_maya_selection": False,\n    "tool_watch_job": None,\n    "orig_display_map_border": {},\n    "orig_model_panel_nurbs_curves": {},\n    # True = original good readable lines: camera-offset + alwaysDrawOnTop.\n    # False = depth-tested lines: no x-ray, but may z-fight / hide behind mesh.\n    "xray_lines": True,\n}\n\n\n# ---------------------------------------------------------------------------\n# Small utilities\n# ---------------------------------------------------------------------------\n\ndef _norm(rgb255):\n    return (rgb255[0] / 255.0, rgb255[1] / 255.0, rgb255[2] / 255.0)\n\n\ndef _safe_ls(items, **kwargs):\n    try:\n        return cmds.ls(items, **kwargs) or []\n    except Exception:\n        return []\n\n\ndef _as_flat_faces(items):\n    """Any component list -> expanded polygon face components."""\n    if not items:\n        return []\n    try:\n        converted = cmds.polyListComponentConversion(items, toFace=True) or []\n        return cmds.filterExpand(converted, selectionMask=FACE_SELECTION_MASK, expand=True) or []\n    except Exception:\n        return []\n\n\ndef _as_flat_edges(items):\n    if not items:\n        return []\n    try:\n        converted = cmds.polyListComponentConversion(items, toEdge=True) or []\n        return cmds.filterExpand(converted, selectionMask=EDGE_SELECTION_MASK, expand=True) or []\n    except Exception:\n        return []\n\n\ndef _mesh_shape(node):\n    """Transform/shape/component owner -> mesh shape path, if any."""\n    if not node:\n        return None\n    base = str(node).split(".", 1)[0]\n    nodes = cmds.ls(base, long=True) or [base]\n    base = nodes[0]\n    if not cmds.objExists(base):\n        return None\n    try:\n        if cmds.nodeType(base) == "mesh":\n            return base\n        shapes = cmds.listRelatives(base, shapes=True, noIntermediate=True, fullPath=True) or []\n        shapes = [s for s in shapes if cmds.nodeType(s) == "mesh"]\n        return shapes[0] if shapes else None\n    except Exception:\n        return None\n\n\ndef _owner_object_from_component_or_node(item):\n    """Return a transform/object path suitable for cmds.hilite().\n\n    Critical rule: never return \'.f[]\' / \'.e[]\' / \'.vtx[]\' components.\n    """\n    if not item:\n        return None\n\n    base = str(item).split(".", 1)[0]\n    ls = cmds.ls(base, long=True) or []\n    if not ls:\n        return None\n    base = ls[0]\n\n    try:\n        node_type = cmds.nodeType(base)\n    except Exception:\n        return None\n\n    if node_type == "transform":\n        return base\n\n    if node_type == "mesh":\n        parents = cmds.listRelatives(base, parent=True, fullPath=True) or []\n        return parents[0] if parents else base\n\n    parents = cmds.listRelatives(base, parent=True, fullPath=True) or []\n    return parents[0] if parents else base\n\n\ndef _owner_objects_from_items(items):\n    owners = []\n    seen = set()\n    for item in items or []:\n        owner = _owner_object_from_component_or_node(item)\n        if owner and owner not in seen:\n            seen.add(owner)\n            owners.append(owner)\n    return owners\n\n\ndef _owner_objects_from_state():\n    return _owner_objects_from_items(sorted(_STATE["shell_faces"]))\n\n\ndef _hilite_owner_objects(items_or_owners, replace=True):\n    owners = _owner_objects_from_items(items_or_owners)\n    if not owners:\n        return []\n    try:\n        if replace:\n            cmds.hilite(owners, replace=True)\n        else:\n            cmds.hilite(owners)\n    except Exception:\n        pass\n    return owners\n\n\ndef _restore_face_component_mode():\n    try:\n        cmds.selectMode(component=True)\n    except Exception:\n        pass\n    try:\n        cmds.selectType(polymeshFace=True, polymeshEdge=False,\n                        polymeshVertex=False, polymeshUV=False)\n    except Exception:\n        pass\n\n\ndef _force_redraw_now():\n    try:\n        cmds.refresh(currentView=True, force=True)\n    except Exception:\n        try:\n            cmds.refresh(force=True)\n        except Exception:\n            pass\n\n\ndef _request_deferred_visual_sync():\n    if _STATE.get("visual_sync_pending"):\n        return\n    _STATE["visual_sync_pending"] = True\n    try:\n        cmds.evalDeferred(_deferred_visual_sync, lowestPriority=True)\n    except Exception:\n        _STATE["visual_sync_pending"] = False\n\n\ndef _deferred_visual_sync(*_args):\n    _STATE["visual_sync_pending"] = False\n    try:\n        current = cmds.currentCtx()\n    except Exception:\n        current = None\n    if current == CTX_NAME:\n        refresh_visual_feedback()\n\n\n# ---------------------------------------------------------------------------\n# Shell expansion\n# ---------------------------------------------------------------------------\n\ndef _uv_shell_faces_from_faces(faces):\n    """Seed face(s) -> all faces belonging to the same UV shell(s)."""\n    faces = _as_flat_faces(faces)\n    if not faces:\n        return []\n\n    uvs = []\n    try:\n        uvs = cmds.polyListComponentConversion(faces, toUV=True) or []\n        uvs = cmds.filterExpand(uvs, selectionMask=UV_SELECTION_MASK, expand=True) or []\n    except Exception:\n        pass\n    if not uvs:\n        return []\n\n    try:\n        cmds.select(uvs, replace=True)\n        mel.eval("polySelectBorderShell 0;")\n    except Exception as e:\n        cmds.warning("UV Shell Picker: polySelectBorderShell failed (%s)." % e)\n        return []\n\n    shell_uvs = cmds.ls(selection=True, flatten=True) or []\n    shell_faces = _as_flat_faces(shell_uvs)\n    return shell_faces\n\n\n# ---------------------------------------------------------------------------\n# Native viewport display toggles\n# ---------------------------------------------------------------------------\n\ndef _enable_shell_grid_for_owner(owner):\n    shape = _mesh_shape(owner)\n    if not shape:\n        return\n    if shape not in _STATE["orig_display_map_border"]:\n        try:\n            current = cmds.polyOptions(shape, query=True, displayMapBorder=True)\n            was_on = bool(current[0]) if isinstance(current, (list, tuple)) else bool(current)\n        except Exception:\n            was_on = False\n        _STATE["orig_display_map_border"][shape] = was_on\n    try:\n        cmds.polyOptions(shape, displayMapBorder=True)\n    except Exception:\n        pass\n\n\ndef _restore_shell_grid():\n    for shape, was_on in list(_STATE["orig_display_map_border"].items()):\n        try:\n            cmds.polyOptions(shape, displayMapBorder=was_on)\n        except Exception:\n            pass\n    _STATE["orig_display_map_border"] = {}\n\n\ndef _enable_nurbs_curves_in_model_panels():\n    try:\n        panels = cmds.getPanel(type="modelPanel") or []\n    except Exception:\n        panels = []\n    for panel in panels:\n        if panel not in _STATE["orig_model_panel_nurbs_curves"]:\n            try:\n                _STATE["orig_model_panel_nurbs_curves"][panel] = cmds.modelEditor(panel, query=True, nurbsCurves=True)\n            except Exception:\n                _STATE["orig_model_panel_nurbs_curves"][panel] = True\n        try:\n            cmds.modelEditor(panel, edit=True, nurbsCurves=True)\n        except Exception:\n            pass\n\n\ndef _restore_nurbs_curves_in_model_panels():\n    for panel, was_on in list(_STATE["orig_model_panel_nurbs_curves"].items()):\n        try:\n            if cmds.modelPanel(panel, exists=True):\n                cmds.modelEditor(panel, edit=True, nurbsCurves=was_on)\n        except Exception:\n            pass\n    _STATE["orig_model_panel_nurbs_curves"] = {}\n\n\n# ---------------------------------------------------------------------------\n# Temporary curve outline feedback\n# ---------------------------------------------------------------------------\n\ndef _ensure_preview_root():\n    if not cmds.objExists(PREVIEW_ROOT_GRP):\n        try:\n            cmds.group(empty=True, name=PREVIEW_ROOT_GRP)\n            cmds.setAttr(PREVIEW_ROOT_GRP + ".hiddenInOutliner", 0)\n        except Exception:\n            pass\n    return PREVIEW_ROOT_GRP\n\n\ndef clear_shell_preview():\n    existing = cmds.ls(OUTLINE_PREFIX + "*", long=True) or []\n    if existing:\n        try:\n            cmds.delete(existing)\n        except Exception:\n            pass\n    if cmds.objExists(PREVIEW_ROOT_GRP):\n        try:\n            children = cmds.listRelatives(PREVIEW_ROOT_GRP, children=True) or []\n            if not children:\n                cmds.delete(PREVIEW_ROOT_GRP)\n        except Exception:\n            pass\n\n\ndef _active_camera_position():\n    try:\n        panel = cmds.getPanel(withFocus=True)\n        if not panel or cmds.getPanel(typeOf=panel) != "modelPanel":\n            panels = cmds.getPanel(type="modelPanel") or []\n            panel = panels[0] if panels else None\n        if not panel:\n            return None\n        cam = cmds.modelEditor(panel, query=True, camera=True)\n        cam = _owner_object_from_component_or_node(cam) or cam\n        pos = cmds.xform(cam, query=True, worldSpace=True, rotatePivot=True)\n        return (float(pos[0]), float(pos[1]), float(pos[2]))\n    except Exception:\n        return None\n\n\ndef _bbox_diag_for_items(items):\n    owners = _owner_objects_from_items(items)\n    if not owners:\n        return 1.0\n    try:\n        bb = cmds.exactWorldBoundingBox(owners)\n        dx = bb[3] - bb[0]\n        dy = bb[4] - bb[1]\n        dz = bb[5] - bb[2]\n        diag = math.sqrt(dx * dx + dy * dy + dz * dz)\n        return max(diag, 1.0)\n    except Exception:\n        return 1.0\n\n\ndef _offset_toward_camera(point, camera_pos, amount):\n    if not camera_pos or amount <= 0.0:\n        return point\n    vx = camera_pos[0] - point[0]\n    vy = camera_pos[1] - point[1]\n    vz = camera_pos[2] - point[2]\n    length = math.sqrt(vx * vx + vy * vy + vz * vz)\n    if length < 0.000001:\n        return point\n    s = amount / length\n    return (point[0] + vx * s, point[1] + vy * s, point[2] + vz * s)\n\n\ndef _edges_to_world_segments(edges, offset_source_items=None):\n    if _STATE.get("xray_lines", True):\n        camera_pos = _active_camera_position()\n        offset_amount = _bbox_diag_for_items(offset_source_items or edges) * 0.0015\n    else:\n        camera_pos = None\n        offset_amount = 0.0\n    segments = []\n\n    for edge in edges or []:\n        try:\n            verts = cmds.polyListComponentConversion(edge, fromEdge=True, toVertex=True) or []\n            verts = cmds.filterExpand(verts, selectionMask=VERTEX_SELECTION_MASK, expand=True) or []\n        except Exception:\n            verts = []\n        if len(verts) != 2:\n            continue\n        try:\n            p1 = cmds.pointPosition(verts[0], world=True)\n            p2 = cmds.pointPosition(verts[1], world=True)\n            p1 = _offset_toward_camera((p1[0], p1[1], p1[2]), camera_pos, offset_amount)\n            p2 = _offset_toward_camera((p2[0], p2[1], p2[2]), camera_pos, offset_amount)\n        except Exception:\n            continue\n        segments.append((p1, p2))\n    return segments\n\n\ndef _classify_outline_edges():\n    """Return border edges for the whole picked region and seams between picked shells.\n\n    All returned edges are drawn yellow. The seam calculation remains useful because\n    neighboring picked UV shells should not visually merge into one blob.\n    """\n    faces = sorted(_STATE["shell_faces"])\n    if not faces:\n        return []\n\n    face_set = set(faces)\n    shell_of = _STATE["shell_of_face"]\n    all_edges = []\n    try:\n        all_edges = cmds.polyListComponentConversion(faces, fromFace=True, toEdge=True) or []\n        all_edges = cmds.filterExpand(all_edges, selectionMask=EDGE_SELECTION_MASK, expand=True) or []\n    except Exception:\n        all_edges = []\n\n    result = []\n    seen = set()\n    for edge in all_edges:\n        try:\n            touching = cmds.polyListComponentConversion(edge, fromEdge=True, toFace=True) or []\n            touching = cmds.filterExpand(touching, selectionMask=FACE_SELECTION_MASK, expand=True) or []\n        except Exception:\n            touching = []\n        picked_touching = [f for f in touching if f in face_set]\n\n        draw = False\n        if len(picked_touching) <= 1:\n            draw = True\n        elif len(picked_touching) == 2:\n            s0 = shell_of.get(picked_touching[0])\n            s1 = shell_of.get(picked_touching[1])\n            if s0 is not None and s1 is not None and s0 != s1:\n                draw = True\n\n        if draw and edge not in seen:\n            seen.add(edge)\n            result.append(edge)\n\n    return result\n\n\ndef _draw_outline_edges(edges):\n    clear_shell_preview()\n    if not edges:\n        return []\n\n    _enable_nurbs_curves_in_model_panels()\n    root = _ensure_preview_root()\n    segments = _edges_to_world_segments(edges, offset_source_items=sorted(_STATE["shell_faces"]))\n    created = []\n\n    for i, (p1, p2) in enumerate(segments):\n        try:\n            crv = cmds.curve(degree=1, point=[p1, p2], name="%s%04d" % (OUTLINE_PREFIX, i))\n        except Exception:\n            continue\n\n        shapes = cmds.listRelatives(crv, shapes=True, fullPath=True) or []\n        for shape in shapes:\n            try:\n                cmds.setAttr(shape + ".overrideEnabled", 1)\n                cmds.setAttr(shape + ".overrideRGBColors", 1)\n                cmds.setAttr(shape + ".overrideColorRGB", *OUTLINE_COLOR)\n                if cmds.attributeQuery("lineWidth", node=shape, exists=True):\n                    cmds.setAttr(shape + ".lineWidth", OUTLINE_WIDTH)\n                if cmds.attributeQuery("alwaysDrawOnTop", node=shape, exists=True):\n                    cmds.setAttr(shape + ".alwaysDrawOnTop", 1 if _STATE.get("xray_lines", True) else 0)\n            except Exception:\n                pass\n        try:\n            cmds.parent(crv, root)\n        except Exception:\n            pass\n        created.append(crv)\n\n    return created\n\n\n# ---------------------------------------------------------------------------\n# Visual state sync\n# ---------------------------------------------------------------------------\n\ndef _sync_selection_to_state():\n    """Make Maya component selection mirror _STATE[\'shell_faces\'].\n\n    The order matters:\n      hilite owners only -> component face mode -> select face components.\n    """\n    faces = sorted(_STATE["shell_faces"])\n    if not faces:\n        try:\n            cmds.select(clear=True)\n        except Exception:\n            pass\n        return\n\n    owners = _owner_objects_from_items(faces)\n    for owner in owners:\n        _enable_shell_grid_for_owner(owner)\n\n    # Critical fix: only transforms/objects go into hilite, never faces.\n    _hilite_owner_objects(owners, replace=True)\n    _restore_face_component_mode()\n\n    try:\n        cmds.select(faces, replace=True)\n    except Exception:\n        try:\n            cmds.select(clear=True)\n            cmds.select(faces, add=True)\n        except Exception:\n            pass\n\n\ndef refresh_visual_feedback():\n    edges = _classify_outline_edges()\n    _draw_outline_edges(edges)\n\n    # v27: Do NOT force Maya\'s native red component highlight by default.\n    # In Maya 2026, inside draggerContext it often appears one click late\n    # even though _STATE["shell_faces"] is correct. The yellow curve outlines\n    # are stable and should be treated as the real picker feedback.\n    if _STATE.get("sync_maya_selection"):\n        _sync_selection_to_state()\n\n    _force_redraw_now()\n\n\n# ---------------------------------------------------------------------------\n# Picking\n# ---------------------------------------------------------------------------\n\ndef _component_pick_faces(x, y, old_selection):\n    """Pick face under cursor on the already-hilited object.\n\n    Strict face pick first. If Maya returns empty because the cursor is exactly on\n    a vertex/edge, retry with vertex/edge enabled and convert that to one face.\n    """\n    _restore_face_component_mode()\n    try:\n        om1.MGlobal.selectFromScreen(int(x), int(y), om1.MGlobal.kReplaceList)\n    except Exception as e:\n        cmds.warning("UV Shell Picker: face selectFromScreen failed (%s)." % e)\n        try:\n            cmds.select(old_selection, replace=True)\n        except Exception:\n            pass\n        return []\n\n    hit_faces = _as_flat_faces(cmds.ls(selection=True, flatten=True) or [])\n    if hit_faces:\n        return hit_faces[:1]\n\n    try:\n        cmds.selectType(polymeshFace=True, polymeshEdge=True,\n                        polymeshVertex=True, polymeshUV=False)\n        om1.MGlobal.selectFromScreen(int(x), int(y), om1.MGlobal.kReplaceList)\n    except Exception as e:\n        cmds.warning("UV Shell Picker: relaxed selectFromScreen failed (%s)." % e)\n        try:\n            cmds.select(old_selection, replace=True)\n        except Exception:\n            pass\n        _restore_face_component_mode()\n        return []\n\n    relaxed = _as_flat_faces(cmds.ls(selection=True, flatten=True) or [])\n    _restore_face_component_mode()\n    return relaxed[:1]\n\n\ndef _pick_owner_under_cursor(x, y, old_selection):\n    try:\n        cmds.selectMode(object=True)\n        om1.MGlobal.selectFromScreen(int(x), int(y), om1.MGlobal.kReplaceList)\n    except Exception as e:\n        cmds.warning("UV Shell Picker: object selectFromScreen failed (%s)." % e)\n        try:\n            cmds.select(old_selection, replace=True)\n        except Exception:\n            pass\n        return []\n\n    hit = cmds.ls(selection=True, long=True) or []\n    owners = _owner_objects_from_items(hit)\n    return owners\n\n\ndef pick_shell_at_screen_pos(x, y, mode="add"):\n    """Pick one shell sample from viewport screen coordinates.\n\n    mode: \'replace\' | \'add\' | \'remove\'\n    """\n    _STATE["is_picking"] = True\n    old_selection = cmds.ls(selection=True, flatten=True) or []\n\n    try:\n        owners = _pick_owner_under_cursor(x, y, old_selection)\n        if not owners:\n            refresh_visual_feedback()\n            return list(_STATE["shell_faces"])\n\n        # Use only the top owner Maya picked; this keeps ambiguous layered geometry sane.\n        owner = owners[0]\n        _enable_shell_grid_for_owner(owner)\n        _hilite_owner_objects([owner], replace=True)\n        _restore_face_component_mode()\n        _force_redraw_now()  # component selectFromScreen needs hilite to be live now\n\n        hit_faces = _component_pick_faces(x, y, old_selection)\n        if not hit_faces:\n            refresh_visual_feedback()\n            return list(_STATE["shell_faces"])\n\n        shell_faces = _uv_shell_faces_from_faces(hit_faces)\n        if not shell_faces:\n            refresh_visual_feedback()\n            return list(_STATE["shell_faces"])\n\n        shell_key = tuple(sorted(shell_faces))\n        shell_set = set(shell_faces)\n        if mode == "add" and shell_key == _STATE.get("last_shell_key"):\n            refresh_visual_feedback()\n            return list(_STATE["shell_faces"])\n        _STATE["last_shell_key"] = shell_key\n\n        if mode == "remove":\n            _STATE["shell_faces"].difference_update(shell_set)\n            for f in shell_set:\n                _STATE["shell_of_face"].pop(f, None)\n        else:\n            if mode == "replace":\n                _STATE["shell_faces"] = set()\n                _STATE["shell_of_face"] = {}\n            # no-op if the exact shell is already picked, but still refresh visuals.\n            if not shell_set.issubset(_STATE["shell_faces"]):\n                _STATE["shell_instance_counter"] += 1\n                instance_id = _STATE["shell_instance_counter"]\n                _STATE["shell_faces"].update(shell_set)\n                for f in shell_set:\n                    _STATE["shell_of_face"][f] = instance_id\n\n        refresh_visual_feedback()\n        _request_deferred_visual_sync()\n        return list(_STATE["shell_faces"])\n\n    finally:\n        def _unlock(*_args):\n            _STATE["is_picking"] = False\n        try:\n            cmds.evalDeferred(_unlock, lowestPriority=True)\n        except Exception:\n            _STATE["is_picking"] = False\n\n\n# ---------------------------------------------------------------------------\n# Modifier / context callbacks\n# ---------------------------------------------------------------------------\n\ndef _modifier():\n    try:\n        mods = cmds.getModifiers()\n    except Exception:\n        return "none"\n    if mods & 4:\n        return "ctrl"\n    if mods & 1:\n        return "shift"\n    return "none"\n\n\ndef _mode_for_press():\n    mod = _modifier()\n    if mod == "ctrl":\n        return "remove"\n    if mod == "shift":\n        return "add"\n    return "replace"\n\n\ndef _mode_for_drag():\n    mod = _modifier()\n    if mod == "ctrl":\n        return "remove"\n    return "add"\n\n\ndef _press_command_string():\n    return "import %s; %s._on_press()" % (__name__, __name__)\n\n\ndef _drag_command_string():\n    return "import %s; %s._on_drag()" % (__name__, __name__)\n\n\ndef _tool_watch_command_string():\n    return "import %s; %s._on_tool_changed()" % (__name__, __name__)\n\n\ndef _on_press():\n    p = cmds.draggerContext(CTX_NAME, query=True, anchorPoint=True)\n    pick_shell_at_screen_pos(p[0], p[1], mode=_mode_for_press())\n\n\ndef _on_drag():\n    p = cmds.draggerContext(CTX_NAME, query=True, dragPoint=True)\n    pick_shell_at_screen_pos(p[0], p[1], mode=_mode_for_drag())\n\n\n# ---------------------------------------------------------------------------\n# ToolChanged watcher / cleanup\n# ---------------------------------------------------------------------------\n\ndef _on_tool_changed():\n    if _STATE.get("watch_check_pending"):\n        return\n    _STATE["watch_check_pending"] = True\n    try:\n        cmds.evalDeferred(_check_tool_changed_deferred, lowestPriority=True)\n    except Exception:\n        _STATE["watch_check_pending"] = False\n\n\ndef _check_tool_changed_deferred(*_args):\n    _STATE["watch_check_pending"] = False\n    if _STATE.get("is_picking"):\n        # Internal Maya context churn during a click. Do not clean up.\n        _request_deferred_visual_sync()\n        return\n    try:\n        current = cmds.currentCtx()\n    except Exception:\n        current = None\n    if current != CTX_NAME:\n        _cleanup_picker_visuals()\n    else:\n        _request_deferred_visual_sync()\n\n\ndef _kill_tool_watch():\n    job_id = _STATE.get("tool_watch_job")\n    if job_id is not None:\n        try:\n            cmds.scriptJob(kill=job_id, force=True)\n        except Exception:\n            pass\n        _STATE["tool_watch_job"] = None\n\n\ndef _start_tool_watch():\n    _kill_tool_watch()\n    try:\n        _STATE["tool_watch_job"] = cmds.scriptJob(event=["ToolChanged", _tool_watch_command_string()])\n    except Exception as e:\n        cmds.warning("UV Shell Picker: could not start ToolChanged watcher (%s)." % e)\n\n\ndef _cleanup_picker_visuals():\n    _restore_shell_grid()\n    _restore_nurbs_curves_in_model_panels()\n    clear_shell_preview()\n    _kill_tool_watch()\n\n\n# ---------------------------------------------------------------------------\n# Public tool control\n# ---------------------------------------------------------------------------\n\ndef start_picker(*_args):\n    clear_shell_preview()\n    _enable_nurbs_curves_in_model_panels()\n\n    _STATE["last_shell_key"] = None\n    _STATE["shell_instance_counter"] = 0\n    _STATE["is_picking"] = False\n    _STATE["watch_check_pending"] = False\n    _STATE["visual_sync_pending"] = False\n    # keep sync_maya_selection as the current UI/debug choice; default is False\n\n    current_faces = _as_flat_faces(cmds.ls(selection=True, flatten=True) or [])\n    _STATE["shell_faces"] = set(current_faces)\n    _STATE["shell_of_face"] = {}\n\n    if current_faces:\n        _STATE["shell_instance_counter"] += 1\n        instance_id = _STATE["shell_instance_counter"]\n        for f in current_faces:\n            _STATE["shell_of_face"][f] = instance_id\n        for owner in _owner_objects_from_items(current_faces):\n            _enable_shell_grid_for_owner(owner)\n\n    _restore_face_component_mode()\n\n    if cmds.draggerContext(CTX_NAME, exists=True):\n        try:\n            cmds.deleteUI(CTX_NAME)\n        except Exception:\n            pass\n\n    cmds.draggerContext(\n        CTX_NAME,\n        pressCommand=_press_command_string(),\n        dragCommand=_drag_command_string(),\n        cursor="crossHair",\n        space="screen",\n        undoMode="step",\n    )\n    cmds.setToolTo(CTX_NAME)\n    _start_tool_watch()\n\n    refresh_visual_feedback()\n\n    if hasattr(cmds, "inViewMessage"):\n        cmds.inViewMessage(\n            amg="<hl>UV Shell Picker</hl> — by vlad chok: click=pick, drag=add, Shift=add one, Ctrl=remove, Q/Exit=leave",\n            pos="topCenter", fade=True)\n\n\ndef stop_picker(*_args):\n    try:\n        cmds.setToolTo("selectSuperContext")\n    except Exception:\n        pass\n    _cleanup_picker_visuals()\n\n\n# ---------------------------------------------------------------------------\n# ID color application\n# ---------------------------------------------------------------------------\n\ndef _write_id_to_faces(faces, id_name):\n    if id_name not in ID_PALETTE:\n        cmds.warning("UV Shell Picker: unknown id \'%s\'." % id_name)\n        return False\n    faces = _as_flat_faces(faces)\n    if not faces:\n        cmds.warning("UV Shell Picker: nothing to color.")\n        return False\n\n    r, g, b = _norm(ID_PALETTE[id_name])\n    by_mesh = {}\n    for comp in faces:\n        try:\n            mesh, idx_part = comp.rsplit(".f[", 1)\n            by_mesh.setdefault(mesh, []).append(int(idx_part.rstrip("]")))\n        except Exception:\n            pass\n\n    for mesh, indices in by_mesh.items():\n        shape = _mesh_shape(mesh)\n        if not shape:\n            continue\n        try:\n            existing = cmds.polyColorSet(shape, query=True, allColorSets=True) or []\n            if COLOR_SET_NAME not in existing:\n                cmds.polyColorSet(shape, create=True, colorSet=COLOR_SET_NAME, representation="RGBA")\n            cmds.polyColorSet(shape, currentColorSet=True, colorSet=COLOR_SET_NAME)\n            comps = ["%s.f[%d]" % (mesh, i) for i in sorted(set(indices))]\n            cmds.polyColorPerVertex(comps, r=r, g=g, b=b, a=1.0)\n            cmds.polyOptions(shape, colorMaterialChannel="none", colorShadedDisplay=True)\n            cmds.setAttr(shape + ".displayColors", 1)\n        except Exception as e:\n            cmds.warning("UV Shell Picker: failed to write ID on %s (%s)." % (mesh, e))\n\n    refresh_visual_feedback()\n    return True\n\n\ndef apply_id_to_picked_shells(id_name):\n    faces = sorted(_STATE["shell_faces"])\n    if not faces:\n        cmds.warning("UV Shell Picker: no picked shells yet — pick one first.")\n        return False\n    return _write_id_to_faces(faces, id_name)\n\n\ndef apply_id_to_selection(id_name):\n    return _write_id_to_faces(cmds.ls(selection=True, flatten=True) or [], id_name)\n\n\n# ---------------------------------------------------------------------------\n# Line display mode\n# ---------------------------------------------------------------------------\n\ndef set_xray_lines(enabled=True, *_args):\n    """Toggle outline display mode.\n\n    True: original readable good-lines mode: camera-offset + alwaysDrawOnTop.\n    False: depth-tested mode: no draw-through, but less readable and more z-fighting.\n    """\n    _STATE["xray_lines"] = bool(enabled)\n    refresh_visual_feedback()\n    _request_deferred_visual_sync()\n\n\n# ---------------------------------------------------------------------------\n# Debug\n# ---------------------------------------------------------------------------\n\ndef debug_picker_state(*_args):\n    faces = sorted(_STATE["shell_faces"])\n    owners = _owner_objects_from_items(faces)\n    curves = cmds.ls(OUTLINE_PREFIX + "*", long=True) or []\n    selection = cmds.ls(selection=True, flatten=True) or []\n    try:\n        hilited = cmds.hilite(query=True) or []\n    except Exception:\n        hilited = []\n    try:\n        current = cmds.currentCtx()\n    except Exception:\n        current = None\n\n    msg = (\n        "UV Shell Picker Debug | ctx={ctx} | picked_faces={pf} | owners={owners} | "\n        "outline_curves={oc} | selection_items={si} | hilited={hi} | xray_lines={xray}"\n    ).format(\n        ctx=current,\n        pf=len(faces),\n        owners=owners,\n        oc=len(curves),\n        si=len(selection),\n        hi=hilited,\n        xray=_STATE.get("xray_lines", True),\n    )\n    print(msg)\n    return msg\n\n\ndef set_sync_maya_selection(enabled):\n    """Optional debug/legacy mode: mirror picked shells to Maya red face selection.\n\n    Default is OFF because Maya 2026 often displays this native highlight one\n    click late while a draggerContext is active. Apply ID does not need it; it\n    uses _STATE["shell_faces"] directly.\n    """\n    _STATE["sync_maya_selection"] = bool(enabled)\n    if enabled:\n        _sync_selection_to_state()\n    _force_redraw_now()\n\n\n# ---------------------------------------------------------------------------\n# UI\n# ---------------------------------------------------------------------------\n\ndef _on_ui_close(*_args):\n    stop_picker()\n\n\ndef show_ui():\n    if cmds.window(WIN_NAME, exists=True):\n        try:\n            cmds.deleteUI(WIN_NAME)\n        except Exception:\n            pass\n\n    cmds.window(WIN_NAME, title="UV Shell Picker — by vlad chok v27", widthHeight=(320, 365),\n                sizeable=True, closeCommand=_on_ui_close)\n    cmds.columnLayout(adjustableColumn=True, rowSpacing=6, columnAlign="center")\n\n    cmds.frameLayout(label="Picker Mode", collapsable=False, marginWidth=6, marginHeight=6)\n    cmds.columnLayout(adjustableColumn=True, rowSpacing=4)\n    cmds.button(label="Start UV Shell Picker Mode", height=32, command=start_picker)\n    cmds.text(label="Click = pick shell   Drag = add more   Shift = add one", align="left")\n    cmds.text(label="Ctrl = remove   Q / Exit = leave", align="left")\n    cmds.text(label="Yellow lines = picked shell borders (visual source of truth)", align="left")\n    cmds.checkBox(label="X-Ray lines / draw through model", value=_STATE.get("xray_lines", True),\n                  changeCommand=set_xray_lines)\n    cmds.checkBox(label="Debug: also sync Maya red face selection",\n                  value=_STATE.get("sync_maya_selection", False),\n                  changeCommand=set_sync_maya_selection)\n    cmds.button(label="Exit picker mode", command=stop_picker)\n    cmds.button(label="Debug picker state", command=debug_picker_state)\n    cmds.setParent("..")\n    cmds.setParent("..")\n\n    cmds.frameLayout(label="Apply ID to picked shells", collapsable=False, marginWidth=6, marginHeight=6)\n    cmds.rowColumnLayout(numberOfColumns=3,\n                         columnWidth=[(1, 96), (2, 96), (3, 96)],\n                         columnSpacing=[(1, 2), (2, 2), (3, 2)])\n    for id_name in ID_VALUES:\n        r, g, b = _norm(ID_PALETTE[id_name])\n        cmds.button(label=id_name, backgroundColor=(r, g, b),\n                    command=lambda *_a, n=id_name: apply_id_to_picked_shells(n))\n    cmds.setParent("..")\n    cmds.setParent("..")\n\n    cmds.setParent("..")\n    cmds.showWindow(WIN_NAME)\n\n\nif __name__ == "__main__":\n    show_ui()\n'


def _uvsp():
    """Return the embedded UV Shell Picker module.

    It is executed into its own ModuleType namespace so its globals (_STATE,
    CTX_NAME, callbacks, etc.) cannot collide with ID Map Picker globals.
    Its draggerContext callbacks import this top-level synthetic module name,
    so they still work even though there is no separate .py file on disk.
    """
    mod = _idmp_sys.modules.get(_EMBEDDED_UV_SHELL_PICKER_MODULE)
    if mod is not None:
        return mod
    mod = _idmp_types.ModuleType(_EMBEDDED_UV_SHELL_PICKER_MODULE)
    mod.__dict__["__name__"] = _EMBEDDED_UV_SHELL_PICKER_MODULE
    mod.__dict__["__file__"] = (__file__ if "__file__" in globals() else "<maya>") + "::embedded_uv_shell_picker"
    _idmp_sys.modules[_EMBEDDED_UV_SHELL_PICKER_MODULE] = mod
    exec(_UV_SHELL_PICKER_SOURCE, mod.__dict__)
    return mod


def start_uv_shell_picker(*_args):
    _uvsp().start_picker()


def stop_uv_shell_picker(*_args):
    _uvsp().stop_picker()


def debug_uv_shell_picker(*_args):
    return _uvsp().debug_picker_state()


def set_uv_shell_xray_lines(enabled=True, *_args):
    _uvsp().set_xray_lines(bool(enabled))


def set_uv_shell_sync_maya_selection(enabled=False, *_args):
    _uvsp().set_sync_maya_selection(bool(enabled))


def _picked_shell_faces():
    try:
        return sorted(_uvsp()._STATE.get("shell_faces", set()))
    except Exception:
        return []


def clear_uv_shell_picks(*_args):
    picker = _uvsp()
    picker._STATE["shell_faces"] = set()
    picker._STATE["shell_of_face"] = {}
    picker._STATE["last_shell_key"] = None
    try:
        picker.refresh_visual_feedback()
    except Exception:
        pass
    _refresh_uv_shell_status()


def _refresh_uv_shell_status():
    if not cmds.text("idmp_uvShellStatus", exists=True):
        return
    count = len(_picked_shell_faces())
    cmds.text("idmp_uvShellStatus", edit=True,
              label="Picked shell faces: %d   (ID buttons use these first)" % count)


def _face_components_to_mesh_index_map(face_components):
    """Face components -> {mesh_transform_fullpath: [face_index, ...]}."""
    if not face_components:
        return {}
    try:
        converted = cmds.polyListComponentConversion(face_components, toFace=True) or []
    except Exception:
        converted = []
    face_comps = cmds.filterExpand(converted, selectionMask=34, expand=True) or []

    result = {}
    for comp in face_comps:
        if ".f[" not in comp:
            continue
        obj_name, idx_part = comp.rsplit(".f[", 1)
        idx_part = idx_part.rstrip("]")
        if ":" in idx_part:
            lo, hi = idx_part.split(":")
            indices = range(int(lo), int(hi) + 1)
        else:
            indices = (int(idx_part),)
        shape = _mesh_shape(obj_name)
        transform = _mesh_transform(shape) if shape else obj_name
        result.setdefault(transform, []).extend(indices)
    return result


def _assign_id_to_face_components(face_components, id_name):
    if id_name not in ID_PALETTE:
        cmds.warning("ID Map Picker: unknown id '%s'." % id_name)
        return False
    faces_by_mesh = _face_components_to_mesh_index_map(face_components)
    if not faces_by_mesh:
        cmds.warning("ID Map Picker: no picked shell faces to assign.")
        return False
    ok = False
    for mesh, indices in faces_by_mesh.items():
        if _write_id_to_faces(mesh, indices, id_name):
            ok = True
    if ok:
        # Keep the shell picker lines up to date; ID preview is handled by _write_id_to_faces().
        try:
            _uvsp().refresh_visual_feedback()
        except Exception:
            pass
        _refresh_uv_shell_status()
    return ok


# Keep originals so the integrated tool falls back to normal selection when
# there are no picked shell faces in the embedded picker state.
_assign_id_to_selected_faces_base = assign_id_to_selected_faces
_assign_tone_to_selected_faces_base = assign_tone_to_selected_faces
_pick_id_from_selected_face_base = pick_id_from_selected_face


def assign_id_to_selected_faces(id_name):
    """Integrated exact assignment.

    If the UV Shell Picker has picked shells, those are the target. Otherwise
    behave exactly like the original ID Map Picker and read Maya selection.
    """
    picked = _picked_shell_faces()
    if picked:
        return _assign_id_to_face_components(picked, id_name)
    return _assign_id_to_selected_faces_base(id_name)


def assign_tone_to_selected_faces(tone, active_group=None):
    """Integrated tone assignment.

    If shell-picker faces exist, preserve/read group from those explicit faces.
    Otherwise use the original selection-based tone function.
    """
    picked = _picked_shell_faces()
    if not picked:
        return _assign_tone_to_selected_faces_base(tone, active_group=active_group)

    if tone not in TONES:
        cmds.warning("ID Map Picker: unknown tone '%s'." % tone)
        return False

    faces_by_mesh = _face_components_to_mesh_index_map(picked)
    if not faces_by_mesh:
        cmds.warning("ID Map Picker: no picked shell faces to assign tone.")
        return False

    by_target = {}
    skipped = 0
    for mesh, indices in faces_by_mesh.items():
        for face_index in indices:
            color = _average_face_color(mesh, face_index)
            id_name, _dist = _color_to_id(color)
            group = GROUP_OF[id_name] if id_name else active_group
            if not group:
                skipped += 1
                continue
            target_id = "%s%d" % (group, tone)
            by_target.setdefault(target_id, {}).setdefault(mesh, []).append(face_index)

    if skipped:
        cmds.warning("ID Map Picker: %d picked shell face(s) skipped — no existing group and no active group selected." % skipped)
    if not by_target:
        return False

    ok = False
    for target_id, mesh_map in by_target.items():
        for mesh, indices in mesh_map.items():
            if _write_id_to_faces(mesh, indices, target_id):
                ok = True

    if ok:
        try:
            _uvsp().refresh_visual_feedback()
        except Exception:
            pass
        _refresh_uv_shell_status()
    return ok


def pick_id_from_selected_face():
    """Read ID from the first picked shell face, falling back to Maya selection."""
    picked = _picked_shell_faces()
    if not picked:
        return _pick_id_from_selected_face_base()
    faces_by_mesh = _face_components_to_mesh_index_map([picked[0]])
    if not faces_by_mesh:
        return _pick_id_from_selected_face_base()
    mesh, indices = next(iter(faces_by_mesh.items()))
    if not indices:
        return _pick_id_from_selected_face_base()
    color = _average_face_color(mesh, indices[0])
    id_name, dist = _color_to_id(color)
    if id_name is None:
        if color is None or color[3] < UNASSIGNED_ALPHA_THRESHOLD:
            cmds.warning("ID Map Picker: picked shell face has no ID assigned yet.")
        else:
            cmds.warning("ID Map Picker: picked shell face color doesn't cleanly match a known ID (dist %.3f)." % (dist or 0.0))
    return id_name


# ---------------------------------------------------------------------------
# Integrated UI override
# ---------------------------------------------------------------------------

def show_ui():
    if cmds.window(_WIN, exists=True):
        cmds.deleteUI(_WIN)

    cmds.window(_WIN, title="ID Map Picker + UV Shell Picker — by vlad chok", widthHeight=(340, 820), sizeable=True)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=6, columnAlign="center")

    cmds.frameLayout(label="Texture Set", collapsable=False, marginWidth=6, marginHeight=4)
    cmds.rowLayout(numberOfColumns=2, adjustableColumn=1, columnAttach2=("both", "both"))
    cmds.optionMenu("idmp_texSetMenu")
    cmds.menuItem(label="auto from selected")
    cmds.button(label="Refresh", command=_refresh_texture_sets, width=70)
    cmds.setParent("..")
    cmds.setParent("..")

    cmds.frameLayout(label="UV Shell Picker Mode", collapsable=False, marginWidth=6, marginHeight=6)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=4)
    cmds.button(label="Start UV Shell Picker Mode", height=32, command=start_uv_shell_picker)
    cmds.text(label="Click = pick shell   Drag = add more   Shift = add one", align="left")
    cmds.text(label="Ctrl = remove   Q / Exit = leave", align="left")
    cmds.text(label="Yellow lines = picked shell borders; ID buttons use picked shells first", align="left")
    cmds.checkBox(label="X-Ray lines / draw through model", value=True,
                  changeCommand=set_uv_shell_xray_lines)
    cmds.checkBox(label="Debug: also sync Maya red face selection", value=False,
                  changeCommand=set_uv_shell_sync_maya_selection)
    cmds.rowLayout(numberOfColumns=3, adjustableColumn=1, columnAttach3=("both", "both", "both"))
    cmds.button(label="Exit picker", command=stop_uv_shell_picker)
    cmds.button(label="Clear picked", command=clear_uv_shell_picks)
    cmds.button(label="Debug", command=debug_uv_shell_picker)
    cmds.setParent("..")
    cmds.text("idmp_uvShellStatus", label="Picked shell faces: 0   (ID buttons use these first)", align="left")
    cmds.setParent("..")
    cmds.setParent("..")

    # --- Stage 1: pick the big group ------------------------------------
    cmds.frameLayout(label="Stage 1: Group ID  (selected faces / whole meshes / picked UV shells)",
                      collapsable=False, marginWidth=6, marginHeight=6)
    cmds.rowColumnLayout(numberOfColumns=3, columnWidth=[(1, 100), (2, 100), (3, 100)], columnSpacing=[(1, 2), (2, 2), (3, 2)])
    for group in GROUPS:
        r, g, b = _norm(GROUP_PALETTE[group])
        cmds.button(label=GROUP_LABEL[group], height=36, backgroundColor=(r, g, b),
                    command=partial(_on_group, group))
    cmds.setParent("..")
    cmds.setParent("..")

    cmds.rowLayout(numberOfColumns=2, adjustableColumn=2, columnAlign2=("center", "left"),
                    columnAttach2=("both", "both"), columnWidth2=(48, 240))
    id_icon, _shader_icon = _icon_paths()
    cmds.iconTextButton("idmp_previewToggle", style="iconOnly", image=id_icon,
                         width=42, height=42, command=_on_toggle_preview,
                         annotation="ID color preview is ON — click to see the normal shader")
    cmds.text(label="ID preview  (click ball to compare vs. shader)", align="left")
    cmds.setParent("..")

    cmds.frameLayout(label="Select by ID", collapsable=False, marginWidth=6, marginHeight=6)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=4)
    cmds.button(label="Select same group", command=_on_select_same_group)
    cmds.button(label="Select same exact ID", command=_on_select_exact)
    cmds.setParent("..")
    cmds.setParent("..")

    cmds.frameLayout(label="Stage 2: Tone inside selected group", collapsable=False, marginWidth=6, marginHeight=6)
    cmds.rowColumnLayout(numberOfColumns=3, columnWidth=[(1, 100), (2, 100), (3, 100)], columnSpacing=[(1, 2), (2, 2), (3, 2)])
    tone_shades = {1: (0.35, 0.35, 0.35), 2: (0.6, 0.6, 0.6), 3: (0.85, 0.85, 0.85)}
    for tone in TONES:
        cmds.button(label=TONE_LABEL[tone], height=32, backgroundColor=tone_shades[tone],
                    command=partial(_on_tone, tone))
    cmds.setParent("..")
    cmds.text("idmp_statusText", label="Active group: —   tone: —", align="left")
    cmds.setParent("..")

    cmds.frameLayout(label="Tools", collapsable=False, marginWidth=6, marginHeight=6)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=4)
    cmds.button(label="Pick ID from selected / picked face", command=_on_pick)
    cmds.button(label="Validate", command=_on_validate)
    cmds.button(label="Export Maps...", command=_open_export_panel)
    cmds.setParent("..")
    cmds.setParent("..")

    cmds.frameLayout("idmp_exportFrame", label="Export", collapsable=True, collapse=True,
                      marginWidth=6, marginHeight=6)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=4)
    cmds.rowLayout(numberOfColumns=3, adjustableColumn2=2, columnAttach3=("both", "both", "both"))
    cmds.text(label="Output folder:")
    cmds.textField("idmp_outDir")
    cmds.button(label="...", command=_browse_output_dir, width=30)
    cmds.setParent("..")
    cmds.rowLayout(numberOfColumns=2, adjustableColumn2=2, columnAttach2=("both", "both"))
    cmds.text(label="Resolution:")
    cmds.intField("idmp_resolution", value=DEFAULT_EXPORT_RESOLUTION, minValue=64, maxValue=8192)
    cmds.setParent("..")
    cmds.rowLayout(numberOfColumns=2, adjustableColumn2=2, columnAttach2=("both", "both"))
    cmds.text(label="Padding px:")
    cmds.intField("idmp_padding", value=DEFAULT_EXPORT_PADDING, minValue=0, maxValue=4096)
    cmds.setParent("..")
    cmds.checkBox("idmp_extremePadding", label="Extreme padding / grow until islands meet",
                  value=DEFAULT_EXPORT_EXTREME_PADDING)
    cmds.button(label="Export All", height=32, command=_on_export_all)

    cmds.frameLayout(label="Advanced (debug exports)", collapsable=True, collapse=True,
                      marginWidth=6, marginHeight=4)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=4)
    cmds.button(label="Export final _id.png only", command=_on_export_final_only)
    cmds.button(label="Export _id3.png only", command=_on_export_id3_only)
    cmds.button(label="Export debug _id9.png only", command=_on_export_id9_debug)
    cmds.setParent("..")
    cmds.setParent("..")

    cmds.setParent("..")
    cmds.setParent("..")

    cmds.showWindow(_WIN)
    _refresh_texture_sets()
    _refresh_preview_icon()
    _refresh_uv_shell_status()


if __name__ == "__main__":
    show_ui()