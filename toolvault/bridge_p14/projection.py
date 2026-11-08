"""Bounded read-only projection of an explicitly selected P1.3 managed root.

No P1.3 constructor, recovery, writer lock, source import or execution is called.
The P1.3 desktop remains the sole persistent writer. Real Maya is always HOLD.
"""
from __future__ import annotations
import ast
from contextlib import contextmanager
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import threading
import time
import io
import tokenize

from toolvault.managed_p13 import library as p13
from .vendor import local_library_v1 as v1

V1_COMMIT = "3351cfb7abebbfbcc6c212c0b1b471a4bb89afb2"
V1_SOURCE_SHA256 = "eea444221e046d6e4b93f6a088621ef5d47e78019e81de320071d448267a1d78"
MAX_STATE = 4 * 1024 * 1024
MAX_BYTES = 64 * 1024 * 1024
MAX_FILES = 1024
MAX_OBJECTS = 128
MAX_SECONDS = 5
MAX_SOURCE_PREVIEW = 128 * 1024


class ProjectionError(ValueError):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status, self.reason = status, reason


def _digest(value):
    return hashlib.sha256(p13._json(value)).hexdigest()


def _stat(path):
    s = path.stat()
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns)


class _ValidationView:
    """Reuse only P1.3 read validators; no inherited public mutation surface."""
    _load_json = staticmethod(p13.ManagedLibrary._load_json)
    _safe_tree = p13.ManagedLibrary._safe_tree
    _entrypoints = staticmethod(p13.ManagedLibrary._entrypoints)
    _validate_metadata = staticmethod(p13.ManagedLibrary._validate_metadata)
    _settings = staticmethod(p13.ManagedLibrary._settings)
    _validate_loaded_state = p13.ManagedLibrary._validate_loaded_state
    _load_state = p13.ManagedLibrary._load_state
    _icon_data = p13.ManagedLibrary._icon_data

    def __init__(self, root, library_id, deadline):
        self.root, self.library_id, self.deadline = root, library_id, deadline
        self._verified, self._files, self._bytes = {}, 0, 0

    def _verify_object(self, version_id):
        if time.monotonic() > self.deadline:
            raise ProjectionError("STALE", "PROJECTION_TIME_LIMIT")
        if version_id in self._verified:
            return self._verified[version_id]
        if not isinstance(version_id, str) or not re.fullmatch(r"[0-9a-f]{64}", version_id):
            raise p13.LibraryError("Invalid object identity")
        manifest = self._load_json(self.root / "objects" / version_id / "manifest.json")
        files = manifest.get("files", [])
        if not isinstance(files, list):
            raise p13.LibraryError("Invalid object manifest")
        self._files += len(files)
        self._bytes += sum(item.get("size", MAX_BYTES + 1) for item in files)
        if len(self._verified) >= MAX_OBJECTS or self._files > MAX_FILES or self._bytes > MAX_BYTES:
            raise ProjectionError("STALE", "PROJECTION_SIZE_LIMIT")
        result = p13.ManagedLibrary._verify_object(self, version_id)
        self._verified[version_id] = result
        return result


class _V1MemoryView(v1.LocalLibrary):
    """Original V1 inspect/review/approval engine, with memory-only persistence.

    Never invokes LocalLibrary.__init__. Root/profile preference files are not
    created. P1.3 package IDs remain distinct from the engine's own file identity.
    """
    def __init__(self, payload_root, relative_entrypoint):
        self._state = {"version": 1, "root": str(payload_root), "tools": {}}
        self._paths = {}
        tool_id = self._id(relative_entrypoint)
        self._paths[tool_id] = relative_entrypoint
        self.tool_id = tool_id

    def _save(self):
        pass  # explicit in-memory test session only; never writes a V1 profile


