"""QA-only dual-material fixture and source-to-Maya graph proof. No new import route.

Build derives a controlled GLB and native scene from the verified CC0 Avocado copy.
Read must run in a new mayapy. It also exercises two deliberately wrong bindings.
"""
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import zlib

import numpy as np
from maya_toolkit import clean_handoff, portable_clean, preserve_material as pbr, preserve_scene, shared_asset
from maya_toolkit.mirror_texture_transfer import maya as mesh_api
from maya_toolkit.mirror_texture_transfer.files import read_bound_json, sha256

require = shared_asset.require
ROLES = list(pbr.SLOTS)
PREFIXES = ('', 'Second_')


def color_png(rgb):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return (bytes.fromhex('89504e470d0a1a0a') + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(bytes([0, *rgb]))) + chunk(b'IEND', b''))


def make_fixture(raw, src):
    length = struct.unpack_from('<I',raw,12)[0]
    doc = json.loads(raw[20:20+length])
    blob = bytearray(raw[28+length:28+length+doc['buffers'][0]['byteLength']])

    def buffer_view(data):
        blob.extend(bytes(-len(blob) % 4))
        doc['bufferViews'].append(dict(buffer=0,byteOffset=len(blob),byteLength=len(data)))
        blob.extend(data)
        return len(doc['bufferViews']) - 1

    second_textures = []
    for color in [(33, 150, 201), (128, 0, 240), (127, 128, 255)]:
        view = buffer_view(color_png(color))
        doc['images'].append(dict(bufferView=view, mimeType='image/png'))
        doc['textures'].append(dict(source=len(doc['images'])-1))
        second_textures.append(dict(index=len(doc['textures'])-1))
    doc['materials'].append(dict(name='Second',normalTexture=second_textures[2],pbrMetallicRoughness=dict(
        baseColorTexture=second_textures[0],metallicRoughnessTexture=second_textures[1])))
    first = doc['meshes'][0]['primitives'][0]
    primitives = []
    for index, faces in enumerate(np.array_split(src['faces'], 2)):
        data = faces.astype('<u2')
        view = buffer_view(data.tobytes())
        doc['accessors'].append(dict(bufferView=view,componentType=5123,count=data.size,type='SCALAR'))
        primitives.append(dict(first, material=index, indices=len(doc['accessors'])-1))
    doc['meshes'][0]['primitives'] = primitives
    doc['buffers'][0]['byteLength'] = len(blob)
    blob.extend(bytes(-len(blob) % 4))
    meta = json.dumps(doc).encode()
    meta += b' ' * (-len(meta) % 4)
    return (struct.pack('<4sIII4s',b'glTF',2,28+len(meta)+len(blob),len(meta),b'JSON') + meta
            + struct.pack('<I4s',len(blob),b'BIN\0') + blob)


def reference(folder, pin):
    from mesh_scout_preserve import read_embedded_glb
    doc, view, array = read_embedded_glb(folder/'Source.glb',pin)
    primitives = doc['meshes'][0]['primitives']
    require(len(primitives)==len(doc['materials'])==2 and primitives[0]['attributes']==primitives[1]['attributes'],
            'HOLD_MULTI_PBR_TEST_PROFILE')
    attributes = primitives[0]['attributes']
    attrs = {key:array(attributes[key],width) for key,width in dict(POSITION=3,TANGENT=4,NORMAL=3,TEXCOORD_0=2).items()}
    faces = []
    materials = []
    for primitive in primitives:
        triangles = array(primitive['indices'],1,True).reshape(-1,3)
        faces.extend(triangles)
        materials.extend([primitive['material']]*len(triangles))
    node = doc['nodes'][0]
    src = dict(name=node['name'],translation=np.array(node.get('translation',[0,0,0])),
               rotation=node['rotation'],faces=np.array(faces),attributes=attrs)
    refs = []
    images = {}
    for mat in doc['materials']:
        p = mat['pbrMetallicRoughness']
        slots = {}
        for key, entry in zip(ROLES, (p['baseColorTexture'], p['metallicRoughnessTexture'], mat['normalTexture'])):
            require(entry.get('texCoord',0)==0,'HOLD_UV_SET')
            image = doc['images'][doc['textures'][entry['index']]['source']]
            require(image['mimeType']=='image/png','HOLD_EMBEDDED_PNG')
            data = bytes(view(image['bufferView'])[0])
            slots[key] = hashlib.sha256(data).hexdigest()
            images[slots[key]] = data
        refs.append(dict(roles=slots,material=mat))
    return src, materials, refs, images


