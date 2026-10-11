"""P13 M1 (UI2-B fix pass) browser acceptance tests: Chromium (Playwright) against the real C.2 server.

Covers R0.1/R0.2 containment, R1.1/R1.2 return and anchor, R1.3 row states, R1.4 recovery focus,
R1.5 single 503 explanation, R2.2 evidence boundary and R2.3 badge, including the 899/900/901 px
breakpoint. Data are genuine synthetic Registry v1 files. Missing Playwright or Chromium -> SKIP.
"""
import re
import tempfile
import threading
import unittest
from pathlib import Path

from toolvault.backend.read_api import make_server
from toolvault.core.inventory_registry import build_registry
from tests.test_toolvault_registry_browser import _SwitchStore, _browser_available
from tests.test_toolvault_registry_catalog_adapter import add_evidence, add_packages, records

try:
    from playwright.sync_api import expect, sync_playwright
except ImportError:  # pragma: no cover - environment dependent
    expect = sync_playwright = None

LONG_NAME = ("Tool {n:03d} production UV unwrapping seam optimisation and texel density balancing helper "
             "for large asset sets")[:120]
UNBROKEN = "UVSeamOptimiserTexelDensityBalancerForLargeProductionAssetLibraries"   # 66 chars, no spaces
LONG_TEXT = ("Synthetic long summary used to check wrapping and clipping. " * 12)[:512]
LONG_CATEGORY = "category-with-a-very-long-identifier-for-overflow-check-{n:02d}"
LONG_ID = "pkg-" + "x" * 60                                                    # 64 chars, ID maximum
UNBROKEN_TEXT = ("NoSpaceTokenForInspectorWrapping" * 10)[:300]


def long_records(families=60):
    """Synthetic long catalog (UI2-A data plus R0.2 long Inspector fields on family-003).

    Statuses avoid VERIFIED (needs a runtime claim); Registry semantics are unchanged."""
    data = records(families)
    inventory = ["DISCOVERED", "METADATA_RECORDED", "BLOCKED", "UNKNOWN"]
    verification = ["REPORTED", "STATIC_CHECKED", "UNKNOWN"]
    for index, family in enumerate(data["tool_families"]):
        family["inventory_status"] = inventory[index % 4]
        family["verification_status"] = verification[index % 3]
        if index % 7 == 0:
            family["display_name"] = LONG_NAME.format(n=index)
        if index % 7 == 3:
            family["display_name"] = f"Tool {index:03d} {UNBROKEN}"
        if index % 5 == 0:
            family["description"] = LONG_TEXT
        if index == 14:
            family["category_ids"] = [LONG_CATEGORY.format(n=k) for k in range(6)]
    add_evidence(data, 21)
    for row in data["evidence"]:
        row["claim"] = LONG_TEXT
        row["limitations"] = ["No runtime", LONG_TEXT[:300]]
    add_packages(data, 2, "family-000")
    if families > 3:   # R0.2: long unbroken tokens in Inspector fields, not only in names
        family = data["tool_families"][3]
        family["description"] = UNBROKEN_TEXT
        family["category_ids"] = [LONG_CATEGORY.format(n=k) for k in range(3)]
        data["tool_packages"].append({"package_id": LONG_ID, "family_id": "family-003", "version_label": UNBROKEN[:66],
                                      "source_kind": "UNKNOWN", "license_status": "unknown", "provenance_id": "prov"})
        data["evidence"].append({"evidence_id": "ev-long-003", "subject_type": "family", "subject_id": "family-003",
                                 "grade": "reported_test", "claim": UNBROKEN_TEXT, "local_ref_id": "private-evidence",
                                 "limitations": [UNBROKEN_TEXT[:200]], "recorded_at": "2026-03-01", "provenance_id": "prov"})
        data["claims"].append({"claim_id": "claim-long-003", "subject_type": "family", "subject_id": "family-003",
                               "field": "note_" + "y" * 58, "value": UNBROKEN_TEXT, "claim_class": "REPORTED",
                               "evidence_id": "ev-long-003", "provenance_id": "prov"})
    return data


