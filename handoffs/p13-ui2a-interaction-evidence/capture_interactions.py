"""P13.UI.2-A interaction evidence for the P13 Registry browser (evidence only, TAKE=0).

Drives the unchanged P13 page (source d647a5b) in Playwright Chromium against the real C.2 server in
Registry mode with synthetic Registry v1 files. Every scenario runs in its own browser context with
a video recording; key frames are saved as PNG; DOM geometry, scroll position and the focused element
are logged before and after each action. Each observation gets PASS / FAIL / BLOCKED by a criterion
defined here, before the run.

Usage (repository root):  PYTHONDONTWRITEBYTECODE=1 python3 handoffs/p13-ui2a-interaction-evidence/capture_interactions.py
Writes screenshots/, recordings/ and interaction-matrix.json next to this file.
"""
import hashlib
import importlib.metadata
import json
import platform
import shutil
import subprocess
import sys
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))

from playwright.sync_api import expect, sync_playwright  # noqa: E402
from toolvault.backend.read_api import make_server  # noqa: E402
from toolvault.core.inventory_registry import build_registry  # noqa: E402
from tests.test_toolvault_registry_browser import _SwitchStore  # noqa: E402
from tests.test_toolvault_registry_catalog_adapter import add_evidence, add_packages, records  # noqa: E402

SHOTS, VIDEOS = HERE / "screenshots", HERE / "recordings"
T = 8000
WHEEL = 600  # px per scroll action
LONG_NAME = ("Tool {n:03d} production UV unwrapping seam optimisation and texel density balancing helper "
             "for large asset sets")[:120]
UNBROKEN = "UVSeamOptimiserTexelDensityBalancerForLargeProductionAssetLibraries"  # 66 chars, no spaces
LONG_TEXT = ("Synthetic long summary used to check wrapping and clipping. " * 12)[:512]
LONG_CATEGORY = "category-with-a-very-long-identifier-for-overflow-check-{n:02d}"


def long_records(families=60):
    """Synthetic long catalog. Statuses avoid VERIFIED (needs a runtime claim) and keep Registry semantics."""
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
    return data


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


STATE_JS = """() => {
  const a = document.activeElement;
  const describe = (el) => !el ? null : (el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') +
     (el.dataset && el.dataset.familyId ? '[family=' + el.dataset.familyId + ']' : '') +
     (el.dataset && el.dataset.index ? '[evidence-index=' + el.dataset.index + ']' : ''));
  const title = document.getElementById('inspector-title').getBoundingClientRect();
  const sel = document.querySelector('#catalog-list button[aria-selected="true"]');
  const sr = sel ? sel.getBoundingClientRect() : null;
  return {
    scrollY: Math.round(window.scrollY), viewport: [innerWidth, innerHeight],
    docHeight: document.documentElement.scrollHeight,
    focused: describe(a), focusVisible: a ? a.matches(':focus-visible') : false,
    inspectorTitleTop: Math.round(title.top),
    inspectorTitleInView: title.top >= 0 && title.top < innerHeight,
    selected: sel ? sel.dataset.familyId : null,
    selectedRowTop: sr ? Math.round(sr.top) : null,
    selectedRowInView: sr ? (sr.bottom > 0 && sr.top < innerHeight) : null,
  };
}"""

STYLE_JS = """(el) => { const s = getComputedStyle(el); return {
  background: s.backgroundColor, outline: s.outlineStyle + ' ' + s.outlineWidth + ' ' + s.outlineColor,
  border: s.borderTopStyle + ' ' + s.borderTopWidth, fontWeight: s.fontWeight, boxShadow: s.boxShadow,
  focusVisible: el.matches(':focus-visible'), hover: el.matches(':hover'),
  selected: el.getAttribute('aria-selected') }; }"""

