"""Strict offline ZIP intake and transactional owner-managed source library.

No inventoried source is imported or executed. No Maya, subprocess or network API.
This is a personal same-account store, not protection against a malicious process
that can replace directory ancestors while this process operates.
"""
from __future__ import annotations
import ast
import binascii
from contextlib import contextmanager
import copy
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import struct
import threading
import tokenize
import unicodedata
import uuid
import zipfile
import zlib

MAX_ARCHIVE = 8 * 1024 * 1024
MAX_MEMBER = 4 * 1024 * 1024
MAX_TOTAL = 32 * 1024 * 1024
MAX_FILES = 256
MAX_DEPTH = 8
MAX_RATIO = 100
MAX_ICON = 2 * 1024 * 1024
FORMAT = "toolvault-managed-p13@1"
DEFAULT_CATEGORIES = ["Model", "Sculpt", "UV", "Rig", "Anim", "Export", "System", "Unsorted"]
TEXT_SUFFIXES = {".py", ".mel", ".txt", ".md", ".json", ".mod"}
_LOCKS = {}
_LOCKS_GUARD = threading.Lock()
_HEX = re.compile(r"[0-9a-f]{64}\Z")


class LibraryError(ValueError):
    """Fail-closed input, store-integrity or concurrency error."""


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _json(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _now():
    return datetime.now(timezone.utc).isoformat()


def _text(value, label, limit=256, empty=False):
    if not isinstance(value, str) or len(value) > limit or (not empty and not value.strip()) or any(ord(c) < 32 and c not in "\n\t" for c in value):
        raise LibraryError("Invalid " + label)
    return value.strip()


def _category(value):
    value = _text(value, "category", 64)
    if value.casefold() == "all":
        raise LibraryError("All is reserved for the all-categories filter")
    return value


def _no_links(path, *, missing=False):
    path = Path(path)
    for component in reversed((path, *path.parents)):
        try:
            info = component.lstat()
        except FileNotFoundError:
            if missing:
                continue
            raise LibraryError("Managed path is missing") from None
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise LibraryError("Links and reparse points are not permitted")
        if stat.S_ISREG(info.st_mode) and info.st_nlink != 1:
            raise LibraryError("Hard-linked files are not permitted")


def _root_path(value):
    raw = os.fspath(value)
    path = Path(raw)
    if not path.is_absolute() or raw.startswith(("\\\\", "//")) or ".." in path.parts:
        raise LibraryError("Choose an explicit absolute local managed root")
    _no_links(path, missing=True)
    for component in path.parts[1:]:
        _name(component)
    if any(re.fullmatch(r"maya(?:[_-]?\d{4})?", p, re.I) for p in path.parts):
        raise LibraryError("Maya installation/profile roots cannot be managed libraries")
    protected = [Path.home(), Path.home() / "Documents/maya"]
    for key in ("USERPROFILE", "MAYA_APP_DIR", "SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData"):
        if os.environ.get(key):
            base = Path(os.environ[key])
            protected.append(base / "Documents/maya" if key == "USERPROFILE" else base)
    # Home itself/ancestors are forbidden; ordinary descendants of Home are valid
    # except Maya/system roots. No guessed production path is created or written.
    absolute = Path(os.path.abspath(path))
    for root in protected:
        root = Path(os.path.abspath(root))
        if absolute == root or root.is_relative_to(absolute) or (root != Path.home() and absolute.is_relative_to(root)):
            raise LibraryError("Managed root overlaps a protected directory")
    if any((parent / ".git").exists() for parent in (absolute, *absolute.parents)):
        raise LibraryError("Managed payloads must live outside source checkouts")
    if os.name == "nt":
        import ctypes
        if ctypes.windll.kernel32.GetDriveTypeW(str(absolute.anchor)) != 3:
            raise LibraryError("Managed library requires a local fixed drive")
    return absolute


def _read(path, cap):
    _no_links(path)
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > cap:
        raise LibraryError("File is not ordinary or exceeds its byte limit")
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        if (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino):
            raise LibraryError("File identity changed while opening")
        data = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    _no_links(path)
    end = path.stat()
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns)
    if len(data) > cap or identity(before) != identity(after) or identity(after) != identity(end):
        raise LibraryError("File changed during bounded inspection")
    return data


