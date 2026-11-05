"""Operator-sealed, disposable QA handoff. Reader re-derives the contract from original GLB bytes."""
import json
import os
import tempfile
from pathlib import Path
from uuid import UUID
import numpy as np
from . import clean_handoff as native, shared_asset as shared, portable_clean as portable
from . import preserve_material as pbr
from .asset_paths import local_file_path
from .mirror_texture_transfer import maya
from .mirror_texture_transfer.files import read_bound_json, read_png, sha256

SCHEMA='mesh-scout-preserve-verified/1'
SCENE=portable.SCENE
SEAL=portable.SEAL
require=shared.require


def original(folder,pin):
    # Installed/local operator dependency. A package cannot supply Python code.
    from mesh_scout_preserve import inspect_glb, profile
    src=inspect_glb(shared.artifact(folder,'Source.glb'),pin)
    reasons=profile(src)
    require(not reasons,'HOLD_UNSUPPORTED_PBR '+','.join(reasons))
    for digest in src['images']:
        path=shared.artifact(folder,portable.image_name(digest))
        require(sha256(path)==digest,'HOLD_TEXTURE_DIGEST')
    return src


def matrix(src):
    om,_=maya._api()
    m=np.array(om.MQuaternion(*src['rotation']).asMatrix()).reshape(4,4)
    m[3,:3]=100*src['translation']
    return m


def geometry(shape,src,*,normalized):
    om,cmds=maya._api()
    dag=maya._shape(shape);fn=om.MFnMesh(dag)
    attr=src['attributes'];faces=src['faces'];pos=attr['POSITION'].astype(float)*100
    m=matrix(src);world=pos@m[:3,:3]+m[3,:3]
    require(cmds.currentUnit(q=True,linear=True)=='cm' and cmds.upAxis(q=True,axis=True)=='y','HOLD_COORDINATES')
    require(fn.numVertices==len(pos) and fn.numPolygons==len(faces) and not dag.isInstanced(),'HOLD_TOPOLOGY')
    counts,indices=fn.getVertices()
    require(all(x==3 for x in counts) and np.array_equal(indices,faces.ravel()),'HOLD_VERTEX_OR_CORNER_IDENTITY')
    actual=np.array([list(p)[:3] for p in fn.getPoints(om.MSpace.kWorld)])
    err=float(np.max(np.abs(world-actual)))
    require(err<=.001,'HOLD_WORLD_GEOMETRY')
    uvset=fn.currentUVSetName()
    require(list(fn.getUVSetNames())==[uvset],'HOLD_UV_SET '+str(list(fn.getUVSetNames()))+' '+uvset)
    u,v=fn.getUVs(uvset);c,ids=fn.getAssignedUVs(uvset)
    require(list(c)==list(counts) and len(ids)==len(indices),'HOLD_UV_ASSIGNMENT')
    uv=np.stack((np.array(u),1-np.array(v)),axis=1)[list(ids)]
    uv_error=float(np.max(np.abs(attr['TEXCOORD_0'][faces.ravel()]-uv)))
    require(uv_error<=1e-5,'HOLD_CORNER_UV')
    _,nids=fn.getNormalIds()
    n=np.array([list(v) for v in fn.getNormals(om.MSpace.kWorld)])[list(nids)]
    expected=attr['NORMAL'][faces.ravel()]@m[:3,:3]
    require(n.shape==expected.shape and np.max(np.abs(np.linalg.norm(n,axis=1)-1))<1e-4,'HOLD_NORMAL_COUNT_OR_LENGTH')
    dot=float(np.min((n*expected).sum(1)));require(dot>.9999,'HOLD_NORMALS')
    proof=dict(vertices=len(pos),oriented_triangles=len(faces),corners=len(indices),world_error_cm=err,uv_error=uv_error,min_normal_dot=dot,active_uv=uvset)
    if normalized:
        node='|'+src['name']
        transforms=set(cmds.ls(type='transform',long=True))
        require(transforms=={node,'|persp','|top','|side','|front'},'HOLD_FOREIGN_TRANSFORM')
        require(dag.fullPathName()==node+'|'+src['name']+'Shape' and
                not cmds.listRelatives(node,parent=True) and cmds.ls(type='mesh',long=True)==[dag.fullPathName()],'HOLD_HIERARCHY')
        for space in ('os','ws'):
            mat=np.array(cmds.xform(node,q=True,matrix=True,**{space:True})).reshape(4,4)
            require(np.allclose(mat,m,atol=2e-6,rtol=0),'HOLD_MATRIX')
            proof[space+'_matrix']=mat.tolist()
        local=np.array([list(p)[:3] for p in fn.getPoints(om.MSpace.kObject)])
        proof['local_error_cm']=float(np.abs(local-pos).max())
        require(proof['local_error_cm']<=.001,'HOLD_OBJECT_POINTS')
        require(set(fn.getColorSetNames())==set(pbr.FRAMES),'HOLD_FRAME_SETS')
        errors={}
        for name,values in zip(pbr.FRAMES,pbr.basis(src)):
            colors=np.array([list(c) for c in fn.getFaceVertexColors(name)])
            errors[name]=float(np.abs(colors[:,:3]-values[faces.ravel()]).max())
            require(errors[name]<=1e-6,'HOLD_AUTHORED_FRAME '+name)
        proof['frame_max_error']=errors
        require(cmds.getAttr(shape+'.aiExportColors') and not cmds.getAttr(shape+'.doubleSided'),'HOLD_ARNOLD_FRAME_EXPORT')
    return proof


