# -*- coding: utf-8 -*-
"""
UV Shell Picker — by vlad chok
================================

Clean rewrite of the viewport UV-shell picker.

Goal:
    Start a closed picker mode, click/drag over a mesh in the Maya viewport,
    collect whole UV shells, then apply one of 9 ID colors to the picked shells.

Important design decisions:
    - Picking stays on the working legacy Maya API 1.0 path:
        maya.OpenMaya.MGlobal.selectFromScreen
      Do not switch this back to maya.api.OpenMaya.

    - Picking is two-stage:
        1. object pick under cursor;
        2. hilite that owner transform;
        3. face/component pick at the same screen point.

    - _STATE["shell_faces"] is the source of truth.
      Maya selection is only a viewport/sync convenience.

    - cmds.hilite() must receive object/transform names only.
      Never pass face components to hilite. This was the main reason the
      viewport looked unsynced even while the internal face list was correct.

    - View feedback does not rely on Maya face-selection highlight.
      v2.1 draws a temporary yellow filled duplicate of picked faces, plus
      depth-tested yellow border curves. v2.1 fixes preview lifetime: fill and
      outlines are cleared independently, so drawing outlines no longer deletes
      the just-created fill overlay. The curves are ordinary viewport geometry,
      not x-ray UI overlay, so back-side lines should be hidden by the mesh. This is intentionally a separate overlay layer: it
      remains visible even when Maya refuses to draw selected face highlight.

Usage in Maya:
    import sys, importlib
    sys.path.insert(0, r"E:\\Opens\\limbnheim\\Scripts\\UV_shell_picker")
    import uv_shell_picker_v21_stable_overlay as p
    importlib.reload(p)
    p.show_ui()
"""

from __future__ import division

import math
import maya.cmds as cmds
import maya.mel as mel
import maya.OpenMaya as om1


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

CTX_NAME = "by_vlad_chok_UVShellPickerCtx"
WIN_NAME = "uvShellPickerWin_by_vlad_chok_v21_stable_overlay"

FACE_SELECTION_MASK = 34
EDGE_SELECTION_MASK = 32
VERTEX_SELECTION_MASK = 31
UV_SELECTION_MASK = 35

COLOR_SET_NAME = "id_by_vlad_chok"
ID_VALUES = ["B1", "B2", "B3", "G1", "G2", "G3", "R1", "R2", "R3"]
ID_PALETTE = {
    "B1": (0, 0, 128), "B2": (0, 0, 255), "B3": (90, 150, 255),
    "G1": (0, 90, 0), "G2": (0, 255, 0), "G3": (120, 255, 120),
    "R1": (128, 0, 0), "R2": (255, 0, 0), "R3": (255, 130, 130),
}

PREVIEW_ROOT_GRP = "by_vlad_chok_uvShellPreviewRootGrp"
OUTLINE_PREFIX = "by_vlad_chok_uvShellPicked_"
OUTLINE_COLOR = (1.0, 0.9, 0.0)  # all lines yellow
OUTLINE_WIDTH = 4.0

# v1.9: independent visible fill layer. Maya component-selection highlight is
# unreliable in this custom context, but ordinary scene geometry is always visible.
# The overlay is a temporary duplicate of the picked faces, slightly pushed along
# normals and drawn yellow. It is never used as source data and is deleted on exit.
OVERLAY_PREFIX = "by_vlad_chok_uvShellFill_"
OVERLAY_MATERIAL = "by_vlad_chok_uvShellFill_MAT"
OVERLAY_SG = "by_vlad_chok_uvShellFill_SG"
OVERLAY_COLOR = (1.0, 0.9, 0.0)
OVERLAY_OFFSET_SCALE = 0.0010

_STATE = {
    "shell_faces": set(),
    "shell_of_face": {},
    "shell_instance_counter": 0,
    "last_shell_key": None,
    "is_picking": False,
    "watch_check_pending": False,
    "visual_sync_pending": False,
    "tool_watch_job": None,
    "orig_display_map_border": {},
    "orig_model_panel_nurbs_curves": {},
}


# ---------------------------------------------------------------------------
# Small utilities
# ---------------------------------------------------------------------------

def _norm(rgb255):
    return (rgb255[0] / 255.0, rgb255[1] / 255.0, rgb255[2] / 255.0)


def _safe_ls(items, **kwargs):
    try:
        return cmds.ls(items, **kwargs) or []
    except Exception:
        return []


def _as_flat_faces(items):
    """Any component list -> expanded polygon face components."""
    if not items:
        return []
    try:
        converted = cmds.polyListComponentConversion(items, toFace=True) or []
        return cmds.filterExpand(converted, selectionMask=FACE_SELECTION_MASK, expand=True) or []
    except Exception:
        return []


def _as_flat_edges(items):
    if not items:
        return []
    try:
        converted = cmds.polyListComponentConversion(items, toEdge=True) or []
        return cmds.filterExpand(converted, selectionMask=EDGE_SELECTION_MASK, expand=True) or []
    except Exception:
        return []


