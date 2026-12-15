"""Offline checks of modeler_mesh: payload validation, and the real host, transaction and plug-in code on the
fake_maya imitation with injected failures. Run with Python 3.13:

    python -I -B benchmarks/modeler_mesh/test_modeler_mesh.py -v

The imitation encodes Maya rules observed by the parent B1.1 runs. It does not prove Maya's own behaviour with
meshes, normals or edge smoothing; only a native run in a disposable host can show that.
"""
import copy
import json
import math
from pathlib import Path
import re
import sys
import threading
import time
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from modeler_mesh import MeshError, create, fake_maya, geometry, host, transaction, validate, verify  # noqa: E402


# Payloads

def newell_unit(points):
    n = geometry.newell(points)
    return list(geometry.unit(n))


def flat_normals(payload):
    pts = payload['vertices']
    return [newell_unit([pts[k] for k in face]) for face in payload['faces'] for _ in face]


def prism(n=8, ngon=True, depth=0.6, z0=5.0):
    """A closed faceted prism around the Modeler Lab area: X -5..5, Y 51..69 cm."""
    ring = [(5.0 * math.cos(2 * math.pi * i / n + 0.3), 60.0 + 9.0 * math.sin(2 * math.pi * i / n + 0.3))
            for i in range(n)]
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    vertices = [[x, y, z0 + depth] for x, y in ring] + [[x, y, z0 - depth] for x, y in ring]
    front = list(range(n))
    back = [n + i for i in reversed(range(n))]
    uvs = [[0.05 + 0.4 * (x - min(xs)) / w, 0.35 + 0.6 * (y - min(ys)) / h] for x, y in ring]
    uvs += [[0.95 - 0.4 * (x - min(xs)) / w, 0.35 + 0.6 * (y - min(ys)) / h] for x, y in ring]
    top, bottom = len(uvs), len(uvs) + n + 1
    uvs += [[0.02 + 0.96 * i / n, 0.3] for i in range(n + 1)]
    uvs += [[0.02 + 0.96 * i / n, 0.02] for i in range(n + 1)]
    faces = [front, back]
    uv_faces = [list(range(n)), [n + i for i in reversed(range(n))]]
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, n + i, n + j, j])
        uv_faces.append([top + i, bottom + i, bottom + i + 1, top + i + 1])
    if not ngon:
        tf, tu = [], []
        for face, uvf in zip(faces, uv_faces):
            for k in range(1, len(face) - 1):
                tf.append([face[0], face[k], face[k + 1]])
                tu.append([uvf[0], uvf[k], uvf[k + 1]])
        faces, uv_faces = tf, tu
    payload = dict(name='Forge_FlameCrest', vertices=vertices, faces=faces, uvs=uvs, uv_faces=uv_faces)
    payload['normals'] = flat_normals(payload)
    return payload


FLAME = [(0.0, 51.0), (3.5, 55.0), (4.8, 62.5), (2.3, 60.2), (1.2, 64.0), (-1.2, 69.5), (-2.0, 64.5),
         (-2.6, 60.8), (-5.2, 64.0), (-4.5, 57.0)]  # counter-clockwise from +Z: three tongues, two notches


def ear_clip(ring):
    """Counter-clockwise simple polygon -> triangles of ring indices."""
    left, tris = list(range(len(ring))), []
    while len(left) > 3:
        for k in range(len(left)):
            a, b, c = left[k - 1], left[k], left[(k + 1) % len(left)]
            if geometry.area2(ring[a], ring[b], ring[c]) <= 0:
                continue
            if any(geometry.area2(ring[a], ring[b], ring[p]) >= 0 and geometry.area2(ring[b], ring[c], ring[p]) >= 0
                   and geometry.area2(ring[c], ring[a], ring[p]) >= 0 for p in left if p not in (a, b, c)):
                continue
            tris.append([a, b, c])
            left.pop(k)
            break
        else:
            raise AssertionError('no ear')
    return tris + [left]


