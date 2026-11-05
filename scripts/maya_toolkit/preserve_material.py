"""Maya/Arnold graph for the bounded opaque metallic-roughness profile.
The normal texture is expanded in the authored glTF basis, independent of Maya's UV tangent generator.
"""
from pathlib import Path
import re
import numpy as np
from .shared_asset import require

FRAMES = ('GltfTangent', 'GltfBitangent', 'GltfNormal')
SLOTS = {'baseColor':('PbrBase','sRGB'), 'metallicRoughness':('PbrMR','Raw'), 'normal':('PbrNormal','Raw')}


def configure_renderer(cmds):
    """Private QA process only. Resolve pinned PNGs directly, without external .tx caches."""
    import mtoa.core
    mtoa.core.createOptions()
    cmds.setAttr('defaultRenderGlobals.currentRenderer','arnold',type='string')
    for key in ('autotx','use_existing_tiled_textures'):
        cmds.setAttr('defaultArnoldRenderOptions.'+key,False)
    require(cmds.colorManagementPrefs(q=True,cmEnabled=True) and
            cmds.colorManagementPrefs(q=True,renderingSpaceName=True)=='ACEScg','HOLD_RENDER_COLOR_CONFIG')


def basis(source):
    a=source['attributes']
    tangent=a['TANGENT']
    normal=a['NORMAL']
    return (tangent[:,:3], np.cross(normal,tangent[:,:3])*tangent[:,3:4], normal)


def network():
    nodes={'PbrSurface':'standardSurface','PbrSG':'shadingEngine','PbrUV':'place2dTexture',
           'PbrTwice':'multiplyDivide','PbrSigned':'plusMinusAverage','PbrSum':'plusMinusAverage',
           'PbrWorld':'aiSpaceTransform'}
    nodes.update({name:'file' for name,_ in SLOTS.values()})
    links={'PbrSG.surfaceShader':'PbrSurface.outColor',
           'PbrSurface.baseColor':'PbrBase.outColor','PbrSurface.specularRoughness':'PbrMR.outColorG',
           'PbrSurface.metalness':'PbrMR.outColorB','PbrTwice.input1':'PbrNormal.outColor',
           'PbrSigned.input3D[0]':'PbrTwice.output','PbrWorld.input':'PbrSum.output3D',
           'PbrSurface.normalCamera':'PbrWorld.outValue'}
    values={'PbrSurface.base':1.,'PbrSurface.specular':1.,'PbrSurface.specularIOR':1.5,
            'PbrSurface.coat':0.,'PbrSurface.transmission':0.,'PbrSurface.subsurface':0.,'PbrSurface.emission':0.,
            'PbrSurface.opacity':(1,1,1),'PbrSurface.specularColor':(1,1,1),'PbrTwice.operation':1,
            'PbrTwice.input2':(2,2,2),'PbrSigned.operation':2,'PbrSigned.input3D[1]':(1,1,1),
            'PbrSum.operation':1,'PbrWorld.normalize':True,'PbrWorld.scale':1.,
            'PbrUV.repeatUV':(1,1),'PbrUV.offset':(0,0),'PbrUV.coverage':(1,1),
            'PbrUV.wrapU':True,'PbrUV.wrapV':True,'PbrUV.mirrorU':False,'PbrUV.mirrorV':False,
            'PbrUV.rotateFrame':0.,'PbrUV.rotateUV':0.,'PbrUV.translateFrame':(0,0),'PbrUV.noiseUV':(0,0),'PbrUV.stagger':False}
    for name,_ in SLOTS.values():
        links[name+'.uvCoord']='PbrUV.outUV'
        links[name+'.uvFilterSize']='PbrUV.outUvFilterSize'
        values.update({name+'.uvTilingMode':0,name+'.useFrameExtension':False,name+'.alphaIsLuminance':False,
                       name+'.colorGain':(1,1,1),name+'.colorOffset':(0,0,0),name+'.invert':False})
    for i,frame in enumerate(FRAMES):
        reader=frame+'Read';mul=frame+'Term'
        nodes.update({reader:'aiUserDataColor',mul:'multiplyDivide'})
        links[mul+'.input1']=reader+'.outColor'
        for axis in 'XYZ':
            links[mul+'.input2'+axis]='PbrSigned.output3D'+'xyz'[i]
        links['PbrSum.input3D['+str(i)+']']=mul+'.output'
        values[reader+'.attribute']=frame
        values[mul+'.operation']=1
    return nodes,links,values


