"""P13.UI-E1 visual evidence capture (reproducible).

Runs the real C.2 server in Registry mode over synthetic Registry v1 files built with the P13
browser-test helpers, opens the P13 Registry browser in Playwright Chromium and stores viewport
screenshots. Each frame's state is asserted before capture; a frame whose state cannot be reached
is recorded as BLOCKED with the reason and no substitute image is written.

Usage (repository root, at the source commit):
    PYTHONDONTWRITEBYTECODE=1 python3 handoffs/p13-ui-visual-evidence/capture.py

Writes screenshots/*.png and manifest.json next to this file. No product code is changed.
"""
import hashlib
import importlib.metadata
import json
import platform
import struct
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
from tests.test_toolvault_registry_browser import _SwitchStore, _main_records  # noqa: E402
from tests.test_toolvault_registry_catalog_adapter import add_packages, records  # noqa: E402

SHOTS = HERE / "screenshots"
TIMEOUT = 8000


def png_size(path):
    with open(path, "rb") as handle:
        head = handle.read(24)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    return struct.unpack(">II", head[16:24])


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def capture_records():
    """P13 browser-test 'main' collection plus two packages on family-000 (packages + evidence in one family)."""
    data = _main_records()
    for index in range(2):
        data["tool_packages"].append({
            "package_id": f"pkg-capture-{index:03d}", "family_id": "family-000",
            "version_label": f"1.{index}", "source_kind": "OWN" if index == 0 else "UNKNOWN",
            "license_status": "unknown", "provenance_id": "prov",
        })
    return data


