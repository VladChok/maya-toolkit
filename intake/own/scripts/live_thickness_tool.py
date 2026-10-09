# -*- coding: utf-8 -*-
"""Editable source mesh with an unselectable live-thickness preview for Maya."""
from __future__ import print_function
import maya.cmds as cmds

WINDOW = "vladLiveThicknessWindow"
ATTR_PREVIEW = "vladLiveThicknessPreview"
ATTR_SOURCE = "vladLiveThicknessSource"
ATTR_MOVE = "vladLiveThicknessMove"
ATTR_EXTRUDE = "vladLiveThicknessExtrude"
ATTR_GEOMETRY = "vladLiveThicknessGeometry"
ATTR_WHOLE_MESH = "vladLiveThicknessWholeMesh"
ATTR_OLD_OVERRIDE = "vladLiveOldOverrideEnabled"
ATTR_OLD_SHADING = "vladLiveOldOverrideShading"
MODES = ("inside", "center", "outside")
STATE = {"mode": "center"}
UI_THICKNESS = "vlt_thickness"
UI_DIVISIONS = "vlt_divisions"
UI_KEEP = "vlt_keep_together"
UI_STATUS = "vlt_status"


def _short(node):
    return node.rsplit("|", 1)[-1].rsplit(":", 1)[-1]


def _mesh_shape(transform):
    shapes = cmds.listRelatives(transform, shapes=True, noIntermediate=True,
                                fullPath=True, type="mesh") or []
    return shapes[0] if shapes else None


def _ensure_attr(node, attr, kind="message", default=None):
    if not cmds.attributeQuery(attr, node=node, exists=True):
        if kind == "message":
            cmds.addAttr(node, longName=attr, attributeType="message")
        else:
            cmds.addAttr(node, longName=attr, attributeType=kind,
                         defaultValue=default)
    return node + "." + attr


def _message_target(node, attr, node_type=None):
    if not cmds.objExists(node) or not cmds.attributeQuery(
            attr, node=node, exists=True):
        return None
    nodes = cmds.listConnections(node + "." + attr, source=True,
                                 destination=False, type=node_type) or []
    return nodes[0] if nodes else None


def _link(source_node, target_node, target_attr):
    plug = _ensure_attr(target_node, target_attr)
    old = cmds.listConnections(plug, source=True, destination=False,
                               plugs=True) or []
    for old_plug in old:
        try:
            cmds.disconnectAttr(old_plug, plug)
        except Exception:
            pass
    cmds.connectAttr(source_node + ".message", plug, force=True)


def _source_for(transform):
    source = _message_target(transform, ATTR_SOURCE, "transform")
    return source if source and cmds.objExists(source) else transform


def _preview_for(source):
    preview = _message_target(source, ATTR_PREVIEW, "transform")
    return preview if preview and cmds.objExists(preview) else None


def _nodes(preview):
    if not preview:
        return None, None
    return (_message_target(preview, ATTR_MOVE, "polyMoveFace"),
            _message_target(preview, ATTR_EXTRUDE, "polyExtrudeFace"))


def _selected_sources():
    selection = cmds.ls(selection=True, long=True, flatten=True) or []
    result, seen = [], set()
    for item in selection:
        node = item.split(".", 1)[0]
        if not cmds.objExists(node):
            continue
        if cmds.nodeType(node) == "mesh":
            candidates = cmds.listRelatives(
                node, parent=True, fullPath=True) or []
        elif cmds.nodeType(node) == "transform":
            if _mesh_shape(node):
                candidates = [node]
            else:
                candidates = []
                for shape in cmds.listRelatives(
                        node, allDescendents=True, fullPath=True,
                        type="mesh") or []:
                    if not cmds.getAttr(shape + ".intermediateObject"):
                        candidates += cmds.listRelatives(
                            shape, parent=True, fullPath=True) or []
        else:
            candidates = []
        for candidate in candidates:
            source = _source_for(candidate)
            source = (cmds.ls(source, long=True) or [source])[0]
            if source not in seen:
                seen.add(source)
                result.append(source)
    return result


