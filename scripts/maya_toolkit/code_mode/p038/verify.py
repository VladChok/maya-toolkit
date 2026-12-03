"""Verify native results against object-space and per-instance observations."""
def verify_fixture(snapshot, reads):
    entries = snapshot['instances']
    meshes = snapshot['meshes']
    geo = {row['path']:row for row in reads['geometry.inspect']['scene.topology']}
    uv = {(r['path'],r['set']):r for r in reads['uv.inspect']['uv.metrics']}
    materials = {r['path']:r for r in reads['material.inspect']['material.assignments']}
    if set(entries) != set(geo) or set(entries) != set(materials):
        raise ValueError('INSTANCE_PATH_COVERAGE')
    for path, entry in entries.items():
        mesh = meshes[entry['source_path']]
        counts = mesh['topology'][0]
        material = materials[path]
        groups = [g['group'] for g in material['groups']]
        faces = [None]*len(counts)
        for first,last,index in material['face_ranges']:
            faces[first:last+1] = [index]*(last-first+1)
        if (len(counts) != geo[path]['polygons'] or len(mesh['normal_ids'][1]) != sum(counts)
                or not mesh['normals'] or groups != entry['groups'] or faces != entry['faces']
                or material['instance'] != entry['instance']):
            raise ValueError('TOPOLOGY_NORMAL_OR_MATERIAL_MISMATCH')
        for name, item in mesh['uv'].items():
            observed = uv[path,name]
            if (observed['shells'] != item['shells'][0] or observed['uv_count'] != len(item['coordinates'][0])
                    or observed['unmapped_faces'] != sum(a!=b for a,b in zip(counts,item['assigned'][0]))
                    or observed['overlap'] != 'NOT_CHECKED'):
                raise ValueError('UV_MISMATCH')
    cubes = [v for v in entries.values() if v['source_path'].endswith('P032_cubeShape')]
    if (len(cubes)!=2 or cubes[0]['shape']!=cubes[1]['shape'] or cubes[0]['matrix']==cubes[1]['matrix']
            or max(len(set(c['faces'])) for c in cubes)<2):
        raise ValueError('INSTANCE_FIXTURE_INCOMPLETE')
    evals = snapshot['evaluation']
    if (abs(evals['product']-evals['source']*evals['factor'])>1e-7 or evals['target']!=evals['product']
            or evals['input_edge']!='P032_cube.translateX' or evals['output_edge']!='P038_evaluation.outputX'):
        raise ValueError('EVALUATED_GRAPH_MISMATCH')
    textures = reads['material.inspect']['texture.status']
    if ({r['status'] for r in textures}!={'PRESENT','MISSING'} or not snapshot['animation']
            or not any(r['loaded'] and r['edits'] for r in snapshot['references'].values())
            or snapshot['fixture_plugin']!=['alpha','beta'] or max(len(m['uv']) for m in meshes.values())<2):
        raise ValueError('FIXTURE_DOMAIN_COVERAGE')
    return dict(instance_paths=len(entries), distinct_shapes=len({x['shape'] for x in entries.values()}),
                polygons=sum(r['polygons'] for r in geo.values()), uv_sets_per_path=len(uv),
                reference_count=len(snapshot['references']), textures=len(textures), plugin_payload='typed string array',
                evaluation=evals)