def _mesh_shape(node):
    """Transform/shape/component owner -> mesh shape path, if any."""
    if not node:
        return None
    base = str(node).split(".", 1)[0]
    nodes = cmds.ls(base, long=True) or [base]
    base = nodes[0]
    if not cmds.objExists(base):
        return None
    try:
        if cmds.nodeType(base) == "mesh":
            return base
        shapes = cmds.listRelatives(base, shapes=True, noIntermediate=True, fullPath=True) or []
        shapes = [s for s in shapes if cmds.nodeType(s) == "mesh"]
        return shapes[0] if shapes else None
    except Exception:
        return None


def _owner_object_from_component_or_node(item):
    """Return a transform/object path suitable for cmds.hilite().

    Critical rule: never return '.f[]' / '.e[]' / '.vtx[]' components.
    """
    if not item:
        return None

    base = str(item).split(".", 1)[0]
    ls = cmds.ls(base, long=True) or []
    if not ls:
        return None
    base = ls[0]

    try:
        node_type = cmds.nodeType(base)
    except Exception:
        return None

    if node_type == "transform":
        return base

    if node_type == "mesh":
        parents = cmds.listRelatives(base, parent=True, fullPath=True) or []
        return parents[0] if parents else base

    parents = cmds.listRelatives(base, parent=True, fullPath=True) or []
    return parents[0] if parents else base


def _owner_objects_from_items(items):
    owners = []
    seen = set()
    for item in items or []:
        owner = _owner_object_from_component_or_node(item)
        if owner and owner not in seen:
            seen.add(owner)
            owners.append(owner)
    return owners


def _owner_objects_from_state():
    return _owner_objects_from_items(sorted(_STATE["shell_faces"]))


def _hilite_owner_objects(items_or_owners, replace=True):
    owners = _owner_objects_from_items(items_or_owners)
    if not owners:
        return []
    try:
        if replace:
            cmds.hilite(owners, replace=True)
        else:
            cmds.hilite(owners)
    except Exception:
        pass
    return owners


def _restore_face_component_mode():
    try:
        cmds.selectMode(component=True)
    except Exception:
        pass
    try:
        cmds.selectType(polymeshFace=True, polymeshEdge=False,
                        polymeshVertex=False, polymeshUV=False)
    except Exception:
        pass


def _force_redraw_now():
    try:
        cmds.refresh(currentView=True, force=True)
    except Exception:
        try:
            cmds.refresh(force=True)
        except Exception:
            pass


def _request_deferred_visual_sync():
    if _STATE.get("visual_sync_pending"):
        return
    _STATE["visual_sync_pending"] = True
    try:
        cmds.evalDeferred(_deferred_visual_sync, lowestPriority=True)
    except Exception:
        _STATE["visual_sync_pending"] = False


def _deferred_visual_sync(*_args):
    _STATE["visual_sync_pending"] = False
    try:
        current = cmds.currentCtx()
    except Exception:
        current = None
    if current == CTX_NAME:
        refresh_visual_feedback()


# ---------------------------------------------------------------------------
# Shell expansion
# ---------------------------------------------------------------------------

def _uv_shell_faces_from_faces(faces):
    """Seed face(s) -> all faces belonging to the same UV shell(s)."""
    faces = _as_flat_faces(faces)
    if not faces:
        return []

    uvs = []
    try:
        uvs = cmds.polyListComponentConversion(faces, toUV=True) or []
        uvs = cmds.filterExpand(uvs, selectionMask=UV_SELECTION_MASK, expand=True) or []
    except Exception:
        pass
    if not uvs:
        return []

    try:
        cmds.select(uvs, replace=True)
        mel.eval("polySelectBorderShell 0;")
    except Exception as e:
        cmds.warning("UV Shell Picker: polySelectBorderShell failed (%s)." % e)
        return []

    shell_uvs = cmds.ls(selection=True, flatten=True) or []
    shell_faces = _as_flat_faces(shell_uvs)
    return shell_faces


# ---------------------------------------------------------------------------
# Native viewport display toggles
# ---------------------------------------------------------------------------

def _enable_shell_grid_for_owner(owner):
    shape = _mesh_shape(owner)
    if not shape:
        return
    if shape not in _STATE["orig_display_map_border"]:
        try:
            current = cmds.polyOptions(shape, query=True, displayMapBorder=True)
            was_on = bool(current[0]) if isinstance(current, (list, tuple)) else bool(current)
        except Exception:
            was_on = False
        _STATE["orig_display_map_border"][shape] = was_on
    try:
        cmds.polyOptions(shape, displayMapBorder=True)
    except Exception:
        pass


def _restore_shell_grid():
    for shape, was_on in list(_STATE["orig_display_map_border"].items()):
        try:
            cmds.polyOptions(shape, displayMapBorder=was_on)
        except Exception:
            pass
    _STATE["orig_display_map_border"] = {}


