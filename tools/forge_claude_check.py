"""Read-only Claude Code trial in an existing private fixture, using local Ollama."""
import json
import os
import subprocess
import sys
import uuid

from forge_client_builds import CANDIDATE, OLLAMA_VERSIONS, builds, inspect_build
from forge_owner_acceptance import check, check_closure, load
from forge_t3 import MODEL, capabilities
from forge_v1_verify import receipts
from maya_toolkit.code_mode.v1.client import SessionClient
from maya_toolkit.code_mode.v1.install import save_new
from maya_toolkit.code_mode.v1.mcp import DEFINITIONS
from maya_toolkit.code_mode.v1.operator import submit


def run(session,profile=CANDIDATE):
    check(not (session/'codex-grant.private').exists() and not (session/'request-audit.jsonl').exists(),
          'FRESH_UNGRANTED_SESSION_REQUIRED')
    work = session / 'claude-trial'
    work.mkdir()
    project = work / 'project'
    config = work / 'config'
    project.mkdir()
    config.mkdir()
    selected = builds(profile)
    exe, pin = selected['claude']
    allowed = ['forge_health', 'forge_inspect', 'forge_status']
    prefix = 'mcp__forge__'
    env = {k:v for k,v in os.environ.items() if k.upper() in {
        'SYSTEMROOT','WINDIR','SYSTEMDRIVE','COMSPEC','PATH','PATHEXT','TEMP','TMP','USERPROFILE',
        'PROGRAMFILES','PROGRAMFILES(X86)','LOCALAPPDATA','APPDATA'}}
    env.update(CLAUDE_CONFIG_DIR=str(config), ANTHROPIC_BASE_URL='http://127.0.0.1:11434',
               ANTHROPIC_API_KEY='local-ollama', CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC='1',
               DISABLE_AUTOUPDATER='1', NO_PROXY='127.0.0.1,localhost',
               HTTP_PROXY='http://127.0.0.1:1', HTTPS_PROXY='http://127.0.0.1:1')
    entry = session / 'profile/forge-v1/releases/1.0.0/scripts/maya_toolkit/code_mode/v1/mcp.py'
    save_new(work/'mcp.json', dict(mcpServers={'forge': dict(command=sys.executable,
             args=['-I','-B',str(entry),str(session),'serve'])}))
    rid = str(uuid.uuid4())

    def ask(label, prompt):
        cmd = [str(exe), '--bare', '-p', '--strict-mcp-config', '--mcp-config', str(work/'mcp.json'),
               '--model', MODEL, '--permission-mode', 'dontAsk', '--tools', '',
               '--allowedTools', ','.join(prefix+n for n in allowed),
               '--disallowedTools', ','.join(prefix+n for n in sorted(set(DEFINITIONS)-set(allowed))),
               '--no-session-persistence', '--output-format', 'stream-json', '--verbose',
               '--system-prompt', 'Use the requested read-only Maya tools, then stop.', '--', prompt]
        with (work/(label+'.private.jsonl')).open('xb') as output, (work/(label+'.private.log')).open('xb') as log:
            done = subprocess.run(cmd, env=env, cwd=project, stdin=subprocess.DEVNULL,
                                  stdout=output, stderr=log, timeout=180, creationflags=subprocess.CREATE_NO_WINDOW)
        check(done.returncode==0, 'CLAUDE_EXIT_'+str(done.returncode))
        events = [json.loads(line) for line in (work/(label+'.private.jsonl')).read_bytes().splitlines() if line]
        calls, results = {}, {}
        for event in events:
            for part in event.get('message',{}).get('content',[]):
                if not isinstance(part,dict):
                    continue
                if part.get('type')=='tool_use':
                    check(part['name'] in {prefix+n for n in allowed}, 'CLAUDE_TOOL_SCOPE')
                    calls[part['id']] = part['name']
                if part.get('type')=='tool_result':
                    check(not part.get('is_error'), 'CLAUDE_TOOL_ERROR')
                    content = part['content']
                    results[part['tool_use_id']] = json.loads(content if isinstance(content,str) else content[0]['text'])
        check(set(calls)==set(results) and events[-1].get('type')=='result'
              and not events[-1].get('is_error'), 'CLAUDE_RESULTS')
        return [(name,results[k]) for k,name in calls.items()]

    try:
        check(all(inspect_build(*selected[name])['status']=='MATCH' for name in ('claude','ollama')),
              'CLAUDE_OR_OLLAMA_PIN')
        model = capabilities()
        check(model['version']==OLLAMA_VERSIONS[profile], 'OLLAMA_SERVICE_VERSION_CHANGED')
        version = subprocess.check_output([str(exe),'--version'],env=env,cwd=project,timeout=10).decode().strip()
        check(submit(session,'grant-inspect')['state']=='DONE','READ_GRANT')
        health = SessionClient(session).health()
        first = ask('inspect', 'Call forge_health once, then forge_inspect once with section summary, offset 0, '
                    'limit 1 and request_id '+rid+'. Use these exact arguments. Report the polygon count.')
        check([n for n,_ in first]==[prefix+'forge_health',prefix+'forge_inspect'], 'CLAUDE_INSPECT_SEQUENCE')
        seen, read = first[0][1],first[1][1]
        check(seen['client_id']==health['client_id'] and seen['operations']==['scene.inspect'] and
              read['request_id']==rid and read['state']=='COMPLETED','CLAUDE_READ_RECEIPT')
        second = ask('reconnect', 'Call only forge_status with request_id '+rid+' and report the state.')
        check(second==[(prefix+'forge_status',read)], 'CLAUDE_RECONNECT_RECEIPT')
        rows = receipts(session/'request-audit.jsonl')
        check(set(rows)=={rid} and rows[rid]['request']['operation']=='scene.inspect' and
              rows[rid]['result']==read['result'], 'CLAUDE_NATIVE_READ')
        events = [json.loads(line) for line in (session/'ui-events.jsonl').read_bytes().splitlines()]
        native = [e for e in events if e['event']=='v1_dispatch']
        check(len(native)==1 and native[0]['request_id']==rid and native[0]['main_thread'],'CLAUDE_NATIVE_DISPATCH')
        proof = dict(client=version, sha256=pin, model=model, calls=[n for n,_ in first+second],
                     scope=seen['operations'], receipt=rid, native_reads=1, processes=2)
    finally:
        check(submit(session,'stop')['state']=='DONE', 'STOP_UNCONFIRMED')
    proof.update(check_closure(session),status='PASS')
    save_new(session/'claude-acceptance.json',proof)
    print(json.dumps(proof))
