"""Synthetic SQLite inventory registry foundation. No live inventory or API access."""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
import re
import sqlite3
import stat
from pathlib import Path

from toolvault.core.catalog import CatalogError
from toolvault.core.contracts import GRADES, ID

SCHEMA = Path(__file__).with_name("inventory_schema_v1.sql")
TABLES = (
    "provenance", "file_candidate", "tool_family", "family_category",
    "tool_package", "evidence", "package_candidate", "claim",
)
INPUT_KEYS = {
    "provenance", "file_candidates", "tool_families", "tool_packages",
    "package_candidates", "evidence", "claims",
}
INVENTORY = {"DISCOVERED", "METADATA_RECORDED", "BLOCKED", "UNKNOWN"}
VERIFICATION = {"REPORTED", "STATIC_CHECKED", "VERIFIED", "UNKNOWN"}
SOURCE_KINDS = {"PURCHASED", "OWN", "EXTERNAL", "UNKNOWN"}
SUBJECT_TABLE = {"family": "tool_family", "package": "tool_package",
                 "candidate": "file_candidate"}
ABSOLUTE = re.compile(r"(?i)(?:(?<![A-Za-z0-9])[a-z]:[\\/]|\\\\)")
MAX_ROWS = 25000


class RegistryError(ValueError):
    """Invalid registry input or untrusted registry file."""


def _fields(row: object, names: tuple[str, ...], label: str) -> dict:
    if not isinstance(row, dict) or set(row) != set(names):
        raise RegistryError(f"invalid {label} fields")
    return row


def _id(value: object, label: str) -> str:
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise RegistryError(f"invalid {label}")
    return value


def _has_absolute_path(value: str) -> bool:
    # Drive-absolute and UNC paths can appear in the middle of prose.
    if ABSOLUTE.search(value):
        return True
    for index, char in enumerate(value):
        if char not in ("/", chr(92)):
            continue
        boundary = index == 0 or value[index - 1].isspace() or value[index - 1] in "([{'\"=,:;"
        if (boundary and index + 1 < len(value)
                and not value[index + 1].isspace()
                and value[index + 1] not in ("/", chr(92))):
            return True
    return False


def _free_text(value: object, label: str, maximum: int = 512) -> str:
    if (not isinstance(value, str) or len(value) > maximum
            or any(char in value for char in ("\x00", "\r", "\n"))
            or _has_absolute_path(value)):
        raise RegistryError(f"invalid or local path in {label}")
    return value


def _token_text(value: object, label: str, maximum: int = 512) -> str:
    value = _free_text(value, label, maximum)
    if "/" in value or chr(92) in value:
        raise RegistryError(f"invalid {label}")
    return value

def _enum(value: object, allowed: set[str], label: str) -> str:
    if not isinstance(value, str) or value not in allowed:
        raise RegistryError(f"invalid {label}")
    return value


