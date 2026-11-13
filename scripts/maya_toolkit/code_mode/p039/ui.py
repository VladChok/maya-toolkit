import hashlib
import json
import os
from pathlib import Path
import subprocess

from ..p033.ui import schedule
from ..p035.stdio_ui import PYTHON, PYTHON_PIN
from ..p035.ui import BenchHost
from ..p036.ui import RegisteredHost


class CodexHost(RegisteredHost,BenchHost):
    def client_work(self):
        if hashlib.sha256(PYTHON.read_bytes()).hexdigest()!=PYTHON_PIN:
            raise RuntimeError('PINNED_EXTERNAL_RUNTIME_REQUIRED')
        client = self.clients[0]
        # Extend only the benchmark fixture grant's lifetime using a fresh
        # host-issued principal, scoped to the one required native read.
        self.authority.revoke(client.principal.client_id)
        key, proof = self.directory.enroll()
        secret, owner = self.authority.issue(key,['geometry.inspect'],ttl=300,credential=proof)
        client = type(client)(self.service,client.origin,client.token,secret,owner)
        self.clients[0] = client
        cfg = dict(port=client.port,origin=client.origin,token=client.token,ticket=secret,
                   principal=vars(owner),baseline=client.context().wire())
        env = dict(os.environ)
        env.pop('PYTHONHOME',None)
        env.pop('PYTHONPATH',None)
        cmd = [str(PYTHON),'-I','-B',str(Path(__file__).with_name('bench.py')),str(self.out)]
        with (self.out/'codex-driver.log').open('xb') as diag:
            result = subprocess.run(cmd,input=json.dumps(cfg).encode()+b'\n',stdout=subprocess.PIPE,stderr=diag,
                cwd=self.out/'workspace',env=env,timeout=155,creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode or result.stdout.strip()!=b'CODEX_NATIVE_PASS':
            raise RuntimeError('CODEX_TEST_CLIENT_FAILED')
        self.checks = json.loads((self.out/'stdio-samples.json').read_bytes())

    def start_requests(self):
        super().start_requests()
        if self.phase == 'WIRE':
            import time
            self.deadline = time.monotonic()+165

    def verify_work(self):
        BenchHost.verify_work(self)


def start(request):
    schedule(request,CodexHost)
