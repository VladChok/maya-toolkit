"""Main-thread interface for a prequalified disposable Maya. This module never starts a host."""
import math
import threading
from .capture import Rig, assert_disposable
from .plan import BUDGET, TARGET, digest, encode, require, save


def scope(m):
    require(type(m)==dict and set(m)=={'name','vertices','faces','uvs','uv_faces','normals'}
            and m['name']==TARGET,'SCOPE')
    for key,dim,limit in [('vertices',3,1024),('uvs',2,1152),('normals',3,1152)]:
        values=m[key]
        require(type(values)==list and 3<=len(values)<=limit and all(type(p)==list and len(p)==dim and all(
            type(v) in (float,int) and math.isfinite(v) for v in p) for p in values),'BUFFER')
    require(all(-6<=x<=6 and 50<=y<=70 and -1<=z<=12 for x,y,z in m['vertices']),'BACKREST_ONLY')
    require(all(0<=v<=1 for uv in m['uvs'] for v in uv),'UV_RANGE')
    require(all(abs(math.hypot(*n)-1)<1e-4 for n in m['normals']),'UNIT_NORMALS')
    for key,buf in [('faces','vertices'),('uv_faces','uvs')]:
        rows=m[key]
        require(type(rows)==list and 4<=len(rows)<=384 and all(type(f)==list and 3<=len(f)<=32 and
                all(type(i)==int and 0<=i<len(m[buf]) for i in f) and len(set(f))==len(f) for f in rows),'INDEX')
    counts=list(map(len,m['faces']))
    require(counts==list(map(len,m['uv_faces'])) and sum(counts)==len(m['normals'])
            and sum(counts)-2*len(counts)<=BUDGET['triangles'],'FACES')


def read_mesh(path):
    import maya.api.OpenMaya as om
    s=om.MSelectionList()
    s.add(path)
    dag=s.getDagPath(0)
    fn=om.MFnMesh(dag)
    counts,indices=fn.getVertices()
    uv_counts,uv_ids=fn.getAssignedUVs('map1')
    u,v=fn.getUVs('map1')
    normals=[]
    at=0
    for face,count in enumerate(counts):
        for idx in range(at,at+count):
            q=fn.getFaceVertexNormal(face,indices[idx],om.MSpace.kObject)
            normals.append([q.x,q.y,q.z])
        at+=count
    shaders,face_shaders=fn.getConnectedShaders(dag.instanceNumber())
    return dict(shaders=[om.MFnDependencyNode(s).uuid().asString() for s in shaders],
                assignments=list(face_shaders),points=[[p.x,p.y,p.z] for p in fn.getPoints(om.MSpace.kWorld)],counts=list(counts),
                indices=list(indices),uv_counts=list(uv_counts),uv_ids=list(uv_ids),uvs=list(map(list,zip(u,v))),
                normals=normals,sets=list(fn.getUVSetNames()))


def verify_buffers(m,actual):
    counts=list(map(len,m['faces']))
    require(actual['sets']==['map1'] and actual['counts']==actual['uv_counts']==counts
            and actual['indices']==[i for f in m['faces'] for i in f]
            and actual['uv_ids']==[i for f in m['uv_faces'] for i in f],'TOPOLOGY_READBACK')
    for key,buf in [('vertices','points'),('uvs','uvs'),('normals','normals')]:
        require(len(m[key])==len(actual[buf]) and all(math.dist(a,b)<=1e-4
                for a,b in zip(m[key],actual[buf])),'BUFFER_READBACK_'+buf)


