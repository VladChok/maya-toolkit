"""Read the closed native run on D. Do not start Codex, Maya or another grant."""
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from run import HOME, LEASE, OUT, PLAN, QUAL, O, require, frozen, catalog, TOOLS, scenario
from bridge import canonical, plan_digest
import hashlib


def review():
    plan=frozen()
    end=O.load(HOME/'closed.json')
    require(end['plan']==O.sha(PLAN) and end['continuation'] is False,'CLOSED_PLAN')
    require(O.load(LEASE)==dict(plan=O.sha(PLAN),qualification=O.sha(QUAL)),'LEASE')
    for name,sha in end['files'].items():
        path=(OUT/name).resolve()
        require(path.is_relative_to(OUT) and O.sha(path)==sha,'EVIDENCE')
    summary=dict(status=end['status'],plan=end['plan'],elapsed_ms=end['elapsed_ms'])
    if end['status']!='PASS':
        return dict(summary,review='HOLD',next='preserve original, no retry')
    import geometry
    host=OUT/'maya'
    prior=O.load(OUT/'result.json')
    require(prior['status']=='PASS' and all(prior['checks'].values()) and prior['plugin_dialog_shown']
            and not prior['trusted_plugin_path'],'SMOKE')
    require(prior['model_runs']==1,'TURNS')
    ui=O.load(host/'ui-result.json')
    launch=O.load(host/'launch.json')
    require(ui['initial']==ui['final'] and ui['status']==launch['status']=='PASS' and
            all(launch[k] for k in ('child_gone','peers_preserved','peer_listeners_preserved','pins_preserved'))
            and not (host/'codex-grant.private').exists(),'PRESERVATION')
    require(ui['native_calls']==['model.preview','model.apply'],'NATIVE_CALLS')
    session=O.load(OUT/'session.json')
    require(session['model']==plan['model'] and session['chatgpt'] and session['ordinary_usage']
            and not session['extra_credits'] and session['exit']==0 and session['history']==0
            and session['catalog_sha256']==O.digest(catalog()),'SESSION')
    metrics=O.load(OUT/'model-metrics.json')
    require(metrics['turns_sent']==1 and metrics['elapsed_ms']<=240000 and
            [t['name'] for t in metrics['tools']]==list(TOOLS),'METHOD')
    issued=[json.loads(line) for line in (OUT/'model-requests.jsonl').read_bytes().splitlines()]
    require(len(issued)==2 and issued[0]['call_sha256']!=issued[1]['call_sha256'],'COUNT')
    ids=[]
    for i,t in enumerate(metrics['tools']):
        e=O.load(OUT/f'intent-{i}.json')
        req=e['request']
        rid=req['request_id']
        require(e['args']==issued[i]['args'] and issued[i]['tool']==TOOLS[i] and
                t['arguments_sha256']==O.digest(e['args']) and rid==t['request_id'] and rid not in ids,'INPUT')
        ids.append(rid)
        require(O.load(host/'client-intents'/req['client_id']/rid)==req,'CLIENT')
        wire=O.load(host/('wire-'+rid+'.json'))
        require(wire['intent_sha256']==hashlib.sha256(canonical(req)).hexdigest()
                and wire['bytes']==t['received_bytes']==e['bytes']<=1024,'WIRE')
        value=O.load(OUT/f'receipt-{i}.json')
        if i==1 and value['state']=='UNKNOWN':
            require(value['next']=='STATUS_SAME_REQUEST_ID' and value['request_id']==rid,'UNKNOWN')
            value=O.load(OUT/'status.json')
        require(value['state']=='COMPLETED' and value['request_id']==rid and
                value['result']['plan_sha256']==plan_digest(scenario.PLAN) and
                O.digest(value)==t['response_sha256'],'RECEIPT')
        if i==0:
            require(req['arguments']==e['args']['edit']==value['result']['edit'] and value['result']['dry_run'],'EDIT')
        else:
            require(req['arguments']==e['args']==dict(preview=ids[0]) and value['preservation']=='SCOPED_DELTA'
                    and value['scene_current'] and value['result']['verified'],'APPLY')
    answer=O.load(OUT/'answer.json')
    require(json.loads(O.load(OUT/'final-text.json')['text'])==answer==dict(status='COMPLETED',
            names=[item['name'] for item in scenario.PLAN['items']]),'ANSWER')
    geometry.check_receipt(O.load(OUT/'start.json'),O.load(OUT/'done.json'),value['result'])
    checked=geometry.verify(*(O.load(OUT/(n+'.json')) for n in ('start','done','undone','redone')))
    require(O.canonical(checked)==O.canonical(prior['notes']['geometry']),'GEOMETRY')
    return dict(summary,review='PASS',model_turns=1,model_tools=list(TOOLS),tokens=metrics['tokens'],
                model_ms=metrics['elapsed_ms'],native_calls=ui['native_calls'],geometry=checked,
                controller_reads=[e['tool'] for e in O.load(OUT/'controller.json')['mcp']],
                envelope_bytes=[e['received_bytes'] for e in metrics['tools']])


if __name__=='__main__':
    print(json.dumps(review(),indent=2))
