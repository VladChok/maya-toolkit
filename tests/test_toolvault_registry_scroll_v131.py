"""V1-I1.3.1 hardening tests: keyboard Tab / Shift+Tab routes from both panes and resize visibility (A1.3-02).

Chromium (Playwright) against the real C.2 server in Registry mode, synthetic Registry v1 only. Every keyboard
step records direction, the active element (described by tag, id, family id or text), its region, its box and
whether its leading edge is visible in its own scroll owner (below any sticky pane heading).
"""
import json
import re
import tempfile
import threading
import unittest
from pathlib import Path

from toolvault.backend.read_api import make_server
from toolvault.core.inventory_registry import build_registry
from tests.test_toolvault_registry_browser import _SwitchStore, _browser_available
from tests.test_toolvault_registry_browser_m1 import long_records

try:
    from playwright.sync_api import expect, sync_playwright
except ImportError:  # pragma: no cover - environment dependent
    expect = sync_playwright = None

REVEAL = 8

# Describes document.activeElement unambiguously and checks it against its scroll owner.
FOCUS_JS = """() => {
  const a = document.activeElement;
  if (!a || a === document.body || a === document.documentElement) return { name: 'body', region: 'outside-document', visible: true };
  const name = a.tagName.toLowerCase() + (a.id ? '#' + a.id : '') + (a.dataset.familyId ? '[family=' + a.dataset.familyId + ']' : '')
    + (a.dataset.index ? '[evidence=' + a.dataset.index + ']' : '') + (!a.id && !a.dataset.familyId ? '"' + (a.textContent || '').trim().slice(0, 24) + '"' : '');
  const region = a.closest('.catalog-pane') ? 'catalog' : a.closest('.inspector-pane') ? 'inspector'
    : a.closest('.site-header') ? 'header' : a.closest('.status-bar') ? 'status' : a.classList.contains('skip-link') ? 'skip-link' : 'page';
  const r = a.getBoundingClientRect();
  let top = 0, bottom = innerHeight, owner = 'document';
  const pane = a.closest('.pane');
  if (pane && getComputedStyle(pane).overflowY === 'auto' && pane.scrollHeight > pane.clientHeight + 1) {
    const pr = pane.getBoundingClientRect(), head = pane.querySelector('.pane-heading, .inspector-heading');
    top = Math.max(pr.top + pane.clientTop, head && !head.contains(a) ? head.getBoundingClientRect().bottom : 0);
    bottom = pr.top + pane.clientTop + pane.clientHeight; owner = pane.classList.contains('catalog-pane') ? 'catalog-pane' : 'inspector-pane';
  } else if (a.closest('.inspector-pane') && !a.closest('.inspector-heading') && innerWidth <= 900) {
    top = document.getElementById('inspector-heading').getBoundingClientRect().bottom;
  }
  const inHeading = !!a.closest('.pane-heading, .inspector-heading');
  const visible = a.classList.contains('skip-link') ? r.top >= 0 : (inHeading ? r.top >= 0 && r.bottom <= innerHeight : r.top >= top - 1 && r.top < bottom);
  return { name, region, owner, box: { top: Math.round(r.top), bottom: Math.round(r.bottom), height: Math.round(r.height) },
           interval: [Math.round(top), Math.round(bottom)], visible, focusVisible: a.matches(':focus-visible'),
           windowScrollY: Math.round(scrollY) };
}"""

CARD_JS = """(id) => { const c = document.querySelector(`#catalog-list button[data-family-id="${id}"]`).getBoundingClientRect();
  const p = document.querySelector('.catalog-pane'), split = p.scrollHeight > p.clientHeight + 1;
  const h = p.querySelector('.pane-heading').getBoundingClientRect(), pr = p.getBoundingClientRect();
  const top = split ? Math.max(pr.top + p.clientTop, h.bottom) : 0, bottom = split ? pr.top + p.clientTop + p.clientHeight : innerHeight;
  const head = document.getElementById('inspector-title').getBoundingClientRect();
  const sel = document.querySelector('#catalog-list button[aria-selected="true"]');
  return { split, card: { top: Math.round(c.top), bottom: Math.round(c.bottom), height: Math.round(c.height) },
           interval: [Math.round(top), Math.round(bottom)], headingTop: Math.round(head.top), selected: sel ? sel.dataset.familyId : null,
           windowScrollY: Math.round(scrollY), catalogScrollTop: Math.round(p.scrollTop),
           inspectorScrollTop: Math.round(document.querySelector('.inspector-pane').scrollTop) }; }"""


def placed(card, interval):
    top, bottom = interval
    if card["height"] > bottom - top - 2 * REVEAL:
        return abs(card["top"] - (top + REVEAL)) <= 1
    return card["top"] >= top + REVEAL - 1 and card["bottom"] <= bottom - REVEAL + 1