def _selected_faces():
    raw = cmds.ls(selection=True, long=True, flatten=True) or []
    faces = cmds.filterExpand(raw, selectionMask=34, expand=True) or []
    result = {}
    if faces:
        for face in faces:
            node, component = face.split(".", 1)
            if cmds.nodeType(node) == "mesh":
                parents = cmds.listRelatives(
                    node, parent=True, fullPath=True) or []
                if not parents:
                    continue
                node = parents[0]
            source = _source_for(node)
            entry = result.setdefault(
                source, {"components": [], "whole_mesh": False})
            entry["components"].append(component)
        return result
    for source in _selected_sources():
        count = cmds.polyEvaluate(source, face=True)
        if count:
            # f[*] is a complete component and is evaluated against the
            # current input topology.  A numeric f[0:N] range becomes stale
            # as soon as an edge loop creates more faces.
            result[source] = {
                "components": ["f[*]"],
                "whole_mesh": True,
            }
    return result


def _set_input_components(node, components):
    """Set a history node's component list without expanding wildcards."""
    cmds.setAttr(node + ".inputComponents", len(components), *components,
                 type="componentList")


def _pre_move(thickness, mode):
    return -thickness if mode == "inside" else (
        -thickness * 0.5 if mode == "center" else 0.0)


def _read_ui():
    return {
        "thickness": max(cmds.floatField(
            UI_THICKNESS, query=True, value=True), 0.0001),
        "divisions": max(cmds.intField(
            UI_DIVISIONS, query=True, value=True), 1),
        "keep": cmds.checkBox(UI_KEEP, query=True, value=True),
        "mode": STATE["mode"],
    }


def _set_status(text, color=(0.32, 0.32, 0.32)):
    if cmds.control(UI_STATUS, exists=True):
        cmds.text(UI_STATUS, edit=True, label=text, backgroundColor=color)


def _configure_nodes(move_node, extrude_node, settings):
    thickness = settings["thickness"]
    cmds.setAttr(move_node + ".localTranslateZ",
                 _pre_move(thickness, settings["mode"]))
    cmds.setAttr(extrude_node + ".localTranslateZ", thickness)
    cmds.setAttr(extrude_node + ".divisions", settings["divisions"])
    cmds.setAttr(extrude_node + ".keepFacesTogether", int(settings["keep"]))


def _store_source_display(source):
    shape = _mesh_shape(source)
    if not shape:
        return
    _ensure_attr(source, ATTR_OLD_OVERRIDE, "bool", False)
    _ensure_attr(source, ATTR_OLD_SHADING, "bool", True)
    cmds.setAttr(source + "." + ATTR_OLD_OVERRIDE,
                 cmds.getAttr(shape + ".overrideEnabled"))
    cmds.setAttr(source + "." + ATTR_OLD_SHADING,
                 cmds.getAttr(shape + ".overrideShading"))
    cmds.setAttr(shape + ".overrideEnabled", 1)
    cmds.setAttr(shape + ".overrideShading", 0)


def _restore_source_display(source):
    shape = _mesh_shape(source)
    if not shape:
        return
    enabled = cmds.getAttr(source + "." + ATTR_OLD_OVERRIDE) if (
        cmds.attributeQuery(ATTR_OLD_OVERRIDE, node=source, exists=True)) else 0
    shading = cmds.getAttr(source + "." + ATTR_OLD_SHADING) if (
        cmds.attributeQuery(ATTR_OLD_SHADING, node=source, exists=True)) else 1
    cmds.setAttr(shape + ".overrideEnabled", enabled)
    cmds.setAttr(shape + ".overrideShading", shading)


