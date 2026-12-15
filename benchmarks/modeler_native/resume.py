"""Recover only the exact authored proposal after the documented smoothing rollback.
Never synthesize a model turn or resend a prior preview id. All artifacts remain separate.
"""
import json,time
from pathlib import Path
from first_assembly_hold.guard import require_closed_profile
from modeler_lab.plan import LAB,pin,save,digest,encode,require,BUDGET
from modeler_lab import capture,cycle
from . import compact
from .front import fit
ROOT=LAB/'run-02'
OLD=ROOT/'B'
MESH='f63207e51ed29eda8d5a4f7c7844c1832c4e726192d054f42d0e9439aab5bb4a'
RESERVE=24000  # additional margin for interrupted usage not reported by app-server


def read(p):
    return json.loads(p.read_bytes())


def check(root):
    require(root==LAB/'run-04','RESUME_ROOT')
    previous=LAB/'run-03/B'
    stopped=read(previous/'launch.json')
    require(all(stopped[k] for k in ('child_gone','peers_preserved','peer_listeners_preserved','pins_preserved'))
            and not any((previous/n).exists() for n in ('ready.json','session.json','started.json','channel','trial.json')),
            'PREVIOUS_SESSION')
    first=read(ROOT/'plan.json')
    active=read(root/'plan.json')
    for n in ['transaction.py','geometry.py']:
        first['common']['mesh_backend'][n]=active['common']['mesh_backend'][n]
    require(first==active,'SCOPE_DRIFT')
    for arm in 'AB':
        c=read(ROOT/arm/'launch.json')
        require(all(c[k] is True for k in ('child_gone','grant_absent','peers_preserved',
              'peer_listeners_preserved','pins_preserved','client_closed')),'EXIT')
        require_closed_profile(ROOT/arm/'profile')
    require(read(ROOT/'A/closed.json')['status']=='CLOSED' and
            read(ROOT/'A/closed.json')['trial_sha256']==pin(ROOT/'A/trial.json'),'A')
    prior=read(OLD/'trial.json')
    require(prior['status']=='HOLD' and prior['model_calls']==2 and len(prior['turns'])==1
            and prior['proposals']==0 and not list(OLD.glob('*.receipt')),'NO_REPLAY')
    require((OLD/'failure.txt').read_text().rstrip().endswith('EDIT_REJECTED_ROLLED_BACK: READBACK_EDGE_SMOOTHING'),
            'NOT_ROLLED_BACK')
    intent,=OLD.glob('*.intent')
    require(read(intent)['sha256']==digest(encode(read(OLD/'proposal-1.json')['mesh']))==MESH,'WRONG_MESH')
    require(MESH in (LAB/'native/sdk-09/check.log').read_text() and
            (LAB/'native/sdk-09/check.log').read_text().startswith('PASS '),'SDK')
    return prior


def restore(trial,ask):
    folder=trial.folder
    prior=check(folder.parent)
    old=prior['turns'][0]
    reported=old['tokens']['total']
    require(reported==9105 and prior['wall_ms']==41645,'BUDGET_SOURCE')
    used=reported+RESERVE
    estimate=11500
    original=read(OLD/'artist-1.json')
    saved=None

    def step(items,dispatch,metrics,seconds):
        nonlocal saved,estimate,used
        n=trial.turn
        if n==1:
            # This is a controller-only phase. Source metrics remain attributed to run-02.
            trial.deadline-=prior['wall_ms']/1000
            saved=items
            author=dict(original,frame=trial.frame)
            require(digest(encode(fit(trial.source,author['mesh'])))==MESH,'UNREPRODUCIBLE')
            t=time.monotonic()
            preview=dispatch('forge_mesh_preview',author)
            require(preview['sha256']==MESH,'PREVIEW_CHANGED')
            dispatch('forge_mesh_apply',dict(preview=preview['preview']))
            metrics.update(origin='controller_restore',turns_sent=0,tools=[],elapsed_ms=0,
                           restore_ms=round(1000*(time.monotonic()-t)),tokens=old['tokens'],
                           token_source='run-02/B last confirmed usage, incomplete')
            save(folder/'restore.json',dict(previous_trial=pin(OLD/'trial.json'),input_sha256=MESH,
                 source_turns=1,source_tools=2,reserved=RESERVE,prior_ms=prior['wall_ms'],
                 phase='controller_only',new_preview=preview['preview']))
            return dict(action='inspect')
        if n==2:
            # A fresh session sees its own original design, current frames and frozen references only.
            info=json.loads(saved[0]['text'])
            current=json.loads(items[0]['text'])
            info.update(current)
            info['continuation']='Inspect your restored first proposal below. First live image sheet shows it now. You have up to two corrections. Finish with assessment and current frame if satisfied.'
            info['own_prior_art']=original['mesh']
            refs=[r for r in saved if r['type']=='image'][7:]
            items=[dict(type='text',text=json.dumps(info)),*items[1:],*refs]
        packet,left=compact.inputs(items,folder,1 if n==2 else n,used,estimate)
        save(folder/f'budget-{n}.json',dict(charge_including_reserve=used,estimate=estimate,proposals_left=left))
        def guard(name,args):
            cost=(metrics.get('tokens') or {}).get('total',0)+reported+RESERVE
            require(left>0 and cost+estimate+2300<BUDGET['tokens'],'NO_COSTLY_FOLLOWUP')
            return dispatch(name,args)
        answer=ask(packet,guard,metrics,seconds)
        fresh=metrics['tokens'].copy()
        metrics['new_session_usage']=fresh
        updated=reported+fresh['total']+RESERVE
        estimate=int((updated-used)/max(1,metrics['usage_updates']))+1850
        used=updated
        require(used<=BUDGET['tokens'],'RESERVE')
        metrics['tokens']={k:v+old['tokens'][k] for k,v in fresh.items()}
        metrics['token_source']='both B sessions, interrupted prefix is a lower bound'
        return answer
    return step
