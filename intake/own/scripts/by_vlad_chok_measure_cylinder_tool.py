"""
by_vlad_chok_measure_cylinder_tool.py

Author:      vlad_chok
Prefix:      by_vlad_chok_
Target:      Autodesk Maya 2026, Windows, maya.cmds only.
Purpose:     Visual "measurement rig" tool for picking subdivisionsAxis (sides
             around the circumference) on a standalone, editable polyCylinder.
             Used BEFORE modeling automation, as a manual measuring aid to
             build a cylinder table (radius / sides / shape) for character
             geometry (arms, legs, sleeves, pants, gloves, armor shells, ...).

Scope (intentionally minimal, per task spec):
    - editable cylinder
    - live "Sides: N" viewport label
    - plus / minus viewport controls that change subdivisionsAxis by 1
    - create / delete-selected / delete-all for measurement rigs
No table writing, no JSON export, no diameter/radius overlay, no presets --
those are explicitly out of scope for this block.

v2 changes (from live-Maya feedback, all confirmed_by_user_live_run
in Maya 2026 as of the current revision):
    - plus/minus controls + label now follow the GEO cylinder's own
      transform (translate/rotate) via a single parentConstraint onto a
      shared "ctrl_offset" group, instead of sitting fixed under ROOT.
    - plus/minus controls rebuilt as filled poly triangles (clickable
      anywhere inside the shape) instead of thin open NURBS curves.
      MINUS's points wind the same way as PLUS's (a naive X-mirror flips
      the face normal and renders unlit/black -- fixed and confirmed).
    - label (annotation) creation rewritten to find the new annotationShape
      via a before/after node-type diff instead of parsing annotate()'s
      return value, which was the likely cause of the label not appearing.
    - GEO gets a shared, lazily-created bluish semi-transparent lambert
      preview material; plus/minus controls get shared green/red materials.
    - label leader line/arrow hidden (annotationShape.displayArrow = 0),
      applied to a freshly re-resolved shape node (not one captured before
      the label's rename) -- confirmed working live.
    - label text colored via the legacy index override (overrideColor =
      17, "yellow") rather than overrideRGBColors/overrideColorRGB, which
      was confirmed live to make annotation text disappear entirely.
      Confirmed working live.

Run from Maya Script Editor (Python tab) or a shelf button:

    import by_vlad_chok_measure_cylinder_tool as by_vlad_chok_measure_cylinder_tool
    import importlib
    importlib.reload(by_vlad_chok_measure_cylinder_tool)
    by_vlad_chok_measure_cylinder_tool.show_ui()
"""

import re

import maya.cmds as cmds


# ---------------------------------------------------------------------------
# CONSTANTS -- single source of truth for anything used in more than one place
# ---------------------------------------------------------------------------

PREFIX = "by_vlad_chok_"
BASE_NAME = "measureCylinder"

MIN_SIDES = 3
MAX_SIDES = 64
SIDES_STEP = 1

DEFAULT_SIDES = 12
DEFAULT_RADIUS = 1.0
DEFAULT_HEIGHT = 2.0
DEFAULT_SUBDIV_HEIGHT = 1
DEFAULT_SUBDIV_CAPS = 1

CTRL_GAP = 0.5              # distance of plus/minus controls from the cylinder wall
LABEL_Y_OFFSET = 0.35       # extra height above the cylinder top for the label
LABEL_FORMAT = "Sides: {sides}"
# RGB override (overrideRGBColors + overrideColorRGB) made annotation text
# disappear entirely -- confirmed live. Kept only for reference/history,
# not wired up.
LABEL_COLOR = (1.0, 0.92, 0.15)     # yellow (not applied -- breaks the text)
# Applied instead, and confirmed working live: Maya's legacy index-based
# override color (0-31 palette slots; 17 is the standard "yellow" one, the
# same slot riggers commonly use for root joints).
LABEL_COLOR_INDEX = 17

# Confirmed live (Maya 2026): scaling the annotation transform does NOT
# change the text glyph size -- only Preferences > Display > Font > Custom
# Font Size does, and that is a single global Maya setting (so "same for
# everyone" is automatic). There is no scriptable per-node text-size
# attribute, so this tool does not attempt to fake one -- see
# open_font_preferences() below, which is the one real lever.

