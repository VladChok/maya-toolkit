"""V1-I1.2 Graphite Inspector tests: Chromium (Playwright) against the real C.2 server, synthetic Registry v1 only.

Covers the section order, Registry-record vs confirmed-property wording, exact UNKNOWN / empty states, bounded
"Show all" lists for registered versions and claims, long-content containment at 1500/1180/901/900/899/390 px in
both densities and layouts, sticky identity, 409 / 503 / 413 states, evidence continuation and keyboard order.
"""
import json
import tempfile
import threading
import unittest
from pathlib import Path

from toolvault.backend.read_api import make_server
from toolvault.core.inventory_registry import build_registry
from tests.test_toolvault_registry_browser import _SwitchStore, _browser_available
from tests.test_toolvault_registry_browser_m1 import CLIP_JS, LONG_TEXT, UNBROKEN_TEXT, long_records
from tests.test_toolvault_registry_catalog_adapter import add_packages, records
from tests.test_toolvault_registry_scroll_v131 import FOCUS_JS

try:
    from playwright.sync_api import expect, sync_playwright
except ImportError:  # pragma: no cover - environment dependent
    expect = sync_playwright = None

SECTIONS = ["Inventory", "Verification", "Registered package versions", "Claims", "Provenance",
            "Family-scoped evidence", "Not provided by the Registry"]
VIEWPORTS = ((1500, 900), (1180, 820), (901, 900), (900, 900), (899, 900), (390, 844))
FULL = "family-001"     # 30 registered versions, 30 claims, 24 family evidence records, VERIFIED
SIX = "family-002"      # 6 registered versions: just over the preview bound
FIVE = "family-004"     # 5 claims: at the preview bound, no toggle
EMPTY = "family-011"    # UNKNOWN / UNKNOWN, nothing registered


def inspector_records(families=40):
    """Synthetic Registry v1 for the Inspector: long_records plus a bounded-maximum family (30 / 30)."""
    data = long_records(families)
    data["provenance"] += [
        {"provenance_id": "prov-manifest", "origin_kind": "manifest", "local_ref_id": "private-manifest",
         "observed_at": "2026-04-02", "trust_level": "FACT"},
        {"provenance_id": "prov-fs", "origin_kind": "filesystem_metadata", "local_ref_id": "private-fs",
         "observed_at": "2026-03-15", "trust_level": "REPORTED"},
    ]
    provs = ["prov", "prov-manifest", "prov-fs"]
    full = data["tool_families"][1]
    full.update(inventory_status="METADATA_RECORDED", verification_status="VERIFIED", provenance_id="prov-manifest")
    sources, licenses = ["PURCHASED", "OWN", "EXTERNAL", "UNKNOWN"], ["cleared", "restricted", "unknown"]
    for n in range(30):
        data["tool_packages"].append({
            "package_id": f"full-pkg-{n:02d}", "family_id": FULL,
            "version_label": f"{1 + n // 10}.{n % 10}.0" if n % 7 else f"build {n:02d} {LONG_TEXT[:60]}",
            "source_kind": sources[n % 4], "license_status": licenses[n % 3], "provenance_id": provs[n % 3]})
    grades = ["source_located", "reported_test", "reproduced_test", "observed_runtime"]
    for n in range(23):
        data["evidence"].append({
            "evidence_id": f"ev-full-{n:02d}", "subject_type": "family", "subject_id": FULL, "grade": grades[n % 4],
            "claim": f"Synthetic record {n:02d}. " + (LONG_TEXT[:400] if n % 5 == 0 else "Short statement."),
            "local_ref_id": "private-evidence", "limitations": [] if n % 3 == 0 else ["No runtime", "Synthetic"],
            "recorded_at": f"2026-05-{n + 1:02d}", "provenance_id": provs[n % 3]})
    data["evidence"].append({
        "evidence_id": "ev-full-runtime", "subject_type": "family", "subject_id": FULL, "grade": "verified_runtime",
        "claim": "Synthetic runtime record", "local_ref_id": "private-evidence", "limitations": ["Synthetic"],
        "recorded_at": "2026-06-01", "provenance_id": "prov-manifest"})
    data["claims"].append({
        "claim_id": "claim-full-verified", "subject_type": "family", "subject_id": FULL, "field": "verification_status",
        "value": "VERIFIED", "claim_class": "RUNTIME_RESULT", "evidence_id": "ev-full-runtime", "provenance_id": "prov-manifest"})
    classes = ["FACT", "ANALYZER_INFERENCE", "REPORTED"]
    for n in range(29):
        package = n % 2 == 1
        data["claims"].append({
            "claim_id": f"claim-full-{n:02d}", "subject_type": "package" if package else "family",
            "subject_id": f"full-pkg-{n:02d}" if package else FULL, "field": f"field_{n:02d}",
            "value": LONG_TEXT[:260] if n % 6 == 0 else f"value {n:02d}", "claim_class": classes[n % 3],
            "evidence_id": f"ev-full-{n:02d}" if not package and n < 23 else None, "provenance_id": provs[n % 3]})
    for n in range(6):
        data["tool_packages"].append({"package_id": f"six-pkg-{n}", "family_id": SIX, "version_label": f"0.{n}",
                                      "source_kind": "OWN", "license_status": "cleared", "provenance_id": "prov"})
    for n in range(5):
        data["claims"].append({"claim_id": f"claim-five-{n}", "subject_type": "family", "subject_id": FIVE,
                               "field": f"note_{n}", "value": "UNKNOWN", "claim_class": "REPORTED",
                               "evidence_id": None, "provenance_id": "prov"})
    return data