# Containment probe: descendants beyond their pane, row or the viewport (1 px rounding allowance).
CLIP_JS = """() => {
  const vw = document.documentElement.clientWidth, out = { paneClipped: [], rowClipped: [], offscreen: [], paneScroll: [] };
  const name = (el) => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (el.className ? '.' + el.className : '');
  for (const pane of document.querySelectorAll('.pane')) {
    const pr = pane.getBoundingClientRect(), right = pr.left + pane.clientLeft + pane.clientWidth;
    if (pane.scrollWidth > pane.clientWidth + 1) out.paneScroll.push(name(pane));
    for (const el of pane.querySelectorAll('*')) {
      const r = el.getBoundingClientRect();
      if (r.width && r.height && r.right > right + 1) out.paneClipped.push(name(el) + ' ' + (el.textContent || '').slice(0, 40));
    }
  }
  for (const row of document.querySelectorAll('#catalog-list button')) {
    const rr = row.getBoundingClientRect();
    for (const el of row.querySelectorAll('*')) {
      const r = el.getBoundingClientRect();
      if (r.right > rr.right + 1 || r.left < rr.left - 1) out.rowClipped.push(row.dataset.familyId + ' ' + name(el));
    }
  }
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (r.width && r.height && !el.closest('.visually-hidden') && (r.right > vw + 1 || r.left < -1)) out.offscreen.push(name(el));
  }
  out.scrollWidth = document.documentElement.scrollWidth; out.clientWidth = vw;
  return out;
}"""