ROLE_ATTR = "vladChokMeasureRole"
ROOT_LINK_ATTR = "vladChokMeasureRootLink"     # message attr on every non-root node -> root
ROOT_ROLE = "root"
GEO_ROLE = "geo"
OFFSET_ROLE = "ctrl_offset"
PLUS_ROLE = "plus_ctrl"
MINUS_ROLE = "minus_ctrl"
LABEL_ROLE = "label"

WINDOW_NAME = "by_vlad_chok_measureCylinderToolWindow"

# Unique substring used to find/kill our own scriptJob without keeping a
# Python-side handle to it (Python globals do not survive a script reload,
# the Maya scene + scriptJob list do).
_JOB_FUNC_NAME = "_by_vlad_chok_measure_on_selection_changed"

# Filled triangles (not open curves) -- picked specifically so the controls
# are clickable anywhere inside the shape, not just on a thin line.
#
# Winding order matters here: a mirrored shape needs its vertex order
# reversed too, or its face normal flips to point away from the camera.
# MINUS was originally just a naive X-mirror of PLUS's point order, which
# flipped its normal -- it stayed *selectable* (double-sided) but rendered
# unlit/black in shaded view because the shading normal faced away from
# the light. Both triangles now wind the same way (+Z-facing normal).
PLUS_TRI_PTS = [(-0.22, -0.28, 0.0), (0.30, 0.0, 0.0), (-0.22, 0.28, 0.0)]
MINUS_TRI_PTS = [(0.22, -0.28, 0.0), (0.22, 0.28, 0.0), (-0.30, 0.0, 0.0)]

# Shared, lazily-created materials (one instance shared by every rig, not
# recreated per rig) -- cleaned up once no measurement rigs remain.
PREVIEW_MATERIAL_NAME = PREFIX + "measure_previewMaterial"
PREVIEW_SG_NAME = PREFIX + "measure_previewSG"
PREVIEW_COLOR = (0.25, 0.55, 0.95)       # standard bluish preview look
PREVIEW_TRANSPARENCY = (0.55, 0.55, 0.55)

PLUS_MATERIAL_NAME = PREFIX + "measure_plusMaterial"
PLUS_SG_NAME = PREFIX + "measure_plusSG"
PLUS_COLOR = (0.25, 0.85, 0.25)

MINUS_MATERIAL_NAME = PREFIX + "measure_minusMaterial"
MINUS_SG_NAME = PREFIX + "measure_minusSG"
MINUS_COLOR = (0.9, 0.25, 0.25)

_SHARED_SHADER_NAMES = [
    (PREVIEW_MATERIAL_NAME, PREVIEW_SG_NAME),
    (PLUS_MATERIAL_NAME, PLUS_SG_NAME),
    (MINUS_MATERIAL_NAME, MINUS_SG_NAME),
]

_STATE = {"busy": False}


# ---------------------------------------------------------------------------
# NAMING / TAGGING HELPERS
# ---------------------------------------------------------------------------

def _tag_role(node, role):
    """Stamp a node with the tool's role marker. This is the primary,
    rename-proof way the tool recognizes its own nodes -- naming is cosmetic,
    the attribute is the source of truth."""
    if not cmds.attributeQuery(ROLE_ATTR, node=node, exists=True):
        cmds.addAttr(node, longName=ROLE_ATTR, dataType="string")
    cmds.setAttr(node + "." + ROLE_ATTR, role, type="string")


def _link_child(root, node, role):
    """Tag `node` with `role` and connect root.message -> node.<rootLink>,
    so the child can always find its root (and the root can always find its
    children) regardless of renaming or hierarchy edits, no matter how deep
    in the DAG under root the node actually lives."""
    _tag_role(node, role)
    if not cmds.attributeQuery(ROOT_LINK_ATTR, node=node, exists=True):
        cmds.addAttr(node, longName=ROOT_LINK_ATTR, attributeType="message")
    cmds.connectAttr(root + ".message", node + "." + ROOT_LINK_ATTR, force=True)


def _next_instance_index():
    """Pick the next free instance suffix by inspecting existing roots.
    Cosmetic only -- if a user renamed a root, its numeric suffix may no
    longer be discovered here, which can only cause a duplicate *display*
    number; identity/logic never depends on this number."""
    pattern = re.compile(r"_(\d+)_ROOT$")
    max_idx = 0
    for root in find_all_measure_roots():
        short_name = root.split("|")[-1]
        match = pattern.search(short_name)
        if match:
            try:
                max_idx = max(max_idx, int(match.group(1)))
            except ValueError:
                pass
    return max_idx + 1


