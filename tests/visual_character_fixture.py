"""Generate a test character and two atlases. No source assets or external services required."""
import json
import sys
from pathlib import Path


def generate(out):
    import maya.api.OpenMaya as om
    import maya.cmds as cmds
    from PIL import Image, ImageDraw
    out.mkdir(parents=True, exist_ok=False)
    cmds.loadPlugin("fbxmaya",quiet=True)
    shader=cmds.shadingNode("lambert",asShader=True,name="Enamel")
    enamel=cmds.sets(renderable=True,noSurfaceShader=True,empty=True,name="EnamelSG")
    cmds.connectAttr(shader+".outColor",enamel+".surfaceShader")
    atlas=Image.new("RGB",(448,64))
    draw=ImageDraw.Draw(atlas)
    palette=[(43,72,86),(62,162,154),(242,159,59),(242,159,59),(22,44,62),(192,212,203),(99,124,139)]
    for i, color in enumerate(palette):
        x=i*64
        draw.rectangle((x,0,x+63,63), fill=color)
        if i in (2,3):
            for y, h, rgb in [(13,8,(28,65,77)),(30,5,(255,224,153)),(47,8,(28,65,77))]:
                draw.rectangle((x,y,x+63,y+h), fill=rgb)
    atlas.save(out/"Control.png")
    draw.rectangle((192,0,255,63),fill=(196,203,194))
    atlas.save(out/"Sample.png")

    def box(name,center,size,tile,mirror=False,group="initialShadingGroup"):
        # Explicit triangle winding makes the two sleeves true mirrored surfaces.
        unit=[(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]
        quads=[(0,3,2,1),(4,5,6,7),(0,4,7,3),(1,2,6,5),(0,1,5,4),(3,7,6,2)]
        points=[om.MPoint(*[center[i]+v[i]*size[i]*.5*(-1 if mirror and i==0 else 1) for i in range(3)]) for v in unit]
        faces=[]
        for q in quads:
            for tid in [(0,1,2),(0,2,3)]:
                ids=[q[k] for k in tid]
                if mirror:
                    ids.reverse()
                faces.extend(ids)
        fn=om.MFnMesh()
        fn.create(points,[3]*12,faces)
        # Nondegenerate UVs for each face, vertically oriented along its side where possible.
        us=[];vs=[]
        for i,q in enumerate(quads):
            horizontal=0 if i in (0,1,4,5) else 2
            vertical=2 if i in (4,5) else 1
            for j in faces[i*6:i*6+6]:
                us.append((tile+(.17 if unit[j][horizontal]<0 else .83))/7)
                vs.append(.12 if unit[j][vertical]<0 else .88)
        fn.setUVs(us,vs)
        fn.assignUVs([3]*12,list(range(36)))
        shape=fn.fullPathName()
        cmds.sets(shape,e=True,forceElement=group)
        cmds.rename(shape.rsplit("|",1)[0],name)

    for side, x, mirror in (("A",-.96,False),("B",.96,True)):
        box("Sleeve"+side,(x,1.95,0),(.47,.9,.78),2 if not mirror else 3,mirror,enamel)
        box("Hand"+side,(x,1.35,.02),(.36,.34,.50),6,mirror)
        box("Boot"+side,(x*.44,.38,.05),(.56,.75,.78),0,mirror)
    box("Chest",(0,1.65,0),(1.36,1.48,.76),1,group=enamel)
    box("Collar",(0,2.48,0),(.68,.19,.52),6)
    box("Helmet",(0,2.92,0),(1.28,.78,.86),5,group=enamel)
    box("Visor",(0,2.98,.455),(.98,.30,.08),4)
    box("Badge",(0,1.96,.412),(.29,.26,.07),2,group=enamel)
    cmds.file(str(out/"Beacon.fbx"),type="FBX export",exportAll=True,force=False)
    (out/"Profile.json").write_text(json.dumps(dict(asset_type="maintenance android",front_axis="+Z",
        symmetry_intent="expected_match",pairs=[["SleeveA","SleeveB"]]),indent=2),encoding="utf-8")


if __name__ == "__main__":
    import maya.standalone
    maya.standalone.initialize(name="python")
    try:
        generate(Path(sys.argv[1]).resolve())
    finally:
        maya.standalone.uninitialize()