def _remove_legacy_nodes(source):
    move = _message_target(source, ATTR_MOVE, "polyMoveFace")
    extrude = _message_target(source, ATTR_EXTRUDE, "polyExtrudeFace")
    nodes = [n for n in (extrude, move) if n and cmds.objExists(n)]
    if nodes:
        cmds.delete(nodes)


def _make_preview(source, components, settings, whole_mesh=False):
    _remove_legacy_nodes(source)
    preview = cmds.duplicate(
        source, returnRootsOnly=True,
        name=_short(source) + "_THICKNESS_PREVIEW#")[0]
    cmds.delete(preview, constructionHistory=True)
    # The source worldMesh already contains every parent/object transform.
    # Keep the preview at world identity so object/group scale cannot multiply
    # the requested thickness.
    parents = cmds.listRelatives(preview, parent=True, fullPath=True) or []
    if parents:
        preview = cmds.parent(preview, world=True)[0]
    cmds.setAttr(preview + ".translate", 0, 0, 0)
    cmds.setAttr(preview + ".rotate", 0, 0, 0)
    cmds.setAttr(preview + ".scale", 1, 1, 1)
    source_shape = _mesh_shape(source)
    preview_shape = _mesh_shape(preview)
    world_geometry = cmds.createNode(
        "transformGeometry", name=_short(source) + "_liveThickness_world#")
    cmds.connectAttr(source_shape + ".outMesh",
                     world_geometry + ".inputGeometry", force=True)
    cmds.connectAttr(source + ".worldMatrix[0]",
                     world_geometry + ".transform", force=True)
    cmds.connectAttr(world_geometry + ".outputGeometry",
                     preview_shape + ".inMesh", force=True)
    preview_faces = [preview + "." + component for component in components]
    move_node = cmds.polyMoveFacet(
        preview_faces,
        localTranslateZ=_pre_move(settings["thickness"], settings["mode"]),
        constructionHistory=True)[0]
    extrude_node = cmds.polyExtrudeFacet(
        preview_faces, localTranslateZ=settings["thickness"],
        divisions=settings["divisions"], keepFacesTogether=settings["keep"],
        constructionHistory=True)[0]
    move_node = cmds.rename(
        move_node, _short(source) + "_liveThickness_move#")
    extrude_node = cmds.rename(
        extrude_node, _short(source) + "_liveThickness_extrude#")
    # polyMoveFacet/polyExtrudeFacet can expand f[*] to the current numeric
    # range while constructing the nodes.  Put the complete component back
    # explicitly so future topology additions are included automatically.
    if whole_mesh:
        _set_input_components(move_node, ["f[*]"])
        _set_input_components(extrude_node, ["f[*]"])
    _link(preview, source, ATTR_PREVIEW)
    _link(source, preview, ATTR_SOURCE)
    _link(move_node, preview, ATTR_MOVE)
    _link(extrude_node, preview, ATTR_EXTRUDE)
    _link(world_geometry, preview, ATTR_GEOMETRY)
    _ensure_attr(preview, ATTR_WHOLE_MESH, "bool", whole_mesh)
    cmds.setAttr(preview + "." + ATTR_WHOLE_MESH, whole_mesh)
    _configure_nodes(move_node, extrude_node, settings)
    _store_source_display(source)
    cmds.setAttr(preview_shape + ".overrideEnabled", 1)
    cmds.setAttr(preview_shape + ".overrideDisplayType", 2)
    cmds.setAttr(preview_shape + ".overrideShading", 1)
    return preview


