"""Connect the installed T3/OpenCode to a separately granted V1 fixture and a local Ollama model."""
import argparse
import contextlib
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import threading
import time
import uuid

from forge_owner_acceptance import check, load, wait_file
from forge_t3_mcp import CATALOG
from maya_toolkit.code_mode.v1.install import save_new
from maya_toolkit.code_mode.v1.operator import submit

PROMPT = 'Создай куб, перемести его на 2 единицы вправо, назначь тестовый материал и проверь результат'
MODEL = 'devstral:24b'
MODEL_SHA = '9bd74193e93935e9d8564d88607b220a9d341c4a36b748cffcbd9ad4f47a9ca9'
TOOL_NAMES = {'maya_'+name for name in CATALOG}


def body(data):
    return json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf8')


def ollama(path, data=None, *, timeout=20):
    conn=http.client.HTTPConnection('127.0.0.1',11434,timeout=timeout)
    try:
        conn.request('GET' if data is None else 'POST',path,body=None if data is None else body(data),
                     headers={'Content-Type':'application/json'})
        reply=conn.getresponse()
        raw=reply.read(4*1024*1024+1)
        check(reply.status==200 and len(raw)<=4*1024*1024,'OLLAMA_API')
        return json.loads(raw)
    finally:
        conn.close()


def capabilities():
    tags=ollama('/api/tags')['models']
    record=next((m for m in tags if m['name']==MODEL and m['digest']==MODEL_SHA),None)
    model=ollama('/api/show',{'model':MODEL})
    check(record and not model.get('remote_model') and not model.get('remote_host')
          and 'tools' in model.get('capabilities',[]),'LOCAL_MODEL_MISMATCH')
    return dict(model=MODEL,digest=record['digest'],bytes=record['size'],capabilities=model['capabilities'],
                version=ollama('/api/version')['version'])


def chunks(raw):
    if raw.lstrip().startswith(b'{'):
        return [json.loads(raw)]
    events=[]
    for line in raw.splitlines():
        if line.startswith(b'data:'):
            value=line[5:].strip()
            if value and value!=b'[DONE]':
                events.append(json.loads(value))
    return events


def decode_calls(raw):
    calls,usage,text={},None,[]
    for event in chunks(raw):
        if event.get('usage'):
            usage=event['usage']
        for choice in event.get('choices',[]):
            item=choice.get('delta') or choice.get('message') or {}
            text.append(item.get('content') or '')
            for i,fragment in enumerate(item.get('tool_calls') or []):
                entry=calls.setdefault((choice.get('index',0),fragment.get('index',i)),
                                       dict(id='',name='',arguments=''))
                entry['id']+=fragment.get('id') or ''
                f=fragment.get('function') or {}
                entry['name']+=f.get('name') or ''
                entry['arguments']+=f.get('arguments') or ''
    return list(calls.values()),usage,''.join(text)


