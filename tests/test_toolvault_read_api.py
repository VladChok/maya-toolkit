"""Read-only API, confinement, pagination and evidence tests."""
import base64
import hashlib
import http.client
import json
import stat
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from toolvault.backend.read_api import FIXTURE, SOURCES, make_server
from toolvault.core.catalog import Catalog, CatalogError, _is_link_or_reparse


class CatalogBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.catalog = Catalog(FIXTURE, SOURCES)

    def test_search_filter_sort_is_deterministic(self):
        first = self.catalog.catalog(query="sample", sort="name")
        second = self.catalog.catalog(query="sample", sort="name")
        self.assertEqual(first, second)
        self.assertEqual([x["tool_id"] for x in first["items"]],
                         ["synthetic-mel", "synthetic-plugin", "synthetic-python"])
        filtered = self.catalog.catalog(category="python", query="shelf")
        self.assertEqual([x["tool_id"] for x in filtered["items"]], ["synthetic-python"])
        self.assertEqual(self.catalog.catalog(sort="category")["items"][0]["tool_id"],
                         "synthetic-mel")

    def test_catalog_and_evidence_pagination(self):
        page = self.catalog.catalog(limit=1)
        self.assertEqual(len(page["items"]), 1)
        page2 = self.catalog.catalog(limit=1, cursor=page["next_cursor"])
        self.assertNotEqual(page["items"][0]["tool_id"], page2["items"][0]["tool_id"])
        evidence = self.catalog.evidence("synthetic-python", limit=1)
        self.assertEqual(len(evidence["items"]), 1)
        self.assertIsNotNone(evidence["next_cursor"])
        evidence2 = self.catalog.evidence("synthetic-python", limit=1,
                                          cursor=evidence["next_cursor"])
        self.assertEqual({evidence["items"][0]["grade"], evidence2["items"][0]["grade"]},
                         {"source_located", "reported_test"})

    def test_stale_cursor_and_filter_mismatch(self):
        cursor = self.catalog.catalog(limit=1)["next_cursor"]
        with self.assertRaises(CatalogError) as mismatch:
            self.catalog.catalog(limit=1, query="python", cursor=cursor)
        self.assertEqual(mismatch.exception.status, 400)
        self.catalog.revision = "0" * 64
        with self.assertRaises(CatalogError) as stale:
            self.catalog.catalog(limit=1, cursor=cursor)
        self.assertEqual(stale.exception.status, 409)

    def test_long_unicode_cursor_round_trip_and_binding(self):
        query = "🧰" * 100
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        for index, tool in enumerate(fixture["tools"]):
            tool["display_name"] = f"{query} {index}"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic-catalog.json"
            path.write_text(json.dumps(fixture, ensure_ascii=False), encoding="utf-8")
            catalog = Catalog(path, SOURCES)
            found = []
            cursor = None
            while True:
                page = catalog.catalog(query=query, limit=1, cursor=cursor)
                found.extend(item["tool_id"] for item in page["items"])
                cursor = page["next_cursor"]
                if cursor is None:
                    break
                self.assertLessEqual(len(cursor), 512)
            self.assertEqual(len(found), len(fixture["tools"]))
            self.assertEqual(len(found), len(set(found)))
            self.assertEqual(found, [item["tool_id"] for item in
                                     catalog.catalog(query=query)["items"]])

            cursor = catalog.catalog(query=query, limit=1)["next_cursor"]
            for changes in ({"query": query[:-1]}, {"category": "python"},
                            {"sort": "category"}):
                request = {"query": query, "limit": 1, "cursor": cursor, **changes}
                with self.subTest(field=next(iter(changes))), self.assertRaises(CatalogError) as error:
                    catalog.catalog(**request)
                self.assertEqual((error.exception.status, error.exception.code),
                                 (400, "bad_cursor"))
            payload = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
            invalid_revision = {**payload, "revision": None}
            extra_field = {**payload, "extra": 1}
            def encoded_cursor(value):
                return base64.urlsafe_b64encode(
                    json.dumps(value).encode("utf-8")).decode("ascii").rstrip("=")
            for malformed in ("", "!", "a", "A" * 513, cursor + "!",
                              encoded_cursor(invalid_revision), encoded_cursor(extra_field)):
                with self.subTest(malformed=malformed[:20]), self.assertRaises(CatalogError) as error:
                    catalog.catalog(query=query, limit=1, cursor=malformed)
                self.assertEqual((error.exception.status, error.exception.code),
                                 (400, "bad_cursor"))
            catalog.revision = "0" * 64
            with self.assertRaises(CatalogError) as stale:
                catalog.catalog(query=query, limit=1, cursor=cursor)
            self.assertEqual((stale.exception.status, stale.exception.code),
                             (409, "stale_cursor"))

    def test_preview_is_literal_and_digest_checked(self):
        preview = self.catalog.preview("synthetic-python", "source-python")
        joined = "\n".join(line["text"] for line in preview["lines"])
        self.assertIn("<script>window.TOOLVAULT_EXECUTED", joined)
        self.assertEqual(preview["source_revision"],
                         self.catalog.fingerprints["source-python"]["digest"])
        self.assertFalse(preview["truncated"])
        self.catalog.fingerprints["source-python"]["digest"] = "0" * 64
        with self.assertRaises(CatalogError) as stale:
            self.catalog.preview("synthetic-python", "source-python")
        self.assertEqual(stale.exception.status, 409)

    def test_preview_rejects_link_reparse_and_oversize(self):
        with mock.patch("toolvault.core.catalog._is_link_or_reparse", return_value=True):
            with self.assertRaises(CatalogError) as link:
                self.catalog.preview("synthetic-python", "source-python")
        self.assertEqual(link.exception.status, 403)
        fake_link = SimpleNamespace(lstat=lambda: SimpleNamespace(st_mode=stat.S_IFLNK,
                                                                    st_file_attributes=0))
        self.assertTrue(_is_link_or_reparse(fake_link))
        reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
        if reparse_flag:
            fake_reparse = SimpleNamespace(lstat=lambda: SimpleNamespace(
                st_mode=stat.S_IFREG, st_file_attributes=reparse_flag))
            self.assertTrue(_is_link_or_reparse(fake_reparse))
        with mock.patch("toolvault.core.catalog._opened_path", return_value=Path("C:/outside/sample.py.txt")):
            with self.assertRaises(CatalogError) as swapped:
                self.catalog.preview("synthetic-python", "source-python")
        self.assertEqual(swapped.exception.status, 403)
        with mock.patch("toolvault.core.catalog.MAX_SOURCE_BYTES", 1):
            with self.assertRaises(CatalogError) as too_large:
                self.catalog.preview("synthetic-python", "source-python")
        self.assertEqual(too_large.exception.status, 413)

    def test_preview_decoded_byte_cap(self):
        import io
        raw = b"x" * 100000
        self.catalog.fingerprints["source-python"]["digest"] = hashlib.sha256(raw).hexdigest()
        with mock.patch("toolvault.core.catalog.os.fdopen", return_value=io.BytesIO(raw)):
            preview = self.catalog.preview("synthetic-python", "source-python")
        self.assertTrue(preview["truncated"])
        self.assertLessEqual(sum(len(row["text"].encode("utf-8")) for row in preview["lines"]), 64 * 1024)

    def test_source_belongs_to_tool(self):
        with self.assertRaises(CatalogError) as missing:
            self.catalog.preview("synthetic-mel", "source-python")
        self.assertEqual(missing.exception.status, 404)