OVERFLOW_JS = """() => {
  const vw = document.documentElement.clientWidth;
  const offenders = [];
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    if (r.right > vw + 0.5 || r.left < -0.5) offenders.push({ el: el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + '.' + el.className, left: Math.round(r.left), right: Math.round(r.right) });
  }
  const clipped = [];
  for (const el of document.querySelectorAll('#catalog-list *, #inspector *, .status-bar *, .site-header *')) {
    const s = getComputedStyle(el);
    if ((s.overflowX === 'hidden' || s.overflowX === 'clip' || s.textOverflow === 'ellipsis') && el.scrollWidth > el.clientWidth + 1)
      clipped.push(el.tagName.toLowerCase() + '.' + el.className);
  }
  const paneClipped = [];
  for (const pane of document.querySelectorAll('.pane')) {
    const pr = pane.getBoundingClientRect();
    const right = pr.left + pane.clientLeft + pane.clientWidth;
    for (const el of pane.querySelectorAll('*')) {
      const r = el.getBoundingClientRect();
      if (r.width && r.height && r.right > right + 0.5)
        paneClipped.push({ el: el.tagName.toLowerCase() + '.' + el.className, text: (el.textContent || '').trim().slice(0, 60), overBy: Math.round(r.right - right) });
    }
  }
  const misses = [];
  const targets = [...document.querySelectorAll('#catalog-list button, #catalog-more, #evidence-more, #reload, #catalog-retry, #search, #category, #sort')]
    .filter((el) => { const r = el.getBoundingClientRect(); return r.width && r.height && r.top >= 0 && r.bottom <= innerHeight; });
  for (const el of targets) {
    const r = el.getBoundingClientRect();
    const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    if (!(hit === el || el.contains(hit))) misses.push(el.id || el.dataset.familyId || el.tagName);
  }
  const badge = document.querySelector('.readonly-badge').getBoundingClientRect();
  const first = document.querySelector('#catalog-list button');
  const rows = [...document.querySelectorAll('#catalog-list button')].map((b) => Math.round(b.getBoundingClientRect().height));
  const cat = document.querySelector('.catalog-pane').getBoundingClientRect();
  const ins = document.querySelector('.inspector-pane').getBoundingClientRect();
  return {
    clientWidth: vw, scrollWidth: document.documentElement.scrollWidth,
    horizontalOverflow: document.documentElement.scrollWidth > vw,
    offenders: offenders.slice(0, 10), offenderCount: offenders.length,
    clippedText: clipped.slice(0, 10), paneClipped: paneClipped.slice(0, 12), paneClippedCount: paneClipped.length,
    paneHorizontalScroll: [...document.querySelectorAll('.pane')].some((p) => p.scrollWidth > p.clientWidth + 1),
    hitTestedTargets: targets.length, hitTestMisses: misses,
    badge: { width: Math.round(badge.width), height: Math.round(badge.height) },
    firstRowTop: first ? Math.round(first.getBoundingClientRect().top + scrollY) : null,
    rowHeightMax: rows.length ? Math.max(...rows) : null, rowHeightMin: rows.length ? Math.min(...rows) : null,
    catalogPane: { top: Math.round(cat.top + scrollY), height: Math.round(cat.height) },
    inspectorPane: { top: Math.round(ins.top + scrollY), height: Math.round(ins.height), left: Math.round(ins.left) },
    docHeight: document.documentElement.scrollHeight,
  };
}"""