def _name(value, directory=False):
    if not isinstance(value, str) or not value or "\0" in value or "\\" in value or value.startswith("/"):
        raise LibraryError("Unsafe archive member name")
    if directory and value.endswith("/"):
        value = value[:-1]
    parts = value.split("/")
    if len(parts) > MAX_DEPTH or any(not p or p in {".", ".."} or p != p.strip() or p.endswith((".", " ")) for p in parts):
        raise LibraryError("Unsafe archive path component or depth")
    if unicodedata.normalize("NFC", value) != value:
        raise LibraryError("Noncanonical Unicode archive path")
    for p in parts:
        if len(p) > 120 or any(c in '<>:"|?*' or ord(c) < 32 or unicodedata.category(c) == "Cf" for c in p):
            raise LibraryError("Windows device/ADS/control path is not supported")
        base = p.split(".", 1)[0].rstrip(" .")
        if re.fullmatch(r"(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|COM[1-9¹²³]|LPT[1-9¹²³])", base, re.I):
            raise LibraryError("Reserved Windows filename")
    return "/".join(parts)


def validate_declared_sizes(infos):
    """Narrow GT Tools MIT adaptation, not its importer.

    TrevisanGMW/gt-tools b4bb26fe9a18940ef2923dc2008d42cb80670dec,
    ScriptLibraryArchiveService._validate_archive_sizes; archive Git blob
    53f630182d3fa699a16061258836ce107b9e88ef. See THIRD_PARTY_NOTICES.md.
    Changes: explicit ToolVault budgets/count and early cumulative refusal.
    Actual streamed byte counts are independently verified below.
    """
    if len(infos) > MAX_FILES:
        raise LibraryError("Archive member-count limit exceeded")
    total_size = 0
    for info in infos:
        total_size += info.file_size
        if info.file_size > MAX_MEMBER or info.file_size < 0:
            raise LibraryError("Archive member exceeds its declared size limit")
        if total_size > MAX_TOTAL:
            raise LibraryError("Archive expanded-size limit exceeded")


def _png(data):
    if not isinstance(data, bytes) or len(data) > MAX_ICON or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise LibraryError("Only bounded PNG icons are supported")
    pos, chunks, compressed, dimensions = 8, [], bytearray(), None
    while pos < len(data):
        if pos + 12 > len(data):
            raise LibraryError("Truncated PNG")
        size = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        if size > MAX_ICON or pos + size + 12 > len(data):
            raise LibraryError("Invalid PNG chunk size")
        body = data[pos + 8:pos + 8 + size]
        crc = struct.unpack(">I", data[pos + 8 + size:pos + 12 + size])[0]
        if binascii.crc32(kind + body) & 0xffffffff != crc:
            raise LibraryError("PNG CRC mismatch")
        if kind not in {b"IHDR", b"IDAT", b"IEND", b"PLTE", b"tRNS", b"pHYs", b"sRGB", b"gAMA", b"cHRM", b"bKGD"}:
            raise LibraryError("Unsupported PNG metadata/animation chunk")
        if kind == b"IHDR":
            if chunks or size != 13:
                raise LibraryError("Invalid PNG header ordering")
            width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", body)
            if not 0 < width <= 2048 or not 0 < height <= 2048 or depth != 8 or color not in {0, 2, 4, 6} or compression or filtering or interlace:
                raise LibraryError("PNG must be noninterlaced 8-bit, at most 2048 squared")
            dimensions = (width, height, {0: 1, 2: 3, 4: 2, 6: 4}[color])
        elif kind == b"IDAT":
            compressed.extend(body)
        elif kind == b"IEND":
            if size or pos + 12 != len(data):
                raise LibraryError("PNG has trailing data")
        chunks.append(kind)
        pos += size + 12
    if not dimensions or not compressed or not chunks or chunks[-1] != b"IEND":
        raise LibraryError("Incomplete PNG")
    width, height, channels = dimensions
    expected = (width * channels + 1) * height
    decoder = zlib.decompressobj()
    try:
        pixels = decoder.decompress(bytes(compressed), expected + 1)
    except zlib.error as exc:
        raise LibraryError("Invalid PNG image stream") from exc
    if len(pixels) != expected or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        raise LibraryError("PNG decoded size mismatch")
    if any(pixels[i] > 4 for i in range(0, expected, width * channels + 1)):
        raise LibraryError("Invalid PNG filter")
    return data