def _enable_nurbs_curves_in_model_panels():
    try:
        panels = cmds.getPanel(type="modelPanel") or []
    except Exception:
        panels = []
    for panel in panels:
        if panel not in _STATE["orig_model_panel_nurbs_curves"]:
            try:
                _STATE["orig_model_panel_nurbs_curves"][panel] = cmds.modelEditor(panel, query=True, nurbsCurves=True)
            except Exception:
                _STATE["orig_model_panel_nurbs_curves"][panel] = True
        try:
            cmds.modelEditor(panel, edit=True, nurbsCurves=True)
        except Exception:
            pass


def _restore_nurbs_curves_in_model_panels():
    for panel, was_on in list(_STATE["orig_model_panel_nurbs_curves"].items()):
        try:
            if cmds.modelPanel(panel, exists=True):
                cmds.modelEditor(panel, edit=True, nurbsCurves=was_on)
        except Exception:
            pass
    _STATE["orig_model_panel_nurbs_curves"] = {}



# ---------------------------------------------------------------------------
# Temporary filled surface feedback
# ---------------------------------------------------------------------------

def _safe_node_name(text):
    text = str(text).split("|")[-1].split(":")[-1]
    out = []
    for ch in text:
        if ch.isalnum() or ch == "_":
            out.append(ch)
        else:
            out.append("_")
    return "".join(out) or "mesh"


def _ensure_overlay_material():
    if not cmds.objExists(OVERLAY_MATERIAL):
        try:
            mat = cmds.shadingNode("lambert", asShader=True, name=OVERLAY_MATERIAL)
            cmds.setAttr(mat + ".color", *OVERLAY_COLOR, type="double3")
            cmds.setAttr(mat + ".diffuse", 1.0)
            # Opaque yellow. The overlay is hidden during picking, so it does not need
            # transparency tricks. Opaque is more stable in Viewport 2.0.
            if cmds.attributeQuery("transparency", node=mat, exists=True):
                cmds.setAttr(mat + ".transparency", 0.0, 0.0, 0.0, type="double3")
        except Exception:
            pass
    if not cmds.objExists(OVERLAY_SG):
        try:
            sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=OVERLAY_SG)
            if cmds.objExists(OVERLAY_MATERIAL):
                cmds.connectAttr(OVERLAY_MATERIAL + ".outColor", sg + ".surfaceShader", force=True)
        except Exception:
            pass
    return OVERLAY_SG if cmds.objExists(OVERLAY_SG) else None


def _delete_nodes_by_prefix(prefix):
    existing = cmds.ls(prefix + "*", long=True) or []
    if existing:
        try:
            cmds.delete(existing)
        except Exception:
            pass


def _delete_overlay_nodes():
    _delete_nodes_by_prefix(OVERLAY_PREFIX)


def _delete_outline_nodes():
    _delete_nodes_by_prefix(OUTLINE_PREFIX)


def _set_preview_root_visible(visible):
    if cmds.objExists(PREVIEW_ROOT_GRP):
        try:
            cmds.setAttr(PREVIEW_ROOT_GRP + ".visibility", 1 if visible else 0)
        except Exception:
            pass


def _ranges_from_sorted_indices(indices):
    indices = sorted(set(int(i) for i in indices))
    if not indices:
        return []
    ranges = []
    start = prev = indices[0]
    for idx in indices[1:]:
        if idx == prev + 1:
            prev = idx
        else:
            ranges.append((start, prev))
            start = prev = idx
    ranges.append((start, prev))
    return ranges


def _components_from_ranges(node, ranges, kind="f"):
    comps = []
    for a, b in ranges:
        if a == b:
            comps.append("%s.%s[%d]" % (node, kind, a))
        else:
            comps.append("%s.%s[%d:%d]" % (node, kind, a, b))
    return comps


def _face_index_from_component(face):
    try:
        return int(str(face).rsplit(".f[", 1)[1].rstrip("]"))
    except Exception:
        return None


def _faces_grouped_by_owner(faces):
    by_owner = {}
    for face in faces or []:
        owner = _owner_object_from_component_or_node(face)
        idx = _face_index_from_component(face)
        if owner and idx is not None:
            by_owner.setdefault(owner, set()).add(idx)
    return by_owner


def _push_overlay_toward_camera(node, source_items):
    """Small visual offset to reduce z-fighting. Non-destructive: overlay only."""
    try:
        amount = _bbox_diag_for_items(source_items) * OVERLAY_OFFSET_SCALE
    except Exception:
        amount = 0.01
    try:
        # polyMoveFacet localTranslateZ pushes each face along its local normal in most Maya builds.
        cmds.polyMoveFacet(node + ".f[*]", localTranslateZ=amount)
        return
    except Exception:
        pass
    try:
        cmds.polyMoveVertex(node + ".vtx[*]", localTranslateZ=amount)
    except Exception:
        pass