DATASETS = {
    "capture": ("P13 browser-test main collection (4 families: statuses UNKNOWN/UNKNOWN, DISCOVERED/REPORTED, "
                "BLOCKED/STATIC_CHECKED, METADATA_RECORDED/VERIFIED; 21 family evidence on family-000; 2 packages "
                "on family-001; 3 package-scoped evidence on package-000) + 2 capture packages on family-000",
                capture_records),
    "empty": ("candidate-only Registry v1 (0 families)", lambda: records(0)),
    "big": ("35 synthetic families", lambda: records(35)),
    "big2": ("36 synthetic families (different revision, used to trigger 409)", lambda: records(36)),
}


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    frames = []
    with tempfile.TemporaryDirectory(prefix="p13-ui-e1-") as temp:
        root = Path(temp)
        paths = {"broken": root / "missing.sqlite"}
        for name, (_, builder) in DATASETS.items():
            paths[name] = root / f"{name}.sqlite"
            build_registry(paths[name], builder(), generation_id=f"gen-{name}", root_id="synthetic")
        store = _SwitchStore(paths)
        server = make_server(0, provider="registry", registry_store=store)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                env = {"playwright": importlib.metadata.version("playwright"), "chromium": browser.version}

                def frame(name, width, height, state, mode, steps):
                    entry = {"file": f"screenshots/{name}", "requested": [width, height], "state": state,
                             "registry_mode": mode, "dataset": DATASETS.get(mode, ("missing Registry file -> HTTP 503", None))[0],
                             "steps": steps.__doc__.strip() if steps.__doc__ else ""}
                    page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    try:
                        store.mode, store.delay, store.slow_next = mode, 0.0, 0
                        page.goto(base + "/")
                        expect(page.locator("#catalog-state")).not_to_have_text("Loading catalog…", timeout=TIMEOUT)
                        steps(page, store)
                        if errors:
                            raise AssertionError("page errors: " + "; ".join(errors))
                        page.mouse.move(0, 0)   # no pointer hover over content in the captured frame
                        page.wait_for_timeout(150)
                        target = SHOTS / name
                        page.screenshot(path=str(target), full_page=False)
                        size = png_size(target)
                        entry.update(status="CAPTURED", size=list(size), sha256=sha256(target),
                                     revision_shown=page.inner_text("#registry-status"))
                        if list(size) != [width, height]:
                            entry.update(status="BLOCKED", reason=f"image size {size} != requested")
                    except Exception as error:  # record, never substitute
                        stale = SHOTS / name
                        if stale.exists():
                            stale.unlink()
                        entry.update(status="BLOCKED", reason=f"{type(error).__name__}: {error}"[:500])
                    finally:
                        page.close()
                    frames.append(entry)
                    print(f"{entry['status']:9} {name} {entry.get('size', '')} {entry.get('reason', '')}")

                def catalog(page, _):
                    """Catalog loaded with 4 families; nothing selected."""
                    expect(page.locator("#catalog-state")).to_have_text("4 families shown.", timeout=TIMEOUT)
                    expect(page.locator("#category-state")).to_contain_text("not summed", timeout=TIMEOUT)

                def inspector_packages_evidence(page, _):
                    """Select 'Tool 000' (2 registered packages + 21 family evidence); scroll the page so the package and evidence sections are in view."""
                    page.locator("#catalog-list button", has_text="Tool 000").first.click()
                    expect(page.locator("#inspector")).to_contain_text("Registered package versions (2)", timeout=TIMEOUT)
                    expect(page.locator("#evidence-more")).to_have_text("Load more evidence (20 of 21 shown)", timeout=TIMEOUT)
                    page.locator("#inspector h3.section-title").first.scroll_into_view_if_needed()
                    page.evaluate("window.scrollBy(0, document.querySelector('#inspector h3.section-title').getBoundingClientRect().top - 24)")

                def laptop(page, _):
                    """Select 'Tool 003' (METADATA_RECORDED / VERIFIED, runtime claim); catalog and Inspector side by side."""
                    page.locator("#catalog-list button", has_text="Tool 003").first.click()
                    expect(page.locator("#inspector")).to_contain_text("verification_status: VERIFIED", timeout=TIMEOUT)
                    page.evaluate("window.scrollTo(0, 0)")

                def tablet(page, _):
                    """900 px wide (single-column breakpoint); select 'Tool 001'; view stays at the top of the page."""
                    page.locator("#catalog-list button", has_text="Tool 001").first.click()
                    expect(page.locator("#inspector")).to_contain_text("Registered package versions (2)", timeout=TIMEOUT)
                    page.evaluate("window.scrollTo(0, 0)")

                def mobile_catalog(page, _):
                    """Catalog at 390 px; nothing selected."""
                    expect(page.locator("#catalog-state")).to_have_text("4 families shown.", timeout=TIMEOUT)

                def mobile_inspector(page, _):
                    """Tap 'Tool 001'; focus moves to the Inspector heading, which scrolls it into view."""
                    page.locator("#catalog-list button", has_text="Tool 001").first.click()
                    expect(page.locator("#inspector")).to_contain_text("Registered package versions (2)", timeout=TIMEOUT)
                    assert page.evaluate("document.activeElement.id") == "inspector-title"
                    page.locator("#inspector-title").scroll_into_view_if_needed()

                def empty(page, _):
                    """Candidate-only Registry: no families published."""
                    expect(page.locator("#catalog-state")).to_have_text(
                        "No tool families are published in this Registry revision.", timeout=TIMEOUT)

                def unavailable(page, _):
                    """Registry file missing: the server answers HTTP 503 catalog_unavailable."""
                    expect(page.locator("#catalog-state")).to_contain_text("HTTP 503 · catalog_unavailable", timeout=TIMEOUT)
                    expect(page.locator("#registry-status")).to_have_text(
                        "The Registry is unavailable. No Registry data is shown.", timeout=TIMEOUT)

                def stale(page, store):
                    """35-family Registry; select 'Tool 000'; switch the server to a 36-family Registry (new revision); click 'Load next page' -> HTTP 409 stale_cursor; state shown before any reload."""
                    page.locator("#catalog-list button", has_text="Tool 000").first.click()
                    expect(page.locator("#inspector")).to_contain_text("Registered package versions", timeout=TIMEOUT)
                    store.mode = "big2"
                    page.click("#catalog-more")
                    expect(page.locator("#registry-status")).to_contain_text("The Registry changed", timeout=TIMEOUT)
                    expect(page.locator("#catalog-state")).to_contain_text("stale_cursor", timeout=TIMEOUT)
                    page.evaluate("window.scrollTo(0, 0)")

                def evidence(page, _):
                    """Select 'Tool 000'; click 'Load more evidence (20 of 21 shown)'; focus moves to record 21, which scrolls into view."""
                    page.locator("#catalog-list button", has_text="Tool 000").first.click()
                    expect(page.locator("#evidence-more")).to_have_text("Load more evidence (20 of 21 shown)", timeout=TIMEOUT)
                    page.click("#evidence-more")
                    expect(page.locator("#inspector")).to_contain_text("21 of 21 family evidence records shown", timeout=TIMEOUT)
                    assert page.evaluate("document.activeElement.dataset.index") == "20"

                frame("01-desktop-catalog.png", 1500, 900, "Catalog with several families", "capture", catalog)
                frame("02-desktop-inspector.png", 1500, 900, "Selected family with packages and evidence", "capture", inspector_packages_evidence)
                frame("03-laptop.png", 1180, 820, "Catalog and Inspector", "capture", laptop)
                frame("04-tablet.png", 900, 900, "Adaptive layout", "capture", tablet)
                frame("05-mobile.png", 390, 844, "Catalog", "capture", mobile_catalog)
                frame("06-mobile-inspector.png", 390, 844, "Selected family", "capture", mobile_inspector)
                frame("07-empty.png", 1500, 900, "Empty Registry", "empty", empty)
                frame("08-unavailable-503.png", 1500, 900, "Registry unavailable", "broken", unavailable)
                frame("09-stale-409.png", 1500, 900, "Stale revision", "big", stale)
                frame("10-evidence-pagination.png", 1500, 900, "Evidence after loading the next page", "capture", evidence)
                browser.close()
        finally:
            server.shutdown()
            server.server_close()

    source = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    manifest = {
        "pack": "P13.UI-E1 visual evidence",
        "status_note": "Evidence for independent visual acceptance. This pack does NOT claim visual acceptance.",
        "captured_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_p13_branch": "codex/p13-registry-browser",
        "source_p13_sha": source,
        "source_note": "Captured from a checkout whose product files are identical to source_p13_sha; this pack adds only handoffs/p13-ui-visual-evidence/.",
        "environment": {**env, "python": platform.python_version(), "os": platform.system(),
                        "device_scale_factor": 1, "screenshot": "viewport only (full_page=False); pointer moved to (0,0) before capture",
                        "color_scheme": "browser default (light)"},
        "server": "toolvault.backend.read_api.make_server(provider='registry') on 127.0.0.1, test-only switchable store",
        "data": "Synthetic Registry v1 files built with repository test helpers; no user library, no Maya runtime, no live intake",
        "reproduce": "PYTHONDONTWRITEBYTECODE=1 python3 handoffs/p13-ui-visual-evidence/capture.py  (repository root, Playwright with Chromium installed)",
        "frames": frames,
    }
    (HERE / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    blocked = [f["file"] for f in frames if f["status"] != "CAPTURED"]
    print("blocked:", blocked or "none")
    return 1 if blocked else 0


if __name__ == "__main__":
    sys.exit(main())