def _inspect(data, source_name):
    if len(data) > MAX_ARCHIVE:
        raise LibraryError("ZIP byte limit exceeded")
    files, contents, entries, deps, warnings, blocked = [], {}, [], set(), [], []
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            validate_declared_sizes(infos)
            names, implicit_dirs, expanded = {}, {}, 0
            for info in infos:
                if info.orig_filename != info.filename or "\0" in info.orig_filename:
                    raise LibraryError("NUL/truncated archive filename")
                path = _name(info.orig_filename, info.is_dir())
                key = path.casefold()
                if key in names:
                    raise LibraryError("Duplicate or case-colliding archive members")
                mode = info.external_attr >> 16
                kind = stat.S_IFMT(mode)
                if kind not in {0, stat.S_IFREG, stat.S_IFDIR} or info.flag_bits & 1 or info.external_attr & 0x400:
                    raise LibraryError("Symlink/device/encrypted archive member")
                if kind and (kind == stat.S_IFDIR) != info.is_dir() or info.external_attr & 0x10 and not info.is_dir():
                    raise LibraryError("Conflicting directory/file archive attributes")
                if info.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}:
                    raise LibraryError("Unsupported ZIP compression")
                extra = info.extra
                while extra:
                    if len(extra) < 4:
                        raise LibraryError("Malformed ZIP extra fields")
                    tag, size = struct.unpack("<HH", extra[:4])
                    if len(extra) < size + 4 or tag != 0x5455 or size not in {5, 9, 13}:
                        raise LibraryError("Unknown ZIP link/reparse/extra metadata")
                    extra = extra[4 + size:]
                components = path.split("/")
                for n in range(1, len(components)):
                    original = "/".join(components[:n]); prefix = original.casefold()
                    if names.get(prefix) == "file" or prefix in implicit_dirs and implicit_dirs[prefix] != original:
                        raise LibraryError("File/directory prefix or case collision")
                    implicit_dirs[prefix] = original
                if not info.is_dir() and key in implicit_dirs:
                    raise LibraryError("File collides with an archive directory")
                if key in implicit_dirs and implicit_dirs[key] != path:
                    raise LibraryError("Case-colliding directory spelling")
                names[key] = "dir" if info.is_dir() else "file"
                if info.is_dir():
                    if info.file_size:
                        raise LibraryError("Directory member has payload bytes")
                    implicit_dirs[key] = path
                    continue
                suffix = Path(path).suffix.lower()
                if suffix not in TEXT_SUFFIXES | {".png"}:
                    raise LibraryError("Unsupported binary/nested/installer member: " + path)
                if Path(path).name.casefold() in {"usersetup.py", "usersetup.mel", "setup.py", "install.py", "installer.py"}:
                    blocked.append("Startup/installer hook requires separate manual review: " + path)
                if suffix == ".mod":
                    blocked.append("Native Maya module registration is not installed by P1.3: " + path)
                if info.file_size / max(1, info.compress_size) > MAX_RATIO:
                    raise LibraryError("ZIP compression-ratio limit exceeded")
                chunks, size = [], 0
                with archive.open(info) as member:
                    while True:
                        chunk = member.read(min(65536, MAX_MEMBER - size + 1))
                        if not chunk:
                            break
                        size += len(chunk); expanded += len(chunk)
                        if size > MAX_MEMBER or expanded > MAX_TOTAL:
                            raise LibraryError("Actual expanded ZIP bytes exceed limits")
                        chunks.append(chunk)
                raw = b"".join(chunks)
                if len(raw) != info.file_size:
                    raise LibraryError("ZIP declared/actual member size mismatch")
                language, role, symbols = None, "support", []
                if suffix == ".png":
                    _png(raw); role = "icon"
                else:
                    if b"\0" in raw or raw.startswith((b"MZ", b"PK\x03\x04", b"\x7fELF")):
                        raise LibraryError("Disguised binary/nested payload")
                    try:
                        text = raw.decode("utf-8-sig")
                    except UnicodeError as exc:
                        raise LibraryError("Only UTF-8 source/text packages are supported") from exc
                    if suffix in {".py", ".mel"}:
                        language = "python" if suffix == ".py" else "mel"
                        role = "support" if Path(path).name == "__init__.py" or Path(path).name.startswith("test_") else "entrypoint_candidate"
                        if suffix == ".py":
                            try:
                                if len(raw) > 128 * 1024:
                                    warnings.append("Static analysis byte budget reached; manual source review required: " + path)
                                elif any(index >= 12000 for index, _ in enumerate(tokenize.generate_tokens(io.StringIO(text).readline))):
                                    warnings.append("Static analysis token budget reached; dependency hints incomplete: " + path)
                                else:
                                    tree = ast.parse(text, filename=path)
                                    symbols = [node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))]
                                    for node in ast.walk(tree):
                                        if isinstance(node, ast.Import): deps.update(alias.name for alias in node.names)
                                        elif isinstance(node, ast.ImportFrom): deps.add(node.module or ".")
                            except (SyntaxError, tokenize.TokenError, RecursionError, MemoryError) as exc:
                                warnings.append(f"Python syntax/analysis needs review: {path}:{getattr(exc, 'lineno', 'unknown')}")
                                role = "syntax_blocked"
                        if role == "entrypoint_candidate":
                            entries.append({"path": path, "language": language, "symbols": symbols})
                    elif Path(path).name.casefold().startswith(("readme", "license", "copying")):
                        role = "documentation"
                contents[path] = raw
                files.append({"path": path, "size": len(raw), "sha256": _hash(raw), "language": language, "role": role})
    except (zipfile.BadZipFile, RuntimeError, OSError, NotImplementedError, EOFError, zlib.error) as exc:
        raise LibraryError("Unreadable or corrupt ZIP: " + str(exc)[:160]) from exc
    if not files:
        raise LibraryError("Empty package")
    if not entries:
        blocked.append("No selectable Python/MEL entrypoint candidate")
    warnings.extend(["Compatibility with Maya/Qt is UNKNOWN; no code was imported or executed.",
                     "Install copies into this managed library only. Execution remains DENY."])
    words = " ".join([source_name, *contents]).casefold()
    category = next((value for token, value in [("uv", "UV"), ("rig", "Rig"), ("anim", "Anim"), ("export", "Export"), ("model", "Model"), ("pivot", "Model"), ("sculpt", "Sculpt")] if token in words), "Unsorted")
    content_hash = _hash(_json(sorted(({"path": f["path"], "size": f["size"], "sha256": f["sha256"]} for f in files), key=lambda f: f["path"])))
    preview = {"source_name": source_name, "title": Path(source_name).stem, "category_suggestion": category,
               "archive_sha256": _hash(data), "content_sha256": content_hash, "files": sorted(files, key=lambda f: f["path"]),
               "entrypoints": entries, "dependencies": sorted(deps), "warnings": warnings,
               "blocked": bool(blocked), "blocked_reasons": blocked,
               "package_type": "MAYA_MODULE_HOLD" if any(Path(p).suffix.lower() == ".mod" for p in contents) else "MULTI_FILE" if len(files) > 1 else "STANDALONE"}
    return preview, contents