def _invocation(source, language):
    """Identify only a literal top-level print fixture; no safety sandbox claim."""
    if len(source.encode("utf-8")) > MAX_SOURCE_PREVIEW:
        return "UNKNOWN", ["HOLD_UNSUPPORTED_ACTION: static invocation budget exceeded"]
    if language == "mel":
        text = re.sub(r"(?m)^\s*//[^\n]*(?:\n|$)", "", source).strip()
        literal = r'"(?:[^"\\\r\n]|\\["\\nrt])*"'
        if re.fullmatch(r"print\s+(?:" + literal + r")\s*;", text) or re.fullmatch(r"print\s*\(\s*" + literal + r"\s*\)\s*;", text):
            return "TOP_LEVEL_PRINT", []
        if re.search(r"\b(?:global\s+)?proc\b", text):
            return "FUNCTION_ONLY", ["HOLD_FUNCTION_ONLY: top-level execution does not invoke a declared procedure"]
        return "UNKNOWN", ["HOLD_UNSUPPORTED_ACTION: MEL invocation contract is not a literal print fixture"]
    try:
        tree = ast.parse(source)
    except (SyntaxError, RecursionError, MemoryError):
        return "UNKNOWN", ["HOLD_UNSUPPORTED_ACTION: Python source cannot be statically classified"]
    statements = [node for node in tree.body if not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str))]
    if statements and all(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) for node in statements):
        return "FUNCTION_ONLY", ["HOLD_FUNCTION_ONLY: top-level execution does not invoke a declared function"]
    if any(isinstance(node, (ast.Import, ast.ImportFrom)) for node in ast.walk(tree)):
        return "UNKNOWN", ["HOLD_UNSUPPORTED_ACTION: imports/dependency resolution require a package-specific design"]
    def literal_print(node):
        return (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name)
                and node.value.func.id == "print" and not node.value.keywords and bool(node.value.args)
                and all(isinstance(arg, ast.Constant) and isinstance(arg.value, (str, int, float, bool)) for arg in node.value.args))
    if statements and all(literal_print(node) for node in statements):
        return "TOP_LEVEL_PRINT", []
    return "UNKNOWN", ["HOLD_UNSUPPORTED_ACTION: only a literal top-level print fixture is modeled"]


