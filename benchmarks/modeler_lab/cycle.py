"""Bounded, sequential multimodal controller. It cannot open a model session or Maya."""
import json
from time import monotonic
from .qa import assess
from .clearance import measure, projected
from .plan import BUDGET, PINS, TARGET, digest, encode, require, save, source, VIEWS, pin
from .bridge import Forge, catalog
from .capture import image_inputs, frames


def prompt():
    return (source.HERE/'MODELER-LAB.md').read_text(encoding='utf8').split('## Минимальная')[0]+"""
You are the artist. Use the current PNGs, sample grid and frame hash. Only use the provided tools.
Supply explicit indexed faces, UV indices per face, normalized corner normals flattened in face order.
One connected closed surface without handles. Use outward winding and planar convex faces, triangulating concave
regions. Positive UV orientation, no overlap, no UV id shared by different vertices. Unit normals within 0.0001.
Keep all vertices in x [-6,6], y [50,70], z [-1,12] cm. A whole new mesh replaces a prior candidate only at commit.
The clearance field reports the smallest signed Z separation and its XY location.
Negative separation means penetration. Fix it before finishing. Do not send code or paths. Propose one complete mesh per round. Cite an actual visible feature in observation.
If revising, identify the defect and the change before submitting the complete replacement. A revision replaces only
your previous result. No retries. After creation return {"action":"inspect"} and wait for fresh images.
Only after inspecting the new front, side, rear, three-quarter and wire images, either revise or return
{"action":"finish","frame":"<current hash>","assessment":"<specific strengths and defects>"}.
If the result is unacceptable and cannot be corrected, return {"action":"hold"}. Never treat a stale frame as success.
"""


