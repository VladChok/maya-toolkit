import json,sys,hashlib
from pathlib import Path
root=Path.cwd()
work=root.parent
sys.path[:0]=[str(root/'benchmarks/astra_pilot')]
import pilot as p
from fixture import SOURCE
H='142a314805686a7a900e4d02093a9c772b599fd4b894983167d48209397020bf'
assert p.O.sha(p.PLAN)==H and p.O.load(p.LEASE)==dict(plan=H,scope="disposable-nine")
plan=p.frozen()
def lines(path):return [json.loads(x) for x in path.read_bytes().splitlines()]
def read(path):return p.O.load(path) if path.is_file() else {}
w=lines(work/'process-exits.jsonl')
end=w[-1] if w[-1]['event']=='block_exit' else None
started=[x for x in w if x['event']=='start']
finished={x['pid']:x for x in w if x['event']=='finish'}
runs=[x for x in started if x['role']=='python' and any(c['role']=='codex.exe' and c['parent']==x['pid'] for c in started)]
rows=[]
for i,src in enumerate(plan['rows']):
 host=p.folder(i)
 arm=src['arm']
 attempt=read(host.parent/(arm+'-attempt.json'))
 if not attempt:continue
 row=read(host/'run.json')
 launch=read(host/'launch.json')
 ui=read(host/'ui-result.json')
 actions={p.O.load(f)['action']:read(f.with_suffix('.json')).get('state') for f in host.glob('owner-*.claimed')}
 trace=lines(host/'trace.jsonl') if (host/'trace.jsonl').exists() else []
 proc=runs[i]
 target=finished.get(proc['pid'])
 clients=[finished.get(c['pid'],{}).get('exit_code') for c in started if c['role']=='codex.exe' and c['parent']==proc['pid']]
 wall=round((target['exit_filetime']-proc['created_filetime'])/10000) if target else None
 met=attempt['metrics']
 tools=[e['name'] for e in met.get('tools',[])]
 me=met.get('tokens')
 if me:assert me['total']==me['input']+me['output']
 session=attempt['session']
 package=read(host/'installer.json').get('reactivated',{}).get('active',{}).get('manifest')
 receipts=actions.get('stop')=='DONE' and not (host/'codex-grant.private').exists()
 checks=all(launch.get(k) is True for k in ('child_gone','peers_preserved','peer_listeners_preserved','pins_preserved'))
 safe=checks and receipts and attempt['exit']==0 and all(x==0 for x in clients)
 if row:
  assert all(row[k]==v for k,v in src.items()) and row['metrics']==met
  assert session['chatgpt'] and session['model']==src['model'] and session['catalog_sha256']==src['dynamic_sha256']
  assert session['effort']=='high' and package==SOURCE['arms'][arm]['manifest']
  obs=[p.O.load(host/n) for n in p.E.FILES[2:5]]
  assert p.O.digest(p.O.closure(host))==plan['fixture'] and p.O.start_digest(obs[0],host)==plan['start']
  verdict=p.E.assess(src['case'],arm,row['answer'],row['ack'],trace,obs,ui['native_calls'])
  assert all(row[k]==v for k,v in verdict.items())
  assert safe and row['outcome']==attempt['status'] and len(tools)<=11
  assert tools==[e['tool'] for e in trace if e['event']=='tool_send']
 rows.append(dict(ordinal=i,case=src['case'],arm=arm,outcome=attempt['status'],error=attempt.get('error'),turns=met.get('turns_sent',0),turn_ms=met.get('elapsed_ms'),run_wall_ms=wall,tools=tools,tokens=me,native_calls=ui.get('native_calls') if arm!='A' else None,oracle=row.get('oracle'),manifest=package,actions=actions,client_exits=clients,run_exit=target.get('exit_code') if target else None,host_status=launch.get('status'),host_reason=launch.get('reason'),scene_restored=bool(ui.get('initial') and ui['initial']==ui.get('final')),closed=safe))