def _integer(value: object, label: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise RegistryError(f"invalid {label}")
    return value


def _relative(value: object) -> str:
    if (not isinstance(value, str) or not value or len(value) > 512
            or value.startswith(("/", chr(92))) or chr(92) in value or ":" in value
            or any(part in {"", ".", ".."} for part in value.split("/"))
            or "\x00" in value):
        raise RegistryError("unsafe relative path")
    return value


def _list(records: dict, key: str) -> list[dict]:
    rows = records[key]
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise RegistryError(f"invalid {key} collection")
    return rows


def _prepare(records: dict, root_id: str) -> dict[str, list[tuple]]:
    if not isinstance(records, dict) or set(records) != INPUT_KEYS:
        raise RegistryError("invalid registry collections")
    output: dict[str, list[tuple]] = {name: [] for name in TABLES}
    ids: dict[str, set[str]] = {
        name: set() for name in ("provenance", "candidate", "family", "package", "evidence", "claim")
    }

    def unique(kind: str, value: object) -> str:
        value = _id(value, kind + " ID")
        if value in ids[kind]:
            raise RegistryError("duplicate " + kind + " ID")
        ids[kind].add(value)
        return value

    for row in _list(records, "provenance"):
        row = _fields(row, ("provenance_id", "origin_kind", "local_ref_id",
                            "observed_at", "trust_level"), "provenance")
        output["provenance"].append((
            unique("provenance", row["provenance_id"]),
            _enum(row["origin_kind"], {"filesystem_metadata", "manual_record", "manifest"}, "origin kind"),
            _id(row["local_ref_id"], "local reference"),
            _token_text(row["observed_at"], "observed at", 40),
            _enum(row["trust_level"], {"FACT", "REPORTED", "UNKNOWN"}, "trust level"),
        ))

    for row in _list(records, "file_candidates"):
        row = _fields(row, ("candidate_id", "root_id", "relative_path", "size_bytes",
                            "mtime_ns", "suffix", "inventory_status", "provenance_id"), "candidate")
        if _id(row["root_id"], "root ID") != root_id:
            raise RegistryError("candidate root mismatch")
        output["file_candidate"].append((
            unique("candidate", row["candidate_id"]), row["root_id"],
            _relative(row["relative_path"]), _integer(row["size_bytes"], "size"),
            _integer(row["mtime_ns"], "mtime"),
            _token_text(row["suffix"], "suffix", 20),
            _enum(row["inventory_status"], INVENTORY, "inventory status"),
            _id(row["provenance_id"], "provenance ID"),
        ))

    for row in _list(records, "tool_families"):
        row = _fields(row, ("family_id", "display_name", "description", "category_ids",
                            "inventory_status", "verification_status", "provenance_id"), "family")
        family_id = unique("family", row["family_id"])
        name = _free_text(row["display_name"], "display name", 120)
        description = _free_text(row["description"], "description")
        categories = row["category_ids"]
        if (not isinstance(categories, list) or not categories or len(categories) > 32
                or len(set(map(str, categories))) != len(categories)):
            raise RegistryError("invalid family categories")
        categories = [_id(category, "category") for category in categories]
        output["tool_family"].append((
            family_id, name, description,
            _enum(row["inventory_status"], INVENTORY, "inventory status"),
            _enum(row["verification_status"], VERIFICATION, "verification status"),
            _id(row["provenance_id"], "provenance ID"),
            name.casefold(),
            " ".join((name, description, " ".join(categories))).casefold(),
            categories[0].casefold(),
        ))
        for ordinal, category in enumerate(categories):
            output["family_category"].append((family_id, category, ordinal))

    for row in _list(records, "tool_packages"):
        row = _fields(row, ("package_id", "family_id", "version_label", "source_kind",
                            "license_status", "provenance_id"), "package")
        output["tool_package"].append((
            unique("package", row["package_id"]), _id(row["family_id"], "family ID"),
            _free_text(row["version_label"], "version", 80),
            _enum(row["source_kind"], SOURCE_KINDS, "source kind"),
            _enum(row["license_status"], {"cleared", "restricted", "unknown"}, "license"),
            _id(row["provenance_id"], "provenance ID"),
        ))

    for row in _list(records, "evidence"):
        row = _fields(row, ("evidence_id", "subject_type", "subject_id", "grade",
                            "claim", "local_ref_id", "limitations", "recorded_at",
                            "provenance_id"), "evidence")
        subject_type = _enum(row["subject_type"], set(SUBJECT_TABLE), "evidence subject type")
        limitations = row["limitations"]
        if not isinstance(limitations, list) or len(limitations) > 32:
            raise RegistryError("invalid evidence limitations")
        limitations = [_free_text(value, "evidence limitation") for value in limitations]
        output["evidence"].append((
            unique("evidence", row["evidence_id"]), subject_type,
            _id(row["subject_id"], "evidence subject"),
            _enum(row["grade"], GRADES, "evidence grade"),
            _free_text(row["claim"], "evidence claim"),
            _id(row["local_ref_id"], "evidence local reference"),
            json.dumps(limitations, ensure_ascii=False, separators=(",", ":")),
            _token_text(row["recorded_at"], "recorded at", 40),
            _id(row["provenance_id"], "provenance ID"),
        ))

    for row in _list(records, "package_candidates"):
        row = _fields(row, ("package_id", "candidate_id", "assignment_basis",
                            "evidence_id"), "package candidate")
        output["package_candidate"].append((
            _id(row["package_id"], "package ID"), _id(row["candidate_id"], "candidate ID"),
            _enum(row["assignment_basis"], {"MANUAL_REVIEW", "MANIFEST"}, "assignment basis"),
            None if row["evidence_id"] is None else _id(row["evidence_id"], "evidence ID"),
        ))

    for row in _list(records, "claims"):
        row = _fields(row, ("claim_id", "subject_type", "subject_id", "field", "value",
                            "claim_class", "evidence_id", "provenance_id"), "claim")
        subject_type = _enum(row["subject_type"], set(SUBJECT_TABLE), "claim subject type")
        output["claim"].append((
            unique("claim", row["claim_id"]), subject_type,
            _id(row["subject_id"], "claim subject"),
            _id(row["field"], "claim field"), _free_text(row["value"], "claim value"),
            _enum(row["claim_class"], {"FACT", "ANALYZER_INFERENCE", "REPORTED", "RUNTIME_RESULT"}, "claim class"),
            None if row["evidence_id"] is None else _id(row["evidence_id"], "evidence ID"),
            _id(row["provenance_id"], "provenance ID"),
        ))

    for table, rows in output.items():
        if table == "family_category":
            continue
        for row in rows:
            if table in {"tool_family", "file_candidate", "tool_package", "evidence", "claim"}:
                provenance_id = row[5] if table == "tool_family" else (
                    row[7] if table == "file_candidate" else
                    row[5] if table == "tool_package" else
                    row[8] if table == "evidence" else row[7])
                if provenance_id not in ids["provenance"]:
                    raise RegistryError("missing provenance")

    evidence_by_id = {row[0]: row for row in output["evidence"]}
    for row in output["evidence"]:
        if row[2] not in ids[row[1]]:
            raise RegistryError("missing evidence subject")
    for row in output["claim"]:
        if row[2] not in ids[row[1]]:
            raise RegistryError("missing claim subject")
        if row[6] is not None:
            linked = evidence_by_id.get(row[6])
            if linked is None or (linked[1], linked[2]) != (row[1], row[2]):
                raise RegistryError("mismatched claim evidence")
        if row[5] == "RUNTIME_RESULT" and (
                row[6] is None or evidence_by_id[row[6]][3] != "verified_runtime"):
            raise RegistryError("runtime result lacks verified evidence")
    for row in output["package_candidate"]:
        if row[0] not in ids["package"] or row[1] not in ids["candidate"]:
            raise RegistryError("missing package or candidate")
        if row[3] is not None:
            linked = evidence_by_id.get(row[3])
            if linked is None or (linked[1], linked[2]) not in {
                    ("package", row[0]), ("candidate", row[1])}:
                raise RegistryError("mismatched assignment evidence")
    verified = {
        row[2] for row in output["claim"]
        if row[1] == "family" and row[3] == "verification_status"
        and row[4] == "VERIFIED" and row[5] == "RUNTIME_RESULT"
    }
    for row in output["tool_family"]:
        if row[4] == "VERIFIED" and row[0] not in verified:
            raise RegistryError("verified family lacks runtime claim")
    return output


def _revision(connection: sqlite3.Connection, generation_id: str, root_id: str) -> str:
    digest = hashlib.sha256(b"toolvault-registry-v1\0")
    for part in (generation_id, root_id):
        raw = part.encode("utf-8")
        digest.update(len(raw).to_bytes(8, "big"))
        digest.update(raw)
    for table in TABLES:
        digest.update(table.encode("ascii") + b"\0")
        for row in connection.execute(f"SELECT * FROM {table} ORDER BY 1, 2"):
            raw = json.dumps(dict(row), sort_keys=True, ensure_ascii=False,
                             separators=(",", ":")).encode("utf-8")
            digest.update(len(raw).to_bytes(8, "big"))
            digest.update(raw)
    return digest.hexdigest()


def build_registry(path: Path, records: dict, *, generation_id: str = "synthetic",
                   root_id: str = "synthetic", built_at: str = "UNKNOWN") -> str:
    """Build one new synthetic generation; never scan source directories."""
    generation_id = _id(generation_id, "generation ID")
    root_id = _id(root_id, "root ID")
    built_at = _token_text(built_at, "built at", 40)
    prepared = _prepare(records, root_id)
    path = Path(path)
    if path.exists() or path.is_symlink():
        raise RegistryError("registry target already exists")
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb"):
            pass
        connection = sqlite3.connect(path)
        connection.row_factory = sqlite3.Row
        try:
            connection.executescript(SCHEMA.read_text(encoding="utf-8-sig"))
            connection.execute("PRAGMA journal_mode=DELETE")
            connection.execute("PRAGMA synchronous=EXTRA")
            connection.execute("BEGIN IMMEDIATE")
            for table in TABLES:
                rows = prepared[table]
                if rows:
                    marks = ",".join("?" for _ in rows[0])
                    connection.executemany(
                        f"INSERT INTO {table} VALUES ({marks})", rows)
            bad = connection.execute("PRAGMA foreign_key_check").fetchone()
            if bad is not None:
                raise RegistryError("foreign key violation")
            revision = _revision(connection, generation_id, root_id)
            counts = {table: len(prepared[table]) for table in TABLES}
            connection.execute(
                "INSERT INTO registry_meta VALUES (1, '1', ?, ?, ?, ?, ?)",
                (revision, generation_id, built_at, root_id,
                 json.dumps(counts, sort_keys=True, separators=(",", ":"))))
            connection.commit()
            if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RegistryError("registry integrity check failed")
            return revision
        except BaseException as exc:
            if connection.in_transaction:
                connection.rollback()
            if isinstance(exc, (sqlite3.Error, OSError)):
                raise RegistryError("registry build failed") from exc
            raise
        finally:
            connection.close()
    except BaseException:
        path.unlink(missing_ok=True)
        raise


class InventoryRegistry:
    """Read an immutable generation with bounded SQL pages."""

    def __init__(self, path: Path):
        path = Path(path)
        if not path.is_file() or path.is_symlink():
            raise RegistryError("invalid registry path")
        try:
            metadata = path.lstat()
            if getattr(metadata, "st_file_attributes", 0) & getattr(
                    stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
                raise RegistryError("registry path is a reparse point")
            self.connection = sqlite3.connect(
                path.resolve(strict=True).as_uri() + "?mode=ro&immutable=1",
                uri=True)
            self.connection.row_factory = sqlite3.Row
            self.connection.execute("PRAGMA query_only=ON")
            self.connection.execute("PRAGMA foreign_keys=ON")
            self.connection.execute("PRAGMA trusted_schema=OFF")
            meta = self.connection.execute(
                "SELECT schema_version, revision_sha256, generation_id, root_id "
                "FROM registry_meta WHERE singleton=1").fetchone()
            if meta is None or meta["schema_version"] != "1":
                raise RegistryError("unsupported registry schema")
            if self.connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RegistryError("registry integrity check failed")
            if self.connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise RegistryError("registry foreign key violation")
            computed = _revision(self.connection, meta["generation_id"], meta["root_id"])
            if computed != meta["revision_sha256"]:
                raise RegistryError("registry revision mismatch")
            self.revision = computed
            self.generation_id = meta["generation_id"]
            self.root_id = meta["root_id"]
        except (sqlite3.Error, OSError, ValueError) as exc:
            if hasattr(self, "connection"):
                self.connection.close()
            if isinstance(exc, RegistryError):
                raise
            raise RegistryError("cannot open registry") from exc

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "InventoryRegistry":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    @staticmethod
    def _signature(query: str, category: str, sort: str) -> str:
        raw = json.dumps({"route": "catalog", "query": query, "category": category,
                          "sort": sort}, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(raw).hexdigest()

    def _cursor(self, index: int, signature: str) -> str:
        raw = json.dumps({"index": index, "signature": signature,
                          "revision": self.revision},
                         sort_keys=True, separators=(",", ":")).encode()
        return base64.urlsafe_b64encode(raw).decode().rstrip("=")

    def _decode_cursor(self, cursor: str, signature: str) -> int:
        if not isinstance(cursor, str) or not 1 <= len(cursor) <= 512:
            raise CatalogError(400, "bad_cursor", "Invalid cursor")
        try:
            raw = base64.b64decode(cursor + "=" * (-len(cursor) % 4),
                                   altchars=b"-_", validate=True)
            if base64.urlsafe_b64encode(raw).decode().rstrip("=") != cursor:
                raise ValueError("noncanonical cursor")
            data = json.loads(raw)
            if not isinstance(data, dict) or set(data) != {"index", "signature", "revision"}:
                raise ValueError("invalid cursor")
            index, revision = data["index"], data["revision"]
        except (ValueError, TypeError, UnicodeError, binascii.Error):
            raise CatalogError(400, "bad_cursor", "Invalid cursor") from None
        if (not isinstance(index, int) or isinstance(index, bool) or index < 0
                or data["signature"] != signature or not isinstance(revision, str)
                or not re.fullmatch(r"[0-9a-f]{64}", revision)):
            raise CatalogError(400, "bad_cursor", "Invalid cursor")
        if revision != self.revision:
            raise CatalogError(409, "stale_cursor", "Catalog changed; restart pagination")
        return index

    def catalog(self, query: str = "", category: str = "", sort: str = "name",
                cursor: str | None = None, limit: int = 30) -> dict:
        if not isinstance(query, str) or len(query) > 128:
            raise CatalogError(400, "bad_query", "Query too long")
        if not isinstance(category, str) or (category and not ID.fullmatch(category)):
            raise CatalogError(400, "bad_category", "Invalid category")
        if not isinstance(sort, str) or sort not in {"name", "category"}:
            raise CatalogError(400, "bad_sort", "Invalid sort")
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
            raise CatalogError(400, "bad_limit", "Limit out of range")
        signature = self._signature(query, category, sort)
        start = self._decode_cursor(cursor, signature) if cursor is not None else 0
        conditions, args = [], []
        needle = query.casefold().strip()
        if needle:
            conditions.append("instr(f.search_key, ?) > 0")
            args.append(needle)
        if category:
            conditions.append(
                "EXISTS (SELECT 1 FROM family_category c "
                "WHERE c.family_id=f.family_id AND c.category_id=?)")
            args.append(category)
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        total = self.connection.execute(
            "SELECT count(*) FROM tool_family f" + where, args).fetchone()[0]
        if start > total:
            raise CatalogError(400, "bad_cursor", "Invalid cursor")
        order = ("f.name_key, f.family_id" if sort == "name" else
                 "f.first_category_key, f.name_key, f.family_id")
        page = self.connection.execute(
            "SELECT f.family_id, f.display_name, f.description, "
            "f.inventory_status, f.verification_status FROM tool_family f" +
            where + " ORDER BY " + order + " LIMIT ? OFFSET ?",
            (*args, limit, start)).fetchall()
        items = []
        for row in page:
            categories = [item[0] for item in self.connection.execute(
                "SELECT category_id FROM family_category WHERE family_id=? ORDER BY ordinal",
                (row["family_id"],))]
            items.append({
                "family_id": row["family_id"], "display_name": row["display_name"],
                "description": row["description"], "category_ids": categories,
                "inventory_status": row["inventory_status"],
                "verification_status": row["verification_status"],
            })
        stop = start + len(items)
        return {"items": items,
                "next_cursor": self._cursor(stop, signature) if stop < total else None,
                "catalog_revision": self.revision}