def create_or_update(*_):
    face_map = _selected_faces()
    if not face_map:
        cmds.warning("Live Thickness: select a polygon object or polygon faces.")
        return
    settings = _read_ui()
    originals = cmds.ls(selection=True, long=True, flatten=True) or []
    created = updated = 0
    cmds.undoInfo(openChunk=True, chunkName="Live Thickness Create Update")
    try:
        for source, face_data in face_map.items():
            components = face_data["components"]
            whole_mesh = face_data["whole_mesh"]
            preview = _preview_for(source)
            # Rebuild previews made by the previous local-space version.
            preview_parent = (cmds.listRelatives(
                preview, parent=True, fullPath=True) or []) if preview else []
            has_world_geometry = (
                _message_target(preview, ATTR_GEOMETRY, "transformGeometry")
                if preview else None)
            if preview and (preview_parent or not has_world_geometry):
                cmds.delete(preview)
                preview = None
            move, extrude = _nodes(preview)
            if preview and move and extrude:
                if whole_mesh:
                    _set_input_components(move, ["f[*]"])
                    _set_input_components(extrude, ["f[*]"])
                _ensure_attr(preview, ATTR_WHOLE_MESH, "bool", whole_mesh)
                cmds.setAttr(preview + "." + ATTR_WHOLE_MESH, whole_mesh)
                _configure_nodes(move, extrude, settings)
                updated += 1
            else:
                if preview:
                    cmds.delete(preview)
                _make_preview(source, components, settings, whole_mesh)
                created += 1
    finally:
        if originals:
            cmds.select(originals, replace=True)
        cmds.undoInfo(closeChunk=True)
    _set_status("Created: {}   Updated: {}".format(
        created, updated), (0.31, 0.46, 0.32))
    cmds.refresh(force=True)


def update_selected(*_):
    settings = _read_ui()
    updated = 0
    cmds.undoInfo(openChunk=True, chunkName="Live Thickness Update")
    try:
        for source in _selected_sources():
            move, extrude = _nodes(_preview_for(source))
            if move and extrude:
                _configure_nodes(move, extrude, settings)
                updated += 1
    finally:
        cmds.undoInfo(closeChunk=True)
    if updated:
        _set_status("Updated: {}".format(updated), (0.31, 0.46, 0.32))
        cmds.refresh(force=True)


def load_from_selected(*_):
    for source in _selected_sources():
        move, extrude = _nodes(_preview_for(source))
        if not (move and extrude):
            continue
        thickness = abs(cmds.getAttr(extrude + ".localTranslateZ"))
        pre_move = cmds.getAttr(move + ".localTranslateZ")
        if abs(pre_move + thickness) < 1e-5:
            mode = "inside"
        elif abs(pre_move + thickness * 0.5) < 1e-5:
            mode = "center"
        else:
            mode = "outside"
        cmds.floatField(UI_THICKNESS, edit=True, value=thickness)
        cmds.intField(UI_DIVISIONS, edit=True,
                      value=cmds.getAttr(extrude + ".divisions"))
        cmds.checkBox(UI_KEEP, edit=True, value=bool(
            cmds.getAttr(extrude + ".keepFacesTogether")))
        _select_mode(mode)
        _set_status("Loaded: {}".format(
            _short(source)), (0.31, 0.46, 0.32))
        return
    cmds.warning("Live Thickness: selected meshes have no thickness preview.")


def select_source(*_):
    sources = _selected_sources()
    if sources:
        cmds.select(sources, replace=True)


def remove(*_):
    sources = _selected_sources()
    removed = 0
    cmds.undoInfo(openChunk=True, chunkName="Remove Live Thickness")
    try:
        for source in sources:
            preview = _preview_for(source)
            if preview:
                cmds.delete(preview)
                _restore_source_display(source)
                removed += 1
    finally:
        cmds.undoInfo(closeChunk=True)
    if not removed:
        cmds.warning("Live Thickness: nothing to remove on selected meshes.")
        return
    cmds.select(sources, replace=True)
    _set_status("Removed from: {}".format(
        removed), (0.48, 0.31, 0.25))


