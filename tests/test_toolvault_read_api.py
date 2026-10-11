"""Read-only API, confinement, pagination and evidence tests."""
import base64
import hashlib
import http.client
import json
import shutil
import stat
import tempfile
import threading
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from urllib.parse import quote, urlencode, urlsplit

from toolvault.backend.read_api import (
    FIXTURE, SOURCES, MAX_CATALOG_QUERY, MAX_URL, make_server,
)
from toolvault.core.catalog import Catalog, CatalogError, _is_link_or_reparse
from toolvault.core.generation_store import GenerationStore
from toolvault.core.inventory_registry import InventoryRegistry, build_registry
from tests.test_toolvault_generation_store import synthetic_batch
from tests.test_toolvault_registry_catalog_adapter import records, add_packages, add_evidence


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


class _SelectedRegistryStore:
    """Test-only selection over genuine, synthetic Registry v1 files."""

    def __init__(self, path):
        self.path = path
        self.pin_calls = 0
        self.open_pins = 0
        # W2 / B2-C2-01: the server closes its pin after the response bytes are written, so a client can
        # finish reading before the server thread releases the pin. Tests synchronize on the release itself.
        self._changed = threading.Condition()

    @contextmanager
    def pin(self):
        registry = InventoryRegistry(self.path)
        with self._changed:
            self.pin_calls += 1
            self.open_pins += 1
        try:
            yield SimpleNamespace(registry=registry)
        finally:
            registry.close()
            with self._changed:
                self.open_pins -= 1
                self._changed.notify_all()

    def wait_closed(self, timeout=5.0):
        """Block until every pin has been released by the server (event-driven, not a sleep)."""
        with self._changed:
            return self._changed.wait_for(lambda: self.open_pins == 0, timeout)


class RegistryHTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="toolvault-c2-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.number = 0

    def registry(self, data=None, generation="gen-a"):
        self.number += 1
        path = self.root / f"registry-{self.number}.sqlite"
        build_registry(path, records(3) if data is None else data,
                       generation_id=generation, root_id="synthetic")
        return path

    def serve(self, store):
        server = make_server(0, provider="registry", registry_store=store)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(lambda: (server.shutdown(), server.server_close(),
                                 thread.join(timeout=3)))
        return server

    def request(self, server, method, path, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port,
                                                timeout=5)
        try:
            connection.request(method, path, headers=headers or {})
            response = connection.getresponse()
            raw = response.read()
            body = (json.loads(raw) if raw and
                    response.getheader("Content-Type", "").startswith("application/json")
                    else raw)
            return response.status, dict(response.getheaders()), body
        finally:
            connection.close()

    def test_explicit_provider_and_fixture_default(self):
        with self.assertRaises(ValueError):
            make_server(0, provider="registry")
        with self.assertRaises(ValueError):
            make_server(0, provider="fixture", registry_store=object())
        with self.assertRaises(ValueError):
            make_server(0, provider="unexpected")
        fixture = make_server(0)
        fixture.server_close()
        store = _SelectedRegistryStore(self.registry())
        server = self.serve(store)
        self.assertEqual(self.request(server, "GET", "/api/v1/catalog?provider=fixture")[0], 400)
        self.assertEqual(store.pin_calls, 0)

    def test_all_routes_zero_package_and_private_data(self):
        data = records(3)
        add_evidence(data, 21)
        path = self.registry(data)
        store = _SelectedRegistryStore(path)
        server = self.serve(store)
        status, headers, health = self.request(server, "GET", "/api/v1/health")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIn("default-src 'self'", headers["Content-Security-Policy"])
        revision = health["catalog_revision"]
        status, _, page = self.request(server, "GET", "/api/v1/catalog?limit=1")
        self.assertEqual(status, 200)
        self.assertEqual(page["items"][0]["tool_id"], "family-000")
        self.assertTrue(page["next_cursor"])
        status, _, categories = self.request(server, "GET", "/api/v1/categories")
        self.assertEqual(status, 200)
        self.assertEqual(categories["items"], [
            {"category_id": "first", "family_count": 2},
            {"category_id": "second", "family_count": 3},
        ])
        status, _, detail = self.request(
            server, "GET", "/api/v1/tools/family-000?expected_revision=" + revision)
        self.assertEqual(status, 200)
        self.assertEqual(detail["package_versions"], [])
        self.assertEqual(detail["sources"], [])
        self.assertEqual(detail["license"]["status"], "unknown")
        self.assertEqual(len(detail["evidence_summary"]), 20)
        evidence_uri = ("/api/v1/tools/family-000/evidence?cursor=" +
                        detail["evidence_next_cursor"])
        status, _, evidence = self.request(server, "GET", evidence_uri)
        self.assertEqual(status, 200)
        self.assertEqual(len(evidence["items"]), 1)
        self.assertIsNone(evidence["next_cursor"])
        self.assertEqual(self.request(server, "GET", "/api/v1/tools/family-000/sources/x/preview")[0], 404)
        combined = json.dumps([health, page, categories, detail, evidence])
        for secret in ("private-ref", "private-evidence", "hidden/file.py", str(path)):
            self.assertNotIn(secret, combined)
        self.assertEqual(store.pin_calls, 5)
        self.assertTrue(store.wait_closed(), "server did not release its pin")
        self.assertEqual(store.open_pins, 0)

    def test_candidate_only_real_generation_store_and_fail_closed(self):
        store = GenerationStore.create()
        self.addCleanup(lambda: shutil.rmtree(store.root))
        server = self.serve(store)
        self.assertEqual(self.request(server, "GET", "/api/v1/health")[0], 503)
        publication = store.ingest(synthetic_batch())
        status, _, catalog = self.request(server, "GET", "/api/v1/catalog")
        self.assertEqual(status, 200)
        self.assertEqual(catalog["items"], [])
        self.assertEqual(self.request(server, "GET", "/api/v1/categories")[2]["items"], [])
        path = store.root / (publication.generation_id + ".sqlite")
        path.write_bytes(b"corrupt synthetic registry")
        for route in ("/api/v1/health", "/api/v1/catalog", "/api/v1/categories"):
            status, _, body = self.request(server, "GET", route)
            self.assertEqual((status, body["error"]["code"]),
                             (503, "catalog_unavailable"))
            self.assertNotIn(str(store.root), json.dumps(body))
        path.unlink()
        self.assertEqual(self.request(server, "GET", "/api/v1/catalog")[0], 503)

    def test_revision_cursor_binding_and_a_b_a2(self):
        data = records(3)
        a = self.registry(data, "gen-a")
        altered = records(3)
        altered["tool_families"][0]["description"] = "Changed"
        b = self.registry(altered, "gen-b")
        a2 = self.registry(data, "gen-a2")
        store = _SelectedRegistryStore(a)
        server = self.serve(store)
        status, _, page = self.request(server, "GET", "/api/v1/catalog?limit=1")
        self.assertEqual(status, 200)
        cursor = page["next_cursor"]
        revision = page["catalog_revision"]
        status, _, next_page = self.request(server, "GET", "/api/v1/catalog?limit=1&cursor=" + cursor)
        self.assertEqual(status, 200)
        self.assertEqual(next_page["items"][0]["tool_id"], "family-001")
        for suffix in ("&query=changed", "&category=first", "&sort=category"):
            status, _, body = self.request(server, "GET", "/api/v1/catalog?limit=1&cursor=" + cursor + suffix)
            self.assertEqual((status, body["error"]["code"]), (400, "bad_cursor"))
        self.assertEqual(self.request(server, "GET", "/api/v1/catalog?cursor=bad!")[0], 400)
        self.assertEqual(self.request(server, "GET", "/api/v1/categories?expected_revision=BAD")[0], 400)
        self.assertEqual(self.request(server, "GET", "/api/v1/tools/family-000?expected_revision=" + revision)[0], 200)
        category_cursor = self.request(server, "GET", "/api/v1/categories?limit=1")[2]["next_cursor"]
        self.assertIsNotNone(category_cursor)
        for path in (b, a2):
            store.path = path
            status, _, body = self.request(server, "GET", "/api/v1/catalog?limit=1&cursor=" + cursor)
            self.assertEqual((status, body["error"]["code"]), (409, "stale_cursor"))
            status, _, body = self.request(server, "GET", "/api/v1/tools/family-000?expected_revision=" + revision)
            self.assertEqual((status, body["error"]["code"]), (409, "stale_revision"))
            status, _, body = self.request(server, "GET", "/api/v1/categories?limit=1&cursor=" + category_cursor)
            self.assertEqual((status, body["error"]["code"]), (409, "stale_cursor"))
        self.assertTrue(store.wait_closed(), "server did not release its pin")
        self.assertEqual(store.open_pins, 0)

    def test_pin_alive_during_serialization_and_closed_on_errors(self):
        store = _SelectedRegistryStore(self.registry())
        server = self.serve(store)
        handler = server.RequestHandlerClass
        original = handler._send
        observed = []
        written = []
        def checked(instance, status, data, head=False):
            if status == 200:
                observed.append(store.open_pins)
            result = original(instance, status, data, head)
            if status == 200:
                written.append(store.open_pins)   # the pin is still held after the response write
            return result
        # Each request is isolated: the next one starts only after the server released the previous pin,
        # and the server-side records are read only after that release (B2-C2-01).
        with mock.patch.object(handler, "_send", checked):
            self.assertEqual(self.request(server, "GET", "/api/v1/catalog")[0], 200)
            self.assertTrue(store.wait_closed(), "server did not release its pin")
            self.assertEqual(self.request(server, "GET", "/api/v1/tools/missing")[0], 404)
            self.assertTrue(store.wait_closed(), "server did not release its pin")
            with mock.patch("toolvault.backend.read_api.MAX_RESPONSE", 200):
                self.assertEqual(self.request(server, "GET", "/api/v1/catalog")[0], 413)
            self.assertTrue(store.wait_closed(), "server did not release its pin")
        self.assertEqual(observed, [1, 1])
        self.assertEqual(written, [1])
        self.assertEqual(store.open_pins, 0)
        self.assertEqual(store.pin_calls, 3)

    def test_limits_head_methods_and_validation(self):
        data = records(3)
        add_packages(data, 31)
        server = self.serve(_SelectedRegistryStore(self.registry(data)))
        catalog_uri = "/api/v1/catalog?limit=1"
        get_status, get_headers, get_body = self.request(server, "GET", catalog_uri)
        head_status, head_headers, head_body = self.request(server, "HEAD", catalog_uri)
        self.assertEqual((get_status, head_status), (200, 200))
        self.assertEqual(get_headers["Content-Length"], head_headers["Content-Length"])
        self.assertEqual(head_body, b"")
        self.assertTrue(get_body["next_cursor"])
        for uri, expected in (
            ("/api/v1/catalog?limit=no", 400),
            ("/api/v1/catalog?limit=101", 400),
            ("/api/v1/catalog?query=" + "x" * 129, 400),
            ("/api/v1/categories?limit=101", 400),
            ("/api/v1/categories?expected_revision=INVALID", 400),
            ("/api/v1/tools/family-000/evidence?limit=101", 400),
            ("/api/v1/catalog?cursor=bad!", 400),
            ("/api/v1/catalog?" + "x" * 2050, 414),
            ("/api/v1/tools/family-000", 413),
        ):
            with self.subTest(uri=uri[:80]):
                self.assertEqual(self.request(server, "GET", uri)[0], expected)
        for method in ("POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
            self.assertEqual(self.request(server, method, "/api/v1/catalog")[0], 405)
        self.assertEqual(self.request(server, "GET", "/api/v1/health", {"Host": "evil.example"})[0], 403)
        self.assertEqual(self.request(server, "GET", "/api/v1/health", {"Origin": "http://evil.example"})[0], 403)

    def test_actual_256k_response_cap_has_no_partial_json(self):
        data = records()
        add_evidence(data, 100)
        for row in data["evidence"]:
            row["limitations"] = ["x" * 512] * 8
        server = self.serve(_SelectedRegistryStore(self.registry(data)))
        uri = "/api/v1/tools/family-000/evidence?limit=100"
        status, headers, body = self.request(server, "GET", uri)
        self.assertEqual((status, body["error"]["code"]),
                         (413, "response_too_large"))
        self.assertLess(int(headers["Content-Length"]), 1024)
        head_status, head_headers, head_body = self.request(server, "HEAD", uri)
        self.assertEqual(head_status, 413)
        self.assertEqual(head_headers["Content-Length"], headers["Content-Length"])
        self.assertEqual(head_body, b"")

    def test_continuation_preserves_raw_request_encoding(self):
        data = records(3)
        for row in data["tool_families"]:
            row["description"] = "🧰" * 128
            row["category_ids"] = ["a" * 64]
        server = self.serve(_SelectedRegistryStore(self.registry(data)))
        emoji = "🧰"
        for count in (70, 100, 128):
            with self.subTest(count=count):
                base = {"query": emoji * count, "category": "a" * 64,
                        "sort": "name", "limit": 1}
                cursor = None
                seen = []
                while True:
                    uri = "/api/v1/catalog?" + urlencode({**base, **({"cursor": cursor} if cursor else {})})
                    status, _, body = self.request(server, "GET", uri)
                    self.assertEqual(status, 200, body)
                    self.assertLessEqual(len(uri), MAX_URL)
                    seen.extend(row["tool_id"] for row in body["items"])
                    cursor = body["next_cursor"]
                    if cursor is None:
                        break
                self.assertEqual(seen, ["family-000", "family-001", "family-002"])
        escaped = lambda value: "".join(f"%{ord(char):02x}" for char in value)
        encoded_query = quote(emoji * 128, safe="").lower()
        raw = "&".join((escaped("limit") + "=" + escaped("1"),
                        escaped("sort") + "=" + escaped("name"),
                        escaped("category") + "=" + escaped("a" * 64),
                        escaped("query") + "=" + encoded_query))
        uri = "/api/v1/catalog?" + raw
        status, _, body = self.request(server, "GET", uri)
        self.assertLess(len(uri), MAX_URL)
        self.assertEqual((status, body["error"]["code"]), (414, "uri_too_long"))
        mixed = "l%69mit=1&q%75ery=" + encoded_query + "&category=" + "a" * 64
        uri = "/api/v1/catalog?" + mixed
        status, _, body = self.request(server, "GET", uri)
        self.assertEqual(status, 200, body)
        for _ in range(2):
            cursor = body["next_cursor"]
            self.assertIsNotNone(cursor)
            uri = uri + ("&c%75rsor=" if "cursor=" not in uri and "c%75rsor=" not in uri else "") + cursor
            self.assertLessEqual(len(uri), MAX_URL)
            status, _, body = self.request(server, "GET", uri)
            self.assertEqual(status, 200, body)
            if body["next_cursor"]:
                uri = uri[:uri.rfind("=") + 1]

    def test_concurrent_publication_real_store_pins_one_generation(self):
        store = GenerationStore.create()
        self.addCleanup(lambda: shutil.rmtree(store.root))
        first = store.ingest(synthetic_batch())
        server = self.serve(store)
        entered = threading.Event()
        release = threading.Event()
        handler = server.RequestHandlerClass
        original = handler._send
        def blocked(instance, status, data, head=False):
            if status == 200 and isinstance(data, dict) and "catalog_revision" in data:
                entered.set()
                self.assertTrue(release.wait(5))
            return original(instance, status, data, head)
        result = {}
        def reader():
            result["response"] = self.request(server, "GET", "/api/v1/catalog")
        with mock.patch.object(handler, "_send", blocked):
            worker = threading.Thread(target=reader)
            worker.start()
            try:
                self.assertTrue(entered.wait(5))
                second = store.ingest(synthetic_batch("op-b", first.generation_id, 20))
            finally:
                release.set()
                worker.join(timeout=5)
        self.assertEqual(result["response"][0], 200)
        self.assertEqual(result["response"][2]["catalog_revision"], first.registry_revision)
        self.assertEqual(self.request(server, "GET", "/api/v1/catalog")[2]["catalog_revision"], second.registry_revision)

    # ------------------------------------------------------------ W2 / B2-C2-01, B2-C2-02, B2-P13-01
    def test_pin_closes_after_server_tail_not_before_client_read(self):
        """B2-C2-01: the client can finish reading while the server still holds the pin; closure is awaited."""
        release, tail = threading.Event(), threading.Event()

        class TailHeldStore(_SelectedRegistryStore):
            @contextmanager
            def pin(self):
                with super().pin() as pinned:
                    try:
                        yield pinned
                    finally:
                        tail.set()
                        if not release.wait(5):
                            raise AssertionError("tail release timeout")

        store = TailHeldStore(self.registry())
        server = self.serve(store)
        self.addCleanup(release.set)
        status, _, body = self.request(server, "GET", "/api/v1/catalog")
        self.assertEqual((status, len(body["items"])), (200, 3))
        self.assertTrue(tail.wait(5))
        self.assertEqual(store.open_pins, 1)          # the response was complete; the server tail still holds the pin
        release.set()
        self.assertTrue(store.wait_closed())
        self.assertEqual(store.open_pins, 0)

    def _offline_handler(self, server, path, wfile):
        from email.message import Message
        handler = server.RequestHandlerClass.__new__(server.RequestHandlerClass)
        headers = Message()
        headers["Host"] = f"127.0.0.1:{server.server_port}"
        handler.server, handler.path, handler.headers = server, path, headers
        handler.command, handler.request_version = "GET", "HTTP/1.1"
        handler.requestline, handler.client_address = f"GET {path} HTTP/1.1", ("127.0.0.1", 0)
        handler.close_connection, handler.wfile = False, wfile
        return handler

    def test_disconnect_after_response_started_sends_nothing_more(self):
        """B2-C2-02: a socket failure after the status line is not followed by a second (503) response."""
        class Disconnected:
            def write(self, data):
                raise BrokenPipeError("synthetic disconnected peer")
            def flush(self):
                pass
        store = _SelectedRegistryStore(self.registry())
        server = make_server(0, provider="registry", registry_store=store)
        self.addCleanup(server.server_close)
        for path in ("/api/v1/catalog", "/api/v1/tools/family-000", "/registry.html"):
            with self.subTest(path=path):
                handler = self._offline_handler(server, path, Disconnected())
                statuses = []
                original = handler.send_response
                handler.send_response = lambda code, message=None: (statuses.append(code), original(code, message))[1]
                handler._handle()                       # must not raise
                self.assertEqual(statuses, [200])
                self.assertTrue(handler.close_connection)
                self.assertEqual(store.open_pins, 0)

    def test_connection_failure_before_headers_is_not_answered(self):
        """B2-C2-02 (W1-B2 probe shape): a peer failure raised before any header byte gets no 503 retry."""
        store = _SelectedRegistryStore(self.registry())
        server = make_server(0, provider="registry", registry_store=store)
        self.addCleanup(server.server_close)
        handler = self._offline_handler(server, "/api/v1/catalog", None)
        attempts = []
        def disconnected(status, data, head=False):
            attempts.append(status)
            raise BrokenPipeError("synthetic disconnected peer")
        handler._send = disconnected
        handler._handle()                               # must not raise
        self.assertEqual(attempts, [200])
        self.assertTrue(handler.close_connection)
        self.assertEqual(store.open_pins, 0)

    def test_failure_before_response_still_returns_503(self):
        """B2-C2-02 boundary: an OSError before any response byte keeps the generic 503 envelope."""
        class Unavailable(_SelectedRegistryStore):
            @contextmanager
            def pin(self):
                raise OSError("synthetic unavailable store")
                yield  # pragma: no cover
        server = self.serve(Unavailable(self.registry()))
        for method in ("GET", "HEAD"):
            status, headers, body = self.request(server, method, "/api/v1/catalog")
            self.assertEqual(status, 503)
            if method == "GET":
                self.assertEqual(body["error"]["code"], "catalog_unavailable")

    def test_empty_query_marker_means_no_parameters(self):
        """W3: a bare `?` (empty query string) is identical to no query; any non-empty query on a static
        asset, including `?=` and `?&`, is rejected with 400. Applies to both providers."""
        registry = self.serve(_SelectedRegistryStore(self.registry()))
        fixture = make_server(0)
        thread = threading.Thread(target=fixture.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(lambda: (fixture.shutdown(), fixture.server_close(), thread.join(timeout=3)))
        for server, paths in ((registry, ("/", "/registry.html", "/tokens.css", "/api/v1/health", "/api/v1/catalog")),
                              (fixture, ("/", "/app.js", "/tokens.css", "/api/v1/health", "/api/v1/catalog"))):
            for path in paths:
                with self.subTest(path=path, provider=server is registry):
                    plain, marked = self.request(server, "GET", path), self.request(server, "GET", path + "?")
                    self.assertEqual(plain[0], 200)
                    self.assertEqual(marked[0], 200)
                    if not path.startswith("/api/"):
                        self.assertEqual(marked[2], plain[2])
                    else:
                        self.assertEqual(set(marked[2]), set(plain[2]))
            for path in ("/?=", "/?&", "/?x=1", "/tokens.css?v=1"):
                with self.subTest(path=path, provider=server is registry):
                    status, _, body = self.request(server, "GET", path)
                    self.assertEqual((status, body["error"]["code"]), (400, "bad_parameter"))

    def test_static_routes_match_once_decoded_path_only(self):
        """B2-P13-01: percent-encoded aliases of allowed files are served; nothing else becomes reachable."""
        registry = self.serve(_SelectedRegistryStore(self.registry()))
        fixture = make_server(0)
        thread = threading.Thread(target=fixture.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(lambda: (fixture.shutdown(), fixture.server_close(), thread.join(timeout=3)))
        for server, alias, canonical in (
                (registry, "/%72egistry.html", "/registry.html"),
                (registry, "/browser/adapters/registry/%69ndex.js", "/browser/adapters/registry/index.js"),
                (registry, "/registry%2Dapp.js", "/registry-app.js"),
                (fixture, "/%61pp.js", "/app.js"),
                (fixture, "/%69ndex.html", "/index.html"),
                # The standard library collapses leading slashes in the request target before routing.
                (registry, "//registry.html", "/registry.html")):
            with self.subTest(alias=alias):
                expected = self.request(server, "GET", canonical)
                actual = self.request(server, "GET", alias)
                self.assertEqual((actual[0], actual[2]), (200, expected[2]))
                self.assertEqual(actual[1]["Content-Type"], expected[1]["Content-Type"])
        for server, path in (
                (registry, "/%61pp.js"), (fixture, "/%72egistry.html"),
                (registry, "/browser/adapters/registry/%2e%2e/index.js"),
                (registry, "/browser/adapters/%2e%2e/%2e%2e/backend/read_api.py"),
                (registry, "/%2e%2e/backend/read_api.py"), (registry, "/browser/package.json"),
                (registry, "/browser/adapters/registry/%70ackage.json"), (registry, "/REGISTRY.HTML"),
                (registry, "/registry.html%00"), (registry, "/registry.html/"), (registry, "//evil.example/registry.html"),
                (registry, "/%2Fregistry.html"), (fixture, "/tokens.css%3F"), (fixture, "/fixtures/catalog-v0.1.json")):
            with self.subTest(path=path):
                self.assertEqual(self.request(server, "GET", path)[0], 404)



if __name__ == "__main__":
    unittest.main()
