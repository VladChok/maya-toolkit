"""One explicit attempt per process. Reuse the frozen controller and B1.1 host."""
import argparse
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
HOLD = HERE.parent/'first_assembly_hold'
sys.path[:0] = [str(HERE.parent/'first_assembly'), str(HOLD)]
import run as r
import guard
from run import O, persist, require, smoke

ROOT = r.HOME/'practical'
BASE = r.describe
CONTROL = smoke.control
BOOT = smoke.bootstrap
GUARD = HOLD/'guard.py'


def describe():
    plan = BASE()
    for path in (Path(__file__), HERE/'test_practical.py', GUARD, HOLD/'evidence.json'):
        plan['files'][path.resolve().relative_to(r.ROOT).as_posix()] = O.sha(path)
    plan.update(driver_sha256=O.digest(plan['files']), status='PRACTICAL_OWNER_GO',
                attempt=int(r.HOME.name), max_attempts=3, settle_deadline=60,
                trust='manual once, empty before/after plugin, before service and at exit')
    return plan


def select(n):
    require(n in (1, 2, 3) and ROOT.resolve()==ROOT, 'ATTEMPT')
    home = ROOT/f'{n:02}'
    require(home.resolve()==home, 'DIRECTORY')
    r.HOME, r.OUT, r.LEASE = home, home/'run-01', home/'approval.json'
    r.PLAN, r.QUAL, r.describe = home/'plan.json', home/'qualification.json', describe
    for k in ('OPENAI_API_KEY','CODEX_API_KEY'):
        os.environ.pop(k,None)
    os.environ['TEMP']=os.environ['TMP']=str(home/'temp')


def eligible():
    for i in range(1,int(r.HOME.name)):
        prev = ROOT/f'{i:02}'
        closed = O.load(prev/'closed.json')
        host = prev/'run-01/maya'
        require(closed['status']=='HOLD' and closed['plan']==O.sha(prev/'plan.json')
                and O.load(prev/'approval.json')['plan']==closed['plan'], 'PREVIOUS')
        launch = O.load(host/'launch.json')
        require(all(launch[k] is True for k in ('child_gone','peers_preserved',
                'peer_listeners_preserved','pins_preserved')) and not (host/'codex-grant.private').exists(),
                'PREVIOUS_CLOSURE')
        # No retry across a dispatched or possibly dispatched write.
        require(not (prev/'run-01/intent-1.json').exists()
                and not any(O.load(p)['operation']=='model.apply' for p in host.glob('wire-*.json')),
                'PREVIOUS_APPLY')
    require(not any((ROOT/f'{i:02}'/'approval.json').exists() for i in range(int(r.HOME.name),4)),
            'ATTEMPT_CONSUMED')


def bootstrap(code, host):
    boot = BOOT(code, host)
    key = '; from forge_b11_mcp.host import start; start('
    require(boot.count(key)==1,'BOOTSTRAP')
    hook = ('; import runpy; runpy.run_path('+repr(str(r.HERE/'qa_guard.py'))+
            ")['attach']("+repr(str(host))+'); from forge_b11_mcp.host import HostB11Mcp, schedule; '+
            'guarded=runpy.run_path('+repr(str(GUARD))+")['guarded_host'](HostB11Mcp); "+
            'from functools import partial; start=partial(schedule,cls=guarded); start(')
    return boot.replace(key, hook)


def child():
    r.frozen()
    require(O.load(r.LEASE)==dict(plan=O.sha(r.PLAN),qualification=O.sha(r.QUAL))
            and r.OUT.is_dir() and not (r.OUT/'maya').exists(), 'CHILD_SCOPE')
    persist(r.OUT/'host-start.json',dict(plan=O.sha(r.PLAN)))
    with patch.object(smoke,'bootstrap',bootstrap):
        return smoke.launch(r.OUT/'maya')


def admission(host):
    events=[json.loads(line) for line in (host/'ui-events.jsonl').read_bytes().splitlines()]
    steps=[e['stage'] for e in events if e['event']=='trust_empty' and e['main_thread']]
    require(steps==['before_plugin','after_plugin','before_service'], 'TRUST_STAGES')
    require([e['seconds'] for e in events if e['event']=='fixture_wait_budget']==[60], 'WAIT')
    require(sum(e['event']=='owned_dialog_shown' and e.get('title')==
            'Untrusted Plugin Loading - Security Warning' for e in events)==1, 'DIALOG')
    samples=[e for e in events if e['event']=='settle_sample']
    last=samples[-1]
    require(last['ik_ready'] and last['equal_samples']>=3 and last['stable_seconds']>=3, 'IK')
    return dict(stages=steps, samples=len(samples), stable_seconds=last['stable_seconds'])


def guarded_walk(*args):
    persist(r.OUT/'admission.json',admission(r.OUT/'maya'))
    return r.walk(*args)


def control(out, stop, command):
    require(out==r.OUT and stop=='redo' and command[-1]=='--child', 'SCOPE')
    cmd=[sys.executable,'-I','-B',str(HERE/'practical.py'),r.HOME.name,'child']
    with patch.object(smoke,'walk',guarded_walk):
        rc = CONTROL(out, stop, cmd)
    host = out/'maya'
    if rc==0:
        require(O.load(host/'launch.json')['child_gone'] is True,'EXIT')
        guard.require_closed_profile(host/'profile')
        persist(out/'trust-exit.json',dict(empty=True, sha256=O.sha(host/'profile/2026/prefs/userPrefs.mel')))
    return rc


def review():
    import review_first
    report=review_first.review()
    if report['status']=='PASS':
        host=r.OUT/'maya'
        guard.require_closed_profile(host/'profile')
        require(O.load(r.OUT/'trust-exit.json')==dict(empty=True,sha256=O.sha(host/'profile/2026/prefs/userPrefs.mel'))
                and admission(host)==O.load(r.OUT/'admission.json'), 'TRUST_EVIDENCE')
        report.update(trust='EMPTY',admission=admission(host))
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('number',type=int,choices=(1,2,3))
    p.add_argument('action',choices=('prepare','qualify','verify','execute','child','review'))
    p.add_argument('--sha')
    args=p.parse_args()
    select(args.number)
    if args.action in ('prepare','qualify','verify','execute'):
        eligible()
    if args.action=='prepare':
        r.HOME.mkdir()
        for name in ('temp','empty'):
            (r.HOME/name).mkdir()
        persist(r.PLAN,describe())
        print(O.sha(r.PLAN))
    elif args.action=='qualify':
        r.qualify()
    elif args.action=='verify':
        r.check()
        print('READY',O.sha(r.PLAN))
    elif args.action=='child':
        sys.exit(child())
    elif args.action=='execute':
        with patch.object(smoke,'control',control):
            r.execute(args.sha)
    else:
        print(json.dumps(review(),indent=2))