class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server(0)
        cls.port = cls.server.server_port
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def request(self, method, path, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        try:
            connection.request(method, path, headers=headers or {})
            response = connection.getresponse()
            raw = response.read()
            content = json.loads(raw) if raw and response.getheader("Content-Type", "").startswith("application/json") else raw
            return response.status, dict(response.getheaders()), content
        finally:
            connection.close()

    def test_health_and_catalog_contract(self):
        code, headers, body = self.request("GET", "/api/v1/health")
        self.assertEqual(code, 200)
        self.assertEqual(body["api_version"], "0.1")
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        code, _, body = self.request("GET", "/api/v1/catalog?limit=1")
        self.assertEqual(code, 200)
        self.assertEqual(len(body["items"]), 1)
        self.assertTrue(body["next_cursor"])

    def test_detail_evidence_and_preview(self):
        code, _, detail = self.request("GET", "/api/v1/tools/synthetic-python")
        self.assertEqual(code, 200)
        self.assertEqual(detail["license"]["status"], "unknown")
        self.assertEqual(detail["installed_state"]["state"], "unknown")
        self.assertEqual(detail["evidence_summary"][1]["grade"], "reported_test")
        self.assertNotIn("relative_path", detail["sources"][0])
        code, _, evidence = self.request("GET", "/api/v1/tools/synthetic-python/evidence")
        self.assertEqual(code, 200)
        self.assertEqual(len(evidence["items"]), 2)
        code, _, preview = self.request(
            "GET", "/api/v1/tools/synthetic-python/sources/source-python/preview?limit=1")
        self.assertEqual(code, 200)
        self.assertEqual(len(preview["lines"]), 1)
        self.assertTrue(preview["truncated"])

    def test_404_405_409_415(self):
        self.assertEqual(self.request("GET", "/api/v1/tools/missing")[0], 404)
        for method in ("POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
            self.assertEqual(self.request(method, "/api/v1/catalog")[0], 405)
        cursor = self.request("GET", "/api/v1/catalog?limit=1")[2]["next_cursor"]
        old = self.server.RequestHandlerClass
        # The handler closes over the catalog. A changed preview digest proves 409
        # without editing any fixture or installation state.
        catalog = Catalog(FIXTURE, SOURCES)
        catalog.fingerprints["source-python"]["digest"] = "0" * 64
        temporary = make_server(0, catalog)
        thread = threading.Thread(target=temporary.serve_forever, daemon=True)
        thread.start()
        try:
            connection = http.client.HTTPConnection("127.0.0.1", temporary.server_port, timeout=3)
            connection.request("GET", "/api/v1/tools/synthetic-python/sources/source-python/preview")
            response = connection.getresponse()
            self.assertEqual(response.status, 409)
            response.read()
            connection.close()
        finally:
            temporary.shutdown()
            temporary.server_close()
            thread.join(timeout=3)
        # Unsupported encoding/binary is an API error, with no new files.
        catalog = Catalog(FIXTURE, SOURCES)
        binary = b"\x00binary"
        catalog.fingerprints["source-python"]["digest"] = hashlib.sha256(binary).hexdigest()
        with mock.patch("toolvault.core.catalog.os.fdopen", return_value=__import__("io").BytesIO(binary)):
            with self.assertRaises(CatalogError) as unsupported:
                catalog.preview("synthetic-python", "source-python")
        self.assertEqual(unsupported.exception.status, 415)

    def test_bounds_and_host_origin(self):
        self.assertEqual(self.request("GET", "/api/v1/catalog?limit=101")[0], 400)
        self.assertEqual(self.request("GET", "/api/v1/catalog?query=" + "x" * 129)[0], 400)
        self.assertEqual(self.request("GET", "/api/v1/catalog?" + "a" * 2100)[0], 414)
        self.assertEqual(self.request("GET", "/api/v1/health", {"Host": "evil.example"})[0], 403)
        self.assertEqual(self.request("GET", "/api/v1/health",
                                      {"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.request("GET", "/api/v1/catalog",
                                      {"Content-Length": "1"})[0], 413)
        status, headers, body = self.request("GET", "/api/v1/tools/missing")
        self.assertLess(int(headers["Content-Length"]), 1024)
        self.assertNotIn("C:\\Users", json.dumps(body))
        self.assertNotIn("/Users/", json.dumps(body))

    def test_traversal_encoded_separator_denied(self):
        for path in ("/api/v1/tools/..", "/api/v1/tools/%2e%2e",
                     "/api/v1/tools/synthetic-python/sources/%2fetc/preview"):
            with self.subTest(path=path):
                self.assertIn(self.request("GET", path)[0], (400, 404))


if __name__ == "__main__":
    unittest.main()
