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
from forge_t3_mcp import CATALOG, EXTENDED
from forge_t3_cases import PROMPTS
from maya_toolkit.code_mode.v1.install import save_new
from maya_toolkit.code_mode.v1.operator import submit

PROMPT = 'Создай куб, перемести его на 2 единицы вправо, назначь тестовый материал и проверь результат'
MODEL = 'devstral:24b'
MODEL_SHA = '9bd74193e93935e9d8564d88607b220a9d341c4a36b748cffcbd9ad4f47a9ca9'
TOOL_NAMES = {'maya_'+name for name in CATALOG}


def component_pins():
    installed=Path(os.environ['LOCALAPPDATA'])/'Programs'
    npm=Path(os.environ['APPDATA'])/'npm/node_modules/@opencode/cli'
    binaries={
        't3':(installed/'t3code/T3 Code (Beta).exe','08c88508634ae5b1d77e9a9c2f65793ad9fba2d844b4b5a4382b4d14382e8cfc'),
        't3_server':(installed/'t3code/resources/server.asar','020e467c9be0cadd297a7295ef0deeeb02690d6a1d3cc1f6dbb45d6076a39051'),
        'opencode':(npm/'bin/opencode.exe','e06a04f8ec2cbaab32262e9af1474975228a5e8d9ae516da67ac4d1cf0bade8a'),
        'ollama':(installed/'Ollama/ollama.exe','4ccefcbfecc50fb6526471adabbc20869dd614e29e351120b15083cb174b0b8a'),
    }
    pins={}
    for name,(path,expected) in binaries.items():
        with path.open('rb') as stream:
            pins[name]=hashlib.file_digest(stream,'sha256').hexdigest()
        check(pins[name]==expected,'INSTALLED_COMPONENT_CHANGED_'+name)
    return pins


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


def pending_validation(session,folder):
    """Read the durable journal. Only request a follow-up read when every write has a terminal outcome."""
    from forge_v1_verify import receipts
    if not (session/'request-audit.jsonl').exists():
        return []
    principal=load(folder/'binding.json')['client_id']
    pending=set()
    for row in receipts(session/'request-audit.jsonl').values():
        if row['request']['client_id']!=principal:
            continue
        if row['state']!='COMPLETED':
            return []
        if row['request']['operation']=='model.apply':
            pending.add(row['result']['object'])
        elif row['request']['operation']=='object.validate':
            pending.discard(row['result']['object'])
    return sorted(pending)


