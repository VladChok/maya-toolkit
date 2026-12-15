from pathlib import Path
import json,sys,unittest,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modeler_lab import plan,cycle,capture
from modeler_native import compact,shared
from PIL import Image


class Test(unittest.TestCase):
    def test_inputs(self):
        folder=plan.LAB/'views-04/B/view-1'
        refs=plan.LAB/'pair-03/refs'
        images=capture.image_inputs(folder,capture.frames(folder))
        frozen=capture.image_inputs(refs,capture.frames(refs))
        data=dict(frame='a'*64,remaining=3,measurements={},task=cycle.prompt()+shared.EXTRA,
                  samples=plan.PINS['surface_samples'])
        with tempfile.TemporaryDirectory(dir=plan.LAB/'temp') as target:
            path=Path(target)
            packet,n=compact.inputs([dict(type='text',text=json.dumps(data)),*images,*frozen],path,1,0,7000)
            self.assertEqual((len(packet),n),(3,3))
            self.assertIn('Forge_FlameCrest',packet[0]['text'])
            self.assertNotIn('D:/',packet[0]['text'])
            self.assertEqual(len(json.loads(packet[0]['text'])['cm_grid_z_y50_to_70_x_minus6_to6_step2']),11)
            with Image.open(path/'current-1.png') as im:
                self.assertEqual(im.size,(768,512))
            self.assertEqual(compact.inputs([dict(type='text',text=json.dumps(data)),*images],path,2,77118,18000)[1],0)
            with self.assertRaisesRegex(ValueError,'REVIEW_RESERVE'):
                compact.inputs([dict(type='text',text=json.dumps(data)),*images],path,3,116000,9000)


if __name__=='__main__':
    unittest.main()
