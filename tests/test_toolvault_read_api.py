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
from urllib.parse import quote, urlencode, urlsplit

from toolvault.backend.read_api import (
    FIXTURE, SOURCES, MAX_CATALOG_QUERY, MAX_URL, make_server,
)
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

    def test_unicode_pagination_http_boundaries_and_cursor_contract(self):
        emoji = "🧰"
        category = "a" * 64
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        for tool in fixture["tools"]:
            tool["summary"] = emoji * 128 + " " + tool["summary"]
            tool["category_ids"].append(category)
        with tempfile.TemporaryDirectory() as directory:
            fixture_path = Path(directory) / "synthetic-catalog.json"
            fixture_path.write_text(json.dumps(fixture, ensure_ascii=False), encoding="utf-8")
            catalog = Catalog(fixture_path, SOURCES)
            server = make_server(0, catalog)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            def get_raw(uri):
                connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                try:
                    connection.request("GET", uri)
                    response = connection.getresponse()
                    return uri, response.status, json.loads(response.read())
                finally:
                    connection.close()
            def get(params):
                return get_raw("/api/v1/catalog?" + urlencode(params))
            try:
                for count in (70, 100, 128):
                    with self.subTest(query_length=count):
                        base = {"query": emoji * count, "category": category,
                                "sort": "name", "limit": 1}
                        cursor = None
                        seen = []
                        while True:
                            params = {**base, **({"cursor": cursor} if cursor else {})}
                            uri, status, body = get(params)
                            self.assertEqual(status, 200, body)
                            self.assertLessEqual(len(uri), MAX_URL)
                            self.assertLessEqual(len(urlsplit(uri).query), MAX_CATALOG_QUERY)
                            if count == 128 and cursor is not None:
                                self.assertGreater(len(uri), 1800)
                            seen.append(body["items"][0]["tool_id"])
                            cursor = body["next_cursor"]
                            if cursor is None:
                                break
                            self.assertLessEqual(len(cursor), 512)
                        self.assertEqual(len(seen), 3)
                        self.assertEqual(len(seen), len(set(seen)))
                def escaped(value):
                    return "".join(f"%{ord(char):02x}" for char in value)
                encoded_query = quote(emoji * 128, safe="").lower()
                fully_encoded = "&".join((
                    escaped("limit") + "=" + escaped("1"),
                    escaped("sort") + "=" + escaped("name"),
                    escaped("category") + "=" + escaped(category),
                    escaped("query") + "=" + encoded_query,
                ))
                uri, status, body = get_raw("/api/v1/catalog?" + fully_encoded)
                self.assertLess(len(uri), MAX_URL)
                self.assertEqual((status, body["error"]["code"]),
                                 (414, "uri_too_long"))

                mixed = ("l%69mit=1&s%6frt=name&c%61tegory=" + "%61" * 64
                         + "&q%75ery=" + encoded_query)
                reordered = ("sort=category&limit=1&query=" + encoded_query
                             + "&category=" + category)
                encoded_path = escaped("/api/v1/catalog")
                for label, request_path, raw in (
                        ("mixed", "/api/v1/catalog", mixed),
                        ("mixed_path", encoded_path, mixed),
                        ("reordered", "/api/v1/catalog", reordered),
                        ("optional_omitted", "/api/v1/catalog", "limit=1")):
                    with self.subTest(encoding=label):
                        first_uri, status, body = get_raw(request_path + "?" + raw)
                        self.assertEqual(status, 200, body)
                        cursor = body["next_cursor"]
                        cursor_name = "c%75rsor" if label == "mixed" else "cursor"
                        if label == "reordered":
                            second_uri = request_path + "?cursor=" + cursor + "&" + raw
                        else:
                            second_uri = first_uri + "&" + cursor_name + "=" + cursor
                        _, status, body = get_raw(second_uri)
                        self.assertEqual(status, 200, body)
                        replacement = body["next_cursor"]
                        self.assertIsNotNone(replacement)
                        if label == "reordered":
                            third_uri = request_path + "?cursor=" + replacement + "&" + raw
                        else:
                            third_uri = first_uri + "&" + cursor_name + "=" + replacement
                        self.assertEqual(third_uri.count(cursor_name + "="), 1)
                        self.assertLessEqual(len(third_uri), MAX_URL)
                        _, status, body = get_raw(third_uri)
                        self.assertEqual(status, 200, body)
                        self.assertIsNone(body["next_cursor"])
                        if label == "mixed":
                            self.assertGreater(len(second_uri), 2000)
                        if label == "mixed_path":
                            self.assertEqual(len(second_uri), MAX_URL)

                base = {"query": emoji * 70, "category": category,
                        "sort": "name", "limit": 1}
                cursor = get(base)[2]["next_cursor"]
                for change in ({"query": emoji * 69}, {"category": "python"},
                               {"sort": "category"}):
                    with self.subTest(change=next(iter(change))):
                        _, status, body = get({**base, "cursor": cursor, **change})
                        self.assertEqual((status, body["error"]["code"]),
                                         (400, "bad_cursor"))
                for malformed in ("", "!", "A" * 513):
                    with self.subTest(malformed=malformed[:10]):
                        _, status, body = get({**base, "cursor": malformed})
                        self.assertEqual((status, body["error"]["code"]),
                                         (400, "bad_cursor"))
                with mock.patch("toolvault.backend.read_api.MAX_URL", 1024), mock.patch(
                        "toolvault.backend.read_api.MAX_CATALOG_QUERY", 1008):
                    _, status, body = get(base)
                    self.assertEqual((status, body["error"]["code"]),
                                     (414, "uri_too_long"))
                catalog.revision = "0" * 64
                _, status, body = get({**base, "cursor": cursor})
                self.assertEqual((status, body["error"]["code"]),
                                 (409, "stale_cursor"))
                _, status, body = get({"query": "x" * MAX_URL})
                self.assertEqual((status, body["error"]["code"]),
                                 (414, "uri_too_long"))
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)

    def test_traversal_encoded_separator_denied(self):
        for path in ("/api/v1/tools/..", "/api/v1/tools/%2e%2e",
                     "/api/v1/tools/synthetic-python/sources/%2fetc/preview"):
            with self.subTest(path=path):
                self.assertIn(self.request("GET", path)[0], (400, 404))


if __name__ == "__main__":
    unittest.main()
