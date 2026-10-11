"""Windows-only, handle-relative metadata walk for synthetic-tree proof.

No source data stream is opened. The caller must supply an approved root handle;
open_root is only a bootstrap helper and does not prove ancestor confinement.
A completed result is bounded observations, not an atomic filesystem snapshot.
"""
from __future__ import annotations

import ctypes
import os
import struct
import time
from ctypes import wintypes
from dataclasses import dataclass

FILE_READ_ATTRIBUTES = 0x80
FILE_LIST_DIRECTORY = 0x1
FILE_TRAVERSE = 0x20
SYNCHRONIZE = 0x100000
FILE_SHARE_READ = 0x1
FILE_SHARE_WRITE = 0x2
OPEN_EXISTING = 3
FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
FILE_OPEN = 1
FILE_DIRECTORY_FILE = 0x1
FILE_NON_DIRECTORY_FILE = 0x40
FILE_SYNCHRONOUS_IO_NONALERT = 0x20
FILE_OPEN_REPARSE_POINT = 0x00200000
OBJ_CASE_INSENSITIVE = 0x40
FILE_ATTRIBUTE_DIRECTORY = 0x10
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
FILE_BASIC_INFO_CLASS = 0
FILE_STANDARD_INFO_CLASS = 1
FILE_ATTRIBUTE_TAG_INFO_CLASS = 9
FILE_ID_BOTH_DIR_INFO_CLASS = 10
FILE_ID_BOTH_DIR_RESTART_CLASS = 11
FILE_ID_INFO_CLASS = 18
ERROR_NO_MORE_FILES = 18
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
BUFFER_SIZE = 65536


class WalkError(RuntimeError):
    def __init__(self, reason: str, *, ntstatus: int | None = None,
                 win32_error: int | None = None):
        super().__init__(reason)
        self.reason = reason
        self.ntstatus = ntstatus
        self.win32_error = win32_error


@dataclass(frozen=True)
class Entry:
    relative_path: str
    kind: str
    size_bytes: int
    mtime_ticks: int
    volume_serial: int
    file_id: str


class _UnicodeString(ctypes.Structure):
    _fields_ = [("Length", wintypes.USHORT), ("MaximumLength", wintypes.USHORT),
                ("Buffer", ctypes.c_void_p)]


class _ObjectAttributes(ctypes.Structure):
    _fields_ = [("Length", wintypes.ULONG), ("RootDirectory", wintypes.HANDLE),
                ("ObjectName", ctypes.POINTER(_UnicodeString)),
                ("Attributes", wintypes.ULONG), ("SecurityDescriptor", ctypes.c_void_p),
                ("SecurityQualityOfService", ctypes.c_void_p)]


class _IoStatusBlock(ctypes.Structure):
    _fields_ = [("Status", ctypes.c_long), ("Information", ctypes.c_size_t)]


class _AttributeTagInfo(ctypes.Structure):
    _fields_ = [("FileAttributes", wintypes.DWORD), ("ReparseTag", wintypes.DWORD)]


class _FileIdInfo(ctypes.Structure):
    _fields_ = [("VolumeSerialNumber", ctypes.c_uint64),
                ("FileId", ctypes.c_ubyte * 16)]


class _BasicInfo(ctypes.Structure):
    _fields_ = [("CreationTime", ctypes.c_int64),
                ("LastAccessTime", ctypes.c_int64),
                ("LastWriteTime", ctypes.c_int64),
                ("ChangeTime", ctypes.c_int64),
                ("FileAttributes", wintypes.DWORD)]


class _StandardInfo(ctypes.Structure):
    _fields_ = [("AllocationSize", ctypes.c_int64),
                ("EndOfFile", ctypes.c_int64),
                ("NumberOfLinks", wintypes.DWORD),
                ("DeletePending", wintypes.BOOLEAN),
                ("Directory", wintypes.BOOLEAN)]


