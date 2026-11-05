"""Seal and independently reopen one diagnosed static mesh and its original textured FBX shader."""
import json
import os
from pathlib import Path
import tempfile

from .. import clean_handoff, portable_clean
from ..agent_inspector import scene_proof
from ..mirror_texture_transfer import maya
from ..mirror_texture_transfer.files import read_bound_json, sha256
from ..shared_asset import artifact, require, write_new
from . import project_material, store

SCHEMA = 'forge-static-diagnostic-scene/1'
CONTRACT = 'Contract.json'
SCENE = 'Scene.mb'
SOURCE = 'Source.glb'
IMAGE = 'BaseColor.png'
_STOCK = {'defaultLayer':'displayLayer','defaultRenderLayer':'renderLayer','layerManager':'displayLayerManager',
          'lightLinker1':'lightLinker','renderLayerManager':'renderLayerManager','defaultBrush':'brush'}
for _camera in ('persp','front','side','top'):
    _STOCK['|'+_camera] = 'transform'
    _STOCK[f'|{_camera}|{_camera}Shape'] = 'camera'


def _dependencies(cmds, expected):
    cmds.filePathEditor(refresh=True)
    files = []
    for directory in cmds.filePathEditor(query=True, listDirectories='') or []:
        entries = cmds.filePathEditor(query=True, listFiles=directory, withAttribute=True) or []
        require(len(entries)%2 == 0, 'HOLD_PROJECT_DEPENDENCY_LIST')
        files.extend((str(Path(directory)/name), attr) for name,attr in zip(entries[::2],entries[1::2]))
    require(files == expected and not cmds.file(q=True,reference=True), 'HOLD_PROJECT_EXTERNAL_DEPENDENCIES')


def _snapshot(cmds, data, binding, texture, *, reopened=False):
    from .diagnostic_maya import measure
    source = data[0]
    require(source['vertices'] <= 20000 and source['triangles'] <= 40000, 'HOLD_PROJECT_SEAL_BUDGET')
    actual = project_material.verify(cmds,texture.parent,source,texture,binding['shader'])
    require(actual == binding, 'HOLD_PROJECT_PORTABLE_BINDING')
    _dependencies(cmds,[(str(texture),binding['file']+'.fileTextureName')])
    _,comparison = measure(cmds,data)
    require(comparison['vertex_index_identity'] and comparison['normal_equivalence']
            and comparison['uv']=='VERIFIED_CORNERS', 'HOLD_PROJECT_PORTABLE_GEOMETRY')
    states = scene_proof.capture()
    require(len(states)==1, 'HOLD_PROJECT_SEAL_MESH')
    uid,state = next(iter(states.items()))
    require(not scene_proof.static_risks(cmds,state['node']), 'HOLD_PROJECT_SEAL_NONSTATIC')
    shape = state['shape']
    om,_ = maya._api()
    fn = om.MFnMesh(maya._shape(shape))
    require(not fn.getColorSetNames(), 'HOLD_PROJECT_SEAL_VERTEX_COLORS')
    groups,indices = fn.getConnectedShaders(0)
    require(len(groups)==1 and om.MFnDependencyNode(groups[0]).name()==binding['group']
            and len(indices)==source['triangles'] and set(indices)=={0}, 'HOLD_PROJECT_SEAL_FACE_BINDING')
    roles = {role:binding[role] for role in ('group','shader','file','placement')}
    # The bounded FBX graph may add one materialInfo. Refuse arbitrary new DG nodes, including hidden assets.
    infos = cmds.listConnections(binding['group'],type='materialInfo') or []
    require(len(set(infos))==1 and cmds.nodeType(binding['shader'])=='phong', 'HOLD_PROJECT_SEAL_SHADER_SCOPE')
    owned = {state['node'],shape,*roles.values(),*infos}
    defaults = set(cmds.ls(defaultNodes=True,long=True) or [])
    nodes = set(cmds.ls(dependencyNodes=True,long=True) or [])
    stock = {name for name,kind in _STOCK.items() if name in nodes and cmds.nodeType(name)==kind}
    scripts = cmds.ls(type='script') or []
    # A fresh empty Maya 2026.3 batch MB emits these exact two inert configuration records on save.
    # The input FBX may supply no script, including one borrowing either reserved name.
    expected_scripts = {'sceneConfigurationScriptNode':(6,'playbackOptions -min 1 -max 120 -ast 1 -aet 200 '),
                        'uiConfigurationScriptNode':(3,'// Maya Mel UI Configuration File.\n// No UI generated in batch mode.\n')}
    require(not scripts or reopened and set(scripts)==set(expected_scripts),'HOLD_PROJECT_NATIVE_SCRIPT')
    for node in scripts:
        kind,body = expected_scripts[node]
        require(cmds.getAttr(node+'.scriptType')==kind and cmds.getAttr(node+'.sourceType')==0
                and cmds.getAttr(node+'.before')==body and not cmds.getAttr(node+'.after')
                and not cmds.listConnections(node,source=True,destination=False), 'HOLD_PROJECT_NATIVE_SCRIPT_BODY')
    stock.update(scripts)
    require(nodes - defaults - stock == owned, 'HOLD_PROJECT_SEAL_FOREIGN_NODES '+str(sorted(nodes-defaults-stock-owned)))
    graph = {role:{'name':node,'uuid':scene_proof.uuid(cmds,node),'type':cmds.nodeType(node)}
             for role,node in roles.items()}
    shader = roles['shader']
    graph['phong_parameters'] = json.loads(json.dumps({attr:cmds.getAttr(shader+'.'+attr) for attr in (
        'ambientColor','incandescence','transparency','diffuse','translucence','specularColor',
        'cosinePower','reflectivity','reflectedColor')},allow_nan=False))
    data_mesh = clean_handoff.mesh_data(om,cmds,fn,state,uid)
    data_mesh['face_groups'] = [graph['group']['uuid']]*len(indices)
    data_mesh['active_uv'] = fn.currentUVSetName()
    return dict(mesh=data_mesh, graph=graph, surroundings=scene_proof.surroundings(cmds)),comparison


