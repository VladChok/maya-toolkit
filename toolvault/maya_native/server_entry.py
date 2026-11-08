"""Isolated owned child. Existing read API and Registry content remain read-only."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import socket
import sys
import threading
from http.server import ThreadingHTTPServer
from socketserver import TCPServer

# -I deliberately excludes script-directory imports; add only this fixed root.
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from toolvault.backend import read_api
from toolvault.core.generation_store import GenerationStore
from toolvault.maya_native.identity import READY_MARKER


class ExclusiveServer(ThreadingHTTPServer):
    allow_reuse_address = False
    allow_reuse_port = False
    daemon_threads = True

    def __init__(self, *args, **kwargs):
        self._slots = threading.BoundedSemaphore(16)
        super().__init__(*args, **kwargs)

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        # HTTPServer.server_bind calls getfqdn/gethostbyaddr. A numeric-only
        # loopback server needs no DNS, including reverse lookups.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(2)
        return connection, address

    def process_request(self, request, address):
        if not self._slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self._slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self._slots.release()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--store-root", type=Path, required=True)
    parser.add_argument("--store-id", required=True)
    args = parser.parse_args()
    nonce_line = sys.stdin.buffer.readline(34)
    if not re.fullmatch(rb"[0-9a-f]{32}\n", nonce_line):
        return 2
    # Replacement is confined to this child, before construction and listening.
    read_api.ThreadingHTTPServer = ExclusiveServer
    server = make_owned_server(args.store_root, args.store_id)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, name="toolvault-native-http")
    try:
        ready = {"v": 1, "nonce": nonce_line.decode("ascii").strip(), "pid": os.getpid(),
                 "port": server.server_port, "api": "0.1"}
        sys.stdout.buffer.write(READY_MARKER + json.dumps(ready, separators=(",", ":")).encode("ascii") + b"\n")
        sys.stdout.buffer.flush()
        thread.start()
        # No control payload is executed. EOF is the parent's lifetime signal.
        while sys.stdin.buffer.read(4096):
            pass
    finally:
        if thread.ident is not None:
            server.shutdown()
            thread.join(3)
        server.server_close()
    return 0


def make_owned_server(root, store_id):
    store = GenerationStore.open(root, store_id)
    return read_api.make_server(0, provider="registry", registry_store=store)


if __name__ == "__main__":
    try:
        result = main()
    except Exception:
        # Never echo paths/store identifiers/tracebacks into the Maya UI.
        sys.stderr.write("ToolVault native child failed\n")
        result = 1
    raise SystemExit(result)