def check_arnold(cmds, qa, folder, graphs, assignments):
    import arnold as ai
    import ctypes
    ass = qa/'workspace'/'Verified-Multi-PBR.ass'
    require(not ass.exists(),'HOLD_TEST_FILE_EXISTS')
    cmds.select('|Avocado',replace=True)
    cmds.arnoldExportAss(f=str(ass),s=True,mask=65535,lightLinks=0,shadowLinks=0)
    universe = ai.AiUniverse()
    try:
        require(ai.AiSceneLoad(universe,str(ass)),'HOLD_ARNOLD_LOAD')

        def node(name):
            found=ai.AiNodeLookUpByName(universe,name)
            require(found,'HOLD_ARNOLD_MISSING '+name)
            return found

        shape=node('AvocadoShape')
        shaders=ai.AiNodeGetArray(shape,'shader')
        indices=ai.AiNodeGetArray(shape,'shidxs')
        require(ai.AiArrayGetNumElements(shaders)==2 and ai.AiArrayGetNumElements(indices)==len(assignments),
                'HOLD_ARNOLD_MATERIAL_COUNT')
        from ctypes import cast, POINTER
        names=[ai.AiNodeGetName(cast(ai.AiArrayGetPtr(shaders,i),POINTER(ai.AtNode))) for i in range(2)]
        for i,slot in enumerate(assignments):
            require(names[ai.AiArrayGetByte(indices,i)]==PREFIXES[slot]+'PbrSurface','HOLD_ARNOLD_FACE_MATERIAL')
        for prefix,graph in zip(PREFIXES,graphs):
            for parm,source,c in [('base_color','PbrBase',None),('metalness','PbrMR',2),
                                  ('specular_roughness','PbrMR',1),('normal','PbrWorld',None)]:
                channel=ctypes.c_int(-1)
                upstream=ai.AiNodeGetLink(node(prefix+'PbrSurface'),parm,ctypes.byref(channel))
                require(upstream and ai.AiNodeGetName(upstream)==prefix+source and (c is None or c==channel.value),
                        'HOLD_ARNOLD_LINK '+parm)
            for slot in graph.values():
                image=node(slot['node'])
                image_path=Path(ai.AiNodeGetStr(image,'filename'))
                require(image_path==folder/'textures'/(slot['sha256']+'.png') and sha256(image_path)==slot['sha256']
                        and ai.AiNodeGetStr(image,'color_space')==slot['color_space'],'HOLD_ARNOLD_IMAGE')
        return dict(translation_sha256=sha256(ass),matched_faces=len(assignments),shaders=names)
    finally:
        ai.AiUniverseDestroy(universe)


def build(folder, original, pin, qa):
    _,cmds=mesh_api._api()
    seal, _ = preserve_scene.custody(original,pin)
    staged = qa/'workspace'/'test-source.mb'
    portable_clean.copy_checked(original/portable_clean.SCENE,staged,seal['scene_sha256'])
    preserve_scene.open_verified(original/portable_clean.SCENE,staged,pin,qa)
    original_src = preserve_scene.original(original,seal['source_sha256'])
    folder.mkdir()
    (folder/'textures').mkdir()
    (folder/'Source.glb').write_bytes(make_fixture((original/'Source.glb').read_bytes(),original_src))
    source_pin = sha256(folder/'Source.glb')
    src, materials, refs, images = reference(folder,source_pin)
    for checksum, data in images.items():
        (folder/'textures'/(checksum+'.png')).write_bytes(data)
    shape='|Avocado|AvocadoShape'
    for role,(node,space) in pbr.SLOTS.items():
        cmds.setAttr(node+'.fileTextureName',(folder/'textures'/(refs[0]['roles'][role]+'.png')).as_posix(),type='string')
        cmds.setAttr(node+'.colorSpace',space,type='string')
    pbr.graph(cmds,folder,refs[1],create=True,prefix='Second_')
    second_faces=[shape+'.f['+str(i)+']' for i,index in enumerate(materials) if index==1]
    cmds.sets(second_faces,e=True,forceElement='Second_PbrSG')
    for name,_ in pbr.SLOTS.values():
        cmds.uvLink(make=True,texture='Second_'+name,uvSet=shape+'.uvSet[0].uvSetName')
    cmds.file(rename=str(folder/'Fixture.mb'))
    cmds.file(save=True,type='mayaBinary')
    return dict(state='TEST_FIXTURE_ONLY',source_sha256=source_pin,scene_sha256=sha256(folder/'Fixture.mb'),
                donor_contract_sha256=pin,producer_pid=os.getpid())


