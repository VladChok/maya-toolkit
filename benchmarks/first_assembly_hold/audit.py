"""Read the local, closed run and the three original smoke archives. No new session."""
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent / 'first_assembly')]
from guard import require, saved_state
import review_first
from run import HOME, OUT, LEASE, PLAN, QUAL, frozen, smoke

PIN = 'c0120d3ff0606734246fcc458c3a08f7ce646819fde0058013c15032ce714c59'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(p):
    return json.loads(p.read_bytes())


def trace(folder):
    host = folder / 'maya'
    log = host / 'ui-events.jsonl'
    prefs = host / 'profile/2026/prefs/userPrefs.mel'
    result = load(folder / 'result.json')
    records = [json.loads(s) for s in log.read_bytes().splitlines()]
    start, = [e['monotonic'] for e in records if e['event'] == 'original_timer_registered']
    samples = [e for e in records if e['event'] == 'settle_sample']
    ready = [e for e in samples if e['ik_ready'] is True]
    def ms(e):
        return round((e['monotonic'] - start) * 1000)
    require(result['plugin_dialog_shown'] and result['trusted_plugin_path'] is False, 'SCRIPT_TRUST_FLAG')
    require(sum(e['event'] == 'owned_dialog_shown' and
                e['title'] == 'Untrusted Plugin Loading - Security Warning' for e in records) == 1, 'DIALOG')
    plugin_dir = (HERE.parent / 'forge_b11').as_posix().encode()
    target = b'-sva "SafeModeAllowedlistPaths" "' + plugin_dir + b'"'
    return dict(samples=len(samples), ik_ready_samples=len(ready),
                first_ik_ms=ms(ready[0]) if ready else None, last_sample_ms=ms(samples[-1]),
                changes_ms=[ms(e) for e in records if e['event'] == 'oracle_difference' and e['phase']=='ORIGINAL_IDLE'],
                hold_ms=[ms(e) for e in records if e['event']=='qa_hold'],
                dispatch=[e['operation'] for e in records if e['event']=='v1_dispatch'],
                grants=sum(e['event']=='v1_grant_issued' for e in records),
                script_trust_flag=result['trusted_plugin_path'], saved_allowlist=saved_state(host/'profile'),
                plugin_dir_saved=any(s.strip().lower()==target.lower() for s in prefs.read_bytes().splitlines()),
                prefs_sha256=sha(prefs), log_sha256=sha(log), result_sha256=sha(folder/'result.json'))


def audit():
    require(sha(PLAN)==PIN and frozen()['scope']=='ONE_DISPOSABLE_ASSEMBLY', 'PLAN')
    data = review_first.review()
    require(data['review']=='HOLD' and data['plan']==PIN, 'CLOSURE')
    host = OUT/'maya'
    launch, ui, runtime = [load(host/n) for n in ('launch.json','ui-result.json','runtime.json')]
    require(launch['status']==ui['status']=='HOLD' and launch['reason']==ui['error']=='AUTONOMOUS_DISPATCH_NOT_CONFIRMED'
            and ui['phase']=='ORIGINAL_IDLE' and ui['manual_callback_calls']==ui['recovery_dispatches']==0, 'PHASE')
    require(runtime['profile_owned'] and not runtime['production_bridge_imported'] and not runtime['ports']
            and Path(ui['profile']).resolve()==(host/'profile').resolve(), 'ISOLATION')
    closure = {k:launch[k] for k in ('child_gone','peers_preserved','peer_listeners_preserved','pins_preserved')}
    require(all(v is True for v in closure.values()), 'CLOSURE_FLAGS')
    require(not any(host.glob('owner-*')) and not any(host.glob('wire-*')) and not any(host.glob('*.private'))
            and not (host/smoke.MARKER).exists() and not (host/'request-audit.jsonl').exists(), 'SESSION')
    require(not any(OUT.glob('model-*')) and not any(OUT.glob('intent-*'))
            and not (OUT/'session.json').exists() and not (OUT/'start.json').exists(), 'MODEL')
    current = trace(OUT)
    require(not current['dispatch'] and not current['grants'] and not current['ik_ready_samples']
            and current['samples'] and current['hold_ms'] and current['plugin_dir_saved'], 'UNEXPECTED_EVIDENCE')
    prior = {}
    archived = load(HERE.parent/'forge_b11_mcp/native-results.json')
    for case in archived['cases']:
        name = case['stop']
        record = trace(ROOT / ('mcp-pi-'+name+'-01'))
        require(record['log_sha256']==case['raw_sha256']['ui-events.jsonl']
                and record['result_sha256']==case['raw_sha256']['result.json'], 'SMOKE_SOURCE')
        record['published_trusted_directory_added'] = case['trusted_directory_added']
        prior[name] = record
    require(set(prior)=={'redo','undo','foreign'}, 'COVERAGE')
    return dict(data, phase=ui['phase'], reason=ui['error'], closure=closure, grant_issued=False,
                turn_started=False, tokens=None, geometry='NOT_RUN', undo_redo='NOT_RUN',
                evidence_sha256={p.name:sha(p) for p in (LEASE,QUAL,HOME/'closed.json',host/'runtime.json')},
                current=current, prior_smoke=prior)


if __name__ == '__main__':
    print(json.dumps(audit(), indent=2))
