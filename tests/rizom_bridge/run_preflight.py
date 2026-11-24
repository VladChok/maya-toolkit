import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2] / 'scripts'))
import maya.standalone
maya.standalone.initialize()
import maya.cmds as c
from maya.api import OpenMaya as om
from RizomBridge.RizomUVBridge import RizomUVBridgeWindow as W
def fixture(name, points, faces, target_label):
    t=c.createNode("transform",name=name)
    obj=om.MSelectionList().add(t).getDependNode(0)
    om.MFnMesh().create([om.MPoint(*p) for p in points],[len(f) for f in faces],[v for f in faces for v in f],parent=obj)
    rows=W.topology_preflight([t])
    print(name,rows)
    assert any(label==target_label for _,label in rows)
pts=[(0,0,0),(1,0,0),(0,1,0),(0,-1,0),(0,0,1)]
fixture("threeFaces",pts,[(0,1,2),(1,0,3),(0,1,4)],"Non-manifold edge")
fixture("twoFans",pts,[(0,1,2),(0,3,4)],"Non-manifold vertex")
fixture("overlap",pts[:3],[(0,1,2),(2,1,0)],"Lamina face")
print("Topology component fixtures passed")