@unittest.skipUnless(_browser_available(), "Playwright with Chromium is not available")
class RegistryBrowserM1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="toolvault-p13-m1-")
        root = Path(cls.temp.name)
        datasets = {"long": long_records(60), "long2": long_records(61), "empty": records(0), "few": records(4)}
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
            self.page.context.close()
            self.assertEqual(self.page_errors, [], "uncaught page errors")
            for url in self.requests:
                path = url.replace(self.base, "")
                self.assertRegex(path, r"^/($|tokens\.css|registry\.css|registry-app\.js|browser/adapters/registry/"
                                       r"(index|view-models|request-controller)\.js|api/v1/(catalog|categories|"
                                       r"tools/[A-Za-z0-9_-]+(/evidence)?)(\?|$))")

    # ------------------------------------------------------------ helpers
    def open(self, width=1500, height=900, mode="long", touch=False):
        context = self.browser.new_context(viewport={"width": width, "height": height}, has_touch=touch, is_mobile=touch)
        self.page = context.new_page()
        self.page_errors, self.requests = [], []
        self.page.on("pageerror", lambda error: self.page_errors.append(str(error)))
        self.page.on("request", lambda r: self.requests.append(r.url))
        self.store.mode = mode
        self.page.goto(self.base + "/#catalog")   # V1-I1.1: Home is the default view
        expect(self.page.locator("#catalog-state")).not_to_have_text("Loading catalog…", timeout=5000)
        return self.page

    def wait_text(self, selector, pattern, timeout=5000):
        expect(self.page.locator(selector)).to_have_text(re.compile(pattern), timeout=timeout)

    def row(self, family_id):
        return self.page.locator(f'#catalog-list button[data-family-id="{family_id}"]')

    def active(self):
        return self.page.evaluate("""() => { const a = document.activeElement;
            return a === document.body ? 'body' : (a.id || a.dataset.familyId || ('evidence-' + a.dataset.index)); }""")

    def load_all(self):
        self.page.click("#catalog-more")
        self.wait_text("#catalog-state", "^60 families shown\\.$")
        self.assertEqual(self.page.locator("#catalog-list button").count(), 60)

    def assert_contained(self, label):
        result = self.page.evaluate(CLIP_JS)
        self.assertEqual(result["paneClipped"], [], label)
        self.assertEqual(result["rowClipped"], [], label)
        self.assertEqual(result["offscreen"], [], label)
        self.assertEqual(result["paneScroll"], [], label)
        self.assertLessEqual(result["scrollWidth"], result["clientWidth"], label)

    # ------------------------------------------------------------ R0.1 / R0.2
    def test_m01_long_text_contained_at_all_viewports(self):
        for width, height in ((1500, 900), (1180, 820), (901, 900), (900, 900), (899, 900), (390, 844)):
            self.open(width, height)
            self.load_all()
            self.assert_contained(f"catalog {width}")
            row = self.row("family-003")
            self.assertIn("Verification: Reported · REPORTED", row.inner_text())
            chip = row.locator(".status-chip").nth(1).bounding_box()
            box = row.bounding_box()
            self.assertLessEqual(chip["x"] + chip["width"], box["x"] + box["width"] + 1, width)
            row.click()
            self.wait_text("#inspector", "Registered package versions \\(1\\)")
            self.page.locator("#evidence-list li").first.wait_for()
            self.assert_contained(f"inspector {width}")
            text = self.page.inner_text("#inspector")
            for needed in ("pkg-" + "x" * 60, "NoSpaceTokenForInspectorWrapping", "Unavailable in Registry mode"):
                self.assertIn(needed, text)
            self.page.context.close()
            self.page = None

    # ------------------------------------------------------------ R1.1 / R1.2
    def _return_flow(self, width, height):
        page = self.open(width, height, touch=width < 600)
        page.click("#catalog-more")
        self.wait_text("#catalog-state", "^60 families shown")
        target = self.row("family-020")
        target.scroll_into_view_if_needed()
        # V1-I1.1 cards are taller; place the origin fully visible (a partly visible origin is revealed fully by design)
        target.evaluate("(el) => { const r = el.getBoundingClientRect(); const top = Math.max(24, Math.min(120, innerHeight - r.height - 24));"
                        " window.scrollBy(0, r.top - top); }")
        page.wait_for_timeout(150)
        before = target.bounding_box()["y"]
        (target.tap() if width < 600 else target.click())
        self.wait_text("#inspector", "Registered package versions")
        title = page.locator("#inspector-title").bounding_box()
        back = page.locator("#inspector-back")
        self.assertTrue(back.is_visible())
        self.assertTrue(0 <= title["y"] < 200, title)
        self.assertEqual(self.active(), "inspector-title")
        self.assertEqual(back.inner_text(), "Back to selected family")
        page.mouse.wheel(0, 2400)                       # read deep into the Inspector
        page.wait_for_timeout(200)
        self.assertTrue(back.is_visible())
        self.assertGreaterEqual(back.bounding_box()["y"], 0)
        requests = len(self.requests)
        (back.tap() if width < 600 else back.click())
        page.wait_for_timeout(150)
        self.assertEqual(len(self.requests), requests, "Back must not request anything")
        self.assertEqual(self.active(), "family-020")
        self.assertEqual(target.get_attribute("aria-selected"), "true")
        self.assertEqual(page.locator('#catalog-list button[aria-selected="true"]').count(), 1)
        self.assertLessEqual(abs(target.bounding_box()["y"] - before), 4)
        self.wait_text("#catalog-state", "^60 families shown")

    def test_m02_one_action_return_with_anchor_390(self):
        self._return_flow(390, 844)

    def test_m03_one_action_return_with_anchor_900(self):
        self._return_flow(900, 900)

    def test_m04_breakpoint_899_900_901_layout_matches_back_control(self):
        for width, stacked in ((899, True), (900, True), (901, False)):
            page = self.open(width, 900)
            self.row("family-001").click()               # V1-I1.1: the Inspector exists once a family is selected
            self.wait_text("#inspector", "Registered package versions")
            self.assertEqual(self.active(), "inspector-title" if stacked else "family-001", width)
            catalog = page.locator(".catalog-pane").bounding_box()
            inspector = page.locator(".inspector-pane").bounding_box()
            self.assertEqual(inspector["y"] > catalog["y"] + 10, stacked, width)
            self.assertEqual(page.is_visible("#inspector-back"), stacked, width)
            page.context.close()
            self.page = None

    def test_m05_return_when_row_is_gone_or_context_changed(self):
        page = self.open(390, 844)
        self.row("family-020").click()
        self.wait_text("#inspector", "Registered package versions")
        page.fill("#search", "Tool 001")                # filter removes the origin row
        self.wait_text("#catalog-state", "^1 family shown")
        self.assertEqual(page.inner_text("#inspector-back"), "Back to Catalog")
        page.click("#inspector-back")
        self.assertEqual(self.active(), "catalog-state")
        expect(page.locator("#announcer")).to_have_text("The previous family is not in the current list.")
        page.fill("#search", "")                         # row returns, old pixels are not reused
        self.wait_text("#catalog-state", "^30 families shown")
        page.click("#inspector-back")
        self.assertEqual(self.active(), "family-020")
        top = self.row("family-020").bounding_box()["y"]
        self.assertTrue(10 <= top <= 30, top)

    def test_m06_resize_reanchors_and_no_selection_gives_catalog(self):
        page = self.open(900, 900)
        self.assertTrue(page.is_hidden(".inspector-pane"))   # V1-I1.1: no Inspector (and no Back) without a selection
        self.row("family-010").click()
        self.wait_text("#inspector", "Registered package versions")
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(150)
        page.click("#inspector-back")
        self.assertEqual(self.active(), "family-010")
        box = self.row("family-010").bounding_box()
        self.assertTrue(0 <= box["y"] and box["y"] + box["height"] <= 844, box)

    # ------------------------------------------------------------ R1.3
    def test_m07_hover_selected_focus_are_distinct(self):
        page = self.open(1500, 900)
        style = "(el) => { const s = getComputedStyle(el); return [s.backgroundColor, s.boxShadow, s.outlineStyle]; }"
        self.row("family-001").click()
        page.mouse.move(0, 0)
        selected = self.row("family-001").evaluate(style)
        self.row("family-002").hover()
        hover = self.row("family-002").evaluate(style)
        selected_while_other_hovered = self.row("family-001").evaluate(style)
        self.assertNotEqual(hover[0], selected[0])
        self.assertNotIn("inset", hover[1])             # Graphite cards keep a drop shadow; the marker is the inset
        self.assertIn("inset", selected[1])
        self.assertEqual(selected_while_other_hovered, selected)
        self.row("family-001").hover()
        self.assertIn("inset", self.row("family-001").evaluate(style)[1])
        self.assertEqual(page.locator('#catalog-list button[aria-selected="true"]').count(), 1)
        self.row("family-001").focus()
        page.keyboard.press("ArrowDown")                 # focus without selection
        self.assertEqual(self.active(), "family-002")
        self.assertEqual(self.row("family-002").get_attribute("aria-selected"), "false")
        self.assertEqual(self.row("family-002").evaluate(style)[2], "solid")
        page.keyboard.press("ArrowUp")
        focused_selected = self.row("family-001").evaluate(style)
        self.assertEqual(focused_selected[2], "solid")
        self.assertIn("inset", focused_selected[1])

    # ------------------------------------------------------------ R1.4 / R1.5
    def test_m08_shared_503_single_message_and_focus_after_retry(self):
        for keyboard in (False, True):
            page = self.open(1500, 900, mode="broken")
            self.wait_text("#category-state", "^Categories unavailable\\.$")
            body = page.inner_text("body")
            self.assertEqual(body.count("HTTP 503"), 1)
            self.assertEqual(page.locator("button:visible", has_text=re.compile("Retry")).count(), 1)
            self.store.mode = "long"
            if keyboard:
                page.focus("#search")
                page.keyboard.press("Shift+Tab")
                while self.active() != "reload":
                    page.keyboard.press("Shift+Tab")
                page.keyboard.press("Enter")
            else:
                page.click("#reload")
            self.wait_text("#catalog-state", "^30 families shown")
            self.wait_text("#registry-status", "^Registry revision")
            expect(page.locator("#catalog-state")).to_be_focused()
            self.assertEqual(page.evaluate("document.activeElement.matches(':focus-visible')"), keyboard)
            page.keyboard.press("Tab")
            self.assertEqual(self.active(), "family-000")
            self.assertFalse(any("fixture" in url for url in self.requests))
            page.context.close()
            self.page = None

    def test_m09_failed_retry_keeps_action_and_user_focus_is_preserved(self):
        page = self.open(1500, 900, mode="broken")
        self.wait_text("#category-state", "^Categories unavailable\\.$")
        page.click("#reload")                            # still broken
        page.wait_for_timeout(400)
        expect(page.locator("#reload")).to_be_focused()
        self.assertEqual(page.inner_text("#reload"), "Retry Registry")
        self.store.mode, self.store.delay = "long", 0.8
        page.click("#reload")
        before = len([u for u in self.requests if "/api/v1/catalog" in u])
        page.click("#reload", force=True)                # duplicate activation while busy is ignored
        self.assertEqual(page.get_attribute("#reload", "aria-disabled"), "true")
        page.focus("#search")                            # user moves on during the request
        self.wait_text("#catalog-state", "^30 families shown", timeout=8000)
        page.wait_for_timeout(200)
        self.assertEqual(self.active(), "search")
        self.assertEqual(len([u for u in self.requests if "/api/v1/catalog" in u]), before)
        self.store.delay = 0.0

    def test_m10_409_reload_focus_by_origin(self):
        page = self.open(1500, 900)
        self.row("family-001").click()
        self.wait_text("#inspector", "Registered package versions")
        self.store.mode = "long2"
        page.click("#catalog-more")                      # Catalog origin
        self.wait_text("#registry-status", "The Registry changed")
        self.assertNotEqual(self.active(), "body")
        page.click("#reload")
        self.wait_text("#catalog-state", "^30 families shown")
        self.wait_text("#inspector", "Registered package versions")
        expect(self.row("family-001")).to_be_focused()
        # Inspector origin: evidence continuation against a changed revision
        self.row("family-000").click()
        self.wait_text("#evidence-more", "20 of 21")
        self.store.mode = "long"
        page.click("#evidence-more")
        self.wait_text("#inspector", "discarded")
        self.assertIn(self.active(), ("inspector-message", "inspector-title"))
        page.click("#reload")
        self.wait_text("#inspector", "Registered package versions")
        expect(page.locator("#inspector-title")).to_be_focused()

    def test_m11_detail_404_after_reload_focuses_detail_error(self):
        page = self.open(1500, 900)
        self.row("family-000").click()
        self.wait_text("#evidence-more", "20 of 21")
        page.route(re.compile(r"/api/v1/tools/family-000(\?|$)"), lambda route: route.fulfill(
            status=404, content_type="application/json",
            body='{"error": {"code": "not_found", "message": "not_found", "request_id": "intercepted"}}'))
        self.store.mode = "long2"
        page.click("#evidence-more")                      # Inspector origin, 409 on the continuation
        self.wait_text("#inspector", "discarded")
        page.click("#reload")
        self.wait_text("#inspector", "not found in the current Registry revision \\(HTTP 404 · not_found\\)")
        expect(page.locator("#inspector-message")).to_be_focused()
        self.assertTrue(page.is_visible("#inspector-retry"))
        self.assertIn("Tool 000", page.inner_text("#inspector-message"))    # identity, no replacement family

    def test_m12_empty_registry_recovery_focuses_empty_state(self):
        page = self.open(1500, 900, mode="broken")
        self.wait_text("#category-state", "^Categories unavailable\\.$")
        self.store.mode = "empty"
        page.click("#reload")
        self.wait_text("#catalog-state", "^No tool families are published")
        expect(page.locator("#catalog-state")).to_be_focused()

    # ------------------------------------------------------------ R2.2 / R2.3
    def test_m13_new_evidence_boundary_mouse_and_keyboard(self):
        for keyboard in (False, True):
            page = self.open(1500, 900)
            self.row("family-000").click()
            self.wait_text("#evidence-more", "^Load more evidence \\(20 of 21 shown\\)$")
            if keyboard:
                page.focus("#evidence-more")
                page.keyboard.press("Enter")
            else:
                page.click("#evidence-more")
            self.wait_text("#inspector", "21 of 21 family evidence records shown")
            record = page.locator('#evidence-list li[data-index="20"]')
            expect(record).to_be_focused()
            self.assertEqual(page.locator(".new-evidence-label").count(), 1)
            self.assertEqual(record.locator(".new-evidence-label").inner_text(), "New evidence")
            box = record.bounding_box()
            self.assertTrue(0 <= box["y"] < 900)
            expect(page.locator("#announcer")).to_have_text("1 new evidence record loaded; 21 of 21 shown.")
            self.assertEqual(page.evaluate("document.activeElement.matches(':focus-visible')"), keyboard)
            self.row("family-001").click()               # family change removes the boundary
            self.wait_text("#inspector", "Registered package versions \\(0\\)")
            self.assertEqual(page.locator(".new-evidence-label").count(), 0)
            page.context.close()
            self.page = None

    def test_m14_badge_wraps_without_overlap(self):
        for width, height in ((1500, 900), (1180, 820), (900, 900), (390, 844)):
            page = self.open(width, height)
            badge = page.locator(".readonly-badge").bounding_box()
            title = page.locator(".site-header > div").bounding_box()
            self.assertLessEqual(badge["x"] + badge["width"], width)
            overlap = not (badge["x"] >= title["x"] + title["width"] or badge["y"] >= title["y"] + title["height"]
                           or title["x"] >= badge["x"] + badge["width"] or title["y"] >= badge["y"] + badge["height"])
            self.assertFalse(overlap, width)
            radius = page.locator(".readonly-badge").evaluate("(el) => parseFloat(getComputedStyle(el).borderTopLeftRadius)")
            if width <= 900:
                self.assertLess(radius, 20)
            if width == 390:
                self.assertGreater(badge["y"], title["y"] + title["height"] - 1)   # own row under the title
            self.assertEqual(page.inner_text(".readonly-badge"), "Read-only · no Maya connection · nothing is installed or run")
            page.context.close()
            self.page = None


if __name__ == "__main__":
    unittest.main()
