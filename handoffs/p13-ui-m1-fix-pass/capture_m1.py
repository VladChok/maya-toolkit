"""P13 M1 fix-pass evidence: the 53 UI2-A observation checks re-run on the M1 code, plus M1 acceptance checks.

Part 1 (UI2-A replay) keeps every UI2-A check id and pass criterion. Three steps are adapted because M1
changed the controls on purpose (each is recorded in the observation note):
  A2/A4  when a visible return control exists it is activated (one action) instead of wheel scrolling back;
  D1     the 503 explanation is read from its single document-level location (R1.5);
  D2/D3  the single primary recovery action "Retry Registry" (#reload) is activated (R1.5).
Part 2 adds the M1 acceptance checks from the UI2-B specification (R0.1-R2.3, 899/900/901 px).

Drives the M1 page in Playwright Chromium against the real C.2 server in
Registry mode with synthetic Registry v1 files. Every scenario runs in its own browser context with
a video recording; key frames are saved as PNG; DOM geometry, scroll position and the focused element
are logged before and after each action. Each observation gets PASS / FAIL / BLOCKED by a criterion
defined here, before the run.

Usage (repository root):  PYTHONDONTWRITEBYTECODE=1 python3 handoffs/p13-ui-m1-fix-pass/capture_m1.py
Writes screenshots/, recordings/ and m1-matrix.json next to this file.
"""
import hashlib
import importlib.metadata
import json
import platform
import re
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
from tests.test_toolvault_registry_catalog_adapter import records  # noqa: E402

SHOTS, VIDEOS = HERE / "screenshots", HERE / "recordings"
T = 8000
WHEEL = 600  # px per scroll action
# Same long catalog as UI2-A, plus R0.2 long Inspector fields on family-003 (shared with the M1 browser tests).
from tests.test_toolvault_registry_browser_m1 import CLIP_JS, long_records  # noqa: E402


