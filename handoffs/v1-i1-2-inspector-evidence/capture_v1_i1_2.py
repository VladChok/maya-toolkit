"""V1-I1.2 Graphite Inspector — browser evidence (PNG, WebM, measurements).

Inspector scenarios (I-*): section order and identity at 1500/1180/901/900/899/390 px in Grid+Comfortable and
Compact+Dense, bounded "Show all" lists for registered versions and claims (pointer and keyboard), evidence
continuation to the end, UNKNOWN / empty record, Registry-field vs confirmed-property wording, 413 / 409 / 503,
sticky identity while reading, reading position across resize, keyboard order through the Inspector.

Regression (I1.3.1 scenarios re-run unchanged on the I1.2 code by importing the I1.3.1 capture): D1H, resize with
the Catalog or the Inspector active, 899/900/901 transitions, Tab / Shift+Tab routes, independent scroll, D2,
Evidence Load More, M1 Back, 409/503 recovery, low-height fallback, containment, limits.

Product page served by the real C.2 server in Registry mode, Playwright Chromium, synthetic Registry v1 only.
Writes screenshots/, recordings/ and inspector-matrix.json next to this file. PASS / FAIL / BLOCKED / NOT RUN.

Usage (repository root):  PYTHONDONTWRITEBYTECODE=1 python3 handoffs/v1-i1-2-inspector-evidence/capture_v1_i1_2.py
"""
import importlib.metadata
import importlib.util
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
from tests.test_toolvault_registry_browser_m1 import CLIP_JS, long_records  # noqa: E402
from tests.test_toolvault_registry_catalog_adapter import add_packages, records  # noqa: E402
from tests.test_toolvault_registry_inspector_v12 import EMPTY, FULL, SECTIONS, inspector_records  # noqa: E402
from tests.test_toolvault_registry_scroll_v131 import FOCUS_JS  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "capture_v131", REPO / "handoffs" / "v1-i1-3-1-hardening-evidence" / "capture_v1_i1_3_1.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
base.SHOTS, base.VIDEOS = HERE / "screenshots", HERE / "recordings"   # regression output goes into this pack
SHOTS, VIDEOS = base.SHOTS, base.VIDEOS
T = base.T
ALL = base.ALL
WIDE = base.WIDE

HEADINGS_JS = """() => [...document.querySelectorAll('#inspector > section > .section-title')]
  .map((h) => h.querySelector('.section-name').firstChild.textContent)"""
VISIBLE_JS = """(id) => [...document.querySelectorAll('#' + id + ' > li')].filter((li) => !li.hidden && li.getClientRects().length).length"""


