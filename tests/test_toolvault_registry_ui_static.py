"""P13 static-serving and Registry page safety tests (stdlib only).

Proves the exact static allow-lists of C.2 in both providers, P10 fixture compatibility,
security headers, HEAD behavior and DOM-safety rules of the Registry browser page.
"""
import http.client
import re
import tempfile
import threading
import unittest
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath

from toolvault.backend.read_api import FIXTURE_STATIC, REGISTRY_STATIC, make_server
from toolvault.core.inventory_registry import build_registry
from tests.test_toolvault_read_api import _SelectedRegistryStore
from tests.test_toolvault_registry_catalog_adapter import records

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "toolvault" / "ui"
P10_ROUTES = {"/": "index.html", "/index.html": "index.html", "/app.js": "app.js", "/tokens.css": "tokens.css"}
REGISTRY_ONLY = sorted(set(REGISTRY_STATIC) - set(P10_ROUTES))
MEDIA = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}
NEVER_SERVED = [
    "/browser/package.json", "/package.json", "/browser/", "/browser", "/browser/adapters/registry/",
    "/browser/adapters/registry/../../../app.js", "/browser/adapters/registry/%2e%2e/index.js",
    "/browser/adapters/registry/missing.js", "/REGISTRY.HTML", "/registry.html/", "//x/registry.html",
    "/registry.js", "/ui/registry.html", "/toolvault/ui/registry-app.js", "/fixtures/catalog-v0.1.json",
]


class _Server:
    def __init__(self, provider, store=None):
        if provider == "registry":
            self.server = make_server(0, provider="registry", registry_store=store)
        else:
            self.server = make_server(0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def request(self, method, path):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            connection.request(method, path)
            response = connection.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            connection.close()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)


class StaticServingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="toolvault-p13-static-")
        path = Path(cls.temp.name) / "registry.sqlite"
        build_registry(path, records(2), generation_id="gen-a", root_id="synthetic")
        cls.fixture = _Server("fixture")
        cls.registry = _Server("registry", _SelectedRegistryStore(path))

    @classmethod
    def tearDownClass(cls):
        cls.fixture.close()
        cls.registry.close()
        cls.temp.cleanup()

    def assert_static(self, server, path, filename):
        status, headers, body = server.request("GET", path)
        self.assertEqual(status, 200, path)
        self.assertEqual(body, (UI / filename).read_bytes(), path)
        self.assertEqual(headers["Content-Type"], MEDIA[PurePosixPath(filename).suffix], path)
        self.assertEqual(headers["Cache-Control"], "no-store", path)
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff", path)
        self.assertIn("script-src 'self'", headers["Content-Security-Policy"], path)
        self.assertIn("connect-src 'self'", headers["Content-Security-Policy"], path)
        self.assertEqual(int(headers["Content-Length"]), len(body), path)

    def test_allow_lists_are_exact(self):
        self.assertEqual(FIXTURE_STATIC, P10_ROUTES)
        self.assertEqual(REGISTRY_STATIC["/"], "registry.html")
        self.assertEqual(REGISTRY_STATIC["/index.html"], "registry.html")
        self.assertNotIn("/app.js", REGISTRY_STATIC)
        for path, filename in REGISTRY_STATIC.items():
            self.assertTrue((UI / filename).is_file(), filename)
            self.assertIn(PurePosixPath(filename).suffix, MEDIA)
            self.assertNotIn("..", filename)
        self.assertNotIn("package.json", " ".join(REGISTRY_STATIC.values()))

    def test_fixture_mode_keeps_p10_routes_byte_for_byte(self):
        for path, filename in P10_ROUTES.items():
            self.assert_static(self.fixture, path, filename)

    def test_fixture_mode_hides_registry_assets(self):
        for path in REGISTRY_ONLY:
            status, _, body = self.fixture.request("GET", path)
            self.assertEqual(status, 404, path)
            self.assertNotIn(b"Registry browser", body)

    def test_registry_mode_serves_registry_page_and_modules(self):
        for path, filename in REGISTRY_STATIC.items():
            self.assert_static(self.registry, path, filename)
        status, _, _ = self.registry.request("GET", "/app.js")
        self.assertEqual(status, 404)

    def test_head_matches_get_without_body(self):
        for server, routes in ((self.fixture, P10_ROUTES), (self.registry, REGISTRY_STATIC)):
            for path, filename in routes.items():
                status, headers, body = server.request("HEAD", path)
                self.assertEqual(status, 200, path)
                self.assertEqual(body, b"", path)
                self.assertEqual(int(headers["Content-Length"]), len((UI / filename).read_bytes()), path)

    def test_nothing_else_is_served(self):
        for server in (self.fixture, self.registry):
            for path in NEVER_SERVED:
                status, _, body = server.request("GET", path)
                self.assertIn(status, (400, 404), path)
                self.assertNotIn(b'"type": "module"', body, path)

    def test_static_rejects_parameters_and_mutation(self):
        for server, path in ((self.registry, "/registry-app.js"), (self.fixture, "/app.js")):
            self.assertEqual(server.request("GET", path + "?x=1")[0], 400)
            self.assertEqual(server.request("POST", path)[0], 405)

    def test_api_behavior_unchanged(self):
        self.assertEqual(self.registry.request("GET", "/api/v1/health")[0], 200)
        self.assertEqual(self.registry.request("GET", "/api/v1/tools/family-000/sources/x/preview")[0], 404)
        self.assertEqual(self.fixture.request("GET", "/api/v1/categories")[0], 404)


