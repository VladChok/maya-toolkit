"""Independent Maya oracles on newly created disposable fixtures only."""
from .maya_adapter import MayaBridge


def run(cmds, asset_root):
    cmds.file(new=True, force=True)
    plane, shape = cmds.polyPlane(name='P01_TestPlane', subdivisionsX=2, subdivisionsY=1)
    shape = (cmds.listRelatives(plane, shapes=True, fullPath=True) or [])[0]
    cmds.polyUVSet(shape, create=True, uvSet='detail')
    shader = cmds.shadingNode('lambert', asShader=True, name='P01_TestMaterial')
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name='P01_TestSG')
    cmds.connectAttr(shader+'.outColor', sg+'.surfaceShader')
    cmds.sets(plane+'.f[1]', edit=True, forceElement=sg)
    file_node = cmds.shadingNode('file', asTexture=True, name='P01_MissingTexture')
    cmds.setAttr(file_node+'.fileTextureName', str(asset_root/'__p01_absent_texture__.png'), type='string')
    outside = cmds.shadingNode('file', asTexture=True, name='P01_UnresolvedTexture')
    cmds.setAttr(outside+'.fileTextureName', '//untrusted-server/share/image.png', type='string')
    bridge = MayaBridge(asset_root)
    topology = bridge('scene.topology', {})
    assert topology == [dict(path=shape, polygons=2)], topology
    sets = bridge('uv.sets', {})
    assert sets[0]['sets'] == ['map1', 'detail'], sets
    metrics = bridge('uv.metrics', {})
    mapped = next(m for m in metrics if m['set'] == 'map1')
    empty = next(m for m in metrics if m['set'] == 'detail')
    assert (mapped['shells'], mapped['uv_count'], mapped['unmapped_faces']) == (1, 6, 0), mapped
    assert (empty['shells'], empty['uv_count'], empty['unmapped_faces']) == (0, 0, 2), empty
    assert empty['errors'] == ['EMPTY_UV_SET', 'UNMAPPED_FACES'], empty
    materials = bridge('material.assignments', {})
    ranges = materials[0]['face_ranges']
    assert len(ranges) == 2 and ranges[0][:2] == [0, 0] and ranges[1][:2] == [1, 1], ranges
    assert materials[0]['unassigned_faces'] == 0, materials
    textures = bridge('texture.status', {})
    assert next(t for t in textures if t['node'] == file_node)['status'] == 'MISSING', textures
    assert next(t for t in textures if t['node'] == outside)['status'] == 'UNRESOLVED', textures
    cmds.instance(plane, name='P01_TestInstance')
    instances = bridge('material.assignments', {})
    assert len(instances) == 2 and len({i['path'] for i in instances}) == 2, instances
    return dict(status='PASS', independent_checks=9, topology=topology, uv_sets=sets,
                uv_metrics=metrics, materials=materials, textures=textures,
                instance_paths=[i['path'] for i in instances],
                scope='synthetic disposable plane, empty second UV set, split face materials, missing and UNC texture, instance')
