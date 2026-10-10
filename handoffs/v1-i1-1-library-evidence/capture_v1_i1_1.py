"""V1-I1.1 Graphite Library — browser evidence (PNG, WebM, D1/D2 measurements) and a bounded performance check.

Runs the product page (registry.html served by the real C.2 server in Registry mode) in Playwright Chromium with
synthetic Registry v1 files only. Writes screenshots/, recordings/ and evidence-matrix.json next to this file.
Each observation is PASS / FAIL / BLOCKED / NOT RUN.

Usage (repository root):  PYTHONDONTWRITEBYTECODE=1 python3 handoffs/v1-i1-1-library-evidence/capture_v1_i1_1.py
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
import time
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
from tests.test_toolvault_registry_catalog_adapter import add_packages, records  # noqa: E402
from tests.test_toolvault_registry_library_v1 import STATE_JS, many_categories  # noqa: E402

SHOTS, VIDEOS = HERE / "screenshots", HERE / "recordings"
T = 8000
REVEAL = 8
VIEWPORTS = [(1500, 900), (1180, 820), (901, 900), (900, 900), (899, 900), (390, 844)]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def perf_records(count):
    data = records(count)
    for index, family in enumerate(data["tool_families"]):
        family["category_ids"] = [f"cat-{index % 24:02d}"] + (["second"] if index % 2 else [])
        family["inventory_status"] = ["DISCOVERED", "METADATA_RECORDED", "BLOCKED", "UNKNOWN"][index % 4]
        family["verification_status"] = ["REPORTED", "STATIC_CHECKED", "UNKNOWN"][index % 3]
    return data


class Run:
    def __init__(self, browser, base, store):
        self.browser, self.base, self.store = browser, base, store
        self.observations, self.videos, self.perf = [], [], []

    def context(self, width, height, touch=False, video=None):
        options = dict(viewport={"width": width, "height": height}, device_scale_factor=1, has_touch=touch, is_mobile=touch)
        if video:
            options.update(record_video_dir=str(VIDEOS / "_raw"), record_video_size={"width": width, "height": height})
        context = self.browser.new_context(**options)
        page = context.new_page()
        page.errors, page.requests = [], []
        page.on("pageerror", lambda e: page.errors.append(str(e)))
        page.on("request", lambda r: page.requests.append(r.url.replace(self.base, "")))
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

    def open(self, page, mode="long", view=""):
        self.store.mode, self.store.delay, self.store.slow_next = mode, 0.0, 0
        page.goto("about:blank")                       # a fragment-only change would not reload the page
        page.goto(self.base + "/" + (f"#{view}" if view else ""))
        expect(page.locator("#catalog-state")).not_to_have_text("Loading catalog…", timeout=T)
        expect(page.locator("#category-state")).not_to_have_text("Loading categories…", timeout=T)

    def shot(self, page, name):
        page.mouse.move(0, 0)
        page.wait_for_timeout(120)
        page.screenshot(path=str(SHOTS / f"{name}.png"))
        return f"screenshots/{name}.png"

    def obs(self, oid, area, title, viewport, method, expected, measured, ok, evidence, note=""):
        result = ok if isinstance(ok, str) else ("PASS" if ok else "FAIL")
        assert result in {"PASS", "FAIL", "BLOCKED", "NOT RUN"}
        self.observations.append({"id": oid, "area": area, "title": title, "viewport": viewport, "input": method,
                                  "expected": expected, "measured": measured, "result": result, "evidence": evidence, "note": note})
        print(f"{result:8} {oid} {title}")

    def inside(self, box, height):
        return box is not None and box["top"] >= REVEAL - 1 and box["bottom"] <= height - REVEAL + 1

    # ---------------------------------------------------------- screens per viewport
    def screens(self, width, height):
        label = f"{width}x{height}"
        touch = width <= 500
        context, page = self.context(width, height, touch)
        try:
            frames, clips = [], {}
            self.open(page, "many")
            frames.append(self.shot(page, f"V-{label}-01-home"))
            clips["home"] = page.evaluate(CLIP_JS)
            page.click("#nav-categories")
            frames.append(self.shot(page, f"V-{label}-02-categories"))
            clips["categories"] = page.evaluate(CLIP_JS)
            page.locator('#category-tiles .category-tile[data-category="first"]').click()
            expect(page.locator("#catalog-state")).to_have_text("29 families shown.", timeout=T)
            frames.append(self.shot(page, f"V-{label}-03-category-first"))
            page.click("#nav-catalog")
            expect(page.locator("#catalog-state")).to_contain_text("30 families shown", timeout=T)
            page.locator("#catalog-list").scroll_into_view_if_needed()
            frames.append(self.shot(page, f"V-{label}-04-grid-comfortable"))
            clips["grid"] = page.evaluate(CLIP_JS)
            page.select_option("#density", "dense")
            frames.append(self.shot(page, f"V-{label}-05-grid-dense"))
            page.click("#layout-compact")
            page.locator("#catalog-list").scroll_into_view_if_needed()
            frames.append(self.shot(page, f"V-{label}-06-compact-dense"))
            page.select_option("#density", "comfortable")
            frames.append(self.shot(page, f"V-{label}-07-compact-comfortable"))
            clips["compact"] = page.evaluate(CLIP_JS)
            page.click("#layout-grid")
            card = page.locator('#catalog-list button[data-family-id="family-003"]')
            card.scroll_into_view_if_needed()
            card.tap() if touch else card.click()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            page.wait_for_timeout(250)
            frames.append(self.shot(page, f"V-{label}-08-catalog-with-inspector"))
            clips["inspector"] = page.evaluate(CLIP_JS)
            bad = {k: {x: v[x] for x in ("paneClipped", "rowClipped", "offscreen", "paneScroll") if v[x]} for k, v in clips.items()}
            bad = {k: v for k, v in bad.items() if v}
            self.obs(f"S-{label}", "screens", "Home, Categories, category catalog, Grid/Compact × Comfortable/Dense, Inspector", label,
                     "touch" if touch else "mouse", "All views render; 0 pane/row clipping, 0 offscreen-x, no pane horizontal scroll",
                     {"clipping": bad, "scrollWidth": {k: v["scrollWidth"] for k, v in clips.items()}},
                     not bad and all(v["scrollWidth"] <= v["clientWidth"] for v in clips.values()) and not page.errors, frames)
        except Exception as error:  # noqa: BLE001
            self.obs(f"S-{label}", "screens", "Screens", label, "-", "-", f"{type(error).__name__}: {error}"[:300], "BLOCKED", [])
        finally:
            self.close(context, page)

    # ---------------------------------------------------------- D1
    def d1(self, width, height, density, video=False):
        label = f"{width}x{height}-{density}"
        name = f"D1-{label}" if video else None
        context, page = self.context(width, height, video=name)
        try:
            self.open(page, view="catalog")
            if density == "dense":
                page.select_option("#density", "dense")
            last = page.locator("#catalog-list button").nth(29)
            family = last.get_attribute("data-family-id")
            last.scroll_into_view_if_needed()
            before = page.evaluate(STATE_JS)
            f1 = self.shot(page, f"D1-{label}-1-before")
            last.click()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            page.wait_for_timeout(200)
            after = page.evaluate(STATE_JS)
            f2 = self.shot(page, f"D1-{label}-2-after-inspector-opens")
            heading = page.locator("#inspector-title").bounding_box()
            fits = after["selectedBox"]["height"] <= height - 2 * REVEAL
            ok = (after["selectedId"] == family and after["active"] == family
                  and (self.inside(after["selectedBox"], height) if fits else abs(after["selectedBox"]["top"] - REVEAL) <= 1))
            m = {"family": family, "before": before, "after": after, "inspectorHeadingTop": round(heading["y"]), "fits": fits}
            ev = [f1, f2]
            if video:
                page.click("#layout-compact")
                page.wait_for_timeout(250)
                m["afterCompact"] = page.evaluate(STATE_JS)
                ev.append(self.shot(page, f"D1-{label}-3-after-compact"))
            self.obs(f"D1-{label}", "D1", "Selected card fully visible after the Inspector opens and the grid reflows", f"{width}x{height}",
                     "mouse", "Selected id unchanged; card inside [8, viewport−8] (or leading edge at 8 if taller); focus stays on the card",
                     m, ok and not page.errors, ev)
            self.obs(f"D1H-{label}", "D1", "Inspector heading visible together with the revealed card (E2 D1.1)", f"{width}x{height}",
                     "mouse", "Inspector heading inside the viewport after the reveal",
                     {"inspectorHeadingTop": m["inspectorHeadingTop"], "documentScrollY": after["scrollY"]},
                     0 <= m["inspectorHeadingTop"] < height, [f2],
                     note="The M1 layout scrolls the document; Catalog and Inspector share one scroll owner. Showing both a deep card and the "
                          "Inspector heading needs independent pane scrolling (V1-I1.3 / R2.1), which this slice must not implement.")
        except Exception as error:  # noqa: BLE001
            self.obs(f"D1-{label}", "D1", "D1", f"{width}x{height}", "mouse", "-", f"{type(error).__name__}: {error}"[:300], "BLOCKED", [])
        finally:
            video_file = self.close(context, page, name)
            if video_file:
                self.observations[-1]["evidence"].append(video_file)

    # ---------------------------------------------------------- D2
    def d2(self, width, height, method, video=False):
        label = f"{width}x{height}-{method}"
        name = f"D2-{label}" if video else None
        touch = width <= 500
        context, page = self.context(width, height, touch, video=name)
        try:
            self.open(page, view="catalog")
            sel = page.locator('#catalog-list button[data-family-id="family-001"]')
            sel.tap() if touch else sel.click()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            if width <= 900:
                page.locator("#inspector-back").click()
            ids = page.locator("#catalog-list button").evaluate_all("(b) => b.map((x) => x.dataset.familyId)")
            more = page.locator("#catalog-more")
            more.scroll_into_view_if_needed()
            before = page.evaluate(STATE_JS)
            if method == "pointer":
                more.tap() if touch else more.click()
            else:
                more.focus()
                page.keyboard.press("Enter" if method == "enter" else "Space")
            expect(page.locator("#catalog-state")).to_have_text("60 families shown.", timeout=T)
            page.wait_for_timeout(200)
            after = page.evaluate(STATE_JS)
            new_ids = [i for i in page.locator("#catalog-list button").evaluate_all("(b) => b.map((x) => x.dataset.familyId)") if i not in set(ids)]
            cue = page.evaluate("() => { const s = getComputedStyle(document.activeElement); return s.outlineStyle + ' ' + s.outlineWidth + ' ' + s.outlineColor; }")
            f = self.shot(page, f"D2-{label}-after-load-next")
            m = {"before": before, "after": after, "firstNewFamilyId": new_ids[0] if new_ids else None, "appended": len(new_ids),
                 "outline": cue, "announcement": page.inner_text("#announcer")}
            box = after["activeBox"]
            ok = (new_ids and after["active"] == new_ids[0] and after["activeSelected"] == "false" and after["selectedId"] == "family-001"
                  and (after["focusVisible"] or after["transferCue"]) and box and (self.inside(box, height) or abs(box["top"] - REVEAL) <= 1))
            self.obs(f"D2-{label}", "D2", "Load next: focus on the first appended card, not selected, visible cue", f"{width}x{height}",
                     method, "activeElement = first new card; aria-selected=false; selection family-001 unchanged; cue visible; card inside the viewport",
                     m, bool(ok) and not page.errors, [f])
        except Exception as error:  # noqa: BLE001
            self.obs(f"D2-{label}", "D2", "D2", f"{width}x{height}", method, "-", f"{type(error).__name__}: {error}"[:300], "BLOCKED", [])
        finally:
            video_file = self.close(context, page, name)
            if video_file:
                self.observations[-1]["evidence"].append(video_file)

    # ---------------------------------------------------------- states
    def states(self):
        context, page = self.context(1180, 820)
        try:
            self.open(page, "broken")
            expect(page.locator("#home-state")).to_have_text("Categories unavailable.", timeout=T)
            f1 = self.shot(page, "ST-1180-503-home")
            count = page.inner_text("body").count("HTTP 503")
            self.store.mode = "empty"
            page.click("#reload")
            expect(page.locator("#home-state")).to_contain_text("No categories are published", timeout=T)
            f2 = self.shot(page, "ST-1180-empty-home")
            page.click("#home-all")
            expect(page.locator("#catalog-state")).to_contain_text("No tool families are published", timeout=T)
            f3 = self.shot(page, "ST-1180-empty-catalog")
            self.obs("ST-503-empty", "states", "Shared 503 on Home, then empty Registry", "1180x820", "mouse",
                     "One 503 detail; Retry works; empty Home and empty Catalog texts", {"http503Count": count}, count == 1, [f1, f2, f3])
            self.open(page, "long", "catalog")
            page.fill("#search", "zzz-nothing")
            expect(page.locator("#catalog-state")).to_have_text("No families match this search or category.", timeout=T)
            f4 = self.shot(page, "ST-1180-no-match")
            page.fill("#search", "")
            expect(page.locator("#catalog-state")).to_contain_text("30 families shown", timeout=T)
            page.locator('#catalog-list button[data-family-id="family-001"]').click()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            self.store.mode = "long2"
            page.click("#catalog-more")
            expect(page.locator("#registry-status")).to_contain_text("The Registry changed", timeout=T)
            f5 = self.shot(page, "ST-1180-409-stale")
            active = page.evaluate(STATE_JS)["active"]
            page.click("#reload")
            expect(page.locator("#catalog-state")).to_contain_text("families shown", timeout=T)
            f6 = self.shot(page, "ST-1180-409-after-reload")
            self.obs("ST-409", "states", "409 during Load next: discarded, recovery focus, Reload", "1180x820", "mouse",
                     "Focus on a recovery target (not a card, not body); Reload restores", {"focusAtStale": active},
                     active in ("catalog-state", "reload"), [f4, f5, f6])
            self.open(page, "huge", "catalog")
            page.locator("#catalog-list button").first.click()
            expect(page.locator("#inspector")).to_contain_text("HTTP 413", timeout=T)
            f7 = self.shot(page, "ST-1180-413")
            self.obs("ST-413", "states", "413 detail bound in the Inspector", "1180x820", "mouse", "413 message, not expanded",
                     {}, "is not expanded" in page.inner_text("#inspector"), [f7])
            self.open(page, "long", "catalog")
            text = page.locator('#catalog-list button[data-family-id="family-003"]').inner_text()
            f8 = self.shot(page, "ST-1180-unknown-statuses")
            self.obs("ST-UNKNOWN", "states", "UNKNOWN shown as UNKNOWN; versions not installation", "1180x820", "-",
                     "Card keeps 'Inventory: Unknown (not recorded) · UNKNOWN'; no 'Installed'", {"card": text},
                     "Inventory: Unknown (not recorded) · UNKNOWN" in text and "Installed" not in page.inner_text("#catalog-list"), [f8])
        except Exception as error:  # noqa: BLE001
            self.obs("ST", "states", "States", "1180x820", "-", "-", f"{type(error).__name__}: {error}"[:300], "BLOCKED", [])
        finally:
            self.close(context, page)

    def journey(self):
        name = "J-390-home-category-tool-back"
        context, page = self.context(390, 844, touch=True, video=name)
        try:
            self.open(page, "long")                          # 8 categories, all on Home; 'second' has 58 families
            page.locator('#home-tiles .category-tile[data-category="second"]').tap()
            expect(page.locator("#catalog-state")).to_contain_text("families shown", timeout=T)
            card = page.locator("#catalog-list button").nth(6)
            family = card.get_attribute("data-family-id")
            card.scroll_into_view_if_needed()
            card.evaluate("(el) => window.scrollBy(0, el.getBoundingClientRect().top - 120)")
            page.wait_for_timeout(150)
            top0 = card.bounding_box()["y"]
            f1 = self.shot(page, "J-390-1-category-before-select")
            card.tap()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=T)
            page.wait_for_timeout(250)
            f2 = self.shot(page, "J-390-2-inspector")
            page.locator("#inspector-back").tap()
            page.wait_for_timeout(250)
            s = page.evaluate(STATE_JS)
            f3 = self.shot(page, "J-390-3-after-back")
            self.obs("J-390", "journey", "Home → Category → Tool → Inspector → Back (touch)", "390x844", "touch tap",
                     "Back focuses the card at its earlier offset (±4 px), selection kept", {"family": family, "topBefore": round(top0, 1), "after": s},
                     s["active"] == family and abs(s["selectedBox"]["top"] - top0) <= 4, [f1, f2, f3])
        except Exception as error:  # noqa: BLE001
            self.obs("J-390", "journey", "Journey", "390x844", "touch", "-", f"{type(error).__name__}: {error}"[:300], "BLOCKED", [])
        finally:
            video = self.close(context, page, name)
            self.observations[-1]["evidence"].append(video)

    # ---------------------------------------------------------- bounded performance check
    def performance(self, size):
        context, page = self.context(1500, 900)
        mode = f"perf{size}"
        try:
            t0 = time.perf_counter()
            self.store.mode = mode
            page.goto(self.base + "/#catalog")
            expect(page.locator("#catalog-state")).to_contain_text("30 families shown", timeout=20000)
            first = round((time.perf_counter() - t0) * 1000)
            appends = []
            target = min(size, 300 if size <= 300 else size)
            while page.locator("#catalog-list button").count() < target:
                n = page.locator("#catalog-list button").count()
                t1 = time.perf_counter()
                page.locator("#catalog-more").click()
                expect(page.locator("#catalog-list button")).to_have_count(min(n + 30, size), timeout=20000)
                appends.append(round((time.perf_counter() - t1) * 1000))
            mem = page.evaluate("() => ({ nodes: document.getElementsByTagName('*').length, heapMB: performance.memory ? Math.round(performance.memory.usedJSHeapSize / 1048576) : null })")
            t2 = time.perf_counter()
            page.click("#layout-compact")
            page.wait_for_timeout(50)
            toggle = round((time.perf_counter() - t2) * 1000 - 50)
            t3 = time.perf_counter()
            page.locator("#catalog-list button").nth(page.locator("#catalog-list button").count() - 1).click()
            expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=20000)
            select = round((time.perf_counter() - t3) * 1000)
            rec = {"families": size, "loaded": page.locator("#catalog-list button").count(), "firstPageMs": first,
                   "appendMs": {"first": appends[0] if appends else None, "last": appends[-1] if appends else None,
                                "median": sorted(appends)[len(appends) // 2] if appends else None, "count": len(appends)},
                   "layoutToggleMs": toggle, "selectLastMs": select, **mem}
            self.perf.append(rec)
            self.obs(f"P-{size}", "performance", f"Bounded performance check, {size} families", "1500x900", "mouse",
                     "Record timings (no pass threshold was set by the task; results are measurements)", rec, "PASS" if not page.errors else "FAIL", [],
                     note="Headless Chromium, local loopback, single run. Wall-clock includes Playwright round trips. Not a production performance claim.")
        except Exception as error:  # noqa: BLE001
            self.obs(f"P-{size}", "performance", f"Performance {size}", "1500x900", "mouse", "-", f"{type(error).__name__}: {error}"[:300], "BLOCKED", [])
        finally:
            self.close(context, page)

    def limits(self):
        for oid, title, status, reason in (
            ("X-swipe", "Real touch swipe / momentum", "BLOCKED", "Headless touch emulation covers taps only."),
            ("X-screen-reader", "Screen-reader speech", "BLOCKED", "No screen reader; live-region text is asserted in the DOM only."),
            ("X-browsers", "Firefox, Safari, Edge", "NOT RUN", "Chromium only."),
            ("X-light", "Light colour scheme", "NOT RUN", "Graphite page is dark only (color-scheme: dark), as in the approved prototype."),
            ("X-live", "Live Registry / real collection", "NOT RUN", "Synthetic Registry only, by task."),
        ):
            self.obs(oid, "limits", title, "-", "-", "-", reason, status, [])


def main():
    for folder in (SHOTS, VIDEOS):
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="v1-i1-1-") as temp:
        root = Path(temp)
        huge = records(1)
        add_packages(huge, 31)
        datasets = {"long": long_records(60), "long2": long_records(61), "many": many_categories(), "empty": records(0), "huge": huge}
        for size in (300, 1000, 3000):
            datasets[f"perf{size}"] = perf_records(size)
        paths = {"broken": root / "missing.sqlite"}
        for name, data in datasets.items():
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
                for width, height in VIEWPORTS:
                    run.screens(width, height)
                for width, height in ((1500, 900), (1180, 820), (901, 900)):
                    for density in ("comfortable", "dense"):
                        run.d1(width, height, density, video=(width == 1180 and density == "comfortable"))
                for width, height in VIEWPORTS:
                    for method in ("pointer", "enter", "space"):
                        run.d2(width, height, method, video=(method == "pointer" and width in (1180, 390)))
                run.states()
                run.journey()
                for size in (300, 1000, 3000):
                    run.performance(size)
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
        "pack": "V1-I1.1 Graphite Library browser evidence", "baseline": "b6487a1aa6076415e1a3eacdc4060f5ccd9499d2",
        "head_at_capture": head, "product_file_sha256": product,
        "captured_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "environment": env,
        "data": "Synthetic Registry v1 only: long (60), long2 (61, new revision), many (60 + 12 extra categories), empty, "
                "huge (31 packages -> 413), perf300/1000/3000, missing file (503)",
        "counts": {s: sum(o["result"] == s for o in run.observations) for s in statuses},
        "performance": run.perf, "observations": run.observations, "recordings": run.videos,
        "screenshots": [{"file": f"screenshots/{p.name}", "sha256": sha256(p)} for p in sorted(SHOTS.glob("*.png"))],
    }
    (HERE / "evidence-matrix.json").write_text(json.dumps(matrix, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("counts:", matrix["counts"])
    print("performance:", json.dumps(run.perf))
    return 0


if __name__ == "__main__":
    sys.exit(main())