class _DirInfo(ctypes.Structure):
    _fields_ = [("NextEntryOffset", wintypes.DWORD), ("FileIndex", wintypes.DWORD),
                ("CreationTime", ctypes.c_int64), ("LastAccessTime", ctypes.c_int64),
                ("LastWriteTime", ctypes.c_int64), ("ChangeTime", ctypes.c_int64),
                ("EndOfFile", ctypes.c_int64), ("AllocationSize", ctypes.c_int64),
                ("FileAttributes", wintypes.DWORD), ("FileNameLength", wintypes.DWORD),
                ("EaSize", wintypes.DWORD), ("ShortNameLength", ctypes.c_byte),
                ("ShortName", ctypes.c_wchar * 12), ("FileId", ctypes.c_int64),
                ("FileName", ctypes.c_wchar * 1)]


if os.name == "nt":
    _kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    _native = ctypes.WinDLL("ntdll")
    _kernel.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    _kernel.CreateFileW.restype = wintypes.HANDLE
    _kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel.CloseHandle.restype = wintypes.BOOL
    _kernel.GetFileInformationByHandleEx.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
    ]
    _kernel.GetFileInformationByHandleEx.restype = wintypes.BOOL
    _native.NtCreateFile.argtypes = [
        ctypes.POINTER(wintypes.HANDLE), wintypes.ULONG,
        ctypes.POINTER(_ObjectAttributes), ctypes.POINTER(_IoStatusBlock),
        ctypes.c_void_p, wintypes.ULONG, wintypes.ULONG, wintypes.ULONG,
        wintypes.ULONG, ctypes.c_void_p, wintypes.ULONG,
    ]
    _native.NtCreateFile.restype = ctypes.c_long


def _windows() -> None:
    if os.name != "nt":
        raise WalkError("windows_required")


def _close(handle: int) -> None:
    if not _kernel.CloseHandle(wintypes.HANDLE(handle)):
        raise WalkError("close_failed", win32_error=ctypes.get_last_error())


def open_root(path: os.PathLike[str] | str) -> int:
    """Open one test-controlled root; ancestor trust is an external gate."""
    _windows()
    handle = _kernel.CreateFileW(
        str(path), FILE_LIST_DIRECTORY | FILE_TRAVERSE | FILE_READ_ATTRIBUTES | SYNCHRONIZE,
        FILE_SHARE_READ | FILE_SHARE_WRITE, None, OPEN_EXISTING,
        FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT, None)
    if handle == INVALID_HANDLE_VALUE or handle is None:
        raise WalkError("root_open_failed", win32_error=ctypes.get_last_error())
    try:
        info = _info(handle)
        if info["attributes"] & FILE_ATTRIBUTE_REPARSE_POINT:
            raise WalkError("root_reparse")
        if not info["directory"]:
            raise WalkError("root_not_directory")
        return handle
    except BaseException:
        _close(handle)
        raise


def _open_relative(parent: int, name: str, directory: bool) -> int:
    _windows()
    if (not name or name in {".", ".."} or any(
            char in name for char in ("/", chr(92), ":", chr(0)))):
        raise WalkError("invalid_child_name")
    name_buffer = ctypes.create_unicode_buffer(name)
    encoded = name.encode("utf-16-le")
    if len(encoded) > 65532:
        raise WalkError("name_too_long")
    u = _UnicodeString(len(encoded), len(encoded) + 2,
                       ctypes.cast(name_buffer, ctypes.c_void_p).value)
    attrs = _ObjectAttributes(ctypes.sizeof(_ObjectAttributes),
                              wintypes.HANDLE(parent), ctypes.pointer(u),
                              OBJ_CASE_INSENSITIVE, None, None)
    result = wintypes.HANDLE()
    iosb = _IoStatusBlock()
    access = FILE_READ_ATTRIBUTES | SYNCHRONIZE
    if directory:
        access |= FILE_LIST_DIRECTORY | FILE_TRAVERSE
    options = (FILE_DIRECTORY_FILE if directory else FILE_NON_DIRECTORY_FILE)
    options |= FILE_OPEN_REPARSE_POINT | FILE_SYNCHRONOUS_IO_NONALERT
    status = _native.NtCreateFile(
        ctypes.byref(result), access, ctypes.byref(attrs), ctypes.byref(iosb),
        None, 0, FILE_SHARE_READ | FILE_SHARE_WRITE, FILE_OPEN, options, None, 0)
    if status < 0:
        raise WalkError("relative_open_failed", ntstatus=ctypes.c_uint32(status).value)
    return result.value


