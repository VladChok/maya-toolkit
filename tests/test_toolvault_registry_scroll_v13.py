"""V1-I1.3 independent Catalog / Inspector scroll tests: Chromium (Playwright) against the real C.2 server.

At >900 px with enough height the catalog view has two scroll owners (Catalog pane, Inspector pane) and the
document does not scroll. Narrow and low windows keep M1 document scrolling. Synthetic Registry v1 only.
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

try:
    from playwright.sync_api import expect, sync_playwright
except ImportError:  # pragma: no cover - environment dependent
    expect = sync_playwright = None

REVEAL = 8
WIDE = ((1500, 900), (1180, 820), (901, 900))

GEO_JS = """(id) => {
  const pane = (sel, sticky) => { const p = document.querySelector(sel); if (!p || p.hidden) return null; const r = p.getBoundingClientRect();
    const s = p.querySelector(sticky); const top = Math.max(r.top + p.clientTop, s ? s.getBoundingClientRect().bottom : 0);
    return { top: Math.round(top), bottom: Math.round(r.top + p.clientTop + p.clientHeight), scrollTop: Math.round(p.scrollTop),
             scrollHeight: p.scrollHeight, clientHeight: p.clientHeight, overflowY: getComputedStyle(p).overflowY }; };
  const card = id ? document.querySelector(`#catalog-list button[data-family-id="${id}"]`) : null;
  const cr = card ? card.getBoundingClientRect() : null, h = document.getElementById('inspector-title').getBoundingClientRect();
  const a = document.activeElement, ar = a && a !== document.body ? a.getBoundingClientRect() : null;
  const sel = document.querySelector('#catalog-list button[aria-selected="true"]');
  return { viewport: [innerWidth, innerHeight], windowScrollY: Math.round(scrollY), docScrollable: document.documentElement.scrollHeight > innerHeight,
    catalog: pane('.catalog-pane', '.pane-heading'), inspector: pane('.inspector-pane', '.inspector-heading'),
    card: cr ? { top: Math.round(cr.top), bottom: Math.round(cr.bottom), height: Math.round(cr.height) } : null,
    heading: { top: Math.round(h.top), bottom: Math.round(h.bottom) }, identity: document.getElementById('inspector-identity').textContent,
    active: a === document.body ? 'body' : (a.id || a.dataset.familyId || ('evidence-' + a.dataset.index)),
    activeBox: ar ? { top: Math.round(ar.top), bottom: Math.round(ar.bottom), height: Math.round(ar.height) } : null,
    activeSelected: a && a.getAttribute ? a.getAttribute('aria-selected') : null, selectedId: sel ? sel.dataset.familyId : null,
    focusVisible: a && a.matches ? a.matches(':focus-visible') : false, transferCue: !!(a && a.classList && a.classList.contains('focus-transfer')) };
}"""


@unittest.skipUnless(_browser_available(), "Playwright with Chromium is not available")
class RegistryScrollV13Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="toolvault-v1-i13-")
        root = Path(cls.temp.name)
        paths = {"broken": root / "missing.sqlite"}
        for name, data in {"long": long_records(60), "long2": long_records(61)}.items():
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
        self.page = None

    def open(self, width, height, mode="long"):
        context = self.browser.new_context(viewport={"width": width, "height": height})
        self.page = context.new_page()
        self.page_errors = []
        self.page.on("pageerror", lambda error: self.page_errors.append(str(error)))
        self.store.mode = mode
        self.page.goto(self.base + "/#catalog")
        expect(self.page.locator("#catalog-state")).not_to_have_text("Loading catalog…", timeout=5000)
        return self.page

    def wait_text(self, selector, pattern, timeout=5000):
        expect(self.page.locator(selector)).to_have_text(re.compile(pattern), timeout=timeout)

    def geo(self, family_id=None):
        return self.page.evaluate(GEO_JS, family_id)

    def in_pane(self, box, pane):
        if box["height"] > pane["bottom"] - pane["top"] - 2 * REVEAL:
            return abs(box["top"] - (pane["top"] + REVEAL)) <= 1
        return box["top"] >= pane["top"] + REVEAL - 1 and box["bottom"] <= pane["bottom"] - REVEAL + 1

    def select_deep(self, layout="grid", density="comfortable", index=29):
        page = self.page
        if layout == "compact":
            page.click("#layout-compact")
        if density == "dense":
            page.select_option("#density", "dense")
        card = page.locator("#catalog-list button").nth(index)
        family = card.get_attribute("data-family-id")
        card.scroll_into_view_if_needed()
        before = self.geo(family)
        card.click()
        self.wait_text("#inspector", "Registered package versions")
        return family, before, self.geo(family)

    # ------------------------------------------------------------ D1H
    def test_s01_deep_selection_shows_card_and_inspector_heading(self):
        for width, height in WIDE:
            for layout in ("grid", "compact"):
                for density in ("comfortable", "dense"):
                    with self.subTest(width=width, layout=layout, density=density):
                        self.open(width, height)
                        family, before, after = self.select_deep(layout, density)
                        record = json.dumps({"family": family, "before": before, "after": after})
                        self.assertGreater(after["catalog"]["scrollHeight"], after["catalog"]["clientHeight"], record)
                        self.assertEqual(after["windowScrollY"], 0, record)
                        self.assertTrue(self.in_pane(after["card"], after["catalog"]), record)
                        self.assertGreaterEqual(after["heading"]["top"], after["inspector"]["top"] - 200, record)
                        self.assertTrue(0 <= after["heading"]["top"] and after["heading"]["bottom"] <= height, record)
                        self.assertIn(family, after["identity"], record)
                        self.assertEqual(after["inspector"]["scrollTop"], 0, record)
                        self.assertEqual(after["active"], family, record)
                        self.assertEqual(after["selectedId"], family, record)
                        self.close()

    def test_s02_panes_scroll_independently_and_contain_overscroll(self):
        page = self.open(1180, 820)
        family, _, start = self.select_deep()
        cat = page.locator(".catalog-pane").bounding_box()
        ins = page.locator(".inspector-pane").bounding_box()
        page.mouse.move(ins["x"] + ins["width"] / 2, ins["y"] + ins["height"] / 2)
        page.mouse.wheel(0, 700)
        page.wait_for_timeout(250)
        a = self.geo(family)
        self.assertGreater(a["inspector"]["scrollTop"], 0)
        self.assertEqual(a["catalog"]["scrollTop"], start["catalog"]["scrollTop"])
        self.assertEqual(a["windowScrollY"], 0)
        page.mouse.move(cat["x"] + cat["width"] / 2, cat["y"] + cat["height"] / 2)
        page.mouse.wheel(0, -900)
        page.wait_for_timeout(250)
        b = self.geo(family)
        self.assertLess(b["catalog"]["scrollTop"], a["catalog"]["scrollTop"])
        self.assertEqual(b["inspector"]["scrollTop"], a["inspector"]["scrollTop"])
        page.mouse.move(ins["x"] + ins["width"] / 2, ins["y"] + ins["height"] / 2)
        page.mouse.wheel(0, 50000)                       # past the Inspector end: no scroll chaining
        page.wait_for_timeout(300)
        page.mouse.wheel(0, 600)
        page.wait_for_timeout(300)
        c = self.geo(family)
        self.assertEqual(c["windowScrollY"], 0)
        self.assertEqual(c["catalog"]["scrollTop"], b["catalog"]["scrollTop"])
        self.assertGreaterEqual(c["inspector"]["scrollTop"] + c["inspector"]["clientHeight"], c["inspector"]["scrollHeight"] - 2)

    # ------------------------------------------------------------ D2 in split mode
    def test_s03_load_next_focuses_first_new_card_in_catalog_pane(self):
        for width, height in WIDE:
            for layout, density in (("grid", "comfortable"), ("compact", "dense")):
                for method in ("pointer", "enter"):
                    with self.subTest(width=width, layout=layout, density=density, method=method):
                        page = self.open(width, height)
                        family, _, _ = self.select_deep(layout, density, index=1)
                        ins_before = self.geo(family)["inspector"]["scrollTop"]
                        ids = page.locator("#catalog-list button").evaluate_all("(b) => b.map((x) => x.dataset.familyId)")
                        more = page.locator("#catalog-more")
                        more.scroll_into_view_if_needed()
                        if method == "pointer":
                            more.click()
                        else:
                            more.focus()
                            page.keyboard.press("Enter")
                        self.wait_text("#catalog-state", "^60 families shown")
                        page.wait_for_timeout(150)
                        new = [i for i in page.locator("#catalog-list button").evaluate_all("(b) => b.map((x) => x.dataset.familyId)") if i not in set(ids)]
                        g = self.geo(new[0])
                        record = json.dumps(g)
                        self.assertEqual(g["active"], new[0], record)
                        self.assertEqual(g["activeSelected"], "false", record)
                        self.assertEqual(g["selectedId"], family, record)
                        self.assertTrue(g["focusVisible"] or g["transferCue"], record)
                        self.assertTrue(self.in_pane(g["activeBox"], g["catalog"]), record)
                        self.assertEqual(g["inspector"]["scrollTop"], ins_before, record)
                        self.assertEqual(g["windowScrollY"], 0, record)
                        self.close()

    # ------------------------------------------------------------ evidence continuation in the Inspector pane
    def test_s04_new_evidence_revealed_inside_inspector_pane(self):
        for method in ("pointer", "enter"):
            page = self.open(1500, 900)
            page.locator('#catalog-list button[data-family-id="family-000"]').click()
            self.wait_text("#evidence-more", "20 of 21")
            cat_before = self.geo()["catalog"]["scrollTop"]
            more = page.locator("#evidence-more")
            more.scroll_into_view_if_needed()
            if method == "pointer":
                more.click()
            else:
                more.focus()
                page.keyboard.press("Enter")
            self.wait_text("#inspector", "21 of 21 family evidence records shown")
            page.wait_for_timeout(150)
            g = self.geo()
            self.assertEqual(g["active"], "evidence-20", json.dumps(g))
            self.assertTrue(self.in_pane(g["activeBox"], g["inspector"]) or g["activeBox"]["top"] >= g["inspector"]["top"], json.dumps(g))
            self.assertEqual(g["catalog"]["scrollTop"], cat_before)
            self.assertEqual(g["windowScrollY"], 0)
            self.assertEqual(page.locator(".new-evidence-label").count(), 1)
            self.close()

    # ------------------------------------------------------------ keyboard, no trap
    def test_s05_keyboard_moves_through_both_panes_without_trap(self):
        page = self.open(1180, 820)
        family, _, _ = self.select_deep(index=3)
        page.keyboard.press("ArrowDown")
        g = self.geo()
        self.assertTrue(self.in_pane(g["activeBox"], g["catalog"]) or g["activeBox"]["top"] >= g["catalog"]["top"], json.dumps(g))
        seen = []
        for _ in range(60):
            page.keyboard.press("Tab")
            seen.append(self.geo()["active"])
            if seen[-1] in ("inspector-retry", "evidence-more") or seen[-1].startswith("nav-") or seen[-1] == "body":
                break
        self.assertTrue(any(x in ("nav-home", "body", "evidence-more", "inspector-retry") for x in seen) or len(set(seen)) > 3, seen)
        page.keyboard.press("Shift+Tab")
        self.assertNotEqual(self.geo()["active"], "body")
        self.assertEqual(self.geo()["windowScrollY"], 0)

    # ------------------------------------------------------------ transitions 899/900/901 and low height
    def test_s06_split_document_transitions_keep_context(self):
        page = self.open(901, 900)
        family, _, _ = self.select_deep(index=20)
        ins = page.locator(".inspector-pane").bounding_box()
        page.mouse.move(ins["x"] + ins["width"] / 2, ins["y"] + 300)
        page.mouse.wheel(0, 500)                          # reading the Inspector
        page.wait_for_timeout(250)
        page.locator("#inspector-title").focus()
        page.set_viewport_size({"width": 900, "height": 900})
        page.wait_for_timeout(300)
        doc = self.geo(family)
        self.assertLessEqual(doc["catalog"]["scrollHeight"], doc["catalog"]["clientHeight"] + 1)   # pane no longer scrolls
        self.assertTrue(doc["docScrollable"])
        self.assertNotEqual(doc["active"], "body")
        self.assertTrue(page.is_visible("#inspector-back"))
        page.set_viewport_size({"width": 899, "height": 900})
        page.wait_for_timeout(200)
        page.set_viewport_size({"width": 1180, "height": 820})
        page.wait_for_timeout(300)
        split = self.geo(family)
        self.assertGreater(split["catalog"]["scrollHeight"], split["catalog"]["clientHeight"])
        self.assertEqual(split["windowScrollY"], 0)
        self.assertEqual(split["selectedId"], family)
        self.assertTrue(0 <= split["heading"]["top"] < 820)
        self.assertNotEqual(split["active"], "body")

    def test_s07_low_height_keeps_document_scrolling(self):
        page = self.open(1180, 600)
        family, _, after = self.select_deep()
        self.assertLessEqual(after["catalog"]["scrollHeight"], after["catalog"]["clientHeight"] + 1)   # document scrolling
        self.assertTrue(after["docScrollable"])
        self.assertTrue(after["card"]["top"] >= REVEAL - 1 and after["card"]["bottom"] <= 600 - REVEAL + 1, json.dumps(after))

    # ------------------------------------------------------------ recovery in split mode
    def test_s08_409_and_503_recovery_in_split_mode(self):
        page = self.open(1500, 900)
        family, _, _ = self.select_deep(index=1)
        self.store.mode = "long2"
        page.locator("#catalog-more").scroll_into_view_if_needed()
        page.click("#catalog-more")
        self.wait_text("#registry-status", "The Registry changed")
        self.assertIn(self.geo()["active"], ("catalog-state", "reload"))
        page.click("#reload")
        self.wait_text("#catalog-state", "^30 families shown")
        self.wait_text("#inspector", "Registered package versions")
        page.wait_for_timeout(200)
        g = self.geo(family)
        self.assertEqual(g["active"], family, json.dumps(g))
        self.assertTrue(self.in_pane(g["activeBox"], g["catalog"]) or g["activeBox"]["top"] >= g["catalog"]["top"], json.dumps(g))
        self.assertEqual(g["windowScrollY"], 0)
        self.close()
        page = self.open(1500, 900, mode="broken")
        self.wait_text("#category-state", "^Categories unavailable\\.$")
        self.assertEqual(page.inner_text("body").count("HTTP 503"), 1)
        self.store.mode = "long"
        page.click("#reload")
        self.wait_text("#catalog-state", "^30 families shown")
        expect(page.locator("#catalog-state")).to_be_focused()

    # ------------------------------------------------------------ containment and reachability
    def test_s09_no_clipping_and_inspector_end_reachable(self):
        for width, height in WIDE:
            with self.subTest(width=width):
                page = self.open(width, height)
                family, _, _ = self.select_deep(index=3)
                result = page.evaluate(CLIP_JS)
                for key in ("paneClipped", "rowClipped", "offscreen", "paneScroll"):
                    self.assertEqual(result[key], [], f"{width} {key}")
                page.evaluate("document.querySelector('.inspector-pane').scrollTop = 1e6")
                page.wait_for_timeout(100)
                last = page.locator("#inspector > *").last.bounding_box()
                pane = self.geo()["inspector"]
                self.assertLessEqual(last["y"] + last["height"], pane["bottom"] + 1)
                heading = page.locator(".inspector-heading").bounding_box()
                self.assertGreaterEqual(heading["y"], pane["top"] - heading["height"] - 1)   # sticky heading stays in the pane
                self.close()


if __name__ == "__main__":
    unittest.main()