class LocalModelEndpoint:
    """Temporary T3 provider endpoint. Audit before releasing a response to OpenCode."""
    def __init__(self, folder, model=MODEL):
        self.folder=folder
        self.model=model
        self.turns=0
        self.lock=threading.Lock()
        endpoint=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass
            def answer(self,status,raw,ctype='application/json'):
                self.send_response(status)
                self.send_header('Content-Type',ctype)
                self.send_header('Content-Length',str(len(raw)))
                self.send_header('Connection','close')
                self.end_headers()
                self.wfile.write(raw)
            def do_POST(self):
                try:
                    check(self.path=='/v1/chat/completions' and
                          self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}','PATH')
                    self.connection.settimeout(20)
                    n=int(self.headers['Content-Length'])
                    check(0<n<=524288,'CONTEXT_BYTES')
                    req=json.loads(self.rfile.read(n))
                    raw,ctype=endpoint.forward(req)
                except Exception as exc:
                    endpoint.error(str(exc)[:160])
                    return self.answer(409,body(dict(error={'message':'Fixture provider rejected the request'})))
                self.answer(200,raw,ctype)
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.server.daemon_threads=True
        self.worker=threading.Thread(target=self.server.serve_forever,daemon=True)
    def error(self,reason):
        with self.lock:
            with (self.folder/'provider-errors.jsonl').open('a',encoding='utf8') as f:
                f.write(json.dumps({'reason':reason})+'\n')
    def forward(self,req):
        check(type(req) is dict and req.get('model')==self.model and isinstance(req.get('messages'),list), 'MODEL_OR_MESSAGES')
        offered=req.get('tools') or []
        selected=[t for t in offered if t.get('type')=='function' and t['function']['name'] in TOOL_NAMES]
        # Never expose T3's ambient terminal, files, agent helpers or unrelated MCP servers to this model.
        if offered:
            if {t['function']['name'] for t in selected} != TOOL_NAMES:
                names=sorted(t.get('function',{}).get('name','') for t in offered)
                self.error('catalog '+','.join(names)[:640])
                raise RuntimeError('FORGE_TOOLS_MISSING')
            req['tools']=selected
        if req.get('stream'):
            req['stream_options']={'include_usage':True}
        req['temperature']=0
        with self.lock:
            self.turns+=1
            seq=self.turns
            check(seq<=40,'TURN_LIMIT')
        start=time.monotonic()
        conn=http.client.HTTPConnection('127.0.0.1',11434,timeout=165)
        try:
            conn.request('POST','/v1/chat/completions',body=body(req),headers={'Content-Type':'application/json'})
            reply=conn.getresponse()
            raw=reply.read(2*1024*1024+1)
            check(reply.status==200 and len(raw)<=2*1024*1024,'OLLAMA_CHAT_FAILURE_'+str(reply.status))
            ctype=reply.getheader('Content-Type','application/json')
        finally:
            conn.close()
        calls,usage,assistant=decode_calls(raw)
        schemas=sorted(t['function']['name'] for t in selected)
        check(all(c['name'] in schemas for c in calls),'UNADMITTED_MODEL_CALL')
        record=dict(seq=seq,model=self.model,elapsed_ms=round((time.monotonic()-start)*1000),
                    advertised_to_client=len(offered),model_tools=schemas,request_bytes=len(body(req)),usage=usage,
                    message_roles=[m.get('role') for m in req['messages']],calls=calls,assistant=assistant,
                    request_sha256=hashlib.sha256(body(req)).hexdigest(),response_sha256=hashlib.sha256(raw).hexdigest())
        save_new(self.folder/f'model-{seq:03}.json',record)
        return raw,ctype
    def __enter__(self):
        self.worker.start()
        return self
    def __exit__(self,*exc):
        self.server.shutdown()
        self.server.server_close()
        self.worker.join(timeout=3)


INSTRUCTIONS = """Use the local Maya FORGE MCP tools for the owner's Russian modeling request.
Your only editing scope is a disposable Maya fixture. First call maya_health {} and maya_inspect {}.
After inspecting the scene, derive your ordered steps from the user's request and record them with maya_plan.
The create tool exposes the name reserved for the single disposable cube. Maya uses X for left/right.
Every edit requires its own preview then apply.
When a preview returns stage PREVIEW_ONLY the scene has not changed. Make its next_call as a real tool call
before any new preview. Only the result of maya_apply contains the object handle for later operations.
Derive any coordinates and material choice from the user request and the current object state.
End with maya_validate on that object. Report its observed values and any named unchecked checks in Russian.
Stop on UNKNOWN and query the original receipt using maya_status.
If an operation fails, never repeat an uncertain edit or invent a receipt. No file, shell, or other tools.
"""


def setup_project(folder, endpoint, session):
    # A new subordinate project contains only its FORGE config and instructions. The host owns all credentials.
    project=folder/'t3-project'
    project.mkdir()
    entry=Path(__file__).with_name('forge_t3_mcp.py')
    engine={'type':'local','command':[sys.executable,'-I','-B',str(entry),str(session)],'codemode':False}
    cfg={'providers':{'ollama':{'settings':{'baseURL':f'http://127.0.0.1:{endpoint}/v1'}}},
         'mcp':{'servers':{'maya':engine}},'agents':{'build':{'permissions':[
             {'action':'*','resource':'*','effect':'deny'},
             *[{'action':name,'resource':'*','effect':'allow'} for name in sorted(TOOL_NAMES)]]}}}
    (project/'opencode.jsonc').write_bytes(body(cfg))
    (project/'AGENTS.md').write_text(INSTRUCTIONS,encoding='utf8')
    return project


