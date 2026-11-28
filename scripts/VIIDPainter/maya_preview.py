"""Temporary Maya color-set display with restoration before save and close."""

from contextlib import contextmanager

from maya import cmds
from maya.api import OpenMaya as om

from .maya_scene import COLOR_SET, dag_path


@contextmanager
def display_only():
    modified = cmds.file(query=True, modified=True)
    undo = cmds.undoInfo(query=True, state=True)
    if undo:
        cmds.undoInfo(stateWithoutFlush=False)
    try:
        yield
    finally:
        if undo:
            cmds.undoInfo(stateWithoutFlush=True)
        if not modified:
            cmds.file(modified=False)


class Preview:
    def __init__(self):
        self.before = {}

    def show(self, shapes):
        with display_only():
            for shape in shapes:
                path = dag_path(shape)
                mesh = om.MFnMesh(path)
                if mesh.isInstanced() or cmds.referenceQuery(shape, isNodeReferenced=True):
                    continue
                uid = cmds.ls(shape, uuid=True)[0]
                if uid in self.before or COLOR_SET not in mesh.getColorSetNames():
                    continue
                attr = shape + ".displayColors"
                if not cmds.getAttr(attr, settable=True):
                    continue
                self.before[uid] = (om.MObjectHandle(path.node()), mesh.currentColorSetName(),
                                    cmds.getAttr(attr))
                if mesh.currentColorSetName() != COLOR_SET:
                    cmds.polyColorSet(shape, currentColorSet=True, colorSet=COLOR_SET)
                cmds.setAttr(attr, True)

    def restore(self):
        if not self.before:
            return
        with display_only():
            for handle, previous_set, previous_display in self.before.values():
                if not (handle.isAlive() and handle.isValid()):
                    continue
                path = om.MDagPath.getAPathTo(handle.object())
                mesh = om.MFnMesh(path)
                shape = path.fullPathName()
                if mesh.currentColorSetName() == COLOR_SET and previous_set in mesh.getColorSetNames():
                    if previous_set != COLOR_SET:
                        cmds.polyColorSet(shape, currentColorSet=True, colorSet=previous_set)
                attr = shape + ".displayColors"
                if not previous_display and cmds.getAttr(attr, settable=True):
                    cmds.setAttr(attr, False)
        self.before.clear()
