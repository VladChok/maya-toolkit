"""V1-I1.1 Graphite Library browser tests: Chromium (Playwright) against the real C.2 server in Registry mode.

Covers Library Home, Category Browser, Grid / Compact list, Comfortable / Dense, D1 (selected card stays
visible after the Inspector reflow) and D2 (Load next hands focus to the first appended card), on genuine
synthetic Registry v1 files. Intercepted responses are used only where named. Missing Playwright -> SKIP.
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
from tests.test_toolvault_registry_browser_m1 import CLIP_JS, long_records
from tests.test_toolvault_registry_catalog_adapter import records

try:
    from playwright.sync_api import expect, sync_playwright
except ImportError:  # pragma: no cover - environment dependent
    expect = sync_playwright = None

DEMO_CATEGORIES = ("Modeling", "Animation", "Rigging", "Workflow")
REVEAL = 8   # D1/D2 effective interval margin (CSS px)

STATE_JS = """() => { const a = document.activeElement, sel = document.querySelector('#catalog-list button[aria-selected="true"]');
  const box = (n) => { if (!n) return null; const r = n.getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom), height: Math.round(r.height) }; };
  return { active: a === document.body ? 'body' : (a.id || a.dataset.familyId || a.tagName.toLowerCase()),
           activeIsCard: !!(a && a.matches && a.matches('#catalog-list button')), activeSelected: a && a.getAttribute ? a.getAttribute('aria-selected') : null,
           focusVisible: a && a.matches ? a.matches(':focus-visible') : false, transferCue: !!(a && a.classList && a.classList.contains('focus-transfer')),
           selectedId: sel ? sel.dataset.familyId : null, selectedBox: box(sel), activeBox: box(a === document.body ? null : a),
           scrollY: Math.round(scrollY), paneScroll: Math.round(document.querySelector('.catalog-pane').scrollTop),
           viewport: [innerWidth, innerHeight], cards: document.querySelectorAll('#catalog-list button').length }; }"""


def many_categories():
    data = long_records(60)
    for index, family in enumerate(data["tool_families"][20:32]):
        family["category_ids"] = family["category_ids"] + [f"extra-{index:02d}"]
    return data


@unittest.skipUnless(_browser_available(), "Playwright with Chromium is not available")
class RegistryLibraryV1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="toolvault-v1-i1-")
        root = Path(cls.temp.name)
        datasets = {"long": long_records(60), "long2": long_records(61), "many": many_categories(), "empty": records(0)}
        paths = {"broken": root / "missing.sqlite"}
        for name, data in datasets.items():
            paths[name] = root / f"{name}.sqlite"
            build_registry(paths[name], data, generation_id=f"gen-{name}", root_id="synthetic")
        cls.store = _SwitchStore(paths)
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
            self.close()

    def close(self):
        self.page.context.close()
        self.assertEqual(self.page_errors, [], "uncaught page errors")
        for url in self.requests:
            self.assertRegex(url.replace(self.base, ""), r"^/($|tokens\.css|registry\.css|registry-app\.js|browser/adapters/registry/"
                                                         r"(index|view-models|request-controller)\.js|api/v1/(catalog|categories|"
                                                         r"tools/[A-Za-z0-9_-]+(/evidence)?)(\?|$))")
        self.page = None

    # ------------------------------------------------------------ helpers
    def open(self, width=1500, height=900, mode="long", view="", touch=False):
        context = self.browser.new_context(viewport={"width": width, "height": height}, has_touch=touch, is_mobile=touch)
        self.page = context.new_page()
        self.page_errors, self.requests = [], []
        self.page.on("pageerror", lambda error: self.page_errors.append(str(error)))
        self.page.on("request", lambda r: self.requests.append(r.url))
        self.store.mode = mode
        self.page.goto(self.base + "/" + (f"#{view}" if view else ""))
        expect(self.page.locator("#catalog-state")).not_to_have_text("Loading catalog…", timeout=5000)
        expect(self.page.locator("#category-state")).not_to_have_text("Loading categories…", timeout=5000)
        return self.page

    def wait_text(self, selector, pattern, timeout=5000):
        expect(self.page.locator(selector)).to_have_text(re.compile(pattern), timeout=timeout)

    def row(self, family_id):
        return self.page.locator(f'#catalog-list button[data-family-id="{family_id}"]')

    def state(self):
        return self.page.evaluate(STATE_JS)

    def api(self):
        return [u for u in self.requests if "/api/v1/" in u]

    def interval(self):
        """The Catalog scroll owner's visible interval: the Catalog pane below its sticky heading in the V1-I1.3
        split mode, otherwise the viewport (document scrolling)."""
        return self.page.evaluate("""() => { const p = document.querySelector('.catalog-pane');
            if (getComputedStyle(p).overflowY !== 'auto') return [0, innerHeight];
            const r = p.getBoundingClientRect(), h = p.querySelector('.pane-heading').getBoundingClientRect();
            return [Math.max(r.top + p.clientTop, h.bottom), r.top + p.clientTop + p.clientHeight]; }""")

    def fully_inside(self, box, height=None):
        top, bottom = self.interval()
        return box is not None and box["top"] >= top + REVEAL - 1 and box["bottom"] <= bottom - REVEAL + 1

    def placed(self, box):
        """D1/D2 placement rule: fully inside the owner interval if it fits, else leading edge at the interval top."""
        top, bottom = self.interval()
        if box["height"] <= bottom - top - 2 * REVEAL:
            return self.fully_inside(box)
        return abs(box["top"] - (top + REVEAL)) <= 1

    # ------------------------------------------------------------ Home and categories
    def test_l01_home_is_default_with_real_category_ids(self):
        page = self.open()
        self.assertTrue(page.is_visible("#library-home"))
        self.assertTrue(page.is_hidden("#catalog-view"))
        self.assertEqual(page.get_attribute("#nav-home", "aria-current"), "page")
        tiles = page.locator("#home-tiles .category-tile")
        self.assertEqual(tiles.count(), 8)
        labels = page.locator("#home-tiles .tile-label").all_inner_texts()
        self.assertIn("first", labels)
        self.assertIn("second", labels)
        body = page.inner_text("body")
        for word in DEMO_CATEGORIES:
            self.assertNotIn(word, body)                 # demo taxonomy is not carried over
        self.assertNotRegex(body, r"\b60 families\b")    # no global total
        self.assertIn("29 families in this category", body)
        self.assertTrue(page.is_visible("#home-all"))

    def test_l02_category_browser_lists_all_and_home_limits_to_eight(self):
        page = self.open(mode="many")
        self.wait_text("#home-state", "Showing the first 8 categories")
        self.assertEqual(page.locator("#home-tiles .category-tile").count(), 8)
        page.click("#nav-categories")
        self.assertTrue(page.is_visible("#category-browser"))
        expect(page.locator("#categories-title")).to_be_focused()
        self.assertEqual(page.locator("#category-tiles .category-tile").count(), 20)
        self.assertEqual(page.locator("#category-tiles .tile-note").first.inner_text(), "Registry id · no reviewed label yet")

    def test_l03_category_tile_opens_filtered_catalog_and_all_tools_clears(self):
        page = self.open()
        page.locator('#home-tiles .category-tile[data-category="first"]').click()
        self.wait_text("#catalog-state", "^29 families shown")
        self.assertEqual(page.inner_text("#catalog-title"), "Category first")
        self.assertEqual(page.input_value("#category"), "first")
        self.assertTrue(any("category=first" in u for u in self.api()))
        expect(page.locator("#catalog-title")).to_be_focused()
        page.click("#nav-home")
        page.click("#home-all")
        self.wait_text("#catalog-state", "^30 families shown · more are available")
        self.assertEqual(page.inner_text("#catalog-title"), "All Tools")
        self.assertEqual(page.input_value("#category"), "")

    def test_l04_keyboard_reaches_and_activates_tiles(self):
        page = self.open()
        page.focus("#nav-catalog")
        for _ in range(12):
            page.keyboard.press("Tab")
            if page.evaluate("document.activeElement.classList.contains('category-tile')"):
                break
        category = page.evaluate("document.activeElement.dataset.category")
        self.assertTrue(category)
        page.keyboard.press("Enter")
        self.wait_text("#catalog-title", f"^Category {category}$")
        page.click("#nav-categories")
        page.focus('#category-tiles .category-tile[data-category="second"]')
        page.keyboard.press("Space")
        self.wait_text("#catalog-title", "^Category second$")

    # ------------------------------------------------------------ Grid / Compact, Comfortable / Dense
    def test_l05_layout_and_density_are_local_and_keep_selection(self):
        page = self.open(view="catalog")
        self.row("family-002").click()
        self.wait_text("#inspector", "Registered package versions")
        calls = len(self.api())
        x = lambda n: round(self.row(f"family-00{n}").bounding_box()["x"])
        grid_x = {x(0), x(1), x(2)}
        page.click("#layout-compact")
        self.assertEqual(page.get_attribute("#layout-compact", "aria-pressed"), "true")
        self.assertEqual(len({x(0), x(1), x(2)}), 1)
        self.assertGreater(len(grid_x), 1)
        expect(page.locator("#layout-compact")).to_be_focused()
        pad = lambda: self.row("family-002").evaluate("(el) => parseFloat(getComputedStyle(el).paddingTop)")
        comfortable = pad()
        page.select_option("#density", "dense")
        self.assertLess(pad(), comfortable)
        page.click("#layout-grid")
        self.assertEqual(self.row("family-002").get_attribute("aria-selected"), "true")
        self.assertEqual(page.locator('#catalog-list button[aria-selected="true"]').count(), 1)
        self.assertIn("Tool 002", page.inner_text("#inspector"))
        self.assertEqual(len(self.api()), calls, "layout and density must not request anything")

    # ------------------------------------------------------------ D1
    def _d1(self, width, height, density):
        page = self.open(width, height, view="catalog")
        if density == "dense":
            page.select_option("#density", "dense")
        last = page.locator("#catalog-list button").nth(29)       # end of the loaded page
        family = last.get_attribute("data-family-id")
        last.scroll_into_view_if_needed()
        before = self.state()
        last.click()
        self.wait_text("#inspector", "Registered package versions")
        after = self.state()
        heading = page.locator("#inspector-title").bounding_box()
        record = {"width": width, "density": density, "family": family, "before": before, "after": after,
                  "inspectorHeadingTop": round(heading["y"])}
        self.assertEqual(after["selectedId"], family, json.dumps(record))
        self.assertTrue(self.placed(after["selectedBox"]), json.dumps(record))
        self.assertEqual(after["active"], family, json.dumps(record))         # wide: focus stays on the card (M1)
        self.close()
        return record

    def test_l06_d1_selected_card_visible_after_inspector_reflow(self):
        for width, height in ((1500, 900), (1180, 820), (901, 900)):
            for density in ("comfortable", "dense"):
                with self.subTest(width=width, density=density):
                    self._d1(width, height, density)

    def test_l07_d1_layout_change_reveals_visible_selection_but_respects_scrolling_away(self):
        page = self.open(1180, 820, view="catalog")
        self.row("family-001").click()
        self.wait_text("#inspector", "Registered package versions")
        page.click("#layout-compact")                     # selected card visible while the toolbar is used
        s = self.state()
        self.assertTrue(self.placed(s["selectedBox"]), json.dumps(s))
        expect(page.locator("#layout-compact")).to_be_focused()
        far = page.locator("#catalog-list button").nth(25)
        far_id = far.get_attribute("data-family-id")
        far.scroll_into_view_if_needed()
        far.click()                                       # select a family far down the list
        self.wait_text("#inspector", "Registered package versions")
        page.locator("#density").focus()                  # user goes back to the toolbar: selection is now off screen
        page.wait_for_timeout(200)
        away = self.state()
        self.assertFalse(self.fully_inside(away["selectedBox"], 820))
        page.keyboard.press("ArrowDown")                  # density -> dense via keyboard
        page.wait_for_timeout(200)
        after = self.state()
        self.assertEqual(after["selectedId"], far_id)
        self.assertEqual(after["active"], "density")
        self.assertLessEqual(abs(after["scrollY"] - away["scrollY"]), 40, "no jump back to an off-screen selection")
        self.assertLessEqual(abs(after["paneScroll"] - away["paneScroll"]), 40, "no Catalog pane jump either (V1-I1.3)")

    def test_l08_d1_resize_reveals_visible_selection(self):
        page = self.open(1500, 900, view="catalog")
        card = page.locator("#catalog-list button").nth(14)
        family = card.get_attribute("data-family-id")
        card.scroll_into_view_if_needed()
        card.click()
        self.wait_text("#inspector", "Registered package versions")
        for width, height in ((1180, 820), (901, 900)):
            page.set_viewport_size({"width": width, "height": height})
            page.wait_for_timeout(250)
            s = self.state()
            self.assertEqual(s["selectedId"], family)
            box = s["selectedBox"]
            self.assertTrue(self.placed(box), json.dumps(s))

    # ------------------------------------------------------------ D2
    def _d2(self, width, height, method, layout="grid", density="comfortable"):
        page = self.open(width, height, view="catalog", touch=width < 600)
        if layout == "compact":
            page.click("#layout-compact")
        if density == "dense":
            page.select_option("#density", "dense")
        self.row("family-001").click()
        self.wait_text("#inspector", "Registered package versions")
        if width <= 900:
            page.locator("#inspector-back").click()
        ids_before = page.locator("#catalog-list button").evaluate_all("(b) => b.map((x) => x.dataset.familyId)")
        more = page.locator("#catalog-more")
        more.scroll_into_view_if_needed()
        if method == "pointer":
            more.click()
        else:
            more.focus()
            page.keyboard.press("Enter" if method == "enter" else "Space")
        self.wait_text("#catalog-state", "^60 families shown")
        page.wait_for_timeout(150)
        s = self.state()
        ids_after = page.locator("#catalog-list button").evaluate_all("(b) => b.map((x) => x.dataset.familyId)")
        first_new = next(i for i in ids_after if i not in set(ids_before))
        record = {"width": width, "method": method, "layout": layout, "density": density, "firstNew": first_new, "state": s}
        self.assertEqual(s["active"], first_new, json.dumps(record))
        self.assertEqual(s["activeSelected"], "false", json.dumps(record))      # focus is not selection
        self.assertEqual(s["selectedId"], "family-001", json.dumps(record))
        self.assertIn("Tool 001", page.inner_text("#inspector"))
        self.assertTrue(s["focusVisible"] or s["transferCue"], json.dumps(record))
        box = s["activeBox"]
        self.assertTrue(self.placed(box), json.dumps(record))
        expect(page.locator("#announcer")).to_have_text("30 additional tools loaded.")
        self.close()
        return record

    def test_l09_d2_pointer_enter_space_at_all_widths(self):
        for width, height in ((1500, 900), (1180, 820), (901, 900), (900, 900), (899, 900), (390, 844)):
            for method in ("pointer", "enter", "space"):
                with self.subTest(width=width, method=method):
                    self._d2(width, height, method)

    def test_l10_d2_compact_and_dense(self):
        for layout, density in (("compact", "comfortable"), ("grid", "dense"), ("compact", "dense")):
            with self.subTest(layout=layout, density=density):
                self._d2(1180, 820, "pointer", layout, density)

    def test_l11_d2_tab_order_after_transfer_and_enter_selects(self):
        page = self.open(1500, 900, view="catalog")
        page.focus("#catalog-more")
        page.keyboard.press("Enter")
        self.wait_text("#catalog-state", "^60 families shown")
        first = self.state()["active"]
        page.keyboard.press("ArrowDown")
        nxt = self.state()["active"]
        self.assertNotEqual(first, nxt)
        page.keyboard.press("ArrowUp")
        page.keyboard.press("Enter")                       # Enter on the focused new card selects it intentionally
        self.wait_text("#inspector", "Registered package versions")
        self.assertEqual(self.state()["selectedId"], first)

    def test_l12_d2_user_focus_elsewhere_is_not_stolen(self):
        page = self.open(1500, 900, view="catalog")
        self.store.slow_next = 1
        page.click("#catalog-more")
        page.focus("#search")
        self.wait_text("#catalog-state", "^60 families shown", timeout=8000)
        page.wait_for_timeout(200)
        self.assertEqual(self.state()["active"], "search")

    def test_l13_d2_stale_revision_uses_recovery_focus(self):
        page = self.open(1500, 900, view="catalog")
        self.store.mode = "long2"
        page.click("#catalog-more")
        self.wait_text("#registry-status", "The Registry changed")
        s = self.state()
        self.assertIn(s["active"], ("catalog-state", "reload"))
        self.assertFalse(s["activeIsCard"])

    def test_l14_d2_empty_pages_intercepted(self):
        page = self.open(1500, 900, view="catalog")
        revision = page.evaluate("document.getElementById('registry-status').textContent")
        token = re.search(r"[0-9a-f]{12}", revision).group(0)

        def respond(route, cursor):
            # rebuild the real revision from the first page's response is not exposed; read it from the first request instead
            route.fulfill(status=200, content_type="application/json",
                          body=json.dumps({"items": [], "next_cursor": cursor, "catalog_revision": self.revision}))
        first = page.request.get(self.base + "/api/v1/catalog?query=&category=&sort=name&limit=30").json()
        self.revision = first["catalog_revision"]
        self.assertTrue(self.revision.startswith(token))
        page.route(re.compile(r"/api/v1/catalog\?.*cursor="), lambda route: respond(route, "intercepted-cursor-2"))
        page.focus("#catalog-more")
        page.keyboard.press("Enter")
        expect(page.locator("#announcer")).to_have_text("No additional tools on this page.")
        self.assertEqual(self.state()["active"], "catalog-more")
        page.unroute(re.compile(r"/api/v1/catalog\?.*cursor="))
        page.route(re.compile(r"/api/v1/catalog\?.*cursor="), lambda route: respond(route, None))
        page.keyboard.press("Enter")
        expect(page.locator("#announcer")).to_have_text("End of the catalog. No additional tools were returned.")
        self.assertEqual(self.state()["active"], "catalog-state")
        self.assertTrue(page.is_hidden("#catalog-more"))

    # ------------------------------------------------------------ states and containment
    def test_l15_shared_503_empty_and_unknown(self):
        page = self.open(mode="broken")
        self.wait_text("#home-state", "^Categories unavailable\\.$")
        self.assertEqual(page.inner_text("body").count("HTTP 503"), 1)
        self.store.mode = "long"
        page.click("#reload")
        self.wait_text("#home-state", "Choose a category")
        self.close()
        page = self.open(mode="empty")
        self.wait_text("#home-state", "No categories are published")
        page.click("#home-all")
        self.wait_text("#catalog-state", "^No tool families are published")
        self.close()
        page = self.open(view="catalog")
        text = self.row("family-003").inner_text()
        self.assertIn("Inventory: Unknown (not recorded) · UNKNOWN", text)
        self.assertIn("Verification: Reported · REPORTED", text)
        self.assertNotIn("Installed", page.inner_text("#catalog-list"))

    def test_l16_containment_all_views_and_widths(self):
        for width, height in ((1500, 900), (1180, 820), (901, 900), (900, 900), (899, 900), (390, 844)):
            with self.subTest(width=width):
                page = self.open(width, height, mode="many")
                for view, setup in (("home", None), ("categories", "#nav-categories"), ("grid", "#nav-catalog"), ("compact", "#layout-compact")):
                    if setup:
                        page.click(setup)
                        page.wait_for_timeout(100)
                    if view in ("grid", "compact"):
                        page.click("#catalog-more") if page.is_visible("#catalog-more") else None
                        self.wait_text("#catalog-state", "^60 families shown")
                    result = page.evaluate(CLIP_JS)
                    for key in ("paneClipped", "rowClipped", "offscreen", "paneScroll"):
                        self.assertEqual(result[key], [], f"{width} {view} {key}")
                    self.assertLessEqual(result["scrollWidth"], result["clientWidth"])
                    self.assertNotIn("Installed:", page.inner_text("body"))
                self.close()


if __name__ == "__main__":
    unittest.main()
