"""Read-only static GLB diagnostics using the pinned Mesh Scout converter and native Maya tools."""
import hashlib
from pathlib import Path
from queue import Queue
import re
from types import SimpleNamespace

import numpy as np

from .. import preserve_scene
from ..agent_inspector.worker import run
from ..mirror_texture_transfer import maya
from ..mirror_texture_transfer.files import sha256
from ..shared_asset import require, verify_binary_fbx
from ..visual_inspector.analysis import open_package
from . import store
from . import project_material


def vector(values, width):
    arr = np.asarray(values, dtype=float)
    require(arr.shape == (width,) and np.isfinite(arr).all(), 'HOLD_DIAGNOSTIC_VECTOR')
    return arr


def source_record(source, pin):
    # Reuse the pinned parser. It excludes URIs, sparse/compressed accessors and malformed BIN ranges.
    from mesh_scout_preserve import read_embedded_glb, _keys
    import mesh_scout_forge
    reader = getattr(mesh_scout_forge, 'read_project_glb', None)
    if reader is None:  # The RC01 donor still supports the original image-free inputs.
        doc, _, array = read_embedded_glb(source, pin)
        texture = None
    else:
        doc, _, array, texture = reader(source, pin)
    allowed = 'asset scene scenes nodes meshes materials accessors bufferViews buffers'
    _keys(doc, allowed + (' images textures samplers' if texture else ''))
    require(doc.get('scene', 0) == 0 and len(doc['scenes']) == len(doc['nodes']) == len(doc['meshes']) == 1,
            'HOLD_DIAGNOSTIC_STATIC_SINGLE_MESH')
    scene, node, mesh = doc['scenes'][0], doc['nodes'][0], doc['meshes'][0]
    # Blender custom properties are descriptive only. No code, command or path is read from extras.
    _keys(scene, 'name nodes extras')
    _keys(node, 'name mesh translation rotation extras')
    _keys(mesh, 'name primitives extras')
    require(scene['nodes'] == [0] and node['mesh'] == 0 and len(mesh['primitives']) == 1,
            'HOLD_DIAGNOSTIC_HIERARCHY')
    prim = mesh['primitives'][0]
    _keys(prim, 'attributes indices mode material')
    attrs = prim['attributes']
    require(prim.get('mode', 4) == 4 and set(attrs) in ({'POSITION','NORMAL'}, {'POSITION','NORMAL','TEXCOORD_0'}),
            'HOLD_DIAGNOSTIC_ATTRIBUTES')
    used_views = {a['bufferView'] for a in doc['accessors']}
    if texture:
        used_views.add(texture['image_view'])
    require(set([prim['indices'], *attrs.values()]) == set(range(len(doc['accessors'])))
            and used_views == set(range(len(doc['bufferViews']))),
            'HOLD_DIAGNOSTIC_UNUSED_DATA')
    materials = doc.get('materials', [])
    require((not materials and 'material' not in prim) or (len(materials)==1 and prim.get('material')==0),
            'HOLD_DIAGNOSTIC_MATERIAL')
    if materials:
        mat = materials[0]
        _keys(mat, 'name doubleSided pbrMetallicRoughness' + (' alphaMode' if texture else ''))
        pbr = mat.get('pbrMetallicRoughness', {})
        _keys(pbr, 'baseColorFactor metallicFactor roughnessFactor' + (' baseColorTexture' if texture else ''))
        rgba = vector(pbr.get('baseColorFactor', [1]*4), 4)
        factors = vector([pbr.get('metallicFactor',1), pbr.get('roughnessFactor',1)], 2)
        require((rgba >= 0).all() and (rgba <= 1).all() and (factors >= 0).all() and (factors <= 1).all(),
                'HOLD_DIAGNOSTIC_MATERIAL')
    coords = array(attrs['POSITION'], 3)
    normals = array(attrs['NORMAL'], 3)
    uv = array(attrs['TEXCOORD_0'], 2) if 'TEXCOORD_0' in attrs else None
    indices = array(prim['indices'], 1, True).ravel()
    require(len(indices)%3==0 and indices.max()<len(coords) and len(normals)==len(coords)
            and np.isfinite(coords).all() and np.isfinite(normals).all()
            and (uv is None or (len(uv)==len(coords) and np.isfinite(uv).all())), 'HOLD_DIAGNOSTIC_ACCESSORS')
    rotation = vector(node.get('rotation',[0,0,0,1]),4)
    require(abs(np.linalg.norm(rotation)-1)<1e-5, 'HOLD_DIAGNOSTIC_ROTATION')
    translation = vector(node.get('translation',[0,0,0]),3)
    record = dict(node=node.get('name'), vertices=len(coords), triangles=len(indices)//3, uv0=uv is not None,
                  translation_m=translation.tolist(), rotation_xyzw=rotation.tolist(), material=materials[0] if materials else None,
                  texture_count=int(texture is not None), unit='m', up='y', scene_nodes=1, primitive_count=1)
    if texture:
        record['texture'] = texture
    return record, coords, normals, uv, indices


