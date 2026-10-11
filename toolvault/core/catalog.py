"""Deterministic fixture catalog and confined, non-executing source preview."""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
import stat
from pathlib import Path

from toolvault.core.contracts import ContractError, ID, validate_catalog

MAX_FIXTURE_BYTES = 1024 * 1024
MAX_SOURCE_BYTES = 1024 * 1024
MAX_PREVIEW_BYTES = 64 * 1024


class CatalogError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def _opaque_id(value: str) -> str:
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise CatalogError(404, "not_found", "Unknown resource")
    return value


def _inside(root: Path, target: Path) -> bool:
    try:
        return os.path.normcase(os.path.commonpath((str(root), str(target)))) == os.path.normcase(str(root))
    except ValueError:
        return False


def _is_link_or_reparse(path: Path) -> bool:
    metadata = path.lstat()
    return stat.S_ISLNK(metadata.st_mode) or bool(
        getattr(metadata, "st_file_attributes", 0)
        & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    )


def _opened_path(descriptor: int) -> Path:
    """Resolve the opened handle itself, so a path swap cannot escape the root."""
    if os.name == "nt":
        import ctypes
        import msvcrt

        buffer = ctypes.create_unicode_buffer(32768)
        length = ctypes.windll.kernel32.GetFinalPathNameByHandleW(
            msvcrt.get_osfhandle(descriptor), buffer, len(buffer), 0)
        if length <= 0 or length >= len(buffer):
            raise OSError("cannot resolve opened source handle")
        resolved = buffer.value
        if resolved.startswith("\\\\?\\UNC\\"):
            resolved = "\\\\" + resolved[8:]
        elif resolved.startswith("\\\\?\\"):
            resolved = resolved[4:]
        return Path(resolved).resolve(strict=True)
    return Path(os.path.realpath(f"/proc/self/fd/{descriptor}")).resolve(strict=True)


