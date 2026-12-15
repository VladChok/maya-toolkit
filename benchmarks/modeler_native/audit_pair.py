"""Evidence across the preserved A run and the resumed B session. No fictitious matching pair."""
from pathlib import Path
import sys, json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from modeler_lab import plan,compare
from modeler_lab.plan import LAB,require,save,pin
from first_assembly_hold.guard import require_closed_profile
from modeler_native import resume,packet
from modeler_native.record import record

roots={'A':LAB/'run-02','B':LAB/'run-04'}


def read(p):
    return json.loads(p.read_bytes())


def audit():
    plan.verify(roots['B'])
    prior=resume.check(roots['B'])
    a,b=roots['A']/'A',roots['B']/'B'
    require(pin(a/'reference-1.png')==pin(b/'reference-1.png'),'REFERENCE')
    require(pin(a/'Tron.ma')==pin(b/'Tron.ma')==plan.PINS['source_sha256']['Tron_baseline.ma'],'SCENE')
    require(not a.samefile(b) and not (a/'Tron.ma').samefile(b/'Tron.ma'),'COPIES')
    for f in (a,b,resume.OLD):
        require_closed_profile(f/'profile')
        require(read(f/'permit.json')['driver']['compact.py']==pin(HERE/'compact.py'),'COMPACT')
        require(read(f/'permit.json')['driver']['front.py']==pin(HERE/'front.py'),'FIT')
        require(read(f/'session.json')['history']==0,'HISTORY')
    report={}
    for arm,root in roots.items():
        f=root/arm
        log=read(f/'trial.json')
        require(read(f/'launch.json')['status']=='PASS' and pin(f/'Result.ma')==read(f/'export.json')['sha256'],'EXPORT')
        internal=dict(trial_sha256=pin(f/'trial.json'),manual_interventions=0,notes='Integrity check only',
                      gates=dict.fromkeys(compare.RUBRIC['gates'],False),
                      geometry=dict.fromkeys(compare.RUBRIC['geometry'],0),art=dict.fromkeys(compare.RUBRIC['art'],0))
        out=compare.summarize(root,arm,internal)
        for k in ['geometry','art','eligible']:
            del out[k]
        checks=out.pop('measured')
        scans=[json.loads(s) for s in (f/'capture-states.jsonl').read_bytes().splitlines()]
        require(len(scans)==2*len(log['turns']) and scans[::2]==scans[1::2],'CAPTURE')
        require(all(s['depth']==scans[0]['depth']+1 for s in scans[2:]),'HISTORY_DEPTH')
        require(read(f/f"answer-{len(log['turns'])}.json")['frame']==log['captures'][-1]['frame'],'REVIEW')
        actual=log['turns']
        if arm=='B':
            restore=read(f/'restore.json')
            require(restore['input_sha256']==resume.MESH and actual[0]['turns_sent']==0,'RESTORE')
            actual=prior['turns']+actual[1:]
            out['wall_ms']+=prior['wall_ms']
            out['turn_ms']+=prior['turns'][0]['elapsed_ms']
            out['native_operations']+=prior['mutations']
            out['controller_restore_calls']=2
            out['unreported_usage_reserve']=resume.RESERVE
            out['interrupted_usage_is_lower_bound']=True
            out['first_apply']='ROLLED_BACK'
        tools=[t['name'] for row in actual for t in row['tools']]
        require(len(tools)==out['model_tools']<=6 and len(actual)<=4 and out['corrections']<=2,'CALLS')
        require(all(r['elapsed_ms']<=240000 for r in actual) and out['wall_ms']<=900000,'TIME')
        require(out['tokens_total']+out.get('unreported_usage_reserve',0)<=120000,'TOKENS')
        report[arm]=dict(metrics=out,tools=tools,turns=len(actual),numeric_checks=checks,
            history=log['history'],closure=record(root,arm)['closure'],profile='EMPTY',
            trial_sha256=pin(f/'trial.json'),model_input_plan=pin(root/'plan.json'),
            manual_plugin_loads=1+(arm=='B'))
    prev=LAB/'run-01/A'
    hold=read(prev/'trial.json')
    require(hold['status']=='HOLD' and hold['turns'][-1]['tokens']['total']>120000,'STOP')
    old=dict(status='EXCLUDED_BUDGET',arm='A',turns=len(hold['turns']),corrections=hold['corrections'],
             wall_ms=hold['wall_ms'],usage=hold['turns'][-1]['tokens'],model_tools=hold['model_calls'],
             trial_sha256=pin(prev/'trial.json'),other_arm_started=(prev.parent/'B/started.json').exists())
    return dict(model=plan.MODEL,budget=plan.BUDGET,excluded=old,arms=report,art_review='PENDING_BLIND_REVIEW',
                comparable_costs=False,reason='B technical rollback, resumed thread, partial token counter')


if __name__=='__main__':
    d=audit()
    print(json.dumps(d,indent=2))
    if '--save' in sys.argv:
        save(HERE/'results.json',d)
    if '--seal' in sys.argv:
        packet.seal(roots['B'],roots)