def measure(cmds, data):
    record, coords, normals, uv, source_ids = data
    shapes = cmds.ls(type='mesh', long=True, noIntermediate=True) or []
    require(len(shapes)==1 and (record.get('texture') or not cmds.ls(type='file')) and not cmds.file(q=True,reference=True),
            'HOLD_DIAGNOSTIC_SCENE')
    shape = shapes[0]
    om, _ = maya._api()
    fn = om.MFnMesh(maya._shape(shape))
    counts, ids = fn.getVertices()
    ids = np.asarray(ids,dtype=int)
    require(len(ids)==len(source_ids) and np.all(np.asarray(counts)==3),'HOLD_DIAGNOSTIC_FACE_COUNT')
    transform = shape.rsplit('|',1)[0]
    bounds = list(cmds.exactWorldBoundingBox(transform))
    native = dict(shape=shape, transform=transform, parent=transform.rsplit('|',1)[0] or None,
                  world_bounds_cm=bounds, unit=cmds.currentUnit(q=True,linear=True), up=cmds.upAxis(q=True,axis=True),
                  world_matrix=cmds.xform(transform,q=True,ws=True,matrix=True),
                  local_matrix=cmds.xform(transform,q=True,os=True,matrix=True),
                  rotate_pivot_cm=cmds.xform(transform,q=True,ws=True,rp=True),
                  scale_pivot_cm=cmds.xform(transform,q=True,ws=True,sp=True),
                  vertices=fn.numVertices, triangles=fn.numPolygons)
    require(native['unit']=='cm' and native['up']=='y','HOLD_DIAGNOSTIC_COORDINATES')
    matrix = preserve_scene.matrix(dict(rotation=record['rotation_xyzw'],translation=np.asarray(record['translation_m'])))
    world = coords.astype(float)*100 @ matrix[:3,:3]+matrix[3,:3]
    points = np.array([(p.x,p.y,p.z) for p in fn.getPoints(om.MSpace.kWorld)])
    error = float(np.abs(world[source_ids]-points[ids]).max())
    # Also report vertex splits/joins without interpreting them as artist repairs.
    comparison = dict(world_corner_error_cm=error, vertex_index_identity=bool(np.array_equal(ids,source_ids)
                     and fn.numVertices==len(coords)), source_vertices=len(coords), maya_vertices=fn.numVertices)
    require(np.isfinite(error) and error <= .001, 'HOLD_DIAGNOSTIC_ORIENTED_CORNERS '+str(error))
    _, nids = fn.getNormalIds()
    actual = np.array([(n.x,n.y,n.z) for n in fn.getNormals(om.MSpace.kWorld)])[list(nids)]
    expected = normals[source_ids] @ matrix[:3,:3]
    dot = (actual*expected).sum(axis=1)
    comparison.update(oriented_triangles=fn.numPolygons, min_normal_dot=float(dot.min()),
                      normal_equivalence=bool(np.all(np.abs(np.linalg.norm(actual,axis=1)-1)<1e-4)
                                               and np.all(np.abs(np.linalg.norm(expected,axis=1)-1)<1e-4)
                                               and dot.min()>.9999))
    supplied = fn.currentUVSetName()
    uv_counts, lookup = fn.getAssignedUVs(supplied)
    comparison['maya_assigned_uv_corners'] = len(lookup)
    if uv is None:
        require(not len(lookup),'HOLD_DIAGNOSTIC_SPURIOUS_UV')
        comparison['uv']='ABSENT_IN_SOURCE_AND_MAYA'
    else:
        require(list(uv_counts)==list(counts) and len(lookup)==len(ids),'HOLD_DIAGNOSTIC_UV_ASSIGNMENT')
        u,v = fn.getUVs(supplied)
        error_uv = float(np.abs(uv[source_ids]-np.column_stack((u,1-np.asarray(v)))[list(lookup)]).max())
        require(error_uv<=1e-5,'HOLD_DIAGNOSTIC_UV_CORNERS')
        comparison.update(uv='VERIFIED_CORNERS', max_uv_error=error_uv)
    return native, comparison