def cli(args, *, env, cwd, message=None, timeout=30, expect=True):
    exe=Path(os.environ['LOCALAPPDATA'])/'Programs/t3code/T3 Code (Beta).exe'
    entry=exe.parent/'resources/server.asar/apps/server/dist/bin.mjs'
    proc=subprocess.run([str(exe),str(entry),*args],cwd=cwd,env=env,input=message and message.encode('utf8'),
                        capture_output=True,timeout=timeout,creationflags=subprocess.CREATE_NO_WINDOW)
    if expect and proc.returncode:
        raise RuntimeError('T3_CLI_'+str(proc.returncode))
    return proc


def private_env(folder):
    env=dict(os.environ)
    base=folder/'t3-private'
    base.mkdir()
    for key,name in (('XDG_CONFIG_HOME','config'),('XDG_DATA_HOME','data'),('XDG_CACHE_HOME','cache'),
                     ('XDG_STATE_HOME','state'),('T3CODE_HOME','t3'),('OPENCODE_CONFIG_DIR','config/opencode')):
        d=base/name
        d.mkdir(parents=True,exist_ok=True)
        env[key]=str(d)
    for k in list(env):
        if k.startswith(('OPENAI_','ANTHROPIC_','AZURE_OPENAI_','OPENCODE_CONFIG_CONTENT','T3CODE_TOKEN')):
            env.pop(k)
    env.update(ELECTRON_RUN_AS_NODE='1',T3CODE_DESKTOP_CLI_LAUNCHER='1',NO_PROXY='localhost,127.0.0.1,::1',
               HTTP_PROXY='http://127.0.0.1:1',HTTPS_PROXY='http://127.0.0.1:1',
               OPENCODE_DISABLE_MODELS_FETCH='1',DO_NOT_TRACK='1')
    (base/'t3/userdata').mkdir(parents=True)
    save_new(base/'t3/userdata/settings.json',dict(providerInstances={'opencode':{
        'driver':'opencode','displayName':'OpenCode','enabled':True}}))
    return env


def run(session, prompt=PROMPT):
    wait_file(session/'p04-port.json')
    if prompt.strip().rstrip('.').casefold()!=PROMPT.casefold():
        raise ValueError('This owner test handles the documented cube/translation/material request.')
    folder=session/'t3-runs'/str(uuid.uuid4())
    folder.mkdir(parents=True)
    print('T3 fixture evidence '+str(folder),flush=True)
    facts=capabilities()
    save_new(folder/'local-model.json',facts)
    env=private_env(folder)
    with LocalModelEndpoint(folder) as endpoint:
        project=setup_project(folder,endpoint.server.server_port,session)
        # This private profile has no global providers. Register only the previously discovered local provider.
        cfg={'provider':{'ollama':{'npm':'@ai-sdk/openai-compatible','name':'Ollama',
             'options':{'baseURL':f'http://127.0.0.1:{endpoint.server.server_port}/v1'},
             'models':{MODEL:{'name':MODEL,'limit':{'context':16384,'output':4096},'tool_call':True}}}}}
        (Path(env['OPENCODE_CONFIG_DIR'])/'opencode.json').write_bytes(body(cfg))
        drive(folder,project,env,session,prompt)
        loaded=next((m for m in ollama('/api/ps')['models'] if m['digest']==MODEL_SHA),None)
        if loaded:
            save_new(folder/'loaded-model.json',dict(model=loaded['name'],digest=loaded['digest'],
                                                     context_length=loaded.get('context_length')))
        proof=verify_model_run(folder,session)
        save_new(folder/'t3-verified.json',proof)
        observed=proof['observed']
        print('T3: '+proof['reply'])
        print('Maya: {name}, XYZ {xyz}, {faces} faces, {vertices} vertices, material {groups}.'.format(**observed))
        print('Outside validation: '+', '.join(observed['unchecked']))
        return proof


