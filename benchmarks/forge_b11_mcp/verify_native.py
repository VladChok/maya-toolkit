"""Check the three native smoke receipts locally. The published extract excludes credentials, paths and profiles."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BUNDLE = 'b902f2a794d08a4df58b906b5c6481a40428834773deb8661a697541ea559928'


def load(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(mode):
    out = ROOT/('mcp-pi-'+mode+'-01')
    h = out/'maya'
    result = load(out/'result.json')
    launch, ui = load(h/'launch.json'), load(h/'ui-result.json')
    marker = load(h/'b11-mcp-session.json')
    assert marker == dict(adapter='forge-b11-mcp/1',edition='forge-b11/1',bundle=BUNDLE)
    assert all(sha(HERE/name)==v for name,v in result['sources'].items())
    assert all(sha(HERE.parent/'forge_b11'/name)==v for name,v in load(HERE/'pins.json')['sources'].items())
    assert result['status']=='PASS' and result['stop']==mode and not result['error']
    assert result['checks']['queue_witness'] and all(result['checks'].values())
    assert not result['trusted_plugin_path'] and result['plugin_dialog_shown'] and not result['model_runs']
    assert all(launch[k] for k in ('child_gone','peers_preserved','peer_listeners_preserved','pins_preserved'))
    assert not (h/'codex-grant.private').exists() and ui['maya_api']==20260300
    owners={load(f)['action']:load(f.with_suffix('.json'))['state'] for f in h.glob('owner-*.claimed')}
    assert owners=={'grant-assembly':'DONE','stop':'DONE'}
    log=[json.loads(line) for line in (h/'ui-events.jsonl').read_bytes().splitlines()]
    dispatch=[e['operation'] for e in log if e['event']=='v1_dispatch']
    assert dispatch==['model.preview','model.apply']
    assert sum(e['event']=='owned_dialog_shown' and e.get('title')=='Untrusted Plugin Loading - Security Warning' for e in log)==1
    queue=[e for e in log if e['event']=='smoke_queue']
    assert queue==result['notes']['queue'] and all(q['main_thread'] and q['enabled'] and q['unlimited'] for q in queue)
    assert [q['phase'] for q in queue]==['initial','before_stop','after_stop']
    assert [q['alive'] for q in queue]==[False,True,True]
    assert [q['depth'] for q in queue]=={'redo':[3,4,3],'undo':[3,3,3],'foreign':[3,5,5]}[mode]
    replies=sorted((h/'b11-qa').glob('reply-*.json'),key=lambda f:f.stat().st_mtime_ns)
    steps=[load(f) for f in replies]
    depths=[v['history']['undo_depth'] for v in steps]
    assert depths=={'redo':[3,4,3,4],'undo':[3,4,3],'foreign':[3,4,5]}[mode]
    def scene(i):
        return {k:v for k,v in steps[i]['full'].items() if k!='modified'}
    assert scene(0)!=scene(1)
    end,=[e for e in log if e['event'] in ('verified_undo_sequence','shutdown_hold')]
    undone=end.get('chunks',end.get('undone'))
    assert undone==int(mode=='redo')
    if mode=='foreign':
        assert launch['status']==ui['status']=='HOLD' and launch['reason']==end['reason']=='HISTORY_NOT_OWNED'
        assert scene(1)!=scene(2) and queue[2]['transaction']=='APPLIED'
    else:
        assert launch['status']==ui['status']=='PASS' and ui['initial']==ui['final']
        assert scene(0)==scene(2) and queue[2]['transaction']=='UNDONE'
        if mode=='redo':
            assert scene(1)==scene(3)
    pins={f.name:sha(f) for f in (out/'result.json',h/'launch.json',h/'ui-result.json',h/'ui-events.jsonl',h/'b11-mcp-session.json')}
    return dict(stop=mode,verdict=result['status'],host_status=launch['status'],host_reason=launch['reason'],
                actions=owners,dispatch=dispatch,grant_absent=True,dialog_count=1,trusted_directory_added=False,
                checks=result['checks'],depths=depths,stop_undo_count=undone,
                queue=[{k:e[k] for k in ('phase','depth','alive','transaction','unlimited','enabled','entries')} for e in queue],
                closure={k:launch[k] for k in ('child_gone','peers_preserved','peer_listeners_preserved','pins_preserved')},
                api=ui['maya_api'],native_sources=result['sources'],raw_sha256=pins,snapshot_sha256=[sha(f) for f in replies])


def report():
    if not __debug__:
        raise RuntimeError('Use normal Python, assertions required')
    return dict(source='e0b7c19feaa952659fee1acb02208824b0faad3d',bundle=BUNDLE,
                plugin=sha(HERE.parent/'forge_b11/forge_b11_plugin.py'),model_turns=0,
                cases=[verify(m) for m in ('redo','undo','foreign')])


if __name__=='__main__':
    if report()!=load(HERE/'native-results.json'):
        raise ValueError('Mismatch')
    print('Native receipts matched 3/3')