def flame(depth=0.5, z0=6.0):
    """An extruded three-tongue crest outline with ear-clipped caps, flat normals and a non-overlapping layout."""
    n = len(FLAME)
    xs, ys = [p[0] for p in FLAME], [p[1] for p in FLAME]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    vertices = [[x, y, z0 + depth] for x, y in FLAME] + [[x, y, z0 - depth] for x, y in FLAME]
    caps = ear_clip(FLAME)
    faces = [list(t) for t in caps] + [[n + t[0], n + t[2], n + t[1]] for t in caps]
    uv_faces = [list(t) for t in caps] + [[n + t[0], n + t[2], n + t[1]] for t in caps]
    uvs = [[0.05 + 0.4 * (x - min(xs)) / w, 0.35 + 0.6 * (y - min(ys)) / h] for x, y in FLAME]
    uvs += [[0.95 - 0.4 * (x - min(xs)) / w, 0.35 + 0.6 * (y - min(ys)) / h] for x, y in FLAME]
    top, bottom = len(uvs), len(uvs) + n + 1
    uvs += [[0.02 + 0.96 * i / n, 0.3] for i in range(n + 1)] + [[0.02 + 0.96 * i / n, 0.02] for i in range(n + 1)]
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, n + i, n + j, j])
        uv_faces.append([top + i, bottom + i, bottom + i + 1, top + i + 1])
    payload = dict(name='Forge_FlameCrest', vertices=vertices, faces=faces, uvs=uvs, uv_faces=uv_faces)
    payload['normals'] = flat_normals(payload)
    return payload


