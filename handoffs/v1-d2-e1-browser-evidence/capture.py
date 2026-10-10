"""TOOLVAULT V1-D2.E1 - browser evidence for the V1-D2 Graphite standalone prototype (EVIDENCE ONLY, TAKE=0).

Opens the unchanged handoffs/v1-d2-visual-prototype/standalone.html (source d437ea7) from file:// in
Playwright Chromium. No server, Registry API, user tools or Maya runtime. The file's SHA-256 is checked
before and after the run. Screens, interactions and geometry are recorded; every check gets
PASS / FAIL / BLOCKED / NOT RUN with expected and actual values. Nothing is fixed.

Groups
  S01-S10  required screens on each of the six viewports (PNG + geometry)
  G1-G7    geometry checks per viewport, aggregated over that viewport's screens
  I01-I10  interaction checks (WebM recordings)
  S07X     SUPPLEMENTARY: long versions/claims do not exist in the prototype fixture; this group mutates the
           in-memory copy of the synthetic data in the running page (the file is unchanged) and is counted separately.

Usage (repository root):  PYTHONDONTWRITEBYTECODE=1 python3 handoffs/v1-d2-e1-browser-evidence/capture.py
"""
import hashlib
import importlib.metadata
import json
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SOURCE = REPO / "handoffs" / "v1-d2-visual-prototype" / "standalone.html"
SOURCE_COMMIT = "d437ea71ff50130defd9de23f0d6cdfe21f19850"
SHOTS, VIDEOS = HERE / "screenshots", HERE / "recordings"
URL = SOURCE.as_uri()
T = 5000
VIEWPORTS = [(1500, 900), (1180, 820), (901, 900), (900, 900), (899, 900), (390, 844)]
LOW = [(1180, 600), (1500, 640)]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


GEO_JS = r"""() => {
  const vw = document.documentElement.clientWidth, vh = innerHeight;
  const name = (el) => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') +
    (typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\s+/).join('.') : '');
  const shown = (el) => { const s = getComputedStyle(el); const r = el.getBoundingClientRect();
    return s.display !== 'none' && s.visibility !== 'hidden' && r.width > 0 && r.height > 0; };
  const helper = (el) => el.closest('.sr, .skip');            // intentionally hidden a11y helpers, reported separately
  const offscreen = [], clipped = [];
  for (const el of document.querySelectorAll('body *')) {
    if (helper(el) || !shown(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.right > vw + 1 || r.left < -1) offscreen.push({ el: name(el), left: Math.round(r.left), right: Math.round(r.right) });
    for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
      const s = getComputedStyle(a);
      if (s.overflowX !== 'visible') {
        const ar = a.getBoundingClientRect(), left = ar.left + a.clientLeft, right = left + a.clientWidth;
        if (r.right > right + 1 || r.left < left - 1)
          clipped.push({ el: name(el), by: name(a), overBy: Math.round(Math.max(r.right - right, left - r.left)), text: (el.textContent || '').trim().slice(0, 50) });
        break;
      }
    }
  }
  // Inventory / Verification: label and value inside their card and horizontally inside the viewport
  const statuses = [];
  for (const b of document.querySelectorAll('.status b')) {
    if (!shown(b)) continue;
    const r = b.getBoundingClientRect(), box = (b.closest('.card') || b.closest('#inspector')).getBoundingClientRect();
    statuses.push({ label: b.previousElementSibling ? b.previousElementSibling.textContent : '', value: b.textContent,
      inside: r.left >= box.left - 1 && r.right <= box.right + 1 && r.right <= vw + 1, scrollFits: b.scrollWidth <= b.clientWidth + 1 });
  }
  // names and summaries wrap inside their card / pane
  const texts = [];
  for (const t of document.querySelectorAll('.card h3, .card .purpose, #detail-heading, .detail-top p')) {
    if (!shown(t)) continue;
    const r = t.getBoundingClientRect(), box = (t.closest('.card') || t.closest('#inspector')).getBoundingClientRect();
    texts.push({ el: name(t), text: t.textContent.slice(0, 40), lines: Math.round(r.height / parseFloat(getComputedStyle(t).lineHeight || 20)),
      inside: r.left >= box.left - 1 && r.right <= box.right + 1, scrollFits: t.scrollWidth <= t.clientWidth + 1 });
  }
  // interactive targets: size, overlap, covered
  const targets = [...document.querySelectorAll('button, a[href], input, select, [tabindex]:not([tabindex="-1"])')]
    .filter((el) => !helper(el) && shown(el));
  const small44 = [], small24 = [], covered = [], overlaps = [];
  const clipOf = (el) => { let c = { top: 0, left: 0, bottom: vh, right: vw };
    for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
      const s = getComputedStyle(a);
      if (s.overflowY !== 'visible' || s.overflowX !== 'visible') { const ar = a.getBoundingClientRect();
        c = { top: Math.max(c.top, ar.top), left: Math.max(c.left, ar.left), bottom: Math.min(c.bottom, ar.bottom), right: Math.min(c.right, ar.right) }; } }
    return c; };
  // overlap is judged on the visible part of each target (a card scrolled under a pane edge is not visible there)
  const rects = targets.map((el) => { const r = el.getBoundingClientRect(), c = clipOf(el);
    return { left: Math.max(r.left, c.left), right: Math.min(r.right, c.right), top: Math.max(r.top, c.top), bottom: Math.min(r.bottom, c.bottom) }; });
  targets.forEach((el, i) => {
    const r = el.getBoundingClientRect();
    if (r.width < 44 || r.height < 44) small44.push({ el: name(el), text: (el.textContent || el.value || '').trim().slice(0, 30), w: Math.round(r.width), h: Math.round(r.height) });
    if (r.width < 24 || r.height < 24) small24.push({ el: name(el), w: Math.round(r.width), h: Math.round(r.height) });
    let clip = { top: 0, left: 0, bottom: vh, right: vw };
    for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
      const s = getComputedStyle(a);
      if (s.overflowY !== 'visible' || s.overflowX !== 'visible') { const ar = a.getBoundingClientRect();
        clip = { top: Math.max(clip.top, ar.top), left: Math.max(clip.left, ar.left), bottom: Math.min(clip.bottom, ar.bottom), right: Math.min(clip.right, ar.right) }; }
    }
    const cx = r.left + r.width / 2, cy = r.top + Math.min(r.height / 2, 10);
    if (cx > clip.left && cx < clip.right && cy > clip.top && cy < clip.bottom) {
      const hit = document.elementFromPoint(cx, cy);
      if (hit && !(hit === el || el.contains(hit))) covered.push({ el: name(el), by: name(hit), text: (el.textContent || '').trim().slice(0, 30) });
    }
    const v = rects[i];
    if (v.right - v.left <= 1 || v.bottom - v.top <= 1) return;
    for (let j = i + 1; j < targets.length; j++) {
      const q = rects[j], o = targets[j];
      if (q.right - q.left <= 1 || q.bottom - q.top <= 1) continue;
      if (el.contains(o) || o.contains(el)) continue;
      const w = Math.min(v.right, q.right) - Math.max(v.left, q.left), h = Math.min(v.bottom, q.bottom) - Math.max(v.top, q.top);
      if (w > 1 && h > 1) overlaps.push({ a: name(el), b: name(o), w: Math.round(w), h: Math.round(h) });
    }
  });
  const ws = document.getElementById('workspace'), cat = document.getElementById('catalog'), ins = document.getElementById('inspector');
  const cr = cat.getBoundingClientRect(), ir = ins.getBoundingClientRect();
  return {
    viewport: [vw, vh], scrollWidth: document.documentElement.scrollWidth, docHeight: document.documentElement.scrollHeight,
    scrollY: Math.round(scrollY), offscreen: offscreen.slice(0, 12), offscreenCount: offscreen.length,
    clipped: clipped.slice(0, 12), clippedCount: clipped.length, statuses, texts: texts.slice(0, 40),
    targets: targets.length, small44: small44.slice(0, 15), small44Count: small44.length, small24, covered: covered.slice(0, 12), overlaps: overlaps.slice(0, 12),
    layout: { withDetail: ws.classList.contains('with-detail'), inspectorShown: !ins.hidden,
      catalog: { left: Math.round(cr.left), top: Math.round(cr.top + scrollY), width: Math.round(cr.width), height: Math.round(cr.height),
                 overflowY: getComputedStyle(cat).overflowY, scrollHeight: cat.scrollHeight, clientHeight: cat.clientHeight },
      inspector: { left: Math.round(ir.left), top: Math.round(ir.top + scrollY), width: Math.round(ir.width), height: Math.round(ir.height),
                   overflowY: getComputedStyle(ins).overflowY, scrollHeight: ins.scrollHeight, clientHeight: ins.clientHeight } },
    skipLink: (() => { const s = document.querySelector('.skip').getBoundingClientRect(); return { top: Math.round(s.top), visible: s.bottom > 0 }; })(),
  };
}"""

