"""Fixed single-turn preparation. The default action never launches a client or Maya."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
from bridge import (HOME, HERE, REPO, R4, O, route, mcp, smoke, scenario, persist, require,
                    TOOLS, TASK, INSTRUCTIONS, OneAssembly, catalog, plan_digest)
from turn import run_turn

PLAN=HERE/'plan.json'
OUT=HOME/'run-01'
LEASE=HOME/'approval.json'
MCP=HERE.parent/'forge_b11_mcp'
QUAL=HOME/'qualification.json'
ROOT=REPO.parent.parent
CODEX='c30054e1e11e6362f1f4f30ae50b0100cfc37fc5c5ff47a81ba541532fbbd8ef'
PLUGIN='6bc416a66461995d7a3929e9514e31b42f2a039736bb5520ad6ae21b75d82155'
BUNDLE='b902f2a794d08a4df58b906b5c6481a40428834773deb8661a697541ea559928'


def describe():
    require(HOME.resolve()==HOME and HOME.drive.upper()=='D:' and not OUT.is_symlink(),'ROOT')
    require(mcp.BUNDLE==BUNDLE and O.sha(route.PC.CODEX)==route.PIN==CODEX,'CLIENT_OR_BUNDLE')
    require(O.sha(HERE.parent/'forge_b11/forge_b11_plugin.py')==PLUGIN,'PLUGIN')
    history=O.load(MCP/'native-results.json')
    require(history['bundle']==BUNDLE and history['plugin']==PLUGIN and len(history['cases'])==3
            and all(x['verdict']=='PASS' for x in history['cases']),'SMOKE')
    code=[HERE/n for n in ('bridge.py','run.py','qa_guard.py','geometry.py','test_bridge.py','test_geometry.py','review_first.py')]
    code += [MCP/n for n in (*mcp.pins.OWN,'native_smoke.py','smoke_probe.py','native-results.json')]
    code += [R4/n for n in ('route.py','turn.py','agent_r3.py','../forge_b1/codex_replay.py',
                            '../forge_b1/protocol.json','../forge_b1/prompts.json')]
    code += [Path(m.__file__) for m in (route.PC,route.O,sys.modules['evidence'],sys.modules['responses_replay'])]
    code += [REPO/'tools/forge_owner.py', HERE.parent/'forge_b1/evidence/pins.json',
             HERE.parent/'forge_b1/protocol.json', HERE.parent/'forge_b1/prompts.json',
             HERE.parent/'forge_b1/cards.py', MCP/'verify_native.py']
    files={f.resolve().relative_to(ROOT).as_posix():O.sha(f) for f in code}
    return dict(scope='ONE_DISPOSABLE_ASSEMBLY',status='NEW_OWNER_GO_REQUIRED',
                native_base='4834e7b14f52ea2a1cc519e5363dd5b0765d7274',
                route_base='8bb8f3ceb6236d1f0fc650753bfd244c8694bacd',
                task=TASK,instructions=INSTRUCTIONS,task_sha256=O.digest(TASK),catalog=catalog(),
                catalog_sha256=O.digest(catalog()),adapter_catalog_sha256=O.digest(mcp.DEFINITIONS),
                client='0.177.1',client_sha256=CODEX,model=route.C.MODEL,effort='high',tier='default',
                auth='chatgpt',ordinary_only=True,model_turns=1,seconds=240,attempts=2,
                corrections=0,write_retries=0,status_reads_if_uncertain=1,automatic_follow_on=False,
                expected_plan_sha256=plan_digest(scenario.PLAN),max_envelope_bytes=1024,
                maya_api=20260300,plugin_sha256=PLUGIN,bundle=BUNDLE,edition=mcp.EDITION,
                runtime=smoke.native_check.PIN,files=files,driver_sha256=O.digest(files))


def frozen():
    p=O.load(PLAN)
    require(p==describe() and p['model']=='gpt-6.3-astra','PLAN_DRIFT')
    return p


def session(server, report):
    # Reuse all pinned handshake, quota and isolation checks. Never call the R4 block driver.
    with patch.object(route,'EMPTY',HOME/'empty'), patch.object(route,'INSTRUCTIONS',INSTRUCTIONS), \
         patch.object(route.C,'dynamic_catalog',lambda card:catalog()), patch.object(route,'catalog',lambda xs:xs), \
         patch.dict(route.C.PROMPTS,{'FIRST':TASK}):
        params=server.start(SimpleNamespace(case='FIRST'),report,O.digest(catalog()))
    require(params['input']==[dict(type='text',text=TASK)] and report['dynamic_tools']==list(TOOLS)
            and report['history']==0 and report['model']=='gpt-6.3-astra' and report['effort']=='high'
            and report['tier']=='default' and report['enabled_mcp_tools']==0,'SESSION')
    return params


def client():
    with patch.object(route,'EMPTY',HOME/'empty'):
        return route.Server()


def qualify():
    frozen()
    smoke.preflight(OUT)
    require(not LEASE.exists() and not QUAL.exists(),'NO_RETRY')
    from forge_b11_mcp.verify_native import report
    require(report()==O.load(MCP/'native-results.json'),'NATIVE_EVIDENCE')
    rec=dict(plan=O.sha(PLAN),model_turns=0,native_launches=0)
    server=client()
    try:
        params=session(server,rec)
        server.rpc('thread/unsubscribe',dict(threadId=params['threadId']))
    finally:
        rec['exit']=server.close()
    require(rec['exit']==0,'CLIENT_EXIT')
    persist(QUAL,rec)
    print('QUALIFIED',rec['plan'],rec['dynamic_tools'],'zero turns')


def check():
    frozen()
    smoke.preflight(OUT)
    q=O.load(QUAL)
    require(not LEASE.exists() and q['plan']==O.sha(PLAN) and q['model_turns']==q['exit']==0 and
            q['ordinary_usage'] is True and q['extra_credits'] is False and q['chatgpt'] is True
            and q['catalog_sha256']==O.digest(catalog()) and q['history']==0,'NOT_QUALIFIED')


def raw_capture(server,folder,thread):
    original=server.get
    def capture(end):
        msg=original(end)
        data=msg.get('params') or {}
        item=data.get('item') or {}
        if data.get('threadId')==thread:
            if msg.get('method')=='item/completed' and item.get('type')=='agentMessage' and item.get('phase') in (None,'final_answer'):
                persist(folder/'final-text.json',dict(text=item.get('text')))
            if msg.get('method')=='item/tool/call':
                with (folder/'model-requests.jsonl').open('ab') as log:
                    log.write((O.canonical(dict(tool=data.get('tool'),args=data.get('arguments'),
                                                call_sha256=O.digest(data.get('callId'))))+'\n').encode())
        return msg
    server.get=capture


def model_step(server,params,bridge,metrics):
    raw_capture(server,bridge.out,params['threadId'])
    try:
        answer=run_turn(server,params,set(TOOLS),None,metrics,limit=2,seconds=240,adapter=bridge.bind)
        persist(bridge.out/'answer.json',answer)
        require(bridge.applied and [x['name'] for x in metrics['tools']]==list(TOOLS)
                and metrics['turns_sent']==1 and metrics['elapsed_ms']<=240000,'INCOMPLETE')
        require(answer==dict(status='COMPLETED',names=[x['name'] for x in scenario.PLAN['items']]),'ANSWER')
        usage=metrics['tokens']
        require(usage['total']==usage['input']+usage['output'],'TOKENS')
    finally:
        if not (bridge.out/'final-text.json').exists():
            persist(bridge.out/'final-text.json',dict(text=None,reason='NO_FINAL_TEXT_RECEIVED'))
        persist(bridge.out/'model-metrics.json',metrics)


class CheckedAdapter(smoke.Adapter):
    """Verify the actual stdio inventory before any edit is offered to Astra."""
    def close(self):
        super().close()
        self.proc.stdout.close()
        require(self.proc.returncode==0,'MCP_EXIT')

    def inventory(self):
        self.count+=1
        self.proc.stdin.write(O.canonical(dict(jsonrpc='2.0',id=self.count,method='tools/list',params={})).encode()+b'\n')
        self.proc.stdin.flush()
        reply=json.loads(self.lines.get(timeout=15))
        tools=reply['result']['tools']
        require(reply['id']==self.count and len(tools)==4 and
                {tool['name']:tool for tool in tools}==mcp.DEFINITIONS,'MCP_CATALOG')
        return O.digest(mcp.DEFINITIONS)


def walk(tool,qa,stop,checks,notes):
    import geometry
    require(stop=='redo','MODE')
    host=OUT/'maya'
    notes['mcp_catalog_sha256']=tool.__self__.inventory()
    bridge=OneAssembly(host,OUT,tool)
    obs=[]
    def sample(action,tag):
        row=qa(action)
        persist(OUT/(tag+'.json'),row)
        obs.append(row)
        return row
    session_record={}
    try:
        bridge.health()
        start=sample('observe','start')
        geometry.check_start(start)
        checks['preflight']=True
        server=client()
        try:
            params=session(server,session_record)
            model_step(server,params,bridge,{})
        finally:
            session_record['exit']=server.close()
        require(session_record['exit']==0,'CLIENT_EXIT')
        checks['model']=True
        done=sample('observe','done')
        from maya_toolkit.code_mode.p031.reconciliation import digest
        result=bridge.applied['result']
        require(result['before']==digest(start['full']) and result['after']==digest(done['full']),'SCENE_RECEIPT')
        require(done['history']['undo_depth']==start['history']['undo_depth']+1,'DEPTH')
        restored=sample('undo','undone')
        require(scenario.scene(restored)==scenario.scene(start),'UNDO_SCENE')
        redone=sample('redo','redone')
        require(scenario.scene(redone)==scenario.scene(done),'REDO_SCENE')
        notes['geometry']=geometry.verify(*obs)
        require(len(list(host.glob('wire-*.json')))==2,'WIRE_COUNT')
        checks['geometry_history']=True
        persist(host/'verified-redo.json',dict(after=bridge.applied['result']['after']))
    finally:
        persist(OUT/'session.json',session_record)
        persist(OUT/'controller.json',dict(mcp=bridge.controller,qa_observations=len(obs)))


def child():
    frozen()
    require(O.load(LEASE)['plan']==O.sha(PLAN) and OUT.is_dir() and not (OUT/'maya').exists(),'CHILD_SCOPE')
    persist(OUT/'host-start.json',dict(plan=O.sha(PLAN)))
    original=smoke.bootstrap
    def inject(code,host):
        boot=original(code,host)
        key='; from forge_b11_mcp.host import start'
        require(boot.count(key)==1,'BOOTSTRAP')
        extra='; import runpy; runpy.run_path('+repr(str(HERE/'qa_guard.py'))+')['+repr('attach')+']('+repr(str(host))+')'
        return boot.replace(key,extra+key)
    with patch.object(smoke,'bootstrap',inject):
        return smoke.launch(OUT/'maya')


def execute(approval):
    check()
    require(approval==O.sha(PLAN),'NO_APPROVAL')
    persist(LEASE,dict(plan=approval,qualification=O.sha(QUAL)))
    start=time.monotonic()
    status='HOLD'
    try:
        save=smoke.pc.save
        def record(path,value):
            if path==OUT/'result.json':
                # The standalone smoke has no model. Use the actual turn log in the integrated result.
                log=OUT/'model-metrics.json'
                value['model_runs']=O.load(log).get('turns_sent') if log.exists() else None
            return save(path,value)
        with patch.object(smoke,'walk',walk), patch.object(smoke,'Adapter',CheckedAdapter), \
                patch.object(smoke.pc,'save',record):
            rc=smoke.control(OUT,'redo',[sys.executable,'-I','-B',str(HERE/'run.py'),'--child'])
        require(rc==0 and O.load(OUT/'result.json')['status']=='PASS','NATIVE_HOLD')
        host=OUT/'maya'
        ui=O.load(host/'ui-result.json')
        require(ui['initial']==ui['final'] and ui['native_calls']==['model.preview','model.apply']
                and not (host/'codex-grant.private').exists(),'CLOSURE')
        owners={O.load(f)['action']:O.load(f.with_suffix('.json'))['state'] for f in host.glob('owner-*.claimed')}
        require(owners=={'grant-assembly':'DONE','stop':'DONE'},'OWNER_CLOSURE')
        status='PASS'
    finally:
        paths=list(OUT.glob('*.*'))
        host=OUT/'maya'
        for pattern in ('wire-*.json','launch.json','ui-result.json','ui-events.jsonl','verified-redo.json',
                        'b11-mcp-session.json','owner-*.json','client-intents/*/*'):
            paths.extend(host.glob(pattern))
        files={f.relative_to(OUT).as_posix():O.sha(f) for f in paths if f.is_file()}
        persist(HOME/'closed.json',dict(plan=approval,status=status,files=files,
                 elapsed_ms=round(1000*(time.monotonic()-start)),continuation=False))


if __name__=='__main__':
    for name in ('OPENAI_API_KEY','CODEX_API_KEY'):
        os.environ.pop(name,None)
    os.environ['TEMP']=os.environ['TMP']=str(HOME/'temp')
    parser=argparse.ArgumentParser()
    action=parser.add_mutually_exclusive_group()
    action.add_argument('--qualify',action='store_true')
    action.add_argument('--verify',action='store_true')
    action.add_argument('--owner-go')
    action.add_argument('--child',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.qualify:
        qualify()
    elif args.verify:
        check()
        print(O.sha(PLAN),'READY FOR OWNER REVIEW')
    elif args.owner_go:
        execute(args.owner_go)
    elif args.child:
        sys.exit(child())
    else:
        print(frozen()['status'],O.sha(PLAN))
