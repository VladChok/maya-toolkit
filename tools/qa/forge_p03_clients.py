"""Read-only smoke trials with actual pinned clients and the installed pilot's own configuration."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import time
import uuid
from contextlib import closing

from forge_client_builds import STABILITY,builds
from forge_installation import check,read
from forge_t3 import MODEL,drive,private_env
from forge_v1_verify import receipts
from maya_toolkit.code_mode.v1.client import SessionClient


def native_receipt(folder,rid):
    ledger=receipts(folder/'request-audit.jsonl')
    row=ledger[rid]
    check(row['state']=='COMPLETED' and row['request']['operation']=='scene.inspect','SMOKE_NATIVE_READ')
    sequence=[json.loads(l) for l in (folder/'ui-events.jsonl').read_bytes().splitlines()]
    calls=[e for e in sequence if e['event']=='v1_dispatch' and e['request_id']==rid]
    check(len(calls)==1 and calls[0]['main_thread'],'SMOKE_DISPATCH')
    check(read(folder/('inspect-'+rid+'-before.json'))==read(folder/('inspect-'+rid+'-after.json')),'SMOKE_SNAPSHOT')
    return dict(receipt=rid,state=row['state'],native_reads=1,main_thread=True)


def claude(config,out,native):
    out.mkdir()
    project=out/'project'; project.mkdir()
    home=out/'profile'; home.mkdir()
    entry=out/'mcp.json'
    entry.write_text(json.dumps({'mcpServers':{'forge':config}}),encoding='utf8')
    exe,pin=builds(STABILITY)['claude']
    env={k:v for k,v in os.environ.items() if k.upper() in {'SYSTEMROOT','WINDIR','SYSTEMDRIVE','COMSPEC','PATH',
        'PATHEXT','TEMP','TMP','USERPROFILE','PROGRAMFILES','PROGRAMFILES(X86)','LOCALAPPDATA','APPDATA'}}
    env.update(CLAUDE_CONFIG_DIR=str(home),ANTHROPIC_BASE_URL='http://127.0.0.1:11434',ANTHROPIC_API_KEY='local-ollama',
               CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC='1',DISABLE_AUTOUPDATER='1',NO_PROXY='127.0.0.1,localhost',
               HTTP_PROXY='http://127.0.0.1:1',HTTPS_PROXY='http://127.0.0.1:1')
    rid=str(uuid.uuid4())
    tool='mcp__forge__forge_inspect'
    prompt=f'Call forge_health once, then forge_inspect once with section summary, offset 0, limit 1 and request_id {rid}. Use these exact arguments. Report the polygon count.'
    args=[str(exe),'--bare','-p','--strict-mcp-config','--mcp-config',str(entry),'--model',MODEL,'--permission-mode',
          'dontAsk','--tools','','--allowedTools','mcp__forge__forge_health,'+tool,'--no-session-persistence','--output-format','stream-json',
          '--verbose','--system-prompt','Perform the requested read-only FORGE inspection.','--',prompt]
    with (out/'stream.private').open('xb') as stream,(out/'stderr.private').open('xb') as diag:
        run=subprocess.run(args,cwd=project,env=env,stdout=stream,stderr=diag,timeout=300,creationflags=subprocess.CREATE_NO_WINDOW)
    check(run.returncode==0,'CLAUDE_EXIT_'+str(run.returncode))
    events=[json.loads(l) for l in (out/'stream.private').read_bytes().splitlines() if l]
    check(events[-1]['type']=='result' and not events[-1].get('is_error'),'CLAUDE_TURN')
    blocks=[part for event in events for part in event.get('message',{}).get('content',[]) if isinstance(part,dict)]
    called=[r for r in blocks if r.get('type')=='tool_use']
    check([v['name'] for v in called]==['mcp__forge__forge_health',tool] and called[1]['input']['request_id']==rid,'CLAUDE_TOOL')
    result=next(r for r in blocks if r.get('type')=='tool_result' and r['tool_use_id']==called[1]['id'])
    check(not result.get('is_error'),'CLAUDE_TOOL_RESULT')
    return dict(client='Claude Code',exe_sha256=pin,model=MODEL,**native_receipt(native,rid))


def t3_tools(db):
    # OpenCode has already exited. Windows may still be releasing the private
    # WAL and shared-memory files. Retry only a read of the closed client's log.
    deadline=time.monotonic()+12
    while True:
        try:
            with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as conn:
                return [p for (raw,) in conn.execute("select data from session_message where type='assistant'")
                        for p in json.loads(raw).get('content',[]) if p.get('type')=='tool']
        except sqlite3.OperationalError as exc:
            if (getattr(exc,'sqlite_errorcode',0)&255) not in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED,sqlite3.SQLITE_IOERR) or time.monotonic()>=deadline:
                raise
            time.sleep(.25)


def t3(server,out,native):
    out.mkdir()
    env=private_env(out)
    project=out/'t3-project';project.mkdir()
    rid=str(uuid.uuid4())
    tool='forge_forge_inspect'
    cfg={'providers':{'ollama':{'settings':{'baseURL':'http://127.0.0.1:11434/v1'}}},
         'mcp':{'servers':{'forge':{'type':'local','command':[server['command'],*server['args']],'codemode':False}}},
         'agents':{'build':{'permissions':[{'action':'*','resource':'*','effect':'deny'},
                                            {'action':tool,'resource':'*','effect':'allow'}]}}}
    (project/'opencode.jsonc').write_text(json.dumps(cfg),encoding='utf8')
    (project/'AGENTS.md').write_text('Use only the requested read-only FORGE inspection tool. An actual result is required.',encoding='utf8')
    provider={'provider':{'ollama':{'npm':'@ai-sdk/openai-compatible','name':'Ollama',
              'options':{'baseURL':'http://127.0.0.1:11434/v1'},
              'models':{MODEL:{'name':MODEL,'limit':{'context':16384,'output':4096},'tool_call':True}}}}}
    (Path(env['OPENCODE_CONFIG_DIR'])/'opencode.json').write_text(json.dumps(provider),encoding='utf8')
    prompt=f'Call {tool} exactly once using request_id {rid}, section summary, offset 0 and limit 1. Report its state.'
    health=SessionClient(native).health()
    drive(out,project,env,native,prompt,read_binding=health)
    reply=read(out/'t3-cli-result.json')
    check(reply['status']=='completed' and reply.get('reply'),'T3_TURN')
    db=out/'t3-private/data/opencode/opencode.db'
    parts=t3_tools(db)
    check(len(parts)==1 and parts[0]['name']==tool and parts[0]['state']['status']=='completed' and
          parts[0]['state']['input']['request_id']==rid,'T3_TOOL_RESULT')
    check(read(out/'t3-shutdown.json')['tree_closed'],'T3_SHUTDOWN')
    return dict(client='T3 CLI / OpenCode',model=MODEL,thread=reply['threadId'],**native_receipt(native,rid))