def verify_model_run(folder,session):
    import collections
    t3=load(folder/'t3-cli-result.json')
    check(t3.get('status')=='completed' and t3.get('reply'),'T3_INCOMPLETE')
    dbpath=folder/'t3-private/data/opencode/opencode.db'
    with contextlib.closing(sqlite3.connect(dbpath.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        messages=[(kind,json.loads(raw)) for kind,raw in db.execute(
            'SELECT type,data FROM session_message ORDER BY time_created,seq')]
    check(any(kind=='user' and obj.get('text','').strip().rstrip('.').casefold()==PROMPT.casefold()
              for kind,obj in messages),'T3_PROMPT')
    parts=[x for k,m in messages if k=='assistant' for x in m.get('content',[]) if x.get('type')=='tool']
    windows=[load(p) for p in sorted(folder.glob('model-*.json'))]
    actual=[c for win in windows for c in win['calls']]
    wanted=['maya_health','maya_inspect','maya_plan','maya_preview_create','maya_apply','maya_preview_move',
            'maya_apply','maya_preview_material','maya_apply','maya_validate']
    successful=[p for p in parts if p.get('state',{}).get('status')=='completed']
    check([p['name'] for p in successful]==wanted,'T3_MISSING_OR_DUPLICATE_EXECUTION')
    plan=next(p['state']['input']['steps'] for p in successful if p['name']=='maya_plan')
    check(plan==['create_cube','move','assign_material','validate'],'MODEL_PLAN')
    wire={c['id']:c for c in actual}
    check(len(wire)==len(actual) and len(actual)==len(parts),'PROVIDER_CALL_CARDINALITY')
    for p in parts:
        c=wire[p['id']]
        check(c['name']==p['name'] and json.loads(c['arguments'])==p['state']['input'],'MODEL_CALL_MISMATCH')
    trace=folder/'opencode-tool-trace.json'
    if not trace.exists():
        save_new(trace,parts)
    check(load(trace)==parts,'EXPORTED_TOOL_TRACE_DRIFT')
    with contextlib.closing(sqlite3.connect((folder/'t3-private/t3/userdata/statev2.sqlite').resolve().as_uri()
                                            +'?mode=ro',uri=True)) as db:
        thread=json.loads(db.execute('SELECT payload_json FROM orchestration_v2_projection_threads WHERE thread_id=?',
                                     (t3['threadId'],)).fetchone()[0])
    check(thread['modelSelection']==dict(instanceId='opencode',model='ollama/'+MODEL),'T3_MODEL')
    if not (folder/'t3-selection.json').exists():
        save_new(folder/'t3-selection.json',dict(model=thread['modelSelection'],mode=thread.get('runtimeMode'),
                                                 thread=t3['threadId'],prompt=PROMPT))
    from forge_v1_verify import receipts
    principal=load(folder/'binding.json')['client_id']
    rows={rid:r for rid,r in receipts(session/'request-audit.jsonl').items()
          if r['request']['client_id']==principal}
    by_op=collections.Counter(r['request']['operation'] for r in rows.values())
    check(by_op=={'scene.inspect':1,'model.preview':3,'model.apply':3,'object.validate':1}
          and all(r['state']=='COMPLETED' for r in rows.values()),'FORGE_RECEIPTS')
    final=next(r['result'] for r in rows.values() if r['request']['operation']=='object.validate')
    check(final['name']=='Forge_T3Cube' and final['xyz']==[2,0,0] and final['groups']==['P032_SG']
          and final['faces']==6 and final['assigned_faces']==6 and not final['findings'],'NATIVE_READBACK')
    elapsed=sum(w['elapsed_ms'] for w in windows)
    usages=[w['usage'] for w in windows if w['usage']]
    check(all(set(w['model_tools'])<=TOOL_NAMES for w in windows),'TOOL_SCOPE')
    return dict(status='PASS',model=MODEL,model_sha256=MODEL_SHA,thread=t3['threadId'],reply=t3['reply'],plan=plan,
                model_calls=[c['name'] for c in actual],native_receipts=dict(by_op),observed=final,
                elapsed_model_ms=elapsed,wall_ms=load(folder/'wall.json')['ms'],model_requests=len(windows),
                usage_samples=len(usages),prompt_tokens=sum(u['prompt_tokens'] for u in usages),
                completion_tokens=sum(u['completion_tokens'] for u in usages),
                peak_prompt_tokens=max((u['prompt_tokens'] for u in usages),default=None))


@contextlib.contextmanager
def grant_lifetime(session):
    from maya_toolkit.code_mode.core import Fault
    from maya_toolkit.code_mode.v1.client import SessionClient
    check(submit(session,'grant-model')['state']=='DONE','MODEL_GRANT')
    client=None
    try:
        client=SessionClient(session)
        yield client.health()
    finally:
        check(submit(session,'revoke')['state']=='DONE','REVOKE_UNCONFIRMED')
        if client is not None:
            try:
                client.health()
            except Fault as exc:
                check(str(exc)=='HOLD_AUTH','REVOKE_UNCONFIRMED')
            else:
                raise RuntimeError('REVOKED_GRANT_ACTIVE')


def drive(folder,project,env,session,prompt):
    # Bind the private T3 runtime itself to loopback. A free port is claimed by the T3 process.
    import socket
    with socket.socket() as allocation:
        allocation.bind(('127.0.0.1',0))
        port=allocation.getsockname()[1]
    exe=Path(os.environ['LOCALAPPDATA'])/'Programs/t3code/T3 Code (Beta).exe'
    entry=exe.parent/'resources/server.asar/apps/server/dist/bin.mjs'
    cmd=[str(exe),str(entry),'serve','--base-dir',env['T3CODE_HOME'],'--host','127.0.0.1','--port',str(port),
         '--no-browser',str(project)]
    with grant_lifetime(session) as health, (folder/'t3-server.private.log').open('xb') as log:
        save_new(folder/'binding.json',dict(client_id=health['client_id'],context=health['context'],scope=health['scope']))
        server=subprocess.Popen(cmd,cwd=project,env=env,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
        tree=None
        try:
            from code_mode_p032a_launch import Tree
            tree=Tree(server,memory_limit=4*1024**3,process_limit=24)
            end=time.monotonic()+32
            runtime=Path(env['T3CODE_HOME'])/'userdata/server-runtime.json'
            while not runtime.exists() and server.poll() is None and time.monotonic()<end:
                time.sleep(.2)
            check(runtime.exists() and server.poll() is None,'T3_PRIVATE_START')
            added=cli(['project','add','--base-dir',env['T3CODE_HOME'],'--title','FORGE isolated Maya',str(project)],
                      env=env,cwd=project)
            (folder/'t3-project-result.txt').write_bytes(added.stdout)
            t=time.monotonic()
            args=['thread','start','--base-dir',env['T3CODE_HOME'],'--provider','opencode','--model','ollama/'+MODEL,
                  '--title','FORGE isolated Maya modeling','--json','--wait']
            response=cli([*args,str(project),'-'],env=env,cwd=project,message=prompt,timeout=565,expect=False)
            (folder/'t3-cli-result.json').write_bytes(response.stdout)
            (folder/'t3-cli-error.log').write_bytes(response.stderr)
            save_new(folder/'wall.json',dict(ms=round((time.monotonic()-t)*1000)))
            check(response.returncode==0,'T3_THREAD_EXIT_'+str(response.returncode))
            print(json.dumps({'t3_thread_exit':0,'elapsed_s':round(time.monotonic()-t,2)}))
        finally:
            try:
                if server.poll() is None:
                    server.terminate()
                    server.wait(timeout=12)
            finally:
                if tree:
                    tree.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('session',type=Path)
    args=p.parse_args()
    run(args.session.resolve())
