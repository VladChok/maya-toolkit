from maya import cmds, mel
from maya.api import OpenMaya as api

def stack_cases(window, report, near):
    def read(names):
        return cmds.polyEditUV([name + ".map[*]" for name in names], query=True)

    def fixed_data(names):
        result = []
        for name in names:
            listing = api.MSelectionList()
            listing.add(cmds.listRelatives(name, shapes=True, noIntermediate=True, fullPath=True)[0])
            mesh = api.MFnMesh(listing.getDagPath(0))
            result.append((
                tuple(tuple(point) for point in mesh.getPoints()),
                tuple(tuple(normal) for normal in mesh.getNormals()),
                tuple(cmds.listConnections(name + ".instObjGroups", type="shadingEngine") or []),
                tuple(tuple(array) for array in mesh.getUVs("qa_other")),
                tuple(tuple(array) for array in mesh.getAssignedUVs("qa_other")),
            ))
        return result

    def fixture(case):
        a = cmds.polyPlane(sx=2, sy=1, ch=False)[0]
        b = cmds.polyPlane(sx=1, sy=3, ch=False)[0] if case == "incompatible" else cmds.duplicate(a)[0]
        for name in (a,b):
            cmds.polyUVSet(name, copy=True, uvSet="map1", newUVSet="qa_other")
            cmds.polyUVSet(name, currentUVSet=True, uvSet="map1")
        shader = cmds.shadingNode("lambert", asShader=True)
        sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True)
        cmds.connectAttr(shader + ".outColor", sg + ".surfaceShader")
        cmds.sets(b, e=True, forceElement=sg)
        if case == "mirrored":
            cmds.polyEditUV(b+".map[*]", scaleU=-1, scaleV=1, pivotU=.5, pivotV=.5)
        cmds.polyEditUV(a+".map[*]", angle=25, pivotU=.5, pivotV=.5)
        cmds.polyEditUV(b+".map[*]", angle=-18, pivotU=.5, pivotV=.5)
        cmds.polyEditUV(b+".map[*]", u=2, v=1)
        return a,b

    def select(names):
        cmds.selectMode(component=True)
        cmds.selectType(polymeshUV=True)
        cmds.select([name + ".map[*]" for name in names])

    for case in ("identical", "mirrored", "incompatible"):
        cmds.selectMode(object=True)
        native = fixture(case)
        candidate = fixture(case)
        baseline = read(candidate)
        invariants = fixed_data(candidate)
        select(native)
        mel.eval("uvTkDoStackAndOrient;")
        expected = read(native)
        select(candidate)
        window.stack_orient_btn.click()
        actual = read(candidate)
        safe = fixed_data(candidate) == invariants
        cmds.undo()
        undo = near(read(candidate), baseline)
        cmds.redo()
        redo = near(read(candidate), actual)
        report(("stack fixture", case, {"native_parity": near(expected, actual), "uv_changed": not near(actual, baseline),
                                        "geometry_normals_materials_other_uv": safe, "undo": undo, "redo": redo}))