class Run:
    def __init__(self, browser, base, store, env):
        self.browser, self.base, self.store, self.env = browser, base, store, env
        self.observations, self.videos = [], []

    # -------------------------------------------------------------- infrastructure
    def context(self, name, width, height, touch=False):
        context = self.browser.new_context(
            viewport={"width": width, "height": height}, device_scale_factor=1, has_touch=touch, is_mobile=touch,
            record_video_dir=str(VIDEOS / "_raw"), record_video_size={"width": width, "height": height})
        page = context.new_page()
        page.errors = []
        page.on("pageerror", lambda error: page.errors.append(str(error)))
        page.requests = []
        page.on("request", lambda r: page.requests.append(r.url.replace(self.base, "")))
        return context, page

    def finish(self, name, context, page):
        video = page.video
        context.close()
        target = VIDEOS / f"{name}.webm"
        shutil.move(video.path(), target)
        self.videos.append({"file": f"recordings/{name}.webm", "sha256": sha256(target), "bytes": target.stat().st_size})
        return f"recordings/{name}.webm"

    def shot(self, page, name, park=True):
        if park:   # keep the pointer off the content so no accidental hover appears in the frame
            page.mouse.move(0, 0)
            page.wait_for_timeout(150)
        path = SHOTS / f"{name}.png"
        page.screenshot(path=str(path), full_page=False)
        return f"screenshots/{name}.png"

    def open(self, page, mode="long"):
        self.store.mode, self.store.delay, self.store.slow_next = mode, 0.0, 0
        page.goto(self.base + "/")
        expect(page.locator("#catalog-state")).not_to_have_text("Loading catalog…", timeout=T)

    def state(self, page):
        return page.evaluate(STATE_JS)

    def observe(self, oid, area, title, viewport, input_method, steps, measurements, expected, result, evidence, e2=None, note=""):
        assert result in {"PASS", "FAIL", "BLOCKED"}
        self.observations.append({"id": oid, "area": area, "title": title, "viewport": viewport, "input": input_method,
                                  "steps": steps, "measurements": measurements, "expected": expected,
                                  "result": result, "evidence": evidence, "e2_ref": e2, "note": note})
        print(f"{result:8} {oid} {title}")

    # -------------------------------------------------------------- A. narrow navigation
    def scenario_a(self, width, height, touch):
        label = f"{width}x{height}"
        name = f"A-navigation-{label}"
        method = "touch (tap, has_touch/is_mobile)" if touch else "mouse"
        context, page = self.context(name, width, height, touch)
        try:
            self.open(page)
            expect(page.locator("#catalog-state")).to_have_text("30 families shown · more are available.", timeout=T)
            target = page.locator('#catalog-list button[data-family-id="family-020"]')
            s0 = self.state(page)
            scrolls_to_target = 0
            while not target.evaluate("(el) => { const r = el.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; }"):
                page.mouse.wheel(0, WHEEL)
                page.wait_for_timeout(120)
                scrolls_to_target += 1
                if scrolls_to_target > 40:
                    raise RuntimeError("target row never became visible")
            before = self.state(page)
            f1 = self.shot(page, f"A-{label}-1-before-select")
            (target.tap() if touch else target.click())
            expect(page.locator("#inspector")).to_contain_text("Tool 020", timeout=T)
            page.wait_for_timeout(400)
            after = self.state(page)
            f2 = self.shot(page, f"A-{label}-2-after-select")
            self.observe(f"A1-{label}", "navigation", "Inspector visible immediately after selecting a family", label, method,
                         ["Open Catalog (60 families, 30 loaded)", f"Scroll with {WHEEL}px wheel steps until family-020 is fully visible ({scrolls_to_target} steps)",
                          "Select family-020", "Wait 400 ms"],
                         {"before": before, "after": after, "scrollsToReachRow": scrolls_to_target},
                         "Inspector heading inside the viewport without further scrolling",
                         "PASS" if after["inspectorTitleInView"] else "FAIL", [f1, f2], "E2-03")

            back_controls = page.locator("text=/back to catalog|back to list|return to/i").count()
            return_scrolls = 0
            while not page.locator('#catalog-list button[aria-selected="true"]').evaluate(
                    "(el) => { const r = el.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; }"):
                page.mouse.wheel(0, -WHEEL)
                page.wait_for_timeout(120)
                return_scrolls += 1
                if return_scrolls > 60:
                    break
            returned = self.state(page)
            f3 = self.shot(page, f"A-{label}-3-after-return")
            distance = after["scrollY"] - returned["scrollY"]
            low_effort = back_controls > 0 or return_scrolls <= 1
            self.observe(f"A2-{label}", "navigation", "Return from Inspector to the selected catalog row", label, method,
                         ["From the Inspector position after A1", "Look for a visible back/return control",
                          f"Scroll up with {WHEEL}px wheel steps until the selected row is visible"],
                         {"visibleReturnControls": back_controls, "scrollsToReturn": return_scrolls,
                          "scrollDistancePx": distance, "returned": returned},
                         "A visible return control, or the selected row reachable with at most one scroll action",
                         "PASS" if low_effort else "FAIL", [f3], "E2-03")
            self.observe(f"A3-{label}", "navigation", "Selection preserved after returning", label, method,
                         ["After A2, read aria-selected in the catalog"], {"selected": returned["selected"]},
                         "family-020 still selected", "PASS" if returned["selected"] == "family-020" else "FAIL", [f3], "E2-03")
            preserved = abs(returned["scrollY"] - before["scrollY"]) <= 60
            self.observe(f"A4-{label}", "navigation", "Catalog scroll position restored on return", label, method,
                         ["Compare page scroll before selection (A1) with scroll after manual return (A2)"],
                         {"scrollBeforeSelect": before["scrollY"], "scrollAfterReturn": returned["scrollY"],
                          "note": "the page has no restore mechanism; the value reflects manual wheel steps"},
                         "Position restored automatically (within 60 px) without manual scrolling",
                         "PASS" if preserved and return_scrolls == 0 else "FAIL", [f1, f3], "E2-03")
            keys = []
            page.locator('#catalog-list button[data-family-id="family-020"]').scroll_into_view_if_needed()
            (page.locator('#catalog-list button[data-family-id="family-020"]').tap() if touch
             else page.locator('#catalog-list button[data-family-id="family-020"]').click())
            page.wait_for_timeout(400)
            for _ in range(3):
                page.keyboard.press("Shift+Tab")
                keys.append(self.state(page)["focused"])
            self.observe(f"A5-{label}", "navigation", "Keyboard return path from the Inspector heading (Shift+Tab)", label, "keyboard",
                         ["Select family-020 (focus moves to the Inspector heading)", "Press Shift+Tab three times"],
                         {"focusSequence": keys},
                         "Focus returns to the selected catalog row within three presses",
                         "PASS" if any(k and "family-020" in k for k in keys) else "FAIL", [], "E2-03",
                         note="The Inspector heading has tabindex=-1; Shift+Tab continues from the previous focusable element in DOM order.")
            assert not page.errors, page.errors
        except Exception as error:
            self.observe(f"A-{label}", "navigation", "Scenario A", label, method, [], {}, "-", "BLOCKED", [],
                         "E2-03", note=f"{type(error).__name__}: {error}"[:400])
        finally:
            self.finish(name, context, page)

    # -------------------------------------------------------------- B. hover / selected / focus
    def scenario_b(self):
        name = "B-hover-selected-focus-1500x900"
        context, page = self.context(name, 1500, 900)
        try:
            self.open(page)
            rows = page.locator("#catalog-list button")
            base_style = rows.nth(1).evaluate(STYLE_JS)
            rows.nth(1).hover()
            page.wait_for_timeout(200)
            hover_style = rows.nth(1).evaluate(STYLE_JS)
            f1 = self.shot(page, "B-1-hover-unselected-no-selection", park=False)
            rows.nth(0).click()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            page.mouse.move(1490, 890)
            page.wait_for_timeout(200)
            selected_style = rows.nth(0).evaluate(STYLE_JS)
            f2 = self.shot(page, "B-2-selected-pointer-away", park=False)
            rows.nth(1).hover()
            page.wait_for_timeout(200)
            hover_with_sel = rows.nth(1).evaluate(STYLE_JS)
            sel_while_hover = rows.nth(0).evaluate(STYLE_JS)
            f3 = self.shot(page, "B-3-hover-other-row-while-selected", park=False)
            distinguishable = any(hover_with_sel[k] != sel_while_hover[k] for k in ("background", "outline", "border", "fontWeight", "boxShadow"))
            self.observe("B1", "states", "Hover on an unselected row is distinguishable from the selected row", "1500x900", "mouse",
                         ["Select row 1 (Tool 000)", "Hover row 2 (unselected)", "Compare computed styles"],
                         {"base": base_style, "hoverNoSelection": hover_style, "selected": selected_style,
                          "hoverWhileSelected": hover_with_sel, "selectedWhileOtherHovered": sel_while_hover},
                         "At least one visual property differs between hover and selected (background, outline, border, weight, shadow)",
                         "PASS" if distinguishable else "FAIL", [f1, f2, f3], "E2-05")
            self.observe("B2", "states", "Persistent selection remains when the pointer leaves", "1500x900", "mouse",
                         ["Select row 1, move the pointer to the page corner"], {"selected": selected_style},
                         "aria-selected=true and a visible selected background without hover",
                         "PASS" if selected_style["selected"] == "true" and selected_style["background"] != base_style["background"] else "FAIL",
                         [f2], "E2-05")
            page.mouse.move(1490, 890)
            page.locator("#search").click()
            sequence = []
            while len(sequence) < 6 and not (sequence and "[family=" in (sequence[-1] or "")):
                page.keyboard.press("Tab")
                sequence.append(self.state(page)["focused"])
            focused_row = page.evaluate("document.activeElement.dataset.familyId || null")
            focus_style = page.evaluate("(() => { const el = document.activeElement; const s = getComputedStyle(el); return {outline: s.outlineStyle + ' ' + s.outlineWidth, focusVisible: el.matches(':focus-visible'), background: s.backgroundColor, selected: el.getAttribute('aria-selected')}; })()")
            f4 = self.shot(page, "B-4-keyboard-tab-into-list")
            self.observe("B3", "states", "Tab order from Search reaches the catalog list", "1500x900", "keyboard",
                         ["Click Search", "Press Tab until a catalog row has focus (max 6), logging each focused element"], {"tabSequence": sequence},
                         "Search → Category → Sort → (one) catalog row (roving tabindex)",
                         "PASS" if any(s and "[family=" in s for s in sequence) else "FAIL", [f4])
            self.observe("B4", "states", "Keyboard focus on a row has a visible indicator", "1500x900", "keyboard",
                         ["After B3, read the computed outline of the focused row"], {"focusedRow": focused_row, "style": focus_style},
                         "Outline width > 0 and :focus-visible matches",
                         "PASS" if focus_style["focusVisible"] and not focus_style["outline"].startswith("none") else "FAIL", [f4], "E2-05")
            back = []
            for _ in range(3):
                page.keyboard.press("Shift+Tab")
                back.append(self.state(page)["focused"])
            self.observe("B5", "states", "Shift+Tab reverses the order", "1500x900", "keyboard",
                         ["From the focused row press Shift+Tab three times"], {"shiftTabSequence": back},
                         "Row → Sort → Category → Search", "PASS" if back[:3] == ["select#sort", "select#category", "input#search"] else "FAIL", [])
            for _ in range(6):
                page.keyboard.press("Tab")
                if "[family=" in (self.state(page)["focused"] or ""):
                    break
            start = self.state(page)["focused"]
            page.keyboard.press("ArrowDown"); page.keyboard.press("ArrowDown")
            moved = self.state(page)["focused"]
            page.keyboard.press("Enter")
            expect(page.locator("#inspector .family-title")).not_to_have_text("", timeout=T)
            page.wait_for_timeout(300)
            enter_title = page.inner_text("#inspector .family-title")
            enter_sel = self.state(page)["selected"]
            page.keyboard.press("ArrowDown")
            page.keyboard.press(" ")
            page.wait_for_timeout(500)
            space_sel = self.state(page)["selected"]
            focus_selected = page.evaluate("(() => { const el = document.activeElement; const s = getComputedStyle(el); return {focused: el.dataset.familyId || el.id, outline: s.outlineStyle + ' ' + s.outlineWidth, background: s.backgroundColor, selected: el.getAttribute('aria-selected'), focusVisible: el.matches(':focus-visible')}; })()")
            f5 = self.shot(page, "B-5-keyboard-focus-on-selected-row")
            self.observe("B6", "states", "Arrow keys move focus; Enter and Space select", "1500x900", "keyboard",
                         ["Tab into the list", "ArrowDown ×2", "Enter", "ArrowDown", "Space"],
                         {"start": start, "afterArrows": moved, "enterSelected": enter_sel, "enterInspector": enter_title,
                          "spaceSelected": space_sel, "focusAfterSpace": focus_selected},
                         "Focus moves by one row per arrow; Enter and Space each select the focused family",
                         "PASS" if moved != start and enter_sel and space_sel and space_sel != enter_sel else "FAIL", [f5], "E2-05")
            self.observe("B7", "states", "Focused + selected row shows both states", "1500x900", "keyboard",
                         ["After B6, inspect the focused selected row"], {"style": focus_selected},
                         "Outline (focus) and selected background together",
                         "PASS" if focus_selected["focusVisible"] and focus_selected["selected"] == "true" and not focus_selected["outline"].startswith("none") else "FAIL",
                         [f5], "E2-05")
            assert not page.errors, page.errors
        except Exception as error:
            self.observe("B", "states", "Scenario B", "1500x900", "mouse+keyboard", [], {}, "-", "BLOCKED", [], "E2-05",
                         note=f"{type(error).__name__}: {error}"[:400])
        finally:
            self.finish(name, context, page)

    # -------------------------------------------------------------- C. evidence pagination
    def scenario_c(self, method):
        name = f"C-evidence-{method}-1500x900"
        context, page = self.context(name, 1500, 900)
        try:
            self.open(page)
            presses = 0
            if method == "mouse":
                page.locator('#catalog-list button[data-family-id="family-000"]').click()
                expect(page.locator("#evidence-more")).to_have_text("Load more evidence (20 of 21 shown)", timeout=T)
                page.locator("#evidence-more").scroll_into_view_if_needed()
                before = self.state(page)
                f1 = self.shot(page, "C-mouse-1-before-load-more")
                page.locator("#evidence-more").click()
            else:
                page.locator("#search").click()
                for _ in range(6):
                    page.keyboard.press("Tab")
                    if "[family=" in (self.state(page)["focused"] or ""):
                        break
                page.keyboard.press("Enter")   # first row = family-000
                expect(page.locator("#evidence-more")).to_have_text("Load more evidence (20 of 21 shown)", timeout=T)
                while self.state(page)["focused"] != "button#evidence-more":
                    page.keyboard.press("Tab")
                    presses += 1
                    if presses > 80:
                        raise RuntimeError("evidence-more not reachable by Tab")
                before = self.state(page)
                f1 = self.shot(page, "C-keyboard-1-before-load-more")
                page.keyboard.press("Enter")
            expect(page.locator("#inspector")).to_contain_text("21 of 21 family evidence records shown", timeout=T)
            page.wait_for_timeout(300)
            after = self.state(page)
            ring = page.evaluate("(() => { const el = document.activeElement; const s = getComputedStyle(el); const r = el.getBoundingClientRect(); return {outline: s.outlineStyle + ' ' + s.outlineWidth + ' ' + s.outlineColor, focusVisible: el.matches(':focus-visible'), top: Math.round(r.top), bottom: Math.round(r.bottom), inView: r.top >= 0 && r.top < innerHeight}; })()")
            f2 = self.shot(page, f"C-{method}-2-after-load-more")
            focused_21 = after["focused"] == "li[evidence-index=20]"
            self.observe(f"C1-{method}", "evidence", "Focus moves to evidence record 21 after Load more", "1500x900", method,
                         (["Select Tool 000", "Click 'Load more evidence (20 of 21 shown)'"] if method == "mouse" else
                          ["Tab from Search to the first row, Enter", f"Tab {presses}× to 'Load more evidence'", "Enter"]),
                         {"before": before, "after": after, "tabPresses": presses}, "document.activeElement is record 21",
                         "PASS" if focused_21 else "FAIL", [f1, f2], "E2-08")
            self.observe(f"C2-{method}", "evidence", "Record 21 is visible in the viewport", "1500x900", method,
                         ["After C1"], {"record": ring}, "Record 21 top inside the viewport",
                         "PASS" if ring["inView"] else "FAIL", [f2], "E2-08")
            self.observe(f"C3-{method}", "evidence", "Visible focus indicator on record 21", "1500x900", method,
                         ["After C1, read computed outline and :focus-visible"], {"record": ring},
                         "Outline width > 0 and :focus-visible matches",
                         "PASS" if ring["focusVisible"] and not ring["outline"].startswith("none") else "FAIL", [f2], "E2-08")
            assert not page.errors, page.errors
        except Exception as error:
            self.observe(f"C-{method}", "evidence", "Scenario C", "1500x900", method, [], {}, "-", "BLOCKED", [], "E2-08",
                         note=f"{type(error).__name__}: {error}"[:400])
        finally:
            self.finish(name, context, page)

    # -------------------------------------------------------------- D. error recovery
    def scenario_d503(self, method):
        name = f"D-503-retry-{method}-1500x900"
        context, page = self.context(name, 1500, 900)
        try:
            self.open(page, "broken")
            expect(page.locator("#catalog-state")).to_contain_text("HTTP 503", timeout=T)
            body = page.inner_text("body")
            repeats = body.count("HTTP 503 · catalog_unavailable")
            f1 = self.shot(page, f"D-503-{method}-1-unavailable")
            self.observe(f"D1-{method}", "recovery", "HTTP 503 explained once", "1500x900", method,
                         ["Open with the Registry file missing"], {"occurrencesOf_HTTP503_detail": repeats,
                                                                   "statusBar": page.inner_text("#registry-status"),
                                                                   "rows": page.locator("#catalog-list button").count()},
                         "One detailed explanation plus one retry action", "PASS" if repeats == 1 else "FAIL", [f1], "E2-07")
            self.store.mode = "long"
            before = self.state(page)
            if method == "mouse":
                page.locator("#catalog-retry").click()
            else:
                page.locator("#search").click()
                presses = 0
                while self.state(page)["focused"] != "button#catalog-retry":
                    page.keyboard.press("Tab"); presses += 1
                    if presses > 20:
                        raise RuntimeError("Retry not reachable by Tab")
                page.keyboard.press("Enter")
            expect(page.locator("#catalog-state")).to_contain_text("families shown", timeout=T)
            expect(page.locator("#registry-status")).to_contain_text("Registry revision", timeout=T)
            page.wait_for_timeout(300)
            after = self.state(page)
            f2 = self.shot(page, f"D-503-{method}-2-after-retry")
            fixture_requests = [r for r in page.requests if "fixture" in r or r.endswith("/app.js")]
            self.observe(f"D2-{method}", "recovery", "Retry restores catalog, categories and status bar without fixture data", "1500x900", method,
                         ["Server switched to the long Registry", "Activate 'Retry loading the catalog'"],
                         {"rows": page.locator("#catalog-list button").count(), "categoryHint": page.inner_text("#category-state"),
                          "statusBar": page.inner_text("#registry-status"), "fixtureRequests": fixture_requests},
                         "Rows shown, status bar shows the revision, no fixture requests",
                         "PASS" if not fixture_requests and page.locator("#catalog-list button").count() > 0 else "FAIL",
                         [f2], "E2-07")
            self.observe(f"D3-{method}", "recovery", "Focus after Retry", "1500x900", method,
                         ["After D2, read document.activeElement"], {"before": before["focused"], "after": after["focused"]},
                         "Focus stays on a meaningful element (not <body>) after the Retry button disappears",
                         "PASS" if after["focused"] not in ("body", None) else "FAIL", [f2], "E2-07")
            assert not page.errors, page.errors
        except Exception as error:
            self.observe(f"D-503-{method}", "recovery", "Scenario D 503", "1500x900", method, [], {}, "-", "BLOCKED", [], "E2-07",
                         note=f"{type(error).__name__}: {error}"[:400])
        finally:
            self.finish(name, context, page)

    def scenario_d409(self, method):
        name = f"D-409-reload-{method}-1500x900"
        context, page = self.context(name, 1500, 900)
        try:
            self.open(page)
            page.locator('#catalog-list button[data-family-id="family-001"]').click()
            expect(page.locator("#inspector")).to_contain_text("Tool 001", timeout=T)
            revision_before = page.inner_text("#registry-status")
            self.store.mode = "long2"
            page.locator("#catalog-more").click()
            expect(page.locator("#registry-status")).to_contain_text("The Registry changed", timeout=T)
            stale = {"rows": page.locator("#catalog-list button").count(), "catalogState": page.inner_text("#catalog-state"),
                     "inspector": page.inner_text("#inspector")[:160]}
            f1 = self.shot(page, f"D-409-{method}-1-stale")
            before = self.state(page)
            if method == "mouse":
                page.locator("#reload").click()
            else:
                page.locator("#search").click()
                presses = 0
                while self.state(page)["focused"] != "button#reload":
                    page.keyboard.press("Shift+Tab"); presses += 1
                    if presses > 20:
                        raise RuntimeError("Reload not reachable by Shift+Tab")
                page.keyboard.press("Enter")
            expect(page.locator("#catalog-state")).to_contain_text("families shown", timeout=T)
            expect(page.locator("#inspector")).to_contain_text("Tool 001", timeout=T)
            page.wait_for_timeout(300)
            after = self.state(page)
            f2 = self.shot(page, f"D-409-{method}-2-after-reload")
            self.observe(f"D4-{method}", "recovery", "409 discards old data; Reload shows the new revision and keeps the selection", "1500x900", method,
                         ["Select Tool 001", "Server switches to a new revision", "Load next page → 409 stale_cursor", "Activate 'Reload from current Registry'"],
                         {"revisionBefore": revision_before, "staleView": stale, "revisionAfter": page.inner_text("#registry-status"),
                          "selectedAfter": after["selected"]},
                         "Stale view has 0 rows and no record; after Reload the revision changes and family-001 is selected again",
                         "PASS" if stale["rows"] == 0 and "discarded" in stale["inspector"] and after["selected"] == "family-001"
                         and page.inner_text("#registry-status") != revision_before else "FAIL", [f1, f2])
            self.observe(f"D5-{method}", "recovery", "Focus after Reload", "1500x900", method,
                         ["After D4, read document.activeElement"], {"before": before["focused"], "after": after["focused"]},
                         "Focus stays on a meaningful element (not <body>) after the Reload button disappears",
                         "PASS" if after["focused"] not in ("body", None) else "FAIL", [f2])
            assert not page.errors, page.errors
        except Exception as error:
            self.observe(f"D-409-{method}", "recovery", "Scenario D 409", "1500x900", method, [], {}, "-", "BLOCKED", [], None,
                         note=f"{type(error).__name__}: {error}"[:400])
        finally:
            self.finish(name, context, page)

    # -------------------------------------------------------------- E. overflow / scrolling
    def scenario_e(self, width, height):
        label = f"{width}x{height}"
        name = f"E-overflow-{label}"
        touch = width <= 390
        method = "touch" if touch else "mouse"
        context, page = self.context(name, width, height, touch)
        try:
            self.open(page)
            top = page.evaluate(OVERFLOW_JS)
            f1 = self.shot(page, f"E-{label}-1-top")
            page.locator('#catalog-list button[data-family-id="family-000"]').scroll_into_view_if_needed()
            (page.locator('#catalog-list button[data-family-id="family-000"]').tap() if touch
             else page.locator('#catalog-list button[data-family-id="family-000"]').click())
            expect(page.locator("#evidence-more")).to_be_visible(timeout=T)
            page.locator("#inspector .family-title").scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            detail = page.evaluate(OVERFLOW_JS)
            f2 = self.shot(page, f"E-{label}-2-inspector-long-family")
            page.locator('#catalog-list button[data-family-id="family-003"]').scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            f3 = self.shot(page, f"E-{label}-3-unbroken-name-row")
            unbroken = page.locator('#catalog-list button[data-family-id="family-003"]').evaluate(
                "(el) => { const r = el.getBoundingClientRect(); const s = el.querySelector('strong'); const sr = s.getBoundingClientRect(); return {rowRight: Math.round(r.right), nameRight: Math.round(sr.right), nameScrollWidth: s.scrollWidth, nameClientWidth: s.clientWidth}; }")
            full = SHOTS / f"E-{label}-4-full-page.png"
            page.screenshot(path=str(full), full_page=True)
            self.observe(f"E1-{label}", "overflow", "No horizontal page overflow with long names, summaries and evidence", label,
                         method,
                         ["Open long catalog", "Measure", "Select family-000 (long name, 512-char summary and evidence)", "Measure"],
                         {"catalogTop": top, "inspector": detail}, "documentElement.scrollWidth ≤ clientWidth; no element beyond the right edge",
                         "PASS" if not top["horizontalOverflow"] and not detail["horizontalOverflow"] and top["offenderCount"] == 0 and detail["offenderCount"] == 0 else "FAIL",
                         [f1, f2, f"screenshots/E-{label}-4-full-page.png"], "E2-06")
            self.observe(f"E2-{label}", "overflow", "Long unbroken family name stays inside its row", label, method,
                         ["Scroll to family-003 (66-character word without spaces)"], {"row": unbroken},
                         "Name right edge ≤ row right edge (wrapped, not clipped or overflowing)",
                         "PASS" if unbroken["nameRight"] <= unbroken["rowRight"] else "FAIL", [f3])
            self.observe(f"E3-{label}", "overflow", "Visible controls are hit-testable with the mouse", label, method,
                         ["elementFromPoint at the centre of every visible row/control"],
                         {"top": {"tested": top["hitTestedTargets"], "misses": top["hitTestMisses"]},
                          "inspector": {"tested": detail["hitTestedTargets"], "misses": detail["hitTestMisses"]}},
                         "No misses", "PASS" if not top["hitTestMisses"] and not detail["hitTestMisses"] else "FAIL", [f1, f2])
            unbroken_view = page.evaluate(OVERFLOW_JS)
            self.observe(f"E4-{label}", "overflow", "No content clipped by a box or by a pane's scroll area", label, method,
                         ["Scan elements with overflow hidden/clip/ellipsis wider than their box",
                          "Scan every element inside a .pane whose right edge passes the pane's visible area (top view, Inspector view, family-003 view)"],
                         {"overflowHidden": {"top": top["clippedText"], "inspector": detail["clippedText"], "unbrokenRow": unbroken_view["clippedText"]},
                          "paneClipped": {"top": top["paneClipped"], "inspector": detail["paneClipped"], "unbrokenRow": unbroken_view["paneClipped"]},
                          "paneClippedCount": [top["paneClippedCount"], detail["paneClippedCount"], unbroken_view["paneClippedCount"]],
                          "paneHorizontalScroll": [top["paneHorizontalScroll"], detail["paneHorizontalScroll"], unbroken_view["paneHorizontalScroll"]]},
                         "No clipped element in any of the three views",
                         "PASS" if not (top["clippedText"] or detail["clippedText"] or unbroken_view["clippedText"] or top["paneClippedCount"]
                                         or detail["paneClippedCount"] or unbroken_view["paneClippedCount"]) else "FAIL", [f1, f2, f3],
                         note="Detector extended after visual review: the first run counted only overflow:hidden and missed clipping by the pane's scroll area.")
            layout = {"catalogPane": detail["catalogPane"], "inspectorPane": detail["inspectorPane"], "docHeight": detail["docHeight"],
                      "badge": detail["badge"], "firstRowTop": top["firstRowTop"], "rowHeights": [top["rowHeightMin"], top["rowHeightMax"]]}
            if width > 900:
                gap = detail["inspectorPane"]["height"] - detail["catalogPane"]["height"]
                self.observe(f"E5-{label}", "overflow", "Inspector scrolling: page scroll only, no independent pane scroll", label, method,
                             ["Compare pane heights with a long Inspector"], {**layout, "inspectorTallerByPx": gap},
                             "Long Inspector does not leave a catalog gap larger than one viewport height",
                             "PASS" if gap <= height else "FAIL", [f"screenshots/E-{label}-4-full-page.png"], "E2-06")
            else:
                self.observe(f"E5-{label}", "overflow", "First catalog row position on the narrow layout", label, method,
                             ["Measure document position of the first family row"], layout,
                             "First family row starts within the first viewport",
                             "PASS" if top["firstRowTop"] is not None and top["firstRowTop"] < height else "FAIL", [f1], "E2-04")
            assert not page.errors, page.errors
        except Exception as error:
            self.observe(f"E-{label}", "overflow", "Scenario E", label, "mouse/touch", [], {}, "-", "BLOCKED", [], "E2-06",
                         note=f"{type(error).__name__}: {error}"[:400])
        finally:
            self.finish(name, context, page)


