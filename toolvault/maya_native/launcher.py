"""Maya-agnostic stdlib launcher. Browser dependencies are injected in tests."""
from __future__ import annotations
from dataclasses import dataclass, replace
from enum import Enum
import hashlib
import os
from pathlib import Path
import queue
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from toolvault.maya_native import identity
from toolvault.maya_native.jobguard import JobGuard, spawn_owned


class LaunchStatus(Enum):
    READY = "ready"
    FOCUSED = "focused"
    BUSY = "busy"
    CLOSED = "closed"
    NOT_CONFIGURED = "not_configured"
    CONFIG_INVALID = "config_invalid"
    START_FAILED = "start_failed"
    READY_TIMEOUT = "ready_timeout"
    IDENTITY_MISMATCH = "identity_mismatch"
    FOREIGN_LISTENER = "foreign_listener"
    REGISTRY_UNAVAILABLE = "registry_unavailable"
    UNHEALTHY = "unhealthy"
    BROWSER_FAILED = "browser_failed"
    NOT_OWNED = "not_owned"


class State(Enum):
    IDLE = "idle"
    STARTING = "starting"
    READY = "ready"
    STOPPING = "stopping"
    FAILED = "failed"


@dataclass(frozen=True)
class LaunchResult:
    status: LaunchStatus
    url: str | None
    message: str
    pid: int | None
    created: bool = False
    instance_id: str | None = None


@dataclass(frozen=True)
class LauncherConfig:
    root: Path | None
    store_root: Path | None
    store_id: str | None

    @classmethod
    def from_env(cls):
        def path(name):
            value = os.environ.get(name)
            return Path(value) if value else None
        return cls(path("TOOLVAULT_NATIVE_ROOT"), path("TOOLVAULT_NATIVE_STORE_ROOT"),
                   os.environ.get("TOOLVAULT_NATIVE_STORE_ID"))

    def validate(self, interpreter):
        if self.root is None or self.store_root is None or not self.store_id:
            raise _LaunchError(LaunchStatus.NOT_CONFIGURED)
        if not re.fullmatch(r"store-[0-9a-f]{32}", self.store_id):
            raise _LaunchError(LaunchStatus.CONFIG_INVALID)
        try:
            root = self.root.resolve(strict=True)
            store = self.store_root.resolve(strict=True)
            temporary = Path(tempfile.gettempdir()).resolve(strict=True)
            if (not self.root.is_absolute() or not self.store_root.is_absolute()
                    or not store.is_dir() or store.parent != temporary
                    or not re.fullmatch(r"toolvault-private-[a-z0-9_]+", store.name)
                    or self.store_root.is_symlink()):
                raise ValueError()
            for name in ("toolvault/maya_native/server_entry.py", "toolvault/backend/read_api.py",
                         "toolvault/core/generation_store.py", "toolvault/ui/registry.html"):
                file = root / name
                if not file.is_file() or not file.resolve().is_relative_to(root):
                    raise ValueError()
            raw = (root / "toolvault/ui/registry.html").read_bytes()
            # Git for Windows may use CRLF. Only that conversion is accepted.
            if hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest() != identity.PINNED_HTML_SHA256:
                raise ValueError()
            executable = Path(interpreter).resolve(strict=True)
            if not executable.is_file():
                raise ValueError()
        except (OSError, ValueError):
            raise _LaunchError(LaunchStatus.CONFIG_INVALID) from None
        return root, store, executable, hashlib.sha256(raw).hexdigest()


class _LaunchError(Exception):
    def __init__(self, status):
        self.status = status


def minimal_environment():
    environment = {key: os.environ[key] for key in ("SystemRoot", "TEMP", "TMP", "TMPDIR") if key in os.environ}
    if os.name == "nt":
        system = Path(os.environ["SystemRoot"])
        environment["PATH"] = str(system / "System32") + os.pathsep + str(system)
    else:
        environment["PATH"] = os.defpath
    return environment


