"""Route A plug-in. Manually loaded once only on the disposable A copy."""
import maya.api.OpenMaya as om
from modeler_lab import direct


def maya_useNewAPI():
    pass


class Direct(om.MPxCommand):
    def __init__(self):
        super().__init__()
        self.live=self.valid=False
        self.top=None
        self.member=False

    def doIt(self,args):
        request=direct.take()
        if request is None:
            return
        m=request['mesh']
        try:
            self.top=om.MFnTransform().create()
            self.live=True
            om.MFnDependencyNode(self.top).setName(m['name'])
            fn=om.MFnMesh()
            count=list(map(len,m['faces']))
            ids=[i for face in m['faces'] for i in face]
            u,v=zip(*m['uvs'])
            self.shape=fn.create([om.MPoint(*p) for p in m['vertices']],count,ids,list(u),list(v),parent=self.top)
            fn.setName(m['name']+'Shape')
            fn.assignUVs(count,[i for face in m['uv_faces'] for i in face])
            fn.setFaceVertexNormals([om.MVector(*n) for n in m['normals']],
                                    [i for i,f in enumerate(m['faces']) for _ in f],ids,om.MSpace.kObject)
            fn.updateSurface()
            sel=om.MSelectionList()
            sel.add('initialShadingGroup')
            self.group=om.MFnSet(sel.getDependNode(0))
            self.join()
            request['ok']=self.valid=True
        except Exception:
            if self.live:
                self.undoIt()

    def join(self):
        self.group.addMember((om.MDagPath.getAPathTo(self.shape),om.MObject.kNullObj))
        self.member=True

    def isUndoable(self):
        return self.valid

    def undoIt(self):
        if self.member:
            self.group.removeMember((om.MDagPath.getAPathTo(self.shape),om.MObject.kNullObj))
            self.member=False
        self.remove=om.MDagModifier()
        self.remove.deleteNode(self.top,False)
        self.remove.doIt()
        self.live=False

    def redoIt(self):
        self.remove.undoIt()
        self.live=True
        self.join()


def initializePlugin(obj):
    om.MFnPlugin(obj,'Modeler Lab A','1','Any').registerCommand(direct.COMMAND,Direct)


def uninitializePlugin(obj):
    om.MFnPlugin(obj).deregisterCommand(direct.COMMAND)
