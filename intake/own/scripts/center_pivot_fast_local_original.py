# -*- coding: utf-8 -*-
"""Instant Center Pivot command for Maya shelf buttons and hotkeys."""

from __future__ import print_function

import maya.cmds as cmds


def _selected_transforms():
    """Resolve objects, components, shapes and groups to unique transforms."""
    selection = cmds.ls(selection=True, long=True, flatten=True) or []
    transforms = []
    seen = set()

    def add(node):
        if not node or not cmds.objExists(node):
            return
        node_type = cmds.nodeType(node)
        if node_type != "transform":
            parents = cmds.listRelatives(node, parent=True, fullPath=True) or []
            if not parents:
                return
            node = parents[0]
        node = (cmds.ls(node, long=True) or [node])[0]
        if node not in seen:
            seen.add(node)
            transforms.append(node)

    for item in selection:
        base = item.split(".", 1)[0]
        add(base)

        # If a group is selected, center pivots of mesh transforms below it.
        if cmds.objExists(base) and cmds.nodeType(base) == "transform":
            shapes = cmds.listRelatives(
                base,
                allDescendents=True,
                fullPath=True,
                type="mesh",
                noIntermediate=True,
            ) or []
            for shape in shapes:
                add(shape)

    return transforms


def run():
    """Center pivots of the current selection immediately."""
    original_selection = cmds.ls(selection=True, long=True, flatten=True) or []
    transforms = _selected_transforms()
    if not transforms:
        cmds.warning("Center Pivot: select an object, component, or group.")
        return []

    cmds.undoInfo(openChunk=True, chunkName="Center Pivot Fast")
    try:
        for node in transforms:
            cmds.xform(node, centerPivots=True)
    finally:
        if original_selection:
            cmds.select(original_selection, replace=True)
        else:
            cmds.select(clear=True)
        cmds.undoInfo(closeChunk=True)

    cmds.inViewMessage(
        assistMessage="Center Pivot: <hl>{}</hl> object(s)".format(
            len(transforms)
        ),
        position="topCenter",
        fade=True,
    )
    return transforms


if __name__ == "__main__":
    run()
