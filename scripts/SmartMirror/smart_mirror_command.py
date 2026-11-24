"""Undoable scene transaction for Smart Mirror."""
import json
from maya import cmds
from maya.api import OpenMaya as om
from SmartMirror.engine import Plane, build, mesh_path, write_colors, write_uvs
from SmartMirror.seam import projected


def maya_useNewAPI():
    pass


class SmartMirrorCommand(om.MPxCommand):
    def isUndoable(self):
        return True

    def doIt(self, arguments):
        name, origin, normal, flip, weld, *options = json.loads(arguments.asString(0))
        vertices = options[0] if options else None
        plane = Plane(om.MPoint(*origin), om.MVector(*normal), flip)
        source = mesh_path(name)
        self.data, self.materials, self.groups, self.uv_sets, self.uv_values, self.colors = build(
            source, plane, weld, projected(source, plane, vertices) if vertices else None,
            validate_seam=bool(vertices))
        source.pop()
        fn = om.MFnTransform(source)
        if cmds.listRelatives(source.fullPathName(), children=True, type="transform"):
            raise ValueError("Use a leaf mesh transform. Hiding this source would also hide children.")
        visibility = fn.findPlug("visibility", False)
        if visibility.isLocked or visibility.isDestination:
            raise ValueError("The source visibility is locked or driven. Make a modeling copy first.")
        self.previous = om.MGlobal.getActiveSelectionList()
        self.transform = fn.transformation()
        self.dag = om.MDagModifier()
        parent = fn.parent(0)
        self.target = self.dag.createNode("transform", parent if source.length() > 1 else om.MObject.kNullObj)
        self.dag.renameNode(self.target, fn.name().split(":")[-1] + "_SmartMirror")
        self.visibility = om.MDGModifier()
        self.visibility.newPlugValueBool(visibility, False)
        self.removal = None
        self.redoIt()

    def redoIt(self):
        if self.removal is not None:
            self.removal.undoIt()
            self.visibility.doIt()
            self.select_target()
            return
        self.dag.doIt()
        try:
            om.MFnTransform(self.target).setTransformation(self.transform)
            shape = om.MFnMesh().copy(self.data,self.target)
            path = om.MDagPath.getAPathTo(shape)
            output_mesh = om.MFnMesh(path)
            write_uvs(output_mesh, self.uv_sets, self.uv_values)
            write_colors(output_mesh, self.colors)
            faces_by_material = {}
            for face, index in enumerate(self.groups):
                material = self.materials[index] if index >= 0 else "initialShadingGroup"
                faces_by_material.setdefault(material, []).append(face)
            for material, faces in faces_by_material.items():
                shader_set = om.MSelectionList().add(material).getDependNode(0)
                component_fn = om.MFnSingleIndexedComponent()
                component = component_fn.create(om.MFn.kMeshPolygonComponent)
                component_fn.addElements(faces)
                members = om.MSelectionList().add((path, component))
                om.MFnSet(shader_set).addMembers(members)
            self.visibility.doIt()
        except Exception:
            self.dag.undoIt()
            raise
        self.select_target()

    def select_target(self):
        target = om.MDagPath.getAPathTo(self.target).fullPathName()
        om.MGlobal.setActiveSelectionList(om.MSelectionList().add(target))
        self.setResult(target)

    def undoIt(self):
        if self.removal is None:
            self.removal = om.MDagModifier()
            self.removal.deleteNode(self.target)
        self.removal.doIt()
        self.visibility.undoIt()
        om.MGlobal.setActiveSelectionList(self.previous)


def initializePlugin(obj):
    om.MFnPlugin(obj, "CLEAR", "0.8", "Any").registerCommand(
        "clearSmartMirror", SmartMirrorCommand)


def uninitializePlugin(obj):
    om.MFnPlugin(obj).deregisterCommand("clearSmartMirror")