def read(folder, record, water, qa):
    from mesh_scout_preserve import inspect_glb, profile
    om,cmds=mesh_api._api()
    require(record['producer_pid']!=os.getpid() and sha256(folder/'Fixture.mb')==record['scene_sha256'],'HOLD_MESH_ID')
    src, assignments, refs, images=reference(folder,record['source_sha256'])
    try:
        inspect_glb(folder/'Source.glb',record['source_sha256'])
    except ValueError as exc:
        route=str(exc)
        require(route=='HOLD_NODE_OR_PRIMITIVE','HOLD_UNEXPECTED_TEST_REASON')
    else:
        raise AssertionError('Published importer profile changed; qualify this fixture again')
    for checksum in images:
        require(sha256(shared_asset.artifact(folder,'textures/'+checksum+'.png'))==checksum,'HOLD_TEXTURE_DIGEST')
    cmds.loadPlugin('mtoa',quiet=True)
    cmds.file(str(folder/'Fixture.mb'),open=True,force=True,executeScriptNodes=False,loadReferenceDepth='none')
    shape='|Avocado|AvocadoShape'
    geom=preserve_scene.geometry(shape,src,normalized=True)
    mesh=om.MFnMesh(mesh_api._shape(shape))
    groups={i:p+'PbrSG' for i,p in enumerate(PREFIXES)}

    def faces():
        return pbr.verify_face_graphs(mesh,0,lambda g:om.MFnDependencyNode(g).name(),assignments,groups)

    require(faces()==len(src['faces']),'HOLD_FACE_COUNT')
    graphs=[]
    for prefix,ref in zip(PREFIXES,refs):
        graph=pbr.graph(cmds,folder,ref,create=False,prefix=prefix)
        for slot in graph['slots'].values():
            uv=cmds.uvLink(q=True,texture=slot['node'])
            require(len(uv)==1 and uv[0].endswith('.uvSet[0].uvSetName')
                    and cmds.ls(uv[0].split('.uvSet[')[0],long=True)==[shape],'HOLD_UV_LINK')
        graphs.append(graph['slots'])
    arnold=check_arnold(cmds,qa,folder,graphs,assignments)
    failures=[]
    cmds.sets(shape+'.f[0]',e=True,forceElement=groups[1])
    try:
        faces()
    except ValueError as exc:
        require(str(exc)=='HOLD_FACE_MATERIAL','HOLD_UNEXPECTED_TEST_REASON')
        failures.append(str(exc))
    cmds.sets(shape+'.f[0]',e=True,forceElement=groups[0])
    cmds.connectAttr('PbrMR.outColorB','Second_PbrSurface.metalness',force=True)
    try:
        pbr.graph(cmds,folder,refs[1],create=False,prefix='Second_')
    except ValueError as exc:
        require(str(exc)=='HOLD_PBR_EDGE Second_PbrSurface.metalness','HOLD_UNEXPECTED_TEST_REASON')
        failures.append(str(exc))
    require(len(failures)==2,'HOLD_NEGATIVE_CONTROL')
    water_pin='b337e526fd6a162013c2984aeec163f5fbb4f717252724dfc3f3458bd51df94b'
    bottle=inspect_glb(water,water_pin)
    signs=bottle['attributes']['TANGENT'][bottle['faces'],3]
    mixed=np.where(np.any(signs!=signs[:,:1],axis=1))[0].tolist()
    require(len(mixed)==80 and 'MIXED_HANDEDNESS_WITHIN_FACE' in profile(bottle),'HOLD_WATERBOTTLE_REGRESSION')
    return dict(status='VERIFIED_MAYA_GRAPH_READBACK',scope='controlled source/material validator fixture',
                pid=os.getpid(),source_sha256=record['source_sha256'],face_counts=[assignments.count(i) for i in groups],
                geometry=geom,materials=graphs,arnold=arnold,negative_controls=failures,production_route=route,
                water_bottle=dict(source_sha256=water_pin,decision='HOLD',reasons=profile(bottle),mixed_faces=mixed))


if __name__=='__main__':
    phase, qa, host, host_pin, out, avocado, avocado_pin, water=sys.argv[1:]
    qa, out = Path(qa), Path(out)
    host = read_bound_json(Path(host),host_pin)
    clean_handoff.qa_host(qa,host,initialized=False)
    import maya.standalone
    maya.standalone.initialize(name='python')
    try:
        from maya import cmds
        cmds.workspace(str(qa/'workspace'),openWorkspace=True)
        clean_handoff.qa_host(qa,host)
        if phase=='build':
            result=build(out/'multi',Path(avocado),avocado_pin,qa)
        elif phase=='read':
            result=read(out/'multi',json.loads((out/'build-multi.json').read_bytes()),Path(water),qa)
        else:
            raise ValueError('HOLD_TEST_PHASE')
        shared_asset.write_new(out/(phase+'-multi.json'),result)
    finally:
        maya.standalone.uninitialize()
