"""Offline-only tests. A tetrahedron and a planar test patch stand in for the crest and throne."""
from pathlib import Path
import copy
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modeler_lab import plan, capture, bridge, cycle, host, qa, channel
import time
from modeler_lab.plan import save, TARGET, VIEWS, digest, encode, require


def sample(height=2):
    import math
    points=[[-1,56,1],[1,56,1],[0,58,1],[0,57,height]]
    faces=[[0,2,1],[0,1,3],[1,2,3],[2,0,3]]
    normals=[]
    for a,b,c in faces:
        x,y,z=[i-j for i,j in zip(points[b],points[a])]
        u,v,w=[i-j for i,j in zip(points[c],points[a])]
        normal=[y*w-z*v,z*u-x*w,x*v-y*u]
        normals.extend([[i/math.hypot(*normal) for i in normal]]*3)
    uvs=[[x+u,y+v] for x in (.05,.55) for y in (.05,.55) for u,v in ((0,0),(.35,0),(0,.35))]
    return dict(name=TARGET,vertices=points,faces=faces,uvs=uvs,uv_faces=[[i,i+1,i+2] for i in range(0,12,3)],normals=normals)


class Imitation:
    def __init__(self,folder):
        self.folder=folder
        self.mesh=None
        self.writes=[]
        self.undos=0

    def witness(self):
        return dict(scene=digest(encode(self.mesh)),depth=int(bool(self.mesh)))

    def capture(self,turn):
        from PIL import Image,ImageDraw
        path=self.folder/f'view-{turn}'
        path.mkdir()
        data=dict(source=dict(vertices=[[-9,48,1],[9,48,1],[9,72,1],[-9,72,1]],triangles=[[0,1,2],[0,2,3]]))
        # A non-planar side silhouette is needed even in the unedited control.
        data['source']['vertices'][-1][2]=.9
        if self.mesh:
            data['crest']=dict(vertices=self.mesh['vertices'],triangles=self.mesh['faces'])
        save(path/'evaluated.json',data)
        for i,v in enumerate(VIEWS):
            for wire in (0,1):
                im=Image.new('RGB',(1200,1200))
                ImageDraw.Draw(im).rectangle((500,350,600+2*i+wire,400+turn),fill='white')
                im.save(path/(v+('_wire' if wire else '')+'.png'))
        return path

    check_payload=staticmethod(host.scope)
    @staticmethod
    def forge_validate(mesh):
        from modeler_mesh.geometry import validate
        return validate(mesh)
    def write(self,m,arm):
        assert self.mesh is None
        self.mesh=m
        self.writes.append(arm)
        return dict(verified=True)
    def direct(self,m):
        return self.write(m,'A')
    def forge_create(self,m):
        return self.write(m,'B')
    def verify_created(self,m,r,initial):
        assert self.mesh==m and r['verified']
    def undo_owned(self,state):
        assert state==self.witness()
        self.mesh=None
        self.undos+=1
    def history_check(self,*args):
        return dict(undo=True,redo=True,identity=True)