# ---------------------------------------------------------------------------
# HIERARCHY / IDENTIFICATION QUERIES (all scene-driven, no Python-side state)
# ---------------------------------------------------------------------------

def find_all_measure_roots():
    """Return every ROOT transform belonging to this tool, found purely via
    the role attribute (works after rename, after script reload, in a fresh
    Maya session -- state lives in the scene, not in a Python variable)."""
    roots = []
    for plug in (cmds.ls("*." + ROLE_ATTR) or []):
        node = plug.split(".")[0]
        if not cmds.objExists(node):
            continue
        try:
            role = cmds.getAttr(plug)
        except Exception:
            continue
        if role == ROOT_ROLE:
            roots.append(node)
    return roots


def find_measure_root_from_node(node):
    """Resolve the measurement-rig ROOT for any node belonging to a rig
    (the root itself, a child at any nesting depth, or a component like
    `node.f[0]`).

    Resolution order:
      1. node itself is a tagged root.
      2. node has a rootLink message connection -> follow it directly to
         root (works regardless of how deep the node sits in the DAG).
      3. fallback: walk up the DAG hierarchy looking for a tagged root
         (covers a rig member whose message link was manually broken but
         is still parented somewhere under the root).
    Returns None if nothing matches (never raises on unrelated scene nodes).
    """
    if not node:
        return None
    obj = node.split(".")[0]
    if not cmds.objExists(obj):
        return None

    if cmds.attributeQuery(ROLE_ATTR, node=obj, exists=True):
        try:
            role = cmds.getAttr(obj + "." + ROLE_ATTR)
        except Exception:
            role = None
        if role == ROOT_ROLE:
            return obj
        if cmds.attributeQuery(ROOT_LINK_ATTR, node=obj, exists=True):
            sources = cmds.listConnections(obj + "." + ROOT_LINK_ATTR,
                                            source=True, destination=False) or []
            for candidate in sources:
                if (cmds.attributeQuery(ROLE_ATTR, node=candidate, exists=True)
                        and cmds.getAttr(candidate + "." + ROLE_ATTR) == ROOT_ROLE):
                    return candidate

    # Fallback: walk up the hierarchy (handles selecting a shape node, or a
    # rig member whose message connection was lost but is still parented
    # under its root).
    long_names = cmds.ls(obj, long=True) or []
    if not long_names:
        return None
    parts = long_names[0].split("|")
    for i in range(len(parts) - 1, 0, -1):
        ancestor = "|".join(parts[:i])
        if not ancestor or not cmds.objExists(ancestor):
            continue
        if cmds.attributeQuery(ROLE_ATTR, node=ancestor, exists=True):
            try:
                if cmds.getAttr(ancestor + "." + ROLE_ATTR) == ROOT_ROLE:
                    return ancestor
            except Exception:
                pass
    return None


def get_rig_children(root):
    """Return {role: node} for a given root, found via message connections
    and double-checked (link really points back at this root) so an
    unrelated .message connection can't be mistaken for a rig member.
    Works no matter how deep a child sits under root (e.g. plus_ctrl is a
    grandchild via ctrl_offset), since the link always goes straight to
    root.message."""
    result = {}
    if not root or not cmds.objExists(root):
        return result
    connected = cmds.listConnections(root + ".message", source=False,
                                      destination=True, plugs=False) or []
    seen = set()
    for node in connected:
        if node in seen or not cmds.objExists(node):
            continue
        seen.add(node)
        if not cmds.attributeQuery(ROOT_LINK_ATTR, node=node, exists=True):
            continue
        link_src = cmds.listConnections(node + "." + ROOT_LINK_ATTR,
                                         source=True, destination=False) or []
        if root not in link_src:
            continue
        if not cmds.attributeQuery(ROLE_ATTR, node=node, exists=True):
            continue
        role = cmds.getAttr(node + "." + ROLE_ATTR)
        if role:
            result[role] = node
    return result


def _find_geo_fallback(root):
    """Used only if the GEO's message link is missing/broken: look for a
    direct child of root carrying a mesh shape."""
    kids = cmds.listRelatives(root, children=True, fullPath=True, type="transform") or []
    for kid in kids:
        shapes = cmds.listRelatives(kid, shapes=True, fullPath=True) or []
        if any(cmds.nodeType(s) == "mesh" for s in shapes):
            return kid
    return None


