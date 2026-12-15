"""Deterministic tests of compact input. Uses the actual qualified unedited surface, no model."""
from pathlib import Path
import json,sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from modeler_native.front import fit
from modeler_native import shared
from modeler_lab import plan,host,clearance,bridge
from modeler_mesh import validate


class Fit(unittest.TestCase):
    def setUp(self):
        folder=plan.LAB/'views-04/B'
        f=folder/'view-1/evaluated.json'
        self.assertEqual(plan.pin(f),json.loads((folder/'views-pass.json').read_bytes())['files'][f.name])
        self.source=json.loads(f.read_bytes())['source']
        self.relief=dict(outline=[[-5,51,.85],[5,51,.87],[5,67,.9],[0,64,.86],[-4,68,.86]],
                         interior=[[-1,55,1.3],[1,57,1.23]],gap=.035)

    def test_repeatable(self):
        m=fit(self.source,self.relief)
        host.scope(m)
        self.assertEqual(m,fit(self.source,self.relief))
        self.assertTrue(validate(m)['ok'])
        self.assertLess(len(plan.encode(m)),plan.BUDGET['payload_bytes'])
        self.assertGreater(clearance.measure(self.source,clearance.projected(m))['min_gap_cm'],.0049)
        for i,(x,y,_) in enumerate(self.relief['outline']+self.relief['interior']):
            self.assertEqual(m['vertices'][i][:2],[x,y])

    def test_invalid(self):
        for kv in (dict(gap=1),dict(interior=[[0,69,1]]),dict(interior=[[0,64,1]]),
                   dict(file='x'),dict(outline=self.relief['outline']*2)):
            with self.assertRaises(ValueError):
                fit(self.source,dict(self.relief,**kv))

    def test_equivalence(self):
        a,b=[shared.catalog(v) for v in 'AB']
        self.assertEqual(a[0]['inputSchema'],b[0]['inputSchema'])
        for v in 'AB':
            self.assertEqual([t['name'] for t in shared.catalog(v)],[t['name'] for t in bridge.catalog(v)])


if __name__=='__main__':
    unittest.main()