class ReadOnlyLibrary:
    def __init__(self, root):
        if root is None:
            raise ProjectionError("UNAVAILABLE", "EXPLICIT_MANAGED_ROOT_REQUIRED")
        try:
            self.root = p13._root_path(root)
        except (p13.LibraryError, OSError, TypeError) as exc:
            raise ProjectionError("UNAVAILABLE", "UNSAFE_OR_UNAVAILABLE_MANAGED_ROOT") from exc

    @contextmanager
    def _shared(self):
        """Read-open nonblocking OS shared lock, plus P1.3's process-local lock."""
        with p13._LOCKS_GUARD:
            local = p13._LOCKS.setdefault(str(self.root), threading.Lock())
        if not local.acquire(blocking=False):
            raise ProjectionError("LOCKED", "P13_WRITER_OR_READER_BUSY")
        stream, locked = None, False
        try:
            if not self.root.is_dir() or not (self.root / ".toolvault-managed.json").is_file():
                raise ProjectionError("UNAVAILABLE", "INITIALIZED_MANAGED_ROOT_NOT_AVAILABLE")
            path = self.root / ".write.lock"
            p13._no_links(path)
            before = _stat(path)
            stream = path.open("rb")
            current = os.fstat(stream.fileno())
            if before[:2] != (current.st_dev, current.st_ino):
                raise ProjectionError("STALE", "LOCK_IDENTITY_CHANGED")
            try:
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBRLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(stream.fileno(), fcntl.LOCK_SH | fcntl.LOCK_NB)
                locked = True
            except OSError as exc:
                raise ProjectionError("LOCKED", "P13_WRITER_OWNS_LOCK") from exc
            yield
        finally:
            if stream is not None:
                if locked:
                    stream.seek(0)
                    if os.name == "nt":
                        import msvcrt
                        msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
                stream.close()
            local.release()

    @contextmanager
    def _validated(self):
        with self._shared():
            deadline = time.monotonic() + MAX_SECONDS
            p13._read(self.root / ".toolvault-managed.json", 4096)
            marker = p13.ManagedLibrary._load_json(self.root / ".toolvault-managed.json")
            library_id = marker.get("library_id")
            if marker.get("format") != p13.FORMAT or not isinstance(library_id, str) or not re.fullmatch(r"[0-9a-f]{32}", library_id):
                raise ProjectionError("CORRUPT", "INVALID_LIBRARY_MARKER")
            p13._no_links(self.root / "staging")
            if any((self.root / "staging").iterdir()):
                raise ProjectionError("STALE", "RECOVERY_REQUIRED: open the P1.3 desktop; the bridge never recovers or moves stages")
            state_path = self.root / "state.json"
            before_stat = _stat(state_path)
            before = p13._read(state_path, MAX_STATE)
            self._icon_budget(deadline)
            view = _ValidationView(self.root, library_id, deadline)
            state = view._load_state()
            yield view, state, hashlib.sha256(before).hexdigest()
            # A second fresh validation detects source/support/icon mutations too.
            self._icon_budget(deadline)
            after_view = _ValidationView(self.root, library_id, deadline)
            after_state = after_view._load_state()
            after = p13._read(state_path, MAX_STATE)
            if before != after or before_stat != _stat(state_path) or state["generation"] != after_state["generation"]:
                raise ProjectionError("STALE", "STATE_CHANGED_DURING_READ")
            if any((self.root / "staging").iterdir()):
                raise ProjectionError("STALE", "RECOVERY_REQUIRED")
            if time.monotonic() > deadline:
                raise ProjectionError("STALE", "PROJECTION_TIME_LIMIT")

    def _icon_budget(self, deadline):
        count, total = 0, 0
        directory = self.root / "icons"
        p13._no_links(directory)
        for path in directory.iterdir():
            if time.monotonic() > deadline:
                raise ProjectionError("STALE", "PROJECTION_TIME_LIMIT")
            p13._no_links(path)
            count += 1
            total += path.stat().st_size
            if count > min(MAX_FILES, MAX_OBJECTS) or total > MAX_BYTES:
                raise ProjectionError("STALE", "PROJECTION_ICON_SIZE_LIMIT")

    @staticmethod
    def _failure(exc):
        if isinstance(exc, ProjectionError):
            status, reason = exc.status, exc.reason
        elif isinstance(exc, FileNotFoundError):
            status, reason = "UNAVAILABLE", "MANAGED_LIBRARY_NOT_AVAILABLE"
        elif isinstance(exc, PermissionError):
            status, reason = "UNAVAILABLE", "MANAGED_LIBRARY_READ_DENIED"
        elif isinstance(exc, (RecursionError, MemoryError)):
            status, reason = "CORRUPT", "METADATA_ANALYSIS_RESOURCE_LIMIT"
        else:
            status, reason = "CORRUPT", "MANAGED_LIBRARY_VALIDATION_FAILED"
        return {"status": status, "reason": reason, "packages": [], "actions": [], "categories": [],
                "library_id": None, "generation": None, "state_sha256": None,
                "execution_policy": "DENY", "approval": "NOT_GRANTED", "runtime_status": "REAL_MAYA_HOLD"}

    @staticmethod
    def _action(view, state, package, version, relative, state_sha):
        manifest = view._verify_object(version["version_id"])
        records = {item["path"]: item for item in manifest["files"]}
        source = records[relative]
        sidecar = records.get(relative + ".toolvault.json")
        logical = {"library_id": view.library_id, "managed_package_id": package["package_id"], "relative_entrypoint": relative}
        return {**logical, "action_id": _digest(logical), "version_id": version["version_id"],
            "source_sha256": source["sha256"], "closure_sha256": version["version_id"],
            "closure_hash_scope": "Complete P1.3 payload path/size/SHA-256 manifest, not source file alone",
            "sidecar_sha256": sidecar["sha256"] if sidecar else None,
            "trust_revision": package["trust_revision"], "generation": state["generation"], "state_sha256": state_sha,
            "title": package["title"], "category": package["category"], "favorite": package["favorite"],
            "enabled": package["enabled"], "language": source["language"], "source_size": source["size"],
            "hold_reasons": ["REAL_MAYA_HOLD"] + ([] if package["enabled"] else ["HOLD_PACKAGE_DISABLED"]),
            "execution_policy": "DENY", "approval": "NOT_GRANTED", "runtime_status": "REAL_MAYA_HOLD"}

    def _projection(self, view, state, state_sha):
        packages = [copy.deepcopy(package) for package in state["packages"].values() if not package["removed"]]
        actions = []
        for package in packages:
            version = next(v for v in package["versions"] if v["version_id"] == package["current_version"])
            for relative in version["entrypoints"]:
                actions.append(self._action(view, state, package, version, relative, state_sha))
        return {"status": "AVAILABLE" if packages else "EMPTY", "reason": "VERIFIED_READ_ONLY_METADATA" if packages else "NO_CURRENT_INSTALLED_PACKAGES",
            "library_id": view.library_id, "generation": state["generation"], "state_sha256": state_sha,
            "packages": packages, "actions": actions, "categories": copy.deepcopy(state["categories"]),
            "execution_policy": "DENY", "approval": "NOT_GRANTED", "runtime_status": "REAL_MAYA_HOLD"}

    def snapshot(self):
        try:
            with self._validated() as (view, state, state_sha):
                result = self._projection(view, state, state_sha)
            return result
        except (ProjectionError, p13.LibraryError, OSError, KeyError, TypeError, ValueError, RecursionError, MemoryError) as exc:
            return self._failure(exc)

    def _inspect_locked(self, view, state, state_sha, action_id, maya_version, available_dependencies):
        data = self._projection(view, state, state_sha)
        action = next((a for a in data["actions"] if a["action_id"] == action_id), None)
        if action is None:
            raise ProjectionError("STALE", "REGISTERED_ACTION_NO_LONGER_CURRENT")
        package = state["packages"][action["managed_package_id"]]
        version = next(v for v in package["versions"] if v["version_id"] == action["version_id"])
        payload = self.root / "objects" / action["version_id"] / "payload"
        facade = _V1MemoryView(payload, action["relative_entrypoint"])
        raw = p13._read(payload / action["relative_entrypoint"], p13.MAX_MEMBER)
        if hashlib.sha256(raw).hexdigest() != action["source_sha256"]:
            raise ProjectionError("CORRUPT", "SOURCE_CHANGED_AFTER_MANIFEST_VALIDATION")
        source = raw[:MAX_SOURCE_PREVIEW].decode("utf-8-sig", errors="replace")
        analysis_hold = len(raw) > MAX_SOURCE_PREVIEW
        if not analysis_hold and action["language"] == "python":
            try:
                analysis_hold = any(index >= 12000 for index, _ in enumerate(tokenize.generate_tokens(io.StringIO(source).readline)))
            except (tokenize.TokenError, SyntaxError, RecursionError, MemoryError):
                analysis_hold = True
        if analysis_hold:
            invocation, reasons = "UNKNOWN", ["HOLD_UNSUPPORTED_ACTION: static analysis byte/token budget reached"]
        else:
            invocation, reasons = _invocation(source, action["language"])
        # Keep exact V1 bytes unchanged: arbitrary/complex code uses its existing
        # metadata-only path, never its unbounded legacy ast.parse branch.
        inspection_scope = "FULL_V1_FIXTURE_INSPECTION"
        if analysis_hold or invocation != "TOP_LEVEL_PRINT":
            tool = facade._snapshot(facade.tool_id, action["relative_entrypoint"], validate=False)
            inspection_scope = "METADATA_ONLY_UNSUPPORTED_ACTION"
        else:
            try:
                tool = facade.inspect(facade.tool_id, maya_version=maya_version, available_dependencies=available_dependencies)
            except (RecursionError, MemoryError):
                tool = facade._snapshot(facade.tool_id, action["relative_entrypoint"], validate=False)
                reasons.append("HOLD_UNSUPPORTED_ACTION: V1 analysis resource limit")
                inspection_scope = "METADATA_ONLY_RESOURCE_HOLD"
        holds = list(action["hold_reasons"])
        source_members = [f for f in version["files"] if Path(f["path"]).suffix.lower() in {".py", ".mel"}]
        if len(source_members) != 1:
            holds.append("HOLD_UNSUPPORTED_ACTION: multi-file packages require reviewed import/dependency closure design")
        holds.extend(reasons)
        if action["source_size"] > MAX_SOURCE_PREVIEW:
            holds.append("HOLD_UNSUPPORTED_ACTION: displayed source is truncated")
        if not action["sidecar_sha256"]:
            holds.append("HOLD_SIDECAR_REQUIRED")
        if tool.dependencies:
            holds.append("HOLD_UNSUPPORTED_ACTION: declared dependencies are not supported by the standalone fixture contract")
        if tool.issues:
            holds.extend("HOLD_V1_INSPECTION: " + issue for issue in tool.issues)
        binding = {key: action[key] for key in ("library_id", "managed_package_id", "version_id", "relative_entrypoint", "source_sha256", "closure_sha256", "sidecar_sha256", "trust_revision", "generation", "state_sha256")}
        binding["v1_tool_id"] = facade.tool_id
        binding["v1_digest"] = tool.digest
        result = {**action, "status": "AVAILABLE", "source": source, "source_truncated": len(raw) > MAX_SOURCE_PREVIEW,
            "invocation_contract": invocation, "hold_reasons": list(dict.fromkeys(holds)), "v1_tool_id": facade.tool_id,
            "v1_digest": tool.digest, "binding": binding, "binding_sha256": _digest(binding),
            "dependencies": list(tool.dependencies), "compatibility": {"maya_min": tool.maya_min, "maya_max": tool.maya_max,
                "version_supplied": maya_version, "test_status": "NOT_RUN", "inspection_scope": inspection_scope}, "v1_issues": list(tool.issues),
            "v1_source_pin": V1_COMMIT, "v1_source_sha256": V1_SOURCE_SHA256}
        return result, facade

    def inspect_action(self, action_id, maya_version="2026.3", available_dependencies=()):
        try:
            with self._validated() as (view, state, state_sha):
                result, _ = self._inspect_locked(view, state, state_sha, action_id, maya_version, available_dependencies)
            return result
        except (ProjectionError, p13.LibraryError, v1.LibraryError, OSError, KeyError, TypeError, ValueError, RecursionError, MemoryError) as exc:
            return {**self._failure(exc), "action_id": action_id, "source": "", "hold_reasons": ["REAL_MAYA_HOLD", str(exc)[:240]]}

    def source_text(self, action_id):
        return self.inspect_action(action_id).get("source", "")

    def icon_bytes(self, managed_package_id):
        try:
            with self._validated() as (view, state, state_sha):
                package = state["packages"].get(managed_package_id)
                if not package or package["removed"] or not package["icon"]:
                    return None
                result = view._icon_data(package, package["icon"])
            return result
        except (ProjectionError, p13.LibraryError, OSError, KeyError, TypeError, ValueError, RecursionError, MemoryError):
            return None
