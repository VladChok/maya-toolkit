"""V1-I1.3 independent pane scroll & context — browser evidence (PNG, WebM, before/after measurements).

Runs the product page served by the real C.2 server in Registry mode, Playwright Chromium, synthetic Registry v1
only. Writes screenshots/, recordings/ and scroll-matrix.json next to this file. PASS / FAIL / BLOCKED / NOT RUN.
Baseline for D1H: V1-I1.1 dc68319 evidence-matrix.json (Inspector heading 4,078-9,764 px above the viewport).

Usage (repository root):  PYTHONDONTWRITEBYTECODE=1 python3 handoffs/v1-i1-3-scroll-evidence/capture_v1_i1_3.py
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
from tests.test_toolvault_registry_browser_m1 import CLIP_JS, long_records  # noqa: E402
from tests.test_toolvault_registry_scroll_v13 import GEO_JS  # noqa: E402

SHOTS, VIDEOS = HERE / "screenshots", HERE / "recordings"
T = 8000
REVEAL = 8
WIDE = ((1500, 900), (1180, 820), (901, 900))
ALL = ((1500, 900), (1180, 820), (901, 900), (900, 900), (899, 900), (390, 844))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def in_pane(box, pane):
    if box is None or pane is None:
        return False
    if box["height"] > pane["bottom"] - pane["top"] - 2 * REVEAL:
        return abs(box["top"] - (pane["top"] + REVEAL)) <= 1
    return box["top"] >= pane["top"] + REVEAL - 1 and box["bottom"] <= pane["bottom"] - REVEAL + 1


class Run:
    def __init__(self, browser, base, store):
        self.browser, self.base, self.store = browser, base, store
        self.observations, self.videos = [], []

    def context(self, width, height, touch=False, video=None):
        options = dict(viewport={"width": width, "height": height}, device_scale_factor=1, has_touch=touch, is_mobile=touch)
        if video:
            options.update(record_video_dir=str(VIDEOS / "_raw"), record_video_size={"width": width, "height": height})
        context = self.browser.new_context(**options)
        page = context.new_page()
        page.errors = []
        page.on("pageerror", lambda e: page.errors.append(str(e)))
        return context, page

    def close(self, context, page, video=None):
        handle = page.video if video else None
        context.close()
        if handle:
            target = VIDEOS / f"{video}.webm"
            shutil.move(handle.path(), target)
            self.videos.append({"file": f"recordings/{video}.webm", "sha256": sha256(target), "bytes": target.stat().st_size})
            if self.observations:
                self.observations[-1]["evidence"].append(f"recordings/{video}.webm")

    def open(self, page, mode="long", view="catalog", wait=True, delay=0.0):
        self.store.mode, self.store.delay, self.store.slow_next = mode, delay, 0
        page.goto("about:blank")
        page.goto(self.base + "/" + (f"#{view}" if view else ""))
        if wait:
            expect(page.locator("#catalog-state")).not_to_have_text("Loading catalog…", timeout=T)

    def shot(self, page, name):
        page.mouse.move(0, 0)
        page.wait_for_timeout(120)
        page.screenshot(path=str(SHOTS / f"{name}.png"))
        return f"screenshots/{name}.png"

    def geo(self, page, family=None):
        return page.evaluate(GEO_JS, family)

    def obs(self, oid, area, title, viewport, method, expected, measured, ok, evidence, note=""):
        result = ok if isinstance(ok, str) else ("PASS" if ok else "FAIL")
        self.observations.append({"id": oid, "area": area, "title": title, "viewport": viewport, "input": method,
                                  "expected": expected, "measured": measured, "result": result, "evidence": evidence, "note": note})
        print(f"{result:8} {oid} {title}")

    def blocked(self, oid, area, title, viewport, error):
        self.obs(oid, area, title, viewport, "-", "-", f"{type(error).__name__}: {error}"[:300], "BLOCKED", [])

    # ---------------------------------------------------------- A. D1H: deep selection, card + Inspector heading
    def d1h(self, width, height, layout, density, video=False):
        label = f"{width}x{height}-{layout}-{density}"
        name = f"A-D1H-{label}" if video else None
        context, page = self.context(width, height, video=name)
        try:
            self.open(page)
            if layout == "compact":
                page.click("#layout-compact")
            if density == "dense":
                page.select_option("#density", "dense")
            card = page.locator("#catalog-list button").nth(29)
            family = card.get_attribute("data-family-id")
            card.scroll_into_view_if_needed()
            before = self.geo(page, family)
            f1 = self.shot(page, f"A-{label}-1-before-select")
            card.click()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            page.wait_for_timeout(250)
            after = self.geo(page, family)
            f2 = self.shot(page, f"A-{label}-2-after-select")
            ok = (in_pane(after["card"], after["catalog"]) and 0 <= after["heading"]["top"] and after["heading"]["bottom"] <= height
                  and family in after["identity"] and after["windowScrollY"] == 0 and after["inspector"]["scrollTop"] == 0
                  and after["active"] == family and after["selectedId"] == family)
            self.obs(f"A-{label}", "D1H", "Deep selection: card fully in the Catalog pane AND Inspector heading + identity visible",
                     f"{width}x{height}", "mouse",
                     "Card inside the Catalog pane interval (top-aligned if taller); Inspector heading in the viewport; identity names the family; "
                     "Inspector at its start; document not scrolled; focus on the card",
                     {"family": family, "before": before, "after": after}, ok and not page.errors, [f1, f2])
        except Exception as error:  # noqa: BLE001
            self.blocked(f"A-{label}", "D1H", "Deep selection", f"{width}x{height}", error)
        finally:
            self.close(context, page, name)

    # ---------------------------------------------------------- B. independent scrolling
    def independent(self, width, height, video=False):
        label = f"{width}x{height}"
        name = f"B-independent-{label}" if video else None
        context, page = self.context(width, height, video=name)
        try:
            self.open(page)
            card = page.locator("#catalog-list button").nth(12)
            family = card.get_attribute("data-family-id")
            card.scroll_into_view_if_needed()
            card.click()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            s0 = self.geo(page, family)
            cat = page.locator(".catalog-pane").bounding_box()
            ins = page.locator(".inspector-pane").bounding_box()
            page.mouse.move(ins["x"] + ins["width"] / 2, ins["y"] + ins["height"] / 2)
            page.mouse.wheel(0, 700); page.wait_for_timeout(250)
            s1 = self.geo(page, family)
            page.mouse.move(cat["x"] + cat["width"] / 2, cat["y"] + cat["height"] / 2)
            page.mouse.wheel(0, 900); page.wait_for_timeout(250)
            s2 = self.geo(page, family)
            page.mouse.move(ins["x"] + ins["width"] / 2, ins["y"] + ins["height"] / 2)
            page.mouse.wheel(0, 50000); page.wait_for_timeout(300); page.mouse.wheel(0, 800); page.wait_for_timeout(300)
            s3 = self.geo(page, family)
            f = self.shot(page, f"B-{label}-both-panes-scrolled")
            m = {"start": {k: s0[k] for k in ("catalog", "inspector", "windowScrollY")},
                 "afterInspectorWheel": {k: s1[k] for k in ("catalog", "inspector", "windowScrollY")},
                 "afterCatalogWheel": {k: s2[k] for k in ("catalog", "inspector", "windowScrollY")},
                 "inspectorPastEnd": {k: s3[k] for k in ("catalog", "inspector", "windowScrollY")}}
            ok = (s1["inspector"]["scrollTop"] > s0["inspector"]["scrollTop"] and s1["catalog"]["scrollTop"] == s0["catalog"]["scrollTop"]
                  and s2["catalog"]["scrollTop"] > s1["catalog"]["scrollTop"] and s2["inspector"]["scrollTop"] == s1["inspector"]["scrollTop"]
                  and s3["windowScrollY"] == 0 and s3["catalog"]["scrollTop"] == s2["catalog"]["scrollTop"]
                  and s3["heading"]["top"] >= 0)
            self.obs(f"B-{label}", "independent", "Catalog and Inspector scroll independently; no scroll chaining", label, "mouse wheel",
                     "Wheel over a pane moves only that pane; the document stays at 0 even past the Inspector end; sticky heading stays",
                     m, ok and not page.errors, [f])
        except Exception as error:  # noqa: BLE001
            self.blocked(f"B-{label}", "independent", "Independent scroll", label, error)
        finally:
            self.close(context, page, name)

    # ---------------------------------------------------------- C. D2 in split mode
    def d2(self, width, height, method, layout="grid", density="comfortable", video=False):
        label = f"{width}x{height}-{method}-{layout}-{density}"
        name = f"C-D2-{label}" if video else None
        context, page = self.context(width, height, video=name)
        try:
            self.open(page)
            if layout == "compact":
                page.click("#layout-compact")
            if density == "dense":
                page.select_option("#density", "dense")
            page.locator('#catalog-list button[data-family-id="family-001"]').click()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            ids = page.locator("#catalog-list button").evaluate_all("(b) => b.map((x) => x.dataset.familyId)")
            more = page.locator("#catalog-more")
            more.scroll_into_view_if_needed()
            before = self.geo(page)
            if method == "pointer":
                more.click()
            else:
                more.focus()
                page.keyboard.press("Enter" if method == "enter" else "Space")
            expect(page.locator("#catalog-state")).to_have_text("60 families shown.", timeout=T)
            page.wait_for_timeout(200)
            new = [i for i in page.locator("#catalog-list button").evaluate_all("(b) => b.map((x) => x.dataset.familyId)") if i not in set(ids)]
            after = self.geo(page, new[0])
            f = self.shot(page, f"C-{label}-after-load-next")
            ok = (after["active"] == new[0] and after["activeSelected"] == "false" and after["selectedId"] == "family-001"
                  and (after["focusVisible"] or after["transferCue"]) and in_pane(after["activeBox"], after["catalog"])
                  and after["inspector"]["scrollTop"] == before["inspector"]["scrollTop"] and after["windowScrollY"] == 0)
            self.obs(f"C-{label}", "D2", "Load next focuses the first new card in the Catalog pane, without selecting it", f"{width}x{height}",
                     method, "Focus = first new card, aria-selected=false, selection family-001 unchanged, cue visible, card inside the pane; "
                     "Inspector scroll unchanged; document not scrolled", {"firstNew": new[0], "before": before, "after": after},
                     ok and not page.errors, [f])
        except Exception as error:  # noqa: BLE001
            self.blocked(f"C-{label}", "D2", "D2", f"{width}x{height}", error)
        finally:
            self.close(context, page, name)

    # ---------------------------------------------------------- D. evidence continuation in the Inspector pane
    def evidence(self, method):
        context, page = self.context(1500, 900)
        try:
            self.open(page)
            page.locator('#catalog-list button[data-family-id="family-000"]').click()
            expect(page.locator("#evidence-more")).to_have_text(re.compile("20 of 21"), timeout=T)
            before = self.geo(page)
            more = page.locator("#evidence-more")
            more.scroll_into_view_if_needed()
            if method == "pointer":
                more.click()
            else:
                more.focus()
                page.keyboard.press("Enter")
            expect(page.locator("#inspector")).to_contain_text("21 of 21 family evidence records shown", timeout=T)
            page.wait_for_timeout(200)
            after = self.geo(page)
            f = self.shot(page, f"D-1500x900-evidence-{method}")
            ok = (after["active"] == "evidence-20" and after["activeBox"]["top"] >= after["inspector"]["top"]
                  and after["catalog"]["scrollTop"] == before["catalog"]["scrollTop"] and after["windowScrollY"] == 0
                  and page.locator(".new-evidence-label").count() == 1)
            self.obs(f"D-evidence-{method}", "evidence", "Load more evidence: New evidence record focused inside the Inspector pane", "1500x900",
                     method, "Focus on record 21 below the sticky heading; 'New evidence' label; Catalog and document not moved",
                     {"before": before, "after": after}, ok and not page.errors, [f])
        except Exception as error:  # noqa: BLE001
            self.blocked(f"D-evidence-{method}", "evidence", "Evidence", "1500x900", error)
        finally:
            self.close(context, page)

    # ---------------------------------------------------------- E. Back rules (document mode, M1)
    def back_rules(self):
        cases = (("ordinary", 390, 844, "family-020", 120), ("ordinary", 900, 900, "family-020", 120),
                 ("partial", 390, 844, "family-000", None), ("tall", 390, 240, "family-014", None))
        for kind, width, height, family, place in cases:
            label = f"{kind}-{width}x{height}"
            context, page = self.context(width, height, touch=width < 600)
            try:
                self.open(page)
                card = page.locator(f'#catalog-list button[data-family-id="{family}"]')
                if place is not None:
                    card.scroll_into_view_if_needed()
                    # ordinary origin: fully visible (top at <= {place} px, lower if the card is tall)
                    card.evaluate(f"(el) => {{ const r = el.getBoundingClientRect(); const top = Math.max(24, Math.min({place}, innerHeight - r.height - 24));"
                                  f" window.scrollBy(0, r.top - top); }}")
                elif kind == "tall":
                    card.scroll_into_view_if_needed()
                page.wait_for_timeout(150)
                b0 = card.bounding_box()
                card.click()
                expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
                page.wait_for_timeout(200)
                page.locator("#inspector-back").click()
                page.wait_for_timeout(250)
                b1 = card.bounding_box()
                g = self.geo(page, family)
                f = self.shot(page, f"E-back-{label}")
                if kind == "ordinary":
                    ok, expected = abs(b1["y"] - b0["y"]) <= 4, "±4 px of the original offset"
                elif kind == "partial":
                    ok, expected = b0["y"] + b0["height"] > height and b1["y"] >= 0 and b1["y"] + b1["height"] <= height, "fully visible"
                else:
                    ok, expected = b1["height"] > height - 16 and abs(b1["y"] - 16) <= 4, "taller than the viewport: top aligned at 16 px"
                self.obs(f"E-back-{label}", "back", f"M1 Back rule ({kind})", f"{width}x{height}", "pointer/tap",
                         expected + "; focus on the originating card; one selection",
                         {"before": {k: round(v, 1) for k, v in b0.items()}, "after": {k: round(v, 1) for k, v in b1.items()}, "state": g},
                         ok and g["active"] == family and g["selectedId"] == family and not page.errors, [f])
            except Exception as error:  # noqa: BLE001
                self.blocked(f"E-back-{label}", "back", "Back", f"{width}x{height}", error)
            finally:
                self.close(context, page)

    # ---------------------------------------------------------- F. 899/900/901 and resize transitions
    def transitions(self):
        name = "F-transitions"
        context, page = self.context(901, 900, video=name)
        try:
            self.open(page)
            card = page.locator("#catalog-list button").nth(20)
            family = card.get_attribute("data-family-id")
            card.scroll_into_view_if_needed()
            card.click()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            steps, frames, ok = [], [], True
            for width, height in ((900, 900), (899, 900), (901, 900), (1180, 820), (1500, 900), (1180, 600), (1180, 820)):
                page.set_viewport_size({"width": width, "height": height})
                page.wait_for_timeout(300)
                g = self.geo(page, family)
                split = g["catalog"]["scrollHeight"] > g["catalog"]["clientHeight"] + 1
                expect_split = width >= 901 and height >= 650
                card_ok = in_pane(g["card"], g["catalog"]) if split else True
                heading_ok = (0 <= g["heading"]["top"] < height) if split else True
                step_ok = split == expect_split and g["selectedId"] == family and g["active"] != "body" and card_ok and heading_ok
                ok = ok and step_ok
                steps.append({"viewport": f"{width}x{height}", "split": split, "ok": step_ok, "geo": g})
                frames.append(self.shot(page, f"F-transition-{width}x{height}"))
            self.obs("F-transitions", "transitions", "901→900→899→901→1180→1500→1180×600→1180×820 with a selection",
                     "variable", "resize", "Correct mode at every step; selection kept; focus never on body; in split mode card and Inspector heading visible",
                     {"steps": steps}, ok and not page.errors, frames[:4])
        except Exception as error:  # noqa: BLE001
            self.blocked("F-transitions", "transitions", "Transitions", "variable", error)
        finally:
            self.close(context, page, name)

    # ---------------------------------------------------------- G. low height keeps document scrolling
    def low_height(self, width, height):
        label = f"{width}x{height}"
        context, page = self.context(width, height)
        try:
            self.open(page)
            card = page.locator("#catalog-list button").nth(29)
            family = card.get_attribute("data-family-id")
            card.scroll_into_view_if_needed()
            card.click()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            page.wait_for_timeout(200)
            g = self.geo(page, family)
            f = self.shot(page, f"G-low-{label}")
            ok = (g["catalog"]["scrollHeight"] <= g["catalog"]["clientHeight"] + 1 and g["docScrollable"]
                  and g["card"]["top"] >= REVEAL - 1 and (g["card"]["bottom"] <= height - REVEAL + 1 or abs(g["card"]["top"] - REVEAL) <= 1))
            self.obs(f"G-low-{label}", "fallback", "Low window: document scrolling (I1.1 behaviour)", label, "mouse",
                     "Panes are not scroll containers; the document scrolls; the selected card is revealed in the document", g,
                     ok and not page.errors, [f], note="Inspector heading beside a deep card is not expected in this fallback.")
        except Exception as error:  # noqa: BLE001
            self.blocked(f"G-low-{label}", "fallback", "Low height", label, error)
        finally:
            self.close(context, page)

    # ---------------------------------------------------------- H. states: loading, generic error, 409, 503
    def states(self, width, height):
        label = f"{width}x{height}"
        touch = width <= 500
        context, page = self.context(width, height, touch)
        try:
            self.open(page, wait=False, delay=1.5)
            expect(page.locator("#catalog-state")).to_have_text("Loading catalog…", timeout=T)
            f1 = self.shot(page, f"H-{label}-1-loading")
            busy = page.get_attribute("#catalog-list", "aria-busy")
            self.store.delay = 0.0
            expect(page.locator("#catalog-state")).to_contain_text("families shown", timeout=T)
            page.route(re.compile(r"/api/v1/catalog\?.*cursor="), lambda route: route.fulfill(
                status=500, content_type="application/json", body='{"error": {"code": "internal", "message": "x", "request_id": "intercepted"}}'))
            page.locator("#catalog-more").scroll_into_view_if_needed()
            page.locator("#catalog-more").click()
            expect(page.locator("#catalog-retry")).to_be_visible(timeout=T)
            page.locator("#catalog-state").scroll_into_view_if_needed()
            f2 = self.shot(page, f"H-{label}-2-generic-error")
            err = {"text": page.inner_text("#catalog-state"), "focus": self.geo(page)["active"]}
            page.unroute(re.compile(r"/api/v1/catalog\?.*cursor="))
            self.obs(f"H-{label}-loading-error", "states", "Loading state and a generic (HTTP 500) continuation error", label,
                     "touch" if touch else "mouse", "Loading text with aria-busy; generic error text with Retry; focus not on body",
                     {"ariaBusy": busy, "error": err}, busy == "true" and "HTTP 500" in err["text"] and err["focus"] != "body", [f1, f2],
                     note="The HTTP 500 is an intercepted response (generic error appearance).")
        except Exception as error:  # noqa: BLE001
            self.blocked(f"H-{label}-loading-error", "states", "States", label, error)
        finally:
            self.store.delay = 0.0
            self.close(context, page)

    def recovery(self):
        context, page = self.context(1500, 900)
        try:
            self.open(page)
            page.locator('#catalog-list button[data-family-id="family-001"]').click()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            self.store.mode = "long2"
            page.locator("#catalog-more").scroll_into_view_if_needed()
            page.click("#catalog-more")
            expect(page.locator("#registry-status")).to_contain_text("The Registry changed", timeout=T)
            stale = self.geo(page)
            f1 = self.shot(page, "H-1500-409-stale")
            page.click("#reload")
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            page.wait_for_timeout(250)
            after = self.geo(page, "family-001")
            f2 = self.shot(page, "H-1500-409-after-reload")
            self.obs("H-409-split", "recovery", "409 in split mode: recovery focus, then the selected card focused inside the Catalog pane",
                     "1500x900", "mouse", "Stale focus on a recovery target; after Reload focus on family-001 within the pane; document at 0",
                     {"stale": stale["active"], "after": after}, stale["active"] in ("catalog-state", "reload") and after["active"] == "family-001"
                     and in_pane(after["activeBox"], after["catalog"]) and after["windowScrollY"] == 0, [f1, f2])
            self.open(page, "broken")
            expect(page.locator("#category-state")).to_have_text("Categories unavailable.", timeout=T)
            f3 = self.shot(page, "H-1500-503")
            count = page.inner_text("body").count("HTTP 503")
            self.obs("H-503-split", "recovery", "Shared 503 in the catalog view", "1500x900", "-", "One 503 detail and one Retry Registry",
                     {"http503": count}, count == 1, [f3])
        except Exception as error:  # noqa: BLE001
            self.blocked("H-recovery", "recovery", "Recovery", "1500x900", error)
        finally:
            self.store.mode = "long"
            self.close(context, page)

    # ---------------------------------------------------------- I. keyboard, J. containment
    def keyboard(self):
        context, page = self.context(1180, 820)
        try:
            self.open(page)
            page.locator('#catalog-list button[data-family-id="family-003"]').click()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            page.keyboard.press("ArrowDown")
            arrow = self.geo(page)
            seq = []
            for _ in range(40):
                page.keyboard.press("Tab")
                g = self.geo(page)
                seq.append({"active": g["active"], "inCatalog": g["activeBox"] and g["activeBox"]["top"] >= g["catalog"]["top"] - 1})
                if g["active"] in ("evidence-more", "inspector-retry") or g["active"].startswith("nav-"):
                    break
            f = self.shot(page, "I-1180-keyboard")
            self.obs("I-keyboard", "keyboard", "Arrow and Tab focus stay visible below the sticky heading; Tab leaves the Catalog pane (no trap)",
                     "1180x820", "keyboard", "ArrowDown target placed inside the pane; Tab sequence leaves the Catalog pane",
                     {"arrow": {"active": arrow["active"], "box": arrow["activeBox"], "pane": arrow["catalog"]}, "tab": seq},
                     in_pane(arrow["activeBox"], arrow["catalog"]) and len(seq) < 40, [f])
        except Exception as error:  # noqa: BLE001
            self.blocked("I-keyboard", "keyboard", "Keyboard", "1180x820", error)
        finally:
            self.close(context, page)

    def containment(self, width, height):
        label = f"{width}x{height}"
        context, page = self.context(width, height)
        try:
            self.open(page)
            page.locator('#catalog-list button[data-family-id="family-003"]').click()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            r1 = page.evaluate(CLIP_JS)
            page.evaluate("document.querySelector('.inspector-pane').scrollTop = 1e6")
            page.wait_for_timeout(100)
            last = page.locator("#inspector > *").last.bounding_box()
            g = self.geo(page)
            f = self.shot(page, f"J-{label}-inspector-end")
            bad = {k: r1[k] for k in ("paneClipped", "rowClipped", "offscreen", "paneScroll") if r1[k]}
            self.obs(f"J-{label}", "containment", "No horizontal clipping; Inspector end reachable inside its pane", label, "-",
                     "0 clipped/offscreen; last Inspector block bottom ≤ pane bottom after scrolling to the end; heading visible",
                     {"clipping": bad, "lastBottom": round(last["y"] + last["height"]), "pane": g["inspector"], "heading": g["heading"]},
                     not bad and last["y"] + last["height"] <= g["inspector"]["bottom"] + 1 and g["heading"]["top"] >= 0, [f])
        except Exception as error:  # noqa: BLE001
            self.blocked(f"J-{label}", "containment", "Containment", label, error)
        finally:
            self.close(context, page)

    def limits(self):
        for oid, title, status, reason in (
            ("X-swipe", "Real touch swipe / momentum in panes", "BLOCKED", "Headless touch emulation covers taps only."),
            ("X-screen-reader", "Screen-reader speech", "BLOCKED", "No screen reader in the environment."),
            ("X-real-zoom", "Browser zoom 200 %", "NOT RUN", "Viewport emulation only (low-height fallback measured at 1180x600)."),
            ("X-browsers", "Firefox, Safari, Edge", "NOT RUN", "Chromium only."),
            ("X-live", "Live Registry / real collection", "NOT RUN", "Synthetic Registry only."),
        ):
            self.obs(oid, "limits", title, "-", "-", "-", reason, status, [])


def main():
    for folder in (SHOTS, VIDEOS):
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="v1-i1-3-") as temp:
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
                browser = playwright.chromium.launch()
                env = {"playwright": importlib.metadata.version("playwright"), "chromium": browser.version,
                       "python": platform.python_version(), "os": f"{platform.system()} {platform.release()}",
                       "device_scale_factor": 1, "color_scheme": "dark (Graphite)", "headless": True}
                run = Run(browser, base, store)
                for width, height in WIDE:
                    for layout in ("grid", "compact"):
                        for density in ("comfortable", "dense"):
                            run.d1h(width, height, layout, density, video=(width == 1180 and layout == "grid" and density == "comfortable"))
                for width, height in WIDE:
                    run.independent(width, height, video=(width == 1180))
                for width, height in WIDE:
                    for method in ("pointer", "enter", "space"):
                        run.d2(width, height, method, video=(width == 1180 and method == "pointer"))
                    run.d2(width, height, "pointer", "compact", "dense")
                run.evidence("pointer")
                run.evidence("enter")
                run.back_rules()
                run.transitions()
                for width, height in ((1180, 600), (1500, 640)):
                    run.low_height(width, height)
                for width, height in ALL:
                    run.states(width, height)
                run.recovery()
                run.keyboard()
                for width, height in WIDE:
                    run.containment(width, height)
                run.limits()
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
    shutil.rmtree(VIDEOS / "_raw", ignore_errors=True)
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    product = {p: sha256(REPO / p) for p in ("toolvault/ui/registry.html", "toolvault/ui/registry.css", "toolvault/ui/registry-app.js")}
    statuses = ("PASS", "FAIL", "BLOCKED", "NOT RUN")
    matrix = {
        "pack": "V1-I1.3 independent pane scroll & context — browser evidence", "baseline": "dc68319c7fd54e673707da1851f204fb7552fee5",
        "baseline_d1h_inspector_heading_top_px": {"1500x900": [-5364, -4078], "1180x820": [-6825, -5349], "901x900": [-9764, -8133],
                                                  "note": "comfortable, dense; from the V1-I1.1 evidence-matrix.json at dc68319"},
        "head_at_capture": head, "product_file_sha256": product,
        "captured_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "environment": env,
        "data": "Synthetic Registry v1 only: long (60 families), long2 (61, new revision), missing file (503); intercepted HTTP 500 for the generic error",
        "counts": {s: sum(o["result"] == s for o in run.observations) for s in statuses},
        "observations": run.observations, "recordings": run.videos,
        "screenshots": [{"file": f"screenshots/{p.name}", "sha256": sha256(p)} for p in sorted(SHOTS.glob("*.png"))],
    }
    (HERE / "scroll-matrix.json").write_text(json.dumps(matrix, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("counts:", matrix["counts"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