def _draw_filled_overlay():
    """Create yellow temporary duplicate geometry for picked faces.

    This replaces reliance on Maya's component-selection highlight. It is the
    stable, always-visible visual state: if a shell is in _STATE, it should be
    visible as yellow filled overlay even if Maya refuses to draw selected faces.
    """
    _delete_overlay_nodes()
    faces = sorted(_STATE["shell_faces"])
    if not faces:
        return []

    root = _ensure_preview_root()
    sg = _ensure_overlay_material()
    created = []

    for owner, keep_indices in _faces_grouped_by_owner(faces).items():
        try:
            dup = cmds.duplicate(owner, name=OVERLAY_PREFIX + _safe_node_name(owner) + "#", renameChildren=True)[0]
        except Exception:
            continue

        try:
            cmds.parent(dup, root)
        except Exception:
            pass

        # Delete all faces except picked ones. Face IDs are preserved by duplicate.
        try:
            total = int(cmds.polyEvaluate(dup, face=True))
            all_indices = set(range(total))
            delete_indices = sorted(all_indices.difference(keep_indices))
            delete_comps = _components_from_ranges(dup, _ranges_from_sorted_indices(delete_indices), kind="f")
            if delete_comps:
                cmds.delete(delete_comps)
        except Exception:
            # If culling fails, delete this overlay rather than showing the whole mesh.
            try:
                cmds.delete(dup)
            except Exception:
                pass
            continue

        # The source mesh often has vertex colors enabled for ID preview. The
        # duplicate inherits that, which makes the overlay show the original red/blue/green
        # ID colors instead of our yellow material. Disable displayColors on the overlay.
        try:
            for shape in cmds.listRelatives(dup, shapes=True, noIntermediate=True, fullPath=True) or []:
                if cmds.nodeType(shape) == "mesh":
                    if cmds.attributeQuery("displayColors", node=shape, exists=True):
                        cmds.setAttr(shape + ".displayColors", 0)
                    cmds.polyOptions(shape, colorShadedDisplay=False)
        except Exception:
            pass

        try:
            if sg:
                cmds.sets(dup, edit=True, forceElement=sg)
        except Exception:
            pass

        _push_overlay_toward_camera(dup, faces)

        try:
            cmds.setAttr(dup + ".overrideEnabled", 1)
            # Normal display, not template/reference, so the fill is visible.
            if cmds.attributeQuery("overrideShading", node=dup, exists=True):
                cmds.setAttr(dup + ".overrideShading", 1)
            if cmds.attributeQuery("castsShadows", node=dup, exists=True):
                cmds.setAttr(dup + ".castsShadows", 0)
            if cmds.attributeQuery("receiveShadows", node=dup, exists=True):
                cmds.setAttr(dup + ".receiveShadows", 0)
        except Exception:
            pass

        created.append(dup)

    # Do not leave overlay selected after creating it.
    try:
        cmds.select(clear=True)
    except Exception:
        pass
    return created

# ---------------------------------------------------------------------------
# Temporary curve outline feedback
# ---------------------------------------------------------------------------

def _ensure_preview_root():
    if not cmds.objExists(PREVIEW_ROOT_GRP):
        try:
            cmds.group(empty=True, name=PREVIEW_ROOT_GRP)
            cmds.setAttr(PREVIEW_ROOT_GRP + ".hiddenInOutliner", 0)
        except Exception:
            pass
    return PREVIEW_ROOT_GRP


def clear_shell_preview():
    _delete_outline_nodes()
    _delete_overlay_nodes()
    if cmds.objExists(PREVIEW_ROOT_GRP):
        try:
            children = cmds.listRelatives(PREVIEW_ROOT_GRP, children=True) or []
            if not children:
                cmds.delete(PREVIEW_ROOT_GRP)
        except Exception:
            pass


def _active_camera_position():
    try:
        panel = cmds.getPanel(withFocus=True)
        if not panel or cmds.getPanel(typeOf=panel) != "modelPanel":
            panels = cmds.getPanel(type="modelPanel") or []
            panel = panels[0] if panels else None
        if not panel:
            return None
        cam = cmds.modelEditor(panel, query=True, camera=True)
        cam = _owner_object_from_component_or_node(cam) or cam
        pos = cmds.xform(cam, query=True, worldSpace=True, rotatePivot=True)
        return (float(pos[0]), float(pos[1]), float(pos[2]))
    except Exception:
        return None


def _bbox_diag_for_items(items):
    owners = _owner_objects_from_items(items)
    if not owners:
        return 1.0
    try:
        bb = cmds.exactWorldBoundingBox(owners)
        dx = bb[3] - bb[0]
        dy = bb[4] - bb[1]
        dz = bb[5] - bb[2]
        diag = math.sqrt(dx * dx + dy * dy + dz * dz)
        return max(diag, 1.0)
    except Exception:
        return 1.0


def _offset_toward_camera(point, camera_pos, amount):
    if not camera_pos or amount <= 0.0:
        return point
    vx = camera_pos[0] - point[0]
    vy = camera_pos[1] - point[1]
    vz = camera_pos[2] - point[2]
    length = math.sqrt(vx * vx + vy * vy + vz * vz)
    if length < 0.000001:
        return point
    s = amount / length
    return (point[0] + vx * s, point[1] + vy * s, point[2] + vz * s)