def validate(folder,src):
    om,cmds=maya._api();shape='|'+src['name']+'|'+src['name']+'Shape'
    geo=geometry(shape,src,normalized=True)
    graph=pbr.graph(cmds,folder,src,create=False)
    fn=om.MFnMesh(maya._shape(shape));sg,slots=fn.getConnectedShaders(0)
    require(len(sg)==1 and om.MFnDependencyNode(sg[0]).name()=='PbrSG' and len(slots)==len(src['faces'])
            and all(s==0 for s in slots),'HOLD_FACE_MATERIAL')
    uv_links={}
    for role,(node,_) in pbr.SLOTS.items():
        targets=cmds.uvLink(query=True,texture=node) or []
        require(len(targets)==1 and cmds.ls(targets[0].split('.uvSet[')[0],long=True)==[shape]
                and targets[0].endswith('.uvSet[0].uvSetName'),'HOLD_TEXTURE_UV '+role)
        uv_links[role]=targets
    return dict(geometry=geo,material=graph,uv_links=uv_links,faces_assigned=len(slots))


def build(folder,job,source_pin,receipt_pin,fbx_pin,manifest_pin,qa,host):
    """Publish a new directory only after source and native scene checks finish."""
    folder=Path(folder)
    native.qa_host(qa,host)
    require(not folder.exists(),'HOLD_EXISTING_PACKAGE')
    destination=local_file_path(str(folder.absolute()),literal=True)
    require(destination is not None and not any(destination.resolve().is_relative_to(Path(qa).resolve()/name)
                                                for name in ('imports','profile')),'HOLD_PACKAGE_LOCATION')
    with tempfile.TemporaryDirectory(prefix='.preserve-pending-',dir=folder.parent) as tmp:
        scratch=Path(tmp)/'payload'
        record=_build(scratch,job,source_pin,receipt_pin,fbx_pin,manifest_pin,qa,host)
        require(not folder.exists(),'HOLD_EXISTING_PACKAGE')
        scratch.rename(folder)
    return record