class LocalModelEndpoint:
    """Temporary T3 provider endpoint. Audit before releasing a response to OpenCode."""
    def __init__(self, folder, model=MODEL, *, catalog=CATALOG):
        self.folder=folder
        self.tools={'maya_'+name for name in catalog}
        self.progressive=catalog is EXTENDED
        self.model=model
        self.request_timeout=300 if catalog is EXTENDED else 165
        self.turns=0
        self.lock=threading.Lock()
        endpoint=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass
            def answer(self,status,raw,ctype='application/json'):
                try:
                    self.send_response(status)
                    self.send_header('Content-Type',ctype)
                    self.send_header('Content-Length',str(len(raw)))
                    self.send_header('Connection','close')
                    self.end_headers()
                    self.wfile.write(raw)
                except (ConnectionResetError,ConnectionAbortedError,BrokenPipeError):
                    endpoint.error('CLIENT_DISCONNECTED_DURING_MODEL_REPLY')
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
        selected=[t for t in offered if t.get('type')=='function' and t['function']['name'] in self.tools]
        # Never expose T3's ambient terminal, files, agent helpers or unrelated MCP servers to this model.
        if offered:
            if {t['function']['name'] for t in selected} != self.tools:
                names=sorted(t.get('function',{}).get('name','') for t in offered)
                self.error('catalog '+','.join(names)[:640])
                raise RuntimeError('FORGE_TOOLS_MISSING')
            if self.progressive and (self.folder/'verify-only.json').is_file():
                selected=[t for t in selected if t['function']['name'] in ('maya_validate','maya_status')]
            req['tools']=selected
        if self.progressive:
            # The launcher creates both system profiles. Preserve user/tool messages verbatim while
            # leaving out the private provider's general coding preamble for this modeling task.
            check(req['messages'] and req['messages'][0].get('role')=='system','MISSING_PRIVATE_PROJECT_SYSTEM')
            req['messages']=[dict(role='system',content=STABILITY_INSTRUCTIONS),
                             *(m for m in req['messages'] if m.get('role')!='system')]
        if req.get('stream'):
            req['stream_options']={'include_usage':True}
        req['temperature']=0
        with self.lock:
            self.turns+=1
            seq=self.turns
            check(seq<=40,'TURN_LIMIT')
        start=time.monotonic()
        conn=http.client.HTTPConnection('127.0.0.1',11434,timeout=self.request_timeout)
        sent=req
        path='/v1/chat/completions'
        native_audit={}
        if self.progressive:
            from forge_ollama_native import native_request,openai_response
            sent=native_request(req)
            path='/api/chat'
        try:
            conn.request('POST',path,body=body(sent),headers={'Content-Type':'application/json'})
            reply=conn.getresponse()
            raw=reply.read(2*1024*1024+1)
            check(reply.status==200 and len(raw)<=2*1024*1024,'OLLAMA_CHAT_FAILURE_'+str(reply.status))
            ctype=reply.getheader('Content-Type','application/json')
            if self.progressive:
                original=json.loads(raw)
                native_audit=dict(backend=path,options=sent['options'],upstream_request_sha256=hashlib.sha256(body(sent)).hexdigest(),
                                  upstream_response_sha256=hashlib.sha256(raw).hexdigest(),upstream_message=original['message'],
                                  timings_ns={k:original[k] for k in ('total_duration','load_duration','prompt_eval_duration',
                                                                      'eval_duration') if k in original},
                                  counts={k:original.get(k) for k in ('prompt_eval_count','eval_count')})
                raw,ctype=openai_response(req,original)
        except (OSError,http.client.HTTPException) as exc:
            save_new(self.folder/f'upstream-failure-{seq:03}.json',dict(seq=seq,reason=type(exc).__name__,
                     wall_ms=round(1000*(time.monotonic()-start)),response_delivered=False,usage=None))
            raise
        finally:
            conn.close()
        calls,usage,assistant=decode_calls(raw)
        schemas=sorted(t['function']['name'] for t in selected)
        check(all(c['name'] in schemas for c in calls),'UNADMITTED_MODEL_CALL')
        record=dict(seq=seq,model=self.model,elapsed_ms=round((time.monotonic()-start)*1000),
                    advertised_to_client=len(offered),model_tools=schemas,request_bytes=len(body(req)),usage=usage,
                    message_roles=[m.get('role') for m in req['messages']],calls=calls,assistant=assistant,
                    request_sha256=hashlib.sha256(body(req)).hexdigest(),response_sha256=hashlib.sha256(raw).hexdigest())
        if self.progressive:
            record['system_profile']='disposable_modeling_only'
            record['system_sha256']=hashlib.sha256(STABILITY_INSTRUCTIONS.encode()).hexdigest()
            record['native_ollama']=native_audit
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


STABILITY_INSTRUCTIONS = """You are an active Maya modeling operator with real, connected FORGE function tools.
Use the provided function tools to act in this real test scene. Never give a tutorial in place of executing.
Your first response must be a structured maya_health call with {}. Wait for its result,
then call maya_inspect with {}. These reads establish access to the disposable scene.
The granted tools can create cubes and planes, rename, move, assign the test material and translate map1 UVs.
Choose tools and arguments based on the user's request. Use maya_preview_create with shape='plane' for a plane;
map1 coordinates can be shifted by maya_preview_uv. All editing stays inside this disposable scene.
Derive the distinct action categories from the user request.
Record them with maya_plan, ending in validate. Plan names and allowed parameters are in the tools.
Use exactly one tool call in each assistant reply. Never emit a list of two previews or two applies.
Every edit requires a preview followed immediately by maya_apply with that preview handle. Finish one object first.
Use the exact object handle returned by apply for future edits or validation. Keep track of each object
by its observed name; rename keeps its handle. Do only the edits the user requested.
Validate every requested object after its last edit. Report observed values, material findings and unchecked
checks in Russian. For the original material FIXTURE_MATERIAL_REQUIRED is expected: report it, do not repair.
An apply acknowledgement leaves validation pending. Before your final answer obtain a separate maya_validate
tool response for the final state of every object. Only this response carries the independent validation.
The test operator performs Undo after your turn. On UNKNOWN stop editing and reconcile the original receipt.
"""