def _query(handle: int, info_class: int, result: ctypes.Structure) -> None:
    if not _kernel.GetFileInformationByHandleEx(
            wintypes.HANDLE(handle), info_class, ctypes.byref(result),
            ctypes.sizeof(result)):
        raise WalkError("handle_info_failed", win32_error=ctypes.get_last_error())


def _info(handle: int) -> dict:
    tag, identity, basic, standard = (
        _AttributeTagInfo(), _FileIdInfo(), _BasicInfo(), _StandardInfo())
    for kind, value in ((FILE_ATTRIBUTE_TAG_INFO_CLASS, tag),
                        (FILE_ID_INFO_CLASS, identity),
                        (FILE_BASIC_INFO_CLASS, basic),
                        (FILE_STANDARD_INFO_CLASS, standard)):
        _query(handle, kind, value)
    return {
        "attributes": tag.FileAttributes, "reparse_tag": tag.ReparseTag,
        "volume": identity.VolumeSerialNumber,
        "id_bytes": bytes(identity.FileId),
        "size": standard.EndOfFile, "mtime": basic.LastWriteTime,
        "directory": bool(standard.Directory),
        "links": standard.NumberOfLinks,
    }


def _validate_dir_info_abi() -> None:
    """Fail closed unless ctypes matches FILE_ID_BOTH_DIR_INFO on Windows."""
    offsets = {
        "NextEntryOffset": 0, "FileIndex": 4, "CreationTime": 8,
        "LastAccessTime": 16, "LastWriteTime": 24, "ChangeTime": 32,
        "EndOfFile": 40, "AllocationSize": 48, "FileAttributes": 56,
        "FileNameLength": 60, "EaSize": 64, "ShortNameLength": 68,
        "ShortName": 70, "FileId": 96, "FileName": 104,
    }
    if (ctypes.sizeof(ctypes.c_wchar) != 2 or ctypes.alignment(_DirInfo) != 8
            or ctypes.sizeof(_DirInfo) != 112 or any(
                getattr(_DirInfo, field).offset != offset
                for field, offset in offsets.items())):
        raise WalkError("unsupported_directory_abi")


def _parse_dir_buffer(data: bytes) -> list[tuple[str, int, int]]:
    """Parse one bounded directory reply; the API does not return byte count."""
    _validate_dir_info_abi()
    name_offset = _DirInfo.FileName.offset
    minimum = name_offset + 2
    result = []
    offset = 0
    while True:
        if offset % 8 or offset + minimum > len(data):
            raise WalkError("malformed_enumeration")
        next_offset = struct.unpack_from("<I", data, offset)[0]
        attributes, name_length = struct.unpack_from("<II", data, offset + 56)
        short_length = struct.unpack_from("<b", data, offset + 68)[0]
        file_id = struct.unpack_from("<Q", data, offset + 96)[0]
        if short_length < 0 or short_length > 24 or short_length % 2:
            raise WalkError("malformed_enumeration")
        if next_offset:
            if next_offset % 8 or next_offset < minimum:
                raise WalkError("malformed_enumeration")
            record_end = offset + next_offset
            if record_end + minimum > len(data):
                raise WalkError("malformed_enumeration")
        else:
            record_end = len(data)
        name_start = offset + name_offset
        name_end = name_start + name_length
        if not name_length or name_length % 2 or name_end > record_end:
            raise WalkError("malformed_enumeration")
        try:
            name = data[name_start:name_end].decode("utf-16-le", errors="strict")
        except UnicodeDecodeError as exc:
            raise WalkError("malformed_enumeration") from exc
        if not name or chr(0) in name:
            raise WalkError("malformed_enumeration")
        if name not in {".", ".."}:
            result.append((name, attributes, file_id))
        if not next_offset:
            return result
        offset = record_end