@unittest.skipUnless(_browser_available(), "Playwright with Chromium is not available")
class RegistryScrollV131Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="toolvault-v1-i131-")
        path = Path(cls.temp.name) / "long.sqlite"
        build_registry(path, long_records(60), generation_id="gen-long", root_id="synthetic")
        cls.store = _SwitchStore({"long": path})
        cls.server = make_server(0, provider="registry", registry_store=cls.store)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.temp.cleanup()

    def setUp(self):
        self.store.mode, self.store.delay, self.store.slow_next = "long", 0.0, 0
        self.page = None

    def tearDown(self):
        if self.page is not None:
            self.page.context.close()
            self.assertEqual(self.page_errors, [], "uncaught page errors")

    def open(self, width, height):
        context = self.browser.new_context(viewport={"width": width, "height": height})
        self.page = context.new_page()
        self.page_errors = []
        self.page.on("pageerror", lambda error: self.page_errors.append(str(error)))
        self.page.goto(self.base + "/#catalog")
        expect(self.page.locator("#catalog-state")).not_to_have_text("Loading catalog…", timeout=5000)
        return self.page

    def focus(self):
        return self.page.evaluate(FOCUS_JS)

    def walk(self, key, stop, limit=40):
        """Press key repeatedly; record each step until stop(step) is true. Returns the labelled route."""
        route = []
        for _ in range(limit):
            self.page.keyboard.press(key)
            self.page.wait_for_timeout(60)
            step = self.focus()
            step["direction"] = "forward" if key == "Tab" else "backward"
            route.append(step)
            if stop(step):
                break
        return route

    def select(self, family):
        card = self.page.locator(f'#catalog-list button[data-family-id="{family}"]')
        card.scroll_into_view_if_needed()
        card.click()
        expect(self.page.locator("#inspector")).to_contain_text("Registered package versions", timeout=5000)

    def assert_route_visible(self, route):
        for step in route:
            self.assertTrue(step["visible"], json.dumps(step))

    # ------------------------------------------------------------ keyboard routes in split mode
    def test_k01_tab_forward_from_catalog_through_inspector_and_out(self):
        for width, height in ((1500, 900), (1180, 820), (901, 900)):
            with self.subTest(width=width):
                page = self.open(width, height)
                self.select("family-000")                 # Inspector has a Load more evidence control
                page.locator('#catalog-list button[data-family-id="family-000"]').focus()
                route = self.walk("Tab", lambda s: s["region"] in ("outside-document", "skip-link"))
                names = [s["name"] for s in route]
                self.assertEqual(names[0], "button#catalog-more", json.dumps(route))
                self.assertIn("button#evidence-more", names, json.dumps(route))
                self.assertLess(names.index("button#catalog-more"), names.index("button#evidence-more"))
                self.assertIn(route[-1]["region"], ("outside-document", "skip-link"), json.dumps(route))   # left the panes
                self.assert_route_visible(route)
                self.assertTrue(all(s["windowScrollY"] == 0 for s in route if s["name"] != "body"))
                page.context.close()
                self.page = None

    def test_k02_shift_tab_backward_from_inspector_through_catalog_and_out(self):
        for width, height in ((1500, 900), (1180, 820), (901, 900)):
            with self.subTest(width=width):
                page = self.open(width, height)
                self.select("family-000")
                page.locator("#evidence-more").focus()
                route = self.walk("Shift+Tab", lambda s: s["region"] == "header")
                names = [s["name"] for s in route]
                expected_tail = ["select#density", "button#layout-compact", "button#layout-grid", "select#sort", "select#category", "input#search"]
                self.assertEqual(names[0], "button#catalog-more", json.dumps(route))
                self.assertEqual(names[1], "button[family=family-000]", json.dumps(route))      # roving tab stop = selected card
                self.assertEqual(names[2:8], expected_tail, json.dumps(route))
                self.assertEqual(route[-1]["region"], "header", json.dumps(route))               # exits the Catalog pane
                self.assertEqual(names[-1], "button#nav-catalog", json.dumps(route))
                self.assert_route_visible(route)
                page.context.close()
                self.page = None

    def test_k03_shift_tab_from_catalog_first_control_and_tab_from_inspector_last(self):
        page = self.open(1180, 820)
        self.select("family-000")
        page.locator("#search").focus()
        back = self.walk("Shift+Tab", lambda s: True, limit=1)
        self.assertEqual(back[0]["name"], "button#nav-catalog")
        self.assertEqual(back[0]["region"], "header")
        page.locator("#evidence-more").focus()
        fwd = self.walk("Tab", lambda s: True, limit=1)
        self.assertIn(fwd[0]["region"], ("outside-document", "skip-link"), json.dumps(fwd))
        again = self.walk("Tab", lambda s: s["name"] == "a.skip-link" or s["region"] == "skip-link" or s["name"].startswith("a"), limit=3)
        self.assertTrue(any(s["region"] in ("skip-link", "header") for s in again), json.dumps(again))   # wraps into the page again

    def test_k04_tab_into_tall_cards_never_parks_under_sticky_heading(self):
        page = self.open(1180, 820)
        self.select("family-003")
        page.locator('#catalog-list button[data-family-id="family-003"]').focus()
        route = []
        for key in ("ArrowDown", "ArrowDown", "ArrowUp", "End", "Home"):
            page.keyboard.press(key)
            page.wait_for_timeout(80)
            step = self.focus()
            step["key"] = key
            route.append(step)
        self.assert_route_visible(route)
        self.assertTrue(all(s["region"] == "catalog" for s in route))

    def test_k05_document_mode_routes_no_trap(self):
        for width, height in ((900, 900), (390, 844)):
            with self.subTest(width=width):
                page = self.open(width, height)
                self.select("family-000")                 # narrow: focus goes to the Inspector heading
                fwd = self.walk("Tab", lambda s: s["region"] in ("outside-document", "skip-link"))
                names = [s["name"] for s in fwd]
                self.assertEqual(names[0], "button#inspector-back", json.dumps(fwd))
                self.assertIn("button#evidence-more", names)
                page.locator("#inspector-back").focus()
                back = self.walk("Shift+Tab", lambda s: s["region"] == "header")
                self.assertEqual(back[-1]["region"], "header", json.dumps(back))
                self.assertIn("button#catalog-more", [s["name"] for s in back])
                self.assert_route_visible(back)          # tall cards: leading edge visible after Shift+Tab (document mode)
                self.assert_route_visible(fwd)
                page.context.close()
                self.page = None

    # ------------------------------------------------------------ A1.3-02 resize visibility
    def test_r01_split_to_document_reveals_selected_card_when_catalog_is_active(self):
        page = self.open(901, 900)
        card = page.locator("#catalog-list button").nth(20)
        family = card.get_attribute("data-family-id")
        self.select(family)                               # pointer: the Catalog is the active region
        steps = []
        for width, height in ((900, 900), (899, 900), (901, 900), (900, 900), (1180, 600), (1500, 900)):
            page.set_viewport_size({"width": width, "height": height})
            page.wait_for_timeout(300)
            g = page.evaluate(CARD_JS, family)
            g["viewport"] = f"{width}x{height}"
            steps.append(g)
            self.assertEqual(g["selected"], family, json.dumps(g))
            self.assertTrue(placed(g["card"], g["interval"]), json.dumps(steps))
            if g["split"]:
                self.assertTrue(0 <= g["headingTop"] < height, json.dumps(g))
        self.assertEqual(self.focus()["name"], f"button[family={family}]")

    def test_r02_split_to_document_keeps_inspector_reading_when_inspector_is_active(self):
        page = self.open(901, 900)
        family = page.locator("#catalog-list button").nth(20).get_attribute("data-family-id")
        self.select(family)
        page.locator("#inspector-title").focus()          # the Inspector becomes the active region
        ins = page.locator(".inspector-pane").bounding_box()
        page.mouse.move(ins["x"] + ins["width"] / 2, ins["y"] + 400)
        page.mouse.wheel(0, 400)
        page.wait_for_timeout(250)
        anchor = page.evaluate("""() => { const p = document.querySelector('.inspector-pane'), h = p.querySelector('.inspector-heading').getBoundingClientRect();
            const n = [...document.querySelectorAll('#inspector > *')].find((e) => e.getBoundingClientRect().bottom > h.bottom);
            return { index: [...document.getElementById('inspector').children].indexOf(n), offset: Math.round(n.getBoundingClientRect().top - h.bottom) }; }""")
        page.set_viewport_size({"width": 900, "height": 900})
        page.wait_for_timeout(300)
        after = page.evaluate("""(i) => { const n = document.getElementById('inspector').children[i], r = n.getBoundingClientRect();
            const h = document.getElementById('inspector-heading').getBoundingClientRect();
            return { top: Math.round(r.top), bottom: Math.round(r.bottom), headingBottom: Math.round(h.bottom), innerHeight }; }""", anchor["index"])
        self.assertTrue(after["bottom"] > after["headingBottom"] and after["top"] < after["innerHeight"], json.dumps({"anchor": anchor, "after": after}))
        self.assertEqual(self.focus()["name"], "h2#inspector-title")


if __name__ == "__main__":
    unittest.main()