def setup_project(folder, endpoint, session, extended=False):
    # A new subordinate project contains only its FORGE config and instructions. The host owns all credentials.
    project=folder/'t3-project'
    project.mkdir()
    entry=Path(__file__).with_name('forge_t3_mcp.py')
    engine={'type':'local','command':[sys.executable,'-I','-B',str(entry),str(session)],'codemode':False}
    catalog=EXTENDED if extended else CATALOG
    if extended:
        engine['command'].append('--stability')
    cfg={'providers':{'ollama':{'settings':{'baseURL':f'http://127.0.0.1:{endpoint}/v1'}}},
         'mcp':{'servers':{'maya':engine}},'agents':{'build':{'permissions':[
             {'action':'*','resource':'*','effect':'deny'},
             *[{'action':'maya_'+name,'resource':'*','effect':'allow'} for name in sorted(catalog)]]}}}
    (project/'opencode.jsonc').write_bytes(body(cfg))
    (project/'AGENTS.md').write_text(STABILITY_INSTRUCTIONS if extended else INSTRUCTIONS,encoding='utf8')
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


def run(session, prompt=PROMPT, *, case=None):
    wait_file(session/'p04-port.json')
    expected=PROMPT if case is None else PROMPTS[case]
    if prompt.strip().rstrip('.').casefold()!=expected.strip().rstrip('.').casefold():
        raise ValueError('Use the request for the selected owner test.')
    folder=session/'t3-runs'/str(uuid.uuid4())
    folder.mkdir(parents=True)
    print('T3 fixture evidence '+str(folder),flush=True)
    facts=capabilities()
    save_new(folder/'local-model.json',facts)
    env=private_env(folder)
    if case:
        save_new(folder/'stability-case.json',dict(case=case,prompt=prompt))
        save_new(folder/'component-pins.json',component_pins())
        save_new(session/'fixture-file-pins.json',{n:hashlib.sha256((session/n).read_bytes()).hexdigest()
                 for n in ('fixture-main.ma','fixture-reference.ma','texture.ppm')})
    with LocalModelEndpoint(folder,catalog=EXTENDED if case else CATALOG) as endpoint:
        project=setup_project(folder,endpoint.server.server_port,session,bool(case))
        # This private profile has no global providers. Register only the previously discovered local provider.
        cfg={'provider':{'ollama':{'npm':'@ai-sdk/openai-compatible','name':'Ollama',
             'options':{'baseURL':f'http://127.0.0.1:{endpoint.server.server_port}/v1'},
             'models':{MODEL:{'name':MODEL,'limit':{'context':16384,'output':4096},'tool_call':True}}}}}
        (Path(env['OPENCODE_CONFIG_DIR'])/'opencode.json').write_bytes(body(cfg))
        drive(folder,project,env,session,prompt)
        loaded=next((m for m in ollama('/api/ps')['models'] if m['digest']==MODEL_SHA),None)
        if loaded:
            save_new(folder/'loaded-model.json',dict(model=loaded['name'],digest=loaded['digest'],
                                                     context_length=loaded.get('context_length'),
                                                     bytes=loaded.get('size'),vram_bytes=loaded.get('size_vram')))
        proof=verify_model_run(folder,session)
        save_new(folder/'t3-verified.json',proof)
        print('T3: '+proof['reply'])
        for observed in proof.get('objects',[]) or [proof['observed']]:
            print('Maya: {name}, XYZ {xyz}, {faces} faces, {vertices} vertices, material {groups}.'.format(**observed))
            print('Outside validation: '+', '.join(observed['unchecked']))
        return proof