class ManagedLibrary:
    def __init__(self, root, create=False):
        if type(create) is not bool:
            raise LibraryError("Initialize flag must be boolean")
        self.root = _root_path(root)
        self._previews = {}
        self.maintenance_warnings = []
        if create:
            if self.root.exists() and any(self.root.iterdir()):
                raise LibraryError("Initialize only a new or empty owner-selected root")
            self.root.mkdir(parents=True, exist_ok=True)
            _no_links(self.root)
            self.library_id = uuid.uuid4().hex
            for name in ("objects", "icons", "staging", "quarantine"):
                (self.root / name).mkdir()
            self._write_new(self.root / ".write.lock", b"0")
            self._write_new(self.root / ".toolvault-managed.json", _json({"format": FORMAT, "library_id": self.library_id,
                "root_key": _hash(os.path.normcase(str(self.root)).encode("utf-8"))}))
            self._write_new(self.root / "state.json", _json({"format": FORMAT, "library_id": self.library_id, "generation": 0,
                "packages": {}, "categories": DEFAULT_CATEGORIES, "settings": {}}))
        marker = self._load_json(self.root / ".toolvault-managed.json")
        if marker.get("format") != FORMAT or marker.get("root_key") != _hash(os.path.normcase(str(self.root)).encode("utf-8")) or not re.fullmatch(r"[0-9a-f]{32}", str(marker.get("library_id"))):
            raise LibraryError("Unrecognized managed-root ownership marker")
        self.library_id = marker["library_id"]
        with self._locked():
            self._recover_stages()
            self._load_state()

    @staticmethod
    def _write_new(path, data):
        _no_links(path.parent)
        with path.open("xb") as stream:
            stream.write(data); stream.flush(); os.fsync(stream.fileno())

    @staticmethod
    def _load_json(path):
        try:
            def pairs(items):
                result = {}
                for key, value in items:
                    if key in result: raise ValueError("duplicate metadata key")
                    result[key] = value
                return result
            def constant(value):
                raise ValueError("nonfinite metadata number")
            value = json.loads(_read(path, MAX_TOTAL), object_pairs_hook=pairs, parse_constant=constant)
            if not isinstance(value, dict): raise ValueError()
            return value
        except (ValueError, OSError) as exc:
            raise LibraryError("Managed metadata is invalid; preserve it for review") from exc

    @contextmanager
    def _locked(self):
        _no_links(self.root)
        with _LOCKS_GUARD:
            lock = _LOCKS.setdefault(str(self.root), threading.Lock())
        if not lock.acquire(blocking=False):
            raise LibraryError("Another managed-library operation is active")
        stream = None
        locked = False
        try:
            lock_path = self.root / ".write.lock"
            _no_links(lock_path)
            before = lock_path.stat()
            stream = lock_path.open("r+b")
            current = os.fstat(stream.fileno())
            if (before.st_dev, before.st_ino) != (current.st_dev, current.st_ino):
                raise LibraryError("Writer-lock identity changed")
            try:
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
            except OSError as exc:
                raise LibraryError("Another process owns the managed-library writer lock") from exc
            yield
        finally:
            if stream:
                if locked:
                    stream.seek(0)
                    if os.name == "nt":
                        import msvcrt
                        msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
                stream.close()
            lock.release()

    def _safe_tree(self, root):
        _no_links(root)
        found = []
        count = 0
        def refused(error):
            raise LibraryError("Cannot completely enumerate a managed object") from error
        for directory, dirs, files in os.walk(root, followlinks=False, onerror=refused):
            for name in dirs + files:
                count += 1
                if count > MAX_FILES * (MAX_DEPTH + 1) + 8:
                    raise LibraryError("Managed object tree exceeds its structural limit")
                path = Path(directory) / name
                _no_links(path)
                if path.is_file(): found.append(path)
        return found

    def _recover_stages(self):
        for parent in ("objects", "icons", "staging", "quarantine"):
            _no_links(self.root / parent)
        for stage in (self.root / "staging").iterdir():
            if not stage.is_dir() or not re.fullmatch(r"stage-[0-9a-f]{32}", stage.name):
                raise LibraryError("Unknown staging artifact; manual review required")
            self._safe_tree(stage)
            owner = self._load_json(stage / ".owner.json")
            if owner.get("library_id") != self.library_id or owner.get("stage") != stage.name:
                raise LibraryError("Unowned staging artifact; no cleanup performed")
            os.replace(stage, self.root / "quarantine" / stage.name)

    def _verify_object(self, version_id):
        if not isinstance(version_id, str) or not _HEX.fullmatch(version_id):
            raise LibraryError("Invalid immutable object ID")
        directory = self.root / "objects" / version_id
        manifest = self._load_json(directory / "manifest.json")
        if manifest.get("version_id") != version_id or manifest.get("library_id") != self.library_id:
            raise LibraryError("Version object ownership mismatch")
        files = manifest.get("files")
        if not isinstance(files, list) or not files or len(files) > MAX_FILES:
            raise LibraryError("Invalid version file manifest")
        expected = set()
        for item in files:
            path = _name(item["path"])
            expected.add(path)
            raw = _read(directory / "payload" / path, MAX_MEMBER)
            if len(raw) != item["size"] or _hash(raw) != item["sha256"]:
                raise LibraryError("Managed payload corruption; mutation refused")
        actual = {p.relative_to(directory / "payload").as_posix() for p in self._safe_tree(directory / "payload")}
        digest = _hash(_json(sorted(({"path": f["path"], "size": f["size"], "sha256": f["sha256"]} for f in files), key=lambda f: f["path"])))
        if actual != expected or digest != version_id:
            raise LibraryError("Immutable version manifest/file set changed")
        if {p.relative_to(directory).as_posix() for p in self._safe_tree(directory)} != {"manifest.json", *["payload/" + p for p in expected]}:
            raise LibraryError("Unknown file inside immutable version object")
        return manifest

    def _load_state(self):
        try:
            return self._validate_loaded_state()
        except LibraryError:
            raise
        except (KeyError, TypeError, ValueError, OSError) as exc:
            raise LibraryError("Managed state is corrupt; preserve it for review") from exc

    def _validate_loaded_state(self):
        marker = self._load_json(self.root / ".toolvault-managed.json")
        if marker != {"format": FORMAT, "library_id": self.library_id, "root_key": _hash(os.path.normcase(str(self.root)).encode("utf-8"))}:
            raise LibraryError("Managed root ownership marker changed")
        allowed = {".toolvault-managed.json", ".write.lock", "state.json", "objects", "icons", "staging", "quarantine"}
        if {path.name for path in self.root.iterdir()} != allowed:
            raise LibraryError("Unexpected file/directory in managed root")
        state = self._load_json(self.root / "state.json")
        if state.get("format") != FORMAT or state.get("library_id") != self.library_id or not isinstance(state.get("packages"), dict) or type(state.get("generation")) is not int or state["generation"] < 0:
            raise LibraryError("Managed state identity/schema mismatch")
        for object_dir in (self.root / "objects").iterdir():
            self._verify_object(object_dir.name)
        for icon in (self.root / "icons").iterdir():
            if not re.fullmatch(r"[0-9a-f]{64}\.png", icon.name):
                raise LibraryError("Unknown icon-store object")
            raw = _read(icon, MAX_ICON); _png(raw)
            if _hash(raw) != icon.stem: raise LibraryError("Icon-store digest mismatch")
        for package_id, package in state["packages"].items():
            if not re.fullmatch(r"pkg-[0-9a-f]{32}", package_id) or package.get("package_id") != package_id:
                raise LibraryError("Invalid package identity")
            if package.get("execution_policy") != "DENY" or package.get("approval") != "NOT_GRANTED":
                raise LibraryError("Managed library cannot retain execution approval")
            if type(package.get("enabled")) is not bool or type(package.get("removed")) is not bool or type(package.get("trust_revision")) is not int or package["trust_revision"] < 0:
                raise LibraryError("Invalid package lifecycle metadata")
            versions = package.get("versions")
            if not isinstance(versions, list): raise LibraryError("Invalid package version history")
            ids = {version["version_id"] for version in versions}
            if len(ids) != len(versions): raise LibraryError("Duplicate version history")
            for version in versions:
                manifest = self._verify_object(version["version_id"])
                if version["files"] != manifest["files"]: raise LibraryError("State and immutable file manifest differ")
                self._entrypoints(version["entrypoints"], manifest["files"])
            if package.get("removed"):
                if package.get("current_version") is not None or package.get("enabled") is not False:
                    raise LibraryError("Removed package retains an active version")
            elif package.get("current_version") not in ids:
                raise LibraryError("Active version is missing")
            self._validate_metadata(package, package)
            if package.get("icon", "") and package["icon"].startswith("blob:"):
                self._icon_data(package, package["icon"])
        if not isinstance(state.get("categories"), list) or len(state["categories"]) > 128 or len(set(state["categories"])) != len(state["categories"]):
            raise LibraryError("Invalid category registry")
        for category in state["categories"]: _category(category)
        self._settings(state.get("settings"))
        return state

    @staticmethod
    def _entrypoints(paths, files):
        if not isinstance(paths, list) or not paths or len(paths) > 64 or len(set(paths)) != len(paths):
            raise LibraryError("Choose one or more explicit entrypoint paths")
        eligible = {f["path"] for f in files if f["role"] == "entrypoint_candidate"}
        if any(not isinstance(path, str) or path not in eligible for path in paths):
            raise LibraryError("Entrypoint is not an inspected Python/MEL candidate")
        return list(paths)

    def _new_stage(self):
        stage = self.root / "staging" / ("stage-" + uuid.uuid4().hex)
        _no_links(stage.parent)
        stage.mkdir()
        self._write_new(stage / ".owner.json", _json({"library_id": self.library_id, "stage": stage.name}))
        return stage

    def _commit_state(self, state, stage):
        if len(state["categories"]) > 128 or len(set(state["categories"])) != len(state["categories"]):
            raise LibraryError("Category limit exceeded or duplicate category")
        for category in state["categories"]: _category(category)
        self._settings(state["settings"])
        for package in state["packages"].values():
            self._validate_metadata(package, package)
        state["generation"] += 1
        encoded = _json(state)
        if len(encoded) > MAX_TOTAL:
            raise LibraryError("Managed state byte limit exceeded before commit")
        temporary = stage / "next-state.json"
        self._write_new(temporary, encoded)
        _no_links(self.root / "state.json")
        os.replace(temporary, self.root / "state.json")  # sole commit point

    def _finish_stage(self, stage):
        # Retain interrupted and completed transaction receipts; no recursive delete.
        if stage.exists():
            self._safe_tree(stage)
            os.replace(stage, self.root / "quarantine" / stage.name)

    def _mutate(self, callback):
        with self._locked():
            self._recover_stages()
            state = self._load_state()
            stage = self._new_stage()
            committed = False
            try:
                result = callback(state, stage)
                self._commit_state(state, stage)
                committed = True
            finally:
                try:
                    self._finish_stage(stage)
                except (OSError, LibraryError) as exc:
                    if not committed:
                        raise
                    self.maintenance_warnings.append("Transaction committed; receipt quarantine is pending: " + type(exc).__name__)
            result = copy.deepcopy(result)
            if committed and self.maintenance_warnings and isinstance(result, dict):
                result["maintenance_warning"] = self.maintenance_warnings[-1]
            return result

    def inspect_zip(self, path):
        source = Path(path)
        if not source.is_absolute() or source.suffix.casefold() != ".zip":
            raise LibraryError("Select an absolute local ZIP path")
        if str(source).startswith(("\\\\", "//")):
            raise LibraryError("Network ZIP sources are not supported")
        for component in source.parts[1:]:
            _name(component)
        if os.name == "nt":
            import ctypes
            if ctypes.windll.kernel32.GetDriveTypeW(str(source.anchor)) != 3:
                raise LibraryError("Choose a ZIP on a local fixed drive")
        data = _read(source, MAX_ARCHIVE)
        preview, contents = _inspect(data, source.name)
        if len(self._previews) >= 4:
            self._previews.pop(next(iter(self._previews)))
        token = uuid.uuid4().hex
        preview["token"] = token
        self._previews[token] = (copy.deepcopy(preview), contents)
        return copy.deepcopy(preview)

    def preview_text(self, token, path):
        try: _, contents = self._previews[token]
        except KeyError: raise LibraryError("Preview expired; inspect again") from None
        if not isinstance(path, str) or path not in contents or Path(path).suffix.lower() not in TEXT_SUFFIXES or len(contents[path]) > 128 * 1024:
            raise LibraryError("Text preview is unavailable or too large")
        return contents[path].decode("utf-8-sig")

    @staticmethod
    def _package(state, package_id):
        try: return state["packages"][package_id]
        except (KeyError, TypeError): raise LibraryError("Unknown package ID") from None

    @staticmethod
    def _revoke(package):
        package["execution_policy"] = "DENY"
        package["approval"] = "NOT_GRANTED"
        package["trust_revision"] = package.get("trust_revision", 0) + 1

    def install(self, token, title, category, entrypoints, update_package_id=None, *, confirmed=False):
        if confirmed is not True: raise LibraryError("Explicit installation confirmation is required")
        try: preview, contents = self._previews[token]
        except (KeyError, TypeError): raise LibraryError("Preview expired; inspect again") from None
        if preview["blocked"]: raise LibraryError("; ".join(preview["blocked_reasons"]))
        title = _text(title, "title", 128); category = _category(category)
        chosen = self._entrypoints(entrypoints, preview["files"])
        version_id = preview["content_sha256"]
        def action(state, stage):
            restored = False
            if update_package_id is None:
                package = None
                for package in state["packages"].values():
                    if any(v["version_id"] == version_id for v in package["versions"]):
                        if not package["removed"]:
                            return {**package, "deduplicated": True, "matched_version": version_id}
                        restored = True
                        break
                else:
                    package = None
                if package is None:
                    package_id = "pkg-" + uuid.uuid4().hex
                    package = {"package_id": package_id, "title": title, "category": category, "description": "", "tags": [],
                        "favorite": False, "icon": None, "enabled": True, "removed": False, "current_version": None, "versions": [],
                        "execution_policy": "DENY", "approval": "NOT_GRANTED", "trust_revision": 0}
                    state["packages"][package_id] = package
            else:
                package = self._package(state, update_package_id)
                if any(other["package_id"] != update_package_id and not other["removed"] and any(v["version_id"] == version_id for v in other["versions"]) for other in state["packages"].values()):
                    raise LibraryError("Content already belongs to another package; resolve the update conflict")
            object_dir = self.root / "objects" / version_id
            if not object_dir.exists():
                staged_object = stage / "object"
                (staged_object / "payload").mkdir(parents=True)
                for path, raw in contents.items():
                    target = staged_object / "payload" / path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    self._write_new(target, raw)
                    if _hash(_read(target, MAX_MEMBER)) != _hash(raw): raise LibraryError("Staged payload digest mismatch")
                manifest = {"library_id": self.library_id, "version_id": version_id, "files": preview["files"]}
                self._write_new(staged_object / "manifest.json", _json(manifest))
                _no_links(self.root / "objects")
                os.replace(staged_object, object_dir)
            self._verify_object(version_id)
            version = next((v for v in package["versions"] if v["version_id"] == version_id), None)
            if version is None:
                version = {"version_id": version_id, "content_sha256": version_id, "archive_sha256": preview["archive_sha256"],
                    "source_name": preview["source_name"], "created_at": _now(), "files": preview["files"], "entrypoints": chosen}
                package["versions"].append(copy.deepcopy(version))
            elif update_package_id is not None:
                # Action choice is owner metadata, not a rewrite of immutable bytes.
                version["entrypoints"] = chosen
            package["current_version"] = version_id
            package["removed"] = False; package["enabled"] = True
            self._revoke(package)
            if package["category"] not in state["categories"]: state["categories"].append(package["category"])
            return {**package, "restored": True} if restored else package
        return self._mutate(action)

    def list_packages(self, include_removed=False):
        with self._locked():
            state = self._load_state()
            return copy.deepcopy([p for p in state["packages"].values() if include_removed or not p["removed"]])

    def get_package(self, package_id):
        with self._locked(): return copy.deepcopy(self._package(self._load_state(), package_id))

    def version_text(self, package_id, version_id, relative_path):
        with self._locked():
            package = self._package(self._load_state(), package_id)
            if version_id not in {v["version_id"] for v in package["versions"]}:
                raise LibraryError("Unknown package version")
            manifest = self._verify_object(version_id)
            if not isinstance(relative_path, str) or relative_path not in {f["path"] for f in manifest["files"]} or Path(relative_path).suffix.lower() not in TEXT_SUFFIXES:
                raise LibraryError("Select a registered text/source member")
            return _read(self.root / "objects" / version_id / "payload" / relative_path, 128 * 1024).decode("utf-8-sig")

    @staticmethod
    def _validate_metadata(metadata, existing):
        _text(metadata.get("title", existing.get("title")), "title", 128)
        _category(metadata.get("category", existing.get("category")))
        _text(metadata.get("description", existing.get("description", "")), "description", 4096, empty=True)
        tags = metadata.get("tags", existing.get("tags", []))
        if not isinstance(tags, list) or len(tags) > 32: raise LibraryError("Invalid tags")
        for tag in tags: _text(tag, "tag", 64)
        if type(metadata.get("favorite", existing.get("favorite", False))) is not bool: raise LibraryError("Favorite must be boolean")
        icon = metadata.get("icon", existing.get("icon"))
        if icon is not None:
            if not isinstance(icon, str): raise LibraryError("Invalid icon reference")
            if icon.startswith("blob:"):
                if not _HEX.fullmatch(icon[5:]): raise LibraryError("Invalid icon object ID")
            elif Path(_name(icon)).suffix.lower() != ".png": raise LibraryError("Only managed PNG icons are supported")

    def edit(self, package_id, metadata):
        if not isinstance(metadata, dict) or set(metadata) - {"title", "category", "description", "tags", "favorite", "icon"}:
            raise LibraryError("Metadata contains unsupported fields")
        def action(state, stage):
            package = self._package(state, package_id)
            self._validate_metadata(metadata, package)
            if "icon" in metadata and metadata["icon"]:
                if self._icon_data(package, metadata["icon"]) is None:
                    raise LibraryError("Icon is not in the current managed package")
            package.update(copy.deepcopy(metadata)); self._revoke(package)
            if package["category"] not in state["categories"]: state["categories"].append(package["category"])
            return package
        return self._mutate(action)

    def rollback(self, package_id, version_id):
        def action(state, stage):
            package = self._package(state, package_id)
            if package["removed"] or version_id not in {v["version_id"] for v in package["versions"]}: raise LibraryError("No active package/history target")
            self._verify_object(version_id)
            package["current_version"] = version_id; self._revoke(package)
            return package
        return self._mutate(action)

    def set_enabled(self, package_id, enabled):
        if type(enabled) is not bool: raise LibraryError("Enabled must be boolean")
        def action(state, stage):
            package = self._package(state, package_id)
            if package["removed"]: raise LibraryError("Removed package cannot be enabled")
            package["enabled"] = enabled; self._revoke(package)
            return package
        return self._mutate(action)

    def uninstall(self, package_id):
        def action(state, stage):
            package = self._package(state, package_id)
            package["enabled"] = False; package["removed"] = True; package["current_version"] = None
            package["uninstall_scope"] = "Active registration removed; immutable version archives and owner preferences retained"
            self._revoke(package)
            return package
        return self._mutate(action)

    def _icon_data(self, package, icon):
        if icon.startswith("blob:"):
            return _png(_read(self.root / "icons" / (icon[5:] + ".png"), MAX_ICON))
        if not package["current_version"]: return None
        manifest = self._verify_object(package["current_version"])
        if icon not in {item["path"] for item in manifest["files"] if item["role"] == "icon"}: return None
        return _png(_read(self.root / "objects" / package["current_version"] / "payload" / icon, MAX_ICON))

    def icon_bytes(self, package_id):
        with self._locked():
            package = self._package(self._load_state(), package_id)
            return self._icon_data(package, package["icon"]) if package["icon"] else None

    def set_icon(self, package_id, png_bytes):
        raw = _png(png_bytes); digest = _hash(raw)
        def action(state, stage):
            package = self._package(state, package_id)
            target = self.root / "icons" / (digest + ".png")
            if not target.exists():
                temporary = stage / "icon.png"; self._write_new(temporary, raw)
                os.replace(temporary, target)
            package["icon"] = "blob:" + digest; self._revoke(package)
            return package
        return self._mutate(action)

    def list_categories(self):
        with self._locked(): return copy.deepcopy(self._load_state()["categories"])

    def add_category(self, name):
        name = _category(name)
        def action(state, stage):
            if name not in state["categories"]:
                if len(state["categories"]) >= 128: raise LibraryError("Category limit exceeded")
                state["categories"].append(name)
            return state["categories"]
        return self._mutate(action)

    @staticmethod
    def _settings(settings):
        allowed = {"query", "category", "collection", "layout", "favoritesOnly", "showDisabled", "selectedId"}
        if not isinstance(settings, dict) or set(settings) - allowed: raise LibraryError("Unsupported library settings")
        for key, value in settings.items():
            if key in {"favoritesOnly", "showDisabled"}:
                if type(value) is not bool: raise LibraryError("Invalid boolean setting")
            elif key == "selectedId":
                if value is not None and (not isinstance(value, str) or not re.fullmatch(r"pkg-[0-9a-f]{32}", value)): raise LibraryError("Invalid selected package ID")
            elif key == "layout":
                if value not in {"grid", "list"}: raise LibraryError("Invalid layout")
            else: _text(value, "setting", 256, empty=True)
        return settings

    def get_settings(self):
        with self._locked(): return copy.deepcopy(self._load_state()["settings"])

    def set_settings(self, settings):
        self._settings(settings)
        def action(state, stage):
            state["settings"].update(copy.deepcopy(settings))
            return state["settings"]
        return self._mutate(action)
