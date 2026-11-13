"""Collect bounded, non-secret diagnostics and outcomes from the designated local test sessions."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from contextlib import closing

from forge_owner import check_runtime, ROOT
from forge_owner_acceptance import load
from forge_t3 import component_pins
from forge_v1_verify import receipts
from maya_toolkit.code_mode.p031.reconciliation import digest


def stamp(path):
    return datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat()


def collect(suite,historical):
    def output(name,value):
        (suite/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    output('runtime-components.json',dict(model_clients=component_pins(),v1_runtime=check_runtime(ROOT)))
    history={}
    for n in ('GO.json','pre-gui.json','p04-port.json','runtime.json','launch.json','maya.log','ui-events.jsonl',
              'owner-recovery-final.json'):
        path=historical/n
        if path.is_file():
            history[n]=dict(utc=stamp(path),bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    history['host']=load(historical/'launch.json')
    history['offline_recovery']=load(historical/'owner-recovery-final.json')
    events=[json.loads(line) for line in (historical/'ui-events.jsonl').read_bytes().splitlines()]
    history['ui_event_counts']=dict(Counter(e['event'] for e in events))
    history['dispatcher_threads']=sorted({e['thread_id'] for e in events if e['main_thread']})
    history['saved_journal_present']=(historical/'request-audit.jsonl').is_file()
    history['observed_camera_deltas']=sorted({'.'.join(map(str,p['path'])) for e in events
                                   if e['event']=='oracle_difference' for p in e['paths']})
    history['model_responses_utc']=[stamp(p) for p in sorted(historical.glob('t3-runs/*/model-*.json'))]
    output('historical-session.json',history)
    attempts={}
    for log in sorted(suite.glob('?-*-client.log')):
        name=log.name.removesuffix('-client.log')
        folder=suite/name
        rec=attempts[name]={}
        if (folder/'launch.json').is_file():
            launch=load(folder/'launch.json')
            rec.update(host=launch['status'],reason=launch['reason'],exit=launch['returncode'],
                       peer_processes_preserved=launch['peers_preserved'],peer_listeners_preserved=launch['peer_listeners_preserved'])
        if (folder/'preservation-after.json').is_file():
            rec['undo_matches']=digest(load(folder/'preservation-before.json'))==digest(load(folder/'preservation-after.json'))
        if (folder/'request-audit.jsonl').is_file():
            ledger=receipts(folder/'request-audit.jsonl')
            rec['native_states']=dict(Counter(r['state'] for r in ledger.values()))
            rec['native_writes']=sum(r['request']['operation']=='model.apply' and r['state']=='COMPLETED' for r in ledger.values())
        for run in folder.glob('t3-runs/*'):
            wins=[load(p) for p in sorted(run.glob('model-*.json'))]
            rec.update(captured_model_requests=len(wins),model_calls=[c['name'] for w in wins for c in w['calls']],
                       prompt_tokens_observed=sum(w['usage']['prompt_tokens'] for w in wins if w['usage']),
                       completion_tokens_observed=sum(w['usage']['completion_tokens'] for w in wins if w['usage']),
                       measured_model_ms=sum(w['elapsed_ms'] for w in wins),
                       peak_prompt_tokens_observed=max((w['usage']['prompt_tokens'] for w in wins if w['usage']),default=None),
                       upstream_failures=[load(p) for p in sorted(run.glob('upstream-failure-*.json'))])
            if (run/'provider-errors.jsonl').is_file():
                rec['provider_errors']=[json.loads(line)['reason'][:240] for line in (run/'provider-errors.jsonl').read_bytes().splitlines()]
            if (run/'wall.json').is_file():
                rec['wall_ms']=load(run/'wall.json')['ms']
            if (run/'t3-shutdown.json').is_file():
                rec['t3_shutdown']=load(run/'t3-shutdown.json')
            if (run/'t3-interrupt-qa.json').is_file():
                rec['injected_disconnect']=load(run/'t3-interrupt-qa.json')
            db=run/'t3-private/data/opencode/opencode.db'
            if db.is_file():
                with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as conn:
                    parts=[tool for (raw,) in conn.execute("SELECT data FROM session_message WHERE type='assistant'")
                           for tool in json.loads(raw).get('content',[]) if tool.get('type')=='tool']
                rec['model_error_calls']=[dict(call=p['name'],args=p['state']['input'],error=p['state'].get('error'))
                                          for p in parts if p['state']['status']=='error']
            rec['model_verified']=(run/'t3-verified.json').is_file()
        rec['native_verified']=(folder/'stability-native.json').is_file()
        # The launcher console is private. Export only a bounded terminal error code.
        text=log.read_text(encoding='utf-8-sig',errors='replace')
        exc=[s.split(': ',1)[1] for s in text.splitlines() if s.startswith(('RuntimeError: ','ValueError: '))]
        if exc:
            rec['terminal_error']=exc[-1][:180]
        elif 'subprocess.TimeoutExpired:' in text:
            rec['terminal_error']='T3_CLI_DEADLINE'
        if (folder/'launch.json').is_file():
            rec['host_window_seconds']=round((folder/'launch.json').stat().st_mtime-(folder/'GO.json').stat().st_mtime,3)
    output('attempts.json',attempts)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('suite',type=Path)
    p.add_argument('historical',type=Path)
    args=p.parse_args()
    collect(args.suite.resolve(),args.historical.resolve())