def diagnose(cmds, args, out, host):
    import mesh_scout_maya as bridge
    from mesh_scout_forge import COHORT
    source = Path(args['source'])
    pin = args['source_sha256']
    sid = args.get('sid_head', False)
    if sid:
        from . import sid_head
        data, colors, slots = sid_head.geometry(source, pin)
    else:
        data = source_record(source, pin)
    require(hashlib.sha256(Path(bridge.CONVERT).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
            == COHORT['maya_convert.py'], 'HOLD_BRIDGE_COHORT')
    q = Queue()
    bridge._convert_in_worker('diagnostic', source, out/'convert', q, clean_maya=False)
    _, fbx, metadata, error = q.get_nowait()
    require(not error, 'HOLD_DIAGNOSTIC_CONVERSION '+str(error))
    meta = store.read(metadata)
    textured = bool(data[0].get('texture'))
    require(meta['source_sha256']==pin and len(meta['images'])==int(textured) and meta['generated_fbx']=='import.fbx',
            'HOLD_DIAGNOSTIC_CONVERTER_BINDING')
    verify_binary_fbx(fbx)
    converted_pin = sha256(fbx)
    opts = SimpleNamespace(model=fbx,output=out/'agent',source=None,target=None,texture=None,history=None,
                           asset_profile=None,apply=False,dry_run=False,general_repair=False,visual_capture=True,
                           project_source=source,project_missing_uv_source=None if data[0]['uv0'] else pin)
    if sid:
        opts.project_head = (data, colors, slots, meta, out/'Vertex_Color')
        opts.head_receipt = source.parent/'Head_Receipt.json'
        opts.head_attachment = source.parent/'part-manifest.json'
    if textured:
        opts.project_basecolor, _ = project_material.converted_texture(fbx.parent, meta, data[0])
        opts.project_material_source = data[0]
        opts.project_conversion = meta
        opts.project_scene = (data,out/'material-scene',host)
    report = run(opts)
    require(report['status']=='INSPECTION_ONLY' and not report['actions'] and report['originals_unchanged'],
            'HOLD_DIAGNOSTIC_INSPECTION '+str(report.get('failure',{}).get('message','')))
    package, images = open_package(opts.output/'Visual',project_diagnostic=True)
    require(report['inputs']['model']==package['inputs']['model']==converted_pin
            and report['inputs']['project_source']==package['inputs']['project_source']==pin
            and package['package_id']==report['visual_package']['package_id'] and len(images)==30+int(data[0]['uv0']),
            'HOLD_DIAGNOSTIC_CAPTURE_BINDING')
    native, comparison = measure(cmds,data)
    binding = {}
    if sid:
        require(comparison['normal_equivalence'] and comparison['vertex_index_identity']
                and native['transform']=='|'+data[0]['node'] and not native['parent']
                and np.allclose(native['world_matrix'], [100,0,0,0, 0,0,-100,0, 0,100,0,0, 0,0,0,1], atol=1e-4)
                and np.allclose(native['local_matrix'], native['world_matrix'], atol=1e-5)
                and np.allclose(native['rotate_pivot_cm'] + native['scale_pivot_cm'], 0, atol=1e-4),
                'HOLD_SID_HEAD_TRANSFORM')
        comparison['transform_representation'] = 'BLENDER_Z_UP_METRES_TO_MAYA_Y_UP_CM_AT_ROOT'
        binding['sid_head'] = report['sid_head']

    if textured:
        project_material.check_capture(data[0], report['project_material'], package)
        require(comparison['vertex_index_identity'] and comparison['normal_equivalence'], 'HOLD_PROJECT_TEXTURED_GEOMETRY')
        binding.update(project_material=report['project_material'], material_seal=report['material_seal'])
    require(sha256(source)==pin and sha256(fbx)==converted_pin,'HOLD_DIAGNOSTIC_SOURCE_CHANGED')
    return dict(schema='forge-project-diagnostic/1', status='DIAGNOSTIC_VERIFIED',
                source_sha256=pin, converted_fbx_sha256=converted_pin, conversion_sha256=sha256(metadata),
                source=data[0], maya=native,
                comparison=comparison, source_material_equivalence='NOT_VERIFIED', maya_materials=package['materials'],
                maya_version=cmds.about(version=True), maya_api=cmds.about(apiVersion=True),
                package_id=package['package_id'], manifest_sha256=sha256(opts.output/'Visual/Package.json'),
                images=len(images), unavailable=package.get('project_profile',{}).get('unavailable',{}),
                report_sha256=sha256(opts.output/'Agent_Report.json'), eligible_repairs=[], **binding,
                asset_acceptance='NOT_VERIFIED', artistic_review='NOT_VERIFIED', actions=[])