ACTIVE_JS = r"""() => { const a = document.activeElement; if (!a || a === document.body) return 'body';
  return a.tagName.toLowerCase() + (a.id ? '#' + a.id : '') + (a.dataset && a.dataset.nav ? '[nav=' + a.dataset.nav + ']' : '')
    + (a.dataset && a.dataset.category !== undefined ? '[category=' + a.dataset.category + ']' : '') + (a.hasAttribute('data-back') ? '[back]' : ''); }"""


class Run:
    def __init__(self, browser, env):
        self.browser, self.env = browser, env
        self.observations, self.videos, self.geo = [], [], {}

    # ---------------------------------------------------------------- infrastructure
    def context(self, width, height, touch=False, video=None):
        options = dict(viewport={"width": width, "height": height}, device_scale_factor=1, has_touch=touch, is_mobile=touch)
        if video:
            options.update(record_video_dir=str(VIDEOS / "_raw"), record_video_size={"width": width, "height": height})
        context = self.browser.new_context(**options)
        page = context.new_page()
        page.errors, page.requests = [], []
        page.on("pageerror", lambda e: page.errors.append(str(e)))
        page.on("request", lambda r: page.requests.append(r.url))
        return context, page

    def close(self, context, page, video=None):
        handle = page.video if video else None
        context.close()
        if handle:
            target = VIDEOS / f"{video}.webm"
            shutil.move(handle.path(), target)
            self.videos.append({"file": f"recordings/{video}.webm", "sha256": sha256(target), "bytes": target.stat().st_size})
            return f"recordings/{video}.webm"
        return None

    def open(self, page, query=""):
        page.goto(URL + query)
        expect(page.locator("#catalog-content")).not_to_be_empty(timeout=T)

    def shot(self, page, name, park=True):
        if park:
            page.mouse.move(0, 0)
        page.wait_for_timeout(120)
        page.screenshot(path=str(SHOTS / f"{name}.png"))
        return f"screenshots/{name}.png"

    def active(self, page):
        return page.evaluate(ACTIVE_JS)

    def obs(self, oid, group, scenario, viewport, method, expected, actual, result, evidence, measurements=None, note=""):
        assert result in {"PASS", "FAIL", "BLOCKED", "NOT RUN"}
        self.observations.append({"id": oid, "group": group, "scenario": scenario, "viewport": viewport, "input": method,
                                  "expected": expected, "actual": actual, "result": result, "evidence": evidence,
                                  "measurements": measurements or {}, "note": note})
        print(f"{result:8} {oid} {scenario}")

    def judge(self, oid, group, scenario, viewport, method, expected, actual, ok, evidence, measurements=None, note=""):
        self.obs(oid, group, scenario, viewport, method, expected, actual, "PASS" if ok else "FAIL", evidence, measurements, note)

    def card(self, page, number):
        return page.locator(f"#synthetic-family-{number}")

    # ---------------------------------------------------------------- S01-S10 screens
    def screens(self, width, height):
        label = f"{width}x{height}"
        touch = width <= 500
        method = "touch emulation (tap)" if touch else "mouse"
        context, page = self.context(width, height, touch)
        geo = self.geo.setdefault(label, {})

        def capture(sid, title, expected, check, frames_fn=None):
            try:
                frames = frames_fn() if frames_fn else [self.shot(page, f"{sid}-{label}")]
                g = page.evaluate(GEO_JS)
                geo[sid] = g
                ok, actual = check(g)
                self.judge(f"{sid}-{label}", "screens", title, label, method, expected, actual, ok, frames, {"layout": g["layout"]})
            except Exception as error:  # noqa: BLE001
                self.obs(f"{sid}-{label}", "screens", title, label, method, expected, f"{type(error).__name__}: {error}"[:300], "BLOCKED", [])

        tap = (lambda loc: loc.tap()) if touch else (lambda loc: loc.click())
        try:
            self.open(page)
            capture("S01", "Library Home", "Home intro, 4 category tiles, All Tools entry",
                    lambda g: (page.locator(".tile").count() == 4 and page.is_visible("[data-all]"),
                               f"{page.locator('.tile').count()} tiles; All Tools visible={page.is_visible('[data-all]')}"))
            self.open(page, "?view=categories")
            capture("S02", "Category Browser", "Heading 'Browse categories.' and 4 tiles",
                    lambda g: (page.inner_text("h1") == "Browse categories." and page.locator(".tile").count() == 4,
                               f"h1='{page.inner_text('h1')}'; {page.locator('.tile').count()} tiles"))
            self.open(page, "?view=catalog")
            capture("S03", "Catalog Grid / Comfortable", "12 cards loaded, grid, --space 20px",
                    lambda g: (page.locator(".card").count() == 12 and page.get_attribute("#catalog", "class").strip() == "",
                               f"{page.locator('.card').count()} cards; catalog class='{page.get_attribute('#catalog', 'class')}'"))
            self.open(page, "?view=catalog&density=dense")
            capture("S04", "Catalog Grid / Dense", "12 cards, dense class, density select = Dense",
                    lambda g: ("dense" in page.get_attribute("#catalog", "class") and page.input_value("#density") == "dense",
                               f"catalog class='{page.get_attribute('#catalog', 'class')}'; density={page.input_value('#density')}"))
            self.open(page, "?view=catalog&mode=compact")
            capture("S05", "Compact List", "Compact class, cards in one column",
                    lambda g: ("compact" in page.get_attribute("#catalog", "class") and
                               len({round(b['x']) for b in [page.locator('.card').nth(i).bounding_box() for i in range(3)]}) == 1,
                               f"catalog class='{page.get_attribute('#catalog', 'class')}'"))

            def s06_frames():
                self.open(page, "?view=catalog")
                tap(self.card(page, 2))
                expect(page.locator("#detail-heading")).to_be_visible(timeout=T)
                page.wait_for_timeout(250)
                return [self.shot(page, f"S06-{label}")]
            capture("S06", "Catalog + selected Inspector", "Inspector shows synthetic-family-2 with Back; card marked Selected",
                    lambda g: (page.inner_text("#detail-heading").startswith("Motion Offset") and "selected" in self.card(page, 2).get_attribute("class"),
                               f"heading='{page.inner_text('#detail-heading')}'; layout withDetail={g['layout']['withDetail']}"), s06_frames)

            def s07_frames():
                frames = []
                self.open(page, "?view=catalog")
                page.fill("#search", "UnbrokenFamilyName")    # not among the first 12 cards by name
                expect(page.locator(".card")).to_have_count(3, timeout=T)
                tap(self.card(page, 5))                       # long unbroken family name
                expect(page.locator("#detail-heading")).to_be_visible(timeout=T)
                page.wait_for_timeout(200)
                frames.append(self.shot(page, f"S07-{label}-1-long-name"))
                g1 = page.evaluate(GEO_JS)
                geo["S07-long-name"] = g1
                self.open(page, "?view=catalog")
                tap(self.card(page, 2))
                expect(page.locator("#detail-heading")).to_have_text("Motion Offset", timeout=T)
                page.locator("[data-evidence]").scroll_into_view_if_needed()
                tap(page.locator("[data-evidence]"))
                expect(page.locator("#evidence .record")).to_have_count(27, timeout=T)
                page.wait_for_timeout(200)
                frames.append(self.shot(page, f"S07-{label}-2-after-load-more-evidence"))
                page.evaluate("() => { const i = document.getElementById('inspector'); i.scrollTop = i.scrollHeight; window.scrollTo(0, document.documentElement.scrollHeight); }")
                page.wait_for_timeout(200)
                frames.append(self.shot(page, f"S07-{label}-3-inspector-end"))
                return frames
            capture("S07", "Inspector: long name, 3 versions, claims, 27 evidence",
                    "Long name wraps in the Inspector; 3 versions, claim and all 27 evidence records reachable",
                    lambda g: (page.locator("#inspector .record").count() >= 3 + 1 + 27,
                               f"records in Inspector={page.locator('#inspector .record').count()}"), s07_frames)

            self.open(page, "?view=catalog")
            page.select_option("#scenario", "loading")
            capture("S08a", "Loading", "Loading heading, aria-busy, skeletons",
                    lambda g: (page.inner_text("h1") == "Loading library" and page.locator(".skeleton").count() == 3,
                               f"h1='{page.inner_text('h1')}'; skeletons={page.locator('.skeleton').count()}"))
            page.select_option("#scenario", "empty")
            capture("S08b", "Empty library", "Empty heading and recovery action",
                    lambda g: (page.inner_text("h1") == "The library is empty", f"h1='{page.inner_text('h1')}'"))
            page.select_option("#scenario", "normal")
            self.open(page, "?view=catalog")
            page.fill("#search", "zzz-nothing")
            expect(page.locator("#results h2")).to_have_text("No matching tools", timeout=T)
            capture("S08c", "No results", "'No matching tools' with Clear search",
                    lambda g: (page.is_visible("[data-clear]"), f"clear visible={page.is_visible('[data-clear]')}"))
            for code, sid in (("409", "S09a"), ("503", "S09b")):
                self.open(page, "?view=catalog")
                page.select_option("#scenario", code)
                capture(sid, f"HTTP {code}", f"State heading mentions {code}; one message",
                        lambda g, code=code: (code in page.inner_text("h1") and page.inner_text("#catalog").count(code) == 1,
                                              f"h1='{page.inner_text('h1')}'; occurrences of {code} in catalog={page.inner_text('#catalog').count(code)}"))
            self.open(page, "?view=catalog")
            page.select_option("#scenario", "413")
            page.wait_for_timeout(150)
            if width <= 900:
                page.locator("#inspector").scroll_into_view_if_needed()
            capture("S09c", "HTTP 413 (detail limit)", "Inspector shows 413 section for synthetic-family-2, no records invented",
                    lambda g: ("413" in page.inner_text("#inspector") and page.locator("#inspector .record").count() == 0,
                               f"413 in Inspector={'413' in page.inner_text('#inspector')}; records={page.locator('#inspector .record').count()}"))

            def s10_frames():
                self.open(page, "?view=catalog")
                page.select_option("#scenario", "unknown")
                frames = [self.shot(page, f"S10-{label}-1-catalog")]
                tap(self.card(page, 1))
                expect(page.locator("#detail-heading")).to_be_visible(timeout=T)
                page.wait_for_timeout(200)
                frames.append(self.shot(page, f"S10-{label}-2-inspector"))
                return frames
            capture("S10", "UNKNOWN + zero packages", "Inventory and Verification show UNKNOWN; 'No package versions recorded'",
                    lambda g: (page.inner_text("#inspector").count("UNKNOWN") >= 2 and "No package versions recorded" in page.inner_text("#inspector"),
                               f"UNKNOWN count in Inspector={page.inner_text('#inspector').count('UNKNOWN')}"), s10_frames)
            assert not page.errors, page.errors
        except Exception as error:  # noqa: BLE001
            self.obs(f"S-{label}", "screens", "Screen set", label, method, "-", f"{type(error).__name__}: {error}"[:300], "BLOCKED", [])
        finally:
            self.close(context, page)

    # ---------------------------------------------------------------- G1-G7 geometry per viewport
    def geometry(self, width, height):
        label = f"{width}x{height}"
        geo = self.geo.get(label, {})
        if not geo:
            for gid in ("G1", "G2", "G3", "G4", "G5", "G6", "G7"):
                self.obs(f"{gid}-{label}", "geometry", gid, label, "-", "-", "no screens captured", "BLOCKED", [])
            return
        ev = [f"screenshots/{sid}-{label}.png" for sid in ("S03", "S06") if (SHOTS / f"{sid}-{label}.png").exists()]
        bad = {sid: {"offscreen": g["offscreen"], "clipped": g["clipped"]} for sid, g in geo.items()
               if g["offscreenCount"] or g["clippedCount"] or g["scrollWidth"] > g["viewport"][0]}
        self.judge(f"G1-{label}", "geometry", "No horizontal clipping or page overflow", label, "-",
                   "0 elements beyond the viewport, 0 elements beyond a clipping/scroll ancestor, scrollWidth ≤ viewport (all screens)",
                   f"{len(bad)} screen(s) with offenders", not bad, ev, {"offenders": bad})
        st = {sid: [s for s in g["statuses"] if not (s["inside"] and s["scrollFits"])] for sid, g in geo.items()}
        st = {k: v for k, v in st.items() if v}
        seen = sum(len(g["statuses"]) for g in geo.values())
        self.judge(f"G2-{label}", "geometry", "Inventory and Verification fully visible", label, "-",
                   "Every rendered Inventory/Verification value inside its card or Inspector and the viewport",
                   f"{seen} status values checked; {sum(len(v) for v in st.values())} not fully visible", seen > 0 and not st, ev, {"failing": st})
        tx = {sid: [t for t in g["texts"] if not (t["inside"] and t["scrollFits"])] for sid, g in geo.items()}
        tx = {k: v for k, v in tx.items() if v}
        long_name = [t for t in geo.get("S07-long-name", {}).get("texts", []) if "UnbrokenFamilyName" in t["text"] or t["el"].startswith("h2#detail")]
        self.judge(f"G3-{label}", "geometry", "Long names and summaries wrap", label, "-",
                   "Card titles, summaries and the Inspector heading stay inside their box (long unbroken name wraps)",
                   f"{sum(len(v) for v in tx.values())} text blocks outside their box; long-name heading lines={[t['lines'] for t in long_name]}",
                   not tx, [f"screenshots/S07-{label}-1-long-name.png"], {"failing": tx, "longName": long_name})
        reach = geo.get("S07", {})
        self.judge(f"G4-{label}", "geometry", "All Inspector content reachable", label, "-",
                   "After scrolling to the end, the last Inspector section is reachable (scroll extent covers content) and nothing is clipped horizontally",
                   f"inspector scrollHeight={reach.get('layout', {}).get('inspector', {}).get('scrollHeight')}; clipped={reach.get('clippedCount')}",
                   bool(reach) and reach["clippedCount"] == 0 and (SHOTS / f"S07-{label}-3-inspector-end.png").exists(),
                   [f"screenshots/S07-{label}-3-inspector-end.png"], {"layout": reach.get("layout")})
        s6 = geo.get("S06", {}).get("layout")
        split_expected = width >= 901 and height >= 650
        if s6:
            beside = s6["inspector"]["left"] > s6["catalog"]["left"] + 100 and abs(s6["inspector"]["top"] - s6["catalog"]["top"]) < 5
            independent = s6["catalog"]["overflowY"] == "auto" and s6["inspector"]["overflowY"] == "auto"
            actual = f"beside={beside}; independentScroll={independent}"
            ok = (beside and independent) if split_expected else (not beside and not independent)
        else:
            actual, ok = "S06 not captured", False
        self.judge(f"G5-{label}", "geometry", "Breakpoint layout", label, "-",
                   "≥901 px (and ≥650 px high): Inspector beside Catalog, both scroll independently; ≤900 px: stacked, document scroll",
                   actual, ok, [f"screenshots/S06-{label}.png"], {"layout": s6})
        small = {sid: g["small44"] for sid, g in geo.items() if g["small44"]}
        tiny = {sid: g["small24"] for sid, g in geo.items() if g["small24"]}
        self.judge(f"G6-{label}", "geometry", "Click target size", label, "-",
                   "Every visible interactive target ≥ 44×44 CSS px (WCAG 2.5.5); none below 24×24 (2.5.8)",
                   f"{sum(len(v) for v in small.values())} below 44 px; {sum(len(v) for v in tiny.values())} below 24 px", not small and not tiny, ev,
                   {"below44": small, "below24": tiny})
        hid = {sid: {"covered": g["covered"], "overlaps": g["overlaps"]} for sid, g in geo.items() if g["covered"] or g["overlaps"]}
        self.judge(f"G7-{label}", "geometry", "No hidden or overlapping elements", label, "-",
                   "No interactive target covered at its hit point; no two targets overlapping",
                   f"{len(hid)} screen(s) with covered/overlapping targets", not hid, ev, {"offenders": hid})

    # ---------------------------------------------------------------- I01 Home -> Category -> Tool -> Inspector -> Back
    def i01(self, width, height):
        label = f"{width}x{height}"
        touch = width <= 500
        name = f"I01-flow-{label}"
        context, page = self.context(width, height, touch, video=name)
        tap = (lambda loc: loc.tap()) if touch else (lambda loc: loc.click())
        try:
            self.open(page)
            f = [self.shot(page, f"I01-{label}-1-home")]
            tap(page.locator('.tile[data-category="animation"]'))
            expect(page.locator("h1")).to_have_text("Animation", timeout=T)
            target = self.card(page, 22)               # a later card, so Back has to restore a scrolled position
            target.scroll_into_view_if_needed()
            page.mouse.wheel(0, 60) if not touch else None
            page.wait_for_timeout(200)
            box0 = target.bounding_box()
            pos0 = page.evaluate("() => ({ win: Math.round(scrollY), catalog: document.getElementById('catalog').scrollTop })")
            f.append(self.shot(page, f"I01-{label}-2-category-before-select"))
            tap(target)
            expect(page.locator("#detail-heading")).to_be_visible(timeout=T)
            page.wait_for_timeout(300)
            head = page.locator("#detail-heading").bounding_box()
            back = page.locator("[data-back]").bounding_box()
            after_open = {"focused": self.active(page), "headingTop": round(head["y"]), "backTop": round(back["y"]),
                          "headingInView": 0 <= head["y"] < height, "backInView": 0 <= back["y"] < height}
            f.append(self.shot(page, f"I01-{label}-3-inspector"))
            self.judge(f"I01a-{label}", "interaction", "Home → Category → Tool → Inspector", label, "touch" if touch else "mouse",
                       "Inspector heading and Back visible after selection without manual scrolling; focus on the Inspector heading",
                       json.dumps(after_open), after_open["headingInView"] and after_open["backInView"] and after_open["focused"] == "h2#detail-heading",
                       f[:3])
            if not touch:
                page.mouse.move(width - 50, height - 50)
                page.mouse.wheel(0, 900)
            else:
                page.evaluate("() => { const i = document.getElementById('inspector'); i.scrollTop += 900; window.scrollBy(0, 900); }")
            page.wait_for_timeout(250)
            back_visible = page.locator("[data-back]").evaluate("(el) => { const r = el.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; }")
            f.append(self.shot(page, f"I01-{label}-4-deep-in-inspector"))
            n = len(page.requests)
            tap(page.locator("[data-back]"))
            page.wait_for_timeout(300)
            box1 = target.bounding_box()
            pos1 = page.evaluate("() => ({ win: Math.round(scrollY), catalog: document.getElementById('catalog').scrollTop })")
            result = {"backVisibleWhileReading": back_visible, "focused": self.active(page), "cardTopBefore": round(box0["y"], 1),
                      "cardTopAfter": round(box1["y"], 1), "scrollBefore": pos0, "scrollAfter": pos1,
                      "cardSelectedClass": "selected" in target.get_attribute("class"), "inspectorHidden": page.is_hidden("#inspector"),
                      "requestsDuringBack": len(page.requests) - n}
            f.append(self.shot(page, f"I01-{label}-5-after-back"))
            self.judge(f"I01b-{label}", "interaction", "Inspector → Back returns to the tool", label, "touch" if touch else "mouse",
                       "Back reachable while reading; one action; focus on the originating card; card at its earlier position (±4 px); Inspector closed",
                       json.dumps(result), back_visible and result["focused"] == "button#synthetic-family-22" and abs(box1["y"] - box0["y"]) <= 4
                       and result["inspectorHidden"], f[3:])
            assert not page.errors, page.errors
        except Exception as error:  # noqa: BLE001
            self.obs(f"I01-{label}", "interaction", "Home → Category → Tool → Inspector → Back", label, "mouse/touch", "-",
                     f"{type(error).__name__}: {error}"[:300], "BLOCKED", [])
        finally:
            video = self.close(context, page, name)
            for o in self.observations:
                if o["id"].startswith(f"I01") and o["viewport"] == label and video not in o["evidence"]:
                    o["evidence"].append(video)

    # ---------------------------------------------------------------- I02-I08 at 1500x900
    def wide_interactions(self):
        name = "I02-I08-1500x900"
        context, page = self.context(1500, 900, video=name)
        V = "1500x900"
        try:
            # I02 Grid <-> Compact keeps selection
            self.open(page, "?view=catalog")
            self.card(page, 3).click()
            expect(page.locator("#detail-heading")).to_be_visible(timeout=T)
            page.click('[data-mode="compact"]')
            page.wait_for_timeout(200)
            c = {"heading": page.inner_text("#detail-heading"), "selected": "selected" in self.card(page, 3).get_attribute("class"),
                 "mode": page.get_attribute("#catalog", "class"), "focus": self.active(page)}
            f1 = self.shot(page, "I02-1500x900-1-compact-with-selection")
            page.click('[data-mode="grid"]')
            page.wait_for_timeout(200)
            g = {"heading": page.inner_text("#detail-heading"), "selected": "selected" in self.card(page, 3).get_attribute("class")}
            f2 = self.shot(page, "I02-1500x900-2-grid-with-selection")
            self.judge("I02", "interaction", "Grid ↔ Compact keeps the selection", V, "mouse",
                       "Same family in Inspector and on the card after Grid → Compact → Grid", json.dumps({"compact": c, "grid": g}),
                       c["heading"].startswith("Joint Naming") and c["selected"] and g["selected"] and g["heading"] == c["heading"], [f1, f2])
            # I03 Comfortable <-> Dense
            pad = lambda: self.card(page, 3).evaluate("(el) => getComputedStyle(el).paddingTop")
            p0 = pad()
            page.select_option("#density", "dense")
            page.wait_for_timeout(150)
            p1 = pad()
            d = {"paddingComfortable": p0, "paddingDense": p1, "selected": "selected" in self.card(page, 3).get_attribute("class"),
                 "inspectorOpen": page.is_visible("#detail-heading")}
            f3 = self.shot(page, "I03-1500x900-dense")
            page.select_option("#density", "comfortable")
            self.judge("I03", "interaction", "Comfortable ↔ Dense", V, "mouse",
                       "Dense reduces card spacing; selection and Inspector stay", json.dumps(d),
                       p1 != p0 and d["selected"] and d["inspectorOpen"], [f3])
            # I04 search and sort
            page.fill("#search", "curve")
            page.wait_for_timeout(400)
            names = page.locator(".card").evaluate_all("(cs) => cs.map((c) => c.querySelector('h3').textContent + ' ' + c.querySelector('.purpose').textContent)")
            s = {"query": "curve", "results": len(names), "allMatch": all("curve" in n.lower() for n in names),
                 "selectionAfterSearch": page.is_visible("#detail-heading")}
            f4 = self.shot(page, "I04-1500x900-1-search-curve")
            page.click("[data-mode=grid]")
            page.fill("#search", "")
            page.wait_for_timeout(400)
            page.select_option("#sort", "category")
            page.wait_for_timeout(150)
            eyebrows = page.locator(".card .eyebrow").all_inner_texts()
            s["sortCategoryOrder"] = eyebrows
            s["sorted"] = eyebrows == sorted(eyebrows)
            f5 = self.shot(page, "I04-1500x900-2-sort-category")
            page.select_option("#sort", "name")
            self.judge("I04", "interaction", "Search and sort", V, "mouse+keyboard",
                       "Search filters by name/purpose; sort by category orders the cards by category",
                       json.dumps(s), s["results"] > 0 and s["allMatch"] and s["sorted"], [f4, f5],
                       note="Search clears the selection (prototype behaviour, recorded in 'selectionAfterSearch').")
            # I05 load next synthetic page
            self.open(page, "?view=catalog")
            counts = [page.locator(".card").count()]
            focus = []
            for _ in range(2):
                more = page.locator("[data-more]")
                more.scroll_into_view_if_needed()
                more.click()
                page.wait_for_timeout(200)
                counts.append(page.locator(".card").count())
                focus.append(self.active(page))
            end = page.is_visible("text=End of synthetic catalog")
            f6 = self.shot(page, "I05-1500x900-end-of-catalog")
            self.judge("I05a", "interaction", "Load next synthetic page", V, "mouse",
                       "12 → 24 → 28 cards, then 'End of synthetic catalog'", f"counts={counts}; end={end}",
                       counts == [12, 24, 28] and end, [f6])
            self.judge("I05b", "interaction", "Focus after Load next page", V, "mouse",
                       "Focus stays on a meaningful element (not body) after the button is re-rendered or removed",
                       f"focus after each load={focus}", all(x != "body" for x in focus), [f6])
            # I06 load more evidence (mouse, then keyboard)
            for method in ("mouse", "keyboard"):
                self.open(page, "?view=catalog&tool=2")
                ev = page.locator("[data-evidence]")
                ev.scroll_into_view_if_needed()
                if method == "mouse":
                    ev.click()
                else:
                    ev.focus()
                    page.keyboard.press("Enter")
                expect(page.locator("#evidence .record")).to_have_count(27, timeout=T)
                page.wait_for_timeout(200)
                rec = page.locator("#evidence-21")
                r = rec.evaluate("""(el) => { const b = el.getBoundingClientRect(), p = document.getElementById('inspector').getBoundingClientRect();
                    const s = getComputedStyle(el); return { label: !!el.querySelector('.new'), focused: document.activeElement === el,
                    outline: s.outlineStyle + ' ' + s.outlineWidth, top: Math.round(b.top), bottom: Math.round(b.bottom),
                    visible: b.top >= Math.max(0, p.top) - 1 && b.top < Math.min(innerHeight, p.bottom) }; }""")
                fr = self.shot(page, f"I06-1500x900-{method}-after-load-more-evidence")
                self.judge(f"I06-{method}", "interaction", "Load more evidence", V, method,
                           "20 → 27 records; 'New evidence' on record 21; focus on record 21 with a visible outline; record visible in the Inspector",
                           json.dumps(r), r["label"] and r["focused"] and r["outline"].startswith("solid 3px") and r["visible"], [fr])
            # I07 keyboard Tab / Enter / Space / Escape
            self.open(page, "?view=catalog")
            page.keyboard.press("Tab")
            skip = page.evaluate("() => { const s = document.querySelector('.skip'); const r = s.getBoundingClientRect(); return { focused: document.activeElement === s, top: Math.round(r.top) }; }")
            seq = [self.active(page)]
            for _ in range(30):
                page.keyboard.press("Tab")
                seq.append(self.active(page))
                if seq[-1].startswith("button#synthetic-family"):
                    break
            f7 = self.shot(page, "I07-1500x900-1-tab-to-first-card")
            first_card = seq[-1]
            page.keyboard.press("Enter")
            page.wait_for_timeout(250)
            after_enter = {"focus": self.active(page), "heading": page.inner_text("#detail-heading") if page.is_visible("#detail-heading") else None}
            f8 = self.shot(page, "I07-1500x900-2-enter-opens-inspector")
            page.keyboard.press("Escape")
            page.wait_for_timeout(250)
            after_escape = {"focus": self.active(page), "inspectorHidden": page.is_hidden("#inspector")}
            f9 = self.shot(page, "I07-1500x900-3-escape-closes")
            page.keyboard.press("Tab")
            page.keyboard.press("Space")
            page.wait_for_timeout(250)
            after_space = {"focus": self.active(page), "heading": page.inner_text("#detail-heading") if page.is_visible("#detail-heading") else None}
            inside = []
            for _ in range(4):
                page.keyboard.press("Tab")
                inside.append(self.active(page))
            f10 = self.shot(page, "I07-1500x900-4-space-opens-inspector")
            k = {"skipLink": skip, "tabSequence": seq, "firstCard": first_card, "enter": after_enter, "escape": after_escape,
                 "space": after_space, "tabAfterSpace": inside}
            self.judge("I07", "interaction", "Keyboard Tab / Enter / Space / Escape", V, "keyboard",
                       "Skip link appears first; Tab reaches cards; Enter and Space open the Inspector with focus on its heading; Escape closes it and returns focus to the card",
                       json.dumps(k), skip["focused"] and skip["top"] >= 0 and first_card.startswith("button#synthetic-family")
                       and after_enter["focus"] == "h2#detail-heading" and after_escape["inspectorHidden"]
                       and after_escape["focus"] == first_card and after_space["focus"] == "h2#detail-heading", [f7, f8, f9, f10])
            # I08 hover / selected / focus visibility
            self.open(page, "?view=catalog")
            style = """(el) => { const s = getComputedStyle(el), b = getComputedStyle(el, '::before');
                return { background: s.backgroundColor, border: s.borderTopWidth + ' ' + s.borderTopColor, outline: s.outlineStyle + ' ' + s.outlineWidth + ' ' + s.outlineColor,
                         label: b.content, focusVisible: el.matches(':focus-visible') }; }"""
            st = {"idle": self.card(page, 2).evaluate(style)}
            self.card(page, 2).hover(); page.wait_for_timeout(150)
            st["hover"] = self.card(page, 2).evaluate(style)
            h1 = self.shot(page, "I08-1500x900-1-hover", park=False)
            self.card(page, 1).click(); page.mouse.move(0, 0); page.wait_for_timeout(150)
            st["selected"] = self.card(page, 1).evaluate(style)
            self.card(page, 2).hover(); page.wait_for_timeout(150)
            st["hoverWhileOtherSelected"] = self.card(page, 2).evaluate(style)
            st["selectedWhileOtherHovered"] = self.card(page, 1).evaluate(style)
            h2 = self.shot(page, "I08-1500x900-2-selected-and-hover", park=False)
            page.mouse.move(0, 0)
            self.card(page, 1).focus()
            page.keyboard.press("Shift+Tab"); page.keyboard.press("Tab")
            page.wait_for_timeout(150)
            st["focusSelected"] = self.card(page, 1).evaluate(style)
            page.keyboard.press("Tab"); page.wait_for_timeout(150)
            st["focusUnselected"] = page.evaluate("(" + style + ")(document.activeElement)")
            st["focusUnselected"]["element"] = self.active(page)
            h3 = self.shot(page, "I08-1500x900-3-keyboard-focus")
            ok = (st["hover"]["background"] != st["idle"]["background"] and st["selected"]["label"] == '"Selected"'
                  and st["hoverWhileOtherSelected"]["label"] in ("none", "normal") and st["selectedWhileOtherHovered"]["label"] == '"Selected"'
                  and st["focusSelected"]["outline"].startswith("solid 3px") and st["focusUnselected"]["outline"].startswith("solid 3px")
                  and st["focusUnselected"]["focusVisible"] and st["focusUnselected"]["element"].startswith("button#synthetic-family")
                  and st["focusUnselected"]["label"] in ("none", "normal"))
            self.judge("I08", "interaction", "Hover, selected and keyboard focus visible and distinct", V, "mouse+keyboard",
                       "Hover changes the surface without a selected label; selected keeps its 'Selected' label and border while another card is hovered; keyboard focus shows a 3 px outline on selected and unselected cards",
                       json.dumps(st), ok, [h1, h2, h3])
            assert not page.errors, page.errors
        except Exception as error:  # noqa: BLE001
            self.obs("I02-I08", "interaction", "Wide interactions", V, "mouse/keyboard", "-", f"{type(error).__name__}: {error}"[:300], "BLOCKED", [])
        finally:
            video = self.close(context, page, name)
            for o in self.observations:
                if o["id"][:3] in ("I02", "I03", "I04", "I05", "I06", "I07", "I08") and video not in o["evidence"]:
                    o["evidence"].append(video)

    # ---------------------------------------------------------------- I09 independent pane scroll above 900 px
    def i09(self, width, height):
        label = f"{width}x{height}"
        name = f"I09-pane-scroll-{label}"
        context, page = self.context(width, height, video=name)
        try:
            self.open(page, "?view=catalog&tool=2")
            page.wait_for_timeout(200)
            read = "() => ({ win: Math.round(scrollY), catalog: Math.round(document.getElementById('catalog').scrollTop), inspector: Math.round(document.getElementById('inspector').scrollTop) })"
            s0 = page.evaluate(read)
            cat = page.locator("#catalog").bounding_box()
            ins = page.locator("#inspector").bounding_box()
            page.mouse.move(cat["x"] + cat["width"] / 2, cat["y"] + min(cat["height"] / 2, 200))
            page.mouse.wheel(0, 600); page.wait_for_timeout(300)
            s1 = page.evaluate(read)
            page.mouse.move(ins["x"] + ins["width"] / 2, ins["y"] + min(ins["height"] / 2, 200))
            page.mouse.wheel(0, 800); page.wait_for_timeout(300)
            s2 = page.evaluate(read)
            page.mouse.wheel(0, 20000); page.wait_for_timeout(400)
            page.mouse.wheel(0, 600); page.wait_for_timeout(300)
            s3 = page.evaluate(read)
            f = self.shot(page, f"I09-{label}-both-scrolled", park=False)
            m = {"start": s0, "afterCatalogWheel": s1, "afterInspectorWheel": s2, "inspectorAtEndPlusWheel": s3}
            self.judge(f"I09-{label}", "interaction", "Independent Catalog / Inspector scroll", label, "mouse wheel",
                       "Wheel over Catalog scrolls only Catalog; over Inspector only Inspector; window stays at 0, also at the Inspector's end (overscroll contained)",
                       json.dumps(m), s1["catalog"] > s0["catalog"] and s1["inspector"] == s0["inspector"] and s1["win"] == 0
                       and s2["inspector"] > s1["inspector"] and s2["catalog"] == s1["catalog"] and s2["win"] == 0 and s3["win"] == 0, [f])
            assert not page.errors, page.errors
        except Exception as error:  # noqa: BLE001
            self.obs(f"I09-{label}", "interaction", "Independent scroll", label, "mouse wheel", "-", f"{type(error).__name__}: {error}"[:300], "BLOCKED", [])
        finally:
            video = self.close(context, page, name)
            for o in self.observations:
                if o["id"] == f"I09-{label}":
                    o["evidence"].append(video)

    # ---------------------------------------------------------------- I11 selected card visible after the Inspector opens (>900 px)
    def i11(self, width, height):
        label = f"{width}x{height}"
        context, page = self.context(width, height)
        visible_js = """(el) => { const r = el.getBoundingClientRect(), p = document.getElementById('catalog').getBoundingClientRect();
            const top = Math.max(r.top, p.top, 0), bottom = Math.min(r.bottom, p.bottom, innerHeight);
            return { top: Math.round(r.top), height: Math.round(r.height), visiblePx: Math.max(0, Math.round(bottom - top)) }; }"""
        try:
            self.open(page, "?view=catalog")
            card = self.card(page, 2)
            card.scroll_into_view_if_needed()
            page.wait_for_timeout(150)
            before = card.evaluate(visible_js)
            f1 = self.shot(page, f"I11-{label}-1-before-select")
            card.click()
            expect(page.locator("#detail-heading")).to_be_visible(timeout=T)
            page.wait_for_timeout(250)
            after = card.evaluate(visible_js)
            cols = page.evaluate("getComputedStyle(document.querySelector('.cards')).gridTemplateColumns.split(' ').length")
            f2 = self.shot(page, f"I11-{label}-2-after-select")
            self.judge(f"I11-{label}", "interaction", "Selected card stays visible after the Inspector opens", label, "mouse",
                       "At least half of the selected card remains visible in the Catalog pane after the layout makes room for the Inspector",
                       json.dumps({"before": before, "after": after, "gridColumnsAfter": cols}),
                       after["visiblePx"] >= after["height"] / 2, [f1, f2],
                       note="Found during visual review of S06-1180x820; measured here.")
            assert not page.errors, page.errors
        except Exception as error:  # noqa: BLE001
            self.obs(f"I11-{label}", "interaction", "Selected card visible", label, "mouse", "-", f"{type(error).__name__}: {error}"[:300], "BLOCKED", [])
        finally:
            self.close(context, page)

    # ---------------------------------------------------------------- I10 document scroll on narrow and low windows
    def i10(self, width, height):
        label = f"{width}x{height}"
        touch = width <= 500
        context, page = self.context(width, height, touch)
        try:
            self.open(page, "?view=catalog&tool=2")
            page.wait_for_timeout(200)
            m = page.evaluate("""() => { const c = document.getElementById('catalog'), i = document.getElementById('inspector');
                return { catalogOverflowY: getComputedStyle(c).overflowY, inspectorOverflowY: getComputedStyle(i).overflowY,
                         docHeight: document.documentElement.scrollHeight }; }""")
            if touch:
                page.evaluate("window.scrollBy(0, 700)")
            else:
                page.mouse.move(width / 2, height / 2)
                page.mouse.wheel(0, 700)
            page.wait_for_timeout(300)
            m["scrollYAfterScroll"] = page.evaluate("Math.round(scrollY)")
            page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
            page.wait_for_timeout(200)
            last = page.locator("#inspector .section").last.bounding_box()
            m["lastSectionBottom"] = round(last["y"] + last["height"])
            m["lastReachable"] = last["y"] + last["height"] <= height + 1
            f = self.shot(page, f"I10-{label}-document-end")
            self.judge(f"I10-{label}", "interaction", "Document scroll on narrow / low windows", label, "touch" if touch else "mouse wheel",
                       "Catalog and Inspector are not scroll containers; the page scrolls; the end of the Inspector is reachable",
                       json.dumps(m), m["catalogOverflowY"] == "visible" and m["inspectorOverflowY"] == "visible"
                       and m["scrollYAfterScroll"] > 0 and m["lastReachable"], [f],
                       note="Scrolling in touch emulation is programmatic (window.scrollBy); real swipe is X-swipe." if touch else "")
            assert not page.errors, page.errors
        except Exception as error:  # noqa: BLE001
            self.obs(f"I10-{label}", "interaction", "Document scroll", label, "-", "-", f"{type(error).__name__}: {error}"[:300], "BLOCKED", [])
        finally:
            self.close(context, page)

    # ---------------------------------------------------------------- S07X supplementary stress (in-memory data only)
    def s07x(self, width, height):
        label = f"{width}x{height}"
        context, page = self.context(width, height, width <= 500)
        try:
            self.open(page, "?view=catalog")
            page.evaluate("""() => { const f = window.families[1], long = 'VersionLabelWithoutSpacesForInspectorWrapCheck'.repeat(3);
                f.packages = f.packages.map((p, j) => Object.assign({}, p, { versionLabel: long + j, packageVersionId: 'synthetic-package-' + 'x'.repeat(58) + j }));
                f.claims = f.claims.map((c) => Object.assign({}, c, { value: 'ClaimValueWithoutSpaces'.repeat(12) }));
                f.evidence = f.evidence.map((e) => Object.assign({}, e, { claim: 'EvidenceClaimWithoutSpaces'.repeat(14) })); }""")
            card = self.card(page, 2)
            card.tap() if width <= 500 else card.click()
            expect(page.locator("#detail-heading")).to_be_visible(timeout=T)
            frames, bad = [], []
            for step in range(6):
                page.wait_for_timeout(120)
                g = page.evaluate(GEO_JS)
                if g["clippedCount"] or g["offscreenCount"]:
                    bad.append({"step": step, "clipped": g["clipped"][:4], "offscreen": g["offscreen"][:4]})
                frames.append(self.shot(page, f"S07X-{label}-{step + 1}"))
                page.evaluate("() => { const i = document.getElementById('inspector'); i.scrollTop += i.clientHeight * 0.8; window.scrollBy(0, innerHeight * 0.8); }")
            self.judge(f"S07X-{label}", "supplementary", "Inspector with long unbroken versions, claims and evidence (harness-injected)",
                       label, "mouse" if width > 500 else "touch", "No clipping or offscreen content while scrolling the Inspector",
                       f"{len(bad)} step(s) with clipped/offscreen content", not bad, frames[:3], {"failingSteps": bad},
                       note="Data mutated in the page's memory by the harness; standalone.html and its fixture are unchanged. Not part of the prototype's own data.")
            assert not page.errors, page.errors
        except Exception as error:  # noqa: BLE001
            self.obs(f"S07X-{label}", "supplementary", "Long-field stress", label, "-", "-", f"{type(error).__name__}: {error}"[:300], "BLOCKED", [])
        finally:
            self.close(context, page)

    def limits(self):
        for oid, scenario, status, reason in (
            ("X-swipe", "Real touch swipe / momentum scrolling", "BLOCKED", "Headless Chromium: touch emulation supports tap; scrolling was wheel or programmatic."),
            ("X-screen-reader", "Screen-reader output (aria-live announcements)", "BLOCKED", "No screen reader in the environment; #announce text was not asserted as speech."),
            ("X-other-browsers", "Firefox, Safari, Windows Edge", "NOT RUN", "Chromium 141 only."),
            ("X-light-scheme", "Light colour scheme", "NOT RUN", "The prototype declares color-scheme: dark only; no light variant to test."),
            ("X-real-data", "Registry API, real tools, Maya runtime", "NOT RUN", "Out of scope by task restriction; synthetic fixture only."),
        ):
            self.obs(oid, "limits", scenario, "-", "-", "-", reason, status, [])