def solid(vertices, faces):
    uvs, uv_faces = [], []
    for f, face in enumerate(faces):
        base = len(uvs)
        x, y = 0.01 + 0.06 * (f % 15), 0.01 + 0.06 * (f // 15)
        uvs += [[x, y], [x + 0.05, y], [x + 0.05, y + 0.05], [x, y + 0.05]][:len(face)]
        uv_faces.append([base + k for k in range(len(face))])
    payload = dict(name='Forge_FlameCrest', vertices=vertices, faces=faces, uvs=uvs, uv_faces=uv_faces,
                   normals=[[0.0, 0.0, 1.0]] * sum(len(f) for f in faces))
    return payload


TET = [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
TET_FACES = [[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]]


def code(test, payload, expected):
    with test.assertRaises(MeshError) as caught:
        validate(payload)
    test.assertEqual(caught.exception.code, expected, caught.exception)


class Validate(unittest.TestCase):
    def test_valid_ngon_and_triangulated(self):
        for ngon in (True, False):
            payload = prism(ngon=ngon)
            keep = copy.deepcopy(payload)
            report = validate(payload)
            self.assertEqual(payload, keep)
            self.assertTrue(report['ok'])
            self.assertEqual(report['counts']['triangles'], 28)
            self.assertAlmostEqual(report['bbox']['size'][2], 1.2)
            self.assertGreater(report['volume_cm3'], 0)
            # Flat normals: every real edge is hard, only diagonals inside split quads and caps are soft.
            self.assertEqual(report['soft_edges'], 0 if ngon else 18)
            self.assertEqual(report['hard_edges'], 24)
            json.dumps(report, allow_nan=False)
            self.assertEqual(report['payload_sha256'], validate(copy.deepcopy(payload))['payload_sha256'])

    def test_concave_flame_outline(self):
        report = validate(flame())
        self.assertEqual(report['counts']['triangles'], 2 * (len(FLAME) - 2) + 2 * len(FLAME))
        q = flame()
        for k in (2, 12):  # the right tip swings across the centre tongue: the outline crosses itself
            q['vertices'][k][0], q['vertices'][k][1] = -4.0, 66.0
        q['normals'] = flat_normals(q)
        with self.assertRaises(MeshError) as caught:
            validate(q)
        self.assertEqual(caught.exception.code, 'SELF_INTERSECTION')

    def test_triangle_limit(self):
        started = time.perf_counter()
        report = validate(prism(n=97, ngon=False))
        self.assertEqual(report['counts']['triangles'], 384)
        self.assertLess(time.perf_counter() - started, 60)
        code(self, prism(n=98, ngon=False), 'TOO_MANY_TRIANGLES')
        code(self, prism(n=33, ngon=True), 'BAD_FACE')  # more than 32 corners

    def test_schema(self):
        p = prism()
        code(self, [], 'NOT_A_DICT')
        code(self, dict(p, extra=1), 'BAD_KEYS')
        code(self, {k: v for k, v in p.items() if k != 'normals'}, 'BAD_KEYS')
        code(self, dict(p, name='Forge_FlameCrest1'), 'BAD_NAME')
        for bad in (True, float('nan'), float('inf'), '1', None):
            q = copy.deepcopy(p)
            q['vertices'][0][0] = bad
            code(self, q, 'BAD_NUMBER')
        q = copy.deepcopy(p)
        q['vertices'][0] = tuple(q['vertices'][0])
        code(self, q, 'BAD_VECTOR')
        q = copy.deepcopy(p)
        q['vertices'][0][0] = 2e4
        code(self, q, 'COORDINATE_RANGE')
        for bad in (99, -1, 1.0, True):
            q = copy.deepcopy(p)
            q['faces'][0][0] = bad
            code(self, q, 'BAD_INDEX')
        q = copy.deepcopy(p)
        q['faces'][0][1] = q['faces'][0][0]
        code(self, q, 'REPEATED_INDEX')
        q = copy.deepcopy(p)
        q['vertices'].append([0.0, 60.0, 5.0])
        code(self, q, 'UNUSED_VERTEX')
        q = copy.deepcopy(p)
        q['uvs'].append([0.5, 0.5])
        code(self, q, 'UNUSED_UV')

    def test_topology(self):
        p = prism()
        q = copy.deepcopy(p)
        del q['faces'][3], q['uv_faces'][3]
        q['normals'] = flat_normals(q)
        code(self, q, 'OPEN_EDGE')
        q = copy.deepcopy(p)
        q['faces'][3].reverse()
        code(self, q, 'INCONSISTENT_WINDING')
        q = copy.deepcopy(p)
        for face in q['faces']:
            face.reverse()
        for uvf in q['uv_faces']:
            uvf.reverse()
        q['normals'] = flat_normals(q)
        code(self, q, 'INWARD_ORIENTATION')
        code(self, solid(TET + [[-x for x in v] for v in TET[1:]],
                         TET_FACES + [[0, 4, 5], [0, 6, 4], [0, 5, 6], [6, 5, 4]]), 'NONMANIFOLD_VERTEX')
        code(self, solid(TET + [[v[0] + 5, v[1], v[2]] for v in TET],
                         TET_FACES + [[k + 4 for k in f] for f in TET_FACES]), 'DISCONNECTED')
        torus = [[float(i), float(j), 0.0] for i in range(4) for j in range(4)]
        quads = [[i * 4 + j, (i + 1) % 4 * 4 + j, (i + 1) % 4 * 4 + (j + 1) % 4, i * 4 + (j + 1) % 4]
                 for i in range(4) for j in range(4)]
        code(self, solid(torus, quads), 'NOT_SPHERE_LIKE')
        code(self, solid(TET, TET_FACES + [[3, 2, 1]]), 'INCONSISTENT_WINDING')

    def test_geometry(self):
        p = prism()
        q = copy.deepcopy(p)
        q['vertices'][0][2] += 0.01
        q['normals'] = flat_normals(q)
        code(self, q, 'NONPLANAR_FACE')
        q = copy.deepcopy(p)
        q['vertices'][0][0] *= 0.2
        q['vertices'][0][1] = 60 + (q['vertices'][0][1] - 60) * 0.2
        q['vertices'][8][0], q['vertices'][8][1] = q['vertices'][0][0], q['vertices'][0][1]
        q['normals'] = flat_normals(q)
        code(self, q, 'NONCONVEX_FACE')
        q = prism(ngon=False)
        q['vertices'][1] = list(q['vertices'][0])
        code(self, q, 'DUPLICATE_VERTEX')
        q = prism(ngon=False)
        q['vertices'][0][2] = 5.0 - 3 * 0.6
        q['normals'] = flat_normals(q)
        code(self, q, 'SELF_INTERSECTION')
        code(self, prism(depth=1e-4), 'DUPLICATE_VERTEX')
        flat = [[0.0, 0.0, 0.0], [10.0, 0.0, 0.0], [5.0, 8.0, 0.0], [5.0, 2.7, 0.01], [5.0, 2.7, -0.01]]
        code(self, solid(flat, [[0, 1, 3], [1, 2, 3], [2, 0, 3], [1, 0, 4], [2, 1, 4], [0, 2, 4]]), 'FOLDED_EDGE')
        code(self, solid(TET, TET_FACES), 'NORMAL_INWARD')  # sanity: the helper's fixed normals are wrong

    def test_uv(self):
        p = prism()
        q = copy.deepcopy(p)
        q['uvs'][0][0] = 1.1
        code(self, q, 'UV_OUT_OF_RANGE')
        q = copy.deepcopy(p)
        for uv in q['uvs'][8:16]:
            uv[0] = 1.0 - uv[0]
        code(self, q, 'UV_FLIPPED')
        q = copy.deepcopy(p)
        for uv in q['uvs'][8:16]:
            uv[0] -= 0.4
        code(self, q, 'UV_OVERLAP')
        q = copy.deepcopy(p)
        q['uv_faces'][2][0] = q['uv_faces'][2][1]
        code(self, q, 'REPEATED_INDEX')
        q = copy.deepcopy(p)
        q['uv_faces'][4][0] = 3  # the corner at vertex 2 takes the UV of vertex 3
        code(self, q, 'UV_SHARED_ACROSS_VERTICES')
        q = copy.deepcopy(p)
        q['uv_faces'][2].pop()
        code(self, q, 'UV_FACE_SIZE')
        q = prism(ngon=False)
        q['uvs'][1] = [q['uvs'][0][0] + 1e-12, q['uvs'][0][1]]
        q['uvs'][2] = [q['uvs'][0][0] + 2e-12, q['uvs'][0][1]]
        code(self, q, 'UV_DEGENERATE')

    def test_normals(self):
        p = prism()
        q = copy.deepcopy(p)
        q['normals'].pop()
        code(self, q, 'NORMALS_COUNT')
        q = copy.deepcopy(p)
        q['normals'][0] = [x * 1.1 for x in q['normals'][0]]
        code(self, q, 'NORMAL_NOT_UNIT')
        q = copy.deepcopy(p)
        q['normals'][5] = [-x for x in q['normals'][5]]
        code(self, q, 'NORMAL_INWARD')
        q = copy.deepcopy(p)
        side = q['normals'][16:20]
        for k in range(16, len(q['normals'])):  # averaged side normals: soft vertical edges
            q['normals'][k] = side[0]
        report = validate(prism())
        self.assertEqual(report['hard_edges'], report['counts']['edges'])


# Host on the imitation

class Host(unittest.TestCase):
    def setUp(self):
        self.fresh()

    def tearDown(self):
        for name in ('maya', 'maya.cmds', 'maya.api', 'maya.api.OpenMaya'):
            sys.modules.pop(name, None)

    def fresh(self, load=True):
        self.s = fake_maya.Scene()
        self.c = fake_maya.install(self.s)
        if load:
            self.c.loadPlugin(str(transaction.PLUGIN))
        host._hold = None
        # Prior user history: two changes, the second undone, so both queues are non-empty.
        self.c.setAttr('throne.tx', 1.0)
        self.c.setAttr('throne.ty', 2.0)
        self.c.undo()
        self.s.dirty = False
        self.s.calls.clear()

    def state(self):
        s = self.s
        return dict(uuids=sorted(s.nodes), members=list(s.members), attrs=dict(s.by_name('throne').attrs),
                    undos=[e.name for e in s.undos], redos=[e.name for e in s.redos], dirty=s.dirty)

    def forge_nodes(self):
        return [n.name for n in self.s.nodes.values() if n.name.startswith(('Forge', 'transform', 'polySurface'))]

    def assert_user_history_intact(self):
        self.c.redo()
        self.assertEqual(self.c.getAttr('throne.ty'), 2.0)
        self.c.undo()
        self.c.undo()
        self.assertEqual(self.c.getAttr('throne.tx'), 0.0)

    def test_success_receipt_and_verify(self):
        before = self.state()
        r = create(prism(), expected_sha256=validate(prism())['payload_sha256'])
        json.dumps(r, allow_nan=False)
        self.assertEqual(r['status'], 'APPLIED')
        o = r['object']
        self.assertEqual((o['transform'], o['shape'], o['uv_set'], o['units']),
                         ('Forge_FlameCrest', 'Forge_FlameCrestShape', 'map1', 'cm'))
        self.assertEqual(r['history']['undo_depth_after'], r['history']['undo_depth_before'] + 1)
        self.assertFalse(r['history']['redo_was_empty'])
        self.assertEqual(len(self.s.undos), len(before['undos']) + 1)
        self.assertEqual(self.s.redos, [])  # a new entry ends Redo, as in Maya
        self.assertEqual(r['scene']['nodes_after'], r['scene']['nodes_before'] + 2)
        self.assertIn(o['shape_uuid'].upper(), self.s.members)
        self.assertLess(r['mesh']['max_point_error_cm'], 1e-5)
        self.assertTrue(self.s.dirty)
        self.assertEqual(set(r['sources_sha256']), {'__init__.py', 'geometry.py', 'host.py', 'transaction.py',
                                                    'modeler_mesh_plugin.py'})
        v = verify(r)
        self.assertTrue(v['live'] and v['matches'], v)

    def test_undo_redo_keep_uuids_and_shape(self):
        before = self.state()
        r = create(flame())
        applied = self.state()
        for _ in range(2):
            self.c.undo()
            self.assertEqual(self.state()['uuids'], before['uuids'])
            self.assertEqual(self.state()['members'], before['members'])
            self.assertEqual(verify(r)['live'], False)
            self.c.redo()
            self.assertEqual(self.state()['uuids'], applied['uuids'])
            self.assertEqual(self.state()['members'], applied['members'])
            v = verify(r)
            self.assertTrue(v['live'] and v['matches'], v)
        self.c.undo()
        self.c.undo()  # the user's earlier change is still underneath
        self.assertEqual(self.c.getAttr('throne.tx'), 0.0)

    def test_failure_at_every_step_rolls_back_and_keeps_history(self):
        steps = ['createTransform', 'setName', 'createMesh', 'setShapeName', 'assignUVs', 'setEdgeSmoothings',
                 'cleanupEdgeSmoothing', 'setFaceVertexNormals', 'addMember', 'getPoints']
        for step in steps:
            with self.subTest(step=step):
                self.fresh()
                before = self.state()
                self.s.faults[step] = 0
                with self.assertRaises(MeshError) as caught:
                    create(prism())
                e = caught.exception
                self.assertEqual(e.code, 'EDIT_REJECTED_ROLLED_BACK', e)
                self.assertEqual(e.receipt['status'], 'ROLLED_BACK')
                json.dumps(e.receipt, allow_nan=False)
                self.assertEqual(self.state(), before)
                self.assertEqual(self.forge_nodes(), [])
                self.assertIsNone(host.hold())
                self.assert_user_history_intact()

    def test_wrong_result_inside_maya_rolls_back(self):
        cases = dict(point='READBACK_POINTS', rename='READBACK_NAME', smoothing='READBACK_EDGE_SMOOTHING',
                     uvset='READBACK_UV_SET', nonidentity='READBACK_HIERARCHY', extra_node='SCENE_DELTA')
        for corrupt, cause in cases.items():
            with self.subTest(corrupt=corrupt):
                self.fresh()
                before = self.state()
                self.s.corrupt.add(corrupt)
                with self.assertRaises(MeshError) as caught:
                    create(prism())
                e = caught.exception
                if corrupt == 'extra_node':  # a stray node the transaction does not own stays: doubt, HOLD
                    self.assertEqual((e.code, e.receipt['status']), ('ROLLBACK_UNCONFIRMED', 'UNKNOWN'))
                    self.assertEqual(e.receipt['cause'], cause)
                    continue
                self.assertEqual((e.code, e.receipt['cause']), ('EDIT_REJECTED_ROLLED_BACK', cause))
                self.assertEqual(self.state(), before)
                self.assert_user_history_intact()

    def test_clean_flag_is_restored(self):
        self.s.faults['addMember'] = 0
        self.assertFalse(self.s.dirty)
        with self.assertRaises(MeshError):
            create(prism())
        self.assertFalse(self.s.dirty)

    def test_unknown_outcomes_latch_hold(self):
        cases = [(dict(corrupt={'history_in_doit'}), 'HISTORY_CHANGED'),
                 (dict(faults={'assignUVs': 0, 'deleteDoIt': 0}), 'MeshError'),
                 (dict(corrupt={'no_register'}), 'UNDO_NOT_REGISTERED'),
                 (dict(corrupt={'register_failed'}, faults={'assignUVs': 0}), 'RuntimeError')]
        for setup, _ in cases:
            with self.subTest(setup=setup):
                self.fresh()
                self.s.corrupt |= setup.get('corrupt', set())
                self.s.faults.update(setup.get('faults', {}))
                with self.assertRaises(MeshError) as caught:
                    create(prism())
                e = caught.exception
                self.assertEqual((e.code, e.receipt['status']), ('ROLLBACK_UNCONFIRMED', 'UNKNOWN'))
                self.assertIs(host.hold(), e.receipt)
                self.s.corrupt.clear()
                self.s.faults.clear()
                calls = len(self.s.calls)
                with self.assertRaises(MeshError) as again:
                    create(prism())
                self.assertEqual(again.exception.code, 'HOLD_UNKNOWN_OUTCOME')
                self.assertEqual(len(self.s.calls), calls)  # no second mutation

    def test_redo_identity_failure_removes_partial_restore(self):
        r = create(prism())
        self.c.undo()
        self.s.corrupt.add('redo_uuid')
        with self.assertRaises(MeshError) as caught:
            self.c.redo()
        self.assertEqual(caught.exception.code, 'REDO_IDENTITY')
        self.assertEqual(self.forge_nodes(), [])
        self.assertFalse(verify(r)['live'])

    def test_refusals_change_nothing(self):
        def refuse(expected, prepare=None, payload=None, **kw):
            self.fresh()
            if prepare:
                prepare()
            before = self.state()
            with self.assertRaises(MeshError) as caught:
                create(payload or prism(), **kw)
            e = caught.exception
            self.assertEqual((e.code, e.receipt['status']), (expected, 'REFUSED'))
            self.assertEqual(self.state(), before)
            self.assertEqual(self.s.calls, [])

        refuse('UNITS_NOT_CM', lambda: setattr(self.s, 'units', 'mm'))
        refuse('UP_AXIS_NOT_Y', lambda: setattr(self.s, 'up', 'z'))
        refuse('UNDO_DISABLED', lambda: setattr(self.s, 'undo_state', False))
        refuse('UNDO_QUEUE_FULL', lambda: setattr(self.s, 'undo_limit', len(self.s.undos)))
        refuse('NAME_TAKEN', lambda: self.s.add('Forge_FlameCrest', 'transform'))
        refuse('NAME_TAKEN', lambda: self.s.add('old:Forge_FlameCrestShape', 'mesh'))
        refuse('PLUGIN_NOT_READY', lambda: self.s.plugins.update(modeler_mesh_plugin='D:/elsewhere/x.py'))
        refuse('PLUGIN_NOT_READY', lambda: self.s.commands.clear())
        refuse('SHADING_GROUP_MISSING', lambda: self.s.by_name('initialShadingGroup').__setattr__('kind', 'set'))
        refuse('PAYLOAD_MISMATCH', expected_sha256='0' * 64)
        refuse('BAD_NAME', payload=dict(prism(), name='Other'))
        result = {}

        def worker():
            try:
                create(prism())
            except MeshError as error:
                result['code'] = error.code
        self.fresh()
        thread = threading.Thread(target=worker)
        thread.start()
        thread.join()
        self.assertEqual(result['code'], 'NOT_MAIN_THREAD')

    def test_plugin_not_loaded(self):
        self.fresh(load=False)
        with self.assertRaises(MeshError) as caught:
            create(prism())
        self.assertEqual(caught.exception.code, 'PLUGIN_NOT_READY')

    def test_command_without_transaction_is_a_noop(self):
        before = self.state()
        getattr(self.c, transaction.COMMAND)()
        self.assertEqual(self.state(), before)

    def test_second_create_after_undo_is_a_new_edit(self):
        create(prism())
        self.c.undo()
        r = create(prism())
        self.assertEqual(r['status'], 'APPLIED')
        with self.assertRaises(MeshError) as caught:
            create(prism())
        self.assertEqual(caught.exception.code, 'NAME_TAKEN')


class Sources(unittest.TestCase):
    def test_no_history_or_trust_shortcuts(self):
        banned = re.compile(r'flushUndo|undoInfo\([^)]*(state=(False|0)|stateWithoutFlush|openChunk|closeChunk|'
                            r'chunkName)|trust|loadPlugin|unloadPlugin|eval\(|exec\(|subprocess|socket|urllib')
        for name in ('__init__.py', 'geometry.py', 'host.py', 'transaction.py', 'modeler_mesh_plugin.py'):
            text = (HERE / name).read_text(encoding='utf-8')
            self.assertIsNone(banned.search(text), name)
            self.assertNotIn(b'\r\n', (HERE / name).read_bytes(), name)

    def test_gitattributes(self):
        self.assertEqual((HERE / '.gitattributes').read_text(encoding='ascii'), '* text eol=lf\n')


if __name__ == '__main__':
    unittest.main()
