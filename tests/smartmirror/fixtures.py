from maya import cmds
from maya.api import OpenMaya as om


def ring_mesh(name, rings, axis=0, opened=False):
    cross = [(-1,-1),(1,-1),(1,1),(-1,1)]
    points = []
    for row in rings:
        row = [row]*4 if isinstance(row,(int,float)) else row
        for value,(u,v) in zip(row,cross):
            xyz = [0,0,0]
            xyz[axis],xyz[(axis+1)%3],xyz[(axis+2)%3]=value,u,v
            points.append(om.MPoint(*xyz))
    loops = [] if opened else [[0,3,2,1]]
    for i in range(len(rings)-1):
        for j in range(4):
            a,b=i*4+j,i*4+(j+1)%4
            loops.append([a,b,b+4,a+4])
    n=(len(rings)-1)*4
    loops.append([n,n+1,n+2,n+3])
    node = cmds.createNode('transform',name=name)
    shape = om.MFnMesh().create(points, [4]*len(loops), sum(loops,[]),
                               parent=om.MSelectionList().add(node).getDependNode(0))
    cmds.sets(om.MFnDagNode(shape).fullPathName(),e=True,forceElement='initialShadingGroup')
    return node