def get_cylinder_history(root):
    """Return the polyCylinder construction-history node driving this rig's
    GEO, or None if the geometry or its history can no longer be found
    (deleted history, deleted GEO, etc.). This is the single source of
    truth for the current side count -- there is no separate stored value."""
    children = get_rig_children(root)
    geo = children.get(GEO_ROLE)
    if not geo or not cmds.objExists(geo):
        geo = _find_geo_fallback(root)
    if not geo:
        return None
    shapes = cmds.listRelatives(geo, shapes=True, fullPath=True) or []
    mesh_shapes = [s for s in shapes if cmds.nodeType(s) == "mesh"]
    if not mesh_shapes:
        return None
    history = cmds.listHistory(mesh_shapes[0], pruneDagObjects=True) or []
    poly_cyl_nodes = [n for n in history if cmds.nodeType(n) == "polyCylinder"]
    if not poly_cyl_nodes:
        return None
    return poly_cyl_nodes[0]


# ---------------------------------------------------------------------------
# SHARED MATERIALS (lazily created, reused by every rig instance)
# ---------------------------------------------------------------------------

def _ensure_shader(material_name, sg_name, color, transparency=None):
    """Create a shared lambert + shadingEngine pair once, reuse afterward.
    Never creates a duplicate -- every rig instance points at the same
    material node."""
    if cmds.objExists(material_name) and cmds.objExists(sg_name):
        return material_name, sg_name
    mat = material_name if cmds.objExists(material_name) else cmds.shadingNode(
        "lambert", asShader=True, name=material_name)
    try:
        cmds.setAttr(mat + ".color", color[0], color[1], color[2], type="double3")
        if transparency is not None:
            cmds.setAttr(mat + ".transparency",
                         transparency[0], transparency[1], transparency[2],
                         type="double3")
    except Exception:
        pass
    if cmds.objExists(sg_name):
        sg = sg_name
    else:
        sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=sg_name)
    if not cmds.listConnections(mat + ".outColor", destination=True) or \
            sg not in (cmds.listConnections(mat + ".outColor", destination=True) or []):
        try:
            cmds.connectAttr(mat + ".outColor", sg + ".surfaceShader", force=True)
        except Exception:
            pass
    return mat, sg


def _assign_shader(node, material_name, sg_name, color, transparency=None):
    try:
        _mat, sg = _ensure_shader(material_name, sg_name, color, transparency)
        cmds.sets(node, edit=True, forceElement=sg)
    except Exception as exc:
        cmds.warning("by_vlad_chok measure: failed to assign material to %s (%s)" % (node, exc))


def _assign_preview_material(geo):
    """Standard bluish semi-transparent lambert on the measurement cylinder,
    so it visually reads as a measuring/preview aid, not final geometry."""
    _assign_shader(geo, PREVIEW_MATERIAL_NAME, PREVIEW_SG_NAME,
                    PREVIEW_COLOR, PREVIEW_TRANSPARENCY)


def _assign_control_material(node, is_plus):
    if is_plus:
        _assign_shader(node, PLUS_MATERIAL_NAME, PLUS_SG_NAME, PLUS_COLOR)
    else:
        _assign_shader(node, MINUS_MATERIAL_NAME, MINUS_SG_NAME, MINUS_COLOR)


def _kill_shared_materials_if_unused():
    """Delete the tool's shared materials once no measurement rig remains,
    so nothing tool-created is left behind in the scene."""
    if find_all_measure_roots():
        return
    for mat_name, sg_name in _SHARED_SHADER_NAMES:
        for node in (sg_name, mat_name):
            if cmds.objExists(node):
                try:
                    cmds.delete(node)
                except Exception:
                    pass


# ---------------------------------------------------------------------------
# FONT SIZE (see the NOTE above LABEL_COLOR -- this is the only real lever)
# ---------------------------------------------------------------------------

def open_font_preferences():
    """The Maya-documented, guaranteed-correct way to change annotation
    TEXT size: Preferences > Display > Font > Custom Font Size. It is a
    single global setting for the whole session, so it is automatically
    'the same for everyone' -- opens the window, user picks the Font tab."""
    try:
        import maya.mel as mel
        mel.eval("PreferencesWindow;")
    except Exception as exc:
        cmds.warning("by_vlad_chok measure: could not open Preferences window (%s)" % exc)


# ---------------------------------------------------------------------------
# ANNOTATION (LABEL) HELPERS
# ---------------------------------------------------------------------------

