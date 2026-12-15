"""Recompute from retained private receipts on the original D stage. No turns, clients or host launch."""
import sys
import json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import r4 as r
from r4 import O, E, require, ROOT, PLAN, HERE, QUAL, folder


def report():
    plan=r.frozen()
    closed=O.load(ROOT/'closed.json')
    require(closed['plan']==O.sha(PLAN) and not closed['continuation'],'CLOSED')
    require(closed['started']==list(E.ARMS[:len(closed['started'])]),'ORDER')
    q=O.load(QUAL)
    require(q['plan']==O.sha(PLAN) and len(q['records'])==3,'QUALIFIED')
    for x,row in zip(q['records'],plan['rows'],strict=True):
        require(r.session_ok(x,row) and x['exit']==x['model_turns']==0,'SESSION')
    require(not r.folder(2).exists() and not (ROOT/'turn-2').exists(),'B1_NOT_STARTED')
    require(closed['status']=='HOLD' and closed['started']==['A','B0'],'STOP')
    sealed={}
    rows=[]
    for i,arm in enumerate(closed['started']):
        h=folder(i)
        evidence=O.load(ROOT/(arm+'-evidence.json'))
        sealed[arm]=evidence['files']
        require(r.manifest(i)==sealed[arm],'HASH')
        attempt=O.load(h.parent/(arm+'-attempt.json'))
        require(attempt['offline'] is False,'NOT_NATIVE')
        m=attempt['metrics']
        launch=O.load(h/'launch.json')
        ui=O.load(h/'ui-result.json')
        states={O.load(f)['action']:O.load(f.with_suffix('.json'))['state'] for f in h.glob('owner-*.claimed')}
        require(states==({'stop':'DONE'} if i==0 else {'grant-inspect':'DONE','stop':'DONE'}),'AUTH')
        require(not (h/'codex-grant.private').exists(),'GRANT')
        witnesses={k:launch[k] for k in ('child_gone','peers_preserved','peer_listeners_preserved','pins_preserved')}
        require(all(witnesses.values()) and launch['status']==ui['status']=='PASS','CLOSURE')
        states_before=[O.load(h/n) for n in E.FILES[2:5]]
        require(states_before[0]==states_before[1]==states_before[2] and ui['initial']==ui['final'],'SCENE')
        require(all(x=='scene.inspect' for x in ui['native_calls']),'READ')
        events=O.load(h/'raw-events.json')
        require(events==[json.loads(line) for line in (h/'trace.jsonl').read_bytes().splitlines()][0:len(events)],'RAW')
        results=[e for e in events if e['event']=='tool_result']
        tools=[]
        idx=0
        schemas={t['name']:t['inputSchema'] for t in r.p.catalog(r.p.C.dynamic_catalog(r.p.card(arm,'S01')))}
        session=O.load(h/'binding.json')['session']
        require(r.session_ok(attempt['session'],plan['rows'][i]) and m['turns_sent']==1 and attempt['exit']==0,'ROUTE')
        for j,t in enumerate(m['tools'],1):
            raw=O.load(h/('input-%02d.json'%j))
            args=raw['args']
            key=O.digest([session,raw['call']])
            intent=O.load(h/'r3-intents'/(key+'.json'))
            receipt=O.load(h/'r3-intents'/(key+'.receipt'))
            value=receipt['value']
            require(key==intent['call']==t['call_sha256'] and t['name']==intent['tool']==raw['tool']
                    and intent['session']==session and intent['fingerprint']==O.digest([t['name'],args])
                    and O.digest(args)==t['arguments_sha256'] and receipt['intent']==O.digest(intent)
                    and O.digest(value)==t['response_sha256'],'BINDING')
            schema=schemas[t['name']]
            require(r.valid(schema,args) is t['dispatched'] is intent['accepted'],'ARGUMENTS')
            if t['dispatched']:
                sent,result=events[idx:idx+2]
                idx+=2
                require(sent['event']=='tool_send' and result['event']=='tool_result' and
                        sent['request_id']==result['request_id'] and sent['tool']==result['tool']==t['name']
                        and result['result']==value and value['state']=='COMPLETED','TRACE')
                if arm=='B0':
                    rid=intent['generated']
                    require(rid==value['request_id']==sent['request_id'],'ID')
                    client,=(h/'client-intents').glob('*/'+rid)
                    doc=O.load(client)
                    require(doc['operation']=='scene.inspect' and doc['client_id']==client.parent.name
                            and doc['request_id']==rid and doc['arguments']==args,'CLIENT')
            else:
                require(j==1 and arm=='B0' and args==dict(section='hierarchy',offset=0,limit=50)
                        and schema['properties']['limit']['maximum']==16 and
                        value['error']=='INVALID_ARGUMENT' and value['dispatched'] is False,'PRE_DISPATCH')
            data={k:t.get(k) for k in ('name','dispatched','ms','arguments_sha256','response_sha256','rejection')}
            data['response_json_bytes']=len(O.canonical(value).encode('utf8'))
            if t['name']=='forge_inspect':
                data['query']={k:args[k] for k in ('section','offset','limit')}
            tools.append(data)
        if i==0:
            r.check_run(plan,i)
        else:
            require(idx==len(events)==20 and len(tools)==r.p.LIMIT and
                    ui['native_calls']==['scene.inspect']*10 and attempt['error']=='TOOL_DENIED' and
                    m['interrupt_requested'] and not m['response_available'] and
                    O.load(h/'raw-answer.json')==dict(text=None,reason='NO_FINAL_TEXT_RECEIVED') and
                    not (h/'answer.json').exists() and not (h/'run.json').exists(),'NO_ANSWER')
            require(len({e['request_id'] for e in results})==10,'UUID')
            hierarchy=[e['result']['result'] for e in results[:2]]
            require([v['next_offset'] for v in hierarchy]==[10,None] and
                    len({item['path'] for v in hierarchy for item in v['rows']})==14 and
                    all('isReferenced' not in item for v in hierarchy for item in v['rows']),'HIERARCHY')
        require(len(results)==sum(bool(t['dispatched']) for t in tools),'TOOL_COUNT')
        run=O.load(h/'run.json') if (h/'run.json').exists() else {}
        row=dict(arm=arm,status=attempt['status'],error=attempt.get('error'),model_turns=m['turns_sent'],
            response_available=m['response_available'],interrupt_requested=m.get('interrupt_requested',False),
            usage_updates=m['usage_updates'],model_ms=m['elapsed_ms'],wall_ms=evidence['elapsed_ms'],tokens=m['tokens'],tools=tools,
            response_json_bytes=sum(len(O.canonical(e['result']).encode('utf8')) for e in results),
            native_calls=ui['native_calls'],owner=states,grant_absent=True,closure=witnesses,snapshots_equal=True,
            answer=run.get('answer'),oracle=run.get('oracle'),n_files=len(sealed[arm]),
            manifest_sha256=O.digest(sealed[arm]),attempt_sha256=O.sha(h.parent/(arm+'-attempt.json')),
            key_hashes={n:O.sha(h/n) for n in ('raw-answer.json','answer.json','raw-events.json','trace.jsonl','run.json')
                        if (h/n).is_file()})
        rows.append(row)
    return dict(source='07fbc52825da34f7adb9cb0a80594c2a7cddebf9',closed=closed,rows=rows,
        raw_manifest_sha256=O.digest(sealed),zero_turn_qualification=O.sha(QUAL),
        offline_proof=O.load(ROOT/'offline-pass.json'),catalogs=[x['catalog_sha256'] for x in q['records']])


if __name__=='__main__':
    require(report()==O.load(HERE/'results-r4.json'),'REVIEW')
    print('Native R4 receipts matched')