def _custody(folder, seal_pin, source_pin):
    inventory = store.inventory(folder)
    require(inventory.get(CONTRACT)==seal_pin and set(inventory)=={CONTRACT,SCENE,SOURCE,IMAGE}
            and {p.name for p in folder.iterdir()}==set(inventory), 'HOLD_PROJECT_SEAL_MEMBERS')
    record = read_bound_json(artifact(folder,CONTRACT),seal_pin)
    require(record['schema']==SCHEMA and record['source_sha256']==source_pin
            and record['binding']['sampling_equivalence']=='NOT_VERIFIED', 'HOLD_PROJECT_SEAL')
    expected = {CONTRACT:seal_pin, SCENE:record['scene_sha256'], SOURCE:source_pin, IMAGE:record['image_sha256']}
    require(inventory==expected, 'HOLD_PROJECT_SEAL_MEMBERS')
    return record


def seal(cmds,source,pin,data,binding,texture,folder,host):
    """Save only the disposable process's scene. Its original file node is restored before capture."""
    qa = Path(os.environ['MAYA_APP_DIR']).parent
    clean_handoff.qa_host(qa,host)
    source,texture,folder = map(store.local,(source,texture,folder))
    require(not folder.exists() and folder.parent.is_dir() and not folder.is_relative_to(source.parent)
            and sha256(source)==pin and sha256(texture)==data[0]['texture']['image_sha256']==binding['image_sha256'],
            'HOLD_PROJECT_SEAL_INPUT')
    baseline,_ = _snapshot(cmds,data,binding,texture)
    file = binding['file']
    raw = cmds.getAttr(file+'.fileTextureName')
    space = cmds.getAttr(file+'.colorSpace')
    with tempfile.TemporaryDirectory(dir=folder.parent) as work:
        staged = Path(work)/'bundle'
        staged.mkdir()
        portable_clean.copy_checked(source,staged/SOURCE,pin)
        portable_clean.copy_checked(texture,staged/IMAGE,binding['image_sha256'])
        try:
            cmds.setAttr(file+'.fileTextureName','',type='string')
            cmds.setAttr(file+'.colorSpace',space,type='string')
            require(not cmds.getAttr(file+'.fileTextureName'),'HOLD_PROJECT_SEAL_DETACH')
            _dependencies(cmds,[])
            cmds.file(rename=str(staged/SCENE))
            cmds.file(save=True,type='mayaBinary')
        finally:
            cmds.setAttr(file+'.fileTextureName',raw,type='string')
            cmds.setAttr(file+'.colorSpace',space,type='string')
        require(project_material.verify(cmds,texture.parent,data[0],texture,binding['shader'])==binding,
                'HOLD_PROJECT_SEAL_RESTORE')
        record = dict(schema=SCHEMA, producer_pid=os.getpid(), source_sha256=pin, scene_sha256=sha256(staged/SCENE),
                      image_sha256=binding['image_sha256'], binding=binding, baseline=baseline,
                      host={k:host[k] for k in ('mayapy_sha256','maya_exe_sha256')})
        write_new(staged/CONTRACT,record)
        checksum = sha256(staged/CONTRACT)
        _custody(staged,checksum,pin)
        require(sha256(source)==pin and sha256(texture)==record['image_sha256'],'HOLD_PROJECT_SEAL_CHANGED_SOURCE')
        staged.rename(folder)
        try:
            _custody(folder,checksum,pin)
        except (OSError,ValueError):
            folder.rename(Path(work)/'rejected')
            raise
        return checksum


