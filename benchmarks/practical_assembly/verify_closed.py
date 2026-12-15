"""Local cross-check after closure. No launcher, session, commands or recovery."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from practical import select, review, guard, r, O, require


def summarize():
    report = review()
    host=r.OUT/'maya'
    launch=O.load(host/'launch.json')
    events=[json.loads(line) for line in (host/'ui-events.jsonl').read_bytes().splitlines()]
    report['closure']={k:launch[k] for k in ('child_gone','peers_preserved','peer_listeners_preserved','pins_preserved')}
    require(all(value is True for value in report['closure'].values())
            and not (host/'codex-grant.private').exists(), 'CHECK_CLOSURE')
    report['attempt']=int(r.HOME.name)
    report['archive_sha256']=O.sha(r.HOME/'closed.json')
    report['qualification_sha256']=O.sha(r.QUAL)
    report['allowlist']=guard.saved_state(host/'profile')
    report['dispatch']=[e['operation'] for e in events if e['event']=='v1_dispatch']
    report['grants']=sum(e['event']=='v1_grant_issued' for e in events)
    started=[e['monotonic'] for e in events if e['event']=='original_timer_registered']
    ready=[e['monotonic'] for e in events if e['event']=='settle_sample' and e['ik_ready']]
    if ready:
        report['first_ready_ms']=round(1000*(ready[0]-started[0]))
    if report['status']=='PASS':
        require(report['dispatch']==['model.preview','model.apply'] and report['grants']==1, 'GRANT_DISPATCH')
        require(report['allowlist']=='EMPTY' and ready, 'ALLOWLIST_OR_IK')
        report['tool_ms']=[v['ms'] for v in O.load(r.OUT/'model-metrics.json')['tools']]
        report['stop_undo']=[e['chunks'] for e in events if e['event']=='verified_undo_sequence']
        require(report['stop_undo']==[1], 'CLEANUP')
        for name in ('start','done','undone','redone'):
            require(O.load(r.OUT/(name+'.json'))['fired']==0,'FAULT_INJECTION')
        report['profiles_reused']=False
    return report


if __name__=='__main__':
    select(int(sys.argv[1]))
    print(json.dumps(summarize(),indent=2))