class InspectorRun(base.Run):
    def select(self, page, family):
        page.click(f'#catalog-list button[data-family-id="{family}"]')
        expect(page.locator("#inspector .insp-identity .registry-id")).to_have_text(family, timeout=T)
        page.wait_for_timeout(200)

    def headings(self, page):
        return page.evaluate(HEADINGS_JS)

    # ---------------------------------------------------------- I-A: structure at every viewport, layout, density
    def structure(self, width, height, layout, density):
        label = f"{width}x{height}-{layout}-{density}"
        context, page = self.context(width, height)
        try:
            self.open(page, "full")
            if layout == "compact":
                page.click("#layout-compact")
            if density == "dense":
                page.select_option("#density", "dense")
            self.select(page, FULL)
            geo = self.geo(page, FULL)
            f1 = self.shot(page, f"I-{label}-1-top")
            page.click("#versions-toggle")
            page.click("#claims-toggle")
            page.click("#evidence-more")
            expect(page.locator("#inspector")).to_contain_text("24 of 24 family evidence records shown", timeout=T)
            clip = page.evaluate(CLIP_JS)
            sections = self.headings(page)
            dense = page.evaluate("document.getElementById('inspector').classList.contains('density-dense')")
            measured = {"sections": sections, "identity": page.inner_text("#inspector-identity"), "geo": geo,
                        "densityClass": dense, "clip": {k: clip[k] for k in ("paneClipped", "offscreen", "paneScroll")},
                        "scrollWidth": clip["scrollWidth"], "clientWidth": clip["clientWidth"],
                        "versionsShown": page.evaluate(VISIBLE_JS, "package-list"), "claimsShown": page.evaluate(VISIBLE_JS, "claim-list"),
                        "evidenceShown": page.locator("#evidence-list > li").count()}
            card_ok = width <= 900 or base.in_pane(geo["card"], geo["catalog"])
            ok = (sections == SECTIONS and measured["identity"] == f"Tool 001 · {FULL}" and dense == (density == "dense")
                  and not any(measured["clip"].values()) and clip["scrollWidth"] <= clip["clientWidth"] and card_ok
                  and measured["versionsShown"] == 30 and measured["claimsShown"] == 30 and measured["evidenceShown"] == 24)
            self.obs(f"I-A-{label}", "structure", "Section order, identity, density, containment with every list fully expanded",
                     f"{width}x{height}", "mouse",
                     "7 sections in order; sticky identity names the family; Inspector density follows the control; no clipping or "
                     "horizontal scroll with 30 versions, 30 claims and 24 evidence records; selected card stays placed (split)",
                     measured, ok and not page.errors, [f1])
        except Exception as error:  # noqa: BLE001
            self.blocked(f"I-A-{label}", "structure", "Inspector structure", f"{width}x{height}", error)
        finally:
            self.close(context, page)

    # ---------------------------------------------------------- I-B: bounded lists, pointer and keyboard
    def bounded(self, width, height, video=False):
        name = f"I-show-all-{width}x{height}" if video else None
        context, page = self.context(width, height, video=name)
        try:
            self.open(page, "full")
            self.select(page, FULL)
            steps = []
            evidence = []
            for list_id, toggle, method in (("package-list", "versions-toggle", "pointer"), ("claim-list", "claims-toggle", "keyboard")):
                button = page.locator(f"#{toggle}")
                before = {"shown": page.evaluate(VISIBLE_JS, list_id), "text": button.inner_text(), "expanded": button.get_attribute("aria-expanded")}
                if method == "pointer":
                    button.click()
                else:
                    button.focus()
                    page.keyboard.press("Enter")
                page.wait_for_timeout(200)
                opened = {"shown": page.evaluate(VISIBLE_JS, list_id), "focus": page.evaluate(FOCUS_JS),
                          "anchor": page.evaluate("document.activeElement.dataset.anchor"),
                          "expected": page.evaluate(f"document.querySelectorAll('#{list_id} > li')[5].dataset.anchor")}
                evidence.append(self.shot(page, f"I-{width}x{height}-{toggle}-opened"))
                button.focus()
                page.keyboard.press("Enter")
                page.wait_for_timeout(200)
                closed = {"shown": page.evaluate(VISIBLE_JS, list_id), "focus": page.evaluate(FOCUS_JS)}
                steps.append({"list": list_id, "method": method, "before": before, "opened": opened, "closed": closed})
            ok = all(s["before"]["shown"] == 5 and s["before"]["expanded"] == "false" and s["opened"]["shown"] == 30
                     and s["opened"]["anchor"] == s["opened"]["expected"] and s["opened"]["focus"]["visible"]
                     and s["closed"]["shown"] == 5 and s["closed"]["focus"]["visible"]
                     and s["closed"]["focus"]["name"].startswith("button#") for s in steps)
            self.obs(f"I-B-{width}x{height}", "bounded-lists", "Show all / Show first 5 for versions (pointer) and claims (keyboard)",
                     f"{width}x{height}", "mouse + keyboard",
                     "5 of 30 shown; expanding shows 30 and focuses the first newly shown record, visible in its scroll owner; "
                     "collapsing shows 5 and keeps focus on the visible toggle; no request",
                     {"steps": steps}, ok and not page.errors, evidence)
        except Exception as error:  # noqa: BLE001
            self.blocked(f"I-B-{width}x{height}", "bounded-lists", "Show all", f"{width}x{height}", error)
        finally:
            self.close(context, page, name)

    # ---------------------------------------------------------- I-C: evidence continuation to the end
    def evidence_end(self, width, height):
        context, page = self.context(width, height)
        try:
            self.open(page, "full")
            self.select(page, FULL)
            page.locator("#evidence-more").focus()
            page.keyboard.press("Enter")
            expect(page.locator("#inspector")).to_contain_text("24 of 24 family evidence records shown", timeout=T)
            page.wait_for_timeout(200)
            focus = page.evaluate(FOCUS_JS)
            f1 = self.shot(page, f"I-{width}x{height}-evidence-boundary")
            page.locator('#inspector section[data-section="unavailable"]').scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            f2 = self.shot(page, f"I-{width}x{height}-inspector-end")
            text = page.inner_text("#inspector")
            measured = {"focus": focus, "boundaryLabels": page.locator("#evidence-list .new-evidence-label").count(),
                        "allShown": "All family evidence records are shown." in text,
                        "unavailableCount": text.count("Unavailable in Registry mode"),
                        "identity": page.inner_text("#inspector-identity")}
            ok = (focus["name"].startswith("li[evidence=20]") and focus["visible"] and measured["boundaryLabels"] == 1
                  and measured["allShown"] and measured["unavailableCount"] == 5 and measured["identity"] == f"Tool 001 · {FULL}")
            self.obs(f"I-C-{width}x{height}", "evidence", "Evidence continuation 20 -> 24, New evidence boundary, end of Inspector",
                     f"{width}x{height}", "keyboard",
                     "Focus on record 21 (index 20), visible; one New evidence label; end message; 5 unavailable fields; identity sticky",
                     measured, ok and not page.errors, [f1, f2])
        except Exception as error:  # noqa: BLE001
            self.blocked(f"I-C-{width}x{height}", "evidence", "Evidence end", f"{width}x{height}", error)
        finally:
            self.close(context, page)

    # ---------------------------------------------------------- I-D: Registry fields vs confirmed properties; UNKNOWN / empty
    def semantics(self, width, height):
        context, page = self.context(width, height)
        try:
            self.open(page, "full")
            self.select(page, FULL)
            verification = page.inner_text('#inspector section[data-section="verification"]')
            f1 = self.shot(page, f"I-{width}x{height}-verified-record")
            self.select(page, "family-000")
            non_verified = page.inner_text("#inspector")
            self.select(page, EMPTY)
            empty = page.inner_text("#inspector")
            f2 = self.shot(page, f"I-{width}x{height}-unknown-empty")
            forbidden = [w for w in ("Installed:", "Compatible:", "Installed ·", "Compatible ·", "Compatible with Maya", "Installed version")
                         if w in non_verified or w in empty]
            measured = {"verification": verification, "familyZeroHasVerified": "Verified" in non_verified or "VERIFIED" in non_verified,
                        "emptyText": empty[:1200], "forbidden": forbidden}
            ok = ("Verified · VERIFIED" in verification and "does not re-check it" in verification and not measured["familyZeroHasVerified"]
                  and empty.count("Unknown (not recorded) · UNKNOWN") == 2 and "No package versions are registered" in empty
                  and "No claims are recorded" in empty and "No family-scoped evidence is recorded." in empty and not forbidden)
            self.obs(f"I-D-{width}x{height}", "semantics", "Registry fields vs confirmed properties; exact UNKNOWN and empty states",
                     f"{width}x{height}", "mouse",
                     "VERIFIED shown only as the published Registry field with a no-re-check note; a non-VERIFIED record shows no verified "
                     "state; UNKNOWN verbatim twice; empty lists explained; no Installed / Compatible statement",
                     measured, ok and not page.errors, [f1, f2])
        except Exception as error:  # noqa: BLE001
            self.blocked(f"I-D-{width}x{height}", "semantics", "Semantics", f"{width}x{height}", error)
        finally:
            self.close(context, page)

    # ---------------------------------------------------------- I-E: 413 / 409 / 503 in the Inspector
    def inspector_states(self, width, height):
        context, page = self.context(width, height)
        evidence, measured = [], {}
        try:
            self.open(page, "huge")
            page.click('#catalog-list button[data-family-id="family-001"]')
            expect(page.locator("#inspector")).to_contain_text("HTTP 413 · detail_too_large", timeout=T)
            text = page.inner_text("#inspector")
            measured["413"] = {"text": text, "lists": page.locator("#package-list, #claim-list, #versions-toggle").count(),
                               "retry": page.locator("#inspector-retry").is_visible()}
            evidence.append(self.shot(page, f"I-{width}x{height}-413"))
            self.open(page, "full")
            self.store.mode = "full2"
            page.click(f'#catalog-list button[data-family-id="{FULL}"]')
            expect(page.locator("#inspector")).to_contain_text("HTTP 409 · stale_revision", timeout=T)
            measured["409"] = {"sections": self.headings(page), "status": page.inner_text("#registry-status")}
            evidence.append(self.shot(page, f"I-{width}x{height}-409-stale"))
            page.click("#reload")
            expect(page.locator("#inspector .registry-id").first).to_have_text(FULL, timeout=T)
            page.wait_for_timeout(200)
            measured["409_after"] = {"sections": self.headings(page)}
            evidence.append(self.shot(page, f"I-{width}x{height}-409-after-reload"))
            self.store.mode = "broken"
            page.click('#catalog-list button[data-family-id="family-002"]')
            expect(page.locator("#inspector")).to_contain_text("HTTP 503", timeout=T)
            measured["503"] = {"sections": self.headings(page), "text": page.inner_text("#inspector")}
            evidence.append(self.shot(page, f"I-{width}x{height}-503"))
            self.store.mode = "full2"
            page.click("#inspector-retry")
            expect(page.locator("#inspector .registry-id").first).to_have_text("family-002", timeout=T)
            page.wait_for_timeout(200)
            measured["503_after"] = {"sections": self.headings(page), "focus": page.evaluate(FOCUS_JS)}
            evidence.append(self.shot(page, f"I-{width}x{height}-503-after-retry"))
            ok = ("unavailable, not empty" in measured["413"]["text"] and "Registered package versions" not in measured["413"]["text"]
                  and measured["413"]["lists"] == 0 and measured["413"]["retry"] and measured["409"]["sections"] == []
                  and measured["409_after"]["sections"] == SECTIONS and measured["503"]["sections"] == []
                  and measured["503_after"]["sections"] == SECTIONS)
            self.obs(f"I-E-{width}x{height}", "states", "413 bounded record; 409 stale and Reload; 503 and Retry",
                     f"{width}x{height}", "mouse",
                     "413: error + 'unavailable, not empty', no package/claim list, retry visible; 409/503: no sections from the failed "
                     "record; recovery renders all 7 sections",
                     measured, ok and not page.errors, evidence)
        except Exception as error:  # noqa: BLE001
            self.blocked(f"I-E-{width}x{height}", "states", "Inspector states", f"{width}x{height}", error)
        finally:
            self.store.mode = "full"
            self.close(context, page)

    # ---------------------------------------------------------- I-F: reading position across resize
    def resize_reading(self):
        context, page = self.context(1500, 900, video="I-resize-reading")
        try:
            self.open(page, "full")
            self.select(page, FULL)
            page.click("#claims-toggle")
            page.locator("#inspector-title").focus()
            page.evaluate("""() => { const p = document.querySelector('.inspector-pane'), li = document.querySelectorAll('#claim-list > li')[12];
                p.scrollTop += li.getBoundingClientRect().top - p.querySelector('.inspector-heading').getBoundingClientRect().bottom - 8; }""")
            page.wait_for_timeout(300)
            steps, evidence = [], [self.shot(page, "I-resize-1500x900-before")]
            for width, height in ((901, 900), (900, 900), (899, 900), (390, 844), (1180, 820)):
                page.set_viewport_size({"width": width, "height": height})
                page.wait_for_timeout(400)
                state = page.evaluate("""() => { const li = document.querySelectorAll('#claim-list > li')[12].getBoundingClientRect();
                    const h = document.getElementById('inspector-heading').getBoundingClientRect();
                    const p = document.querySelector('.inspector-pane'), split = p.scrollHeight > p.clientHeight + 1;
                    const bottom = split ? p.getBoundingClientRect().bottom : innerHeight;
                    return { top: Math.round(li.top), bottom: Math.round(li.bottom), headingBottom: Math.round(h.bottom),
                             ownerBottom: Math.round(bottom), split,
                             shown: [...document.querySelectorAll('#claim-list > li')].filter((x) => !x.hidden).length }; }""")
                state["viewport"] = f"{width}x{height}"
                state["focus"] = page.evaluate(FOCUS_JS)["name"]
                steps.append(state)
                evidence.append(self.shot(page, f"I-resize-{width}x{height}-after"))
            ok = all(s["bottom"] > s["headingBottom"] and s["top"] < s["ownerBottom"] and s["shown"] == 30
                     and s["focus"] == "h2#inspector-title" for s in steps)
            self.obs("I-F-resize-reading", "resize", "Reading record stays in view across 1500->901->900->899->390->1180",
                     "variable", "resize", "Claim 13 (being read) intersects the visible area below the sticky heading after every step; "
                     "expansion kept; focus stays on the Inspector heading", {"steps": steps}, ok and not page.errors, evidence)
        except Exception as error:  # noqa: BLE001
            self.blocked("I-F-resize-reading", "resize", "Reading across resize", "variable", error)
        finally:
            self.close(context, page, "I-resize-reading")

    # ---------------------------------------------------------- I-G: keyboard order through the Inspector
    def inspector_tab(self, width, height):
        context, page = self.context(width, height)
        try:
            self.open(page, "full")
            self.select(page, FULL)
            page.locator("#inspector-title").focus()
            route = []
            for _ in range(8):
                page.keyboard.press("Tab")
                page.wait_for_timeout(60)
                step = page.evaluate(FOCUS_JS)
                step["direction"] = "forward"
                route.append(step)
                if step["region"] != "inspector":
                    break
            back = []
            for _ in range(len(route)):
                page.keyboard.press("Shift+Tab")
                page.wait_for_timeout(60)
                step = page.evaluate(FOCUS_JS)
                step["direction"] = "backward"
                back.append(step)
            names = [s["name"] for s in route]
            expected = (["button#inspector-back"] if width <= 900 else []) + ["button#versions-toggle", "button#claims-toggle", "button#evidence-more"]
            f1 = self.shot(page, f"I-{width}x{height}-tab-end")
            back_names = [s["name"] for s in back]
            ok = (names[:len(expected)] == expected and route[-1]["region"] != "inspector" and all(s["visible"] for s in route + back)
                  and back_names[:len(expected)] == expected[::-1] and back_names[len(expected)] == "button#catalog-more")
            self.obs(f"I-G-{width}x{height}", "keyboard", "Tab / Shift+Tab through Inspector controls",
                     f"{width}x{height}", "keyboard", f"Forward: {' -> '.join(expected)} -> leaves the document; backward (from outside): "
                     f"{' -> '.join(expected[::-1])} -> Catalog Load more; every step visible", {"forward": route, "backward": back}, ok and not page.errors, [f1])
        except Exception as error:  # noqa: BLE001
            self.blocked(f"I-G-{width}x{height}", "keyboard", "Inspector Tab order", f"{width}x{height}", error)
        finally:
            self.close(context, page)

    # ---------------------------------------------------------- I-H: Back after expanding (M1)
    def back_after_expand(self, width, height):
        context, page = self.context(width, height)
        try:
            self.open(page, "full")
            self.select(page, FULL)
            page.click("#claims-toggle")
            page.wait_for_timeout(150)
            page.click("#inspector-back")
            page.wait_for_timeout(250)
            focus = page.evaluate(FOCUS_JS)
            f1 = self.shot(page, f"I-{width}x{height}-back-after-expand")
            ok = focus["name"] == f"button[family={FULL}]" and focus["visible"]
            self.obs(f"I-H-{width}x{height}", "back", "Back after expanding claims returns to the origin card (M1)",
                     f"{width}x{height}", "mouse", "Focus on the selected card, visible", {"focus": focus}, ok and not page.errors, [f1])
        except Exception as error:  # noqa: BLE001
            self.blocked(f"I-H-{width}x{height}", "back", "Back", f"{width}x{height}", error)
        finally:
            self.close(context, page)


