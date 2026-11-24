"""Own the vendor SDK in a process separate from the Maya event loop."""
import csv
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time


class LinkWorker:
    def __init__(self, exe):
        self.exe = Path(exe)
        sys.path.insert(0, str(self.exe.parent / "RizomUVLink"))
        from RizomUVLink import CRizomUVLink
        self.client_type = CRizomUVLink
        self.client = None
        self.process = None
        self.port = None
        self.pid = None

    def windows_output(self, *args):
        return subprocess.check_output(args, timeout=4, creationflags=subprocess.CREATE_NO_WINDOW,
                                       text=True, errors="replace")

    def existing(self):
        if os.name != "nt" or os.environ.get("RIZOM_P11_ISOLATED") == "1":
            return None
        rows = csv.reader(self.windows_output("tasklist.exe", "/FI", f"IMAGENAME eq {self.exe.name}",
                                               "/FO", "CSV", "/NH").splitlines())
        pids = {int(row[1]) for row in rows if len(row) > 1 and row[0].casefold() == self.exe.name.casefold()}
        if not pids:
            return None
        if len(pids) != 1:
            raise RuntimeError("Multiple RizomUV windows are running. Leave one Link-enabled instance open.")
        pid, = pids
        ports = set()
        for line in self.windows_output("netstat.exe", "-ano", "-p", "tcp").splitlines():
            fields = line.split()
            if len(fields) < 5 or fields[0] != "TCP" or fields[-1] != str(pid):
                continue
            endpoint, remote = fields[1:3]
            host, _, port = endpoint.rpartition(":")
            if host == "127.0.0.1" and remote == "0.0.0.0:0" and port.isdigit():
                ports.add(int(port))
        if len(ports) != 1:
            raise RuntimeError("The open RizomUV has no unambiguous Link port. Save its UVs before restarting it from Bridge.")
        return pid, ports.pop()

    @staticmethod
    def listening(port):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.15):
                return True
        except OSError:
            return False

    def ensure(self):
        if self.client is not None and self.listening(self.port):
            try:
                version = self.client.RizomUVVersion()
                return dict(version=version, port=self.port, pid=self.pid, existing=True)
            except Exception:
                self.client = None

        deadline = time.monotonic() + 13
        reused = True
        if self.process is not None and self.process.poll() is None:
            self.pid = self.process.pid
        else:
            active = self.existing()
            if active is not None:
                self.pid, self.port = active
            else:
                reused = False
                with socket.socket() as lease:
                    lease.bind(("127.0.0.1", 0))
                    self.port = lease.getsockname()[1]
                self.process = subprocess.Popen(
                    [str(self.exe), "-id", str(self.port)], cwd=self.exe.parent,
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.pid = self.process.pid

        while not self.listening(self.port):
            if self.process is not None and self.process.poll() is not None and self.process.pid == self.pid:
                raise RuntimeError("RizomUV closed before Link became ready.")
            if time.monotonic() >= deadline:
                raise TimeoutError("RizomUV did not open its Link port.")
            time.sleep(0.15)
        self.client = self.client_type()
        try:
            self.client.Connect(self.port)
            version = self.client.RizomUVVersion()
        except Exception:
            self.client = None
            raise
        return dict(version=version, port=self.port, pid=self.pid, existing=reused)

    def load(self, path, expected, pack=None):
        if self.client is None:
            raise RuntimeError("Link is disconnected. Run RizomUV again before Export.")
        try:
            reply = self.client.Load({"File.Path": path, "File.XYZUVW": True, "File.UVWProps": True,
                                      "File.ImportGroups": True, "__Focus": True})
            self.check_reply("ZomLoad", reply)
            faces = self.client.Save({"Data": True})["Data"]["PolySizes"]
            if sorted(faces) != expected:
                raise RuntimeError("RizomUV loaded unexpected topology. Import remains disabled.")
            if pack is not None:
                if pack["uv_set"]:
                    self.check_reply("ZomUvset", self.client.Uvset({"Mode": "SetCurrent", "Name": pack["uv_set"]}))
                self.check_reply("ZomPack", self.client.Pack(pack["options"]))
                self.check_reply("ZomSave", self.client.Save({"File.Path": path,
                                                              "File.XYZUVW": True, "File.UVWProps": True}))
        except Exception:
            self.client = None
            raise
        return dict(faces=len(faces), pid=self.pid, port=self.port)


    @staticmethod
    def check_reply(operation, reply):
        if reply is None:
            return
        if not isinstance(reply, dict):
            raise RuntimeError(f"{operation} returned an unexpected response: {reply!r}")
        if "Error" in reply:
            error = reply["Error"]
            if not isinstance(error, dict):
                raise RuntimeError(f"{operation} rejected: {error}")
            message = error.get("Msg", "Unknown RizomUV error")
            rows = error.get("Topo3D", {}).get("Errors", {})
            details = [row.get("CustomMsg", "").strip() for row in rows.values() if row.get("Fatal")]
            reason = " | ".join(dict.fromkeys(detail for detail in details if detail))
            raise RuntimeError(f"{operation} rejected: {message}" + (f" ({reason})" if reason else ""))


def main():
    worker = LinkWorker(sys.argv[1])
    for line in sys.stdin:
        try:
            request = json.loads(line)
            if request["op"] == "ensure":
                data = worker.ensure()
            elif request["op"] == "load":
                data = worker.load(request["path"], request["expected"], request.get("pack"))
            else:
                raise ValueError("Unsupported Link operation")
            message = {"ok": True, "data": data}
        except Exception as error:
            message = {"ok": False, "error": str(error)}
        print(json.dumps(message), flush=True)


if __name__ == "__main__":
    main()
