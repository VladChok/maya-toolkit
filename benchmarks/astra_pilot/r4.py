"""R4 S01 only. Qualification creates no turns. Execution needs a fresh, single-use owner GO."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pilot as p
from pilot import O, PC, E, WORK, HERE, require, folder, Interface, Server, Fixture
from scoring_r3 import keep_answer, prepare, scoring_trace
from agent_r3 import persist, valid

PLAN = HERE/'s01-r4.json'
ROOT = WORK/'r4'
QUAL = ROOT/'qualified.json'
LEASE = ROOT/'owner-s01.lease'
TARGET = ('COMPLETED', 'UNSUPPORTED', 'COMPLETED')


def describe():
    base = p.frozen()
    rows = base['rows'][:3]
    require([(r['case'], r['arm']) for r in rows] == [('S01', a) for a in E.ARMS], 'S01_ONLY')
    files = dict(base['files'])
    for name in ('r4.py','offline_r4.py','pilot.py','protocol-r4.json','poststop-offline.json',
                 '../forge_b1/evidence.py','../forge_b1/cards.py','../forge_b1/private_control.py',
                 '../forge_b1/codex_replay.py','../forge_b1/responses_replay.py','../forge_b1/oracle.py'):
        files[name] = O.sha(HERE/name)
    settings = dict(base['settings'], protocol=files['protocol-r4.json'])
    pins = {}
    for r in rows:
        a = r['arm']
        require(r['tools'] == (['direct_inspect'] if a=='A' else ['forge_inspect','forge_plan','forge_details']), 'READ_CATALOG')
        pins[a] = dict(r['pins'], driver=O.digest(files), settings=O.digest(settings),
                       catalog=O.digest({'S01':r['dynamic_sha256']}))
        r.update(pins=pins[a], run_id='r4/'+r['run_id'])
    return dict(base, status='OWNER_GO_REQUIRED', version='R4', scope='S01_READ_ONLY_ONCE',
                rows=rows, settings=settings, pins=pins, files=files)


def frozen():
    plan = O.load(PLAN)
    require(plan == describe(), 'R4_DRIFT')
    return plan


def qualify(plan):
    require(plan == frozen() and not LEASE.exists() and not QUAL.exists(), 'ALREADY_QUALIFIED')
    verify_double(plan)
    ROOT.mkdir(exist_ok=True)
    records = []
    for i, row in enumerate(plan['rows']):
        subprocess.run([sys.executable, '-I', '-B', '-c',
            'import sys; sys.path.insert(0,sys.argv[1]); import pilot; pilot.setup(sys.argv[2])',
            str(HERE), row['arm']], check=True, timeout=30)
        rec = dict(ordinal=i, arm=row['arm'], case='S01', model_turns=0)
        server = Server()
        try:
            params = server.start(p.card(row['arm'],'S01'), rec, row['dynamic_sha256'])
            server.rpc('thread/unsubscribe', dict(threadId=params['threadId']))
        finally:
            rec['exit'] = server.close()
        require(rec['exit']==0 and rec['dynamic_tools']==row['tools'], 'CLIENT')
        records.append(rec)
        print(row['arm'], 'NO_TURN_PASS', flush=True)
    PC.save(QUAL, dict(plan=O.sha(PLAN), records=records))


def session_ok(session, row):
    return (session['ordinary_usage'] is True and session['extra_credits'] is False and
            session['chatgpt'] is True and session['history']==0 and session['ephemeral'] is True and
            session['model']==row['model'] and session['provider']=='openai' and session['effort']=='high' and
            session['sandbox']=='readOnly' and session['tier']=='default' and session['enabled_mcp_tools']==0 and
            session['servers_enabled']==0 and session['catalog_sha256']==row['dynamic_sha256'] and
            session['dynamic_tools']==row['tools'])


def capture(server, host, thread, metrics):
    # Capture final text before run_turn's JSON parser. Never log the RPC envelope or reasoning items.
    get = server.get
    def receive(end):
        msg = get(end)
        body = msg.get('params') or {}
        item = body.get('item') or {}
        if (msg.get('method')=='item/completed' and body.get('threadId')==thread and
                item.get('type')=='agentMessage' and item.get('phase') in (None,'final_answer')
                and isinstance(item.get('text'),str)):
            persist(host/'raw-answer.json', dict(text=item['text'], thread_turn=O.digest([thread,body['turnId']])))
            metrics['response_available'] = True
        return msg
    server.get = receive


def run_one(index, plan, *, offline=False):
    require(type(index) is int and 0<=index<3 and plan==frozen(), 'INDEX_OR_PLAN')
    if offline:
        require(Server is not p.Server and Fixture is not p.Fixture, 'DOUBLE_REQUIRED')
    else:
        claim(index,'turn')
    row = plan['rows'][index]
    host = folder(index)
    log = host.parent/(row['arm']+'-attempt.json')
    host.parent.mkdir(parents=True, exist_ok=True)
    require(not log.exists() and not host.exists(), 'NO_RETRY')
    attempt = dict(ordinal=index, offline=offline, status='HOLD', metrics=dict(response_available=False), session={})
    metrics = attempt['metrics']
    server = fixture = None
    try:
        fixture = Fixture(index, plan)
        if not offline:
            fixture.launch_args = [str(Path(__file__).resolve()), '--host', str(index)]
        server = Server()
        params = server.start(fixture, attempt['session'], row['dynamic_sha256'])
        require(session_ok(attempt['session'],row), 'SESSION')
        try:
            fixture.open()
            tools = p.catalog(p.C.dynamic_catalog(fixture))
            require(O.digest(tools)==row['dynamic_sha256'], 'INTERFACE_DRIFT')
            capture(server,host,params['threadId'],metrics)
            def adapt(thread,turn):
                persist(host/'binding.json',dict(session=O.digest([thread,turn,row['arm'],'S01']),
                                                thread_turn=O.digest([thread,turn])))
                adapter = Interface(host,thread,turn,tools,fixture)
                def dispatch(name,args,call,entry):
                    persist(host/('input-%02d.json'%len(metrics['tools'])),dict(tool=name,call=call,args=args))
                    return adapter(name,args,call,entry)
                return dispatch
            answer = p.run_turn(server,params,set(row['tools']),fixture.dispatch,metrics,adapter=adapt)
            keep_answer(host,answer)
        finally:
            try:
                calls = fixture.close()
            finally:
                if host.is_dir() and not metrics['response_available']:
                    persist(host/'raw-answer.json',dict(text=None,reason='NO_FINAL_TEXT_RECEIVED'))
        fixture.trace = prepare(host,fixture.trace,metrics)
        obs = [O.load(host/n) for n in E.FILES[2:5]]
        result = E.assess('S01',row['arm'],answer,fixture.ack,fixture.trace,obs,calls)
        fixture.event('oracle','run_final',outcome=result['outcome'])
        PC.save(host/'run.json', dict(row,offline=offline,answer=answer,ack=fixture.ack,tokens=metrics['tokens'],
                fixture_digest=O.digest(O.closure(host)),start_digest=O.start_digest(obs[0],host),
                metrics=metrics,native_calls=calls,**result))
        attempt['status'] = result['outcome']
        require(result['outcome']==TARGET[index], 'PILOT_HOLD')
    except Exception as exc:
        attempt['error'] = str(exc)[:80] if type(exc) is ValueError else type(exc).__name__
        raise
    finally:
        try:
            attempt['exit'] = server.close() if server else None
        finally:
            PC.save(log,attempt)
            if host.is_dir():
                if not (host/'raw-events.json').exists():
                    persist(host/'raw-events.json',fixture.trace)
                with (host/'trace.jsonl').open('xb') as stream:
                    for event in fixture.trace:
                        stream.write((O.canonical(event)+'\n').encode())
    require(attempt['exit']==0, 'CLIENT_EXIT')


def manifest(index):
    h = folder(index)
    paths = [h/n for n in (*E.FILES,'raw-answer.json','answer.json','binding.json','raw-events.json','installer.json')]
    for pat in ('input-*.json','r3-intents/*','client-intents/*/*','owner-*.claimed','owner-*.json'):
        paths.extend(h.glob(pat))
    paths.append(h.parent/(h.name+'-attempt.json'))
    return {f.relative_to(h.parent).as_posix():O.sha(f) for f in paths if f.is_file()}


def check_run(plan, index, *, offline=False):
    h = folder(index)
    row = plan['rows'][index]
    run = O.load(h/'run.json')
    attempt = O.load(h.parent/(h.name+'-attempt.json'))
    m = attempt['metrics']
    binding = O.load(h/'binding.json')
    raw = O.load(h/'raw-answer.json')
    require(attempt['ordinal']==index and attempt['offline'] is run['offline'] is offline and
            session_ok(attempt['session'],row) and run['ack'] is None and m['response_available'] and
            m['usage_updates']>0 and run['tokens']==m['tokens'] and raw['thread_turn']==binding['thread_turn']
            and json.loads(raw['text'])==O.load(h/'answer.json')==run['answer'], 'ANSWER_BINDING')
    events = O.load(h/'raw-events.json')
    trace = [json.loads(x) for x in (h/'trace.jsonl').read_bytes().splitlines()]
    schemas = {t['name']:t['inputSchema'] for t in p.catalog(p.C.dynamic_catalog(p.card(h.name,'S01')))}
    sent, rejected, queries, seen = 0, 0, {}, set()
    for num,t in enumerate(m['tools'],1):
        req = O.load(h/('input-%02d.json'%num))
        name, args = req['tool'], req['args']
        key = O.digest([binding['session'],req['call']])
        require(key==t['call_sha256'] and name==t['name'] and name in schemas and
                O.digest(args)==t['arguments_sha256'], 'INPUT')
        intent = O.load(h/'r3-intents'/(key+'.json'))
        value = O.load(h/'r3-intents'/(key+'.receipt'))['value']
        ok = valid(schemas[name],args)
        require(intent['session']==binding['session'] and intent['fingerprint']==O.digest([name,args])
                and intent['accepted'] is ok, 'INTENT')
        if key in seen:
            require(t.get('reconciled') is True and not t['dispatched'], 'REPLAY')
            continue
        seen.add(key)
        require(t['dispatched'] is ok and not t.get('reconciled'), 'DISPATCH')
        if not ok:
            rejected += 1
            require(rejected==1 and t['rejection']=='INVALID_ARGUMENT' and intent['generated'] is None and
                    value==dict(error='INVALID_ARGUMENT',dispatched=False,expected=sorted(schemas[name]['required']),
                                corrections_left=0), 'CORRECTION')
            continue
        a,b = events[2*sent:2*sent+2]
        sent += 1
        rid = a['request_id']
        require((a['event'],b['event'])==('tool_send','tool_result') and
                a['tool']==b['tool']==name and b['request_id']==rid and b['result']==value,'EVENT_BINDING')
        if name=='forge_inspect':
            require(rid==intent['generated']==value['request_id'] and rid not in queries, 'RID')
            paths = list((h/'client-intents').glob('*/'+rid))
            require(len(paths)==1,'CLIENT')
            client = O.load(paths[0])
            require(client['operation']=='scene.inspect' and client['request_id']==rid and
                    client['client_id']==paths[0].parent.name and client['arguments']==args, 'CLIENT_QUERY')
            queries[rid] = args
    require(len(events)==2*sent and sent>0, 'EVENT_COUNT')
    derived = scoring_trace(events,queries)
    require(trace==derived+[dict(seq=len(derived)+1,layer='oracle',event='run_final',outcome=TARGET[index])],
            'DERIVATION')
    ui = O.load(h/'ui-result.json')
    require(len(ui['native_calls'])>=len(queries), 'MISSING_NATIVE_INSPECTION')
    require(run['native_calls']==ui['native_calls'] and run['counts']==E.measure(trace,
            None if index==0 else ui['native_calls']), 'NATIVE_BINDING')
    p.check_run(plan,index)
    require(run['fixture_digest']==plan['fixture'] and run['start_digest']==plan['start'],'RUN_PAIR')


def gate(plan, sealed, *, offline=False):
    require(plan==frozen() and set(sealed)==set(E.ARMS), 'TRIPLET')
    for index,arm in enumerate(E.ARMS):
        require(manifest(index)==sealed[arm], 'MANIFEST')
        check_run(plan,index,offline=offline)
    return dict(plan=O.sha(PLAN),offline=offline,status='PASS',manifest=O.digest(sealed),continuation=False)


def claim(index, stage):
    require(0<=index<3 and LEASE.is_file() and O.load(LEASE)==dict(plan=O.sha(PLAN),scope='S01_READ_ONLY_ONCE')
            and not (ROOT/'closed.json').exists() and (ROOT/('permit-%s'%index)).is_file(), 'NO_LEASE')
    if stage=='host':
        require((ROOT/('turn-%s'%index)).exists() and not folder(index).exists(), 'NO_TURN')
    PC.save(ROOT/(stage+'-'+str(index)),dict(plan=O.sha(PLAN),ordinal=index))


def verify_double(plan):
    import offline_r4
    root = ROOT/'double'
    proof = offline_r4.verify(plan,root,O.load(root/'evidence.json'))
    require(proof==O.load(ROOT/'offline-pass.json'), 'OFFLINE_GATE')


def controls(plan):
    require(plan==frozen() and not LEASE.exists() and not p.RESULTS.exists(), 'REPEAT')
    verify_double(plan)
    q = O.load(QUAL)
    require(q['plan']==O.sha(PLAN) and len(q['records'])==3, 'QUALIFICATION')
    for i,(rec,row) in enumerate(zip(q['records'],plan['rows'],strict=True)):
        require(session_ok(rec,row) and rec['exit']==rec['model_turns']==0 and rec['ordinal']==i and
                rec['case']=='S01' and rec['arm']==row['arm'], 'QUALIFICATION')
    require(shutil.disk_usage(WORK).free>43*1024**3 and shutil.disk_usage('C:/').free>5*1024**3,'STORAGE')


def run_block(plan,approval):
    require(approval==O.sha(PLAN), 'OWNER_GO_REQUIRED')
    controls(plan)
    PC.save(LEASE,dict(plan=approval,scope='S01_READ_ONLY_ONCE'))
    sealed, status = {}, 'HOLD'
    try:
        for i,arm in enumerate(E.ARMS):
            PC.save(ROOT/('permit-%s'%i),dict(ordinal=i))
            start = time.monotonic()
            try:
                rc = subprocess.run([sys.executable,'-I','-B',str(Path(__file__).resolve()),'--one',str(i)]).returncode
            finally:
                sealed[arm] = manifest(i)
                PC.save(ROOT/(arm+'-evidence.json'),dict(files=sealed[arm],elapsed_ms=round(1000*(time.monotonic()-start))))
            require(rc==0,'STOP_ON_ERROR')
            check_run(plan,i)
        PC.save(ROOT/'triplet.json',gate(plan,sealed))
        status = 'PASS'
    finally:
        PC.save(ROOT/'closed.json',dict(plan=approval,status=status,started=list(sealed),continuation=False))


if __name__=='__main__':
    for key in ('OPENAI_API_KEY','CODEX_API_KEY'):
        os.environ.pop(key,None)
    os.environ['TEMP']=os.environ['TMP']=str(WORK/'temp')
    parser=argparse.ArgumentParser()
    action=parser.add_mutually_exclusive_group()
    action.add_argument('--qualify',action='store_true')
    action.add_argument('--verify',action='store_true')
    action.add_argument('--approved-s01',metavar='NEW_OWNER_APPROVED_SHA256')
    action.add_argument('--one',type=int,help=argparse.SUPPRESS)
    action.add_argument('--host',type=int,help=argparse.SUPPRESS)
    args=parser.parse_args()
    # Ensure the verifier and this entry point share the same module and path bindings.
    sys.modules['r4']=sys.modules[__name__]
    plan=frozen()
    if args.qualify:
        qualify(plan)
    elif args.verify:
        controls(plan)
        print('READY_FOR_OWNER_REVIEW',O.sha(PLAN),'no turns')
    elif args.approved_s01:
        run_block(plan,args.approved_s01)
    elif args.one is not None:
        run_one(args.one,plan)
    elif args.host is not None:
        claim(args.host,'host')
        arm=E.ARMS[args.host]
        sys.exit(p.launch_private(folder(args.host),arm,plan['pins'][arm]['runtime']))
    else:
        print('OWNER_GO_REQUIRED',O.sha(PLAN),'S01 only, no turns')