def main():
    for folder in (SHOTS, VIDEOS):
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="p13-ui2a-") as temp:
        root = Path(temp)
        paths = {"broken": root / "missing.sqlite"}
        for name, data in {"long": long_records(60), "long2": long_records(61)}.items():
            paths[name] = root / f"{name}.sqlite"
            build_registry(paths[name], data, generation_id=f"gen-{name}", root_id="synthetic")
        store = _SwitchStore(paths)
        server = make_server(0, provider="registry", registry_store=store)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(slow_mo=300)   # every action slowed by 300 ms so recordings are watchable
                env = {"playwright": importlib.metadata.version("playwright"), "chromium": browser.version,
                       "python": platform.python_version(), "os": f"{platform.system()} {platform.release()}",
                       "device_scale_factor": 1, "color_scheme": "browser default (light)", "headless": True,
                       "video": "Playwright context recording, WebM (VP8), viewport size", "slow_mo_ms": 300}
                run = Run(browser, base, store, env)
                run.scenario_a(390, 844, touch=True)
                run.scenario_a(900, 900, touch=False)
                run.scenario_b()
                run.scenario_c("mouse")
                run.scenario_c("keyboard")
                run.scenario_d503("mouse")
                run.scenario_d503("keyboard")
                run.scenario_d409("mouse")
                run.scenario_d409("keyboard")
                for width, height in ((1500, 900), (1180, 820), (900, 900), (390, 844)):
                    run.scenario_e(width, height)
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
    shutil.rmtree(VIDEOS / "_raw", ignore_errors=True)
    shots = sorted(SHOTS.glob("*.png"))
    source = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    counts = {k: sum(o["result"] == k for o in run.observations) for k in ("PASS", "FAIL", "BLOCKED")}
    matrix = {
        "pack": "P13.UI.2-A interaction evidence", "evidence_only": True,
        "source_p13_branch": "codex/p13-registry-browser", "source_p13_sha": source,
        "captured_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "environment": env,
        "server": "toolvault.backend.read_api.make_server(provider='registry'), 127.0.0.1, test-only switchable store",
        "data": {"long": "60 synthetic families: names up to 120 chars, one 66-char unbroken word, 512-char summaries, "
                         "6 long category ids on family-014, 21 family evidence with 512-char claims on family-000, 2 packages on family-000",
                 "long2": "same with 61 families (new revision, used to trigger HTTP 409)",
                 "broken": "missing Registry file -> HTTP 503"},
        "registry_semantics": "Statuses are the Registry values; no VERIFIED family (requires runtime claim); package count is registered versions only",
        "reproduce": "PYTHONDONTWRITEBYTECODE=1 python3 handoffs/p13-ui2a-interaction-evidence/capture_interactions.py",
        "counts": counts, "observations": run.observations, "recordings": run.videos,
        "screenshots": [{"file": f"screenshots/{p.name}", "sha256": sha256(p)} for p in shots],
    }
    (HERE / "interaction-matrix.json").write_text(json.dumps(matrix, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("counts:", counts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