def _style_label_shape(ann_shape):
    """displayArrow is a documented annotationShape attribute ('the toggle
    for displaying the line and arrow') -- confirmed via Autodesk's node
    reference AND confirmed live: hiding the leader line only worked once
    _create_label() started re-resolving the shape fresh from the final
    (post-rename) transform name, instead of reusing a shape reference
    captured before cmds.rename() ran on its parent transform -- the old
    reference was going stale (Maya syncing the shape's own default name to
    the renamed transform), so every setAttr here was silently no-opping.

    Color: the legacy index-based override (overrideColor = 17, Maya's
    standard "yellow" palette slot, the same one commonly used for root
    joints) is confirmed live to color the label text yellow. RGB override
    (overrideRGBColors + overrideColorRGB) is confirmed live to make
    annotation text disappear entirely -- do not reintroduce it here."""
    try:
        cmds.setAttr(ann_shape + ".displayArrow", 0)
    except Exception:
        pass
    try:
        cmds.setAttr(ann_shape + ".overrideEnabled", 1)
        cmds.setAttr(ann_shape + ".overrideRGBColors", 0)
        cmds.setAttr(ann_shape + ".overrideColor", LABEL_COLOR_INDEX)
    except Exception:
        pass


def _create_label(parent_node, sides, suffix):
    """Create the annotation for a rig and link it back to root. Also used
    to self-heal a manually-deleted label (see update_label).

    The new annotationShape is found via a before/after diff over
    `cmds.ls(type="annotationShape")` instead of parsing annotate()'s
    return value -- the return value's exact node identity is not reliably
    documented/stable across Maya versions, and mis-resolving it was the
    likely cause of the label silently not appearing."""
    text = LABEL_FORMAT.format(sides=sides)
    existing_shapes = set(cmds.ls(type="annotationShape") or [])
    try:
        cmds.annotate(parent_node, text=text)
    except Exception as exc:
        cmds.warning("by_vlad_chok measure: failed to create label annotation (%s)" % exc)
        return None

    new_shapes = list((set(cmds.ls(type="annotationShape") or [])) - existing_shapes)
    if not new_shapes:
        cmds.warning("by_vlad_chok measure: annotate() ran but no new annotationShape "
                      "node was found -- label not created.")
        return None
    ann_shape = new_shapes[0]

    parents = cmds.listRelatives(ann_shape, parent=True, fullPath=True) or []
    if not parents:
        cmds.warning("by_vlad_chok measure: annotation shape has no transform parent.")
        return None
    transform = parents[0]

    label_name = "%s%s_%s_label" % (PREFIX, BASE_NAME, suffix)
    try:
        transform = cmds.rename(transform, label_name)
    except Exception:
        pass  # non-fatal, keep whatever name Maya gave it

    current_parents = cmds.listRelatives(transform, parent=True) or []
    if not current_parents or current_parents[0] != parent_node:
        try:
            cmds.parent(transform, parent_node)
        except Exception as exc:
            cmds.warning("by_vlad_chok measure: could not parent label under rig (%s)" % exc)

    try:
        cmds.setAttr(transform + ".translateX", 0.0)
        cmds.setAttr(transform + ".translateY", DEFAULT_HEIGHT * 0.5 + LABEL_Y_OFFSET)
        cmds.setAttr(transform + ".translateZ", 0.0)
    except Exception:
        pass

    # Re-resolve the shape fresh from the final transform name instead of
    # reusing `ann_shape` captured before the rename/reparent above -- see
    # the NOTE in _style_label_shape() for why the stale reference is
    # believed to have silently no-opped every setAttr in there.
    current_shapes = cmds.listRelatives(transform, shapes=True, fullPath=True) or []
    current_ann_shapes = [s for s in current_shapes if cmds.nodeType(s) == "annotationShape"]
    if current_ann_shapes:
        _style_label_shape(current_ann_shapes[0])
    else:
        cmds.warning("by_vlad_chok measure: label transform has no annotationShape "
                      "after rename -- styling skipped.")

    root = find_measure_root_from_node(parent_node)
    if root:
        _link_child(root, transform, LABEL_ROLE)
    return transform


