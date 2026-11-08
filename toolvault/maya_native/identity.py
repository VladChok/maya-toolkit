"""Fail-closed identity checks; no backend imports, proxies or DNS lookup."""
from __future__ import annotations
import ctypes
import hashlib
import http.client
import ipaddress
import json
import os
import re
import socket
from ctypes import wintypes as w
from dataclasses import dataclass
from pathlib import Path

READY_MARKER = b"TOOLVAULT-NATIVE-READY "
EXPECTED_CSP = "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
PINNED_HTML_SHA256 = "95e7490e2f78c4c533f1130b4b4b69533654bece33d308e83a207c113bb06a3a"


class IdentityError(ValueError):
    def __init__(self, status="identity_mismatch"):
        super().__init__(status)
        self.status = status


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise IdentityError()
            result[key] = value
        return result
    try:
        return json.loads(raw, object_pairs_hook=pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(IdentityError()))
    except (ValueError, UnicodeError) as exc:
        raise IdentityError() from exc


def parse_ready(line, nonce, pid):
    if not isinstance(line, bytes) or len(line) > 512 or not line.endswith(b"\n") or not line.startswith(READY_MARKER):
        raise IdentityError()
    data = strict_json(line[len(READY_MARKER):])
    if (not isinstance(data, dict) or set(data) != {"v", "nonce", "pid", "port", "api"}
            or type(data["v"]) is not int or data["v"] != 1
            or data["nonce"] != nonce or not re.fullmatch(r"[0-9a-f]{32}", nonce)
            or type(data["pid"]) is not int or data["pid"] != pid
            or type(data["port"]) is not int or not 1024 <= data["port"] <= 65535
            or data["api"] != "0.1"):
        raise IdentityError()
    return data["port"]


@dataclass(frozen=True)
class Listener:
    address: str
    port: int
    pid: int | None
    inode: str | None = None


def listeners(port, expected_pid):
    if os.name == "nt":
        return _windows_listeners(port)
    if os.name == "posix" and Path("/proc/net/tcp").is_file():
        owned = set()
        for fd in Path(f"/proc/{expected_pid}/fd").iterdir():
            try:
                target = os.readlink(fd)
            except FileNotFoundError:
                continue
            if target.startswith("socket:["):
                owned.add(target[8:-1])
        result = []
        for path, version in (("/proc/net/tcp", 4), ("/proc/net/tcp6", 6)):
            for line in Path(path).read_text().splitlines()[1:]:
                values = line.split()
                address_hex, port_hex = values[1].split(":")
                if values[3] != "0A" or int(port_hex, 16) != port:
                    continue
                raw = bytes.fromhex(address_hex)
                raw = raw[::-1] if version == 4 else b"".join(raw[i:i+4][::-1] for i in range(0, 16, 4))
                result.append(Listener(str(ipaddress.ip_address(raw)), port,
                                       expected_pid if values[9] in owned else None, values[9]))
        return result
    raise OSError("listener ownership unsupported")


def _windows_listeners(port):
    api = ctypes.WinDLL("iphlpapi", use_last_error=True).GetExtendedTcpTable
    api.argtypes = [ctypes.c_void_p, ctypes.POINTER(w.DWORD), w.BOOL, w.ULONG, ctypes.c_int, w.ULONG]
    api.restype = w.DWORD
    class Row4(ctypes.Structure):
        _fields_ = [(name, w.DWORD) for name in ("state", "address", "port", "remote", "remote_port", "pid")]
    class Row6(ctypes.Structure):
        _fields_ = [("address", ctypes.c_ubyte * 16), ("scope", w.DWORD), ("port", w.DWORD),
                    ("remote", ctypes.c_ubyte * 16), ("remote_scope", w.DWORD),
                    ("remote_port", w.DWORD), ("state", w.DWORD), ("pid", w.DWORD)]
    result = []
    for family, row_type in ((socket.AF_INET, Row4), (socket.AF_INET6, Row6)):
        size = w.DWORD()
        code = api(None, ctypes.byref(size), False, family, 3, 0)  # OWNER_PID_LISTENER
        if code != 122:
            raise OSError(code, "TCP table unavailable")
        # Bounded buffer-size changes; inability to snapshot is a failed proof.
        for _ in range(3):
            buffer = ctypes.create_string_buffer(size.value)
            code = api(buffer, ctypes.byref(size), False, family, 3, 0)
            if code != 122:
                break
        if code:
            raise OSError(code, "TCP table unavailable")
        count = w.DWORD.from_buffer_copy(buffer.raw[:4]).value
        if 4 + count * ctypes.sizeof(row_type) > len(buffer):
            raise OSError("invalid TCP table")
        for index in range(count):
            row = row_type.from_buffer_copy(buffer.raw, 4 + index * ctypes.sizeof(row_type))
            endpoint_port = socket.ntohs(row.port & 0xffff)
            if endpoint_port != port or row.state != 2:
                continue
            address = (socket.inet_ntop(family, row.address.to_bytes(4, "little")) if family == socket.AF_INET
                       else socket.inet_ntop(family, bytes(row.address)))
            result.append(Listener(address, port, row.pid))
    return result


def verify_listener(port, pid, *, table=listeners):
    try:
        snapshot = table(port, pid)
    except OSError as exc:
        raise IdentityError("foreign_listener") from exc
    def overlaps(row):
        address = ipaddress.ip_address(row.address)
        mapped = getattr(address, "ipv4_mapped", None)
        effective = mapped if mapped is not None else address
        return str(effective) == "127.0.0.1" or effective.is_unspecified
    rows = [row for row in snapshot if overlaps(row)]
    if len(rows) != 1 or rows[0].address != "127.0.0.1" or rows[0].pid != pid:
        raise IdentityError("foreign_listener")
    return rows[0]


def request(port, path, *, maximum=256 * 1024):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        connection.request("GET", path, headers={"Connection": "close"})
        response = connection.getresponse()
        raw = response.read(maximum + 1)
        if len(raw) > maximum:
            raise IdentityError("unhealthy")
        return response.status, {k.lower(): v for k, v in response.getheaders()}, raw
    finally:
        connection.close()


def verify_health(status, headers, raw):
    try:
        body = strict_json(raw)
    except IdentityError as exc:
        raise IdentityError("unhealthy") from exc
    if status == 503 and isinstance(body, dict) and isinstance(body.get("error"), dict) and body["error"].get("code") == "catalog_unavailable":
        raise IdentityError("registry_unavailable")
    if (status != 200 or not isinstance(body, dict)
            or set(body) != {"status", "api_version", "catalog_revision"}
            or body["status"] != "ok" or body["api_version"] != "0.1"
            or not isinstance(body["catalog_revision"], str)
            or not headers.get("server", "").startswith("ToolVault/0.1")
            or headers.get("content-security-policy") != EXPECTED_CSP
            or headers.get("x-frame-options") != "DENY"
            or headers.get("cache-control") != "no-store"
            or headers.get("x-content-type-options") != "nosniff"):
        raise IdentityError("unhealthy")


def probe(port, pid, fingerprint, *, check_static=True):
    verify_listener(port, pid)
    verify_health(*request(port, "/api/v1/health"))
    if check_static:
        status, _, raw = request(port, "/")
        if status != 200 or hashlib.sha256(raw).hexdigest() != fingerprint:
            raise IdentityError()