def _entries(handle: int):
    _validate_dir_info_abi()
    # A uint64 array guarantees the documented eight-byte buffer alignment.
    buffer = (ctypes.c_uint64 * (BUFFER_SIZE // 8))()
    first = True
    while True:
        kind = FILE_ID_BOTH_DIR_RESTART_CLASS if first else FILE_ID_BOTH_DIR_INFO_CLASS
        first = False
        ctypes.memset(buffer, 0, BUFFER_SIZE)
        if not _kernel.GetFileInformationByHandleEx(
                wintypes.HANDLE(handle), kind, buffer, BUFFER_SIZE):
            error = ctypes.get_last_error()
            if error == ERROR_NO_MORE_FILES:
                return
            raise WalkError("enumeration_failed", win32_error=error)
        reply = ctypes.string_at(ctypes.addressof(buffer), BUFFER_SIZE)
        yield from _parse_dir_buffer(reply)


def walk_handle(root_handle: int, *, max_depth: int = 20,
                max_entries: int = 25000, max_seconds: float = 30.0) -> list[Entry]:
    """Bounded metadata observations under a trusted handle, not an atomic snapshot."""
    _windows()
    if (not isinstance(max_depth, int) or isinstance(max_depth, bool) or max_depth < 0
            or not isinstance(max_entries, int) or isinstance(max_entries, bool)
            or max_entries < 1 or not isinstance(max_seconds, (int, float))
            or isinstance(max_seconds, bool) or not 0 < max_seconds <= 300):
        raise WalkError("invalid_bound")
    deadline = time.monotonic() + max_seconds
    root = _info(root_handle)
    if root["attributes"] & FILE_ATTRIBUTE_REPARSE_POINT or not root["directory"]:
        raise WalkError("unsafe_root")
    results: list[Entry] = []
    seen = 0

    def visit(parent: int, prefix: str, depth: int) -> None:
        nonlocal seen
        names = []
        for item in _entries(parent):
            if time.monotonic() > deadline:
                raise WalkError("time_limit")
            seen += 1
            if seen > max_entries:
                raise WalkError("entry_limit")
            names.append(item)
        names.sort(key=lambda row: (row[0].casefold(), row[0]))
        for name, listed_attributes, listed_id in names:
            if time.monotonic() > deadline:
                raise WalkError("time_limit")
            if (not name or name in {".", ".."} or any(
                    char in name for char in ("/", chr(92), ":", chr(0)))):
                raise WalkError("invalid_child_name")
            directory = bool(listed_attributes & FILE_ATTRIBUTE_DIRECTORY)
            child = _open_relative(parent, name, directory)
            try:
                info = _info(child)
                if info["attributes"] & FILE_ATTRIBUTE_REPARSE_POINT:
                    raise WalkError("reparse_point")
                if info["volume"] != root["volume"]:
                    raise WalkError("volume_mismatch")
                if int.from_bytes(info["id_bytes"][:8], "little") != listed_id:
                    raise WalkError("identity_mismatch")
                if info["directory"] != directory:
                    raise WalkError("type_mismatch")
                if info["links"] > 1 and not directory:
                    raise WalkError("hard_link_ambiguous")
                relative = prefix + name
                results.append(Entry(
                    relative, "directory" if directory else "file",
                    info["size"], info["mtime"], info["volume"],
                    info["id_bytes"].hex()))
                if directory:
                    if depth >= max_depth:
                        raise WalkError("depth_limit")
                    visit(child, relative + "/", depth + 1)
                after = _info(child)
                if (after["id_bytes"], after["size"], after["mtime"],
                        after["attributes"]) != (
                        info["id_bytes"], info["size"], info["mtime"],
                        info["attributes"]):
                    raise WalkError("concurrent_mutation")
            finally:
                _close(child)

    visit(root_handle, "", 0)
    return results