def choice(cmds,plug,label):
    n,a=plug.split('.')
    options=cmds.attributeQuery(a,node=n,listEnum=True)[0].lower().split(':')
    return options.index(label)


def graph(cmds, folder, source, *, create, prefix=''):
    """Build or inspect one graph. The optional prefix distinguishes QA material instances."""
    require(isinstance(prefix, str) and (not prefix or re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,48}_', prefix)),
            'HOLD_PBR_PREFIX')
    nodes,links,values=network()
    nodes = {prefix + name: kind for name, kind in nodes.items()}
    links = {prefix + dest: prefix + src for dest, src in links.items()}
    values = {prefix + plug: value for plug, value in values.items()}
    shader = prefix + 'PbrSurface'
    if create:
        for name,kind in nodes.items():
            require(not cmds.objExists(name),'HOLD_NODE_COLLISION')
            if kind=='shadingEngine':
                node=cmds.sets(renderable=True,noSurfaceShader=True,empty=True,name=name)
            else:
                mode='asShader' if kind=='standardSurface' else 'asTexture' if kind=='file' else 'asUtility'
                options={mode:True}
                if kind=='file':
                    options['isColorManaged']=True
                node=cmds.shadingNode(kind,name=name,**options)
            require(node==name,'HOLD_NODE_COLLISION')
        cmds.addAttr(shader,longName='gltfMaterialName',dataType='string')
    values[shader+'.gltfMaterialName']=source['material'].get('name','')
    require(all(cmds.objExists(n) and cmds.nodeType(n)==k for n,k in nodes.items()),'HOLD_PBR_NODE')
    for key,label in [('type','normal'),('from','object'),('to','world')]:
        plug = prefix+'PbrWorld.'+key
        values[plug]=choice(cmds,plug,label)
    if create:
        for dest,src in links.items():
            cmds.connectAttr(src,dest)
        for plug,value in values.items():
            if isinstance(value,str):cmds.setAttr(plug,value,type='string')
            elif isinstance(value,tuple):cmds.setAttr(plug,*value)
            else:cmds.setAttr(plug,value)
    for dest,src in links.items():
        require(cmds.isConnected(src,dest,ignoreUnitConversion=False),'HOLD_PBR_EDGE '+dest)
    for plug,value in values.items():
        actual=cmds.getAttr(plug)
        require(not cmds.listConnections(plug,source=True,destination=False),'HOLD_DRIVEN_SETTING '+plug)
        if isinstance(value,str):ok=actual==value
        else:ok=np.allclose(np.ravel(actual),np.ravel(value),atol=1e-6,rtol=0)
        require(ok,'HOLD_PBR_VALUE '+plug)
    for role,(node,space) in SLOTS.items():
        node = prefix + node
        path=folder/'textures'/(source['roles'][role]+'.png')
        if create:
            cmds.setAttr(node+'.fileTextureName',path.as_posix(),type='string')
            cmds.setAttr(node+'.colorSpace',space,type='string')
        require(Path(cmds.getAttr(node+'.fileTextureName'))==path and cmds.getAttr(node+'.colorSpace')==space,'HOLD_PBR_BINDING '+role)
        require(cmds.colorManagementPrefs(q=True,cmEnabled=True) and cmds.getAttr(node+'.colorManagementEnabled'),
                'HOLD_TEXTURE_COLOR_MANAGEMENT '+role)
    return dict(shader=shader,connections=links,parameters=values,
                slots={r:dict(node=prefix+n,color_space=c,sha256=source['roles'][r],texcoord=0,
                              channels={'baseColor':'RGB','metallicRoughness':'G=roughness,B=metallic','normal':'2*RGB-1; authored T,B,N'}[r])
                       for r,(n,c) in SLOTS.items()})


def verify_face_graphs(mesh, instance, names, source_materials, expected_groups):
    """Check every face against independently proven source-face order and indexed SG names."""
    groups, assignments = mesh.getConnectedShaders(instance)
    used = set(source_materials)
    require(len(assignments) == mesh.numPolygons == len(source_materials) > 0
            and used == set(expected_groups) and len(set(expected_groups.values())) == len(used),
            'HOLD_FACE_MATERIAL')
    connected = [names(group) for group in groups]
    require(set(connected) == set(expected_groups.values())
            and all(0 <= slot < len(connected) and connected[slot] == expected_groups[index]
                    for slot, index in zip(assignments, source_materials)), 'HOLD_FACE_MATERIAL')
    return len(assignments)