def _edges_to_world_segments(edges, offset_source_items=None):
    """Convert polygon edges to world-space curve segments.

    v2.0 important change: no camera-facing offset here.
    The previous version pushed line points toward the active camera and also
    used alwaysDrawOnTop; that made back-side shell borders visible through the
    model. These curves now stay on the actual mesh edge positions and rely on
    normal viewport depth testing.
    """
    segments = []

    for edge in edges or []:
        try:
            verts = cmds.polyListComponentConversion(edge, fromEdge=True, toVertex=True) or []
            verts = cmds.filterExpand(verts, selectionMask=VERTEX_SELECTION_MASK, expand=True) or []
        except Exception:
            verts = []
        if len(verts) != 2:
            continue
        try:
            p1 = cmds.pointPosition(verts[0], world=True)
            p2 = cmds.pointPosition(verts[1], world=True)
        except Exception:
            continue
        segments.append(((p1[0], p1[1], p1[2]), (p2[0], p2[1], p2[2])))
    return segments


def _classify_outline_edges():
    """Return border edges for the whole picked region and seams between picked shells.

    All returned edges are drawn yellow. The seam calculation remains useful because
    neighboring picked UV shells should not visually merge into one blob.
    """
    faces = sorted(_STATE["shell_faces"])
    if not faces:
        return []

    face_set = set(faces)
    shell_of = _STATE["shell_of_face"]
    all_edges = []
    try:
        all_edges = cmds.polyListComponentConversion(faces, fromFace=True, toEdge=True) or []
        all_edges = cmds.filterExpand(all_edges, selectionMask=EDGE_SELECTION_MASK, expand=True) or []
    except Exception:
        all_edges = []

    result = []
    seen = set()
    for edge in all_edges:
        try:
            touching = cmds.polyListComponentConversion(edge, fromEdge=True, toFace=True) or []
            touching = cmds.filterExpand(touching, selectionMask=FACE_SELECTION_MASK, expand=True) or []
        except Exception:
            touching = []
        picked_touching = [f for f in touching if f in face_set]

        draw = False
        if len(picked_touching) <= 1:
            draw = True
        elif len(picked_touching) == 2:
            s0 = shell_of.get(picked_touching[0])
            s1 = shell_of.get(picked_touching[1])
            if s0 is not None and s1 is not None and s0 != s1:
                draw = True

        if draw and edge not in seen:
            seen.add(edge)
            result.append(edge)

    return result


def _draw_outline_edges(edges):
    # Important: clear only old outline curves here. Do NOT call
    # clear_shell_preview(), because that also deletes the filled overlay that
    # _draw_filled_overlay() just created in the same refresh. That was the
    # cause of the one-click-late visual feedback.
    _delete_outline_nodes()
    if not edges:
        return []

    _enable_nurbs_curves_in_model_panels()
    root = _ensure_preview_root()
    segments = _edges_to_world_segments(edges, offset_source_items=sorted(_STATE["shell_faces"]))
    created = []

    for i, (p1, p2) in enumerate(segments):
        try:
            crv = cmds.curve(degree=1, point=[p1, p2], name="%s%04d" % (OUTLINE_PREFIX, i))
        except Exception:
            continue

        # Set override both on transform and shape. Some VP2/Maya builds show
        # curve color from transform override, others from shape override.
        for node in [crv] + (cmds.listRelatives(crv, shapes=True, fullPath=True) or []):
            try:
                cmds.setAttr(node + ".overrideEnabled", 1)
                if cmds.attributeQuery("overrideRGBColors", node=node, exists=True):
                    cmds.setAttr(node + ".overrideRGBColors", 1)
                if cmds.attributeQuery("overrideColorRGB", node=node, exists=True):
                    cmds.setAttr(node + ".overrideColorRGB", *OUTLINE_COLOR)
                if cmds.attributeQuery("lineWidth", node=node, exists=True):
                    cmds.setAttr(node + ".lineWidth", OUTLINE_WIDTH)
                if cmds.attributeQuery("alwaysDrawOnTop", node=node, exists=True):
                    cmds.setAttr(node + ".alwaysDrawOnTop", 0)
            except Exception:
                pass
        try:
            cmds.parent(crv, root)
        except Exception:
            pass
        created.append(crv)

    return created


# ---------------------------------------------------------------------------
# Visual state sync
# ---------------------------------------------------------------------------

def _sync_selection_to_state():
    """Make Maya component selection mirror _STATE['shell_faces'].

    The order matters:
      hilite owners only -> component face mode -> select face components.
    """
    faces = sorted(_STATE["shell_faces"])
    if not faces:
        try:
            cmds.select(clear=True)
        except Exception:
            pass
        return

    owners = _owner_objects_from_items(faces)
    for owner in owners:
        _enable_shell_grid_for_owner(owner)

    # Critical fix: only transforms/objects go into hilite, never faces.
    _hilite_owner_objects(owners, replace=True)
    _restore_face_component_mode()

    try:
        cmds.select(faces, replace=True)
    except Exception:
        try:
            cmds.select(clear=True)
            cmds.select(faces, add=True)
        except Exception:
            pass


