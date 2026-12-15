"""Offline check of the first end-to-end assembly in ../forge_b11_mcp/NEXT-ASSEMBLY.md on four qa() observations.

check_start(start)                  before any write: the observation is usable and no planned name is taken.
verify(start, done, undone, redone) after qa('observe'), qa('observe'), qa('undo'), qa('redo').

Expected data come from B1.1 (forge_b11.scenario.PLAN and EXPECTED) and the B1 oracle (oracle.primitive, CASES).
Both functions raise Mismatch on any departure and otherwise return a compact JSON-ready dict without absolute
paths or secrets. No Maya, network, model or file writes.
"""
from collections import Counter
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for _p in (HERE.parents[1]/'scripts', HERE.parent/'forge_b1', HERE.parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import oracle as O
from forge_b11.scenario import EXPECTED, PLAN, scene
from maya_toolkit.code_mode.p032b.changes import first_changes

SG = 'initialShadingGroup'
ITEMS = {i['name']: i for i in PLAN['items']}
SECTIONS = ('nodes', 'attributes', 'connections', 'meshes', 'set_members')
HISTORY = ('undo_depth', 'undo_empty', 'undo_name', 'redo_empty', 'redo_name')
ABSOLUTE = re.compile(r'(?:^|[\s"\'=(])(?:[A-Za-z]:[\\/]|\\\\|/(?:Users|home|tmp|mnt|var|etc)\b)')
SECRET = re.compile(r'sk-[A-Za-z0-9_-]{8,}|api[_-]?key|bearer\s|password|secret|token', re.I)
LIMITS = ['material: shading-group membership only; surfaceShader is checked as unchanged, not by name',
          'uv: map1 layout, coverage and shells as recorded; no reference UV layout exists in B1.1',
          'record: undo_name is compared between observations; the receipt undo_chunk is the driver\'s check']


class Mismatch(ValueError):
    """A departure from the expected assembly. `label` names the check, `detail` is JSON-ready."""
    def __init__(self, label, **detail):
        super().__init__(label if not detail else label+' '+json.dumps(detail, default=str)[:600])
        self.label, self.detail = label, detail


def need(ok, label, **detail):
    if not ok:
        raise Mismatch(label, **detail)


def paths(name):
    return '|'+name, f'|{name}|{name}Shape'


NEW = sorted(p for n in ITEMS for p in paths(n))
RESERVED = sorted(p.rsplit('|', 1)[-1] for p in NEW)
need(set(ITEMS) == set(EXPECTED) == set(O.CASES['S03'])
     and all(O.CASES['S03'][n][:2] == (ITEMS[n]['xyz'], EXPECTED[n]) for n in ITEMS), 'b11_data_disagree')


def leaf(path):
    return str(path).rsplit('|', 1)[-1]


def observation(obs, label):
    need(isinstance(obs, dict) and isinstance(obs.get('full'), dict) and isinstance(obs.get('history'), dict),
         'observation_shape', step=label)
    need(all(k in obs['full'] for k in SECTIONS+('units',)), 'observation_sections', step=label)
    need(all(k in obs['history'] for k in HISTORY), 'observation_history', step=label)
    need(all(isinstance(n, list) and len(n) == 3 for n in obs['full']['nodes']), 'observation_nodes', step=label)
    need('error' not in obs, 'observation_error', step=label)


def check_start(start):
    """Refuse a start scene where any planned transform or shape name already exists."""
    observation(start, 'start')
    full = start['full']
    names = [n[0] for n in full['nodes']]+[k for s in SECTIONS[1:] for k in full[s]]
    taken = sorted({str(n) for n in names if leaf(n) in RESERVED})
    need(not taken, 'name_collision', names=taken)
    need(full['units'][0] == 'cm', 'linear_unit', unit=full['units'][0])
    return guard(dict(names_free=RESERVED, nodes=len(full['nodes']), undo_depth=start['history']['undo_depth'],
                      scene_sha256=O.digest(scene(start))))


def counted(before, after, label):
    """Elements added to a list, as a multiset; nothing may be removed."""
    gone = Counter(before)-Counter(after)
    need(not gone, label+'_removed', items=sorted(gone))
    return Counter(after)-Counter(before)


def delta(start, done):
    """Everything outside the two new objects and their default shading membership stays as it was."""
    S, D = scene(start), scene(done)
    need(set(S) == set(D), 'sections_changed', before=sorted(S), after=sorted(D))
    other = sorted(k for k in S if k not in SECTIONS)
    changed = [k for k in other if S[k] != D[k]]
    need(not changed, 'unexpected_change', sections=changed)
    added = [n for n in D['nodes'] if n not in S['nodes']]
    need(not [n for n in S['nodes'] if n not in D['nodes']], 'nodes_removed',
         nodes=[n[0] for n in S['nodes'] if n not in D['nodes']])
    need(sorted(n[0] for n in added) == NEW, 'nodes_added', added=sorted(n[0] for n in added))
    for section, keys in (('attributes', NEW), ('connections', NEW), ('meshes', [p for p in NEW if p.endswith('Shape')])):
        a, b = S[section], D[section]
        need(not set(a)-set(b), section+'_removed', keys=sorted(set(a)-set(b)))
        need(sorted(set(b)-set(a)) == keys, section+'_added', keys=sorted(set(b)-set(a)))
        moved = sorted(k for k in a if a[k] != b[k] and not (section == 'connections' and k == SG))
        need(not moved, section+'_changed', keys=moved)
    moved = sorted(k for k in S['set_members'] if S['set_members'][k] != D['set_members'].get(k) and k != SG)
    need(not moved and set(S['set_members']) == set(D['set_members']), 'set_members_changed', keys=moved)
    shapes = [leaf(p) for p in NEW if p.endswith('Shape')]
    members = counted(S['set_members'][SG], D['set_members'][SG], 'members')
    need(members == Counter(shapes), 'members_added', added=sorted(members.elements()))
    plugs = counted(S['connections'][SG], D['connections'][SG], 'sg_connections')
    wanted = Counter(x for s in shapes for x in D['connections'][f'|{s[:-5]}|{s}'])
    need(plugs == wanted, 'sg_connections_added', added=sorted(plugs.elements()), wanted=sorted(wanted.elements()))
    return added, other


def axis(attrs, prop):
    return [attrs.get(prop+a, [None])[0] for a in 'XYZ']


def measure(full, name, nodes):
    """Geometry, transform, UV and shading of one new object, checked against PLAN and the B1 oracle."""
    item, faces, verts = ITEMS[name], EXPECTED[name], O.CASES['S03'][name][2]
    root, shape = paths(name)
    need(O.primitive(full, name, faces), 'native_shape', object=name)
    attrs, mesh = full['attributes'][root], full['meshes'][shape]
    xyz = [float(v) for v in item['xyz']]
    translate = axis(attrs, 'translate')
    need(translate == xyz, 'translate', object=name, got=translate, want=xyz)
    need(attrs.get('visibility', [None])[0] is True, 'visibility', object=name)
    points = mesh['points']
    need(len(points) == verts and all(p[3] == 1 for p in points), 'vertices', object=name, got=len(points))
    size = [max(p[i] for p in points)-min(p[i] for p in points) for i in range(3)]
    centre = [t+(max(p[i] for p in points)+min(p[i] for p in points))/2 for i, t in enumerate(xyz)]
    need(axis(attrs, 'boundingBoxCenter') == centre and axis(attrs, 'boundingBoxSize') == size,
         'bounding_box', object=name, centre=axis(attrs, 'boundingBoxCenter'), size=axis(attrs, 'boundingBoxSize'))
    normals = mesh['normals']
    need(len(normals) == 4*faces and mesh['normal_ids'] == [[4]*faces, list(range(4*faces))]
         and all(normals[4*f:4*f+4] == [normals[4*f]]*4 and sum(c*c for c in normals[4*f]) == 1 for f in range(faces)),
         'hard_normals', object=name)
    need(mesh.get('colors') == {}, 'vertex_colors', object=name)
    uv = mesh.get('uv', {})
    need(list(uv) == ['map1'], 'uv_sets', object=name, sets=sorted(uv))
    m = uv['map1']
    us, vs = m['coordinates']
    shells, ids = m['shells']
    need(m['assigned'][0] == mesh['topology'][0] and len(m['assigned'][1]) == 4*faces
         and set(m['assigned'][1]) == set(range(len(us))) and len(us) == len(vs) == len(ids), 'uv_assigned', object=name)
    need(all(0 <= c <= 1 for c in us+vs), 'uv_range', object=name)
    need(shells == 1 and set(ids) == {0}, 'uv_shells', object=name, shells=shells)
    plug = full['connections'][shape][1]
    need(leaf(shape) in full['set_members'][SG], 'material', object=name)
    uuids = {p: n[2] for n in nodes for p in paths(name) if n[0] == p}
    need(all(len(u) == 1 for u in uuids.values()) and len(uuids) == 2, 'uuid_shape', object=name)
    return dict(transform=dict(translate=translate, rotate=axis(attrs, 'rotate'), scale=axis(attrs, 'scale'),
                               shear=[attrs[k][0] for k in ('shearXY', 'shearXZ', 'shearYZ')]),
                bbox=dict(centre=centre, size=size),
                mesh=dict(vertices=len(points), faces=faces, face_vertices=mesh['topology'][0],
                          normals=len(normals), hard_normals=True),
                uv=dict(set='map1', uvs=len(us), shells=shells, in_unit_square=True,
                        u=[min(us), max(us)], v=[min(vs), max(vs)]),
                material=dict(shading_group=SG, member=plug),
                uuid=dict(transform=uuids[root][0], shape=uuids[shape][0]))


def check_receipt(start, done, result):
    """Bind the completed native write to the two QA samples before touching history."""
    from maya_toolkit.code_mode.p031.reconciliation import digest
    need(result['before'] == digest(start['full']) and result['after'] == digest(done['full']), 'scene_receipt')
    need(done['history']['undo_depth'] == start['history']['undo_depth'] + 1, 'receipt_depth')
    # Maya can report an empty name for a successful MPxCommand.
    need(result['undo_chunk'] == done['history']['undo_name'] and start['dispatched'] == []
         and done['dispatched'] == [result['undo_chunk']], 'receipt_history')
    need(len(result['objects']) == len(PLAN['items']), 'receipt_count')
    for item, row in zip(PLAN['items'], result['objects'], strict=True):
        ids = [node[2] for node in done['full']['nodes'] if node[0] == '|' + item['name']]
        need(row['observed']['name'] == item['name'] and row['shape'] == item['shape']
             and len(ids) == 1 and [v.lower() for v in ids[0]] == [row['object'].lower()], 'receipt_object')


def verify(start, done, undone, redone):
    """Measure the assembly and prove one Undo entry, exact Undo and Redo, and UUID-stable Redo."""
    first = check_start(start)
    for obs, label in ((done, 'done'), (undone, 'undone'), (redone, 'redone')):
        observation(obs, label)
    added, other = delta(start, done)
    D = done['full']
    objects = {name: measure(D, name, added) for name in ITEMS}

    hs, hd, hu, hr = (o['history'] for o in (start, done, undone, redone))
    need(hd['undo_depth'] == hs['undo_depth']+1 and not hd['undo_empty'] and hd['redo_empty'], 'one_undo_entry',
         before=hs, after=hd)
    need(scene(undone) == scene(start), 'undo_scene', changes=first_changes(scene(start), scene(undone)))
    need(all(hu[k] == hs[k] for k in ('undo_depth', 'undo_empty', 'undo_name'))
         and hu['redo_name'] == hd['undo_name'] and not hu['redo_empty'], 'undo_history', start=hs, undone=hu)
    need(scene(redone) == scene(done), 'redo_scene', changes=first_changes(scene(done), scene(redone)))
    need(hr == hd, 'redo_history', done=hd, redone=hr)
    ids = {u for n in added for u in n[2]}
    need(len(ids) == 2*len(ITEMS), 'uuid_unique', uuids=sorted(ids))
    need(not ids & {u for n in start['full']['nodes'] for u in n[2]}, 'uuid_reused')
    need(not ids & {u for n in undone['full']['nodes'] for u in n[2]}, 'uuid_after_undo')
    back = {n[0]: n[2] for n in redone['full']['nodes'] if n[0] in NEW}
    need(back == {n[0]: n[2] for n in added}, 'uuid_after_redo', done={n[0]: n[2] for n in added}, redone=back)
    fired = [o.get('fired') for o in (start, done, undone, redone)]
    need(len(set(map(repr, fired))) == 1, 'fault_counter', fired=fired)

    return guard(dict(
        status='PASS', kind=PLAN['kind'], unit=D['units'][0], start=first, objects=objects,
        record=dict(entries=1, undo_depth=[hs['undo_depth'], hd['undo_depth'], hu['undo_depth'], hr['undo_depth']],
                    undo_name=hd['undo_name'], redo_after_undo=hu['redo_name'] == hd['undo_name']),
        redo=dict(uuids_stable=True, scene_equal=True, history_equal=True),
        undo=dict(scene_equal=True, uuids_absent=True),
        preservation=dict(scene_file=re.split(r'[\\/]', str(D.get('scene') or ''))[-1],
                          sections_unchanged=other, modified=D.get('modified'), fired=fired[0],
                          start_sha256=O.digest(scene(start)), done_sha256=O.digest(scene(done))),
        limits=LIMITS))


def guard(result):
    """The result must be JSON with no absolute path or secret-looking text."""
    text = json.dumps(result, allow_nan=False, sort_keys=True)

    def walk(v):
        if isinstance(v, dict):
            for k, x in v.items():
                walk(k)
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, str):
            need(not ABSOLUTE.search(v) and not SECRET.search(v), 'unsafe_text', length=len(v))
    walk(result)
    need(len(text) < 16384, 'result_size', size=len(text))
    return result