class Catalog:
    def __init__(self, fixture_path: Path, source_root: Path):
        fixture_path = Path(fixture_path)
        source_root = Path(source_root)
        if fixture_path.stat().st_size > MAX_FIXTURE_BYTES:
            raise ContractError("fixture exceeds size limit")
        raw = fixture_path.read_bytes()
        try:
            self.data = validate_catalog(json.loads(raw.decode("utf-8")))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise ContractError("invalid fixture JSON") from exc
        self.revision = hashlib.sha256(raw).hexdigest()
        if _is_link_or_reparse(source_root):
            raise ContractError("fixture root must not be a link or reparse point")
        self.root = source_root.resolve(strict=True)
        self.tools = {item["tool_id"]: item for item in self.data["tools"]}
        self.packages = {item["package_version_id"]: item for item in self.data["package_versions"]}
        self.sources = {item["source_id"]: item for item in self.data["sources"]}
        self.evidence_rows = {item["evidence_id"]: item for item in self.data["evidence"]}
        self.fingerprints = {item["source_id"]: item for item in self.data["source_fingerprints"]}
        self.compatibility = self.data["compatibility_assessments"]
        self.licenses = {item["package_version_id"]: item for item in self.data["license_assessments"]}
        self.installed = {item["package_version_id"]: item for item in self.data["installed_states"]}

    @staticmethod
    def _signature_fingerprint(signature: dict) -> str:
        encoded = json.dumps(signature, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()

    def _cursor(self, index: int, signature: dict) -> str:
        payload = {
            "index": index,
            "signature": self._signature_fingerprint(signature),
            "revision": self.revision,
        }
        return base64.urlsafe_b64encode(json.dumps(
            payload, sort_keys=True, separators=(",", ":")
        ).encode()).decode().rstrip("=")

    def _decode_cursor(self, cursor: str, signature: dict) -> int:
        if not isinstance(cursor, str) or not 1 <= len(cursor) <= 512:
            raise CatalogError(400, "bad_cursor", "Invalid cursor")
        try:
            raw = base64.b64decode(cursor + "=" * (-len(cursor) % 4),
                                   altchars=b"-_", validate=True)
            if base64.urlsafe_b64encode(raw).decode().rstrip("=") != cursor:
                raise ValueError("noncanonical cursor")
            payload = json.loads(raw)
            if not isinstance(payload, dict) or set(payload) != {"index", "signature", "revision"}:
                raise ValueError("invalid cursor payload")
            index = payload["index"]
        except (ValueError, KeyError, TypeError, UnicodeError, binascii.Error):
            raise CatalogError(400, "bad_cursor", "Invalid cursor") from None
        revision = payload["revision"]
        if (not isinstance(index, int) or isinstance(index, bool) or index < 0
                or payload["signature"] != self._signature_fingerprint(signature)
                or not isinstance(revision, str) or len(revision) != 64
                or any(char not in "0123456789abcdef" for char in revision)):
            raise CatalogError(400, "bad_cursor", "Invalid cursor")
        if revision != self.revision:
            raise CatalogError(409, "stale_cursor", "Catalog changed; restart pagination")
        return index

    @staticmethod
    def _limit(value: int, maximum: int) -> int:
        if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= maximum:
            raise CatalogError(400, "bad_limit", "Limit out of range")
        return value

    def _page(self, rows: list, cursor: str | None, limit: int, signature: dict) -> tuple[list, str | None]:
        start = self._decode_cursor(cursor, signature) if cursor is not None else 0
        if start > len(rows):
            raise CatalogError(400, "bad_cursor", "Invalid cursor")
        stop = min(start + limit, len(rows))
        return rows[start:stop], self._cursor(stop, signature) if stop < len(rows) else None

    def catalog(self, query: str = "", category: str = "", sort: str = "name",
                cursor: str | None = None, limit: int = 30) -> dict:
        if not isinstance(query, str) or len(query) > 128:
            raise CatalogError(400, "bad_query", "Query too long")
        if category and not ID.fullmatch(category):
            raise CatalogError(400, "bad_category", "Invalid category")
        if sort not in {"name", "category"}:
            raise CatalogError(400, "bad_sort", "Invalid sort")
        self._limit(limit, 100)
        needle = query.casefold().strip()
        rows = []
        for tool in self.tools.values():
            haystack = " ".join((tool["display_name"], tool["summary"],
                                 " ".join(tool["category_ids"]))).casefold()
            if needle and needle not in haystack:
                continue
            if category and category not in tool["category_ids"]:
                continue
            rows.append(self._summary(tool))
        if sort == "name":
            rows.sort(key=lambda item: (item["display_name"].casefold(), item["tool_id"]))
        else:
            rows.sort(key=lambda item: (item["category_ids"][0].casefold(),
                                        item["display_name"].casefold(), item["tool_id"]))
        signature = {"route": "catalog", "query": query, "category": category, "sort": sort}
        page, next_cursor = self._page(rows, cursor, limit, signature)
        return {"items": page, "next_cursor": next_cursor, "catalog_revision": self.revision}

    def _summary(self, tool: dict) -> dict:
        grades = [self.evidence_rows[eid]["grade"] for eid in tool["evidence_ids"]]
        return {
            "tool_id": tool["tool_id"], "display_name": tool["display_name"],
            "category_ids": tool["category_ids"], "kind": tool["kind"],
            "version_count": len(tool["package_version_ids"]),
            "evidence_grades": grades,
            "compatibility_verdicts": [a["verdict"] for a in self.compatibility
                                       if a["package_version_id"] in tool["package_version_ids"]],
            "installed_state": self.installed[tool["package_version_ids"][0]]["state"],
        }

    def detail(self, tool_id: str) -> dict:
        tool = self.tools.get(_opaque_id(tool_id))
        if tool is None:
            raise CatalogError(404, "not_found", "Unknown tool")
        packages = [self.packages[pid] for pid in tool["package_version_ids"]]
        sources = [self.sources[sid] for package in packages for sid in package["source_ids"]]
        return {
            "tool": tool, "package_versions": packages,
            "sources": [{k: v for k, v in source.items() if k not in {"relative_path", "root_id"}}
                        for source in sources],
            "compatibility": [a for a in self.compatibility if a["package_version_id"] in tool["package_version_ids"]],
            "license": self.licenses[tool["package_version_ids"][0]],
            "installed_state": self.installed[tool["package_version_ids"][0]],
            "evidence_summary": [self.evidence_rows[eid] for eid in tool["evidence_ids"]],
            "catalog_revision": self.revision,
        }

    def evidence(self, tool_id: str, cursor: str | None = None, limit: int = 30) -> dict:
        tool = self.tools.get(_opaque_id(tool_id))
        if tool is None:
            raise CatalogError(404, "not_found", "Unknown tool")
        self._limit(limit, 100)
        rows = [self.evidence_rows[eid] for eid in tool["evidence_ids"]]
        rows.sort(key=lambda row: (row["recorded_at"], row["evidence_id"]))
        page, next_cursor = self._page(rows, cursor, limit,
                                       {"route": "evidence", "tool_id": tool_id})
        return {"items": page, "next_cursor": next_cursor, "catalog_revision": self.revision}

    def preview(self, tool_id: str, source_id: str, offset_line: int = 1,
                limit: int = 80) -> dict:
        tool = self.tools.get(_opaque_id(tool_id))
        source = self.sources.get(_opaque_id(source_id))
        if tool is None or source is None:
            raise CatalogError(404, "not_found", "Unknown source")
        package = self.packages[source["package_version_id"]]
        if package["tool_id"] != tool_id:
            raise CatalogError(404, "not_found", "Unknown source")
        if not isinstance(offset_line, int) or isinstance(offset_line, bool) or offset_line < 1:
            raise CatalogError(400, "bad_offset", "Invalid line offset")
        self._limit(limit, 200)
        path = self.root
        try:
            for part in source["relative_path"].split("/"):
                path = path / part
                if _is_link_or_reparse(path):
                    raise CatalogError(403, "source_confined", "Source is unavailable")
            resolved = path.resolve(strict=True)
            if not _inside(self.root, resolved) or not path.is_file():
                raise CatalogError(403, "source_confined", "Source is unavailable")
            if path.stat().st_size > MAX_SOURCE_BYTES:
                raise CatalogError(413, "source_too_large", "Source exceeds preview limit")
            flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(path, flags)
            try:
                if not _inside(self.root, _opened_path(descriptor)):
                    raise CatalogError(403, "source_confined", "Source is unavailable")
                if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                    raise CatalogError(415, "unsupported_source", "Source is not a regular file")
                if os.fstat(descriptor).st_size > MAX_SOURCE_BYTES:
                    raise CatalogError(413, "source_too_large", "Source exceeds preview limit")
                with os.fdopen(descriptor, "rb", closefd=False) as stream:
                    raw = stream.read(MAX_SOURCE_BYTES + 1)
            finally:
                os.close(descriptor)
            if len(raw) > MAX_SOURCE_BYTES:
                raise CatalogError(413, "source_too_large", "Source exceeds preview limit")
        except CatalogError:
            raise
        except (OSError, ValueError):
            raise CatalogError(404, "source_unavailable", "Source is unavailable") from None
        digest = hashlib.sha256(raw).hexdigest()
        if digest != self.fingerprints[source_id]["digest"]:
            raise CatalogError(409, "stale_source", "Source changed; refresh inventory")
        if b"\x00" in raw:
            raise CatalogError(415, "unsupported_source", "Binary source is not previewable")
        try:
            decoded = raw.decode("utf-8")
        except UnicodeError:
            raise CatalogError(415, "unsupported_source", "Source encoding is unsupported") from None
        all_lines = decoded.splitlines()
        selected = all_lines[offset_line - 1: offset_line - 1 + limit]
        output, used = [], 0
        for number, line in enumerate(selected, offset_line):
            encoded = line.encode("utf-8")
            remaining = MAX_PREVIEW_BYTES - used
            if remaining <= 0:
                break
            if len(encoded) > remaining:
                marker = " [line truncated]"
                budget = max(0, remaining - len(marker.encode("utf-8")))
                if budget == 0:
                    break
                line = encoded[:budget].decode("utf-8", "ignore")
                text = line + marker
                output.append({"number": number, "text": text})
                used += len(text.encode("utf-8"))
                break
            output.append({"number": number, "text": line})
            used += len(encoded)
        shown = len(output)
        return {
            "source_id": source_id, "source_revision": digest,
            "offset_line": offset_line, "lines": output,
            "truncated": offset_line - 1 + shown < len(all_lines)
                         or (shown > 0 and output[-1]["text"].endswith(" [line truncated]")),
            "total_lines": len(all_lines), "encoding": "utf-8",
        }