@unittest.skipUnless(_browser_available(), "Playwright with Chromium is not available")
class RegistryInspectorV12Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="toolvault-v1-i12-")
        root = Path(cls.temp.name)
        huge = records(2)
        add_packages(huge, 31, "family-001")
        datasets = {"full": inspector_records(40), "full2": inspector_records(41), "huge": huge}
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
        self.store.mode, self.store.delay, self.store.slow_next = "full", 0.0, 0
        self.page = None

    def tearDown(self):
        self.close()

    def close(self):
        if self.page is not None:
            self.page.context.close()
            errors, self.page = self.page_errors, None
            self.assertEqual(errors, [], "uncaught page errors")

    # ------------------------------------------------------------ helpers
    def open(self, width=1500, height=900, mode="full"):
        self.close()
        self.store.mode = mode
        context = self.browser.new_context(viewport={"width": width, "height": height})
        self.page = context.new_page()
        self.page_errors = []
        self.page.on("pageerror", lambda error: self.page_errors.append(str(error)))
        self.page.goto(self.base + "/#catalog")
        expect(self.page.locator("#catalog-state")).not_to_have_text("Loading catalog…", timeout=5000)
        return self.page

    def select(self, family):
        self.page.click(f'#catalog-list button[data-family-id="{family}"]')
        expect(self.page.locator("#inspector .insp-identity .registry-id")).to_have_text(family, timeout=5000)

    def text(self, selector="#inspector"):
        return self.page.inner_text(selector)

    def headings(self):
        return self.page.evaluate("""() => [...document.querySelectorAll('#inspector > section > .section-title')]
            .map((h) => h.querySelector('.section-name').firstChild.textContent)""")

    def focus(self):
        return self.page.evaluate(FOCUS_JS)

    def visible_records(self, list_id):
        return self.page.evaluate(f"""() => [...document.querySelectorAll('#{list_id} > li')]
            .filter((li) => !li.hidden && li.getClientRects().length).length""")

    # ------------------------------------------------------------ I01-I03 structure and semantics
    def test_i01_identity_and_section_order(self):
        self.open()
        self.select(FULL)
        self.assertEqual(self.headings(), SECTIONS)
        self.assertIn("Registered package versions (30)", self.text())
        self.assertIn("Claims (30)", self.text())
        identity = self.text("#inspector .insp-identity")
        for needed in ("Tool 001", "FAMILY ID", FULL, "30 registered versions", "30 claims",
                       "24 family evidence records", "does not confirm that the tool is installed, compatible or verified"):
            self.assertIn(needed, identity)
        self.assertEqual(self.text("#inspector-identity"), f"Tool 001 · {FULL}")   # sticky heading
        self.assertEqual(self.page.locator("#inspector .registry-id").first.evaluate("e => getComputedStyle(e).fontFamily").split(",")[0].strip(), "ui-monospace")

    def test_i02_registry_fields_are_not_confirmed_properties(self):
        self.open()
        self.select(FULL)
        verification = self.text('#inspector section[data-section="verification"]')
        self.assertIn("Verified · VERIFIED", verification)
        self.assertIn("this page does not re-check it", verification)
        self.page.click("#claims-toggle")
        claims = self.text('#inspector section[data-section="claims"]')
        self.assertIn("verification_status: VERIFIED", claims)
        self.assertIn("A claim is not a confirmed tool property", claims)
        self.assertIn("Not installed copies", self.text('#inspector section[data-section="versions"]'))
        self.assertEqual(self.text("#inspector").count("Unavailable in Registry mode"), 5)
        for forbidden in ("Installed:", "Compatible:", "Installed ·", "Compatible ·", "Compatible with Maya", "Installed version"):
            self.assertNotIn(forbidden, self.text("#inspector"))
        # A family whose Registry record is not VERIFIED never shows a verified state.
        self.select("family-000")
        self.assertNotIn("Verified", self.text("#inspector"))
        self.assertNotIn("VERIFIED", self.text("#inspector"))

    def test_i03_unknown_and_empty_stay_exact(self):
        self.open()
        self.select(EMPTY)
        text = self.text("#inspector")
        self.assertIn("Inventory status\nUnknown (not recorded) · UNKNOWN", text)
        self.assertIn("Verification status\nUnknown (not recorded) · UNKNOWN", text)
        for needed in ("No package versions are registered for this family. This does not mean the tool is missing or not installed.",
                       "No claims are recorded for this family or its packages.", "No family-scoped evidence is recorded.",
                       "0 registered versions", "0 claims", "0 family evidence records",
                       "Trust level\nUNKNOWN", "Observed at\nUNKNOWN"):
            self.assertIn(needed, text)
        self.assertEqual(self.page.locator("#inspector .list-toggle, #evidence-more").count(), 0)
        self.assertEqual(self.headings(), SECTIONS)

    # ------------------------------------------------------------ I04-I06 bounded lists
    def _toggle_flow(self, width, height, key):
        page = self.open(width, height)
        self.select(FULL)
        for list_id, toggle, noun in (("package-list", "versions-toggle", "versions"), ("claim-list", "claims-toggle", "claims")):
            button = page.locator(f"#{toggle}")
            self.assertEqual(self.visible_records(list_id), 5)
            self.assertEqual(button.inner_text(), f"Show all 30 {noun} (5 shown)")
            self.assertEqual(button.get_attribute("aria-expanded"), "false")
            if key:
                button.focus()
                page.keyboard.press(key)
            else:
                button.click()
            page.wait_for_timeout(120)
            self.assertEqual(self.visible_records(list_id), 30)
            self.assertEqual(button.get_attribute("aria-expanded"), "true")
            step = self.focus()
            first = page.evaluate(f"document.querySelectorAll('#{list_id} > li')[5].dataset.anchor")
            self.assertEqual(page.evaluate("document.activeElement.dataset.anchor"), first, json.dumps(step))
            self.assertTrue(step["visible"], json.dumps(step))
            self.assertEqual(page.evaluate("scrollX"), 0)
            button.focus()
            page.keyboard.press("Enter")
            page.wait_for_timeout(120)
            self.assertEqual(self.visible_records(list_id), 5)
            step = self.focus()
            self.assertEqual(step["name"], f"button#{toggle}", json.dumps(step))
            self.assertTrue(step["visible"], json.dumps(step))

    def test_i04_show_all_versions_and_claims_pointer_and_keyboard(self):
        for width, height, key in ((1500, 900, None), (1180, 820, "Enter"), (901, 900, " "), (900, 900, None), (390, 844, "Enter")):
            with self.subTest(width=width, key=key):
                self._toggle_flow(width, height, key)

    def test_i05_preview_bound_and_local_state(self):
        page = self.open()
        self.select(SIX)
        self.assertEqual(page.locator("#versions-toggle").inner_text(), "Show all 6 versions (5 shown)")
        self.select(FIVE)
        self.assertEqual(page.locator("#claims-toggle").count(), 0)
        self.assertEqual(self.visible_records("claim-list"), 5)
        requests = []
        page.on("request", lambda r: requests.append(r.url))
        self.select(FULL)
        page.click("#versions-toggle")
        page.wait_for_timeout(150)
        self.assertEqual(len([u for u in requests if "/api/v1/tools/" in u]), 1, "show all is local")
        # Expansion survives a re-render of the same record (evidence continuation) ...
        page.click("#evidence-more")
        expect(page.locator("#inspector")).to_contain_text("24 of 24 family evidence records shown")
        self.assertEqual(self.visible_records("package-list"), 30)
        # ... and resets for another family.
        self.select(SIX)
        self.select(FULL)
        self.assertEqual(self.visible_records("package-list"), 5)

    def test_i06_long_content_contained_all_viewports_densities_layouts(self):
        for width, height in VIEWPORTS:
            for layout, density in (("grid", "comfortable"), ("compact", "dense")):
                with self.subTest(width=width, layout=layout, density=density):
                    page = self.open(width, height)
                    page.click(f"#layout-{layout}")
                    page.select_option("#density", density)
                    self.select(FULL)
                    page.click("#versions-toggle")
                    page.click("#claims-toggle")
                    page.click("#evidence-more")
                    expect(page.locator("#inspector")).to_contain_text("24 of 24 family evidence records shown")
                    self.assertEqual(page.evaluate("document.getElementById('inspector').classList.contains('density-dense')"), density == "dense")
                    result = page.evaluate(CLIP_JS)
                    for key in ("paneClipped", "offscreen", "paneScroll"):
                        self.assertEqual(result[key], [], f"{width} {key}")
                    self.assertLessEqual(result["scrollWidth"], result["clientWidth"])
                    self.assertIn(LONG_TEXT[:260], self.text())          # long claim value, not clamped
                    self.select("family-003")
                    self.assertIn(UNBROKEN_TEXT, self.text())              # long unbroken tokens wrap, not clipped
                    result = page.evaluate(CLIP_JS)
                    self.assertEqual(result["paneClipped"] + result["offscreen"], [], f"{width} family-003")

    def test_i07_dense_records_are_tighter(self):
        page = self.open()
        self.select(FULL)
        comfortable = page.locator("#package-list > li").first.bounding_box()["height"]
        page.select_option("#density", "dense")
        dense = page.locator("#package-list > li").first.bounding_box()["height"]
        self.assertLess(dense, comfortable)

    # ------------------------------------------------------------ I08 sticky identity
    def test_i08_sticky_identity_while_reading(self):
        for width, height in ((1500, 900), (901, 900), (900, 900), (390, 844)):
            with self.subTest(width=width):
                page = self.open(width, height)
                self.select(FULL)
                page.click("#versions-toggle")
                end = page.locator('#inspector section[data-section="unavailable"]')
                end.scroll_into_view_if_needed()
                page.wait_for_timeout(150)
                box = page.locator("#inspector-identity").bounding_box()
                self.assertTrue(0 <= box["y"] and box["y"] + box["height"] <= height, (width, box))
                self.assertEqual(self.text("#inspector-identity"), f"Tool 001 · {FULL}")
                if width > 900:
                    self.assertEqual(page.evaluate("scrollY"), 0, "document does not scroll in split mode")

    # ------------------------------------------------------------ I09-I11 states
    def test_i09_413_is_bounded_and_not_empty(self):
        page = self.open(mode="huge")
        page.click('#catalog-list button[data-family-id="family-001"]')
        expect(page.locator("#inspector")).to_contain_text("HTTP 413 · detail_too_large", timeout=5000)
        text = self.text()
        self.assertIn("is not expanded", text)
        self.assertIn("unavailable, not empty", text)
        self.assertNotIn("Registered package versions", text)
        self.assertEqual(page.locator("#package-list, #versions-toggle").count(), 0)
        self.assertTrue(page.locator("#inspector-retry").is_visible())

    def test_i10_409_and_503_recover_to_full_inspector(self):
        page = self.open()
        self.store.mode = "full2"
        page.click(f'#catalog-list button[data-family-id="{FULL}"]')
        expect(page.locator("#inspector")).to_contain_text("HTTP 409 · stale_revision", timeout=5000)
        self.assertEqual(self.headings(), [])
        page.click("#reload")
        expect(page.locator("#inspector .registry-id").first).to_have_text(FULL, timeout=5000)
        self.assertEqual(self.headings(), SECTIONS)
        self.store.mode = "broken"
        page.click('#catalog-list button[data-family-id="family-002"]')
        expect(page.locator("#inspector")).to_contain_text("HTTP 503", timeout=5000)
        self.assertEqual(self.headings(), [])
        self.store.mode = "full2"
        page.click("#inspector-retry")
        expect(page.locator("#inspector .registry-id").first).to_have_text("family-002", timeout=5000)
        self.assertEqual(self.headings(), SECTIONS)

    def test_i11_evidence_continuation_boundary_and_end(self):
        for width, height in ((1500, 900), (390, 844)):
            with self.subTest(width=width):
                page = self.open(width, height)
                self.select(FULL)
                self.assertEqual(page.locator("#evidence-list > li").count(), 20)
                page.locator("#evidence-more").focus()
                page.keyboard.press("Enter")
                expect(page.locator("#inspector")).to_contain_text("24 of 24 family evidence records shown")
                self.assertEqual(page.evaluate("document.activeElement.dataset.index"), "20")
                self.assertTrue(self.focus()["visible"])
                self.assertEqual(page.locator("#evidence-list .new-evidence-label").count(), 1)
                self.assertIn("All family evidence records are shown.", self.text())
                self.assertEqual(self.headings(), SECTIONS)
                self.assertIn("Verified runtime · verified_runtime", self.text())

    # ------------------------------------------------------------ I12-I13 keyboard and Back
    def test_i12_tab_order_through_inspector_controls(self):
        for width, height in ((1500, 900), (900, 900)):
            with self.subTest(width=width):
                page = self.open(width, height)
                self.select(FULL)
                page.locator("#inspector-title").focus()
                names = []
                for _ in range(8):
                    page.keyboard.press("Tab")
                    page.wait_for_timeout(50)
                    step = self.focus()
                    names.append(step["name"])
                    self.assertTrue(step["visible"], json.dumps(step))
                    if step["region"] != "inspector":
                        break
                expected = (["button#inspector-back"] if width <= 900 else []) + [
                    "button#versions-toggle", "button#claims-toggle", "button#evidence-more"]
                self.assertEqual(names[:len(expected)], expected, names)
                self.assertNotEqual(self.focus()["region"], "inspector", "no focus trap")

    def test_i14_resize_keeps_reading_record_and_expansion(self):
        page = self.open(1500, 900)
        self.select(FULL)
        page.click("#claims-toggle")
        page.locator("#inspector-title").focus()              # the Inspector is the active region
        page.evaluate("""() => { const p = document.querySelector('.inspector-pane'), li = document.querySelectorAll('#claim-list > li')[12];
            p.scrollTop += li.getBoundingClientRect().top - p.querySelector('.inspector-heading').getBoundingClientRect().bottom - 8; }""")
        page.wait_for_timeout(200)
        for width, height in ((901, 900), (900, 900), (899, 900), (390, 844), (1180, 820)):
            page.set_viewport_size({"width": width, "height": height})
            page.wait_for_timeout(300)
            state = page.evaluate("""() => { const li = document.querySelectorAll('#claim-list > li')[12].getBoundingClientRect();
                const h = document.getElementById('inspector-heading').getBoundingClientRect();
                const p = document.querySelector('.inspector-pane'), split = p.scrollHeight > p.clientHeight + 1;
                const bottom = split ? p.getBoundingClientRect().bottom : innerHeight;
                return { top: Math.round(li.top), bottom: Math.round(li.bottom), headingBottom: Math.round(h.bottom), paneBottom: Math.round(bottom),
                         shown: [...document.querySelectorAll('#claim-list > li')].filter((x) => !x.hidden).length }; }""")
            self.assertTrue(state["bottom"] > state["headingBottom"] and state["top"] < state["paneBottom"], (width, state))
            self.assertEqual(state["shown"], 30, width)
            self.assertEqual(self.focus()["name"], "h2#inspector-title", width)

    def test_i13_back_returns_to_origin_after_expanding(self):
        page = self.open(390, 844)
        self.select(FULL)
        page.click("#claims-toggle")
        page.click("#inspector-back")
        page.wait_for_timeout(150)
        step = self.focus()
        self.assertEqual(step["name"], f"button[family={FULL}]")
        self.assertTrue(step["visible"], json.dumps(step))


if __name__ == "__main__":
    unittest.main()
