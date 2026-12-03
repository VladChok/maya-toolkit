import hashlib
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time

CODEX = Path(os.environ.get('LOCALAPPDATA',''))/'OpenAI/Codex/bin/9e1da79431da526b/codex.exe'
CODEX_SHA = '83f5c2dd2ac2902e0d96ba5d8ccdd27d513f57df4a9ab73e06a5a518028e9a2f'


class CodexClient:
    """Private Codex profile and stdio only. A finite list of app-server commands."""
    methods = ('initialize','thread/start','mcpServerStatus/list','mcpServer/tool/call')

    def __init__(self, folder, entry, *, build=(CODEX, CODEX_SHA), stdio_args=None):
        executable, self.binary_sha256 = build
        with executable.open('rb') as stream:
            actual = hashlib.file_digest(stream, 'sha256').hexdigest()
        if actual != self.binary_sha256:
            raise RuntimeError('CODEX_BINARY_CHANGED')
        self.home = folder/'codex-profile'
        self.home.mkdir()
        settings = ('model = "forge-offline"\nmodel_provider = "forge_offline"\n'
                    '[projects.'+json.dumps(str(folder))+']\ntrust_level = "trusted"\n'
                    '[model_providers.forge_offline]\nname = "offline"\nbase_url = "http://127.0.0.1:1/v1"\n'
                    'wire_api = "responses"\n[analytics]\nenabled = false\n[feedback]\nenabled = false\n'
                    '[mcp_servers.forge_qa]\ncommand = '+json.dumps(sys.executable)+'\nargs = '+
                    json.dumps(stdio_args if stdio_args is not None else ['-I','-B',str(entry),str(folder),'serve'])+
                    '\nstartup_timeout_sec = 30\ntool_timeout_sec = 30\n')
        (self.home/'config.toml').write_text(settings, encoding='utf8')
        env = {k:v for k,v in os.environ.items() if k.upper() in
               ('SYSTEMROOT','WINDIR','SYSTEMDRIVE','COMSPEC','PATH','PATHEXT','LOCALAPPDATA','USERPROFILE','TEMP','TMP')}
        env['CODEX_HOME'] = str(self.home)
        env['HTTP_PROXY'] = env['HTTPS_PROXY'] = 'http://127.0.0.1:1'
        env['NO_PROXY'] = 'localhost,127.0.0.1'
        self.version = subprocess.check_output([str(executable),'--version'],env=env,timeout=8).decode().strip()
        self.inbox = queue.Queue()
        self.notifications = {}
        self.serial = 0
        self.proc = subprocess.Popen([str(executable),'app-server','--listen','stdio://'],stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env,cwd=folder,creationflags=subprocess.CREATE_NO_WINDOW)
        self.worker = threading.Thread(target=self._read,daemon=True)
        self.worker.start()

    def _read(self):
        try:
            for line in self.proc.stdout:
                self.inbox.put(json.loads(line))
        finally:
            self.inbox.put(None)

    def write(self, message):
        self.proc.stdin.write(json.dumps(message,separators=(',',':')).encode()+b'\n')
        self.proc.stdin.flush()

    def rpc(self, method, params):
        if method not in self.methods:
            raise ValueError('OUTSIDE_OFFLINE_PROTOCOL')
        self.serial += 1
        ident = self.serial
        self.write(dict(method=method,id=ident,params=params))
        end = time.monotonic()+45
        while True:
            msg = self.inbox.get(timeout=max(.01,end-time.monotonic()))
            if msg is None:
                raise RuntimeError('CODEX_PROCESS_EOF')
            if 'method' in msg:
                name = msg['method']
                self.notifications[name] = self.notifications.get(name,0)+1
                if 'id' in msg:
                    self.write(dict(id=msg['id'],error=dict(code=-32601,message='Unavailable in offline QA')))
                continue
            if msg.get('id') != ident or 'error' in msg:
                reason = msg.get('error',{}).get('message','ID')
                raise RuntimeError('CODEX_'+method+': '+str(reason)[:420])
            return msg['result']

    def connect(self, folder, required_tools=('forge_p02_execute', 'p02_qa_step')):
        self.rpc('initialize', dict(clientInfo=dict(name='forge_qa',version='1'),capabilities=dict(experimentalApi=True)))
        self.write(dict(method='initialized'))
        result = self.rpc('thread/start',dict(cwd=str(folder),ephemeral=True,approvalPolicy='never',sandbox='read-only',
            model='forge-offline',modelProvider='forge_offline'))
        self.thread = result['thread']['id']
        deadline = time.monotonic()+32
        while True:
            inventory = self.rpc('mcpServerStatus/list',dict(threadId=self.thread,serverName='forge_qa',detail='full'))
            servers = [v for v in inventory['data'] if v['name']=='forge_qa']
            tools = servers[0]['tools'] if servers else {}
            if set(required_tools).issubset(tools):
                return list(tools.values())
            if time.monotonic() >= deadline:
                info = [(s['name'],s.get('runtimeStatus'),s.get('toolsError')) for s in servers]
                raise RuntimeError('CODEX_TOOL_DISCOVERY_'+str(info)[:330])
            time.sleep(.25)

    def call(self, args):
        reply = self.rpc('mcpServer/tool/call', dict(threadId=self.thread,server='forge_qa',tool=args['name'],
                                                     arguments=args['arguments']))
        if reply.get('isError') or not reply.get('content'):
            raise RuntimeError('CODEX_TOOL_FAILED')
        return reply['content'][0]['text']

    def close(self):
        self.proc.stdin.close()
        try:
            self.proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            self.proc.wait(timeout=8)
        self.worker.join(timeout=2)
        self.proc.stdout.close()