class Offline(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=plan.LAB/'temp')
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.sim=Imitation(self.root)
        self.b=bridge.Forge(self.root,self.sim.witness,self.sim.forge_create,host.scope)

    def test_thin_penetration(self):
        from modeler_lab.clearance import measure
        base=dict(vertices=[[0,0,0],[4,0,0],[0,4,0]],triangles=[[0,1,2]])
        small=dict(vertices=[[1,1,.1],[1.002,1,-.03],[1,1.002,.04]],triangles=[[0,1,2]])
        result=measure(base,small)
        self.assertAlmostEqual(result['min_gap_cm'],-.03)
        self.assertEqual(result['xy_cm'],[1.002,1])

    def test_edge_crossing(self):
        from modeler_lab.clearance import measure
        a=dict(vertices=[[-2,-1,0],[2,-1,0],[0,2,0]],triangles=[[0,1,2]])
        b=dict(vertices=[[-2,1,1],[2,1,1],[0,-2,-2]],triangles=[[0,1,2]])
        self.assertAlmostEqual(measure(a,b)['min_gap_cm'],-1)
        self.assertAlmostEqual(measure(b,a)['min_gap_cm'],-1)

    def test_vertical_wall(self):
        from modeler_lab.clearance import measure
        a=dict(vertices=[[0,0,0],[0,2,0],[0,1,1]],triangles=[[0,1,2]])
        b=dict(vertices=[[0,.5,.2],[0,1.5,.2],[0,1,2]],triangles=[[0,1,2]])
        self.assertAlmostEqual(measure(a,b)['min_gap_cm'],-.8)
        for p in b['vertices']:
            p[0]=1
        with self.assertRaisesRegex(ValueError,'NO_BACKING'):
            measure(a,b)

    def test_copy_isolation(self):
        with patch.object(plan,'LAB',self.root):
            root=self.root/'pair'
            plan.prepare(root)
            with self.assertRaises(FileExistsError):
                plan.prepare(root)
            (root/'B/Tron.ma').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'COPY_DRIFT'):
                plan.verify(root)
            self.assertEqual(plan.pin(root/'A/Tron.ma'),plan.PINS['source_sha256']['Tron_baseline.ma'])

    def test_drift(self):
        e=self.b.preview(sample())
        self.sim.mesh=sample(3)
        with self.assertRaisesRegex(ValueError,'SCENE_CHANGED'):
            self.b.apply(e['preview'])
        self.assertFalse(self.sim.writes)

    def test_tamper(self):
        key=self.b.preview(sample())['preview']
        p=self.root/(key+'.mesh')
        p.write_bytes(p.read_bytes().replace(b'56',b'57'))
        with self.assertRaisesRegex(ValueError,'BLOB_CHANGED'):
            self.b.apply(key)

    def test_duplicate(self):
        key=self.b.preview(sample())['preview']
        with self.assertRaisesRegex(ValueError,'OTHER_PREVIEW'):
            self.b.apply('other')
        self.b.apply(key)
        with self.assertRaisesRegex(ValueError,'NO_PREVIEW'):
            self.b.apply(key)
        self.assertEqual(self.sim.writes,['B'])

    def test_loss(self):
        def lost(m):
            self.sim.forge_create(m)
            raise TimeoutError()
        self.b.write=lost
        key=self.b.preview(sample())['preview']
        with self.assertRaises(TimeoutError):
            self.b.apply(key)
        with self.assertRaises(ValueError):
            self.b.preview(sample())
        self.assertTrue(self.b.held)
        self.assertEqual(self.sim.writes,['B'])

    def test_outside(self):
        for k,v in [('name','Other'),('vertices',[[0,0,0]]*4),('normals',[[0,0,0]]*12),('faces',[[0,1,99]]*4)]:
            with self.assertRaises(ValueError):
                self.b.preview(dict(sample(),**{k:v}))

    def test_buffers(self):
        m=sample()
        actual=dict(points=m['vertices'],sets=['map1'],counts=[3]*4,uv_counts=[3]*4,
                    indices=sum(m['faces'],[]),uv_ids=list(range(12)),uvs=m['uvs'],normals=m['normals'])
        host.verify_buffers(m,actual)
        for key in ('points','normals','uvs','indices','uv_ids','sets'):
            with self.assertRaises(ValueError):
                host.verify_buffers(m,dict(actual,**{key:[]}))

    def test_no_preview_mutation(self):
        self.sim.mesh=sample()
        before=self.sim.witness()
        packet=self.b.preview(sample(2.1))
        self.assertEqual(self.sim.witness(),before)
        self.assertEqual(packet['scene'],digest(encode(before)))

    def test_reject_stale_capture(self):
        trial=cycle.Trial('B',self.root,self.sim,None)
        trial.turn,trial.deadline=1,float('inf')
        trial.frame='a'*64
        trial.wrote=trial.proposed=False
        trial.state=self.sim.witness()
        with self.assertRaisesRegex(ValueError,'STALE_FRAME'):
            trial.dispatch('forge_mesh_preview',dict(frame='b'*64,mesh=sample(),observation='test'))
        self.assertFalse(self.sim.writes)

    def test_duplicate_trial(self):
        save(self.root/'started.json',{})
        with self.assertRaises(FileExistsError):
            cycle.Trial('A',self.root,self.sim,None).run()

    def test_capture_drift(self):
        seen=capture.frames(plan.source.VIEWS)
        seen['front']['sha256']='wrong'
        with self.assertRaisesRegex(ValueError,'FRAME_DRIFT'):
            capture.image_inputs(plan.source.VIEWS,seen)

    def test_unchanged_view(self):
        path=self.sim.capture(1)
        (path/'front.png').write_bytes((path/'rear.png').read_bytes())
        with self.assertRaisesRegex(ValueError,'DUPLICATE_FRAME'):
            capture.frames(path)

    def connect(self,arm):
        folder=self.root/arm
        self.sim=Imitation(folder)
        self.sim.arm=arm
        (folder/'channel').mkdir(parents=True)
        config=dict(folder=folder/'channel',key=os.urandom(32),deadline=time.monotonic()+60,arm=arm)
        return channel.Remote(**config),channel.Dispatcher(self.sim,**config)

    def test_remote_wrong_arm(self):
        remote,server=self.connect('A')
        with patch.object(channel.time,'sleep',lambda _:server.poll()),self.assertRaisesRegex(ValueError,'ROUTE'):
            remote.forge_create(sample())
        self.assertTrue(server.closed and remote.closed)
        self.assertFalse(self.sim.writes)

    def test_remote_bad_tag(self):
        remote,server=self.connect('B')
        server.key=os.urandom(32)
        with patch.object(channel.time,'sleep',lambda _:server.poll()),self.assertRaisesRegex(ValueError,'BINDING'):
            remote.forge_create(sample())
        self.assertFalse(self.sim.writes)

    def test_remote_large(self):
        remote,server=self.connect('B')
        blob=dict(demo='x'*120000)
        channel.emit(remote.folder,0,'request',remote.key,blob)
        self.assertLess((remote.folder/'000-request.ready').stat().st_size,1024)
        self.assertEqual(channel.receive(remote.folder,0,'request',server.key),blob)

    def test_remote_loss(self):
        remote,server=self.connect('B')
        def lost(_):
            server.poll()
            raise TimeoutError()
        with patch.object(channel.time,'sleep',lost),self.assertRaises(TimeoutError):
            remote.forge_create(sample())
        with self.assertRaisesRegex(ValueError,'CHANNEL_CLOSED'):
            remote.forge_create(sample())
        self.assertEqual(self.sim.writes,['B'])

    def test_model_cycle(self):
        refs=self.root/'refs'
        refs.mkdir()
        for file in plan.source.VIEWS.glob('*.png'):
            (refs/file.name).write_bytes(file.read_bytes())
        save(self.root/'plan.json',plan.spec())
        reviews={}
        for arm in ('A','B'):
            folder=self.root/arm
            remote,server=self.connect(arm)
            sim=self.sim
            (folder/'Tron.ma').write_bytes((plan.source.SOURCE/'Tron_baseline.ma').read_bytes())
            def ask(items,call,metrics,limit):
                state=json.loads(items[0]['text'])
                rev=state['revision']
                self.assertEqual(sum(e['type']=='image' for e in items),13 if not rev else 7)
                metrics.update(tokens=dict(input=10,output=2,total=12,cached=0,reasoning=0),elapsed_ms=100)
                if rev==2:
                    return dict(action='finish',frame=state['frame'],assessment='Inspected the new ridge')
                args=dict(mesh=sample(2+rev),observation='Front ridge needs more depth',frame=state['frame'])
                resp=call(bridge.catalog(arm)[0]['name'],args)
                if arm=='B':
                    self.assertLess(len(encode(resp)),1024)
                    self.assertEqual(sim.undos,0)
                    self.assertEqual(len(sim.writes),rev)
                    call('forge_mesh_apply',dict(preview=resp['preview']))
                return dict(action='inspect')
            trial=cycle.Trial(arm,folder,remote,ask)
            with patch.object(channel.time,'sleep',lambda _:server.poll()):
                log=trial.run()
            self.assertEqual(log['status'],'REVIEW_REQUIRED')
            self.assertEqual(log['corrections'],1)
            self.assertEqual(sim.writes,[arm,arm])
            self.assertEqual(sim.undos,1)
            self.assertEqual(log['model_calls'],2 if arm=='A' else 4)
            from modeler_lab import compare
            rubric=compare.RUBRIC
            review=dict(trial_sha256=plan.pin(folder/'trial.json'),manual_interventions=0,
                        gates=dict.fromkeys(rubric['gates'],True),notes='Synthetic test only',
                        art=dict.fromkeys(rubric['art'],4),geometry=dict.fromkeys(rubric['geometry'],5))
            save(folder/'closed.json',dict(status='CLOSED',trial_sha256=review['trial_sha256'],
                                           plan_sha256=plan.pin(self.root/'plan.json')))
            save(folder/'session.json',dict(chatgpt=True,ordinary_usage=True,extra_credits=False,
                model='gpt-6.3-astra',effort='high',tier='default',history=0))
            result=compare.summarize(self.root,arm,review)
            self.assertEqual((result['geometry'],result['art']),(50,40))
            self.assertFalse(result['eligible'])  # the tetrahedron cannot be accepted as a crest
            reviews[arm]=copy.deepcopy(review)
            review['gates'][rubric['gates'][0]]=False
            self.assertFalse(compare.grade(review)['eligible'])
            with self.assertRaisesRegex(ValueError,'NO_REPEAT'):
                trial.run()
        with patch.object(plan,'LAB',self.root.parent):
            result=compare.compare(self.root,reviews)
        self.assertEqual(result['plan'],plan.pin(self.root/'plan.json'))
        self.assertFalse(result['cost_comparison_eligible'])
        self.assertEqual(result['delta_B_minus_A']['model_tools'],2)
        with patch.object(plan,'LAB',self.root.parent):
            blind=compare.blind_packet(self.root,self.root/'review')
        self.assertEqual(len(list(blind.glob('*/*.png'))),24)
        self.assertFalse((blind/'private-key.json').exists())
        changed=self.root/'A/view-3/evaluated.json'
        changed.write_bytes(b'{}')
        with patch.object(plan,'LAB',self.root.parent),self.assertRaisesRegex(ValueError,'CAPTURE_DRIFT'):
            compare.compare(self.root,reviews)


if __name__=='__main__':
    unittest.main()
