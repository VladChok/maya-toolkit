"""Offline checks of geometry.py on the archived QA replies and on altered copies. No Maya, network or model.

py -3.13 -I -B benchmarks/first_assembly/test_geometry.py
"""
import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import geometry as G

ARCHIVE = Path('D:/Agents/codex/forge-b11-58/mcp-pi-redo-01/maya/b11-qa')
CUBE, PLANE = '|Forge_BenchCube', '|Forge_BenchPlane'
CUBE_SHAPE = CUBE+'|Forge_BenchCubeShape'


def archive():
    files = sorted(ARCHIVE.glob('reply-*.json'), key=lambda p: p.stat().st_mtime_ns)
    assert len(files) == 4, 'the archive holds start, done, undone, redone'
    return [json.loads(p.read_bytes()) for p in files]


class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.obs = archive()

    def run4(self):
        return [copy.deepcopy(o) for o in self.obs]

    def refused(self, label, start, done, undone, redone):
        with self.assertRaises(G.Mismatch) as caught:
            G.verify(start, done, undone, redone)
        self.assertEqual(caught.exception.label, label, str(caught.exception))

    def receipt(self):
        rows = [json.loads(line)['record'] for line in (ARCHIVE.parent / 'request-audit.jsonl').read_bytes().splitlines()]
        result, = [r['result'] for r in rows if r.get('state') == 'COMPLETED' and r['request']['operation'] == 'model.apply']
        return result

    def test_receipt_from_native_smoke(self):
        G.check_receipt(*self.obs[:2], self.receipt())

    def test_wrong_receipt_object(self):
        r = self.receipt()
        r['objects'][0]['object'] = r['objects'][1]['object']
        with self.assertRaisesRegex(G.Mismatch, 'receipt_object'):
            G.check_receipt(*self.obs[:2], r)

    def test_unrelated_undo(self):
        with self.assertRaisesRegex(G.Mismatch, 'receipt_history'):
            G.check_receipt(*self.obs[:2], dict(self.receipt(), undo_chunk='foreign'))

    def test_extra_dispatch(self):
        start, done = self.run4()[:2]
        done['dispatched'].append('other')
        with self.assertRaisesRegex(G.Mismatch, 'receipt_history'):
            G.check_receipt(start, done, self.receipt())

    def test_wrong_receipt_digest(self):
        with self.assertRaisesRegex(G.Mismatch, 'scene_receipt'):
            G.check_receipt(*self.obs[:2], dict(self.receipt(), after='0' * 64))

    def test_archive_passes(self):
        r = G.verify(*self.obs)
        self.assertEqual(r['status'], 'PASS')
        self.assertEqual(r['objects']['Forge_BenchCube']['transform']['translate'], [2.0, 0.0, 0.0])
        self.assertEqual(r['objects']['Forge_BenchPlane']['transform']['translate'], [-2.0, 0.0, 1.0])
        self.assertEqual([r['objects'][n]['mesh']['faces'] for n in ('Forge_BenchCube', 'Forge_BenchPlane')], [6, 1])
        self.assertEqual(r['record']['undo_depth'], [3, 4, 3, 4])
        self.assertTrue(r['redo']['uuids_stable'] and r['undo']['uuids_absent'])
        text = json.dumps(r)
        self.assertEqual(json.loads(text), r)
        self.assertNotIn(':/', text)
        self.assertNotIn(':\\', text)
        self.assertNotIn('mcp-pi-redo', text)
        self.assertLess(len(text), 4096)

    def test_start_free_and_done_taken(self):
        self.assertEqual(G.check_start(self.obs[0])['undo_depth'], 3)
        with self.assertRaises(G.Mismatch) as caught:
            G.check_start(self.obs[1])
        self.assertEqual(caught.exception.label, 'name_collision')

    def test_collision_anywhere_in_hierarchy(self):
        s = copy.deepcopy(self.obs[0])
        s['full']['nodes'].append(['|group1|Forge_BenchPlaneShape', 'mesh', ['00000000-0000-0000-0000-000000000000']])
        with self.assertRaises(G.Mismatch):
            G.check_start(s)

    def test_translate(self):
        s, d, u, r = self.run4()
        d['full']['attributes'][CUBE]['translateX'][0] = 2.5
        self.refused('translate', s, d, u, r)

    def test_rotate_via_oracle(self):
        s, d, u, r = self.run4()
        d['full']['attributes'][PLANE]['rotateY'][0] = 90.0
        self.refused('native_shape', s, d, u, r)

    def test_points(self):
        s, d, u, r = self.run4()
        d['full']['meshes'][CUBE_SHAPE]['points'][0][0] = -0.6
        self.refused('native_shape', s, d, u, r)

    def test_soft_normals(self):
        s, d, u, r = self.run4()
        d['full']['meshes'][CUBE_SHAPE]['normals'][1] = [0.0, 1.0, 0.0]
        self.refused('hard_normals', s, d, u, r)

    def test_uv_outside(self):
        s, d, u, r = self.run4()
        d['full']['meshes'][CUBE_SHAPE]['uv']['map1']['coordinates'][0][0] = 1.5
        self.refused('uv_range', s, d, u, r)

    def test_extra_uv_set(self):
        s, d, u, r = self.run4()
        d['full']['meshes'][CUBE_SHAPE]['uv']['extra'] = {}
        self.refused('uv_sets', s, d, u, r)

    def test_extra_node(self):
        s, d, u, r = self.run4()
        d['full']['nodes'].append(['|Forge_Extra', 'transform', ['11111111-1111-1111-1111-111111111111']])
        self.refused('nodes_added', s, d, u, r)

    def test_foreign_attribute_change(self):
        s, d, u, r = self.run4()
        d['full']['attributes']['|P032_sphere']['translateX'][0] = 9.0
        self.refused('attributes_changed', s, d, u, r)

    def test_selection_change(self):
        s, d, u, r = self.run4()
        d['full']['selection'] = ['Forge_BenchCube']
        self.refused('unexpected_change', s, d, u, r)

    def test_material_membership(self):
        s, d, u, r = self.run4()
        d['full']['set_members']['initialShadingGroup'].remove('Forge_BenchPlaneShape')
        self.refused('members_added', s, d, u, r)

    def test_two_undo_entries(self):
        s, d, u, r = self.run4()
        for o in (d, r):
            o['history']['undo_depth'] += 1
        self.refused('one_undo_entry', s, d, u, r)

    def test_undo_left_object(self):
        s, d, u, r = self.run4()
        u['full']['nodes'].append(copy.deepcopy([n for n in d['full']['nodes'] if n[0] == CUBE][0]))
        self.refused('undo_scene', s, d, u, r)

    def test_undo_queue(self):
        s, d, u, r = self.run4()
        u['history']['redo_empty'] = True
        self.refused('undo_history', s, d, u, r)

    def test_redo_new_uuid(self):
        s, d, u, r = self.run4()
        [n for n in r['full']['nodes'] if n[0] == CUBE][0][2] = ['22222222-2222-2222-2222-222222222222']
        self.refused('redo_scene', s, d, u, r)

    def test_redo_history(self):
        s, d, u, r = self.run4()
        r['history']['undo_name'] = 'other'
        self.refused('redo_history', s, d, u, r)

    def test_fault_counter(self):
        s, d, u, r = self.run4()
        d['fired'] = r['fired'] = 1
        self.refused('fault_counter', s, d, u, r)

    def test_missing_section(self):
        s, d, u, r = self.run4()
        del u['full']['meshes']
        self.refused('observation_sections', s, d, u, r)

    def test_guard(self):
        G.guard(dict(a=['fixture-main.ma', '|Forge_BenchCube']))
        for bad in ('D:/Agents/x', 'C:\\Users\\x', '\\\\server\\share', 'sk-abcdefghijkl', 'API_KEY'):
            with self.assertRaises(G.Mismatch):
                G.guard(dict(a=[bad]))
        with self.assertRaises(ValueError):
            G.guard(dict(a=float('nan')))


if __name__ == '__main__':
    unittest.main()
