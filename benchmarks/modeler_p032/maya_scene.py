import os,sys,math,json,hashlib,time,collections
from pathlib import Path
here=Path(__file__).resolve().parent
work=Path.cwd()
stage=Path('D:/Agents/codex/forge-recovery-58-r01/maya-stage')
assert Path(sys.executable).resolve()==stage/'bin/mayapy.exe'
assert work.parent.parent==here.parents[2]/'modeler-lab-p032'
assert Path(os.environ['MAYA_APP_DIR']).resolve()==work/'profile'
assert getattr(sys.modules.get('sitecustomize'),'FORGE_BIND_GUARD',False)
raw=(work.parent/'source.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()==sys.argv[1]
data=json.loads(raw)
import maya.standalone
maya.standalone.initialize(name='python')
import maya.cmds as c, maya.api.OpenMaya as om, maya.mel as mel
def guard():
    assert c.about(batch=True) and c.about(apiVersion=True)==20260300 and not c.optionVar(q='SafeModeAllowedlistPaths')
    assert c.currentUnit(q=True,linear=True)=='cm' and c.upAxis(q=True,axis=True)=='y'
    assert Path(c.internalVar(userAppDir=True)).resolve()==work/'profile'
guard()
master=work.parent.parent/'Base.ma'
assert hashlib.sha256(master.read_bytes()).hexdigest()=='90fea4d5f0eae504d069c494ec6d9a49f4cbc3058ed5ab9f2d7d0f27a2bc9433'
c.file(str(master),open=True,force=True,executeScriptNodes=False,prompt=False)
assert len(c.ls(type='mesh'))==398 and c.objExists('ArenaKit')
c.file(new=True,force=True)
guard()
def makecam(name,spec):
    pos=spec['eye'];dx,dy,dz=[x-y for x,y in zip(pos,spec['target'])]
    cam=c.camera(name=name)[0] if name!='persp' else name
    rot=(-math.degrees(math.atan2(dy,math.hypot(dx,dz))),math.degrees(math.atan2(dx,dz)),0)
    c.xform(cam,t=[x*100 for x in pos],ro=rot)
    shape=c.listRelatives(cam,shapes=True)[0]
    for key,value in dict(nearClipPlane=1,farClipPlane=30000,centerOfInterest=100*math.dist(pos,spec['target']),
        focalLength=36*math.dist(pos,spec['target'])/spec['width'],horizontalFilmAperture=36/25.4,
        verticalFilmAperture=20.25/25.4,orthographic=spec['ortho'],orthographicWidth=100*spec['width'],filmFit=1).items():
        c.setAttr(shape+'.'+key,value)
    if name!='persp':
        c.parent(cam,'Views')
        c.setAttr(cam+'.visibility',0)
def getfn(name):
    lst=om.MSelectionList();lst.add(name)
    return om.MFnMesh(lst.getDagPath(0).extendToShape())
def material(label):
    if label in mats:return mats[label]
    rgb=data['colors'][label]
    shader=c.shadingNode('lambert',asShader=True,name='FA_'+label)
    sg=c.sets(name=shader+'SG',empty=True,renderable=True,noSurfaceShader=True)
    c.connectAttr(shader+'.outColor',sg+'.surfaceShader')
    c.setAttr(shader+'.color',*[(v/255)**2.2 for v in rgb],type='double3')
    c.setAttr(shader+'.diffuse',.96)
    mats[label]=sg
    return sg
def group(path):
    if path in dag:return dag[path]
    parent,_,name=path.rpartition('/')
    dag[path]=c.createNode('transform',name=name,parent=group(parent),skipSelect=True)
    return dag[path]
def make(key,shells):
    g,_,name=key.rpartition('/')
    tf=om.MFnTransform()
    par=tf.create()
    tf.setName(g.replace('/','_')+'_'+name)
    name=tf.name()
    pts=[];counts=[];indices=[];faces=collections.defaultdict(list);labels=[]
    for s in shells:
        start=len(pts)
        pts.extend(om.MPoint(*(x*100 for x in p)) for p in s['v'])
        label='Clay0' if data['gray'] else s['m']
        if 'labels' in s and not data['gray']:
            for lab in s['labels']:
                faces[lab].append((len(labels),len(labels)))
                labels.append(lab)
        else:
            faces[label].append((len(counts),len(counts)+len(s['f'])-1))
            labels.extend([label]*len(s['f']))
        for h in s['f']:
            counts.append(len(h));indices.extend(j+start for j in h)
    m=om.MFnMesh()
    m.create(pts,counts,indices,parent=par)
    m.setName(name+'Shape')
    m.setEdgeSmoothings(list(range(m.numEdges)),[False]*m.numEdges)
    m.cleanupEdgeSmoothing()
    if 'uv' in shells[0]:
        uv=[v for b in shells for face in b['uv'] for v in face]
        m.setUVs([p[0] for p in uv],[1-p[1] for p in uv])
        m.assignUVs(counts,list(range(len(uv))))
        c.polyColorSet(name,create=True,colorSet='WarmCool',representation='RGBA')
        c.polyColorSet(name,currentColorSet=True,colorSet='WarmCool')
        m=getfn(name)
        colors=[om.MColor([min(1,x*.90) for x in t]+[1]) for b in shells for t in b['tint']]
        m.setVertexColors(colors,list(range(len(pts))))
        c.setAttr(name+'Shape.displayColors',False)
    c.parent(name,group(g),relative=True)
    for label,spans in faces.items():
        c.sets([name+'.f[%d:%d]'%s for s in spans] if len(faces)>1 else name,e=True,forceElement=material(label))
    pivot=data.get('pivots',{}).get(key)
    if pivot is None:c.xform(name,centerPivots=True)
    else:c.xform(name,worldSpace=True,pivots=[100*t for t in pivot])
    registered[name]=(key,labels)
def inspect():
    result={}
    for name,(key,labels) in registered.items():
        m=getfn(name)
        pts=m.getPoints(om.MSpace.kWorld);counts,ids=m.getVertices();ts,tris=m.getTriangles()
        assert len(labels)==len(counts) and all(t==k-2 for t,k in zip(ts,counts)),name
        sg,assignment=m.getConnectedShaders(0)
        slots=[om.MFnDependencyNode(s).name() for s in sg]
        assert [slots[i] for i in assignment]==[mats[s] for s in labels],name
        result[key]=dict(points=[[round(p.x*.01,6),round(p.y*.01,6),round(p.z*.01,6)] for p in pts],
          counts=list(counts),indices=list(ids),ts=list(ts),tris=list(tris),labels=labels)
        if 'uv' in data['groups'][key][0]:
            us,vs=m.getUVs('map1')
            uv=[v for b in data['groups'][key] for face in b['uv'] for v in face]
            assert len(us)==len(uv) and max(abs(x-u)+abs(1-y-v) for x,y,(u,v) in zip(us,vs,uv))<1e-5
            co=m.getVertexColors(colorSet='WarmCool')
            expected=[t for b in data['groups'][key] for t in b['tint']]
            assert len(co)==len(expected) and max(abs(row[j]-min(1,t[j]*.90)) for row,t in zip(co,expected) for j in range(3))<.0001
            result[key]['painted']=True
    return result
tic=time.perf_counter
t=tic()
dag={'':c.createNode('transform',name='ArenaKit')};registered={};mats={}
for key,shells in data['groups'].items():make(key,shells)
c.createNode('transform',name='Views')
for n,cam in data['cameras'].items():makecam('View_'+n,cam)
makecam('persp',data['cameras']['Hero'])
c.setAttr('defaultResolution.width',1920);c.setAttr('defaultResolution.height',1080)
c.setAttr('defaultResolution.deviceAspectRatio',16/9)
c.select(clear=True)
build=tic()-t
t=tic()
base=inspect()
path=work/('ArenaFront.ma' if work.parent.name.startswith('final') else 'ArenaFront_'+work.parent.name+'.ma')
c.file(rename=str(path));c.file(save=True,type='mayaAscii',force=False)
c.file(new=True,force=True)
c.file(str(path),open=True,force=True,executeScriptNodes=False,prompt=False)
after=inspect()
assert base==after,'REOPEN'
guard()
# Re-edit one actual arch module on the re-opened scene. No change is saved.
node=next((k for k in registered if k.endswith('Bay_01')),next(iter(registered)))
p=getfn(node).getPoint(0,om.MSpace.kWorld)
t_edit=tic()
c.setAttr(node+'.ty',12.5)
def check_edit(dy):
    q=getfn(node).getPoint(0,om.MSpace.kWorld)
    assert abs((q.y-p.y)-dy)<1e-4 and abs(q.z-p.z)<1e-4 and abs(q.x-p.x)<1e-4
check_edit(12.5)
c.undo();check_edit(0)
c.redo();check_edit(12.5)
c.undo();check_edit(0)
edit=tic()-t_edit
assert inspect()==base,'REEDIT'
receipt=dict(edit_undo_redo_restore_s=edit,build_s=build,save_and_reopen_checks_s=tic()-t-edit,groups=list(dag),meshes=len(base),materials=len(mats),
    triangles=sum(len(m['tris'])//3 for m in base.values()),vertices=sum(len(m['points']) for m in base.values()),
    painted_meshes=sum(bool(v.get('painted')) for v in base.values()),scene=path.name,cameras=list(data['cameras']),sha256=hashlib.sha256(path.read_bytes()).hexdigest())
(work/'readback.json').write_text(json.dumps(dict(meshes=after,colors=data['colors'],cameras=data['cameras']),separators=(',',':')))
print(receipt,flush=True)
if work.parent.name.startswith('final'):
    t=tic()
    plug=stage/'plug-ins/fbx/plug-ins/fbxmaya.mll'
    c.loadPlugin(str(plug),quiet=True)
    guard()
    assert Path(c.pluginInfo('fbxmaya',q=True,path=True)).resolve()==plug
    target=path.with_suffix('.fbx')
    c.select('ArenaKit',r=True,hierarchy=True)
    mel.eval('FBXResetExport; FBXExportCameras -v false; FBXExportLights -v false; FBXExportSmoothingGroups -v true; FBXExport -f "'+target.as_posix()+'" -s;')
    c.file(new=True,force=True)
    c.file(str(target),i=True,type='FBX',ignoreVersion=True,executeScriptNodes=False,prompt=False)
    guard()
    assert len(c.ls(type='mesh'))==len(base)
    assert sum(getfn(n).numPolygons for n in registered)==sum(len(m['counts']) for m in base.values())
    delta=0.
    for n,(key,_) in registered.items():
        p=getfn(n).getPoints(om.MSpace.kWorld);q=base[key]['points']
        assert len(p)==len(q)
        delta=max(delta,max(math.dist([u.x*.01,u.y*.01,u.z*.01],v) for u,v in zip(p,q)))
    assert delta<.0001,delta
    for n,(key,_) in registered.items():
        if base[key].get('painted'):
            fn=getfn(n)
            assert fn.numUVs()>0 and fn.getColorSetNames(),key
    receipt.update(fbx_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),fbx_roundtrip_m=delta,fbx_seconds=tic()-t)
guard()
(work/'verified.json').write_text(json.dumps(receipt,indent=2))
maya.standalone.uninitialize()
