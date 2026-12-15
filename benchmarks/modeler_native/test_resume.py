"""Rehearse recovery with the interrupted local B record. No native access or model request."""
import sys,tempfile,unittest,json
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modeler_native import resume,shared
from modeler_lab import plan,capture,cycle


class Recovery(unittest.TestCase):
    def test_continuation(self):
        previous=resume.OLD
        prior=resume.read(previous/'trial.json')
        src=previous/'view-1'
        imgs=capture.image_inputs(src,capture.frames(src))
        ref=previous.parent/'refs'
        refs=capture.image_inputs(ref,capture.frames(ref))
        a=dict(frame='d'*64,revision=0,remaining=3,measurements={},budget=plan.BUDGET,
               task=cycle.prompt()+shared.EXTRA,samples=plan.PINS['surface_samples'])
        calls=[]
        def dispatch(tool,args):
            calls.append(tool)
            return dict(sha256=resume.MESH,preview='test')
        def ask(items,cb,metrics,seconds):
            obj=json.loads(items[0]['text'])
            self.assertEqual(obj['frame'],'e'*64)
            self.assertEqual(obj['own_prior_art'],resume.read(previous/'artist-1.json')['mesh'])
            self.assertEqual(len(items),3)
            metrics.update(tokens=dict(input=9000,output=1000,total=10000,reasoning=500,cached=0),usage_updates=1)
            return dict(action='finish',frame=obj['frame'],assessment='synthetic only')
        with tempfile.TemporaryDirectory(dir=plan.LAB/'temp') as tmp,patch.object(resume,'check',return_value=prior):
            trial=shared.Artist('B',Path(tmp),None,None)
            trial.turn=1
            trial.deadline=100
            trial.source=resume.read(src/'evaluated.json')['source']
            trial.frame=a['frame']
            step=resume.restore(trial,ask)
            first={}
            step([dict(type='text',text=json.dumps(a)),*imgs,*refs],dispatch,first,100)
            self.assertEqual(first['turns_sent'],0)
            self.assertEqual(calls,['forge_mesh_preview','forge_mesh_apply'])
            trial.turn=2
            second={}
            step([dict(type='text',text=json.dumps(dict(frame='e'*64,revision=1,remaining=2,measurements={}))),*imgs],
                 dispatch,second,60)
            self.assertEqual(second['tokens']['total'],19105)


if __name__=='__main__':
    unittest.main()
