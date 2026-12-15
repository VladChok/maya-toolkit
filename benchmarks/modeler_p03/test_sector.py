"""Offline only: no Maya, mayapy, model or network. Synthetic convex boxes."""
from pathlib import Path
import copy,sys,unittest
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parent))
import sector_test as st

SRC='d'*64


def box(i,quads=True,rgb=None):
    x,y,z=(i%6)*.3-.9,((i//6)%6)*.3-.9,(i//36)*.3-.9
    v=[[x+a,y+b,z+c] for c in (0,.2) for a,b in ((0,0),(.2,0),(.2,.2),(0,.2))]
    f=[[0,3,2,1],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]]
    if not quads:
        f=[t for q in f for t in ([q[0],q[1],q[2]],[q[0],q[2],q[3]])]
    return dict(vertices=v,faces=f,rgb=rgb or [i*7%256,90,140])


class Sector(unittest.TestCase):
    def test_split_over_sixteen(self):
        shells=[box(i,i%2==0) for i in range(40)]
        old=copy.deepcopy(shells)
        packets=st.plan(shells,'qa',SRC)
        self.assertEqual(shells,old)
        self.assertGreaterEqual(len(packets),3)
        self.assertTrue(all(len(p['proposal']['shells'])<=st.LIMITS['max_shells'] for p in packets))
        self.assertTrue(all(p['triangles']<=st.LIMITS['triangles'] for p in packets))
        self.assertEqual([s for p in packets for s in p['proposal']['shells']],shells)
        self.assertEqual(len({p['proposal']['frame'] for p in packets}),len(packets))
        self.assertEqual(packets,st.plan(shells,'qa',SRC))

    def test_triangle_limit_splits(self):
        # 12 tris each: 1536 // 12 = 128 > 16, so shells bind first; force triangle bound with a lower limit.
        with mock.patch.dict(st.LIMITS,triangles=60):
            packets=st.plan([box(i) for i in range(12)],'qa',SRC)
        self.assertEqual([len(p['proposal']['shells']) for p in packets],[5,5,2])

    def test_rejects_concave(self):
        s=box(0)
        s['vertices'][6]=[s['vertices'][6][0]-.15,s['vertices'][6][1]-.15,s['vertices'][6][2]-.05]
        with self.assertRaises(ValueError) as e:
            st.plan([box(1),s],'qa',SRC)
        self.assertTrue(str(e.exception).startswith('SHELL_1_'))

    def test_rejects_inward_and_range(self):
        s=box(0)
        s['faces']=[f[::-1] for f in s['faces']]
        with self.assertRaises(ValueError) as e:
            st.plan([s],'qa',SRC)
        self.assertIn('INWARD',str(e.exception))
        s=box(0)
        s['vertices'][0]=[-1.2,0,0]
        self.assertRaises(ValueError,st.plan,[s],'qa',SRC)

    def test_rejects_ngon_and_duplicate(self):
        s=box(0)
        s['faces']=[[0,3,2,1,0][:5]]+s['faces'][1:]
        self.assertRaises(ValueError,st.plan,[s],'qa',SRC)
        with self.assertRaises(ValueError) as e:
            st.plan([box(0),box(0,rgb=[1,2,3])],'qa',SRC)
        self.assertEqual(str(e.exception),'DUPLICATE_SHELL')

    def test_compare_ab(self):
        shells=[box(i) for i in range(2)]
        prop=dict(shells=shells)

        def native(tag):
            return dict(meshes=[dict(vertices=s['vertices'],triangles=[[0,1,2]],rgb=s['rgb'],mesh='m%d'%i,
                                     ids=[tag+str(i),tag+'s'+str(i)]) for i,s in enumerate(shells)])
        r=st.compare_ab(native('a'),native('b'),prop)
        self.assertEqual(r['status'],'MATCH')
        bad=native('b')
        bad['meshes'][1]['mesh']='x'
        self.assertRaises(ValueError,st.compare_ab,native('a'),bad,prop)
        self.assertRaises(ValueError,st.compare_ab,native('a'),native('a'),prop)

    def test_cli_plan_only_writes_nothing(self):
        self.assertRaises(ValueError,st.load,['x.json'])
        self.assertRaises(ValueError,st.load,[__file__,'../bad'])
        self.assertRaises(ValueError,st.load,[__file__,'ok','--go'])


if __name__=='__main__':
    unittest.main()
