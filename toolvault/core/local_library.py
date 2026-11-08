"""Trusted-local V1 library. No HTTP, Maya imports, discovered imports or subprocesses.

Discovery grants no execution authority. A manual review and a separate explicit
approval bind the exact source and sidecar bytes. The caller supplies the actual
Maya version, available dependency tokens, and a trusted Maya-side executor.
This is a personal, same-account trust boundary, not a sandbox for hostile code.
"""
from __future__ import annotations

import ast
import contextlib
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import threading
import tokenize
import traceback
from dataclasses import dataclass

MAX_SOURCE_BYTES = 2 * 1024 * 1024
MAX_METADATA_BYTES = 64 * 1024
MAX_FILES = 2000
MAX_OUTPUT = 65536
_DEPENDENCY = re.compile(r"(?:python:[A-Za-z_][A-Za-z0-9_]*|plugin:[A-Za-z0-9_.-]{1,128})\Z")
_VERSION = re.compile(r"[0-9]{4}(?:\.[0-9]{1,3}){0,2}\Z")
_EXECUTION_LOCK = threading.Lock()


class LibraryError(ValueError):
    """A fail-closed local-library operation."""


@dataclass(frozen=True)
class Tool:
    tool_id: str
    relative_path: str
    name: str
    category: str
    description: str
    language: str
    dependencies: tuple[str, ...]
    maya_min: str
    maya_max: str
    digest: str
    status: str = "DISCOVERED"
    issues: tuple[str, ...] = ()
    reviewed: bool = False
    approved: bool = False
    favorite: bool = False
    source: str = ""


@dataclass(frozen=True)
class ExecutionResult:
    ok: bool
    message: str
    output: str = ""
    error: str = ""


def _version(value: str) -> tuple[int, int, int]:
    if not isinstance(value, str) or not _VERSION.fullmatch(value):
        raise LibraryError("Maya version must be a numeric version such as 2026.3")
    values = tuple(int(part) for part in value.split("."))
    return values + (0,) * (3 - len(values))


def _plain_text(value, name, maximum=4096):
    if (not isinstance(value, str) or len(value) > maximum
            or any(ord(c) < 32 and c not in "\n\r\t" for c in value)):
        raise LibraryError("Invalid sidecar " + name)
    return value


def _safe_components(path: Path):
    """Reject links/reparse points before resolving any path component."""
    for part in reversed((path, *path.parents)):
        item = part.lstat()
        if stat.S_ISLNK(item.st_mode) or getattr(item, "st_file_attributes", 0) & 0x400:
            raise LibraryError("Links and reparse points are not allowed")


def _local_path(value) -> Path:
    raw = os.fspath(value)
    if raw.startswith(("\\\\", "//")):
        raise LibraryError("Network and device paths are not allowed")
    if not Path(raw).is_absolute():
        raise LibraryError("An absolute local path is required")
    path = Path(os.path.abspath(raw))
    _safe_components(path)
    if os.name == "nt":
        # Includes mapped network drives; UNC rejection alone is insufficient.
        if ctypes.windll.kernel32.GetDriveTypeW(str(path.anchor)) != 3:
            raise LibraryError("A local fixed drive is required")
    return path


def _read(path: Path, maximum: int) -> bytes:
    _safe_components(path)
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > maximum:
        raise LibraryError("Not a regular file or file exceeds the size limit")
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        if (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino):
            raise LibraryError("File changed while opening")
        data = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    _safe_components(path)
    final = path.stat()
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns)
    if len(data) > maximum or identity(before) != identity(after) or identity(after) != identity(final):
        raise LibraryError("File changed while reading")
    return data


class _Output(io.TextIOBase):
    def __init__(self):
        self.parts = []
        self.length = 0
        self.truncated = False

    def write(self, text):
        text = str(text)
        room = MAX_OUTPUT - self.length
        self.parts.append(text[:room]) if room else None
        self.length += min(room, len(text))
        self.truncated |= len(text) > room
        return len(text)

    def getvalue(self):
        return "".join(self.parts) + ("\n[output truncated]" if self.truncated else "")


