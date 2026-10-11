"""P13 real-browser tests: Chromium (Playwright) against the real C.2 server in Registry mode.

Data are genuine synthetic Registry v1 files built with the existing test helpers; a test-only store
switches between them to simulate revision changes and an unavailable Registry. Tests named
"intercepted" replace HTTP responses inside the browser and only prove UI rendering of that status.
Nothing here proves a live production Registry. Missing Playwright or Chromium -> SKIP, never PASS.
Optional: TOOLVAULT_SCREENSHOT_DIR=<dir> stores screenshots outside the repository.
"""
import json
import os
import re
import tempfile
import threading
import time
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

from toolvault.backend.read_api import make_server
from toolvault.core.inventory_registry import InventoryRegistry, build_registry
from tests.test_toolvault_registry_catalog_adapter import add_evidence, add_packages, records

try:
    from playwright.sync_api import expect, sync_playwright
except ImportError:  # pragma: no cover - environment dependent
    expect = sync_playwright = None

_AVAILABLE = None


def _browser_available():
    global _AVAILABLE
    if _AVAILABLE is None:
        _AVAILABLE = False
        if sync_playwright is not None:
            try:
                with sync_playwright() as playwright:
                    playwright.chromium.launch().close()
                _AVAILABLE = True
            except Exception:  # pragma: no cover - environment dependent
                _AVAILABLE = False
    return _AVAILABLE


def _main_records():
    data = records(4)
    statuses = [("UNKNOWN", "UNKNOWN"), ("DISCOVERED", "REPORTED"), ("BLOCKED", "STATIC_CHECKED"),
                ("METADATA_RECORDED", "VERIFIED")]
    for family, (inventory, verification) in zip(data["tool_families"], statuses):
        family["inventory_status"] = inventory
        family["verification_status"] = verification
    add_evidence(data, 21)
    add_packages(data, 2, "family-001")
    add_evidence(data, 3, "package", "package-000")
    data["evidence"].append({
        "evidence_id": "ev-verified-003", "subject_type": "family", "subject_id": "family-003",
        "grade": "verified_runtime", "claim": "Synthetic runtime result", "local_ref_id": "private-evidence",
        "limitations": ["Synthetic"], "recorded_at": "2026-02-01", "provenance_id": "prov",
    })
    data["claims"].append({
        "claim_id": "claim-verified-003", "subject_type": "family", "subject_id": "family-003",
        "field": "verification_status", "value": "VERIFIED", "claim_class": "RUNTIME_RESULT",
        "evidence_id": "ev-verified-003", "provenance_id": "prov",
    })
    return data


class _SwitchStore:
    """Test-only: pins one genuine Registry v1 file per request, chosen by `mode`."""

    def __init__(self, paths):
        self.paths = paths
        self.mode = "main"
        self.delay = 0.0
        self.slow_next = 0
        self.lock = threading.Lock()

    @contextmanager
    def pin(self):
        with self.lock:
            mode, delay = self.mode, self.delay
            if self.slow_next:
                self.slow_next -= 1
                delay = max(delay, 1.2)
        if delay:
            time.sleep(delay)
        registry = InventoryRegistry(self.paths[mode])
        try:
            yield SimpleNamespace(registry=registry)
        finally:
            registry.close()