def _build(folder,job,source_pin,receipt_pin,fbx_pin,manifest_pin,qa,host):
    native.qa_host(qa,host)
    om,cmds=maya._api()
    require(not cmds.file(q=True,sceneName=True) and not cmds.ls(type='mesh') and not cmds.file(q=True,reference=True),'HOLD_NONEMPTY_QA')
    require(Path(job).resolve(strict=True).parent==Path(qa).resolve()/'imports','HOLD_FOREIGN_JOB')
    source=shared.artifact(job,'payload.glb');receipt=read_bound_json(shared.artifact(job,'receipt.json'),receipt_pin)
    require(str(UUID(job.name))==job.name==receipt['job_id'] and source_pin==receipt['payload_sha256'] and
            receipt.get('clean_maya') is False and receipt.get('status')=='queued' and
            receipt['files']==[dict(path='payload.glb',size=source.stat().st_size,sha256=source_pin)],'HOLD_SOURCE_RECEIPT')
    fbx=shared.artifact(job,'maya-adapter/import.fbx');manifest=read_bound_json(shared.artifact(job,'maya-adapter/material_manifest.json'),manifest_pin)
    require(sha256(fbx)==fbx_pin and manifest['source_sha256']==source_pin and 'clean_maya' not in manifest,'HOLD_CONVERTER_PROVENANCE')
    stage=shared.artifact(job,'maya-adapter/Preserve_Stage.json')
    stage_pin=sha256(stage)
    expected=dict(policy='PRESERVE_VERIFIED',status='CONVERTED_AWAITING_MAYA_VERIFICATION',weld_applied=False,
                  job_id=job.name,source_sha256=source_pin,receipt_sha256=receipt_pin,fbx_sha256=fbx_pin,
                  manifest_sha256=manifest_pin)
    require(read_bound_json(stage,stage_pin)==expected,'HOLD_POLICY_STAGE')
    shared.verify_binary_fbx(fbx)
    from mesh_scout_preserve import inspect_glb,profile
    src=inspect_glb(source,source_pin)
    require(not profile(src),'HOLD_UNSUPPORTED_PBR')
    folder.mkdir(exist_ok=False);(folder/'textures').mkdir()
    portable.copy_checked(source,folder/'Source.glb',source_pin)
    portable.copy_checked(job/'receipt.json',folder/'Receipt.json',receipt_pin)
    portable.copy_checked(job/'maya-adapter/material_manifest.json',folder/'Material.json',manifest_pin)
    portable.copy_checked(fbx,folder/'Converter.fbx',fbx_pin)
    portable.copy_checked(stage,folder/'Preserve_Stage.json',stage_pin)
    for digest,data in src['images'].items():
        path=folder/portable.image_name(digest)
        with path.open('xb') as stream:stream.write(data)
        read_png(path,allow_indexed=True)
    src=original(folder,source_pin)
    cmds.loadPlugin('mtoa',quiet=True);cmds.loadPlugin('fbxmaya',quiet=True)
    cmds.file(str(folder/'Converter.fbx'),i=True,type='FBX',executeScriptNodes=False,loadReferenceDepth='none',options='fbx')
    pbr.configure_renderer(cmds)
    shapes=cmds.ls(type='mesh',long=True,noIntermediate=True)
    require(len(shapes)==1,'HOLD_FBX_MESH_COUNT');shape=shapes[0];node=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
    require(node=='|'+src['name'] and shape==node+'|'+src['name']+'Shape','HOLD_SOURCE_HIERARCHY')
    imported=geometry(shape,src,normalized=False)
    fn=om.MFnMesh(maya._shape(shape));sg,slots=fn.getConnectedShaders(0)
    alias=manifest['materials']
    require(len(alias)==1 and alias[0]['source_material_index']==0 and len(sg)==1 and len(slots)==len(src['faces'])
            and all(i==0 for i in slots),'HOLD_FBX_MATERIAL')
    sgname=om.MFnDependencyNode(sg[0]).name()
    require(cmds.listConnections(sgname+'.surfaceShader',s=True,d=False)==[alias[0]['fbx_name']],'HOLD_FBX_ALIAS')
    # Keep the imported shape and its exact index buffers; restore the source node frame.
    cmds.xform(node,os=True,matrix=matrix(src).ravel().tolist())
    attr=src['attributes']
    fn.setPoints([om.MPoint(*p) for p in attr['POSITION'].astype(float)*100],om.MSpace.kObject)
    indices=list(range(fn.numVertices))
    fn.setVertexNormals([om.MVector(*n) for n in attr['NORMAL']],indices,om.MSpace.kObject)
    require(not fn.getColorSetNames(),'HOLD_UNSUPPORTED_COLOR_SET')
    for name,values in zip(pbr.FRAMES,pbr.basis(src)):
        fn.createColorSet(name,False,om.MFnMesh.kRGBA)
        fn.setCurrentColorSetName(name)
        fn.setVertexColors([om.MColor((*v,1.)) for v in values],indices)
    cmds.setAttr(shape+'.aiExportColors',1);cmds.setAttr(shape+'.displayColors',0)
    cmds.setAttr(shape+'.doubleSided',False)
    pbr.graph(cmds,folder,src,create=True)
    cmds.sets(shape,e=True,forceElement='PbrSG')
    for n,_ in pbr.SLOTS.values():
        cmds.uvLink(make=True,texture=n,uvSet=shape+'.uvSet[0].uvSetName')
    baseline=validate(folder,src)
    for n,space in pbr.SLOTS.values():
        cmds.setAttr(n+'.fileTextureName','',type='string');cmds.setAttr(n+'.colorSpace',space,type='string')
    cmds.select(node,replace=True)
    cmds.file(str(folder/SCENE),type='mayaBinary',exportSelected=True,constructionHistory=False,channels=False,
              constraints=False,expressions=False,preserveReferences=False)
    require(sha256(stage)==stage_pin and sha256(source)==source_pin and sha256(fbx)==fbx_pin and sha256(job/'receipt.json')==receipt_pin
            and sha256(job/'maya-adapter/material_manifest.json')==manifest_pin,'HOLD_CHANGED_ORIGIN')
    record=dict(schema=SCHEMA,policy='PRESERVE_VERIFIED',state='SEALED',producer_pid=os.getpid(),job_id=job.name,
                host={k:host[k] for k in ('mayapy_sha256','maya_exe_sha256')},source_sha256=source_pin,
                scene_sha256=sha256(folder/SCENE),receipt_sha256=receipt_pin,fbx_sha256=fbx_pin,manifest_sha256=manifest_pin,
                stage_sha256=stage_pin,raw_import=imported,baseline=baseline)
    shared.write_new(folder/SEAL,record)
    return record


