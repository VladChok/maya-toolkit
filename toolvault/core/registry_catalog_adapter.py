"""Read-only, request-scoped projections of a supplied Registry v1 generation."""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
from collections import defaultdict

from toolvault.core.catalog import CatalogError
from toolvault.core.contracts import ID
from toolvault.core.inventory_registry import InventoryRegistry

GRADE_ORDER = (
    "source_located", "reported_test", "reproduced_test",
    "observed_runtime", "verified_runtime",
)
MAX_INLINE_EVIDENCE = 20
MAX_DETAIL_PACKAGES = 30
MAX_DETAIL_CLAIMS = 30
REVISION = re.compile(r"[0-9a-f]{64}\Z")


def _limit(value: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 100:
        raise CatalogError(400, "bad_limit", "Limit out of range")
    return value


def _family_id(value: str) -> str:
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise CatalogError(404, "not_found", "Unknown tool")
    return value


def _provenance(row) -> dict:
    return {
        "provenance_id": row["provenance_id"],
        "origin_kind": row["origin_kind"],
        "observed_at": row["observed_at"],
        "trust_level": row["trust_level"],
    }


def _evidence(row) -> dict:
    return {
        "evidence_id": row["evidence_id"],
        "subject_type": row["subject_type"],
        "subject_id": row["subject_id"],
        "claim": row["claim"],
        "grade": row["grade"],
        "origin_ref": row["provenance_id"],
        "recorded_at": row["recorded_at"],
        "limitations": json.loads(row["limitations_json"]),
    }


class RegistryCatalogAdapter:
    """Borrow a verified, read-only InventoryRegistry; never select an active generation."""

    def __init__(self, registry: InventoryRegistry):
        if not isinstance(registry, InventoryRegistry):
            raise TypeError("a supplied read-only InventoryRegistry is required")
        self.registry = registry
        self.db = registry.connection
        if self.db.execute("PRAGMA query_only").fetchone()[0] != 1:
            raise ValueError("registry connection must be read-only")
        self.revision = registry.revision

    @staticmethod
    def _signature(fields: dict) -> str:
        raw = json.dumps(fields, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(raw).hexdigest()

    def _cursor(self, index: int, fields: dict) -> str:
        raw = json.dumps({
            "index": index, "signature": self._signature(fields),
            "revision": self.revision,
        }, sort_keys=True, separators=(",", ":")).encode()
        return base64.urlsafe_b64encode(raw).decode().rstrip("=")

    def _decode_cursor(self, cursor: str, fields: dict) -> int:
        if not isinstance(cursor, str) or not 1 <= len(cursor) <= 512:
            raise CatalogError(400, "bad_cursor", "Invalid cursor")
        try:
            raw = base64.b64decode(cursor + "=" * (-len(cursor) % 4),
                                   altchars=b"-_", validate=True)
            if base64.urlsafe_b64encode(raw).decode().rstrip("=") != cursor:
                raise ValueError("noncanonical")
            data = json.loads(raw)
            if not isinstance(data, dict) or set(data) != {"index", "signature", "revision"}:
                raise ValueError("shape")
            index = data["index"]
        except (ValueError, TypeError, UnicodeError, binascii.Error):
            raise CatalogError(400, "bad_cursor", "Invalid cursor") from None
        if (not isinstance(index, int) or isinstance(index, bool) or index < 0
                or data["signature"] != self._signature(fields)
                or not isinstance(data["revision"], str)
                or not REVISION.fullmatch(data["revision"])):
            raise CatalogError(400, "bad_cursor", "Invalid cursor")
        if data["revision"] != self.revision:
            raise CatalogError(409, "stale_cursor",
                               "Catalog changed; restart pagination")
        return index

    def _expected(self, expected_revision: str | None) -> None:
        if expected_revision is None:
            return
        if not isinstance(expected_revision, str) or not REVISION.fullmatch(expected_revision):
            raise CatalogError(400, "bad_parameter", "Invalid expected revision")
        if expected_revision != self.revision:
            raise CatalogError(409, "stale_revision", "Catalog changed; refresh selection")

    def _categories_for(self, family_ids: list[str]) -> dict[str, list[str]]:
        result = {family_id: [] for family_id in family_ids}
        if family_ids:
            marks = ",".join("?" for _ in family_ids)
            for row in self.db.execute(
                "SELECT family_id,category_id FROM family_category "
                f"WHERE family_id IN ({marks}) ORDER BY family_id,ordinal",
                family_ids,
            ):
                result[row["family_id"]].append(row["category_id"])
        return result

    def catalog(self, query: str = "", category: str = "", sort: str = "name",
                cursor: str | None = None, limit: int = 30) -> dict:
        if not isinstance(query, str) or len(query) > 128:
            raise CatalogError(400, "bad_query", "Query too long")
        if not isinstance(category, str) or (category and not ID.fullmatch(category)):
            raise CatalogError(400, "bad_category", "Invalid category")
        if not isinstance(sort, str) or sort not in {"name", "category"}:
            raise CatalogError(400, "bad_sort", "Invalid sort")
        _limit(limit)
        fields = {"route": "catalog", "query": query, "category": category, "sort": sort}
        start = self._decode_cursor(cursor, fields) if cursor is not None else 0
        clauses, args = [], []
        needle = query.casefold().strip()
        if needle:
            clauses.append("instr(f.search_key, ?) > 0")
            args.append(needle)
        if category:
            clauses.append("EXISTS (SELECT 1 FROM family_category c "
                           "WHERE c.family_id=f.family_id AND c.category_id=?)")
            args.append(category)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        total = self.db.execute(
            "SELECT count(*) FROM tool_family f" + where, args).fetchone()[0]
        if start > total:
            raise CatalogError(400, "bad_cursor", "Invalid cursor")
        order = ("f.name_key,f.family_id" if sort == "name" else
                 "f.first_category_key,f.name_key,f.family_id")
        rows = self.db.execute(
            "SELECT f.family_id,f.display_name,f.description,f.inventory_status,"
            "f.verification_status FROM tool_family f" + where +
            " ORDER BY " + order + " LIMIT ? OFFSET ?",
            (*args, limit, start),
        ).fetchall()
        ids = [row["family_id"] for row in rows]
        categories = self._categories_for(ids)
        counts = defaultdict(int)
        grades = defaultdict(set)
        if ids:
            marks = ",".join("?" for _ in ids)
            for row in self.db.execute(
                "SELECT family_id,count(*) AS n FROM tool_package "
                f"WHERE family_id IN ({marks}) GROUP BY family_id", ids):
                counts[row["family_id"]] = row["n"]
            for row in self.db.execute(
                "SELECT subject_id,grade FROM evidence WHERE subject_type='family' "
                f"AND subject_id IN ({marks}) GROUP BY subject_id,grade", ids):
                grades[row["subject_id"]].add(row["grade"])
        items = [{
            "tool_id": row["family_id"],
            "display_name": row["display_name"],
            "category_ids": categories[row["family_id"]],
            "kind": "unknown",
            "version_count": counts[row["family_id"]],
            "evidence_grades": [g for g in GRADE_ORDER if g in grades[row["family_id"]]],
            "compatibility_verdicts": [],
            "installed_state": "unknown",
            "summary": row["description"],
            "inventory_status": row["inventory_status"],
            "verification_status": row["verification_status"],
        } for row in rows]
        stop = start + len(items)
        return {
            "items": items,
            "next_cursor": self._cursor(stop, fields) if stop < total else None,
            "catalog_revision": self.revision,
        }

    def _family(self, family_id: str):
        row = self.db.execute(
            "SELECT f.*,p.origin_kind,p.observed_at,p.trust_level "
            "FROM tool_family f JOIN provenance p ON p.provenance_id=f.provenance_id "
            "WHERE f.family_id=?", (family_id,),
        ).fetchone()
        if row is None:
            raise CatalogError(404, "not_found", "Unknown tool")
        return row

    @staticmethod
    def _evidence_fields(family_id: str) -> dict:
        return {"route": "evidence", "tool_id": family_id}

    def detail(self, family_id: str, expected_revision: str | None = None) -> dict:
        family_id = _family_id(family_id)
        self._expected(expected_revision)
        family = self._family(family_id)
        package_count = self.db.execute(
            "SELECT count(*) FROM tool_package WHERE family_id=?",
            (family_id,)).fetchone()[0]
        if package_count > MAX_DETAIL_PACKAGES:
            raise CatalogError(413, "detail_too_large", "Detail exceeds package limit")
        packages = self.db.execute(
            "SELECT p.*,v.origin_kind,v.observed_at,v.trust_level "
            "FROM tool_package p JOIN provenance v ON v.provenance_id=p.provenance_id "
            "WHERE p.family_id=? ORDER BY p.package_id", (family_id,),
        ).fetchall()
        package_ids = [row["package_id"] for row in packages]
        conditions = "c.subject_type='family' AND c.subject_id=?"
        args = [family_id]
        if package_ids:
            marks = ",".join("?" for _ in package_ids)
            conditions += (f" OR (c.subject_type='package' AND "
                           f"c.subject_id IN ({marks}))")
            args.extend(package_ids)
        claim_count = self.db.execute(
            "SELECT count(*) FROM claim c WHERE " + conditions, args).fetchone()[0]
        if claim_count > MAX_DETAIL_CLAIMS:
            raise CatalogError(413, "detail_too_large", "Detail exceeds claim limit")
        claims = self.db.execute(
            "SELECT c.*,v.origin_kind,v.observed_at,v.trust_level "
            "FROM claim c JOIN provenance v ON v.provenance_id=c.provenance_id "
            "WHERE " + conditions +
            " ORDER BY c.subject_type,c.subject_id,c.claim_id", args,
        ).fetchall()
        evidence_total = self.db.execute(
            "SELECT count(*) FROM evidence WHERE subject_type='family' AND subject_id=?",
            (family_id,)).fetchone()[0]
        evidence_rows = self.db.execute(
            "SELECT * FROM evidence WHERE subject_type='family' AND subject_id=? "
            "ORDER BY recorded_at,evidence_id LIMIT ?",
            (family_id, MAX_INLINE_EVIDENCE),
        ).fetchall()
        evidence = [_evidence(row) for row in evidence_rows]
        package_objects = [{
            "package_version_id": row["package_id"],
            "tool_id": family_id,
            "version_label": row["version_label"],
            "source_ids": [],
            "entrypoint_descriptors": [],
            "declared_dependencies": [],
            "declared_maya_versions": [],
            "manifest_origin": "unknown",
            "source_kind": row["source_kind"],
            "license_status": row["license_status"],
            "provenance": _provenance(row),
        } for row in packages]
        claim_objects = [{
            "claim_id": row["claim_id"],
            "subject_type": row["subject_type"],
            "subject_id": row["subject_id"],
            "field": row["field"],
            "value": row["value"],
            "claim_class": row["claim_class"],
            "evidence_id": row["evidence_id"],
            "provenance": _provenance(row),
        } for row in claims]
        inline_count = len(evidence)
        return {
            "tool": {
                "tool_id": family_id,
                "display_name": family["display_name"],
                "category_ids": self._categories_for([family_id])[family_id],
                "summary": family["description"],
                "kind": "unknown",
                "package_version_ids": package_ids,
                "evidence_ids": [row["evidence_id"] for row in evidence],
            },
            "package_versions": package_objects,
            "sources": [],
            "compatibility": [],
            "license": {
                "status": "unknown", "spdx_id": None, "source_url": None,
                "attribution": None, "evidence_ids": [], "package_version_id": None,
            },
            "installed_state": {
                "state": "unknown", "observation_method": "not_observed",
                "observed_at": None, "evidence_ids": [],
                "installation_id": None, "package_version_id": None,
            },
            "evidence_summary": evidence,
            "evidence_total": evidence_total,
            "evidence_next_cursor": (
                self._cursor(inline_count, self._evidence_fields(family_id))
                if inline_count < evidence_total else None
            ),
            "inventory": {
                "inventory_status": family["inventory_status"],
                "verification_status": family["verification_status"],
                "family_provenance": _provenance(family),
                "claims": claim_objects,
            },
            "catalog_revision": self.revision,
        }

    def evidence(self, family_id: str, cursor: str | None = None, limit: int = 30,
                 expected_revision: str | None = None) -> dict:
        family_id = _family_id(family_id)
        _limit(limit)
        if expected_revision is not None and (
                not isinstance(expected_revision, str)
                or not REVISION.fullmatch(expected_revision)):
            raise CatalogError(400, "bad_parameter", "Invalid expected revision")
        fields = self._evidence_fields(family_id)
        start = self._decode_cursor(cursor, fields) if cursor is not None else 0
        self._expected(expected_revision)
        self._family(family_id)
        total = self.db.execute(
            "SELECT count(*) FROM evidence WHERE subject_type='family' AND subject_id=?",
            (family_id,)).fetchone()[0]
        if start > total:
            raise CatalogError(400, "bad_cursor", "Invalid cursor")
        rows = self.db.execute(
            "SELECT * FROM evidence WHERE subject_type='family' AND subject_id=? "
            "ORDER BY recorded_at,evidence_id LIMIT ? OFFSET ?",
            (family_id, limit, start),
        ).fetchall()
        stop = start + len(rows)
        return {
            "items": [_evidence(row) for row in rows],
            "next_cursor": self._cursor(stop, fields) if stop < total else None,
            "catalog_revision": self.revision,
        }

    def categories(self, cursor: str | None = None, limit: int = 30,
                   expected_revision: str | None = None) -> dict:
        _limit(limit)
        if expected_revision is not None and (
                not isinstance(expected_revision, str)
                or not REVISION.fullmatch(expected_revision)):
            raise CatalogError(400, "bad_parameter", "Invalid expected revision")
        fields = {"route": "categories"}
        start = self._decode_cursor(cursor, fields) if cursor is not None else 0
        self._expected(expected_revision)
        total = self.db.execute(
            "SELECT count(DISTINCT category_id) FROM family_category").fetchone()[0]
        if start > total:
            raise CatalogError(400, "bad_cursor", "Invalid cursor")
        rows = self.db.execute(
            "SELECT category_id,count(DISTINCT family_id) AS family_count "
            "FROM family_category GROUP BY category_id "
            "ORDER BY category_id COLLATE BINARY LIMIT ? OFFSET ?",
            (limit, start),
        ).fetchall()
        stop = start + len(rows)
        return {
            "items": [{"category_id": row["category_id"],
                       "family_count": row["family_count"]} for row in rows],
            "next_cursor": self._cursor(stop, fields) if stop < total else None,
            "catalog_revision": self.revision,
        }