class LocalLibrary:
    """All writes are confined to the explicitly supplied isolated state directory."""

    def __init__(self, profile_dir):
        if not Path(profile_dir).is_absolute():
            raise LibraryError("An absolute isolated profile path is required")
        self.profile_dir = Path(os.path.abspath(os.fspath(profile_dir)))
        # Check existing ancestors before creating a new private state directory.
        ancestor = self.profile_dir
        while not ancestor.exists():
            ancestor = ancestor.parent
        _local_path(ancestor)
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        _local_path(self.profile_dir)
        self.state_path = self.profile_dir / "toolvault-local-v1.json"
        self._state = {"version": 1, "root": None, "tools": {}}
        if self.state_path.exists():
            try:
                data = json.loads(_read(self.state_path, 2 * 1024 * 1024))
                if (not isinstance(data, dict) or data.get("version") != 1
                        or not isinstance(data.get("tools"), dict)
                        or data.get("root") is not None and not isinstance(data["root"], str)):
                    raise ValueError("invalid state")
                self._state = data
            except (ValueError, OSError) as exc:
                raise LibraryError("State is invalid; preserve it for review before resetting") from exc
        self._paths = {}

    @property
    def root(self):
        return self._state["root"]

    def _save(self):
        _local_path(self.profile_dir)
        # Unique exclusive file prevents an existing symlink/temp-file overwrite.
        import tempfile
        fd, name = tempfile.mkstemp(prefix=".toolvault-", suffix=".tmp", dir=self.profile_dir)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                json.dump(self._state, stream, ensure_ascii=False, sort_keys=True)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, self.state_path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    def trust_root(self, path, *, confirmed=False):
        if confirmed is not True:
            raise LibraryError("Explicit confirmation of the trusted root is required")
        root = _local_path(path)
        if not root.is_dir():
            raise LibraryError("Trusted root must be a directory")
        if self.root != str(root):
            self._state = {"version": 1, "root": str(root), "tools": {}}
            self._paths.clear()
            self._save()

    def _root(self):
        if not self.root:
            raise LibraryError("Select and explicitly trust a local scripts directory first")
        return _local_path(self.root)

    def _id(self, relative):
        return hashlib.sha256((self.root + "\0" + relative).encode("utf-8")).hexdigest()

    def discover(self):
        root = self._root()
        self._paths = {}
        tools = []
        count = 0
        for directory, directories, files in os.walk(root, followlinks=False):
            parent = Path(directory)
            _safe_components(parent)
            if len(parent.relative_to(root).parts) >= 16:
                directories[:] = []
            else:
                kept = []
                for name in sorted(directories):
                    candidate = parent / name
                    try:
                        _safe_components(candidate)
                    except (OSError, LibraryError):
                        continue
                    kept.append(name)
                directories[:] = kept
            for name in sorted(files):
                path = parent / name
                if path.suffix.lower() not in {".py", ".mel"}:
                    continue
                count += 1
                if count > MAX_FILES:
                    raise LibraryError("Discovery limit exceeded (2000 scripts); choose a smaller root")
                relative = path.relative_to(root).as_posix()
                tool_id = self._id(relative)
                self._paths[tool_id] = relative
                tools.append(self._snapshot(tool_id, relative, validate=False))
        return sorted(tools, key=lambda t: (t.category.casefold(), t.name.casefold(), t.tool_id))

    def _snapshot(self, tool_id, relative, *, validate, maya_version=None, available_dependencies=()):
        path = self._root() / relative
        language = "python" if path.suffix.lower() == ".py" else "mel"
        name, category, description = path.stem, str(Path(relative).parent).replace("\\", "/"), ""
        if category == ".":
            category = "Uncategorized"
        dependencies, minimum, maximum, digest, source = (), "", "", "", ""
        issues = []
        try:
            raw = _read(path, MAX_SOURCE_BYTES)
            sidecar = Path(str(path) + ".toolvault.json")
            metadata_bytes = _read(sidecar, MAX_METADATA_BYTES) if sidecar.exists() else b""
            digest = hashlib.sha256(b"toolvault-local-v1\0" + len(raw).to_bytes(8, "big") + raw
                                    + len(metadata_bytes).to_bytes(8, "big") + metadata_bytes).hexdigest()
            if metadata_bytes:
                metadata = json.loads(metadata_bytes.decode("utf-8-sig"))
                allowed = {"name", "category", "description", "dependencies", "maya_min", "maya_max"}
                if not isinstance(metadata, dict) or set(metadata) - allowed:
                    raise LibraryError("Invalid or unknown sidecar fields")
                name = _plain_text(metadata.get("name", name), "name", 128)
                category = _plain_text(metadata.get("category", category), "category", 128)
                description = _plain_text(metadata.get("description", ""), "description")
                dep = metadata.get("dependencies")
                if not isinstance(dep, list) or len(dep) > 64 or any(not isinstance(d, str) or not _DEPENDENCY.fullmatch(d) for d in dep):
                    raise LibraryError("Sidecar dependencies must list python:<module> or plugin:<name> tokens")
                dependencies = tuple(dict.fromkeys(dep))
                minimum, maximum = metadata.get("maya_min", ""), metadata.get("maya_max", "")
                if _version(minimum) > _version(maximum):
                    raise LibraryError("Sidecar Maya version range is reversed")
            else:
                issues.append("Missing sidecar: declare dependencies and maya_min/maya_max before approval")
            if validate:
                if language == "python":
                    encoding, _ = tokenize.detect_encoding(io.BytesIO(raw).readline)
                    source = raw.decode(encoding)
                    ast.parse(source, filename=relative)
                else:
                    source = raw.decode("utf-8-sig")
                    if "\0" in source:
                        raise LibraryError("MEL source contains a NUL character")
                if maya_version is not None:
                    actual = _version(maya_version)
                    if minimum and maximum and not _version(minimum) <= actual <= _version(maximum):
                        issues.append("Tool does not declare compatibility with Maya " + maya_version)
                    available = set(available_dependencies)
                    missing = sorted(set(dependencies) - available)
                    if missing:
                        issues.append("Unavailable dependencies: " + ", ".join(missing))
        except (OSError, ValueError, SyntaxError, UnicodeError, LookupError) as exc:
            issues.append(str(exc)[:1024])
        entry = self._state["tools"].get(tool_id, {})
        if not isinstance(entry, dict):
            entry = {}
        reviewed = bool(digest) and entry.get("reviewed") == digest
        approved = reviewed and entry.get("approved") == digest
        status = "BLOCKED" if issues else "APPROVED" if approved else "REVIEWED" if reviewed else "DISCOVERED"
        return Tool(tool_id, relative, name, category, description, language, dependencies,
                    minimum, maximum, digest, status, tuple(issues), reviewed, approved,
                    entry.get("favorite") is True and reviewed, source)

    def inspect(self, tool_id, *, maya_version=None, available_dependencies=()):
        if tool_id not in self._paths:
            self.discover()
        if tool_id not in self._paths:
            raise LibraryError("Tool is no longer present in the trusted root")
        return self._snapshot(tool_id, self._paths[tool_id], validate=True,
                              maya_version=maya_version, available_dependencies=available_dependencies)

    def _entry(self, tool_id):
        entry = self._state["tools"].get(tool_id)
        if not isinstance(entry, dict):
            entry = {}
            self._state["tools"][tool_id] = entry
        return entry

    def review(self, tool_id, digest, *, confirmed=False):
        if confirmed is not True:
            raise LibraryError("Explicit source and dependency review is required")
        tool = self.inspect(tool_id)
        if not digest or digest != tool.digest:
            raise LibraryError("Source or metadata changed; inspect it again")
        if tool.issues:
            raise LibraryError("; ".join(tool.issues))
        self._entry(tool_id)["reviewed"] = digest
        self._entry(tool_id).pop("approved", None)
        self._save()

    def approve(self, tool_id, digest, *, confirmed=False, maya_version=None, available_dependencies=()):
        if confirmed is not True or maya_version is None:
            raise LibraryError("Explicit approval and actual Maya version are required")
        tool = self.inspect(tool_id, maya_version=maya_version, available_dependencies=available_dependencies)
        if not digest or digest != tool.digest or not tool.reviewed:
            raise LibraryError("Review the current source and metadata before approving")
        if tool.issues:
            raise LibraryError("; ".join(tool.issues))
        self._entry(tool_id)["approved"] = digest
        self._save()

    def revoke(self, tool_id):
        entry = self._entry(tool_id)
        entry.pop("approved", None)
        entry.pop("reviewed", None)
        self._save()

    def set_favorite(self, tool_id, value):
        if type(value) is not bool:
            raise LibraryError("Favorite must be true or false")
        tool = self.inspect(tool_id)
        if value and not tool.reviewed:
            raise LibraryError("Review the current tool before adding it to favorites")
        self._entry(tool_id)["favorite"] = value
        self._save()

    def execute(self, tool_id, executor, *, maya_version=None, available_dependencies=(), expected_digest=None):
        """Execute immutable, freshly checked source text using a trusted local callback.

        The callback must run on Maya's main thread and must not reopen the source
        path. Python: compile/exec the supplied text; MEL: mel.eval(supplied text).
        This function creates no subprocess, network route or background worker.
        """
        try:
            if maya_version is None or not callable(executor):
                raise LibraryError("Actual Maya version and trusted executor are required")
            tool = self.inspect(tool_id, maya_version=maya_version, available_dependencies=available_dependencies)
            if expected_digest is not None and expected_digest != tool.digest:
                raise LibraryError("Source or metadata changed after selection; inspect it again")
            if not tool.approved or tool.issues:
                raise LibraryError("Execution denied: " + ("; ".join(tool.issues) or "current source is not approved"))
            output = _Output()
            if not _EXECUTION_LOCK.acquire(blocking=False):
                raise LibraryError("Another ToolVault execution is already active")
            try:
                filename = str(self._root() / tool.relative_path)
                with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                    try:
                        value = executor(tool.language, tool.source, filename)
                    except BaseException as exc:
                        return ExecutionResult(False, "Tool execution failed", output.getvalue(),
                                               "".join(traceback.format_exception(type(exc), exc, exc.__traceback__, limit=8))[-8192:])
            finally:
                _EXECUTION_LOCK.release()
            result = "" if value is None else str(value)[:4096]
            return ExecutionResult(True, "Tool completed" + (": " + result if result else ""), output.getvalue())
        except (LibraryError, OSError) as exc:
            return ExecutionResult(False, "Execution blocked", "", str(exc)[:8192])
