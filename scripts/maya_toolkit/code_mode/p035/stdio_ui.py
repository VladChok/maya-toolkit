"""Actual newline-delimited MCP over pipes, with the owned P04 server in Maya."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

from ..core import Fault
from ..p033.ui import schedule
from .ui import BenchHost

PYTHON = Path(os.environ["LOCALAPPDATA"])/"Programs/Python/Python313/python.exe"
PYTHON_PIN = "85b71d8c6ec1905935f74be0c9869aae198d00e98f39df699ec66f9c5a84cecd"


class StdioHost(BenchHost):
    def client_work(self):
        if hashlib.sha256(PYTHON.read_bytes()).hexdigest() != PYTHON_PIN:
            raise RuntimeError("PINNED_EXTERNAL_MCP_RUNTIME_REQUIRED")
        owner = self.clients[0]
        handshake = dict(port=owner.port, origin=owner.origin, token=owner.token, ticket=owner.ticket,
                         principal=vars(owner.principal), baseline=owner.context().wire())
        env = dict(os.environ)
        env.pop("PYTHONHOME",None)
        env.pop("PYTHONPATH",None)
        runner = Path(__file__).with_name("stdio_runner.py")
        proc = subprocess.run([str(PYTHON), "-I", "-B", str(runner), str(self.out)],
            input=json.dumps(handshake).encode()+b"\n", capture_output=True, timeout=90, env=env,
            creationflags=subprocess.CREATE_NO_WINDOW, cwd=self.out/"workspace")
        if proc.returncode or proc.stdout.strip()!=b"STDIO_NATIVE_PASS":
            # Never include the private bootstrap or server stderr in an RPC reply.
            raise RuntimeError("STDIO_DRIVER_FAILED_"+str(proc.returncode))
        self.checks = json.loads((self.out/"stdio-samples.json").read_text())


def start(request):
    schedule(request, StdioHost)