class Trial:
    """host methods execute serially on the authorized host. Agent input never selects its files or backend."""
    def __init__(self,arm,folder,host,ask):
        self.arm,self.folder,self.host,self.ask=arm,folder,host,ask
        self.tools=catalog(arm)
        self.events=[]
        self.calls=self.revisions=self.native=0
        self.last=None
        self.started=False
        self.writer=None

    def commit(self,mesh):
        # Preview is read-only, including previews of subsequent revisions.
        require(self.host.witness()==self.state,'STALE_AT_WRITE')
        if self.revisions:
            self.host.undo_owned(self.state)
            self.native+=1
            self.state=self.host.witness()
            require(self.state['scene']==self.initial['scene'],'RESTORE')
        self.native+=1
        return self.host.direct(mesh) if self.arm=='A' else self.host.forge_create(mesh)

    def dispatch(self,name,args):
        require(monotonic()<self.deadline and self.calls<BUDGET['model_tools'],'CALL_BUDGET')
        self.calls+=1
        event=dict(name=name,input_sha256=digest(encode(args)),turn=self.turn,ms=None,completed=False)
        self.events.append(event)
        save(self.folder/f'call-{self.calls}.json',event)
        start=monotonic()
        try:
            require(not self.wrote and self.revisions<BUDGET['proposals'],'PROPOSAL_LIMIT')
            require(self.host.witness()==self.state,'STALE_SCENE')
            if name==self.tools[0]['name']:
                require(not self.proposed and set(args)=={'mesh','observation','frame'}
                        and args['frame']==self.frame,'STALE_FRAME')
                note=args['observation']
                require(type(note)==str and 1<=len(note.strip())<=1000,'OBSERVATION')
                mesh=args['mesh']
                require(mesh['name']==TARGET and len(encode(mesh))<=BUDGET['payload_bytes']
                        and digest(encode(mesh))!=self.last,'SCOPE_OR_UNCHANGED')
                self.host.check_payload(mesh)
                clearance=measure(self.source,projected(mesh))
                save(self.folder/f'clearance-{self.turn}.json',clearance)
                save(self.folder/f'proposal-{self.turn}.json',args)
                self.proposed=True
                self.candidate=mesh
                if self.arm=='B':
                    return_value=self.writer.preview(mesh)
                    event['completed']=True
                    return return_value
                receipt=self.commit(mesh)
            else:
                require(self.arm=='B' and name=='forge_mesh_apply' and self.proposed and set(args)=={'preview'},
                        'UNEXPECTED_TOOL')
                receipt=self.writer.apply(args['preview'])
            self.host.verify_created(self.candidate,receipt,self.initial)
            self.state=self.host.witness()
            require(self.state['scene']!=self.initial['scene'],'NO_DELTA')
            self.last=digest(encode(self.candidate))
            self.revisions+=1
            self.wrote=True
            event['completed']=True
            return dict(status='CREATED',mesh=self.last)
        finally:
            event['ms']=round((monotonic()-start)*1000)

    def run(self):
        require(not self.started,'NO_REPEAT')
        require(self.folder.is_dir() and not (self.folder/'trial.json').exists() and
                not list(self.folder.glob('call-*.json')),'NONEMPTY_TRIAL')
        save(self.folder/'started.json',dict(arm=self.arm))
        self.started=True
        start=monotonic()
        self.deadline=start+BUDGET['seconds']
        log=dict(status='HOLD',arm=self.arm,events=self.events,turns=[],captures=[],model_calls=0)
        try:
            self.initial=self.state=self.host.witness()
            if self.arm=='B':
                self.writer=Forge(self.folder,self.host.witness,self.commit,self.host.forge_validate)
            last_frames=None
            for self.turn in range(1,BUDGET['turns']+1):
                self.proposed=self.wrote=False
                t=monotonic()
                images=self.host.capture(self.turn)
                seen=frames(images)
                evaluated=json.loads((images/'evaluated.json').read_bytes())
                if self.turn==1:
                    self.source=evaluated['source']
                require(evaluated['source']==self.source,'SOURCE_GEOMETRY_DRIFT')
                measurements=assess(images,evaluated)
                require(self.host.witness()==self.state,'CAPTURE_DRIFT')
                require(last_frames is None or any(seen[v]['pixels']!=last_frames[v]['pixels']
                        for v in ('front','three_quarter')),'NO_VISIBLE_CHANGE')
                last_frames=seen
                self.frame=digest(encode(dict(images=seen,scene=self.state,turn=self.turn,
                                                   geometry=pin(images/'evaluated.json'))))
                files={p.name:pin(p) for p in images.iterdir() if p.is_file()}
                log['captures'].append(dict(frame=self.frame,images=seen,files=files,ms=round((monotonic()-t)*1000)))
                context=dict(measurements=measurements,frame=self.frame,revision=self.revisions,remaining=BUDGET['proposals']-self.revisions)
                if self.turn==1:
                    context.update(task=prompt(),samples=PINS['surface_samples'],budget=BUDGET)
                items=[dict(type='text',text=encode(context).decode()),*image_inputs(images,seen)]
                if self.turn==1:
                    refs=self.folder.parent/'refs'
                    reference=frames(refs)
                    require(all(p['sha256']==PINS['source_sha256'][key+'.png'] for key,p in reference.items()),
                            'REFERENCE_DRIFT')
                    items.extend([dict(type='text',text='Frozen reference views, not the current candidate.'),
                                  *image_inputs(refs,reference)])
                metrics={}
                log['turns'].append(metrics)
                left=self.deadline-monotonic()
                require(left>0,'DEADLINE')
                answer=self.ask(items,self.dispatch,metrics,min(BUDGET['seconds_per_turn'],left))
                save(self.folder/f'answer-{self.turn}.json',answer)
                tokens=metrics['tokens']
                require(0<tokens['total']==tokens['input']+tokens['output'] and tokens['total']<=BUDGET['tokens']
                        and monotonic()<self.deadline,'BUDGET')
                if answer.get('action')=='finish':
                    require(not self.proposed and self.revisions and answer.get('frame')==self.frame and
                            type(answer.get('assessment'))==str and answer['assessment'].strip(),'UNSEEN_RESULT')
                    require(self.host.witness()==self.state,'FINAL_DRIFT')
                    log['history']=self.host.history_check(self.state,self.initial)
                    require(log['history']==dict(undo=True,redo=True,identity=True),'UNDO_REDO')
                    require(monotonic()<self.deadline,'DEADLINE')
                    log['status']='REVIEW_REQUIRED'
                    return log
                require(answer=={'action':'inspect'} and self.wrote,'INCOMPLETE')
            raise ValueError('NO_FINAL_REVIEW')
        finally:
            log.update(model_calls=self.calls,mutations=self.native,proposals=self.revisions,
                       corrections=max(0,self.revisions-1),wall_ms=round((monotonic()-start)*1000))
            save(self.folder/'trial.json',log)