def refresh_visual_feedback():
    # The yellow fill overlay is the primary visual feedback.
    # Maya component selection is synced for compatibility/debug only.
    # Fill and outlines must be rebuilt independently; do not let the outline
    # drawing clear the filled overlay.
    _draw_filled_overlay()
    edges = _classify_outline_edges()
    _draw_outline_edges(edges)
    _sync_selection_to_state()
    _set_preview_root_visible(True)
    _force_redraw_now()


# ---------------------------------------------------------------------------
# Picking
# ---------------------------------------------------------------------------

def _component_pick_faces(x, y, old_selection):
    """Pick face under cursor on the already-hilited object.

    Strict face pick first. If Maya returns empty because the cursor is exactly on
    a vertex/edge, retry with vertex/edge enabled and convert that to one face.
    """
    _restore_face_component_mode()
    try:
        om1.MGlobal.selectFromScreen(int(x), int(y), om1.MGlobal.kReplaceList)
    except Exception as e:
        cmds.warning("UV Shell Picker: face selectFromScreen failed (%s)." % e)
        try:
            cmds.select(old_selection, replace=True)
        except Exception:
            pass
        return []

    hit_faces = _as_flat_faces(cmds.ls(selection=True, flatten=True) or [])
    if hit_faces:
        return hit_faces[:1]

    try:
        cmds.selectType(polymeshFace=True, polymeshEdge=True,
                        polymeshVertex=True, polymeshUV=False)
        om1.MGlobal.selectFromScreen(int(x), int(y), om1.MGlobal.kReplaceList)
    except Exception as e:
        cmds.warning("UV Shell Picker: relaxed selectFromScreen failed (%s)." % e)
        try:
            cmds.select(old_selection, replace=True)
        except Exception:
            pass
        _restore_face_component_mode()
        return []

    relaxed = _as_flat_faces(cmds.ls(selection=True, flatten=True) or [])
    _restore_face_component_mode()
    return relaxed[:1]


def _pick_owner_under_cursor(x, y, old_selection):
    try:
        cmds.selectMode(object=True)
        om1.MGlobal.selectFromScreen(int(x), int(y), om1.MGlobal.kReplaceList)
    except Exception as e:
        cmds.warning("UV Shell Picker: object selectFromScreen failed (%s)." % e)
        try:
            cmds.select(old_selection, replace=True)
        except Exception:
            pass
        return []

    hit = cmds.ls(selection=True, long=True) or []
    owners = _owner_objects_from_items(hit)
    return owners


def pick_shell_at_screen_pos(x, y, mode="add"):
    """Pick one shell sample from viewport screen coordinates.

    mode: 'replace' | 'add' | 'remove'
    """
    _STATE["is_picking"] = True
    old_selection = cmds.ls(selection=True, flatten=True) or []

    try:
        # Hide temporary overlay while screen-picking, otherwise Maya can hit
        # the overlay duplicate instead of the real source mesh.
        _set_preview_root_visible(False)
        owners = _pick_owner_under_cursor(x, y, old_selection)
        if not owners:
            refresh_visual_feedback()
            return list(_STATE["shell_faces"])

        # Use only the top owner Maya picked; this keeps ambiguous layered geometry sane.
        owner = owners[0]
        _enable_shell_grid_for_owner(owner)
        _hilite_owner_objects([owner], replace=True)
        _restore_face_component_mode()
        _force_redraw_now()  # component selectFromScreen needs hilite to be live now

        hit_faces = _component_pick_faces(x, y, old_selection)
        if not hit_faces:
            refresh_visual_feedback()
            return list(_STATE["shell_faces"])

        shell_faces = _uv_shell_faces_from_faces(hit_faces)
        if not shell_faces:
            refresh_visual_feedback()
            return list(_STATE["shell_faces"])

        shell_key = tuple(sorted(shell_faces))
        shell_set = set(shell_faces)
        if mode == "add" and shell_key == _STATE.get("last_shell_key"):
            refresh_visual_feedback()
            return list(_STATE["shell_faces"])
        _STATE["last_shell_key"] = shell_key

        if mode == "remove":
            _STATE["shell_faces"].difference_update(shell_set)
            for f in shell_set:
                _STATE["shell_of_face"].pop(f, None)
        else:
            if mode == "replace":
                _STATE["shell_faces"] = set()
                _STATE["shell_of_face"] = {}
            # no-op if the exact shell is already picked, but still refresh visuals.
            if not shell_set.issubset(_STATE["shell_faces"]):
                _STATE["shell_instance_counter"] += 1
                instance_id = _STATE["shell_instance_counter"]
                _STATE["shell_faces"].update(shell_set)
                for f in shell_set:
                    _STATE["shell_of_face"][f] = instance_id

        refresh_visual_feedback()
        _request_deferred_visual_sync()
        return list(_STATE["shell_faces"])

    finally:
        _set_preview_root_visible(True)
        def _unlock(*_args):
            _STATE["is_picking"] = False
        try:
            cmds.evalDeferred(_unlock, lowestPriority=True)
        except Exception:
            _STATE["is_picking"] = False