MESSAGES = {
    LaunchStatus.READY: "ToolVault: Registry открыт",
    LaunchStatus.FOCUSED: "ToolVault: Registry открыт",
    LaunchStatus.BUSY: "ToolVault: уже запускается",
    LaunchStatus.CLOSED: "ToolVault: сервер закрыт",
    LaunchStatus.NOT_CONFIGURED: "ToolVault: Registry не настроен для этого профиля",
    LaunchStatus.CONFIG_INVALID: "ToolVault: конфигурация отклонена",
    LaunchStatus.START_FAILED: "ToolVault: сервер не запустился",
    LaunchStatus.READY_TIMEOUT: "ToolVault: сервер не запустился",
    LaunchStatus.IDENTITY_MISMATCH: "ToolVault: обнаружен посторонний локальный сервис — открытие отменено",
    LaunchStatus.FOREIGN_LISTENER: "ToolVault: обнаружен посторонний локальный сервис — открытие отменено",
    LaunchStatus.REGISTRY_UNAVAILABLE: "ToolVault: Registry недоступен",
    LaunchStatus.UNHEALTHY: "ToolVault: Registry недоступен",
    LaunchStatus.BROWSER_FAILED: "ToolVault: не удалось открыть браузер",
    LaunchStatus.NOT_OWNED: "ToolVault: выбранный экземпляр уже закрыт или заменён",
}