def reopen(cmds,folder,seal_pin,source_pin,qa,host):
    """Open private copies of the pinned bytes in a new process. Rebind only the verified local PNG."""
    from .diagnostic_maya import source_record
    folder,qa = map(store.local,(folder,qa))
    clean_handoff.qa_host(qa,host)
    record = _custody(folder,seal_pin,source_pin)
    require(record['host']=={k:host[k] for k in ('mayapy_sha256','maya_exe_sha256')}
            and record['producer_pid']!=os.getpid() and not cmds.file(q=True,sceneName=True)
            and not cmds.ls(type='mesh'), 'HOLD_PROJECT_FRESH_PROCESS')
    staged = Path(tempfile.mkdtemp(dir=qa/'workspace'))
    pins = {SOURCE:source_pin, SCENE:record['scene_sha256'], IMAGE:record['image_sha256']}
    for name,pin in pins.items():
        portable_clean.copy_checked(artifact(folder,name),staged/name,pin)
    data = source_record(staged/SOURCE,source_pin)
    require(data[0]['texture']['image_sha256']==record['image_sha256'], 'HOLD_PROJECT_EMBEDDED_BASECOLOR')
    cmds.file(str(staged/SCENE),open=True,force=True,type='mayaBinary',executeScriptNodes=False,loadReferenceDepth='none')
    _dependencies(cmds,[])
    file = record['binding']['file']
    require(cmds.ls(type='file')==[file] and not cmds.getAttr(file+'.fileTextureName')
            and cmds.getAttr(file+'.colorSpace')=='sRGB','HOLD_PROJECT_SEALED_FILE')
    cmds.setAttr(file+'.fileTextureName',str(staged/IMAGE),type='string')
    cmds.setAttr(file+'.colorSpace','sRGB',type='string')
    actual,comparison = _snapshot(cmds,data,record['binding'],staged/IMAGE,reopened=True)
    expected = record['baseline']
    require(actual['graph']==expected['graph'] and actual['surroundings']==expected['surroundings'],
            'HOLD_PROJECT_SEAL_GRAPH_OR_DAG')
    clean_handoff.assert_equal(expected['mesh'],actual['mesh'])
    _custody(folder,seal_pin,source_pin)
    require(all(sha256(artifact(staged,name))==pin for name,pin in pins.items()), 'HOLD_CHANGED_STAGED_PROJECT_SCENE')
    return dict(status='VERIFIED_THIS_PROCESS', contract_sha256=seal_pin, source_sha256=source_pin,
                scene_sha256=record['scene_sha256'], image_sha256=record['image_sha256'],
                producer_pid=record['producer_pid'], reader_pid=os.getpid(), binding=record['binding'], comparison=comparison)