# ---------------------------------------------------------------------------
# Modifier / context callbacks
# ---------------------------------------------------------------------------

def _modifier():
    try:
        mods = cmds.getModifiers()
    except Exception:
        return "none"
    if mods & 4:
        return "ctrl"
    if mods & 1:
        return "shift"
    return "none"


def _mode_for_press():
    mod = _modifier()
    if mod == "ctrl":
        return "remove"
    if mod == "shift":
        return "add"
    return "replace"


def _mode_for_drag():
    mod = _modifier()
    if mod == "ctrl":
        return "remove"
    return "add"


def _press_command_string():
    return "import %s; %s._on_press()" % (__name__, __name__)


def _drag_command_string():
    return "import %s; %s._on_drag()" % (__name__, __name__)


def _tool_watch_command_string():
    return "import %s; %s._on_tool_changed()" % (__name__, __name__)


def _on_press():
    p = cmds.draggerContext(CTX_NAME, query=True, anchorPoint=True)
    pick_shell_at_screen_pos(p[0], p[1], mode=_mode_for_press())


def _on_drag():
    p = cmds.draggerContext(CTX_NAME, query=True, dragPoint=True)
    pick_shell_at_screen_pos(p[0], p[1], mode=_mode_for_drag())


# ---------------------------------------------------------------------------
# ToolChanged watcher / cleanup
# ---------------------------------------------------------------------------

def _on_tool_changed():
    if _STATE.get("watch_check_pending"):
        return
    _STATE["watch_check_pending"] = True
    try:
        cmds.evalDeferred(_check_tool_changed_deferred, lowestPriority=True)
    except Exception:
        _STATE["watch_check_pending"] = False


def _check_tool_changed_deferred(*_args):
    _STATE["watch_check_pending"] = False
    if _STATE.get("is_picking"):
        # Internal Maya context churn during a click. Do not clean up.
        _request_deferred_visual_sync()
        return
    try:
        current = cmds.currentCtx()
    except Exception:
        current = None
    if current != CTX_NAME:
        _cleanup_picker_visuals()
    else:
        _request_deferred_visual_sync()


def _kill_tool_watch():
    job_id = _STATE.get("tool_watch_job")
    if job_id is not None:
        try:
            cmds.scriptJob(kill=job_id, force=True)
        except Exception:
            pass
        _STATE["tool_watch_job"] = None


def _start_tool_watch():
    _kill_tool_watch()
    try:
        _STATE["tool_watch_job"] = cmds.scriptJob(event=["ToolChanged", _tool_watch_command_string()])
    except Exception as e:
        cmds.warning("UV Shell Picker: could not start ToolChanged watcher (%s)." % e)


def _cleanup_picker_visuals():
    _restore_shell_grid()
    _restore_nurbs_curves_in_model_panels()
    clear_shell_preview()
    _kill_tool_watch()


# ---------------------------------------------------------------------------
# Public tool control
# ---------------------------------------------------------------------------

def start_picker(*_args):
    clear_shell_preview()
    _enable_nurbs_curves_in_model_panels()

    _STATE["last_shell_key"] = None
    _STATE["shell_instance_counter"] = 0
    _STATE["is_picking"] = False
    _STATE["watch_check_pending"] = False
    _STATE["visual_sync_pending"] = False

    current_faces = _as_flat_faces(cmds.ls(selection=True, flatten=True) or [])
    _STATE["shell_faces"] = set(current_faces)
    _STATE["shell_of_face"] = {}

    if current_faces:
        _STATE["shell_instance_counter"] += 1
        instance_id = _STATE["shell_instance_counter"]
        for f in current_faces:
            _STATE["shell_of_face"][f] = instance_id
        for owner in _owner_objects_from_items(current_faces):
            _enable_shell_grid_for_owner(owner)

    _restore_face_component_mode()

    if cmds.draggerContext(CTX_NAME, exists=True):
        try:
            cmds.deleteUI(CTX_NAME)
        except Exception:
            pass

    cmds.draggerContext(
        CTX_NAME,
        pressCommand=_press_command_string(),
        dragCommand=_drag_command_string(),
        cursor="crossHair",
        space="screen",
        undoMode="step",
    )
    cmds.setToolTo(CTX_NAME)
    _start_tool_watch()

    refresh_visual_feedback()

    if hasattr(cmds, "inViewMessage"):
        cmds.inViewMessage(
            amg="<hl>UV Shell Picker</hl> — by vlad chok: click=pick, drag=add, Shift=add one, Ctrl=remove, Q/Exit=leave",
            pos="topCenter", fade=True)