def capture_records(families=60):
    """long_records plus 25 evidence records on family-007 (20 -> 25: several records in one append, R2.2)."""
    data = long_records(families)
    for index in range(25):
        data["evidence"].append({"evidence_id": f"ev-multi-{index:03d}", "subject_type": "family", "subject_id": "family-007",
                                 "grade": "reported_test", "claim": f"Synthetic multi-page record {index + 1}",
                                 "local_ref_id": "private-evidence", "limitations": ["No runtime"],
                                 "recorded_at": "2026-04-01", "provenance_id": "prov"})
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

            back_controls = page.locator("button:visible", has_text=re.compile("back to|return to", re.I)).count()
            return_scrolls = 0
            if back_controls:   # M1 adaptation: one activation of the visible return control
                page.mouse.wheel(0, 2 * WHEEL)            # read further into the Inspector first
                page.wait_for_timeout(200)
                control = page.locator("#inspector-back")
                (control.tap() if touch else control.click())
                page.wait_for_timeout(300)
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
                         "PASS" if low_effort else "FAIL", [f3], "E2-03",
                         note="M1 adaptation: the visible return control is activated (one action); detector matches 'back to'.")
            self.observe(f"A3-{label}", "navigation", "Selection preserved after returning", label, method,
                         ["After A2, read aria-selected in the catalog"], {"selected": returned["selected"]},
                         "family-020 still selected", "PASS" if returned["selected"] == "family-020" else "FAIL", [f3], "E2-03")
            preserved = abs(returned["scrollY"] - before["scrollY"]) <= 60
            self.observe(f"A4-{label}", "navigation", "Catalog scroll position restored on return", label, method,
                         ["Compare page scroll before selection (A1) with scroll after manual return (A2)"],
                         {"scrollBeforeSelect": before["scrollY"], "scrollAfterReturn": returned["scrollY"],
                          "note": "page scrollY before selection vs after return; wheel steps used only when no return control exists"},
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
            expect(page.locator("#registry-status")).to_contain_text("HTTP 503", timeout=T)   # M1: R1.5 location
            expect(page.locator("#category-state")).to_have_text("Categories unavailable.", timeout=T)
            body = page.inner_text("body")
            repeats = body.count("HTTP 503 · catalog_unavailable")
            f1 = self.shot(page, f"D-503-{method}-1-unavailable")
            self.observe(f"D1-{method}", "recovery", "HTTP 503 explained once", "1500x900", method,
                         ["Open with the Registry file missing"], {"occurrencesOf_HTTP503_detail": repeats,
                                                                   "statusBar": page.inner_text("#registry-status"),
                                                                   "rows": page.locator("#catalog-list button").count()},
                         "One detailed explanation plus one retry action", "PASS" if repeats == 1 else "FAIL", [f1], "E2-07",
                         note="M1 adaptation: waits for the explanation in the document-level block instead of #catalog-state.")
            self.store.mode = "long"
            before = self.state(page)
            if method == "mouse":   # M1 adaptation: the single primary action of R1.5
                page.locator("#reload").click()
            else:
                page.locator("#search").click()
                presses = 0
                while self.state(page)["focused"] != "button#reload":
                    page.keyboard.press("Shift+Tab"); presses += 1
                    if presses > 20:
                        raise RuntimeError("Retry Registry not reachable by Shift+Tab")
                page.keyboard.press("Enter")
            expect(page.locator("#catalog-state")).to_contain_text("families shown", timeout=T)
            expect(page.locator("#registry-status")).to_contain_text("Registry revision", timeout=T)
            page.wait_for_timeout(300)
            after = self.state(page)
            f2 = self.shot(page, f"D-503-{method}-2-after-retry")
            fixture_requests = [r for r in page.requests if "fixture" in r or r.endswith("/app.js")]
            self.observe(f"D2-{method}", "recovery", "Retry restores catalog, categories and status bar without fixture data", "1500x900", method,
                         ["Server switched to the long Registry", "Activate 'Retry Registry' (M1 adaptation: was 'Retry loading the catalog')"],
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


# =================================================================== Part 2: M1 acceptance checks
ACTIVE_JS = """() => { const a = document.activeElement;
  return a === document.body ? 'body' : (a.id || a.dataset.familyId || ('evidence-' + a.dataset.index)); }"""
ROW_TOP_JS = "(el) => el.getBoundingClientRect().top"


def _rgb(text):
    """Parse 'rgb(a, b, c)' or 'color(srgb r g b)' into 0..1 floats."""
    numbers = [float(x) for x in re.findall(r"[\d.]+", text)]
    if text.startswith("color("):
        return numbers[:3]
    return [n / 255 for n in numbers[:3]]


def contrast(a, b):
    def lum(c):
        c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    la, lb = sorted((lum(_rgb(a)), lum(_rgb(b))), reverse=True)
    return round((la + 0.05) / (lb + 0.05), 2)


class M1Run(Run):
    def m(self, oid, area, title, viewport, method, steps, measurements, expected, ok, evidence, req, note=""):
        self.observe(oid, area, title, viewport, method, steps, measurements, expected,
                     "PASS" if ok else "FAIL", evidence, req, note)

    def blocked(self, oid, area, title, viewport, method, req, error):
        self.observe(oid, area, title, viewport, method, [], {}, "-", "BLOCKED", [], req,
                     note=f"{type(error).__name__}: {error}"[:400])

    def active(self, page):
        return page.evaluate(ACTIVE_JS)

    def row(self, page, family_id):
        return page.locator(f'#catalog-list button[data-family-id="{family_id}"]')

    def load_all(self, page):
        page.locator("#catalog-more").click()
        expect(page.locator("#catalog-state")).to_have_text("60 families shown.", timeout=T)

    # ---------------------------------------------------------- R0.1 / R0.2 containment, incl. 899/900/901
    def r0(self, width, height):
        label = f"{width}x{height}"
        name = f"M-R0-containment-{label}"
        touch = width <= 390
        context, page = self.context(name, width, height, touch)
        try:
            self.open(page)
            self.load_all(page)
            catalog = page.evaluate(CLIP_JS)
            row = self.row(page, "family-003")
            row.scroll_into_view_if_needed()
            chips = row.evaluate("""(el) => { const r = el.getBoundingClientRect();
                return [...el.querySelectorAll('.status-chip')].map((c) => { const b = c.getBoundingClientRect();
                  return { text: c.textContent, right: Math.round(b.right), rowRight: Math.round(r.right), inside: b.right <= r.right + 1 }; }); }""")
            f1 = self.shot(page, f"M-R0-{label}-1-unbroken-row")
            self.m(f"R0.1-{label}", "containment", "All 60 rows: names, categories, both statuses, counts fit row and pane",
                   label, "touch" if touch else "mouse",
                   ["Open long catalog", "Load the second page (60 rows)", "Scan descendants of every row and pane, and the viewport"],
                   {"catalog": catalog, "family003Chips": chips},
                   "0 paneClipped, 0 row overflow, 0 offscreen-x, no pane horizontal scroll; full Verification chip inside the row",
                   not (catalog["paneClipped"] or catalog["rowClipped"] or catalog["offscreen"] or catalog["paneScroll"])
                   and catalog["scrollWidth"] <= catalog["clientWidth"] and all(c["inside"] for c in chips)
                   and chips[1]["text"] == "Verification: Reported · REPORTED", [f1], "R0.1")
            (row.tap() if touch else row.click())
            expect(page.locator("#inspector")).to_contain_text("Registered package versions (1)", timeout=T)
            page.locator("#inspector .family-title").scroll_into_view_if_needed()
            frames, scans = [], []
            for step in range(12):                       # Inspector from the title down to the unavailable fields
                page.wait_for_timeout(120)
                scans.append(page.evaluate(CLIP_JS))
                if width in (1180, 390) or step == 0:
                    frames.append(self.shot(page, f"M-R0-{label}-2-inspector-{step + 1:02d}"))
                bottom = page.locator("#inspector dl.meta").last.evaluate("(el) => el.getBoundingClientRect().bottom")
                if bottom <= height:
                    break
                page.mouse.wheel(0, height - 120)
            text = page.inner_text("#inspector")
            tokens = {"packageId": "pkg-" + "x" * 60 in text, "claimValue": "NoSpaceTokenForInspectorWrapping" in text,
                      "unavailableFields": text.count("Unavailable in Registry mode") == 5}
            bad = [s for s in scans if s["paneClipped"] or s["offscreen"] or s["paneScroll"]]
            self.m(f"R0.2-{label}", "containment", "Inspector long fields readable, wrapped, reachable by vertical scroll",
                   label, "touch" if touch else "mouse",
                   ["Select family-003 (long unbroken summary, categories, package id/label, claim, evidence)",
                    "Scroll the Inspector top to bottom in viewport steps, scanning each step"],
                   {"steps": len(scans), "failingSteps": bad[:2], "tokensPresent": tokens},
                   "Every step: 0 paneClipped, 0 offscreen-x, no pane horizontal scroll; long values present in full",
                   not bad and all(tokens.values()), frames, "R0.2")
            assert not page.errors, page.errors
        except Exception as error:
            self.blocked(f"R0-{label}", "containment", "Containment scenario", label, "mouse/touch", "R0.1/R0.2", error)
        finally:
            self.finish(name, context, page)

    def breakpoint(self):
        for width in (899, 900, 901):
            label = f"{width}x900"
            context, page = self.context(f"M-breakpoint-{label}", width, 900)
            try:
                self.open(page)
                cat = page.locator(".catalog-pane").bounding_box()
                ins = page.locator(".inspector-pane").bounding_box()
                stacked = ins["y"] > cat["y"] + 10
                back = page.is_visible("#inspector-back")
                self.row(page, "family-001").click()
                expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
                page.wait_for_timeout(200)
                focus = self.active(page)
                frame = self.shot(page, f"M-BP-{label}-after-select")
                expected_stacked = width <= 900
                self.m(f"BP-{width}", "breakpoint", "CSS layout, Back control and JS focus agree at the breakpoint", label, "mouse",
                       ["Open", "Read layout and Back visibility", "Select family-001", "Read focus"],
                       {"stacked": stacked, "backVisible": back, "focusAfterSelect": focus},
                       "≤900: stacked + Back + focus on Inspector heading; 901: two columns, no Back, focus stays on the row",
                       stacked == expected_stacked and back == expected_stacked
                       and focus == ("inspector-title" if expected_stacked else "family-001"), [frame], "§5")
                assert not page.errors, page.errors
            except Exception as error:
                self.blocked(f"BP-{width}", "breakpoint", "Breakpoint", label, "mouse", "§5", error)
            finally:
                self.finish(f"M-breakpoint-{label}", context, page)

    # ---------------------------------------------------------- R1.1 / R1.2 return and anchor
    def r1_return(self, width, height, touch):
        label = f"{width}x{height}"
        name = f"M-R1-return-{label}"
        method = "touch (tap)" if touch else "mouse"
        context, page = self.context(name, width, height, touch)
        try:
            self.open(page)
            page.locator("#catalog-more").click()
            expect(page.locator("#catalog-state")).to_have_text("60 families shown.", timeout=T)
            target = self.row(page, "family-020")
            target.scroll_into_view_if_needed()
            page.mouse.wheel(0, 150)
            page.wait_for_timeout(200)
            before_top = target.evaluate(ROW_TOP_JS)
            before = self.state(page)
            f1 = self.shot(page, f"M-R1-{label}-1-before-select")
            (target.tap() if touch else target.click())
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            page.wait_for_timeout(300)
            title_top = page.locator(".inspector-pane").evaluate(ROW_TOP_JS)
            back = page.locator("#inspector-back")
            entry = {"inspectorPaneTop": round(title_top), "backVisible": back.is_visible(), "backLabel": back.inner_text(),
                     "focused": self.active(page), "state": self.state(page)}
            f2 = self.shot(page, f"M-R1-{label}-2-after-select")
            self.m(f"R1.1-entry-{label}", "return", "After selection the Inspector heading and Back are visible without scrolling",
                   label, method, ["60 rows loaded", "Scroll family-020 into view", "Select it"], entry,
                   "Inspector pane top at the 16 px inset (±4); Back visible; focus on the Inspector heading",
                   abs(title_top - 16) <= 4 and entry["backVisible"] and entry["focused"] == "inspector-title"
                   and entry["backLabel"] == "Back to selected family", [f1, f2], "R1.1")
            page.mouse.wheel(0, 3 * WHEEL)
            page.wait_for_timeout(300)
            deep = {"scrollY": page.evaluate("scrollY"), "backTop": round(back.bounding_box()["y"]), "backVisible": back.is_visible()}
            f3 = self.shot(page, f"M-R1-{label}-3-deep-in-inspector")
            requests = len(page.requests)
            (back.tap() if touch else back.click())
            page.wait_for_timeout(300)
            after_top = target.evaluate(ROW_TOP_JS)
            result = {"deep": deep, "requestsDuringBack": len(page.requests) - requests, "focused": self.active(page),
                      "selected": target.get_attribute("aria-selected"),
                      "selectedCount": page.locator('#catalog-list button[aria-selected="true"]').count(),
                      "rowTopBefore": round(before_top, 1), "rowTopAfter": round(after_top, 1),
                      "scrollBefore": before["scrollY"], "scrollAfter": page.evaluate("Math.round(scrollY)"),
                      "catalogState": page.inner_text("#catalog-state")}
            f4 = self.shot(page, f"M-R1-{label}-4-after-back")
            self.m(f"R1.1-back-{label}", "return", "One action returns to the selected row from deep in the Inspector",
                   label, method, [f"Scroll {3 * WHEEL}px into the Inspector", "Back is still visible (sticky)", "Activate Back once"],
                   result, "0 wheel steps, 0 requests; focus on family-020 option; aria-selected=true (only one); 60 rows kept",
                   deep["backVisible"] and deep["backTop"] >= 0 and result["requestsDuringBack"] == 0
                   and result["focused"] == "family-020" and result["selected"] == "true" and result["selectedCount"] == 1
                   and result["catalogState"] == "60 families shown.", [f3, f4], "R1.1")
            self.m(f"R1.2-anchor-{label}", "return", "Row anchor restored within ±4 px of its offset before selection",
                   label, method, ["Compare family-020 viewport top before selection and after Back"],
                   {"before": result["rowTopBefore"], "after": result["rowTopAfter"]},
                   "|after − before| ≤ 4 CSS px", abs(after_top - before_top) <= 4, [f1, f4], "R1.2")
            assert not page.errors, page.errors
        except Exception as error:
            self.blocked(f"R1-{label}", "return", "Return scenario", label, method, "R1.1/R1.2", error)
        finally:
            self.finish(name, context, page)

    def r1_variants(self):
        name = "M-R1-variants-390x844"
        context, page = self.context(name, 390, 844, touch=True)
        req = "R1.2"
        try:
            self.open(page)
            # (0) origin row only partly visible: R1.1 (fully visible) takes precedence over the exact offset
            row = self.row(page, "family-000")
            partial = row.evaluate("(el) => { const r = el.getBoundingClientRect(); return [r.top, r.bottom]; }")
            row.tap()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            page.locator("#inspector-back").tap()
            page.wait_for_timeout(200)
            box = row.bounding_box()
            self.m("R1.2-partial-origin", "return", "Origin row only partly visible: returned row is fully visible", "390x844", "touch",
                   ["Open; family-000 is cut by the viewport bottom", "Select it", "Back"],
                   {"originTopBottom": [round(v, 1) for v in partial], "returnedTop": round(box["y"], 1),
                    "returnedBottom": round(box["y"] + box["height"], 1), "focused": self.active(page)},
                   "Row fully inside the viewport (R1.1); the ±4 px offset rule is applied only to fully visible origins",
                   partial[1] > 844 and box["y"] >= 0 and box["y"] + box["height"] <= 844 and self.active(page) == "family-000",
                   [self.shot(page, "M-R1v-0-partial-origin-back")], req,
                   note="Interpretation for Friday: R1.1 'fully visible if it fits' vs R1.2 '±4 px' conflict only for partly visible origins.")
            # (a) after evidence pagination (origin row fully visible)
            page.mouse.wheel(0, 300)
            page.wait_for_timeout(200)
            top0 = row.evaluate(ROW_TOP_JS)
            row.tap()
            expect(page.locator("#evidence-more")).to_have_text("Load more evidence (20 of 21 shown)", timeout=T)
            page.locator("#evidence-more").tap()
            expect(page.locator("#inspector")).to_contain_text("21 of 21 family evidence records shown", timeout=T)
            page.locator("#inspector-back").tap()
            page.wait_for_timeout(200)
            top1 = row.evaluate(ROW_TOP_JS)
            f1 = self.shot(page, "M-R1v-a-after-evidence-pagination-back")
            self.m("R1.2-evidence-pagination", "return", "Anchor restored after Inspector evidence pagination", "390x844", "touch",
                   ["Select family-000", "Load more evidence (Inspector grows)", "Back"], {"before": round(top0, 1), "after": round(top1, 1),
                   "focused": self.active(page)}, "±4 px; focus on family-000", abs(top1 - top0) <= 4 and self.active(page) == "family-000", [f1], req)
            # (b) filter change removes the row
            self.row(page, "family-020").scroll_into_view_if_needed()
            self.row(page, "family-020").tap()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            page.fill("#search", "Tool 001")
            expect(page.locator("#catalog-state")).to_have_text("1 family shown.", timeout=T)
            label = page.inner_text("#inspector-back")
            page.locator("#inspector-back").tap()
            page.wait_for_timeout(200)
            announce = page.inner_text("#announcer")
            f2 = self.shot(page, "M-R1v-b-row-gone-back")
            self.m("R1.2-row-gone", "return", "Back when the origin row is not in the current list", "390x844", "touch",
                   ["Select family-020", "Search 'Tool 001' (row leaves the list)", "Back"],
                   {"backLabel": label, "focused": self.active(page), "announcement": announce},
                   "Label 'Back to Catalog'; focus on Catalog results; announces the missing family; no replacement family",
                   label == "Back to Catalog" and self.active(page) == "catalog-state"
                   and announce == "The previous family is not in the current list.", [f2], req)
            # (c) filter cleared: row back, old pixels not reused
            page.fill("#search", "")
            expect(page.locator("#catalog-state")).to_have_text("30 families shown · more are available.", timeout=T)
            page.locator("#inspector-back").tap()
            page.wait_for_timeout(200)
            top = self.row(page, "family-020").evaluate(ROW_TOP_JS)
            f3 = self.shot(page, "M-R1v-c-after-filter-change-back")
            self.m("R1.2-filter-change", "return", "After a filter change the row is re-anchored at the inset", "390x844", "touch",
                   ["Clear the search", "Back"], {"rowTop": round(top, 1), "focused": self.active(page)},
                   "Row top at 16 px (±4); focus on family-020", abs(top - 16) <= 4 and self.active(page) == "family-020", [f3], req)
            # (d) new revision: explicit reload, then Back uses fresh content
            self.store.mode = "long2"
            self.row(page, "family-020").tap()           # detail against the old revision -> 409
            expect(page.locator("#registry-status")).to_contain_text("The Registry changed", timeout=T)
            page.locator("#reload").tap()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            page.locator("#inspector-back").tap()
            page.wait_for_timeout(200)
            top = self.row(page, "family-020").evaluate(ROW_TOP_JS)
            f4 = self.shot(page, "M-R1v-d-new-revision-back")
            self.m("R1.2-new-revision", "return", "After a revision change Back uses fresh content and a new anchor", "390x844", "touch",
                   ["Server switches revision", "Select family-020 → 409", "Reload", "Back"],
                   {"rowTop": round(top, 1), "focused": self.active(page), "status": page.inner_text("#registry-status")},
                   "Row top at 16 px (±4); focus on family-020; new revision shown", abs(top - 16) <= 4 and self.active(page) == "family-020", [f4], req)
            self.store.mode = "long"
            assert not page.errors, page.errors
        except Exception as error:
            self.blocked("R1.2-variants", "return", "Return variants", "390x844", "touch", req, error)
        finally:
            self.store.mode = "long"
            self.finish(name, context, page)
        # (e) resize and (f) very tall row
        name = "M-R1-resize-tall"
        context, page = self.context(name, 900, 900)
        try:
            self.open(page)
            self.row(page, "family-010").click()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(200)
            page.locator("#inspector-back").click()
            page.wait_for_timeout(200)
            box = self.row(page, "family-010").bounding_box()
            f5 = self.shot(page, "M-R1v-e-resize-back")
            self.m("R1.2-resize", "return", "After a resize the row is re-anchored and fully visible", "900→390", "mouse",
                   ["Select family-010 at 900×900", "Resize to 390×844", "Back"], {"row": box, "focused": self.active(page)},
                   "Row fully inside the viewport; focus on family-010",
                   box["y"] >= 0 and box["y"] + box["height"] <= 844 and self.active(page) == "family-010", [f5], req)
            page.set_viewport_size({"width": 390, "height": 240})
            self.row(page, "family-014").scroll_into_view_if_needed()
            row_height = self.row(page, "family-014").bounding_box()["height"]
            self.row(page, "family-014").click()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            page.locator("#inspector-back").click()
            page.wait_for_timeout(200)
            top = self.row(page, "family-014").evaluate(ROW_TOP_JS)
            f6 = self.shot(page, "M-R1v-f-tall-row-back")
            self.m("R1.2-tall-row", "return", "A row taller than the viewport is aligned at the inset", "390x240", "mouse",
                   ["Viewport 390×240", "Select family-014 (6 long categories)", "Back"],
                   {"rowHeight": round(row_height), "rowTop": round(top, 1), "focused": self.active(page)},
                   "Row taller than the viewport; its top at 16 px (±4)",
                   row_height > 240 - 16 and abs(top - 16) <= 4 and self.active(page) == "family-014", [f6], req)
            assert not page.errors, page.errors
        except Exception as error:
            self.blocked("R1.2-resize-tall", "return", "Resize / tall row", "390", "mouse", req, error)
        finally:
            self.finish(name, context, page)

    # ---------------------------------------------------------- R1.3 states, light and dark
    def r13(self, scheme):
        name = f"M-R13-states-{scheme}"
        context = self.browser.new_context(viewport={"width": 1500, "height": 900}, device_scale_factor=1,
                                           color_scheme=scheme, record_video_dir=str(VIDEOS / "_raw"),
                                           record_video_size={"width": 1500, "height": 900})
        page = context.new_page()
        page.errors, page.requests = [], []
        page.on("pageerror", lambda error: page.errors.append(str(error)))
        try:
            self.open(page)
            style = """(el) => { const s = getComputedStyle(el); return { background: s.backgroundColor, shadow: s.boxShadow,
                outline: s.outlineStyle + ' ' + s.outlineWidth, outlineColor: s.outlineColor, color: s.color,
                selected: el.getAttribute('aria-selected'), focusVisible: el.matches(':focus-visible') }; }"""
            r = lambda i: page.locator("#catalog-list button").nth(i)
            frames, states = [], {}
            page.mouse.move(0, 0)
            states["idle"] = r(1).evaluate(style)
            frames.append(self.shot(page, f"M-R13-{scheme}-1-idle"))
            r(1).hover(); page.wait_for_timeout(150)
            states["hover"] = r(1).evaluate(style)
            frames.append(self.shot(page, f"M-R13-{scheme}-2-hover", park=False))
            r(0).click(); page.mouse.move(0, 0); page.wait_for_timeout(150)
            states["selected"] = r(0).evaluate(style)
            frames.append(self.shot(page, f"M-R13-{scheme}-3-selected", park=False))
            r(1).hover(); page.wait_for_timeout(150)
            states["selectedWhileOtherHovered"] = r(0).evaluate(style)
            states["hoverWhileSelected"] = r(1).evaluate(style)
            frames.append(self.shot(page, f"M-R13-{scheme}-4-hover-other-while-selected", park=False))
            r(0).hover(); page.wait_for_timeout(150)
            states["selectedHover"] = r(0).evaluate(style)
            page.mouse.move(0, 0)
            r(0).focus(); page.keyboard.press("ArrowDown"); page.wait_for_timeout(150)
            states["focusUnselected"] = r(1).evaluate(style)
            frames.append(self.shot(page, f"M-R13-{scheme}-5-keyboard-focus-unselected"))
            page.keyboard.press("ArrowUp"); page.wait_for_timeout(150)
            states["focusSelected"] = r(0).evaluate(style)
            frames.append(self.shot(page, f"M-R13-{scheme}-6-keyboard-focus-selected"))
            surface = page.evaluate("getComputedStyle(document.querySelector('.catalog-pane')).backgroundColor")
            marker = re.search(r"(rgb\([^)]*\)|color\([^)]*\))", states["selected"]["shadow"]).group(1)
            ratios = {"markerVsSelectedBg": contrast(marker, states["selected"]["background"]),
                      "markerVsSurface": contrast(marker, surface),
                      "textOnSelected": contrast(states["selected"]["color"], states["selected"]["background"]),
                      "textOnHover": contrast(states["hover"]["color"], states["hover"]["background"]),
                      "focusOutlineVsSelectedBg": contrast(states["focusSelected"]["outlineColor"], states["selected"]["background"]),
                      "hoverVsSelectedBg": contrast(states["hover"]["background"], states["selected"]["background"])}
            one = page.locator('#catalog-list button[aria-selected="true"]').count()
            distinct = (states["hover"]["shadow"] == "none" and "inset" in states["selected"]["shadow"]
                        and states["selectedWhileOtherHovered"] == states["selected"] and "inset" in states["selectedHover"]["shadow"]
                        and states["hoverWhileSelected"]["shadow"] == "none")
            focus_ok = (states["focusUnselected"]["focusVisible"] and states["focusUnselected"]["selected"] == "false"
                        and states["focusUnselected"]["outline"].startswith("solid 3px")
                        and states["focusSelected"]["outline"].startswith("solid 3px") and "inset" in states["focusSelected"]["shadow"])
            self.m(f"R1.3-states-{scheme}", "states", "Six row states distinct; one selection; marker is a non-colour cue", "1500x900",
                   "mouse+keyboard", ["idle", "hover", "selected (pointer away)", "hover other while selected", "selected+hover",
                                      "keyboard focus unselected", "keyboard focus selected"],
                   {"states": states, "ariaSelectedCount": one},
                   "Hover has no marker; selected keeps the inset marker in every combination; arrow focus does not select; 3 px outline; one aria-selected",
                   distinct and focus_ok and one == 1, frames, "R1.3")
            self.m(f"R1.3-contrast-{scheme}", "states", "Contrast of state cues (input to token review, not token approval)", "1500x900",
                   "computed", ["Compute WCAG contrast ratios from computed colours"], ratios,
                   "Non-text cues ≥ 3:1 (marker vs surface, focus outline vs selected background); text ≥ 4.5:1",
                   ratios["markerVsSurface"] >= 3 and ratios["focusOutlineVsSelectedBg"] >= 3
                   and ratios["textOnSelected"] >= 4.5 and ratios["textOnHover"] >= 4.5, frames[2:3], "R1.3",
                   note="Palette and dark tokens remain a separate visual decision (spec R1.3); this records measured values only.")
            assert not page.errors, page.errors
        except Exception as error:
            self.blocked(f"R1.3-{scheme}", "states", "States", "1500x900", "mouse+keyboard", "R1.3", error)
        finally:
            self.finish(name, context, page)

    # ---------------------------------------------------------- R1.4 / R1.5 recovery
    def r14(self):
        name = "M-R14-recovery-variants"
        context, page = self.context(name, 1500, 900)
        req = "R1.4"
        try:
            self.open(page, "broken")
            expect(page.locator("#category-state")).to_have_text("Categories unavailable.", timeout=T)
            live = page.evaluate("""() => [...document.querySelectorAll('[aria-live], [role=status]')]
                .filter((n) => !n.hidden && /HTTP 503/.test(n.textContent)).map((n) => n.id)""")
            primary = page.locator("button:visible", has_text=re.compile("Retry|Reload")).all_inner_texts()
            snapshot = page.locator("body").aria_snapshot()
            f1 = self.shot(page, "M-R14-1-shared-503")
            self.m("R1.5-single", "recovery", "Shared 503: one explanation, one primary action, one live region with the detail",
                   "1500x900", "-", ["Open with the Registry missing"],
                   {"detailCount": page.inner_text("body").count("HTTP 503"), "visibleRecoveryButtons": primary,
                    "liveRegionsWithDetail": live, "categoryHint": page.inner_text("#category-state"),
                    "catalogState": page.inner_text("#catalog-state"), "ariaSnapshotExcerpt": snapshot[:600]},
                   "1 detail, 1 'Retry Registry', 1 live region (#registry-status)",
                   page.inner_text("body").count("HTTP 503") == 1 and primary == ["Retry Registry"] and live == ["registry-status"], [f1], "R1.5")
            page.locator("#reload").click()               # repeated 503
            page.wait_for_timeout(500)
            self.m("R1.4-repeat-503", "recovery", "Recovery fails again: the persistent Retry action keeps focus", "1500x900", "mouse",
                   ["Activate Retry Registry while the Registry is still missing"],
                   {"focused": self.active(page), "label": page.inner_text("#reload")},
                   "Focus on #reload labelled 'Retry Registry'", self.active(page) == "reload" and page.inner_text("#reload") == "Retry Registry",
                   [self.shot(page, "M-R14-2-repeat-503")], req)
            self.store.mode, self.store.delay = "long", 0.8   # interrupted / duplicate activation, user moves on
            page.locator("#reload").click()
            n = len([u for u in page.requests if "/api/v1/catalog" in u])
            page.locator("#reload").click(force=True)
            busy = page.get_attribute("#reload", "aria-disabled")
            page.focus("#search")
            expect(page.locator("#catalog-state")).to_have_text("30 families shown · more are available.", timeout=T)
            page.wait_for_timeout(300)
            self.store.delay = 0.0
            self.m("R1.4-user-moves", "recovery", "Duplicate activation ignored; focus the user chose is preserved", "1500x900", "mouse",
                   ["Retry Registry (slow)", "Activate again while busy", "Move focus to Search", "Wait for completion"],
                   {"ariaDisabledWhileBusy": busy, "extraCatalogRequests": len([u for u in page.requests if "/api/v1/catalog" in u]) - n,
                    "focused": self.active(page), "announcement": page.inner_text("#announcer")},
                   "aria-disabled while busy; 0 extra requests; focus stays on Search",
                   busy == "true" and len([u for u in page.requests if "/api/v1/catalog" in u]) == n and self.active(page) == "search",
                   [self.shot(page, "M-R14-3-user-moved-focus")], req)
            # 404 after reload, Inspector origin
            self.row(page, "family-000").click()
            expect(page.locator("#evidence-more")).to_be_visible(timeout=T)
            page.route(re.compile(r"/api/v1/tools/family-000(\?|$)"), lambda route: route.fulfill(
                status=404, content_type="application/json",
                body='{"error": {"code": "not_found", "message": "not_found", "request_id": "intercepted"}}'))
            self.store.mode = "long2"
            page.locator("#evidence-more").click()
            expect(page.locator("#inspector")).to_contain_text("discarded", timeout=T)
            onset = self.active(page)
            page.locator("#reload").click()
            expect(page.locator("#inspector")).to_contain_text("HTTP 404", timeout=T)
            page.wait_for_timeout(300)
            self.m("R1.4-404-after-reload", "recovery", "Previous family returns 404 after Reload (Inspector origin)", "1500x900", "mouse",
                   ["Select family-000", "Revision changes; Load more evidence → 409", "Reload; detail answers 404 (intercepted)"],
                   {"focusAtOnset": onset, "focused": self.active(page), "message": page.inner_text("#inspector-message"),
                    "retryVisible": page.is_visible("#inspector-retry")},
                   "Onset focus not body; after Reload focus on the detail error heading; Retry reachable; no replacement family",
                   onset != "body" and self.active(page) == "inspector-message" and page.is_visible("#inspector-retry")
                   and "Tool 000" in page.inner_text("#inspector-message"), [self.shot(page, "M-R14-4-404-after-reload")], req,
                   note="404 is an intercepted response (route); the 409 is real.")
            page.unroute(re.compile(r"/api/v1/tools/family-000(\?|$)"))
            assert not page.errors, page.errors
        except Exception as error:
            self.blocked("R1.4-variants", "recovery", "Recovery variants", "1500x900", "mouse", req, error)
        finally:
            self.store.mode, self.store.delay = "long", 0.0
            self.finish(name, context, page)
        name = "M-R14-empty"
        context, page = self.context(name, 1500, 900)
        try:
            self.open(page, "broken")
            expect(page.locator("#category-state")).to_have_text("Categories unavailable.", timeout=T)
            self.store.mode = "empty"
            page.locator("#search").focus()
            while self.active(page) != "reload":
                page.keyboard.press("Shift+Tab")
            page.keyboard.press("Enter")
            expect(page.locator("#catalog-state")).to_contain_text("No tool families are published", timeout=T)
            page.wait_for_timeout(300)
            fv = page.evaluate("document.activeElement.matches(':focus-visible')")
            self.m("R1.4-empty", "recovery", "Recovery into an empty Registry focuses the empty-state heading", "1500x900", "keyboard",
                   ["Registry missing → empty Registry", "Retry Registry by keyboard"], {"focused": self.active(page), "focusVisible": fv},
                   "Focus on #catalog-state with a visible indicator", self.active(page) == "catalog-state" and fv,
                   [self.shot(page, "M-R14-5-empty-after-retry")], req)
            assert not page.errors, page.errors
        except Exception as error:
            self.blocked("R1.4-empty", "recovery", "Empty recovery", "1500x900", "keyboard", req, error)
        finally:
            self.store.mode = "long"
            self.finish(name, context, page)

    # ---------------------------------------------------------- R2.2 evidence boundary
    def r22(self):
        name = "M-R22-evidence-variants"
        context, page = self.context(name, 1500, 900)
        req = "R2.2"
        try:
            self.open(page)
            self.row(page, "family-007").click()
            expect(page.locator("#evidence-more")).to_have_text("Load more evidence (20 of 25 shown)", timeout=T)
            page.locator("#evidence-more").click()
            expect(page.locator("#inspector")).to_contain_text("25 of 25 family evidence records shown", timeout=T)
            page.wait_for_timeout(300)
            label_at = page.evaluate("[...document.querySelectorAll('.new-evidence-label')].map((n) => n.closest('li').dataset.index)")
            result = {"labelAt": label_at, "focused": self.active(page), "announcement": page.inner_text("#announcer"),
                      "loadMoreVisible": page.is_visible("#evidence-more")}
            self.m("R2.2-multiple", "evidence", "Several records in one append: one boundary at the first new record; list exhausted",
                   "1500x900", "mouse", ["Select family-007 (25 records)", "Load more"], result,
                   "Label on index 20 only; focus on it; announcement '5 new evidence records loaded; 25 of 25 shown.'; no Load more",
                   label_at == ["20"] and result["focused"] == "evidence-20" and not result["loadMoreVisible"]
                   and result["announcement"] == "5 new evidence records loaded; 25 of 25 shown.",
                   [self.shot(page, "M-R22-1-multiple-append")], req)
            # failed continuation (intercepted 503 on the evidence route)
            self.row(page, "family-000").click()
            expect(page.locator("#evidence-more")).to_be_visible(timeout=T)
            page.route(re.compile(r"/api/v1/tools/family-000/evidence"), lambda route: route.fulfill(
                status=503, content_type="application/json",
                body='{"error": {"code": "catalog_unavailable", "message": "x", "request_id": "intercepted"}}'))
            page.locator("#evidence-more").click()
            expect(page.locator("#inspector")).to_contain_text("Evidence", timeout=T)
            expect(page.locator("#inspector-retry")).to_be_visible(timeout=T)
            failed = {"labels": page.locator(".new-evidence-label").count(), "focused": self.active(page),
                      "text": page.inner_text("#inspector")[-400:]}
            page.unroute(re.compile(r"/api/v1/tools/family-000/evidence"))
            self.m("R2.2-failed", "evidence", "Failed continuation: error and recovery shown, no boundary marker", "1500x900", "mouse",
                   ["Select family-000", "Load more → intercepted 503"], failed, "0 labels; Reload this record visible; focus not body",
                   failed["labels"] == 0 and failed["focused"] != "body", [self.shot(page, "M-R22-2-failed-continuation")], req,
                   note="503 on the evidence route is intercepted.")
            # selection change while the continuation is pending
            page.locator("#inspector-retry").click()
            expect(page.locator("#evidence-more")).to_be_visible(timeout=T)
            self.store.slow_next = 1
            page.locator("#evidence-more").click()
            self.row(page, "family-001").click()
            expect(page.locator("#inspector")).to_contain_text("Tool 001", timeout=T)
            page.wait_for_timeout(1600)
            switched = {"labels": page.locator(".new-evidence-label").count(), "title": page.inner_text("#inspector .family-title"),
                        "focused": self.active(page)}
            self.m("R2.2-selection-change", "evidence", "Selection change during a continuation: no marker on the new family",
                   "1500x900", "mouse", ["Load more (slow)", "Select family-001 before it returns"], switched,
                   "0 labels; Inspector shows Tool 001", switched["labels"] == 0 and switched["title"].startswith("Tool 001"),
                   [self.shot(page, "M-R22-3-selection-change")], req)
            assert not page.errors, page.errors
        except Exception as error:
            self.blocked("R2.2-variants", "evidence", "Evidence variants", "1500x900", "mouse", req, error)
        finally:
            self.store.slow_next = 0
            self.finish(name, context, page)

    # ---------------------------------------------------------- R2.3 badge, incl. 200 % zoom equivalents
    def r23(self):
        req = "R2.3"
        for width, height, zoom in ((1500, 900, ""), (1180, 820, ""), (900, 900, ""), (390, 844, ""),
                                    (750, 450, "1500@200%"), (450, 450, "900@200%"), (195, 422, "390@200%")):
            label = f"{width}x{height}"
            context, page = self.context(f"M-R23-badge-{label}", width, height, width <= 390)
            try:
                self.open(page)
                g = page.evaluate("""() => { const b = document.querySelector('.readonly-badge').getBoundingClientRect();
                    const t = document.querySelector('.site-header > div').getBoundingClientRect();
                    const s = getComputedStyle(document.querySelector('.readonly-badge'));
                    return { badge: [Math.round(b.left), Math.round(b.top), Math.round(b.width), Math.round(b.height)],
                             title: [Math.round(t.left), Math.round(t.top), Math.round(t.width), Math.round(t.height)],
                             radius: parseFloat(s.borderTopLeftRadius), fontSize: s.fontSize, vw: document.documentElement.clientWidth,
                             overlap: !(b.left >= t.right || b.top >= t.bottom || t.left >= b.right || t.top >= b.bottom),
                             ownRow: b.top >= t.bottom - 1, offscreen: b.right > document.documentElement.clientWidth + 1 || b.left < -1 }; }""")
                text = page.inner_text(".readonly-badge")
                frame = self.shot(page, f"M-R23-{label}-header")
                ok = (not g["overlap"] and not g["offscreen"] and g["fontSize"] == "13.6px"
                      and text == "Read-only · no Maya connection · nothing is installed or run"
                      and (g["radius"] < 20 if width <= 900 else True) and (g["ownRow"] if width <= 640 else True))
                self.m(f"R2.3-{label}" + (f"-{zoom}" if zoom else ""), "badge", "Read-only badge coherent: no overlap, no offscreen text",
                       label + (f" ({zoom} equivalent)" if zoom else ""), "-", ["Open", "Measure badge and title block"], {**g, "text": text},
                       "No overlap/offscreen; text and size unchanged; ≤900 rectangular; ≤640 own row under the title",
                       ok, [frame], req, note=("Zoom emulated by the equivalent CSS viewport; browser zoom itself not driven." if zoom else ""))
                assert not page.errors, page.errors
            except Exception as error:
                self.blocked(f"R2.3-{label}", "badge", "Badge", label, "-", req, error)
            finally:
                self.finish(f"M-R23-badge-{label}", context, page)

    def not_available(self):
        for oid, title, req, status, reason in (
            ("X-swipe", "Real touch swipe and momentum scrolling", "R1.1", "BLOCKED",
             "Headless Chromium has no real swipe; touch emulation covers tap only, scrolling used the wheel."),
            ("X-screen-reader", "Screen-reader announcement of recovery and evidence messages", "R1.5/R2.2", "BLOCKED",
             "No screen reader in this environment; live regions were checked in the DOM/ARIA snapshot only."),
            ("X-other-browsers", "Firefox, Safari, Windows Edge", "§7", "NOT RUN", "Out of scope of this run; Chromium 141 only."),
            ("X-real-zoom", "Browser zoom 200 % (not viewport emulation)", "R2.3", "NOT RUN",
             "Only equivalent CSS viewports were measured."),
        ):
            self.observations.append({"id": oid, "area": "limits", "title": title, "viewport": "-", "input": "-", "steps": [],
                                      "measurements": {}, "expected": "-", "result": status, "evidence": [], "e2_ref": req,
                                      "note": reason, "part": "m1"})
            print(f"{status:8} {oid} {title}")


def main():
    for folder in (SHOTS, VIDEOS):
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="p13-m1-") as temp:
        root = Path(temp)
        paths = {"broken": root / "missing.sqlite"}
        for name, data in {"long": capture_records(60), "long2": capture_records(61), "empty": records(0)}.items():
            paths[name] = root / f"{name}.sqlite"
            build_registry(paths[name], data, generation_id=f"gen-{name}", root_id="synthetic")
        store = _SwitchStore(paths)
        server = make_server(0, provider="registry", registry_store=store)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(slow_mo=150)   # actions slowed so recordings are watchable
                env = {"playwright": importlib.metadata.version("playwright"), "chromium": browser.version,
                       "python": platform.python_version(), "os": f"{platform.system()} {platform.release()}",
                       "device_scale_factor": 1, "color_scheme": "light (R1.3 also dark)", "headless": True,
                       "video": "Playwright context recording, WebM (VP8), viewport size", "slow_mo_ms": 150}
                run = M1Run(browser, base, store, env)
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
                for item in run.observations:
                    item["part"] = "ui2a-replay"
                replay = len(run.observations)
                for width, height in ((1500, 900), (1180, 820), (901, 900), (900, 900), (899, 900), (390, 844)):
                    run.r0(width, height)
                run.breakpoint()
                run.r1_return(390, 844, touch=True)
                run.r1_return(900, 900, touch=False)
                run.r1_variants()
                run.r13("light")
                run.r13("dark")
                run.r14()
                run.r22()
                run.r23()
                for item in run.observations[replay:]:
                    item.setdefault("part", "m1")
                run.not_available()
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
    shutil.rmtree(VIDEOS / "_raw", ignore_errors=True)
    shots = sorted(SHOTS.glob("*.png"))
    source = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--", "toolvault", "tests"],
                           capture_output=True, text=True).stdout.strip()
    statuses = ("PASS", "FAIL", "BLOCKED", "NOT RUN")
    count = lambda part: {k: sum(o["result"] == k and o["part"] == part for o in run.observations) for k in statuses}
    matrix = {
        "pack": "P13 M1 fix pass — UI2-A replay and M1 acceptance", "baseline": "d647a5b5557f291086f5d7dfd941bec0f440fe43",
        "source_head": source, "product_files_uncommitted": bool(dirty),
        "captured_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "environment": env,
        "server": "toolvault.backend.read_api.make_server(provider='registry'), 127.0.0.1, test-only switchable store",
        "data": {"long": "UI2-A long catalog (60 families, 120-char names, 66-char unbroken word, 512-char summaries, 6 long "
                         "category ids, 21 evidence on family-000, 2 packages) + R0.2 long Inspector fields on family-003 "
                         "+ 25 evidence on family-007",
                 "long2": "same with 61 families (new revision, used to trigger HTTP 409)",
                 "empty": "Registry with no families", "broken": "missing Registry file -> HTTP 503"},
        "registry_semantics": "Statuses are the Registry values; no VERIFIED family (requires runtime claim); package count is registered versions only",
        "reproduce": "PYTHONDONTWRITEBYTECODE=1 python3 handoffs/p13-ui-m1-fix-pass/capture_m1.py",
        "counts": {"ui2a_replay": count("ui2a-replay"), "m1": count("m1")},
        "observations": run.observations, "recordings": run.videos,
        "screenshots": [{"file": f"screenshots/{p.name}", "sha256": sha256(p)} for p in shots],
    }
    (HERE / "m1-matrix.json").write_text(json.dumps(matrix, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("counts:", matrix["counts"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