def update_label(root):
    """Refresh the viewport label text from the current subdivisionsAxis.
    If the label was deleted by the user, recreate it (self-heal) rather
    than silently doing nothing."""
    history_node = get_cylinder_history(root)
    if not history_node:
        return  # change_sides() already warns about missing history

    try:
        sides = cmds.getAttr(history_node + ".subdivisionsAxis")
    except Exception:
        cmds.warning("by_vlad_chok measure: could not read subdivisionsAxis for label update.")
        return

    children = get_rig_children(root)
    label = children.get(LABEL_ROLE)

    if not label or not cmds.objExists(label):
        short_root = root.split("|")[-1]
        match = re.search(r"_(\d+)_ROOT$", short_root)
        suffix = match.group(1) if match else "01"
        parent_node = children.get(OFFSET_ROLE) or root
        label = _create_label(parent_node, sides, suffix)
        if not label:
            cmds.warning("by_vlad_chok measure: label missing and could not be recreated for %s." % root)
            return

    shapes = cmds.listRelatives(label, shapes=True, fullPath=True) or []
    ann_shapes = [s for s in shapes if cmds.nodeType(s) == "annotationShape"]
    if not ann_shapes:
        cmds.warning("by_vlad_chok measure: label node found but has no annotation shape.")
        return

    text = LABEL_FORMAT.format(sides=sides)
    try:
        cmds.setAttr(ann_shapes[0] + ".text", text, type="string")
    except Exception as exc:
        cmds.warning("by_vlad_chok measure: failed to update label text (%s)" % exc)

    # Defensive re-assert (cheap): keeps an existing label's color/arrow in
    # sync even if it was somehow edited manually.
    _style_label_shape(ann_shapes[0])


# ---------------------------------------------------------------------------
# PLUS / MINUS CONTROLS -- filled poly triangles, not open curves
#
# Open degree-1 NURBS curves are only pickable if the click lands almost
# exactly on the thin line, which read as "unclickable" in the live test.
# Polygon faces are Maya's most reliably clickable, default-selectable
# geometry type -- clicking anywhere inside the triangle selects it.
# ---------------------------------------------------------------------------

def _create_arrow_control(ctrl_offset, root, suffix, kind):
    is_plus = (kind == "plus")
    points = PLUS_TRI_PTS if is_plus else MINUS_TRI_PTS
    name = "%s%s_%s_%s_CTRL" % (PREFIX, BASE_NAME, suffix, kind)

    result = cmds.polyCreateFacet(point=points, name=name)
    crv = result[0]

    # Static UI icon -- no need to keep construction history alive, and
    # keeping it would leave an orphan polyCreateFace node behind on delete.
    cmds.delete(crv, constructionHistory=True)
    cmds.xform(crv, centerPivots=True)

    offset_x = (DEFAULT_RADIUS + CTRL_GAP) * (1.0 if is_plus else -1.0)
    cmds.setAttr(crv + ".translateX", offset_x)
    cmds.setAttr(crv + ".translateY", DEFAULT_HEIGHT * 0.15)
    cmds.setAttr(crv + ".translateZ", 0.0)

    shapes = cmds.listRelatives(crv, shapes=True, fullPath=True) or []
    if shapes:
        try:
            cmds.setAttr(shapes[0] + ".doubleSided", 1)
        except Exception:
            pass
    _assign_control_material(crv, is_plus)

    cmds.parent(crv, ctrl_offset)
    role = PLUS_ROLE if is_plus else MINUS_ROLE
    _link_child(root, crv, role)
    return crv


# ---------------------------------------------------------------------------
# CORE ACTIONS
# ---------------------------------------------------------------------------

def create_measure_cylinder():
    """Build one self-contained measurement rig: ROOT + editable cylinder +
    a ctrl_offset group (plus/minus controls + live label) constrained to
    follow the cylinder's own position/rotation, all under a single root
    transform."""
    index = _next_instance_index()
    suffix = "%02d" % index

    root_name = "%s%s_%s_ROOT" % (PREFIX, BASE_NAME, suffix)
    root = cmds.group(empty=True, name=root_name)
    _tag_role(root, ROOT_ROLE)

    geo_name = "%s%s_%s_GEO" % (PREFIX, BASE_NAME, suffix)
    geo, _history = cmds.polyCylinder(
        radius=DEFAULT_RADIUS,
        height=DEFAULT_HEIGHT,
        subdivisionsAxis=DEFAULT_SIDES,
        subdivisionsHeight=DEFAULT_SUBDIV_HEIGHT,
        subdivisionsCaps=DEFAULT_SUBDIV_CAPS,
        constructionHistory=True,
        name=geo_name,
    )
    cmds.parent(geo, root)
    _link_child(root, geo, GEO_ROLE)
    _assign_preview_material(geo)

    # Single follow mechanism for both controls + the label: one group,
    # constrained once to GEO's translate/rotate (not scale, so scaling the
    # cylinder to fit a limb/sleeve/etc. does not distort the controls or
    # the text). Moving/rotating the cylinder itself now drags everything
    # else with it -- this is the fix for controls "staying behind".
    offset_name = "%s%s_%s_ctrlOffset_GRP" % (PREFIX, BASE_NAME, suffix)
    ctrl_offset = cmds.group(empty=True, name=offset_name)
    cmds.parent(ctrl_offset, root)
    _link_child(root, ctrl_offset, OFFSET_ROLE)

    constraint = cmds.parentConstraint(geo, ctrl_offset, maintainOffset=False)[0]
    try:
        cmds.rename(constraint, "%s%s_%s_followConstraint" % (PREFIX, BASE_NAME, suffix))
    except Exception:
        pass

    _create_arrow_control(ctrl_offset, root, suffix, "plus")
    _create_arrow_control(ctrl_offset, root, suffix, "minus")
    _create_label(ctrl_offset, DEFAULT_SIDES, suffix)

    _ensure_selection_watcher()
    cmds.select(root, replace=True)
    return root


