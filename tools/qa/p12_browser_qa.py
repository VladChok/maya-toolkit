"""P1.2 actual-browser metadata/privacy QA; ordinary CPython, never Maya.

Uses a separately running fixed-static preview. It does not own or stop that
server, install dependencies, change product files, or execute catalog tools.
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import time
import unittest
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / "toolvault" / "preview_p12"
OPTIONS = None
EVIDENCE = []
PINNED_DATA = {"catalog": "c900c0303843a002f25e36b6535be6394ac5b9117744780aedaf54cd83ac10ac",
               "sources": "a7d47ae90a1f727352e03857273ff6d7dd5e09040e426b77a8c55d54d720f0eb",
               "top10": "53456f3b0667df0d036328b81f15d7ad58053cd3df2511dce52578774c3cf43b"}
ALLOWED = {"/", "/index.html", "/app.js", "/model.js", "/styles.css", "/tokens.css", "/favicon.ico",
           "/assets/engraved-frame.png", "/assets/category-illustrations.png", "/assets/painted-metal.svg",
           "/data/catalog.v1.json", "/data/sources.v1.json", "/data/top10.v1.json"}


def hashes():
    return {str(p.relative_to(UI)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in UI.rglob("*") if p.is_file() and "__pycache__" not in p.parts}


class BrowserQA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch()
        cls.catalog = json.loads((UI / "data/catalog.v1.json").read_text(encoding="utf-8"))
        cls.ledger = json.loads((UI / "data/sources.v1.json").read_text(encoding="utf-8"))
        cls.top10 = json.loads((UI / "data/top10.v1.json").read_text(encoding="utf-8"))
        cls.family_ids = {e["tool_id"] for e in cls.catalog["entries"] if e["count_as_unique_tool"]}

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()

    def setUp(self):
        self.context = self.browser.new_context(viewport={"width": 1500, "height": 900})
        self.requests = []
        self.violations = []
        self.errors = []
        self.context.on("request", lambda req: self.requests.append({"url": req.url, "method": req.method}))
        expected_origin = urlsplit(OPTIONS.url)

        def guard(route):
            request = route.request
            actual = urlsplit(request.url)
            if ((actual.scheme, actual.netloc) != (expected_origin.scheme, expected_origin.netloc)
                    or actual.path not in ALLOWED or actual.query or request.method != "GET"):
                self.violations.append({"url": request.url, "method": request.method})
                route.abort()
            else:
                route.continue_()

        self.context.route("**/*", guard)
        self.page = self.context.new_page()
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.started = time.monotonic()

    def tearDown(self):
        record = {"test": self.id().split(".")[-1], "seconds": round(time.monotonic() - self.started, 3),
                  "network_requests": self.requests, "forbidden_requests": self.violations, "page_errors": self.errors}
        EVIDENCE.append(record)
        try:
            self.assertEqual(self.violations, [], "UI attempted an external, mutation or non-allowlisted request")
            self.assertEqual(self.errors, [], "Unexpected browser JavaScript errors")
        finally:
            self.context.close()

    def load(self):
        self.page.goto(OPTIONS.url, wait_until="networkidle")
        expect(self.page.locator("body")).to_have_attribute("data-loaded", "true")

    def reset(self):
        self.page.locator("#reset-filters").click()
        expect(self.page.locator(".tool-card")).to_have_count(83)

    def ids(self):
        return set(self.page.locator(".tool-card").evaluate_all("els => els.map(e => e.dataset.toolId)"))

    def test_01_pinned_counts_and_permission_axes(self):
        self.load()
        expect(self.page.locator(".tool-card")).to_have_count(83)
        self.assertEqual(self.ids(), self.family_ids)
        expect(self.page.locator("#snapshot-counts")).to_have_text("83 families + 17 ancillary · 0 execution approvals")
        expect(self.page.locator(".category-tile")).to_have_count(8)
        self.assertEqual(sum(int(v) for v in self.page.locator(".category-count").all_text_contents()[1:]), 83)
        expect(self.page.locator("#run-unavailable")).to_be_disabled()
        expect(self.page.locator("#inspector-content")).to_contain_text("NOT_GRANTED")
        expect(self.page.locator("#inspector-content")).to_contain_text("NOT_QUERIED")
        expect(self.page.locator("#inspector-content")).to_contain_text("NOT_RUN")
        for filename in ("catalog", "sources", "top10"):
            response = self.page.request.get(OPTIONS.url + "data/" + filename + ".v1.json")
            self.assertEqual(hashlib.sha256(response.body()).hexdigest(), PINNED_DATA[filename])
            self.assertEqual(hashlib.sha256(response.body()).hexdigest(),
                             hashlib.sha256((UI / "data" / (filename + ".v1.json")).read_bytes()).hexdigest())

    def test_02_search_priority_tools_and_empty_state(self):
        self.load()
        for query, tool_id in (("Center Pivot", "MAYA-019"), ("Cylinder Measure", "MAYA-023"),
                               ("UV Shell Picker", "MAYA-001"), ("Clipping Checker", "MAYA-022"),
                               ("Modeling Pie", "MAYA-009")):
            self.page.locator("#search").fill(query)
            expect(self.page.locator(f'.tool-card[data-tool-id="{tool_id}"]')).to_have_count(1)
            self.page.locator(f'.card-select[data-tool-id="{tool_id}"]').click()
            expect(self.page.locator("#inspector-id")).to_have_text(tool_id)
            expect(self.page.locator("#run-unavailable")).to_be_disabled()
        self.page.locator("#search").fill("NO_SUCH_TOOL_9f8c44")
        expect(self.page.locator(".tool-card")).to_have_count(0)
        expect(self.page.locator("#catalog-status")).to_contain_text("zero count does not mean")
        self.reset()

    def test_03_collections_origin_scope_and_categories(self):
        self.load()
        entries = self.catalog["entries"]
        expected = {
            "top10": {e["tool_id"] for e in self.top10["tools"]},
            "own": {e["tool_id"] for e in entries if e["count_as_unique_tool"] and e["origin"] == "OWN"},
            "installed": {e["tool_id"] for e in entries if e["count_as_unique_tool"] and e["installation"]["status"] in ("FILES_PRESENT", "REPORTED_INSTALLED")} | {"clear.clean_groups"},
            "external": {e["tool_id"] for e in entries if e["count_as_unique_tool"] and e["applicability"] != "MAYA_NATIVE"},
            "legacy": {e["tool_id"] for e in entries if e["count_as_unique_tool"] and "legacy" in e["category"].lower()},
            "ancillary": {e["tool_id"] for e in entries if not e["count_as_unique_tool"]},
        }
        for name, wanted in expected.items():
            self.page.locator("#collection-filter").select_option(name)
            expect(self.page.locator(".tool-card")).to_have_count(len(wanted))
            self.assertEqual(self.ids(), wanted, name)
        expect(self.page.locator("#result-count")).to_have_text("17 ancillary records")
        self.reset()
        self.page.locator("#origin-filter").select_option("THIRD_PARTY")
        expect(self.page.locator(".tool-card")).to_have_count(27)
        self.reset()
        self.page.locator("#scope-filter").select_option("MAYA_NATIVE")
        expect(self.page.locator(".tool-card")).to_have_count(68)
        self.reset()
        self.page.locator('[data-category="model"]').click()
        self.assertIn("MAYA-019", self.ids())
        self.assertNotIn("MAYA-001", self.ids())
        self.page.locator('[data-category="uv"]').click()
        self.assertIn("MAYA-001", self.ids())
        self.assertNotIn("MAYA-019", self.ids())

    def test_clean_groups_is_one_installed_clear_feature(self):
        self.load()
        self.page.locator("#search").fill("clear.clean_groups")
        expect(self.page.locator(".tool-card")).to_have_count(1)
        self.assertEqual(self.ids(), {"clear.clean_groups"})
        self.page.locator("#collection-filter").select_option("installed")
        expect(self.page.locator(".tool-card")).to_have_count(1)
        self.page.locator('.card-select[data-tool-id="clear.clean_groups"]').click()
        expect(self.page.locator("#inspector-id")).to_have_text("clear.clean_groups")
        expect(self.page.locator("#inspector-content")).to_contain_text("CLEAR Maya (CLEAR-P02)")
        expect(self.page.locator("#inspector-content")).to_contain_text("PRODUCTION_INSTALLED")
        expect(self.page.locator("#inspector-content")).to_contain_text("ACCEPT_WITH_LIMITS")
        expect(self.page.locator("#run-unavailable")).to_be_disabled()

    def test_04_session_favorites_do_not_change_permission_or_persist(self):
        self.load()
        star = self.page.locator('.tool-card[data-tool-id="MAYA-019"] .favorite-button')
        star.click()
        self.page.locator("#favorites-filter").click()
        expect(self.page.locator(".tool-card")).to_have_count(1)
        self.assertEqual(self.ids(), {"MAYA-019"})
        expect(self.page.locator("#run-unavailable")).to_be_disabled()
        self.page.locator("#list-view").click()
        expect(self.page.locator("#tool-grid")).to_have_attribute("data-layout", "list")
        self.page.reload(wait_until="networkidle")
        expect(self.page.locator("body")).to_have_attribute("data-loaded", "true")
        expect(self.page.locator('.tool-card[data-tool-id="MAYA-019"] .favorite-button')).to_have_attribute("aria-pressed", "false")
        self.assertEqual(self.page.evaluate("({local:localStorage.length,session:sessionStorage.length})"), {"local": 0, "session": 0})

    def test_05_last_favorite_removal_keeps_keyboard_focus(self):
        self.load()
        self.page.locator(".favorite-button").first.click()
        self.page.locator("#favorites-filter").click()
        self.page.locator(".favorite-button").first.focus()
        self.page.keyboard.press("Enter")
        expect(self.page.locator(".tool-card")).to_have_count(0)
        self.assertNotEqual(self.page.evaluate("document.activeElement.tagName"), "BODY", "Removing the last result lost keyboard focus")

    def test_06_keyboard_cards_tabs_and_escape(self):
        self.load()
        self.page.keyboard.press("Control+f")
        expect(self.page.locator("#search")).to_be_focused()
        first = self.page.locator(".card-select").first
        first.focus()
        self.page.keyboard.press("ArrowRight")
        expect(self.page.locator(".card-select").nth(1)).to_be_focused()
        selected = self.page.locator(".card-select").nth(1).get_attribute("data-tool-id")
        self.page.keyboard.press("Enter")
        expect(self.page.locator("#inspector-id")).to_have_text(selected)
        self.page.keyboard.press("End")
        expect(self.page.locator(".card-select").last).to_be_focused()
        self.page.keyboard.press("Tab")
        expect(self.page.locator(".favorite-button").last).to_be_focused()
        self.page.keyboard.press("Tab")
        expect(self.page.locator("#tab-overview")).to_be_focused()
        self.page.keyboard.press("ArrowRight")
        expect(self.page.locator("#tab-sources")).to_be_focused()
        expect(self.page.locator("#tab-sources")).to_have_attribute("aria-selected", "true")
        for link in self.page.locator("#inspector-content a").all():
            self.assertTrue(link.get_attribute("href").startswith("https://"))
            self.assertEqual(link.get_attribute("rel"), "noopener noreferrer")
        self.page.keyboard.press("End")
        expect(self.page.locator("#tab-requirements")).to_be_focused()
        expect(self.page.locator("#inspector-content")).to_contain_text("Rights / license")

    def test_07_mobile_back_escape_and_search_shortcut(self):
        self.page.set_viewport_size({"width": 390, "height": 844})
        self.load()
        self.page.locator(".card-select").first.click()
        expect(self.page.locator("body")).to_have_attribute("data-mobile-view", "inspector")
        expect(self.page.locator("#inspector-title")).to_be_focused()
        self.page.keyboard.press("Escape")
        expect(self.page.locator("#search")).to_be_focused()
        self.page.locator(".card-select").first.click()
        self.page.keyboard.press("Control+f")
        expect(self.page.locator("#search")).to_be_visible()
        expect(self.page.locator("#search")).to_be_focused()

    def test_08_viewports_scroll_reduced_motion_and_privacy(self):
        self.load()
        for width, height in ((1500, 900), (1180, 820), (900, 900), (390, 844)):
            self.page.set_viewport_size({"width": width, "height": height})
            self.page.wait_for_timeout(80)
            self.assertLessEqual(self.page.evaluate("document.documentElement.scrollWidth"), width + 1)
            for selector in ("#search", "#origin-filter", "#scope-filter", "#grid-view", "#list-view"):
                box = self.page.locator(selector).bounding_box()
                self.assertIsNotNone(box)
                self.assertGreaterEqual(box["x"], -1)
                self.assertLessEqual(box["x"] + box["width"], width + 1, selector)
            self.page.screenshot(path=str(OPTIONS.out / f"qa-preview-{width}x{height}.png"), full_page=False)
        body = self.page.locator("body").inner_text()
        self.assertIsNone(re.search(r"[A-Za-z]:[\\/]|file://|/Users/|/home/", body))
        self.page.emulate_media(reduced_motion="reduce")
        self.assertTrue(self.page.evaluate("matchMedia('(prefers-reduced-motion:reduce)').matches"))
        self.assertEqual(self.page.locator(".tool-card").first.evaluate("e=>getComputedStyle(e).transitionDuration"), "0s")

    def test_09_stale_or_missing_data_fails_closed(self):
        for mode in ("stale", "missing"):
            with self.subTest(mode=mode):
                def intercept(route):
                    if mode == "missing":
                        route.fulfill(status=503, content_type="text/plain", body="unavailable")
                    else:
                        raw = (UI / "data/catalog.v1.json").read_bytes() + b" "
                        route.fulfill(status=200, content_type="application/json", body=raw)
                self.page.route("**/data/catalog.v1.json", intercept)
                self.page.goto(OPTIONS.url, wait_until="networkidle")
                expect(self.page.locator("body")).to_have_attribute("data-loaded", "error")
                expect(self.page.locator(".tool-card")).to_have_count(0)
                expect(self.page.locator("#run-unavailable")).to_be_disabled()
                expect(self.page.locator("#search")).to_be_disabled()
                expect(self.page.locator("#snapshot-counts")).to_have_text("Snapshot validation failed")
                expect(self.page.locator("#catalog-status")).to_contain_text("No metadata or permissions were inferred")
                self.page.unroute("**/data/catalog.v1.json", intercept)

    def test_10_independent_policy_and_private_path_rejection(self):
        self.load()
        payload = {"catalog": self.catalog, "ledger": self.ledger, "top10": self.top10}
        results = self.page.evaluate("""async docs => {
          const m = await import('./model.js');
          const changes = [
            ['approval',d=>{d.catalog.entries[0].approval.toolvault_approved=true}],
            ['runtime',d=>{d.catalog.entries[0].tests.current_runtime='MAYA_TESTED'}],
            ['private',d=>{d.catalog.entries[0].title='C:' + String.fromCharCode(92) + 'private' }],
            ['crossref',d=>{d.catalog.entries[0].source_refs=['DOES_NOT_EXIST']}],
            ['counts',d=>{d.catalog.entries.pop()}]
          ];
          return changes.map(([name,change])=>{let d=structuredClone(docs);change(d);
            try {m.validateSnapshot(d.catalog,d.ledger,d.top10);return {name,accepted:true}}
            catch(e){return {name,accepted:false,code:e.code}}});
        }""", payload)
        self.assertEqual([r["accepted"] for r in results], [False] * 5)

    def test_11_literal_rendering_with_explicit_test_only_pin(self):
        # A different reviewed snapshot would legitimately have different pins.
        # Route replacement is test-local; the immutable product/data bytes stay untouched.
        catalog = json.loads(json.dumps(self.catalog))
        entry = next(e for e in catalog["entries"] if e["tool_id"] == "MAYA-019")
        literal = '<img id="qa-injected" src="https://invalid.example/pixel" onerror="window.QA_INJECTED=1">'
        entry["title"] = literal
        raw = json.dumps(catalog, ensure_ascii=False).encode("utf-8")
        digest = hashlib.sha256(raw).hexdigest()
        model = (UI / "model.js").read_text(encoding="utf-8")
        model = re.sub(r'(catalog:\s*")[0-9a-f]{64}("\s*,)', lambda m: m[1] + digest + m[2], model, count=1)
        self.page.route("**/model.js", lambda route: route.fulfill(status=200, content_type="text/javascript", body=model))
        self.page.route("**/data/catalog.v1.json", lambda route: route.fulfill(status=200, content_type="application/json", body=raw))
        self.load()
        expect(self.page.locator("#inspector-title")).to_have_text(literal)
        expect(self.page.locator("#qa-injected")).to_have_count(0)
        self.assertIsNone(self.page.evaluate("window.QA_INJECTED"))
        self.assertEqual(self.violations, [])

    def test_12_malformed_private_and_approval_upgrade_never_render(self):
        for mode in ("malformed", "private", "approval"):
            with self.subTest(mode=mode):
                if mode == "malformed":
                    raw = b'{"schema":'
                else:
                    catalog = json.loads(json.dumps(self.catalog))
                    if mode == "private":
                        catalog["entries"][0]["title"] = "C:" + chr(92) + "OwnerPrivate" + chr(92) + "secret.py"
                    else:
                        catalog["entries"][0]["approval"]["toolvault_approved"] = True
                    raw = json.dumps(catalog).encode("utf-8")
                digest = hashlib.sha256(raw).hexdigest()
                model = (UI / "model.js").read_text(encoding="utf-8")
                model = re.sub(r'(catalog:\s*")[0-9a-f]{64}("\s*,)', lambda m: m[1] + digest + m[2], model, count=1)
                def model_route(route):
                    route.fulfill(status=200, content_type="text/javascript", body=model)
                def catalog_route(route):
                    route.fulfill(status=200, content_type="application/json", body=raw)
                self.page.route("**/model.js", model_route)
                self.page.route("**/data/catalog.v1.json", catalog_route)
                self.page.goto(OPTIONS.url, wait_until="networkidle")
                expect(self.page.locator("body")).to_have_attribute("data-loaded", "error")
                expect(self.page.locator(".tool-card")).to_have_count(0)
                expect(self.page.locator("#run-unavailable")).to_be_disabled()
                self.assertNotIn("OwnerPrivate", self.page.locator("body").inner_text())
                self.page.unroute("**/model.js", model_route)
                self.page.unroute("**/data/catalog.v1.json", catalog_route)

    def test_13_fixed_server_host_origin_allowlist_and_methods(self):
        # Explicit negative boundary probes; distinct from monitoring UI traffic.
        # They carry no source, command or mutation body and the fixed server
        # must reject them without creating any state.
        parsed = urlsplit(OPTIONS.url)
        rows = []
        checks = [("GET", "/", {}, 200), ("HEAD", "/model.js", {}, 200),
                  ("GET", "/not-a-preview-file", {}, 404),
                  ("GET", "/serve.py", {}, 404),
                  ("GET", "/data/../../private.json", {}, 404),
                  ("GET", "/%69ndex.html", {}, 400),
                  ("GET", "/?run=anything", {}, 400),
                  ("GET", "/", {"Host": "foreign.invalid"}, 403),
                  ("GET", "/", {"Origin": "https://foreign.invalid"}, 403)]
        checks += [(method, "/", {}, 405) for method in ("POST", "PUT", "PATCH", "DELETE", "OPTIONS")]
        for method, path, headers, status in checks:
            connection = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=5)
            try:
                connection.request(method, path, headers=headers)
                response = connection.getresponse()
                body = response.read()
                self.assertEqual(response.status, status, (method, path, headers))
                self.assertIn("default-src 'none'", response.getheader("Content-Security-Policy"))
                self.assertEqual(response.getheader("Cache-Control"), "no-store")
                if method == "HEAD":
                    self.assertEqual(body, b"")
                rows.append({"method": method, "path": path, "expected": status, "observed": response.status})
            finally:
                connection.close()
        EVIDENCE.append({"test": "explicit_static_server_boundary_probes", "checks": rows,
                         "scope": "Deliberate empty-body negative probes; UI still must issue GET-only local allowlisted requests"})

    def test_14_only_owned_fixture_server_is_stopped(self):
        # Own only this new, separate fixture. Never signal the supplied root URL
        # or inspect/terminate processes by name.
        process = subprocess.Popen([sys.executable, "-I", "-B", "-u", str(UI / "serve.py"), "--port", "0"],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0)
        ready = queue.Queue()
        reader = threading.Thread(target=lambda: ready.put(process.stdout.readline()), daemon=True)
        reader.start()
        fixture_url = None
        try:
            line = ready.get(timeout=10).decode("utf-8").strip()
            self.assertTrue(line.startswith("TOOLVAULT_P12_LOCAL_URL=http://127.0.0.1:"), line)
            fixture_url = line.split("=", 1)[1]
            self.assertNotEqual(fixture_url.rstrip("/"), OPTIONS.url.rstrip("/"))
            parsed = urlsplit(fixture_url)
            connection = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=5)
            try:
                connection.request("GET", "/")
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                response.read()
            finally:
                connection.close()
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
            for pipe in (process.stdout, process.stderr):
                pipe.close()
            reader.join(timeout=1)
        self.assertIsNotNone(process.poll())
        self.assertFalse(reader.is_alive())
        self.load()  # Root-owned preview remains available after fixture shutdown.
        EVIDENCE.append({"test": "owned_fixture_server_lifecycle", "owned_child_exited": True,
                         "reader_stopped": True, "root_preview_remained_available": True,
                         "method": "Popen.terminate on the owned fixture only; kill fallback bounded",
                         "graceful_real_console_ctrl_c": "NOT_RUN"})

    def test_15_all_actual_titles_and_ids_remain_separate_and_unclipped(self):
        self.load()
        checked = 0
        for width, height in ((1500, 900), (1180, 820), (900, 900), (390, 844)):
            self.page.set_viewport_size({"width": width, "height": height})
            for collection in ("all", "ancillary"):
                self.page.locator("#collection-filter").select_option(collection)
                for mode in ("grid", "list"):
                    self.page.locator("#" + mode + "-view").click()
                    violations = self.page.locator(".tool-card").evaluate_all("""cards => cards.flatMap(card => {
                      const title = card.querySelector('.card-title');
                      const id = card.querySelector('.card-id');
                      const button = card.querySelector('.card-select');
                      const t = title.getBoundingClientRect(), i = id.getBoundingClientRect(), b = button.getBoundingClientRect();
                      const issues = [];
                      if (t.bottom > i.top + 1) issues.push('title overlaps ID');
                      for (const [name,node] of [['title',title],['ID',id]]) {
                        const r=node.getBoundingClientRect();
                        if (node.scrollHeight > node.clientHeight+1 || node.scrollWidth > node.clientWidth+1)
                          issues.push(name+' text box clips content');
                        if (r.left < b.left-1 || r.right > b.right+1 || r.top < b.top-1 || r.bottom > b.bottom+1)
                          issues.push(name+' extends outside card button');
                      }
                      return issues.length ? [{id:card.dataset.toolId,issues,titleBottom:t.bottom,idTop:i.top}] : [];
                    })""")
                    self.assertEqual(violations, [], (width, height, collection, mode, violations[:10]))
                    checked += self.page.locator(".tool-card").count()
        EVIDENCE.append({"test": "all_actual_title_identity_geometry", "card_layout_samples": checked,
                         "families": 83, "ancillary": 17, "viewport_count": 4, "layouts": ["grid", "list"]})


class RecordingResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rows = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.rows.append({"id": test.id(), "status": "PASS"})

    def addFailure(self, test, error):
        super().addFailure(test, error)
        self.rows.append({"id": test.id(), "status": "FAIL", "detail": self._exc_info_to_string(error, test)})

    def addError(self, test, error):
        super().addError(test, error)
        self.rows.append({"id": test.id(), "status": "ERROR", "detail": self._exc_info_to_string(error, test)})

    def addSubTest(self, test, subtest, error):
        super().addSubTest(test, subtest, error)
        if error is not None:
            self.rows.append({"id": subtest.id(), "status": "FAIL_SUBTEST", "detail": self._exc_info_to_string(error, test)})


def main():
    global OPTIONS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--out", required=True, type=Path)
    OPTIONS = parser.parse_args()
    OPTIONS.url = OPTIONS.url.rstrip("/") + "/"
    parsed = urlsplit(OPTIONS.url)
    if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or parsed.path != "/" or parsed.query:
        parser.error("A root-owned numeric-loopback static preview URL is required")
    OPTIONS.out = OPTIONS.out.resolve()
    OPTIONS.out.mkdir(parents=True, exist_ok=True)
    before = hashes()
    started = time.monotonic()
    result = unittest.TextTestRunner(verbosity=2, resultclass=RecordingResult).run(unittest.defaultTestLoader.loadTestsFromTestCase(BrowserQA))
    after = hashes()
    report = {"schema": "toolvault-p12-browser-qa/1", "url": OPTIONS.url, "runtime": "Ordinary CPython + real Chromium; no Maya",
              "test_count": result.testsRun, "seconds": round(time.monotonic() - started, 3),
              "browser_engine": "Chromium", "browser_version": BrowserQA.browser.version,
              "viewports": [[1500, 900], [1180, 820], [900, 900], [390, 844]],
              "verdict": "FAIL" if not result.wasSuccessful() else "PASS" if before == after else "NOT_COMPLETED_SOURCE_CHANGED",
              "pass_count": sum(row["status"] == "PASS" for row in result.rows),
              "failure_count": len(result.failures), "error_count": len(result.errors), "skip_count": len(result.skipped),
              "results": result.rows,
              "source_hashes_before": before, "source_hashes_after": after,
              "source_hashes_unchanged": before == after, "evidence": EVIDENCE,
              "limits": ["Screenshot composition/art review is separate", "Fail-closed/XSS route overrides are test-local only", "Root-owned static server was not stopped"]}
    (OPTIONS.out / "browser-qa.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not result.wasSuccessful():
        return 1
    return 0 if before == after else 2


if __name__ == "__main__":
    sys.exit(main())
