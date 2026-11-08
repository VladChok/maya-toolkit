"""EXP-01 T1/T2: fake browser, synthetic stores, real owned OS children.

Windows-specific proof is not claimed on Linux: explicit unsupported behavior
is checked there instead. No Maya or mayapy runtime is executed.
"""
import ast
import ctypes
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock

from toolvault.maya_native import identity, jobguard
from toolvault.maya_native.launcher import (
    LauncherConfig, LaunchStatus as L, NativeLauncherAdapter, State, minimal_environment,
)
from toolvault.core.generation_store import GenerationStore
from tests.test_toolvault_generation_store import synthetic_batch

ROOT = Path(__file__).resolve().parents[1]


def owned_script(code, **kwargs):
    return jobguard.spawn_owned([sys.executable, "-I", "-B", "-X", "utf8", "-c", code], **kwargs)


def request(port, method="GET", path="/api/v1/health"):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        connection.request(method, path, headers={"Connection": "close"})
        reply = connection.getresponse()
        return reply.status, reply.read()
    finally:
        connection.close()


class NativeLauncherTests(unittest.TestCase):
    def setUp(self):
        self.store = GenerationStore.create()
        self.addCleanup(self.remove_store)
        self.store.ingest(synthetic_batch())
        self.opened = []
        self.adapters = []

    def remove_store(self):
        root = self.store.root.resolve()
        self.assertEqual(root.parent, Path(tempfile.gettempdir()).resolve())
        self.assertTrue(root.name.startswith("toolvault-private-"))
        shutil.rmtree(root)

    def adapter(self, **kwargs):
        config = kwargs.pop("config", LauncherConfig(ROOT, self.store.root, self.store.store_id))
        adapter = NativeLauncherAdapter(config, test_interpreter=sys.executable,
                    opener=kwargs.pop("opener", lambda url: self.opened.append(url) or True), **kwargs)
        self.addCleanup(self.check_cleanup, adapter)  # before any spawn
        self.adapters.append(adapter)
        return adapter

    def check_cleanup(self, adapter):
        child, port = adapter._child, adapter._port
        result = adapter.close_catalog()
        self.assertEqual(result.status, L.CLOSED)
        if child is not None:
            self.assertIsNotNone(child.poll())
            for pipe in (child.stdin, child.stdout, child.stderr):
                self.assertTrue(pipe.closed)
            if os.name == "nt":
                self.assertIsNone(child.handle)
        if port is not None:
            with socket.socket() as connection:
                connection.settimeout(0.5)
                self.assertNotEqual(connection.connect_ex(("127.0.0.1", port)), 0)
        self.assertFalse(adapter._threads)

    def test_n1_real_identity_and_job_before_execution(self):
        observations = []
        def before_resume(child, guard):
            self.assertTrue(child.suspended)
            self.assertTrue(guard.contains(child))
            self.assertIsNone(child.poll())
            # Primary thread has not executed Python, so no READY bytes exist.
            available = ctypes.c_ulong()
            import msvcrt
            peek = ctypes.WinDLL("kernel32", use_last_error=True).PeekNamedPipe
            peek.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p,
                             ctypes.POINTER(ctypes.c_ulong), ctypes.c_void_p]
            peek.restype = ctypes.c_int
            self.assertTrue(peek(msvcrt.get_osfhandle(child.stdout.fileno()), None, 0, None, ctypes.byref(available), None))
            self.assertEqual(available.value, 0)
            observations.append("job-member-and-suspended-before-resume")
        def spawn(argv, **kwargs):
            return jobguard.spawn_owned(argv, before_resume=before_resume, **kwargs)
        adapter = self.adapter(spawn=spawn)
        result = adapter.open_catalog()
        self.assertEqual(result.status, L.READY)
        self.assertEqual(self.opened, [result.url])
        self.assertEqual(adapter.state, State.READY)
        self.assertEqual(result.url, f"http://127.0.0.1:{adapter._port}/")
        owner = identity.verify_listener(adapter._port, result.pid)
        self.assertEqual(owner.pid, result.pid)
        self.assertEqual(request(adapter._port)[0], 200)
        self.assertEqual(request(adapter._port, path="/")[1], (ROOT / "toolvault/ui/registry.html").read_bytes())
        guard = adapter._guard
        if os.name == "nt":
            self.assertEqual(observations, ["job-member-and-suspended-before-resume"])
            self.assertTrue(guard.supported)
        else:
            self.assertFalse(guard.supported)
            self.assertFalse(guard.contains(adapter._child))
        print("NATIVE-SECURITY", json.dumps({"proof": "N-1", "os": sys.platform,
              "job": observations or ["unsupported-on-this-platform"], "pid": result.pid, "port": adapter._port,
              "listener": owner.address, "health": 200, "static": "exact-bytes"}))

    def test_n2_missing_configuration_does_not_spawn(self):
        spawn = mock.Mock(side_effect=AssertionError("must not spawn"))
        adapter = self.adapter(config=LauncherConfig(None, None, None), spawn=spawn)
        self.assertEqual(adapter.open_catalog().status, L.NOT_CONFIGURED)
        spawn.assert_not_called()
        self.assertFalse(self.opened)

    def test_n2_invalid_configuration(self):
        for config in (LauncherConfig(ROOT, self.store.root, "bad"),
                       LauncherConfig(ROOT / "absent", self.store.root, self.store.store_id),
                       LauncherConfig(ROOT, Path.cwd(), self.store.store_id)):
            with self.subTest(config="redacted"):
                adapter = self.adapter(config=config)
                self.assertEqual(adapter.open_catalog().status, L.CONFIG_INVALID)
                self.assertFalse(self.opened)

    def test_n2_invalid_store_identity_exits_before_ready(self):
        adapter = self.adapter(config=LauncherConfig(ROOT, self.store.root, "store-" + "0" * 32))
        self.assertEqual(adapter.open_catalog().status, L.START_FAILED)
        self.assertFalse(self.opened)
        self.assertIsNone(adapter._child)

    def test_n2_real_child_exit_before_ready(self):
        adapter = self.adapter(spawn=lambda argv, **kw: owned_script("raise SystemExit(9)", **kw))
        self.assertEqual(adapter.open_catalog().status, L.START_FAILED)
        self.assertFalse(self.opened)

    def test_n2_real_ready_timeout_cleanup(self):
        children = []
        def spawn(argv, **kwargs):
            child = owned_script("import sys, threading; sys.stdin.buffer.readline(); threading.Event().wait()", **kwargs)
            children.append(child)
            return child
        adapter = self.adapter(spawn=spawn, ready_timeout=0.25)
        self.assertEqual(adapter.open_catalog().status, L.READY_TIMEOUT)
        self.assertIsNotNone(children[0].poll())
        self.assertFalse(self.opened)

    def test_n2_registry_health_503_no_fallback(self):
        # Open valid store, but no published pointer: existing health returns503.
        empty = GenerationStore.create()
        self.addCleanup(shutil.rmtree, empty.root)
        adapter = self.adapter(config=LauncherConfig(ROOT, empty.root, empty.store_id))
        self.assertEqual(adapter.open_catalog().status, L.REGISTRY_UNAVAILABLE)
        self.assertFalse(self.opened)

    def test_n3_unrelated_port_collision_does_not_get_reused(self):
        foreign = socket.socket()
        self.addCleanup(foreign.close)
        if os.name == "nt":
            foreign.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            foreign.bind(("127.0.0.1", 8765)); foreign.listen()
        except OSError:
            # An existing listener is still a collision, never reused by launcher.
            with socket.socket() as check:
                check.settimeout(1)
                self.assertEqual(check.connect_ex(("127.0.0.1", 8765)), 0)
        adapter = self.adapter()
        self.assertEqual(adapter.open_catalog().status, L.READY)
        self.assertNotEqual(adapter._port, 8765)

    def test_n3_actual_foreign_listener_rejected_before_health(self):
        foreign = socket.socket()
        self.addCleanup(foreign.close)
        foreign.bind(("127.0.0.1", 0)); foreign.listen()
        with mock.patch.object(identity, "request", side_effect=AssertionError("health must not be consulted")):
            with self.assertRaises(identity.IdentityError) as caught:
                identity.probe(foreign.getsockname()[1], 2147483647, "forged")
        self.assertEqual(caught.exception.status, "foreign_listener")

    def test_n3_forged_ready_matching_foreign_health_and_static(self):
        foreign = self.adapter()
        self.assertEqual(foreign.open_catalog().status, L.READY)
        foreign_port = foreign._port
        self.assertEqual(request(foreign_port)[0], 200)
        self.assertEqual(request(foreign_port, path="/")[1], (ROOT / "toolvault/ui/registry.html").read_bytes())
        code = ('import json,sys,os; nonce=sys.stdin.buffer.readline().decode().strip(); '
                'print("TOOLVAULT-NATIVE-READY " + json.dumps(dict(v=1,nonce=nonce,pid=os.getpid(),'
                f'port={foreign_port},api="0.1")),flush=True); sys.stdin.buffer.read()')
        forged_opener = mock.Mock(return_value=True)
        forged = self.adapter(spawn=lambda argv, **kw: owned_script(code, **kw), opener=forged_opener)
        self.assertEqual(forged.open_catalog().status, L.FOREIGN_LISTENER)
        forged_opener.assert_not_called()
        self.assertIsNone(foreign._child.poll())

    def test_t1_injected_identity_failures_cleanup_without_opener(self):
        for status, expected in (("unhealthy", L.UNHEALTHY), ("registry_unavailable", L.REGISTRY_UNAVAILABLE),
                                 ("foreign_listener", L.FOREIGN_LISTENER), ("identity_mismatch", L.IDENTITY_MISMATCH)):
            with self.subTest(status=status):
                opener = mock.Mock(return_value=True)
                adapter = self.adapter(opener=opener, probe=mock.Mock(side_effect=identity.IdentityError(status)))
                self.assertEqual(adapter.open_catalog().status, expected)
                self.assertIsNone(adapter._child)
                opener.assert_not_called()

    def test_t1_unexpected_probe_error_is_explicit_and_cleans_up(self):
        opener = mock.Mock(return_value=True)
        adapter = self.adapter(opener=opener, probe=mock.Mock(side_effect=RuntimeError("injected dependency error")))
        self.assertEqual(adapter.open_catalog().status, L.START_FAILED)
        self.assertIsNone(adapter._child)
        opener.assert_not_called()
        adapter.probe = identity.probe
        self.assertEqual(adapter.open_catalog().status, L.READY)
        adapter.probe = mock.Mock(side_effect=RuntimeError("injected focus error"))
        self.assertEqual(adapter.focus_catalog().status, L.UNHEALTHY)
        self.assertIsNone(adapter._child)

    def test_s4_stderr_retention_bounded_and_reader_cleanup(self):
        code = ('import sys,os,json; nonce=sys.stdin.buffer.readline().decode().strip(); '
                'sys.stderr.buffer.write(b"x"*100000); sys.stderr.buffer.flush(); '
                'print("TOOLVAULT-NATIVE-READY " + json.dumps(dict(v=1,nonce=nonce,pid=os.getpid(),port=12000,api="0.1")),flush=True); '
                'sys.stdin.buffer.read()')
        adapter = self.adapter(spawn=lambda argv, **kw: owned_script(code, **kw), probe=lambda *a, **kw: None)
        self.assertEqual(adapter.open_catalog().status, L.READY)
        self.assertEqual(len(adapter._stderr), 65536)
        self.check_cleanup(adapter)

    def test_n3_duplicate_and_wildcard_listeners_fail_closed(self):
        row = identity.Listener("127.0.0.1", 20000, 100)
        for conflict in (row, identity.Listener("0.0.0.0", 20000, 100),
                         identity.Listener("::", 20000, 101), identity.Listener("::ffff:127.0.0.1", 20000, 101),
                         identity.Listener("::ffff:7f00:1", 20000, 101), identity.Listener("::ffff:0:0", 20000, 101)):
            with self.subTest(address=conflict.address), self.assertRaises(identity.IdentityError):
                identity.verify_listener(20000, 100, table=lambda *_: [row, conflict])

    def test_n3_ready_strict_invalid_and_forged_fields(self):
        valid = {"v": 1, "nonce": "a" * 32, "pid": 10, "port": 12000, "api": "0.1"}
        def line(data):
            return identity.READY_MARKER + json.dumps(data).encode() + b"\n"
        self.assertEqual(identity.parse_ready(line(valid), "a" * 32, 10), 12000)
        for key, value in (("nonce", "b"*32), ("pid", 11), ("pid", True), ("port", True),
                           ("port", 80), ("port", 65536), ("v", True), ("api", "0.2"), ("extra", 1)):
            with self.subTest(field=key), self.assertRaises(identity.IdentityError):
                identity.parse_ready(line(dict(valid, **{key: value})), "a"*32, 10)
        for raw in (b"not-ready\n", line(valid)[:-1], b"x"*513 + b"\n",
                    identity.READY_MARKER + b'{"v":1,"v":1}\n'):
            with self.assertRaises(identity.IdentityError):
                identity.parse_ready(raw, "a"*32, 10)

    def test_n3_forged_child_nonce_never_opens_browser(self):
        code = ('import sys, os, json; sys.stdin.buffer.readline(); '
                'print("TOOLVAULT-NATIVE-READY " + json.dumps(dict(v=1, nonce="0"*32, pid=os.getpid(), port=12000, api="0.1")),flush=True); '
                'sys.stdin.buffer.read()')
        adapter = self.adapter(spawn=lambda argv, **kwargs: owned_script(code, **kwargs))
        self.assertEqual(adapter.open_catalog().status, L.IDENTITY_MISMATCH)
        self.assertFalse(self.opened)

    def test_n3_second_process_exclusive_endpoint_and_wildcards(self):
        adapter = self.adapter()
        self.assertEqual(adapter.open_catalog().status, L.READY)
        # Separate process attempts same IPv4 and overlapping wildcard/dualstack.
        code = r"""
import json, os, socket, sys
port=int(sys.argv[1]); observed=[]
for family, address, dual in ((socket.AF_INET,'127.0.0.1',False), (socket.AF_INET,'0.0.0.0',False), (socket.AF_INET6,'::',True)):
    for reuse in (False, True):
        s=socket.socket(family,socket.SOCK_STREAM)
        try:
            if dual: s.setsockopt(socket.IPPROTO_IPV6,socket.IPV6_V6ONLY,0)
            if reuse: s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            s.bind((address,port)); s.listen()
            observed.append(dict(address=address,reuse=reuse,blocked=False))
        except OSError as e:
            observed.append(dict(address=address,reuse=reuse,blocked=True,errno=e.errno))
        finally: s.close()
print(json.dumps(observed),flush=True)
"""
        child = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(adapter._port)],
                               capture_output=True, timeout=10, check=True)
        observed = json.loads(child.stdout)
        exact = [row for row in observed if row["address"] == "127.0.0.1"]
        self.assertTrue(all(row["blocked"] for row in exact), observed)
        # Windows documented specific-exclusive semantics permit wildcard binds
        # excluding the occupied address. Probe the effective endpoint separately;
        # do not mistake whole-port exclusion for the approved loopback contract.
        competitor_code = r"""
import json,socket,sys,threading
family=int(sys.argv[1]); address=sys.argv[2]; port=int(sys.argv[3])
s=socket.socket(family,socket.SOCK_STREAM)
if family==socket.AF_INET6: s.setsockopt(socket.IPPROTO_IPV6,socket.IPV6_V6ONLY,0)
s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
try:
    s.bind((address,port)); s.listen()
except OSError as exc:
    print(json.dumps(dict(bound=False,errno=exc.errno)),flush=True)
    raise SystemExit(0)
print(json.dumps(dict(bound=True)),flush=True)
# Respond with distinguishable content if any connection reaches this socket.
def serve():
    while True:
        conn,_=s.accept()
        with conn:
            conn.recv(8192)
            conn.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: 7\r\nConnection: close\r\n\r\nFOREIGN')
threading.Thread(target=serve,daemon=True).start()
sys.stdin.buffer.read()
s.close()
"""
        routing = []
        for family, address in ((socket.AF_INET, "0.0.0.0"), (socket.AF_INET6, "::")):
            competitor = subprocess.Popen([sys.executable, "-I", "-B", "-c", competitor_code,
                         str(family), address, str(adapter._port)], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                rows = []
                reader = threading.Thread(target=lambda: rows.append(competitor.stdout.readline(512)))
                reader.start(); reader.join(5)
                if reader.is_alive():
                    competitor.kill(); competitor.wait(3); reader.join(2)
                    self.fail("competitor did not report bind")
                binding = json.loads(rows[0])
                if binding["bound"]:
                    # Competing listener is live while real GETs address127.0.0.1.
                    for path in ("/api/v1/health", "/"):
                        status, body = request(adapter._port, path=path)
                        self.assertEqual(status, 200)
                        self.assertNotEqual(body, b"FOREIGN")
                        if path == "/":
                            self.assertEqual(body, (ROOT / "toolvault/ui/registry.html").read_bytes())
                        else:
                            self.assertEqual(json.loads(body)["status"], "ok")
                    with self.assertRaises(identity.IdentityError) as caught:
                        identity.verify_listener(adapter._port, adapter._child.pid)
                    self.assertEqual(caught.exception.status, "foreign_listener")
                    routing.append(dict(address=address, wildcard_bound=True,
                                        loopback_served_by_owned_child=True, detector="foreign_listener"))
                else:
                    self.assertIn(binding["errno"], (13, 98, 10048, 10013))
                    routing.append(dict(address=address, wildcard_bound=False))
            finally:
                if competitor.poll() is None:
                    competitor.stdin.close()
                    competitor.wait(3)
                for pipe in (competitor.stdin, competitor.stdout, competitor.stderr):
                    pipe.close()
        print("NATIVE-SECURITY", json.dumps({"proof": "N-3-exclusive-effective-endpoint", "os": sys.platform,
                                             "bind_attempts": observed, "routing": routing}))

    def test_n4_repeated_open_focus_debounce_one_child(self):
        clock = mock.Mock(return_value=100.0)
        adapter = self.adapter(clock=clock)
        self.assertEqual(adapter.open_catalog().status, L.READY)
        child = adapter._child
        for _ in range(10):
            self.assertEqual(adapter.open_catalog().status, L.FOCUSED)
            self.assertIs(adapter._child, child)
        self.assertEqual(len(self.opened), 1)
        clock.return_value = 102
        self.assertEqual(adapter.focus_catalog().status, L.FOCUSED)
        self.assertEqual(self.opened, [f"http://127.0.0.1:{adapter._port}/"]*2)

    def test_n4_busy_during_start_and_close_cancels(self):
        reached, release = threading.Event(), threading.Event()
        def spawn(argv, **kwargs):
            reached.set()
            self.assertTrue(release.wait(3))
            return jobguard.spawn_owned(argv, **kwargs)
        adapter = self.adapter(spawn=spawn)
        results = []
        worker = threading.Thread(target=lambda: results.append(adapter.open_catalog()))
        self.addCleanup(worker.join, 5)
        self.addCleanup(release.set)
        worker.start()
        self.assertTrue(reached.wait(3))
        self.assertEqual(adapter.open_catalog().status, L.BUSY)
        self.assertEqual(adapter.focus_catalog().status, L.BUSY)
        adapter._cancel.set()
        release.set(); worker.join(5)
        self.assertFalse(worker.is_alive())
        self.assertEqual(results[0].status, L.CLOSED)
        self.assertFalse(self.opened)
        replacement = self.adapter()
        replacement._state = State.STARTING
        replacement._instance_id = "replacement-instance"
        real_lock = replacement._lock
        lock = mock.Mock()
        def acquire(**kwargs):
            self.assertFalse(replacement._cancel.is_set(), "stale targeted close cancelled before lock")
            return True
        lock.acquire.side_effect = acquire
        replacement._lock = lock
        try:
            self.assertEqual(replacement.close_catalog(expected_instance_id="old-instance").status, L.NOT_OWNED)
            self.assertEqual(replacement.state, State.STARTING)
            self.assertFalse(replacement._cancel.is_set())
            self.assertEqual(replacement._instance_id, "replacement-instance")
            lock.release.assert_called_once()
        finally:
            replacement._lock = real_lock
            replacement._state = State.IDLE
            replacement._instance_id = None

    def test_n5_browser_failure_keeps_verified_server(self):
        for opener in (lambda _: False, mock.Mock(side_effect=RuntimeError("private path"))):
            adapter = self.adapter(opener=opener)
            result = adapter.open_catalog()
            self.assertEqual(result.status, L.BROWSER_FAILED)
            self.assertTrue(result.created)
            self.assertRegex(result.instance_id, r"^[0-9a-f]{32}$")
            self.assertTrue(result.url.startswith("http://127.0.0.1:"))
            self.assertEqual(adapter.state, State.READY)
            self.assertIsNone(adapter._child.poll())
            focus_failure = adapter.focus_catalog()
            self.assertEqual(focus_failure.status, L.BROWSER_FAILED)
            self.assertFalse(focus_failure.created)
            self.assertEqual(focus_failure.instance_id, result.instance_id)
            adapter.opener = lambda _: True
            focus_success = adapter.focus_catalog()
            self.assertEqual(focus_success.status, L.FOCUSED)
            self.assertFalse(focus_success.created)
            self.check_cleanup(adapter)

    def test_n6_close_idempotent_restart_and_dead_child_focus(self):
        adapter = self.adapter()
        self.assertEqual(adapter.close_catalog().status, L.CLOSED)
        first = adapter.open_catalog()
        self.assertEqual(first.status, L.READY)
        child = adapter._child
        child.kill(); child.wait(3)
        self.assertEqual(adapter.focus_catalog().status, L.START_FAILED)
        self.assertEqual(adapter.state, State.FAILED)
        replacement = adapter.open_catalog()
        self.assertEqual(replacement.status, L.READY)
        self.assertNotEqual(first.instance_id, replacement.instance_id)
        current_child = adapter._child
        self.assertFalse(adapter._cancel.is_set())
        self.assertEqual(adapter.close_catalog(expected_instance_id=first.instance_id).status, L.NOT_OWNED)
        self.assertIs(adapter._child, current_child)
        self.assertFalse(adapter._cancel.is_set())
        self.assertIsNone(current_child.poll())
        # Token identity also refuses stale ownership when the PID is unchanged.
        self.assertEqual(adapter.close_catalog(expected_instance_id="stale-same-pid").status, L.NOT_OWNED)
        self.assertEqual(adapter._child.pid, current_child.pid)
        self.assertEqual(adapter.close_catalog(expected_instance_id=replacement.instance_id).status, L.CLOSED)
        self.assertIsNone(adapter._instance_id)
        self.check_cleanup(adapter)
        self.assertEqual(adapter.close_catalog().status, L.CLOSED)

    def test_n6_eof_shutdown_and_job_close(self):
        adapter = self.adapter()
        self.assertEqual(adapter.open_catalog().status, L.READY)
        child, port, guard = adapter._child, adapter._port, adapter._guard
        if os.name == "nt":
            guard.close()  # actual KILL_ON_JOB_CLOSE, stdin deliberately stays open
        else:
            self.assertFalse(guard.supported)
            child.stdin.close()  # Linux lifetime proof is EOF, no Job claim
        child.wait(5)
        with socket.socket() as check:
            check.settimeout(0.5)
            self.assertNotEqual(check.connect_ex(("127.0.0.1", port)), 0)
        print("NATIVE-SECURITY", json.dumps({"proof": "N-6-close", "os": sys.platform,
              "mechanism": "KILL_ON_JOB_CLOSE" if os.name == "nt" else "stdin-EOF", "terminated": True, "listener_absent": True}))

    def test_n6_parent_termination_owned_child_cleanup(self):
        code = r"""
import json,sys,threading
from pathlib import Path
from toolvault.maya_native.launcher import LauncherConfig,NativeLauncherAdapter,LaunchStatus
adapter=NativeLauncherAdapter(LauncherConfig(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]),test_interpreter=sys.executable,opener=lambda _:True)
result=adapter.open_catalog()
print(json.dumps(dict(status=result.status.value,pid=result.pid,port=adapter._port)),flush=True)
threading.Event().wait()
"""
        parent = subprocess.Popen([sys.executable, "-B", "-c", code, str(ROOT), str(self.store.root), self.store.store_id],
                                  cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        def cleanup_parent():
            if parent.poll() is None:
                parent.kill()
            parent.wait(5)
            parent.stdout.close(); parent.stderr.close()
        self.addCleanup(cleanup_parent)
        # Bound parent READY read with a named test-only thread; kill releases pipe.
        rows = []
        reader = threading.Thread(target=lambda: rows.append(parent.stdout.readline(1024)))
        reader.start(); reader.join(12)
        if reader.is_alive():
            parent.kill(); parent.wait(5); reader.join(2)
            self.fail("parent never READY")
        row = json.loads(rows[0])
        self.assertEqual(row["status"], "ready")
        handle = None
        process_fd = None
        if os.name == "nt":
            api = jobguard._api()
            api.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
            api.OpenProcess.restype = ctypes.c_void_p
            handle = api.OpenProcess(0x100000, False, row["pid"])
            self.assertTrue(handle)
            self.addCleanup(api.CloseHandle, handle)
        else:
            # A pidfd identifies this exact live child, not a reused numeric PID.
            process_fd = os.pidfd_open(row["pid"])
            self.addCleanup(os.close, process_fd)
        parent.kill(); parent.wait(5)
        if handle:
            self.assertEqual(api.WaitForSingleObject(handle, 5000), 0)
        else:
            import select
            ready, _, _ = select.select([process_fd], [], [], 5)
            self.assertEqual(ready, [process_fd], "owned child did not exit after parent death")
        with socket.socket() as check:
            check.settimeout(0.5)
            self.assertNotEqual(check.connect_ex(("127.0.0.1", row["port"])), 0)
        print("NATIVE-SECURITY", json.dumps({"proof": "N-6-parent-killed", "os": sys.platform,
              "terminated": True, "listener_absent": True}))

    def test_n6_parent_killed_while_child_suspended_in_job(self):
        if os.name != "nt":
            guard = jobguard.JobGuard()
            self.assertFalse(guard.supported)
            self.assertIsNone(guard.handle)
            guard.close()
            return  # explicit unsupported contract, no Windows proof claimed
        code = r"""
import json,sys,threading
from pathlib import Path
from toolvault.maya_native.jobguard import JobGuard,spawn_owned
from toolvault.maya_native.launcher import minimal_environment
guard=JobGuard()
def before_resume(child,job):
    print(json.dumps(dict(pid=child.pid,suspended=child.suspended,in_job=job.contains(child))),flush=True)
    threading.Event().wait()
spawn_owned([sys.executable,'-I','-B','-c','raise SystemExit(91)'],cwd=sys.argv[1],env=minimal_environment(),guard=guard,before_resume=before_resume)
"""
        parent = subprocess.Popen([sys.executable, "-B", "-c", code, str(ROOT)], cwd=ROOT,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        def cleanup():
            if parent.poll() is None:
                parent.kill()
            parent.wait(5)
            parent.stdout.close(); parent.stderr.close()
        self.addCleanup(cleanup)
        lines = []
        reader = threading.Thread(target=lambda: lines.append(parent.stdout.readline(1024)))
        reader.start(); reader.join(10)
        if reader.is_alive():
            parent.kill(); parent.wait(5); reader.join(2)
            self.fail("suspended phase proof unavailable")
        row = json.loads(lines[0])
        self.assertTrue(row["suspended"])
        self.assertTrue(row["in_job"])
        api = jobguard._api()
        api.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        api.OpenProcess.restype = ctypes.c_void_p
        handle = api.OpenProcess(0x100000, False, row["pid"])
        self.assertTrue(handle)
        self.addCleanup(api.CloseHandle, handle)
        parent.kill(); parent.wait(5)
        self.assertEqual(api.WaitForSingleObject(handle, 5000), 0)
        print("NATIVE-SECURITY", json.dumps({"proof": "N-6-parent-killed-before-resume", "os": sys.platform,
                                          "in_job_before_execution": True, "terminated": True}))

    def test_n7_unicode_root_temp_store_paths(self):
        with tempfile.TemporaryDirectory(prefix="TV-РџСЂРѕС„РёР»СЊ ГјnГЇ '") as temporary:
            path = Path(temporary)
            root = path / "repo РєРёСЂРёР»Р»РёС†Р° '"
            shutil.copytree(ROOT / "toolvault", root / "toolvault", ignore=shutil.ignore_patterns("__pycache__"))
            # GenerationStore validates identity, so create under the real changed TEMP.
            with mock.patch.dict(os.environ, {"TEMP": temporary, "TMP": temporary, "TMPDIR": temporary}), mock.patch.object(tempfile, "tempdir", temporary):
                store = GenerationStore.create()
                try:
                    store.ingest(synthetic_batch())
                    adapter = self.adapter(config=LauncherConfig(root, store.root, store.store_id))
                    self.assertEqual(adapter.open_catalog().status, L.READY)
                    self.check_cleanup(adapter)
                finally:
                    shutil.rmtree(store.root)

    def test_health_malformed_and_exact_contract(self):
        from toolvault.backend.read_api import CSP
        self.assertEqual(identity.EXPECTED_CSP, CSP)
        headers = {"server": "ToolVault/0.1 ", "content-security-policy": CSP, "x-frame-options": "DENY",
                   "cache-control": "no-store", "x-content-type-options": "nosniff"}
        body = {"status": "ok", "api_version": "0.1", "catalog_revision": "revision"}
        identity.verify_health(200, headers, json.dumps(body).encode())
        for raw in (b"not JSON", b'{"status":"ok","status":"ok"}', json.dumps(dict(body, extra=1)).encode()):
            with self.assertRaises(identity.IdentityError) as caught:
                identity.verify_health(200, headers, raw)
            self.assertEqual(caught.exception.status, "unhealthy")
        for key in headers:
            with self.subTest(header=key), self.assertRaises(identity.IdentityError):
                identity.verify_health(200, dict(headers, **{key: "bad"}), json.dumps(body).encode())

    def test_fingerprint_mismatch_fail_closed(self):
        adapter = self.adapter()
        actual = identity.probe
        def probe(port, pid, fingerprint, **kwargs):
            return actual(port, pid, "0"*64, **kwargs)
        adapter.probe = probe
        self.assertEqual(adapter.open_catalog().status, L.IDENTITY_MISMATCH)
        self.assertFalse(self.opened)

    def test_focus_rechecks_owner_health_before_debounce(self):
        adapter = self.adapter()
        self.assertEqual(adapter.open_catalog().status, L.READY)
        adapter.probe = mock.Mock(side_effect=identity.IdentityError("foreign_listener"))
        self.assertEqual(adapter.focus_catalog().status, L.FOREIGN_LISTENER)
        self.assertEqual(len(self.opened), 1)

    def test_s2_read_only_existing_routes_no_new_endpoints(self):
        adapter = self.adapter()
        self.assertEqual(adapter.open_catalog().status, L.READY)
        for method in ("POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
            self.assertEqual(request(adapter._port, method=method)[0], 405)
        for path in ("/api/v1/native", "/api/v1/launch", "/api/v1/execute", "/api/v1/tools/obs-file/sources/a/preview"):
            self.assertEqual(request(adapter._port, path=path)[0], 404)

    def test_n8_s4_environment_isolation_and_loopback_only(self):
        poisoned = {"PYTHONPATH": "BAD", "PYTHONSTARTUP": "BAD", "MAYA_MODULE_PATH": "BAD",
                    "HTTP_PROXY": "http://foreign.invalid", "SECRET_TOKEN": "BAD"}
        observed = []
        def spawn(argv, **kwargs):
            self.assertEqual(argv[1:5], ["-I", "-B", "-X", "utf8"])
            self.assertFalse(set(poisoned) & set(kwargs["env"]))
            observed.append(kwargs["env"])
            return jobguard.spawn_owned(argv, **kwargs)
        original = socket.create_connection
        def loopback_only(address, *args, **kwargs):
            self.assertEqual(address[0], "127.0.0.1")
            return original(address, *args, **kwargs)
        adapter = self.adapter(spawn=spawn)
        with mock.patch.dict(os.environ, poisoned), mock.patch("socket.create_connection", side_effect=loopback_only):
            self.assertEqual(adapter.open_catalog().status, L.READY)
        self.assertEqual(len(observed), 1)

    def test_n8_child_binding_performs_no_reverse_dns(self):
        from toolvault.maya_native.server_entry import ExclusiveServer
        from http.server import BaseHTTPRequestHandler
        with mock.patch("socket.getfqdn", side_effect=AssertionError("DNS forbidden")), \
             mock.patch("socket.gethostbyaddr", side_effect=AssertionError("reverse DNS forbidden")):
            server = ExclusiveServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
            try:
                self.assertEqual(server.server_name, "127.0.0.1")
                self.assertGreaterEqual(server.server_port, 1024)
            finally:
                server.server_close()

    def test_s1_s3_no_catalog_execution_or_sensitive_messages(self):
        prohibited = {"eval", "exec", "compile", "__import__", "runpy", "pickle", "marshal"}
        for path in (ROOT / "toolvault/maya_native").glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    self.assertFalse({a.name.split('.')[0] for a in node.names} & prohibited)
                if isinstance(node, ast.Call):
                    name = (node.func.id if isinstance(node.func, ast.Name) else
                            node.func.attr if isinstance(node.func, ast.Attribute) else "")
                    self.assertNotIn(name, prohibited | {"system", "startfile", "import_module"}, str(path))
                    for keyword in node.keywords:
                        if keyword.arg == "shell":
                            self.assertIsInstance(keyword.value, ast.Constant)
                            self.assertFalse(keyword.value.value)
        launcher = (ROOT / "toolvault/maya_native/launcher.py").read_text(encoding="utf-8")
        self.assertNotIn("toolvault.backend", launcher)
        self.assertNotIn("toolvault.core", launcher)
        shelf = (ROOT / "maya_module/shelves/shelf_ToolVault.mel").read_text()
        self.assertIn('-command "import toolvault.maya_native.maya_shelf as s; s.open_catalog()"', shelf)
        from toolvault.maya_native.launcher import MESSAGES
        for message in MESSAGES.values():
            self.assertNotIn(str(ROOT), message)
            self.assertNotIn(str(self.store.root), message)
            self.assertNotIn(self.store.store_id, message)
        self.assertNotIn("userSetup", launcher)

    def test_n4_maya_layer_fake_one_script_job_no_maya_execution(self):
        from toolvault.maya_native import maya_shelf as shelf
        jobs = {}
        def script_job(**kwargs):
            if "event" in kwargs:
                number = len(jobs)+1
                jobs[number] = kwargs["event"]
                return number
            if "exists" in kwargs:
                return kwargs["exists"] in jobs
            if "kill" in kwargs:
                jobs.pop(kwargs["kill"])
        cmds = types.ModuleType("maya.cmds")
        cmds.scriptJob, cmds.warning, cmds.inViewMessage = script_job, mock.Mock(), mock.Mock()
        maya = types.ModuleType("maya"); maya.cmds = cmds
        adapter = self.adapter()
        with mock.patch.dict(sys.modules, {"maya": maya, "maya.cmds": cmds}), mock.patch.object(shelf, "_adapter", adapter), mock.patch.object(shelf, "_quit_job", None):
            for _ in range(10):
                shelf.open_catalog()
            self.assertEqual(len(jobs), 1)
            self.assertEqual(len(self.opened), 1)
            instance_id = adapter._instance_id
            self.assertEqual(shelf.close_owned_catalog("stale-instance").status, L.NOT_OWNED)
            self.assertEqual(len(jobs), 1)
            self.assertIsNone(adapter._child.poll())
            self.assertEqual(shelf.close_owned_catalog(instance_id).status, L.CLOSED)
            self.assertFalse(jobs)
            shelf.open_catalog()
            self.assertEqual(len(jobs), 1)
            self.assertEqual(shelf.close_catalog().status, L.CLOSED)
            self.assertFalse(jobs)

    def test_c1_cleanup_registered_before_mid_test_failure(self):
        owner = self
        class InjectedFailure(unittest.TestCase):
            def runTest(self):
                adapter = owner.adapter()
                self.addCleanup(owner.check_cleanup, adapter)
                owner.assertEqual(adapter.open_catalog().status, L.READY)
                self.fail("intentional cleanup fault injection")
        result = unittest.TestResult()
        InjectedFailure().run(result)
        self.assertEqual(len(result.failures), 1)
        self.assertFalse(result.errors)
        self.assertIsNone(self.adapters[-1]._child)


if __name__ == "__main__":
    unittest.main()
