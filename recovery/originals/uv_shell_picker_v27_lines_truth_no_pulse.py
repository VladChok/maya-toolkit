# -*- coding: utf-8 -*-
"""
UV Shell Picker — by vlad chok
================================

v24 restored-good-lines rewrite of the viewport UV-shell picker with an X-Ray Lines toggle.

Goal:
    Start a closed picker mode, click/drag over a mesh in the Maya viewport,
    collect whole UV shells, then apply one of 9 ID colors to the picked shells.

v27 note:
    Removed the experimental select-tool pulse. Native Maya red face highlight is
    not treated as reliable feedback inside this draggerContext; yellow curve
    outlines are the visual source of truth. A debug checkbox can still mirror
    picked shells into Maya selection when needed.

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

    - View feedback does not rely only on Maya face-selection highlight.
      It also draws temporary yellow NURBS-curve line segments over the picked
      shell borders. The curves are offset slightly toward the active camera
      to reduce z-fighting with the mesh.
    - v23 intentionally restores the old curve-only feedback path.
      No duplicate-face fill overlay is created here: the fill versions made the
      viewport noisy/black-wired. This version uses the “good yellow line” system
      from uv_shell_picker_rewrite_clean.py as the visual truth.


Usage in Maya:
    import sys, importlib
    sys.path.insert(0, r"E:\\Opens\\limbnheim\\Scripts\\UV_shell_picker")
    import uv_shell_picker_rewrite_clean as p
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
WIN_NAME = "uvShellPickerWin_by_vlad_chok_v23_good_lines"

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
OUTLINE_WIDTH = 5.0

_STATE = {
    "shell_faces": set(),
    "shell_of_face": {},
    "shell_instance_counter": 0,
    "last_shell_key": None,
    "is_picking": False,
    "watch_check_pending": False,
    "visual_sync_pending": False,
    # v27: Maya native face highlight is unreliable inside draggerContext.
    # Keep it optional; yellow curve outlines are the visual source of truth.
    "sync_maya_selection": False,
    "tool_watch_job": None,
    "orig_display_map_border": {},
    "orig_model_panel_nurbs_curves": {},
    # True = original good readable lines: camera-offset + alwaysDrawOnTop.
    # False = depth-tested lines: no x-ray, but may z-fight / hide behind mesh.
    "xray_lines": True,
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
    existing = cmds.ls(OUTLINE_PREFIX + "*", long=True) or []
    if existing:
        try:
            cmds.delete(existing)
        except Exception:
            pass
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
    if _STATE.get("xray_lines", True):
        camera_pos = _active_camera_position()
        offset_amount = _bbox_diag_for_items(offset_source_items or edges) * 0.0015
    else:
        camera_pos = None
        offset_amount = 0.0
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
            p1 = _offset_toward_camera((p1[0], p1[1], p1[2]), camera_pos, offset_amount)
            p2 = _offset_toward_camera((p2[0], p2[1], p2[2]), camera_pos, offset_amount)
        except Exception:
            continue
        segments.append((p1, p2))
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
    clear_shell_preview()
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

        shapes = cmds.listRelatives(crv, shapes=True, fullPath=True) or []
        for shape in shapes:
            try:
                cmds.setAttr(shape + ".overrideEnabled", 1)
                cmds.setAttr(shape + ".overrideRGBColors", 1)
                cmds.setAttr(shape + ".overrideColorRGB", *OUTLINE_COLOR)
                if cmds.attributeQuery("lineWidth", node=shape, exists=True):
                    cmds.setAttr(shape + ".lineWidth", OUTLINE_WIDTH)
                if cmds.attributeQuery("alwaysDrawOnTop", node=shape, exists=True):
                    cmds.setAttr(shape + ".alwaysDrawOnTop", 1 if _STATE.get("xray_lines", True) else 0)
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
    edges = _classify_outline_edges()
    _draw_outline_edges(edges)

    # v27: Do NOT force Maya's native red component highlight by default.
    # In Maya 2026, inside draggerContext it often appears one click late
    # even though _STATE["shell_faces"] is correct. The yellow curve outlines
    # are stable and should be treated as the real picker feedback.
    if _STATE.get("sync_maya_selection"):
        _sync_selection_to_state()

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
    # keep sync_maya_selection as the current UI/debug choice; default is False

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
# Line display mode
# ---------------------------------------------------------------------------

def set_xray_lines(enabled=True, *_args):
    """Toggle outline display mode.

    True: original readable good-lines mode: camera-offset + alwaysDrawOnTop.
    False: depth-tested mode: no draw-through, but less readable and more z-fighting.
    """
    _STATE["xray_lines"] = bool(enabled)
    refresh_visual_feedback()
    _request_deferred_visual_sync()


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
        "outline_curves={oc} | selection_items={si} | hilited={hi} | xray_lines={xray}"
    ).format(
        ctx=current,
        pf=len(faces),
        owners=owners,
        oc=len(curves),
        si=len(selection),
        hi=hilited,
        xray=_STATE.get("xray_lines", True),
    )
    print(msg)
    return msg


def set_sync_maya_selection(enabled):
    """Optional debug/legacy mode: mirror picked shells to Maya red face selection.

    Default is OFF because Maya 2026 often displays this native highlight one
    click late while a draggerContext is active. Apply ID does not need it; it
    uses _STATE["shell_faces"] directly.
    """
    _STATE["sync_maya_selection"] = bool(enabled)
    if enabled:
        _sync_selection_to_state()
    _force_redraw_now()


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

    cmds.window(WIN_NAME, title="UV Shell Picker — by vlad chok v27", widthHeight=(320, 365),
                sizeable=True, closeCommand=_on_ui_close)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=6, columnAlign="center")

    cmds.frameLayout(label="Picker Mode", collapsable=False, marginWidth=6, marginHeight=6)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=4)
    cmds.button(label="Start UV Shell Picker Mode", height=32, command=start_picker)
    cmds.text(label="Click = pick shell   Drag = add more   Shift = add one", align="left")
    cmds.text(label="Ctrl = remove   Q / Exit = leave", align="left")
    cmds.text(label="Yellow lines = picked shell borders (visual source of truth)", align="left")
    cmds.checkBox(label="X-Ray lines / draw through model", value=_STATE.get("xray_lines", True),
                  changeCommand=set_xray_lines)
    cmds.checkBox(label="Debug: also sync Maya red face selection",
                  value=_STATE.get("sync_maya_selection", False),
                  changeCommand=set_sync_maya_selection)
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