def custody(folder,pin):
    require(not any(part.startswith('.preserve-pending-') for part in Path(folder).resolve().parts),'HOLD_PENDING_PACKAGE')
    record=read_bound_json(shared.artifact(folder,SEAL),pin)
    require(record['schema']==SCHEMA and record['state']=='SEALED' and record['policy']=='PRESERVE_VERIFIED','HOLD_PRESERVE_SEAL')
    src=original(folder,record['source_sha256'])
    receipt=read_bound_json(shared.artifact(folder,'Receipt.json'),record['receipt_sha256'])
    manifest=read_bound_json(shared.artifact(folder,'Material.json'),record['manifest_sha256'])
    expected=dict(policy='PRESERVE_VERIFIED',status='CONVERTED_AWAITING_MAYA_VERIFICATION',weld_applied=False,
                  job_id=record['job_id'],**{k:record[k] for k in ('source_sha256','fbx_sha256','manifest_sha256','receipt_sha256')})
    require(read_bound_json(shared.artifact(folder,'Preserve_Stage.json'),record['stage_sha256'])==expected,'HOLD_POLICY_STAGE')
    require(receipt.get('clean_maya') is False and receipt.get('status')=='queued' and
            receipt['files']==[dict(path='payload.glb',size=(folder/'Source.glb').stat().st_size,sha256=src['source_sha256'])] and
            receipt['payload_sha256']==src['source_sha256']==manifest['source_sha256'] and
            receipt['job_id']==record['job_id'] and str(UUID(receipt['job_id']))==receipt['job_id'],'HOLD_PRESERVE_PROVENANCE')
    require(sha256(shared.artifact(folder,'Converter.fbx'))==record['fbx_sha256'] and
            sha256(shared.artifact(folder,SCENE))==record['scene_sha256'],'HOLD_PRESERVE_BINARY')
    return record,record['host']


def open_verified(model,staged,pin,qa):
    folder=model.parent;record,host=custody(folder,pin);native.qa_host(qa,host)
    _,cmds=maya._api()
    require(not staged.resolve().is_relative_to(folder.resolve()),'HOLD_READER_REQUIRES_COPY')
    require(record['producer_pid']!=os.getpid() and model.name==SCENE and not cmds.file(q=True,sceneName=True)
            and not cmds.ls(type='mesh') and sha256(staged)==record['scene_sha256'],'HOLD_FRESH_READER')
    src=original(folder,record['source_sha256'])
    cmds.loadPlugin('mtoa',quiet=True)
    cmds.file(str(staged),open=True,force=True,type='mayaBinary',executeScriptNodes=False,loadReferenceDepth='none')
    pbr.configure_renderer(cmds)
    require(not cmds.file(q=True,reference=True) and set(cmds.ls(type='file'))=={n for n,_ in pbr.SLOTS.values()},'HOLD_UNDECLARED_DEPENDENCY')
    for role,(node,space) in pbr.SLOTS.items():
        require(not cmds.getAttr(node+'.fileTextureName') and cmds.getAttr(node+'.colorSpace')==space,'HOLD_DETACHED_SLOT')
        path=shared.artifact(folder,portable.image_name(src['roles'][role]))
        cmds.setAttr(node+'.fileTextureName',path.as_posix(),type='string')
        cmds.setAttr(node+'.colorSpace',space,type='string')
    observed=validate(folder,src)
    custody(folder,pin)
    return dict(status='VERIFIED_THIS_PROCESS',policy='PRESERVE_VERIFIED',pid=os.getpid(),source_sha256=src['source_sha256'],
                contract_sha256=pin,readback=observed)
