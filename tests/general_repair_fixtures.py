"""Create disposable FBXs from primitives and custom triangles in a new mayapy process."""
import sys
from pathlib import Path


def generate(out):
    import maya.api.OpenMaya as om
    import maya.cmds as cmds
    from PIL import Image
    cmds.loadPlugin("fbxmaya", quiet=True)

    def export(name):
        path = out/(name+".fbx")
        if path.exists():
            raise FileExistsError(path)
        cmds.file(str(path), type="FBX export", exportAll=True, force=False)
        cmds.file(new=True, force=True)

    node = cmds.polyCube(name="pCube47", constructionHistory=False)[0]
    cmds.move(4, 2, 0, node+".vtx[*]", relative=True, objectSpace=True)
    cmds.setAttr(node+".translate", 3, 1, -2)
    cmds.setAttr(node+".rotateY", 30)
    cmds.setAttr(node+".scale", 2, 2, 2)
    cmds.polyCube(name="mesh_cube_47", constructionHistory=False)
    export("offset_bracket")
    node = cmds.polyCylinder(name="CapHousing", constructionHistory=False)[0]
    cmds.polyEditUV(node+".map[*]", pivotU=.5, pivotV=.5, scaleU=.8, scaleV=.8)
    cmds.move(0, 5, 0, node+".vtx[*]", relative=True, objectSpace=True)
    export("raised_cap")
    node = cmds.polyCube(name="drivenPlate", constructionHistory=False)[0]
    cmds.setKeyframe(node, attribute="translateY", time=1, value=2)
    cmds.setKeyframe(node, attribute="translateY", time=12, value=8)
    export("animated_plate")
    node=cmds.polyCube(name="pCube68",constructionHistory=False)[0]
    cmds.select(clear=True)
    bone=cmds.joint(name="plateJoint")
    cmds.skinCluster(bone,node,toSelectedBones=True)
    export("skinned_plate")
    node = cmds.polyCube(name="ellipticBlock", constructionHistory=False)[0]
    cmds.setAttr(node+".scale", 1, 2, 3)
    export("nonuniform_block")
    for group in ("portAssembly","starboardAssembly"):
        parent = cmds.group(empty=True,name=group)
        piece = cmds.polyCube(name="newPart",constructionHistory=False)[0]
        child = cmds.parent(piece,parent)[0]
        cmds.rename(child,"retainer")
    export("duplicate_retainers")
    fn = om.MFnMesh()
    fn.create([om.MPoint(x,y,z) for x,y,z in [(0,0,0),(1,0,0),(0,1,0),(2,0,0),(3,0,0),(2,1,0)]],
              [3,3], [0,1,2,3,4,5])
    cmds.sets(fn.fullPathName(), e=True, forceElement="initialShadingGroup")
    uv=[(.2,.2),(.5,.2),(.2,.5),(.347,.35),(.65,.5),(.48,.65)]
    fn.setUVs([u for u,v in uv],[v for u,v in uv])
    fn.assignUVs([3,3],list(range(6)))
    shape=fn.fullPathName()
    cmds.rename(shape.rsplit("|",1)[0],"insetPanel")
    export("inset_panel")
    flat=Image.new("RGB",(64,64),(35,80,110))
    flat.save(out/"flat.png")
    gradient=Image.new("RGB",(64,64))
    gradient.putdata([(x*4,y*4,100) for y in range(64) for x in range(64)])
    gradient.save(out/"painted.png")


if __name__ == "__main__":
    import maya.standalone
    maya.standalone.initialize(name="python")
    try:
        folder=Path(sys.argv[1]).resolve()
        folder.mkdir(parents=True,exist_ok=False)
        generate(folder)
    finally:
        maya.standalone.uninitialize()