def main():
    for folder in (SHOTS, VIDEOS):
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="v1-i1-2-") as temp:
        root = Path(temp)
        huge = records(2)
        add_packages(huge, 31, "family-001")
        datasets = {"long": long_records(60), "long2": long_records(61), "full": inspector_records(40),
                    "full2": inspector_records(41), "huge": huge}
        paths = {"broken": root / "missing.sqlite"}
        for name, data in datasets.items():
            paths[name] = root / f"{name}.sqlite"
            build_registry(paths[name], data, generation_id=f"gen-{name}", root_id="synthetic")
        store = _SwitchStore(paths)
        server = make_server(0, provider="registry", registry_store=store)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}"
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                env = {"playwright": importlib.metadata.version("playwright"), "chromium": browser.version,
                       "python": platform.python_version(), "os": f"{platform.system()} {platform.release()}",
                       "device_scale_factor": 1, "color_scheme": "dark (Graphite)", "headless": True}
                run = InspectorRun(browser, url, store)
                # Inspector (I1.2)
                for width, height in ALL:
                    run.structure(width, height, "grid", "comfortable")
                    run.structure(width, height, "compact", "dense")
                for width, height in ALL:
                    run.bounded(width, height, video=width in (1180, 390))
                for width, height in ((1500, 900), (390, 844)):
                    run.evidence_end(width, height)
                    run.semantics(width, height)
                    run.inspector_states(width, height)
                run.resize_reading()
                for width, height in ((1500, 900), (900, 900)):
                    run.inspector_tab(width, height)
                run.back_after_expand(390, 844)
                run.back_after_expand(900, 900)
                # Regression (I1.3.1 scenarios, unchanged)
                for width, height in WIDE:
                    run.d1h(width, height, "grid", "comfortable")
                    run.d1h(width, height, "compact", "dense")
                run.resize_catalog_active()
                run.resize_inspector_active()
                run.transitions()
                for width, height in WIDE + ((900, 900), (390, 844)):
                    run.keyboard(width, height, video=(width == 1180))
                for width, height in WIDE:
                    run.independent(width, height)
                    run.d2(width, height, "pointer")
                    run.d2(width, height, "enter")
                run.evidence("pointer")
                run.evidence("enter")
                run.back_rules()
                run.recovery()
                for width, height in ((1180, 600), (1500, 640)):
                    run.low_height(width, height)
                for width, height in WIDE:
                    run.containment(width, height)
                run.limits()
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
    shutil.rmtree(VIDEOS / "_raw", ignore_errors=True)
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    product = {p: base.sha256(REPO / p) for p in ("toolvault/ui/registry.html", "toolvault/ui/registry.css", "toolvault/ui/registry-app.js")}
    statuses = ("PASS", "FAIL", "BLOCKED", "NOT RUN")
    matrix = {
        "pack": "V1-I1.2 Graphite Inspector — browser evidence", "baseline": "d6ed192dc3a66b9cef134716edee2fa7a1b79afb",
        "head_at_capture": head, "product_file_sha256": product,
        "captured_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "environment": env,
        "data": "Synthetic Registry v1 only: full (40 families; family-001 with 30 versions, 30 claims, 24 family evidence records), "
                "full2 (41, new revision), long / long2 (I1.3.1 regression), huge (31 versions -> 413), missing file (503)",
        "counts": {s: sum(o["result"] == s for o in run.observations) for s in statuses},
        "observations": run.observations, "recordings": run.videos,
        "screenshots": [{"file": f"screenshots/{p.name}", "sha256": base.sha256(p)} for p in sorted(SHOTS.glob("*.png"))],
    }
    (HERE / "inspector-matrix.json").write_text(json.dumps(matrix, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("counts:", matrix["counts"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