assert end and end['exit_code']==1 and not end['unclosed'] and end['peers_preserved']
assert len(rows)==2 and all(r['closed'] and r['scene_restored'] and r['turns']==1 for r in rows)
assert rows[0]['outcome']=='COMPLETED' and rows[1]['outcome']=='HOLD'
assert not any(p.folder(i).exists() for i in range(2,9))
assert not (work/'block-01-result.json').exists()
assert len(runs)==2 and all(x['pid'] in finished for x in started)
assert sorted(len(r['client_exits']) for r in rows)==[1,2]
assert 'str(UUID(rid))==rid' in (work/'block.log').read_text()
assert all(hashlib.sha256((work/'results/codex-chatgpt'/name).read_bytes()).hexdigest()==h for name,h in read(work/'hashes-through-0.json').items())
for i,r in enumerate(rows):
 path=p.folder(i)
 assert not (path/'codex-grant.private').exists()
 assert r['manifest']==SOURCE['arms'][r['arm']]['manifest']
 assert read(path/'ready.json')==read(path/'final.json')==read(path/'after-undo.json')
 assert p.O.digest(p.O.closure(path))==plan['fixture'] and p.O.start_digest(read(path/'ready.json'),path)==plan['start']
 r['controller_dispatches']=len([e for e in lines(path/'trace.jsonl') if e['event']=='tool_send'])
 r['session_sha256']=p.O.sha(path.parent/(r['arm']+'-attempt.json'))
 r['trace_sha256']=p.O.sha(path/'trace.jsonl')
 r['unchanged_read_snapshots']=True
 r['launch_sha256']=p.O.sha(path/'launch.json')
 r['owner_access_absent']=True
assert rows[1]['controller_dispatches']==0 and not rows[1]['native_calls']
m=read(p.folder(1).parent/'B0-attempt.json')['metrics']
assert m['interrupt_requested'] and not m['usage_updates'] and m['tokens'] is None
from unittest.mock import patch
import fixture as F

catalog=p.C.dynamic_catalog(p.card("B0","S01"))
assert p.O.digest(catalog)==plan['rows'][1]['dynamic_sha256']
tool=next(t for t in catalog if t['name']=='forge_inspect')
assert tool['inputSchema']['properties']['request_id']['format']=='uuid'
with patch.object(F,'setup'):
 s=F.Fixture(1,{})
calls=[]
def send(name,args):
 calls.append(name)
 return dict(state='COMPLETED',request_id=args['request_id'])
s.send=send
def attempt_id(v):
 try:
  return s.dispatch('forge_inspect',dict(section='hierarchy',offset=0,limit=16,request_id=v))['state']
 except ValueError as err:
  return str(err)
v='50db79b3-bfb9-4dad-b031-8bd767b70531'
tests=[attempt_id(x) for x in ('not-a-uuid','AABBCCDD-0123-4234-8901-AABBCCDDEEFF',v,v)]
assert tests==[rows[1]['error'],'REQUEST_ID','COMPLETED','DUPLICATE_ID'] and calls==['forge_inspect']
report=dict(status='HOLD',reason='S01/B0 malformed request_id before dispatch',plan_sha256=H,source_commit='18cf01b465a71122f555dfeb5543780cceef4e98',route='codex-chatgpt',version='0.177.1',model=plan['settings']['model'],effort=plan['settings']['effort'],zero_turn_qualified=9,turns_sent=2,completed=1,unstarted=len(plan['rows'])-len(rows),attempts=rows,skipped=[r['run_id'] for r in plan['rows'][2:]],wall_ms=round((end['exit_filetime']-end['created_filetime'])/10000),block_exit=end['exit_code'],remaining_observed_processes=end['unclosed'],peers_preserved=end['peers_preserved'],clock='process-exits.jsonl: parent process with Codex child, kernel FILETIME',id_schema=tool,invalid_call_arguments_sha256=m['tools'][0]['arguments_sha256'],interrupt_requested=True,interrupt_acknowledged=None,offline_examples=dict(malformed=tests[0],uppercase=tests[1],canonical=tests[2],duplicate=tests[3],mock_dispatches=len(calls)),redo_risk='B1 unresolved, not reached',hashes={n:p.O.sha(work/n) for n in ['approved-block-01-r2.lease','block-witness.jsonl','process-exits.jsonl','block.log','preflight-r2.json','qualification-'+H[:12]+'.json','packages-checked.json','hashes-through-0.json']})
location=work/'r2-summary.json'
assert read(location)==report
print("Verified R2 stop: 2 attempted, 1 completed, 7 skipped. No model or native invocation.")