class _PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.labels, self.scripts, self.inputs, self.roles, self.styles = [], [], [], [], [], []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if "role" in attrs:
            self.roles.append(attrs["role"])
        if tag == "label":
            self.labels.append(attrs.get("for"))
        if tag == "script":
            self.scripts.append(attrs)
        if tag == "link":
            self.styles.append(attrs.get("href"))
        if tag in {"input", "select"}:
            self.inputs.append(attrs.get("id"))


class RegistryPageSafetyTests(unittest.TestCase):
    def setUp(self):
        self.html = (UI / "registry.html").read_text(encoding="utf-8")
        self.app = (UI / "registry-app.js").read_text(encoding="utf-8")
        self.code = "\n".join(line for line in self.app.splitlines() if not line.strip().startswith("//"))

    def test_markup_labels_single_module_and_no_tabs(self):
        parser = _PageParser()
        parser.feed(self.html)
        self.assertEqual(len(parser.ids), len(set(parser.ids)))
        self.assertTrue(set(parser.inputs).issubset(set(parser.labels)))
        self.assertEqual(parser.scripts, [{"type": "module", "src": "/registry-app.js"}])
        self.assertEqual(parser.styles, ["/tokens.css", "/registry.css"])
        self.assertNotIn("tab", parser.roles)
        self.assertNotIn("tablist", parser.roles)
        for needed in ("registry-status", "reload", "catalog-list", "catalog-state", "catalog-more",
                       "catalog-retry", "inspector", "inspector-title", "search", "category", "sort"):
            self.assertIn(needed, parser.ids)
        for word in ("fixture", "synthetic", "Code Preview", "Install", "Run "):
            self.assertNotIn(word, self.html)

    def test_dom_safe_rendering_and_no_dynamic_code(self):
        for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "eval(", "new Function(",
                          "import(", "document.write(", "setAttribute(\"on", "localStorage", "XMLHttpRequest"):
            self.assertNotIn(forbidden, self.code, forbidden)
        self.assertIn("textContent", self.code)
        self.assertEqual(self.code.count("fetch("), 1)
        self.assertIn('method: "GET"', self.code)
        self.assertIn('credentials: "omit"', self.code)
        self.assertIn('startsWith("/api/v1/")', self.code)
        for word in ("fixture", "synthetic", "/preview", "install(", "execute", "maya.cmds"):
            self.assertNotIn(word, self.code, word)

    def test_semantics_kept_separate(self):
        self.assertIn('"Inventory status"', self.code)
        self.assertIn('"Verification status"', self.code)
        self.assertIn("Family-scoped evidence", self.code)
        self.assertIn("does not mean the tool is missing or not installed", self.code)
        self.assertIn("Unavailable in Registry mode", self.code)
        self.assertIn("Unknown (not recorded)", self.code)
        self.assertNotIn("Verification unknown", self.code)

    def test_keyboard_support_present(self):
        for token in ("ArrowDown", "ArrowUp", '"Home"', '"End"', 'event.key === "Enter"', 'event.key === " "',
                      "aria-selected", "aria-busy", ".focus()"):
            self.assertIn(token, self.code, token)

    def test_module_imports_resolve_inside_the_allow_list(self):
        served = {path: name for path, name in REGISTRY_STATIC.items() if name.endswith(".js")}
        for path, filename in served.items():
            source = (UI / filename).read_text(encoding="utf-8")
            self.assertNotIn("import(", "\n".join(l for l in source.splitlines() if not l.strip().startswith("//")))
            for spec in re.findall(r'^\s*(?:import|export)\b[^"\']*?from\s+["\']([^"\']+)["\']', source, re.M):
                self.assertTrue(spec.startswith("./"), f"{filename}: {spec}")
                target = str(PurePosixPath(path).parent / spec[2:])
                self.assertIn(target, REGISTRY_STATIC, f"{filename} imports {spec} -> {target}")


if __name__ == "__main__":
    unittest.main()