def verify_model_run(folder,session):
    import collections
    t3=load(folder/'t3-cli-result.json')
    case=load(folder/'stability-case.json')['case'] if (folder/'stability-case.json').is_file() else None
    prompt=PROMPTS[case] if case else PROMPT
    check(t3.get('status')=='completed' and t3.get('reply'),'T3_INCOMPLETE')
    dbpath=folder/'t3-private/data/opencode/opencode.db'
    with contextlib.closing(sqlite3.connect(dbpath.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        messages=[(kind,json.loads(raw)) for kind,raw in db.execute(
            'SELECT type,data FROM session_message ORDER BY time_created,seq')]
    check(any(kind=='user' and obj.get('text','').strip().rstrip('.').casefold()==prompt.rstrip('.').casefold()
              for kind,obj in messages),'T3_PROMPT')
    parts=[x for k,m in messages if k=='assistant' for x in m.get('content',[]) if x.get('type')=='tool']
    windows=[load(p) for p in sorted(folder.glob('model-*.json'))]
    actual=[c for win in windows for c in win['calls']]
    wanted=['maya_health','maya_inspect','maya_plan','maya_preview_create','maya_apply','maya_preview_move',
            'maya_apply','maya_preview_material','maya_apply','maya_validate']
    successful=[p for p in parts if p.get('state',{}).get('status')=='completed']
    if not case:
        check([p['name'] for p in successful]==wanted,'T3_MISSING_OR_DUPLICATE_EXECUTION')
    plans=[p['state']['input']['steps'] for p in successful if p['name']=='maya_plan']
    check(plans,'MODEL_PLAN_MISSING')
    plan=plans[0]
    if not case:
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
                                                 thread=t3['threadId'],prompt=prompt))
    from forge_v1_verify import receipts
    principal=load(folder/'binding.json')['client_id']
    rows={rid:r for rid,r in receipts(session/'request-audit.jsonl').items()
          if r['request']['client_id']==principal}
    by_op=collections.Counter(r['request']['operation'] for r in rows.values())
    if case:
        from forge_t3_stability import check_case
        extra=check_case(case,folder,parts,rows)
        final=extra['objects'][0]
    else:
        extra={}
        check(by_op=={'scene.inspect':1,'model.preview':3,'model.apply':3,'object.validate':1}
              and all(r['state']=='COMPLETED' for r in rows.values()),'FORGE_RECEIPTS')
        final=next(r['result'] for r in rows.values() if r['request']['operation']=='object.validate')
        check(final['name']=='Forge_T3Cube' and final['xyz']==[2,0,0] and final['groups']==['P032_SG']
              and final['faces']==6 and final['assigned_faces']==6 and not final['findings'],'NATIVE_READBACK')
    elapsed=sum(w['elapsed_ms'] for w in windows)
    usages=[w['usage'] for w in windows if w['usage']]
    allowed={'maya_'+n for n in (EXTENDED if case else CATALOG)}
    if case and any('maya_preview_plane' in w['model_tools'] for w in windows):
        # The earlier bounded catalog exposed plane creation under its own function name.
        allowed.add('maya_preview_plane')
    check(all(set(w['model_tools'])<=allowed for w in windows),'TOOL_SCOPE')
    if case:
        for window in windows:
            if 'native_ollama' not in window:
                continue
            native=window['native_ollama']
            native_calls=native['upstream_message'].get('tool_calls',[])
            observed=[(c['function']['name'],c['function']['arguments']) for c in native_calls]
            check(observed==[(c['name'],json.loads(c['arguments'])) for c in window['calls']]
                  and all(not c.get('id') or c['id']==wire['id'] for c,wire in zip(native_calls,window['calls']))
                  and native['counts']['prompt_eval_count']==window['usage']['prompt_tokens']
                  and native['counts']['eval_count']==window['usage']['completion_tokens'],'NATIVE_MODEL_PROVENANCE')
        check(len(usages)==len(windows) and any(set(w['model_tools'])==allowed for w in windows),'USAGE_OR_CATALOG')
        check(load(folder/'loaded-model.json')['context_length']==16384,'MODEL_CONTEXT_DRIFT')
        measured=load(folder/'t3-shutdown.json')
        check(measured['tree_closed'] and measured['maya_health_after_t3'],'T3_SHUTDOWN')
        if (folder/'followup.json').is_file():
            follow=load(folder/'followup.json')
            check(follow['thread']==t3['threadId'] and any(kind=='user' and obj.get('text')==follow['message']
                  for kind,obj in messages),'FOLLOWUP_PROVENANCE')
            extra['read_only_followups']=1
        if (folder/'discovery-followup.json').is_file():
            correction=load(folder/'discovery-followup.json')
            check(correction['thread']==t3['threadId'] and any(kind=='user' and obj.get('text')==correction['message']
                  for kind,obj in messages),'DISCOVERY_FOLLOWUP_PROVENANCE')
            extra['discovery_followups']=1
    return dict(**extra,status='PASS',model=MODEL,model_sha256=MODEL_SHA,thread=t3['threadId'],reply=t3['reply'],plan=plan,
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
    cmd=[sys.executable,'-I','-B',str(Path(__file__).with_name('forge_t3_worker.py')),str(folder),str(port)]
    with grant_lifetime(session) as health, (folder/'t3-server.private.log').open('xb') as log:
        save_new(folder/'binding.json',dict(client_id=health['client_id'],context=health['context'],scope=health['scope']))
        server=subprocess.Popen(cmd,cwd=project,env=env,stdin=subprocess.PIPE,stdout=log,stderr=log,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        tree=None
        try:
            from code_mode_p032a_launch import Tree
            tree=Tree(server,memory_limit=4*1024**3,process_limit=24)
            server.stdin.write(b'FORGE_T3_JOB_READY\n')
            server.stdin.close()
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
            try:
                response=cli([*args,str(project),'-'],env=env,cwd=project,message=prompt,timeout=565,expect=False)
                first=json.loads(response.stdout) if response.returncode==0 else {}
                if ((folder/'stability-case.json').is_file() and first.get('status')=='completed'
                    and not (session/'request-audit.jsonl').exists()
                    and not any(load(p)['calls'] for p in folder.glob('model-*.json'))):
                    # This is a new user-facing correction in the same private thread. No previous tool
                    # call or native intent may exist. An uncertain write never enters this path.
                    save_new(folder/'discovery-first-turn.json',first)
                    message=('FORGE MCP подключён к отдельной Maya. Выполни запрос настоящими вызовами '
                             'предоставленных инструментов. Сначала запроси maya_health({}), затем прочитай '
                             'сцену. Справочная инструкция не является выполнением задания.')
                    save_new(folder/'discovery-followup.json',dict(message=message,thread=first['threadId']))
                    response=cli(['thread','send','--base-dir',env['T3CODE_HOME'],'--wait','--json',
                                  first['threadId'],'-'],env=env,cwd=project,message=message,timeout=400,expect=False)
                    first=json.loads(response.stdout) if response.returncode==0 else {}
                if ((folder/'stability-case.json').is_file() and first.get('status')=='completed'
                        and pending_validation(session,folder)):
                    save_new(folder/'first-turn.json',first)
                    # Only the model can issue the missing reads. Restrict the follow-up at both endpoints.
                    save_new(folder/'verify-only.json',dict(reason='MISSING_FINAL_READBACK',read_only=True))
                    lock=session/'client-intents'/health['client_id']/'t3-handles'/'verify-only'
                    save_new(lock,dict(read_only=True))
                    message=('В журнале не хватает итогового независимого чтения. Проверь созданные объекты '
                             'через maya_validate, используя их прежние object handles. Только чтение. '
                             'Сообщи наблюдаемые значения и ограничения.')
                    save_new(folder/'followup.json',dict(message=message,thread=first['threadId']))
                    response=cli(['thread','send','--base-dir',env['T3CODE_HOME'],'--wait','--json',
                                  first['threadId'],'-'],env=env,cwd=project,message=message,timeout=120,expect=False)
                (folder/'t3-cli-result.json').write_bytes(response.stdout)
                (folder/'t3-cli-error.log').write_bytes(response.stderr)
            finally:
                save_new(folder/'wall.json',dict(ms=round((time.monotonic()-t)*1000)))
            check(response.returncode==0,'T3_THREAD_EXIT_'+str(response.returncode))
            print(json.dumps({'t3_thread_exit':0,'elapsed_s':round(time.monotonic()-t,2)}))
        finally:
            if not server.stdin.closed:
                server.stdin.close()
            if tree:
                tree.close()  # Terminate this owned job and confirm its active-process count reaches zero.
            server.wait(timeout=12)
            from maya_toolkit.code_mode.v1.client import SessionClient
            save_new(folder/'t3-shutdown.json',dict(tree_closed=bool(tree),worker_exit=server.returncode,
                                                    maya_health_after_t3=SessionClient(session).health()['scope']=='DISPOSABLE_SCENE'))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('session',type=Path)
    args=p.parse_args()
    run(args.session.resolve())