def apply(*_):
    sources = _selected_sources()
    targets = [(s, _preview_for(s)) for s in sources]
    targets = [(s, p) for s, p in targets if p]
    if not targets:
        cmds.warning("Live Thickness: selected meshes have no thickness preview.")
        return
    results = []
    cmds.undoInfo(openChunk=True, chunkName="Apply Live Thickness")
    try:
        for source, preview in targets:
            old_name = _short(source)
            parent = cmds.listRelatives(
                source, parent=True, fullPath=True) or []
            final = cmds.duplicate(
                preview, returnRootsOnly=True, name=old_name + "_baked#")[0]
            cmds.delete(final, constructionHistory=True)
            if parent:
                final = cmds.parent(final, parent[0])[0]
            final_shape = _mesh_shape(final)
            cmds.setAttr(final_shape + ".overrideEnabled", 0)
            cmds.setAttr(final_shape + ".overrideDisplayType", 0)
            cmds.setAttr(final_shape + ".overrideShading", 1)
            cmds.delete(source)
            results.append(cmds.rename(final, old_name))
    finally:
        cmds.undoInfo(closeChunk=True)
    cmds.select(results, replace=True)
    _set_status("Applied to: {}".format(
        len(results)), (0.31, 0.46, 0.32))


def _select_mode(mode, *_):
    STATE["mode"] = mode
    for item in MODES:
        control = "vlt_mode_" + item
        if cmds.control(control, exists=True):
            color = ((0.58, 0.58, 0.58) if item == mode
                     else (0.25, 0.25, 0.25))
            cmds.button(control, edit=True, backgroundColor=color)


def _live_update(*_):
    update_selected()


def show():
    if cmds.window(WINDOW, exists=True):
        cmds.deleteUI(WINDOW)
    cmds.window(WINDOW, title="Live Thickness", sizeable=True,
                widthHeight=(370, 365))
    cmds.columnLayout(adjustableColumn=True, rowSpacing=4,
                      columnOffset=("both", 12))
    cmds.text(label="LIVE THICKNESS", align="center", height=22)
    cmds.text(label="Edit the wire source; solid preview is unselectable.",
              align="left")
    cmds.separator(style="in", height=5)
    cmds.rowLayout(numberOfColumns=2, columnWidth2=(120, 210),
                   adjustableColumn=2)
    cmds.text(label="Thickness", align="left")
    cmds.floatField(UI_THICKNESS, value=0.1, precision=4, minValue=0.0001,
                    changeCommand=_live_update)
    cmds.setParent("..")
    cmds.rowLayout(numberOfColumns=2, columnWidth2=(120, 210),
                   adjustableColumn=2)
    cmds.text(label="Divisions", align="left")
    cmds.intField(UI_DIVISIONS, value=1, minValue=1,
                  changeCommand=_live_update)
    cmds.setParent("..")
    cmds.checkBox(UI_KEEP, label="Keep Faces Together", value=True,
                  changeCommand=_live_update)
    cmds.rowLayout(numberOfColumns=3)
    for mode in MODES:
        cmds.button("vlt_mode_" + mode, label=mode.upper(), width=110,
                    height=30, command=lambda *args, _mode=mode:
                    (_select_mode(_mode), _live_update()))
    cmds.setParent("..")
    _select_mode("center")
    cmds.separator(style="in", height=5)
    cmds.button(label="CREATE / UPDATE PREVIEW", height=34,
                command=create_or_update)
    cmds.rowLayout(numberOfColumns=2, columnWidth2=(168, 168))
    cmds.button(label="REMOVE THICKNESS", height=32, command=remove,
                backgroundColor=(0.45, 0.29, 0.24))
    cmds.button(label="APPLY / BAKE", height=32, command=apply,
                backgroundColor=(0.30, 0.43, 0.31))
    cmds.setParent("..")
    cmds.rowLayout(numberOfColumns=2, columnWidth2=(168, 168))
    cmds.button(label="LOAD SETTINGS", height=27,
                command=load_from_selected)
    cmds.button(label="SELECT SOURCE", height=27, command=select_source)
    cmds.setParent("..")
    cmds.text(UI_STATUS, label="Ready", align="center", height=21,
              backgroundColor=(0.32, 0.32, 0.32))
    cmds.showWindow(WINDOW)


if __name__ == "__main__":
    show()
