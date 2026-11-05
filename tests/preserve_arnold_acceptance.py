"""Read the native renderer translation of a verified, reopened scene. QA tests only."""
from pathlib import Path
import ctypes
import numpy as np
from maya_toolkit.shared_asset import require
from maya_toolkit.mirror_texture_transfer.files import sha256


def verify(cmds, qa, folder, src):
    import arnold as ai
    # Only load the export we generate in this private QA directory.
    output = qa/'workspace'/'Reopened.ass'
    require(not output.exists(), 'HOLD_EXISTING_TRANSLATION')
    cmds.select('|'+src['name'], replace=True)
    cmds.arnoldExportAss(f=str(output), s=True, mask=65535, lightLinks=0, shadowLinks=0)
    # MtoA owns the active Arnold session. This test owns only its new universe.
    universe = ai.AiUniverse()
    try:
        require(ai.AiSceneLoad(universe, str(output)), 'HOLD_ARNOLD_LOAD')

        def node(name):
            result = ai.AiNodeLookUpByName(universe, name)
            require(result, 'HOLD_ARNOLD_NODE '+name)
            return result

        def link(owner, plug, expected, index=None):
            component = ctypes.c_int(-1)
            other = ai.AiNodeGetLink(node(owner), plug, ctypes.byref(component))
            require(other and ai.AiNodeGetName(other)==expected and
                    (index is None or component.value==index), 'HOLD_ARNOLD_LINK '+owner+'.'+plug)

        shape = node(src['name']+'Shape')
        def array(key, get, fields=''):
            values = ai.AiNodeGetArray(shape,key)
            require(values, 'HOLD_ARNOLD_ARRAY '+key)
            items = [get(values,i) for i in range(ai.AiArrayGetNumElements(values))]
            return np.array([[getattr(v,c) for c in fields] for v in items] if fields else items)

        faces = src['faces']
        attr = src['attributes']
        require(np.array_equal(array('vidxs',ai.AiArrayGetUInt), faces.ravel()) and
                np.array_equal(array('nsides',ai.AiArrayGetUInt), np.full(len(faces),3)), 'HOLD_ARNOLD_INDICES')
        uv = array('uvlist',ai.AiArrayGetVec2,'xy')[array('uvidxs',ai.AiArrayGetUInt)]
        uv[:,1] = 1-uv[:,1]
        uv_error = float(abs(uv-attr['TEXCOORD_0'][faces.ravel()]).max())
        require(uv_error<=1e-5, 'HOLD_ARNOLD_UV')
        t = attr['TANGENT']
        expected = (t[:,:3], np.cross(attr['NORMAL'],t[:,:3])*t[:,3:4], attr['NORMAL'])
        frame_errors = {}
        for i,(name,values) in enumerate(zip(('GltfTangent','GltfBitangent','GltfNormal'),expected)):
            actual = array(name,ai.AiArrayGetRGBA,'rgb')
            require(actual.shape==values.shape,'HOLD_ARNOLD_FRAME_SIZE')
            frame_errors[name]=float(abs(actual-values).max())
            require(frame_errors[name]<=1e-6,'HOLD_ARNOLD_FRAME '+name)
            require(ai.AiNodeGetStr(node(name+'Read'),'attribute')==name,'HOLD_ARNOLD_USER_DATA')
            link(name+'Term','input1',name+'Read')
            for channel in 'rgb':
                link(name+'Term','input2.'+channel,'PbrSigned',i)
            link('PbrSum','input'+str(i+1),name+'Term')

        link('PbrSurface','base_color','PbrBase')
        link('PbrSurface','specular_roughness','PbrMR',1)
        link('PbrSurface','metalness','PbrMR',2)
        link('PbrSurface','normal','PbrWorld')
        link('PbrWorld','input','PbrSum')
        link('PbrSigned','input1','PbrTwice')
        link('PbrTwice','input1','PbrNormal')
        require(ai.AiNodeGetStr(node('defaultColorMgtGlobals'),'color_space_linear')=='ACEScg','HOLD_ARNOLD_RENDER_SPACE')
        roles={}
        for role,name,space in [('baseColor','PbrBase','sRGB'),('metallicRoughness','PbrMR','Raw'),('normal','PbrNormal','Raw')]:
            image=node(name)
            path=Path(ai.AiNodeGetStr(image,'filename'))
            digest=src['roles'][role]
            require(path==folder/'textures'/(digest+'.png') and sha256(path)==digest and
                    ai.AiNodeGetStr(image,'color_space')==space, 'HOLD_ARNOLD_IMAGE '+role)
            roles[role]=dict(sha256=digest,color_space=space)
        return dict(translation_sha256=sha256(output),renderer='Arnold',source_sha256=src['source_sha256'],
                    status='VERIFIED_TRANSLATED_GRAPH',oriented_faces=len(faces),frame_max_error=frame_errors,
                    uv_max_error=uv_error,roles=roles)
    finally:
        ai.AiUniverseDestroy(universe)