def stop_picker(*_args):
    try:
        cmds.setToolTo("selectSuperContext")
    except Exception:
        pass
    _cleanup_picker_visuals()


# ---------------------------------------------------------------------------
# ID color application
# ---------------------------------------------------------------------------

def _write_id_to_faces(faces, id_name):
    if id_name not in ID_PALETTE:
        cmds.warning("UV Shell Picker: unknown id '%s'." % id_name)
        return False
    faces = _as_flat_faces(faces)
    if not faces:
        cmds.warning("UV Shell Picker: nothing to color.")
        return False

    r, g, b = _norm(ID_PALETTE[id_name])
    by_mesh = {}
    for comp in faces:
        try:
            mesh, idx_part = comp.rsplit(".f[", 1)
            by_mesh.setdefault(mesh, []).append(int(idx_part.rstrip("]")))
        except Exception:
            pass

    for mesh, indices in by_mesh.items():
        shape = _mesh_shape(mesh)
        if not shape:
            continue
        try:
            existing = cmds.polyColorSet(shape, query=True, allColorSets=True) or []
            if COLOR_SET_NAME not in existing:
                cmds.polyColorSet(shape, create=True, colorSet=COLOR_SET_NAME, representation="RGBA")
            cmds.polyColorSet(shape, currentColorSet=True, colorSet=COLOR_SET_NAME)
            comps = ["%s.f[%d]" % (mesh, i) for i in sorted(set(indices))]
            cmds.polyColorPerVertex(comps, r=r, g=g, b=b, a=1.0)
            cmds.polyOptions(shape, colorMaterialChannel="none", colorShadedDisplay=True)
            cmds.setAttr(shape + ".displayColors", 1)
        except Exception as e:
            cmds.warning("UV Shell Picker: failed to write ID on %s (%s)." % (mesh, e))

    refresh_visual_feedback()
    return True


def apply_id_to_picked_shells(id_name):
    faces = sorted(_STATE["shell_faces"])
    if not faces:
        cmds.warning("UV Shell Picker: no picked shells yet — pick one first.")
        return False
    return _write_id_to_faces(faces, id_name)


def apply_id_to_selection(id_name):
    return _write_id_to_faces(cmds.ls(selection=True, flatten=True) or [], id_name)


# ---------------------------------------------------------------------------
# Debug
# ---------------------------------------------------------------------------

def debug_picker_state(*_args):
    faces = sorted(_STATE["shell_faces"])
    owners = _owner_objects_from_items(faces)
    curves = cmds.ls(OUTLINE_PREFIX + "*", long=True) or []
    selection = cmds.ls(selection=True, flatten=True) or []
    try:
        hilited = cmds.hilite(query=True) or []
    except Exception:
        hilited = []
    try:
        current = cmds.currentCtx()
    except Exception:
        current = None

    msg = (
        "UV Shell Picker Debug | ctx={ctx} | picked_faces={pf} | owners={owners} | "
        "outline_curves={oc} | selection_items={si} | hilited={hi}"
    ).format(
        ctx=current,
        pf=len(faces),
        owners=owners,
        oc=len(curves),
        si=len(selection),
        hi=hilited,
    )
    print(msg)
    return msg


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

def _on_ui_close(*_args):
    stop_picker()


def show_ui():
    if cmds.window(WIN_NAME, exists=True):
        try:
            cmds.deleteUI(WIN_NAME)
        except Exception:
            pass

    cmds.window(WIN_NAME, title="UV Shell Picker — by vlad chok", widthHeight=(320, 315),
                sizeable=True, closeCommand=_on_ui_close)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=6, columnAlign="center")

    cmds.frameLayout(label="Picker Mode", collapsable=False, marginWidth=6, marginHeight=6)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=4)
    cmds.button(label="Start UV Shell Picker Mode", height=32, command=start_picker)
    cmds.text(label="Click = pick shell   Drag = add more   Shift = add one", align="left")
    cmds.text(label="Ctrl = remove   Q / Exit = leave", align="left")
    cmds.text(label="Yellow fill + yellow lines = picked shells", align="left")
    cmds.button(label="Exit picker mode", command=stop_picker)
    cmds.button(label="Debug picker state", command=debug_picker_state)
    cmds.setParent("..")
    cmds.setParent("..")

    cmds.frameLayout(label="Apply ID to picked shells", collapsable=False, marginWidth=6, marginHeight=6)
    cmds.rowColumnLayout(numberOfColumns=3,
                         columnWidth=[(1, 96), (2, 96), (3, 96)],
                         columnSpacing=[(1, 2), (2, 2), (3, 2)])
    for id_name in ID_VALUES:
        r, g, b = _norm(ID_PALETTE[id_name])
        cmds.button(label=id_name, backgroundColor=(r, g, b),
                    command=lambda *_a, n=id_name: apply_id_to_picked_shells(n))
    cmds.setParent("..")
    cmds.setParent("..")

    cmds.setParent("..")
    cmds.showWindow(WIN_NAME)


if __name__ == "__main__":
    show_ui()