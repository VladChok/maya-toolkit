"""One embedded BaseColor on UV0. Validate the converter output before binding the staged FBX."""
import hashlib
from pathlib import Path
import re

from ..mirror_texture_transfer.files import sha256
from ..shared_asset import artifact, require

PROFILE = 'embedded-basecolor-mipmap/1'
SAMPLER = {'magFilter':9729, 'minFilter':9987, 'wrapS':10497, 'wrapT':10497}


def converted_texture(folder, manifest, source):
    texture = source['texture']
    digest = texture['image_sha256']
    require(isinstance(digest,str) and re.fullmatch('[0-9a-f]{64}',digest)
            and texture['sampler'] == SAMPLER and texture['texcoord'] == 0
            and texture['color_space'] == 'sRGB', 'HOLD_PROJECT_SAMPLER')
    path = artifact(folder, 'textures/'+digest[:24]+'.png')
    require(sha256(path)==digest and manifest['images']==[
        {'name':path.name,'sha256':digest,'size':path.stat().st_size}
    ], 'HOLD_PROJECT_PNG')
    name = source['material']['name']
    alias = 'MSMATP090000' + hashlib.sha256(name.encode('utf8')).hexdigest()[:12].upper()
    mats=manifest['materials']
    require(len(mats)==1 and mats[0]['source_material_index']==0 and mats[0]['name']==name
            and mats[0]['fbx_name']==alias and mats[0]['textures']=={'baseColor':path.name},
            'HOLD_PROJECT_MATERIAL_IDENTITY')
    return path,alias


def _graph(cmds, source, alias):
    from ..mirror_texture_transfer import maya
    shapes=cmds.ls(type='mesh',long=True,noIntermediate=True) or []
    require(len(shapes)==1 and not cmds.file(q=True,reference=True),'HOLD_PROJECT_SHAPE')
    om,_=maya._api()
    fn=om.MFnMesh(maya._shape(shapes[0]))
    groups,indices=fn.getConnectedShaders(0)
    require(len(groups)==1 and len(indices)==source['triangles'] and set(indices)=={0},'HOLD_PROJECT_FACE_BINDING')
    sg=om.MFnDependencyNode(groups[0]).name()
    nodes=cmds.listConnections(sg+'.surfaceShader',s=True,d=False) or []
    require(nodes==[alias],'HOLD_PROJECT_SHADER_IDENTITY')
    plug=alias+'.color'
    inputs=cmds.listConnections(plug,s=True,d=False,plugs=True) or []
    files=cmds.ls(type='file') or []
    require(len(files)==1 and inputs==[files[0]+'.outColor'], 'HOLD_PROJECT_FILE_BINDING')
    return fn,sg,files[0],len(indices),shapes[0]


def _mipmap(cmds,file):
    modes=cmds.attributeQuery('filterType',node=file,listEnum=True)[0].split(':')
    choices=[i for i,name in enumerate(modes) if name.lower().replace('-','')=='mipmap']
    require(len(choices)==1,'HOLD_NATIVE_MIPMAP_UNAVAILABLE')
    return choices[0],modes[choices[0]]


def bind(cmds, folder, manifest, source):
    path, alias = converted_texture(folder,manifest,source)
    _,_,file,_,_ = _graph(cmds,source,alias)
    # The trusted FBX writer strips texture paths. Reattach only its original connected
    # node, after proving the primitive, shader alias and embedded PNG identity.
    cmds.setAttr(file+'.fileTextureName',str(path),type='string')
    cmds.setAttr(file+'.colorSpace','sRGB',type='string')
    cmds.setAttr(file+'.filterType',_mipmap(cmds,file)[0])
    return verify(cmds,folder,source,path,alias)


def _fixed(cmds,node,settings):
    import numpy as np
    for key,value in settings.items():
        plug=node+'.'+key
        require(not cmds.listConnections(plug,source=True,destination=False)
                and np.allclose(np.ravel(cmds.getAttr(plug)),np.ravel(value),rtol=0,atol=1e-7),
                'HOLD_PROJECT_DRIVEN_OR_NONDEFAULT '+key)