def main():
    before = sha256(SOURCE)
    for folder in (SHOTS, VIDEOS):
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(slow_mo=120)
        env = {"playwright": importlib.metadata.version("playwright"), "chromium": browser.version,
               "python": platform.python_version(), "os": f"{platform.system()} {platform.release()}",
               "device_scale_factor": 1, "color_scheme": "prototype forces dark (color-scheme: dark)", "headless": True,
               "slow_mo_ms": 120, "load": "file:// URL of the unchanged standalone.html (no server, no network)",
               "video": "Playwright context recording, WebM (VP8), viewport size"}
        run = Run(browser, env)
        for width, height in VIEWPORTS:
            run.screens(width, height)
            run.geometry(width, height)
        for width, height in ((1500, 900), (900, 900), (390, 844)):
            run.i01(width, height)
        run.wide_interactions()
        for width, height in ((1500, 900), (1180, 820), (901, 900)):
            run.i09(width, height)
        for width, height in ((900, 900), (390, 844)) + tuple(LOW):
            run.i10(width, height)
        for width, height in ((1500, 900), (1180, 820), (901, 900)):
            run.i11(width, height)
        for width, height in ((1500, 900), (900, 900), (390, 844)):
            run.s07x(width, height)
        run.limits()
        browser.close()
    shutil.rmtree(VIDEOS / "_raw", ignore_errors=True)
    after = sha256(SOURCE)
    shots = sorted(SHOTS.glob("*.png"))
    statuses = ("PASS", "FAIL", "BLOCKED", "NOT RUN")
    groups = sorted({o["group"] for o in run.observations})
    counts = {g: {s: sum(o["group"] == g and o["result"] == s for o in run.observations) for s in statuses} for g in groups}
    counts["total_without_supplementary"] = {s: sum(o["group"] != "supplementary" and o["result"] == s for o in run.observations) for s in statuses}
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    matrix = {
        "pack": "TOOLVAULT V1-D2.E1 browser evidence", "evidence_only": True,
        "source_commit": SOURCE_COMMIT, "source_path": "handoffs/v1-d2-visual-prototype/standalone.html",
        "source_sha256_before": before, "source_sha256_after": after, "source_unchanged": before == after,
        "branch_head_at_capture": head, "captured_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "environment": env, "viewports": [f"{w}x{h}" for w, h in VIEWPORTS], "low_windows": [f"{w}x{h}" for w, h in LOW],
        "reproduce": "PYTHONDONTWRITEBYTECODE=1 python3 handoffs/v1-d2-e1-browser-evidence/capture.py",
        "counts": counts, "observations": run.observations, "recordings": run.videos,
        "screenshots": [{"file": f"screenshots/{p.name}", "sha256": sha256(p)} for p in shots],
    }
    (HERE / "visual-matrix.json").write_text(json.dumps(matrix, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("source unchanged:", before == after)
    print("counts:", json.dumps(counts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