def change_sides(root, delta):
    """Change subdivisionsAxis on the rig's polyCylinder by `delta`, clamped
    to [MIN_SIDES, MAX_SIDES], then refresh the label. Returns the new side
    count, or None if the rig's history could not be found."""
    if not root or not cmds.objExists(root):
        cmds.warning("by_vlad_chok measure: rig root not found, nothing changed.")
        return None

    history_node = get_cylinder_history(root)
    if not history_node:
        cmds.warning(
            "by_vlad_chok measure: construction history for '%s' is missing "
            "(deleted?). Sides can no longer be edited on this rig -- "
            "create a new measure cylinder." % root
        )
        return None

    try:
        current = cmds.getAttr(history_node + ".subdivisionsAxis")
    except Exception:
        cmds.warning("by_vlad_chok measure: could not read subdivisionsAxis on %s." % history_node)
        return None

    new_value = int(current) + int(delta)
    if new_value < MIN_SIDES:
        cmds.warning("by_vlad_chok measure: minimum sides (%d) reached." % MIN_SIDES)
        new_value = MIN_SIDES
    elif new_value > MAX_SIDES:
        cmds.warning("by_vlad_chok measure: maximum sides (%d) reached." % MAX_SIDES)
        new_value = MAX_SIDES

    if new_value != current:
        try:
            cmds.setAttr(history_node + ".subdivisionsAxis", new_value)
        except Exception as exc:
            cmds.warning("by_vlad_chok measure: failed to set subdivisionsAxis (%s)" % exc)
            return None

    update_label(root)
    return new_value


# ---------------------------------------------------------------------------
# DELETE LOGIC
# ---------------------------------------------------------------------------

def delete_measure_rig(root):
    """Delete one full rig (root + all its tagged children + the polyCylinder
    history node), and nothing else."""
    if not root or not cmds.objExists(root):
        return
    nodes_to_delete = {root}

    children = get_rig_children(root)
    for node in children.values():
        if node and cmds.objExists(node):
            nodes_to_delete.add(node)

    history_node = get_cylinder_history(root)
    if history_node and cmds.objExists(history_node):
        nodes_to_delete.add(history_node)

    cmds.delete(list(nodes_to_delete))


def delete_selected_measure():
    """Delete the full rig(s) implied by the current selection. Any node
    from a rig (root or child, at any nesting depth) resolves to and
    deletes the whole rig. Selections that are not part of any rig are left
    completely untouched."""
    selection = cmds.ls(selection=True) or []
    if not selection:
        cmds.warning("by_vlad_chok measure: nothing selected.")
        return

    roots = set()
    for node in selection:
        root = find_measure_root_from_node(node)
        if root:
            roots.add(root)

    if not roots:
        cmds.warning("by_vlad_chok measure: selection does not contain a measurement rig.")
        return

    for root in roots:
        delete_measure_rig(root)

    if not find_all_measure_roots():
        _kill_selection_watcher()
        _kill_shared_materials_if_unused()


def delete_all_measures():
    """Delete every measurement rig in the scene, identified strictly by the
    tool's own role attribute -- never a blind name wildcard, so it can
    never touch user geometry."""
    roots = find_all_measure_roots()
    if not roots:
        cmds.warning("by_vlad_chok measure: no measurement rigs found in the scene.")
        return

    for root in roots:
        delete_measure_rig(root)

    _kill_selection_watcher()
    _kill_shared_materials_if_unused()