def verify(cmds,folder,source,texture_path,alias):
    from ..visual_inspector.inventory import _material
    path=Path(texture_path)
    expected='MSMATP090000'+hashlib.sha256(source['material']['name'].encode('utf8')).hexdigest()[:12].upper()
    require(alias==expected and source['texture']['sampler']==SAMPLER and source['texture']['texcoord']==0
            and source['texture']['color_space']=='sRGB' and path.is_relative_to(folder)
            and artifact(folder,path.relative_to(folder).as_posix())==path,'HOLD_PROJECT_GRAPH_SOURCE')
    fn,sg,file,count,shape=_graph(cmds,source,alias)
    mode, label = _mipmap(cmds,file)
    require(Path(cmds.getAttr(file+'.fileTextureName'))==path and cmds.getAttr(file+'.colorSpace')=='sRGB'
            and cmds.getAttr(file+'.colorManagementEnabled'), 'HOLD_PROJECT_FILE_LOCATION')
    _fixed(cmds,file,dict(colorGain=(1,1,1),colorOffset=(0,0,0),invert=False,uvTilingMode=0,
                          useFrameExtension=False,filterType=mode,filter=1,filterOffset=0))
    uv=cmds.listConnections(file+'.uvCoord',s=True,d=False,plugs=True) or []
    require(len(uv)==1 and uv[0].endswith('.outUV'),'HOLD_PROJECT_UV_PLACEMENT')
    place=uv[0].rsplit('.',1)[0]
    require(cmds.nodeType(place)=='place2dTexture'
            and cmds.isConnected(place+'.outUvFilterSize',file+'.uvFilterSize')
            and cmds.getAttr(place+'.wrapU') and cmds.getAttr(place+'.wrapV')
            and list(fn.getUVSetNames())==[fn.currentUVSetName()], 'HOLD_PROJECT_UV_PLACEMENT')
    _fixed(cmds,place,dict(coverage=(1,1),translateFrame=(0,0),rotateFrame=0,mirrorU=False,mirrorV=False,
                          stagger=False,wrapU=True,wrapV=True,repeatUV=(1,1),offset=(0,0),rotateUV=0,noiseUV=(0,0)))
    linked=cmds.uvLink(query=True,texture=file) or []
    require(len(linked)==1 and linked[0].endswith('.uvSet[0].uvSetName')
            and cmds.ls(linked[0].partition('.uvSet[')[0],long=True)==[shape], 'HOLD_PROJECT_UV_OWNER')
    actual=_material(cmds,sg,folder)
    require(actual.get('sha256')==source['texture']['image_sha256'] and actual['file_node']==file
            and cmds.getAttr(file+'.filterType')==mode,
            'HOLD_PROJECT_NATIVE_MATERIAL')
    return dict(profile=PROFILE, material=source['material']['name'], shader=alias, group=sg, file=file,
                image_sha256=sha256(path), color_space='sRGB', faces=count, uv_set=fn.currentUVSetName(),
                placement=place, wrap=['REPEAT','REPEAT'], sampler=dict(SAMPLER), maya_filter=label,
                maya_filter_value=mode, sampling_equivalence='NOT_VERIFIED')


def check_capture(source, binding, package):
    """Require actual shader, file and assigned image provenance in the published native capture."""
    mats=package['materials']
    material=mats.get(binding['group'],{})
    digest=source['texture']['image_sha256']
    require(binding['profile']==PROFILE and binding['sampler']==source['texture']['sampler']==SAMPLER
            and binding['sampling_equivalence']=='NOT_VERIFIED'
            and binding['material']==source['material']['name'] and binding['color_space']=='sRGB'
            and binding['maya_filter'].lower().replace('-','')=='mipmap' and binding['wrap']==['REPEAT','REPEAT']
            and binding['faces']==source['triangles'] and len(mats)==1 and binding['shader']==material.get('shader')
            and binding['file']==material.get('file_node') and binding['image_sha256']==material.get('sha256')==digest
            and material['source']=='file_png' and material['capture_source']=='bound_file_sampler'
            and package['inputs']['project_basecolor']==digest and package.get('project_material')==binding,
            'HOLD_PROJECT_CAPTURE_MATERIAL')