class Host:
    """Construct after the separate GO and admission, on the original Maya dispatcher only."""
    def __init__(self,c,root,arm):
        require(arm in ('A','B') and threading.current_thread() is threading.main_thread(),'ARM')
        self.c,self.arm,self.folder=c,arm,root/arm
        self.scene,self.profile=self.folder/'Tron.ma',self.folder/'profile'
        self.preview_hash=None
        self.check()
        require(not c.objExists(TARGET) and not c.objExists(TARGET+'Shape'),'COLLISION')
        selection=c.ls(sl=True,long=True)
        self.rig=Rig(c,self.scene,self.profile)
        if selection:
            c.select(selection,replace=True)
        else:
            c.select(clear=True)
        self.original=self.contents()
        require(len(self.original['meshes'])==1,'SOURCE_COUNT')
        self.source=next(iter(self.original['meshes']))
        self.owned=None

    def check(self):
        c=self.c
        require(threading.current_thread() is threading.main_thread(),'MAIN_THREAD')
        assert_disposable(c,self.scene,self.profile)
        require(c.undoInfo(q=True,state=True) and c.undoInfo(q=True,infinity=True)
                and c.namespaceInfo(currentNamespace=True)==':','HISTORY_OR_NAMESPACE')
        key='SafeModeAllowedlistPaths'
        if c.optionVar(exists=key):
            require(c.optionVar(arraySize=key)==0 and c.optionVar(query=key) in (None,[],()),'TRUST')

    def contents(self):
        c=self.c
        meshes={p:digest(encode(read_mesh(p))) for p in c.ls(type='mesh',long=True)}
        nodes={p:c.ls(p,uuid=True) for p in c.ls(dag=True,long=True)}
        cameras={p:[c.getAttr(p+'.'+key) for key in
                    ('orthographic','orthographicWidth','focalLength','nearClipPlane','farClipPlane')]
                 for p in c.ls(type='camera',long=True)}
        transforms={p:c.xform(p,q=True,worldSpace=True,matrix=True) for p in c.ls(type='transform',long=True)}
        materials={p:[c.getAttr(p+'.'+key) for key in ('color','transparency','diffuse')]
                   for p in c.ls(exactType='lambert',long=True)}
        return dict(nodes=nodes,meshes=meshes,cameras=cameras,transforms=transforms,materials=materials,time=c.currentTime(q=True),selection=c.ls(sl=True,long=True),
                    references=sorted(c.ls(type='reference') or []))

    def witness(self):
        self.check()
        c=self.c
        return dict(scene=digest(encode(self.contents())),depth=c.undoInfo(q=True),
                    undo=c.undoInfo(q=True,undoName=True),redo=c.undoInfo(q=True,redoName=True),
                    empty=c.undoInfo(q=True,redoQueueEmpty=True))

    def check_payload(self,m):
        scope(m)

    def direct(self,m):
        from .direct import create
        require(self.arm=='A','ROUTE')
        scope(m)
        require(not self.c.objExists(TARGET) and not self.c.objExists(TARGET+'Shape'),'COLLISION')
        self.check()
        return create(m)

    def forge_validate(self,m):
        import modeler_mesh
        require(self.arm=='B','ROUTE')
        self.check()
        report=modeler_mesh.validate(m)
        require(report['ok'] and report['payload_sha256']==digest(encode(m)),'PREVIEW_HASH')
        self.preview_hash=report['payload_sha256']
        return report

    def forge_create(self,m):
        import modeler_mesh
        require(self.arm=='B','ROUTE')
        self.check()
        scope(m)
        expected=getattr(self,'preview_hash',None)
        require(expected==digest(encode(m)),'MISSING_PREVIEW')
        self.preview_hash=None
        receipt=modeler_mesh.create(m,expected_sha256=expected)
        require(receipt['status']=='APPLIED' and receipt['payload_sha256']==expected,'UNPROVEN')
        from .plan import contract
        require(receipt['sources_sha256']==contract()['mesh_backend'],'BACKEND_DRIFT')
        self.receipt=receipt
        return receipt

    def verify_created(self,m,receipt,initial):
        top='|'+TARGET
        shape=top+'|'+TARGET+'Shape'
        rest=self.contents()
        require(rest['transforms'].pop(top,None)==[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]
                and rest['nodes'].pop(top,None) and rest['nodes'].pop(shape,None)
                and rest['meshes'].pop(shape,None) and rest==self.original,'UNEXPECTED_DELTA')
        verify_buffers(m,read_mesh(shape))
        state=self.witness()
        require(state['depth']==initial['depth']+1 and state['empty'] and receipt,'HISTORY')
        if self.arm=='B':
            import modeler_mesh
            require(receipt==self.receipt and modeler_mesh.verify(receipt)['matches'],'B_READBACK')
        self.owned=state

    def undo_owned(self,state):
        require(state==self.owned==self.witness(),'UNOWNED')
        self.c.undo()
        self.owned=None
        require(self.contents()==self.original and self.c.undoInfo(q=True)==state['depth']-1,'UNDO')

    def history_check(self,state,initial):
        self.undo_owned(state)
        undone=self.witness()
        require(undone['scene']==initial['scene'] and not undone['empty'] and
                undone['redo']==state['undo'] and undone==self.witness(),'REDO_OWNERSHIP')
        self.c.redo()
        require(self.witness()==state,'REDO')
        if self.arm=='B':
            import modeler_mesh
            require(modeler_mesh.verify(self.receipt)['matches'],'B_REDO_RECEIPT')
        self.owned=state
        return dict(undo=True,redo=True,identity=True)

    def capture(self,turn):
        folder=self.folder/f'view-{turn}'
        before=self.rig.capture(folder,self.witness)
        meshes=dict(source=triangles(self.source))
        if self.owned is not None:
            meshes['crest']=triangles('|'+TARGET+'|'+TARGET+'Shape')
        require(self.witness()==before,'GEOMETRY_DRIFT')
        save(folder/'evaluated.json',meshes)
        return folder


def triangles(path):
    import maya.api.OpenMaya as om
    selection=om.MSelectionList()
    selection.add(path)
    fn=om.MFnMesh(selection.getDagPath(0))
    points=[[v.x,v.y,v.z] for v in fn.getPoints(om.MSpace.kWorld)]
    indices=list(fn.getTriangles()[1])
    return dict(vertices=points,triangles=[indices[i:i+3] for i in range(0,len(indices),3)])