# ---------------------------------------------------------------------------
# VIEWPORT INTERACTION: plus/minus controls as "click to select == press"
#
# See the accompanying write-up for why this mechanism (SelectionChanged
# scriptJob + auto-deselect) was chosen over a custom draggerContext/
# selectFromScreen click handler.
# ---------------------------------------------------------------------------

def _by_vlad_chok_measure_on_selection_changed():
    """scriptJob callback (registered by name-string re-import, so it always
    calls the *current* code after a reload -- see _ensure_selection_watcher).
    Treats selecting a plus/minus control as a button press."""
    if _STATE.get("busy"):
        return

    selection = cmds.ls(selection=True) or []
    if not selection:
        return

    actions = []
    for node in selection:
        obj = node.split(".")[0]
        if not cmds.objExists(obj):
            continue
        if not cmds.attributeQuery(ROLE_ATTR, node=obj, exists=True):
            continue
        try:
            role = cmds.getAttr(obj + "." + ROLE_ATTR)
        except Exception:
            continue
        if role not in (PLUS_ROLE, MINUS_ROLE):
            continue
        root = find_measure_root_from_node(obj)
        if not root:
            continue
        actions.append((root, 1 if role == PLUS_ROLE else -1))

    if not actions:
        return

    _STATE["busy"] = True
    try:
        for root, delta in actions:
            change_sides(root, delta)
    finally:
        cmds.evalDeferred(_clear_click_selection_deferred, lowestPriority=True)


def _clear_click_selection_deferred(*_args):
    """Deselect the clicked control after Maya's own selection-changed queue
    has settled, so the click reads as a momentary 'press' rather than a
    persistent selection, and so the *next* click on the same control still
    registers as a fresh SelectionChanged event."""
    try:
        cmds.select(clear=True)
    finally:
        _STATE["busy"] = False


def _selection_watcher_callback_string():
    return "import %s as _by_vlad_chok_mct; _by_vlad_chok_mct.%s()" % (
        __name__, _JOB_FUNC_NAME
    )


def _ensure_selection_watcher():
    """Register the SelectionChanged scriptJob once per Maya session, if not
    already registered. Detected via the job list itself (not a Python
    variable), so this is safe to call repeatedly, after a script reload,
    and from multiple show_ui() calls."""
    try:
        existing_jobs = cmds.scriptJob(listJobs=True) or []
    except Exception:
        existing_jobs = []
    for entry in existing_jobs:
        if _JOB_FUNC_NAME in entry:
            return
    cmds.scriptJob(event=["SelectionChanged", _selection_watcher_callback_string()],
                    protected=True)


def _kill_selection_watcher():
    """Remove the tool's scriptJob. Called once no measurement rigs remain
    in the scene, so no orphan callback is left behind after Delete All /
    the last Delete Selected."""
    try:
        existing_jobs = cmds.scriptJob(listJobs=True) or []
    except Exception:
        return
    for entry in existing_jobs:
        if _JOB_FUNC_NAME in entry:
            try:
                job_id = int(entry.split(":", 1)[0].strip())
                cmds.scriptJob(kill=job_id, force=True)
            except Exception:
                pass


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

def show_ui():
    """Minimal Maya window: Create / Delete Selected / Delete All, plus a
    shortcut to Maya's own Font preferences -- the one real, confirmed
    lever for annotation text size (see the NOTE above LABEL_COLOR)."""
    if cmds.window(WINDOW_NAME, exists=True):
        cmds.deleteUI(WINDOW_NAME)

    window = cmds.window(WINDOW_NAME, title="by_vlad_chok - Measure Cylinder",
                          sizeable=False, widthHeight=(280, 180))
    cmds.columnLayout(adjustableColumn=True, rowSpacing=6)
    cmds.separator(height=4, style="none")
    cmds.button(label="Create Measure Cylinder", height=32,
                command=lambda *_a: create_measure_cylinder())
    cmds.button(label="Delete Selected Measure", height=26,
                command=lambda *_a: delete_selected_measure())
    cmds.button(label="Delete All Measures", height=26,
                command=lambda *_a: delete_all_measures())
    cmds.separator(height=10, style="in")
    cmds.button(label="Font Preferences... (text size, all rigs)", height=26,
                command=lambda *_a: open_font_preferences())
    cmds.separator(height=4, style="none")
    cmds.showWindow(window)

    _ensure_selection_watcher()
    return window