@unittest.skipUnless(_browser_available(), "Playwright with Chromium is not available")
class RegistryBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="toolvault-p13-browser-")
        root = Path(cls.temp.name)
        huge = records(1)
        add_packages(huge, 31)
        datasets = {"main": _main_records(), "other": records(5), "big": records(35), "big2": records(36),
                    "empty": records(0), "huge": huge}
        paths = {"broken": root / "missing.sqlite"}
        for name, data in datasets.items():
            paths[name] = root / f"{name}.sqlite"
            build_registry(paths[name], data, generation_id=f"gen-{name}", root_id="synthetic")
        cls.store = _SwitchStore(paths)
        cls.server = make_server(0, provider="registry", registry_store=cls.store)
        cls.fixture = make_server(0)
        for server in (cls.server, cls.fixture):
            threading.Thread(target=server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        cls.fixture_base = f"http://127.0.0.1:{cls.fixture.server_port}"
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch()
        cls.shots = os.environ.get("TOOLVAULT_SCREENSHOT_DIR")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        for server in (cls.server, cls.fixture):
            server.shutdown()
            server.server_close()
        cls.temp.cleanup()

    def setUp(self):
        self.store.mode, self.store.delay, self.store.slow_next = "main", 0.0, 0
        self.page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        self.page_errors, self.console_errors, self.requests, self.responses = [], [], [], {}
        self.page.on("pageerror", lambda error: self.page_errors.append(str(error)))
        self.page.on("console", lambda m: self.console_errors.append(m.text) if m.type == "error" else None)
        self.page.on("request", lambda r: self.requests.append(r.url))
        self.page.on("response", lambda r: self.responses.__setitem__(r.url, r.status))

    def tearDown(self):
        if self.shots:
            Path(self.shots).mkdir(parents=True, exist_ok=True)
            self.page.screenshot(path=str(Path(self.shots) / f"{self._testMethodName}.png"), full_page=True)
        self.page.close()
        self.assertEqual(self.page_errors, [], "uncaught page errors")
        for url in self.requests:
            path = url.replace(self.base, "").replace(self.fixture_base, "")
            self.assertRegex(path, r"^/($|tokens\.css|registry\.css|registry-app\.js|browser/adapters/registry/"
                                   r"(index|view-models|request-controller)\.js|index\.html|app\.js|api/v1/"
                                   r"(catalog|categories|tools/[A-Za-z0-9_-]+(/evidence|/sources/[A-Za-z0-9_-]+/preview)?)(\?|$))")

    # ------------------------------------------------------------ helpers
    def open(self, mode="main"):
        self.store.mode = mode
        self.page.goto(self.base + "/#catalog")   # V1-I1.1: Home is the default view
        # expect() polls in Playwright's utility world: no eval, so the page CSP stays fully enforced.
        expect(self.page.locator("#catalog-state")).not_to_have_text("Loading catalog…", timeout=5000)

    def text(self, selector):
        return self.page.inner_text(selector)

    def rows(self):
        return self.page.locator("#catalog-list button[role=option]")

    def select(self, name):
        self.rows().filter(has_text=name).first.click()

    def wait_text(self, selector, pattern, timeout=5000):
        expect(self.page.locator(selector)).to_have_text(re.compile(pattern), timeout=timeout)

    # ------------------------------------------------------------ B1-B2 loading and semantics
    def test_b01_modules_load_from_allow_list_without_errors(self):
        self.open()
        self.assertEqual(self.page.title(), "ToolVault — Registry browser (read-only)")
        for path in ("/", "/tokens.css", "/registry.css", "/registry-app.js", "/browser/adapters/registry/index.js",
                     "/browser/adapters/registry/view-models.js", "/browser/adapters/registry/request-controller.js"):
            self.assertEqual(self.responses.get(self.base + path), 200, path)
        self.assertEqual(self.console_errors, [])
        self.assertEqual(self.rows().count(), 4)
        self.assertRegex(self.text("#registry-status"), r"^Registry revision [0-9a-f]{12} · read-only$")

    def test_b02_exact_registry_statuses_without_inference(self):
        self.open()
        rows = self.text("#catalog-list")
        for expected in ("Inventory: Unknown (not recorded) · UNKNOWN", "Verification: Unknown (not recorded) · UNKNOWN",
                         "Inventory: Discovered · DISCOVERED", "Verification: Reported · REPORTED",
                         "Inventory: Blocked · BLOCKED", "Verification: Static checked · STATIC_CHECKED",
                         "Inventory: Metadata recorded · METADATA_RECORDED", "Verification: Verified · VERIFIED",
                         "Registered package versions: 2"):
            self.assertIn(expected, rows)
        self.assertNotIn("Installed", rows)
        first = self.rows().nth(0).inner_text()
        self.assertIn("Family evidence grades: Reported test", first)
        self.assertIn("Verification: Unknown (not recorded)", first)   # grades never promote status

    def test_b03_loading_state_is_explicit_and_layout_is_reserved(self):
        self.store.delay = 1.0
        self.page.goto(self.base + "/#catalog")   # V1-I1.1: Home is the default view
        self.wait_text("#catalog-state", "^Loading catalog…$")
        self.assertEqual(self.page.get_attribute("#catalog-list", "aria-busy"), "true")
        loading_height = self.page.locator(".catalog-pane").bounding_box()["height"]
        self.store.delay = 0.0
        self.wait_text("#catalog-state", "families shown", timeout=8000)
        self.assertIsNone(self.page.get_attribute("#catalog-list", "aria-busy"))
        self.assertGreaterEqual(loading_height, 500)

    def test_b04_empty_registry_and_no_match_are_different(self):
        self.open("empty")
        self.assertEqual(self.text("#catalog-state"), "No tool families are published in this Registry revision.")
        self.assertEqual(self.rows().count(), 0)
        self.open("main")
        self.page.fill("#search", "zzz-nothing")
        self.wait_text("#catalog-state", "^No families match this search or category\\.$")

    def test_b05_pagination_and_reset_on_parameter_change(self):
        self.open("big")
        self.assertEqual(self.text("#catalog-state"), "30 families shown · more are available.")
        self.page.click("#catalog-more")
        self.wait_text("#catalog-state", "^35 families shown\\.$")
        self.assertTrue(self.page.is_hidden("#catalog-more"))
        self.page.select_option("#sort", "category")
        self.wait_text("#catalog-state", "^30 families shown · more are available\\.$")
        catalog_calls = [u for u in self.requests if "/api/v1/catalog" in u]
        self.assertIn("cursor=", catalog_calls[1])
        self.assertNotIn("cursor=", catalog_calls[-1])
        self.assertIn("sort=category", catalog_calls[-1])

    def test_b06_categories_paged_labels_unreviewed_no_total(self):
        self.open()
        self.wait_text("#category-state", "not summed")
        options = self.page.locator("#category option").all_inner_texts()
        self.assertEqual(options, ["All categories", "first (unreviewed label) · 2 families",
                                   "second (unreviewed label) · 4 families"])
        self.assertNotRegex(self.text("body"), r"\b6 families\b")
        self.page.select_option("#category", "first")
        self.wait_text("#catalog-state", "^2 families shown\\.$")
        self.assertTrue(any("category=first" in u for u in self.requests))

    # ------------------------------------------------------------ B7-B8 inspector and evidence
    def test_b07_inspector_fields_empty_unknown_unavailable(self):
        self.open()
        self.select("Tool 000")
        self.wait_text("#inspector", "Registered package versions \\(0\\)")
        inspector = self.text("#inspector")
        self.assertIn("No package versions are registered for this family. This does not mean the tool is missing or not installed.", inspector)
        self.assertIn("Unknown (not recorded) · UNKNOWN", inspector)
        self.assertEqual(inspector.count("Unavailable in Registry mode"), 5)
        self.assertIn("No claims are recorded", inspector)
        self.select("Tool 001")
        self.wait_text("#inspector", "Registered package versions \\(2\\)")
        self.assertIn("Package version id: package-001", self.text("#inspector"))
        self.select("Tool 003")
        self.wait_text("#inspector", "verification_status: VERIFIED")
        self.assertIn("Class: RUNTIME_RESULT", self.text("#inspector"))
        self.assertIn("Verified runtime · verified_runtime", self.text("#inspector"))

    def test_b08_family_evidence_continuation_20_to_21_with_focus(self):
        self.open()
        self.select("Tool 000")
        self.wait_text("#evidence-more", "^Load more evidence \\(20 of 21 shown\\)$")
        self.assertIn("Family-scoped evidence", self.text("#inspector"))
        self.page.click("#evidence-more")
        self.wait_text("#inspector", "21 of 21 family evidence records shown")
        self.assertEqual(self.page.locator("#evidence-list li").count(), 21)   # 3 package-scoped records stay out
        self.assertEqual(self.page.evaluate("document.activeElement.dataset.index"), "20")
        self.assertTrue(any("/evidence?cursor=" in u and "expected_revision=" in u for u in self.requests))

    # ------------------------------------------------------------ B9-B10 revision changes
    def test_b09_revision_change_during_pagination_discards_everything(self):
        self.open("big")
        self.select("Tool 000")
        self.wait_text("#inspector", "Registered package versions")
        before = self.text("#registry-status")
        self.store.mode = "big2"
        self.page.click("#catalog-more")
        self.wait_text("#registry-status", "The Registry changed")
        self.assertEqual(self.rows().count(), 0)
        self.assertIn("stale_cursor", self.text("#catalog-state"))
        self.assertIn("discarded", self.text("#inspector"))
        self.assertNotIn("Registered package versions", self.text("#inspector"))
        self.assertTrue(self.page.is_visible("#reload"))
        time.sleep(0.4)
        self.assertEqual(self.rows().count(), 0, "no automatic restore")
        self.page.click("#reload")
        self.wait_text("#catalog-state", "^30 families shown")
        self.wait_text("#inspector", "Registered package versions")
        self.assertNotEqual(self.text("#registry-status"), before)
        self.assertTrue(self.page.is_hidden("#reload"))

    def test_b10_detail_from_old_revision_is_rejected(self):
        self.open()
        self.store.mode = "other"
        self.select("Tool 001")
        self.wait_text("#inspector", "HTTP 409 · stale_revision")
        self.assertNotIn("Registered package versions", self.text("#inspector"))
        self.wait_text("#registry-status", "The Registry changed")
        self.page.click("#reload")
        self.wait_text("#catalog-state", "^5 families shown\\.$")
        self.wait_text("#inspector", "Registered package versions \\(0\\)")

    # ------------------------------------------------------------ B11-B13 failures
    def test_b11_unavailable_registry_shows_no_data_and_no_fallback(self):
        self.open("broken")
        # M1 R1.5: one document-level explanation and one primary action for the shared failure.
        self.wait_text("#category-state", "^Categories unavailable\\.$")
        self.assertIn("Registry unavailable — HTTP 503 · catalog_unavailable", self.text("#registry-status"))
        self.assertEqual(self.text("#catalog-state"), "No Registry data shown.")
        self.assertEqual(self.text("body").count("HTTP 503"), 1)
        self.assertEqual(self.rows().count(), 0)
        self.assertNotIn("Tool 0", self.text("body"))
        self.assertTrue(self.page.is_hidden("#catalog-retry"))
        self.assertEqual(self.text("#reload"), "Retry Registry")
        self.store.mode = "main"
        self.page.click("#reload")
        self.wait_text("#catalog-state", "^4 families shown\\.$")
        self.wait_text("#category-state", "not summed")
        self.wait_text("#registry-status", "^Registry revision [0-9a-f]{12} · read-only$")
        self.assertTrue(self.page.is_hidden("#reload"))

    def test_b12_real_413_detail_too_large(self):
        self.open("huge")
        self.select("Tool 000")
        self.wait_text("#inspector", "HTTP 413 · detail_too_large")
        self.assertIn("is not expanded", self.text("#inspector"))
        self.assertTrue(self.page.locator("#inspector button").is_visible())

    def _fulfill(self, pattern, status, code):
        body = json.dumps({"error": {"code": code, "message": code, "request_id": "intercepted"}})
        self.page.route(re.compile(pattern), lambda route: route.fulfill(status=status, body=body,
                                                                        content_type="application/json"))

    def test_b13_intercepted_404_400_414_are_explicit(self):
        self.open()
        self._fulfill(r"/api/v1/tools/family-001(\?|$)", 404, "not_found")
        self.select("Tool 001")
        self.wait_text("#inspector", "not found in the current Registry revision \\(HTTP 404 · not_found\\)")
        self._fulfill(r"/api/v1/catalog\?query=bad", 400, "bad_query")
        self.page.fill("#search", "bad")
        self.wait_text("#catalog-state", "rejected \\(HTTP 400 · bad_query\\)")
        self.assertEqual(self.rows().count(), 0)
        self._fulfill(r"/api/v1/catalog\?query=long", 414, "uri_too_long")
        self.page.fill("#search", "long")
        self.wait_text("#catalog-state", "too long \\(HTTP 414 · uri_too_long\\)")
        self.assertTrue(self.page.is_visible("#catalog-retry"))

    # ------------------------------------------------------------ B14-B16 races, keyboard, mobile
    def test_b14_older_slow_search_never_overwrites_newer_result(self):
        self.open()
        self.store.slow_next = 1
        self.page.fill("#search", "Tool 001")
        time.sleep(0.45)
        self.page.fill("#search", "Tool 002")
        self.wait_text("#catalog-state", "^1 family shown\\.$")
        time.sleep(1.4)
        self.assertEqual(self.rows().all_inner_texts()[0].splitlines()[0], "Tool 002")
        self.assertEqual(self.rows().count(), 1)

    def test_b15_keyboard_navigation_and_visible_focus(self):
        self.open()
        self.rows().nth(0).focus()
        self.page.keyboard.press("ArrowDown")
        self.assertEqual(self.page.evaluate("document.activeElement.dataset.familyId"), "family-001")
        self.assertTrue(self.page.evaluate("document.activeElement.matches(':focus-visible')"))
        self.page.keyboard.press("End")
        self.assertEqual(self.page.evaluate("document.activeElement.dataset.familyId"), "family-003")
        self.page.keyboard.press("Enter")
        self.wait_text("#inspector", "Tool 003")
        self.assertEqual(self.rows().nth(3).get_attribute("aria-selected"), "true")

    def test_b16_mobile_single_column_no_horizontal_scroll(self):
        self.page.set_viewport_size({"width": 390, "height": 844})
        self.open()
        self.assertLessEqual(self.page.evaluate("document.documentElement.scrollWidth"), 390)
        self.assertEqual(self.page.locator("[role=tab], .mobile-nav").count(), 0)
        self.assertTrue(self.page.is_hidden(".inspector-pane"))      # V1-I1.1: Inspector appears on selection
        self.select("Tool 001")
        self.assertEqual(self.page.evaluate("document.activeElement.id"), "inspector-title")
        catalog = self.page.locator(".catalog-pane").bounding_box()
        inspector = self.page.locator(".inspector-pane").bounding_box()
        self.assertGreater(inspector["y"], catalog["y"] + catalog["height"] - 1)
        self.wait_text("#inspector", "Registered package versions \\(2\\)")

    # ------------------------------------------------------------ B17 fixture compatibility
    def test_b17_fixture_mode_p10_unchanged_in_browser(self):
        self.page.goto(self.fixture_base + "/")
        self.page.wait_for_selector("#catalog-list button")
        self.assertEqual(self.page.title(), "ToolVault — Read-only fixture catalog")
        self.page.locator("#catalog-list button").first.click()
        self.page.wait_for_selector("#preview .code-line, #preview .state")
        self.assertGreater(self.page.locator("#catalog-list button").count(), 0)
        status = self.page.request.get(self.fixture_base + "/registry.html").status
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