class NativeLauncherAdapter:
    def __init__(self, config, *, spawn=spawn_owned, opener=None, clock=time.monotonic,
                 probe=identity.probe, test_interpreter=None, ready_timeout=10):
        self.config = config
        self.spawn, self.opener, self.clock, self.probe = spawn, opener or (lambda url: webbrowser.open(url, new=2)), clock, probe
        # Explicit constructor injection for T1/T2; never read from environment.
        self.interpreter = test_interpreter or Path(sys.executable).with_name("mayapy.exe")
        if not 0 < ready_timeout <= 10:
            raise ValueError("bounded READY timeout required")
        self.ready_timeout = ready_timeout
        self._state = State.IDLE
        self._child = self._guard = None
        self._instance_id = None
        self._port = self._fingerprint = None
        self._last_open = float("-inf")
        self._lock = threading.Lock()
        self._cancel = threading.Event()
        self._threads = []
        self._stderr = bytearray()

    @property
    def state(self):
        return self._state

    def _result(self, status, *, verified=False):
        return LaunchResult(status, f"http://127.0.0.1:{self._port}/" if verified else None,
                            MESSAGES[status], self._child.pid if verified and self._child else None,
                            instance_id=self._instance_id if verified else None)

    def open_catalog(self):
        if not self._lock.acquire(blocking=False):
            return self._result(LaunchStatus.BUSY)
        try:
            if self._state == State.READY:
                return self._focus()
            self._cancel.clear()
            self._state = State.STARTING
            try:
                root, store, executable, self._fingerprint = self.config.validate(self.interpreter)
                self._guard = JobGuard()  # owned cleanup exists before spawn
                argv = [str(executable), "-I", "-B", "-X", "utf8", str(root / "toolvault/maya_native/server_entry.py"),
                        "--store-root", str(store), "--store-id", self.config.store_id]
                self._instance_id = secrets.token_hex(16)
                self._child = self.spawn(argv, cwd=str(root), env=minimal_environment(), guard=self._guard)
                nonce = secrets.token_hex(16)
                self._child.stdin.write(nonce.encode("ascii") + b"\n")
                self._child.stdin.flush()
                line = self._read_ready()
                self._port = identity.parse_ready(line, nonce, self._child.pid)
                self._verify()
                if self._cancel.is_set():
                    raise _LaunchError(LaunchStatus.CLOSED)
                self._state = State.READY
                return replace(self._open_browser(LaunchStatus.READY), created=True)
            except _LaunchError as exc:
                status = exc.status
            except identity.IdentityError as exc:
                status = LaunchStatus(exc.status)
            except Exception:
                status = LaunchStatus.START_FAILED
            try:
                self._cleanup()
            except (OSError, RuntimeError, subprocess.SubprocessError):
                status = LaunchStatus.START_FAILED
            self._state = State.IDLE if status == LaunchStatus.CLOSED else State.FAILED
            return self._result(status)
        finally:
            self._lock.release()

    def _read_ready(self):
        replies = queue.Queue(maxsize=1)
        def ready_reader():
            try:
                line = self._child.stdout.readline(513)
            except (OSError, ValueError):
                line = b""
            replies.put(line)
        def stderr_reader():
            try:
                while True:
                    block = self._child.stderr.read(4096)
                    if not block:
                        break
                    self._stderr.extend(block)
                    del self._stderr[:-65536]
            except (OSError, ValueError):
                pass
        self._stderr.clear()
        self._threads = [threading.Thread(target=ready_reader, name="toolvault-native-ready"),
                         threading.Thread(target=stderr_reader, name="toolvault-native-stderr")]
        for thread in self._threads:
            thread.start()
        deadline = self.clock() + self.ready_timeout
        while True:
            if self._cancel.is_set():
                raise _LaunchError(LaunchStatus.CLOSED)
            remaining = deadline - self.clock()
            if remaining <= 0:
                raise _LaunchError(LaunchStatus.READY_TIMEOUT)
            try:
                line = replies.get(timeout=min(remaining, 0.05))
            except queue.Empty:
                if self._child.poll() is not None:
                    raise _LaunchError(LaunchStatus.START_FAILED)
                continue
            if not line:
                raise _LaunchError(LaunchStatus.START_FAILED)
            self._threads[0].join(1)
            return line

    def _verify(self, *, check_static=True):
        if self._child is None or self._child.poll() is not None:
            raise _LaunchError(LaunchStatus.START_FAILED)
        if self._guard.supported and not self._guard.contains(self._child):
            raise identity.IdentityError()
        self.probe(self._port, self._child.pid, self._fingerprint, check_static=check_static)
        if self._child.poll() is not None:
            raise _LaunchError(LaunchStatus.START_FAILED)

    def _open_browser(self, success):
        if self._cancel.is_set():
            raise _LaunchError(LaunchStatus.CLOSED)
        if self.clock() - self._last_open < 1.5:
            return self._result(LaunchStatus.FOCUSED, verified=True)
        try:
            opened = self.opener(f"http://127.0.0.1:{self._port}/")
        except Exception:
            opened = False
        if not opened:
            return self._result(LaunchStatus.BROWSER_FAILED, verified=True)
        self._last_open = self.clock()
        return self._result(success, verified=True)

    def _focus(self):
        try:
            self._verify(check_static=False)
            return self._open_browser(LaunchStatus.FOCUSED)
        except _LaunchError as exc:
            status = exc.status
        except identity.IdentityError as exc:
            status = LaunchStatus(exc.status)
        except Exception:
            status = LaunchStatus.UNHEALTHY
        try:
            self._cleanup()
        except (OSError, RuntimeError, subprocess.SubprocessError):
            status = LaunchStatus.START_FAILED
        self._state = State.FAILED
        return self._result(status)

    def focus_catalog(self):
        return self.open_catalog()

    def _cleanup(self):
        child, guard = self._child, self._guard
        try:
            if child is not None:
                if child.stdin is not None and not child.stdin.closed:
                    try:
                        child.stdin.close()  # cooperative EOF, then bounded forced termination
                    except (BrokenPipeError, OSError):
                        pass
                try:
                    child.wait(5)
                except subprocess.TimeoutExpired:
                    child.terminate()
                    if guard is not None:
                        guard.close()
                    try:
                        child.wait(1)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait(1)
                for pipe in (child.stdout, child.stderr):
                    if pipe is not None:
                        pipe.close()
        finally:
            if guard is not None:
                guard.close()
        for thread in self._threads:
            if thread.ident is None:  # thread creation failed before start
                continue
            thread.join(2)
            if thread.is_alive():
                raise RuntimeError("owned pipe reader did not stop")
        if child is not None and hasattr(child, "close_handle"):
            child.close_handle()
        self._threads.clear()
        self._child = self._guard = self._port = None
        self._instance_id = None
        self._last_open = float("-inf")

    def close_catalog(self, expected_instance_id=None):
        if expected_instance_id is None:
            self._cancel.set()
        if not self._lock.acquire(timeout=10):
            return self._result(LaunchStatus.BUSY)
        try:
            if expected_instance_id is not None and expected_instance_id != self._instance_id:
                return self._result(LaunchStatus.NOT_OWNED)
            self._cancel.set()
            self._state = State.STOPPING
            try:
                self._cleanup()
            except (OSError, RuntimeError, subprocess.SubprocessError):
                self._state = State.FAILED
                return self._result(LaunchStatus.START_FAILED)
            self._state = State.IDLE
            return self._result(LaunchStatus.CLOSED)
        finally:
            self._lock.release()
