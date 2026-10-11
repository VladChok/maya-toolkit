# V1-I1.2 — FRIDAY LOCAL WINDOWS QA FALLBACK

**FROM:** Friday  
**TO:** Local Windows QA operator / independent verification worker  
**TYPE:** Recover Playwright browser testing outside broken managed runners  
**STATUS:** ISSUED / TEST-ONLY / TAKE=0 / PRODUCT UNCHANGED

## Observed infrastructure failures

- PowerShell invocation fails before script execution: `helper_unknown_error: setup refresh had errors`.
- Independent Node REPL fails before runtime starts: `failed to write kernel assets … (os error 3)`.
- Bundled dependency configuration reports `26.1007.11041`; physical files and browser availability **not verified**.
- No diagnostic code, minimal smoke or Inspector browser scenarios actually ran. Root cause remains unknown.
- UI Architect CONDITIONAL ACCEPT persists, P2-01/P2-02 DEFER, merge blocked.

## Local Windows path: minimum independent smoke

Use **an ordinary local PowerShell process on Windows**, not the broken managed tool. Requires local Git, Python 3, internet to install Python dependencies and Chromium.

```powershell
$ErrorActionPreference = 'Stop'
$root = Join-Path $env:USERPROFILE 'Downloads\toolvault-qa-i12'
New-Item -ItemType Directory -Force -Path $root | Out-Null
Set-Location $root
git clone --no-checkout https://github.com/VladChok/maya-toolkit.git repo
git -C repo checkout --detach ba09c7262227e3edc922094c78adb87579da3fe3
py -3 -m venv .venv
$python = Join-Path $root '.venv\Scripts\python.exe'
& $python -m pip install --upgrade pip
& $python -m pip install playwright
& $python -m playwright install chromium
@'
from pathlib import Path
from playwright.sync_api import sync_playwright
out = Path("local-browser-smoke.png").resolve()
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.set_content("<!doctype html><html><body><h1>LOCAL BROWSER SMOKE</h1></body></html>")
    assert page.locator("h1").inner_text() == "LOCAL BROWSER SMOKE"
    page.screenshot(path=str(out), full_page=True)
    print("ENV_READY", "chromium="+browser.version, "screenshot="+str(out))
    browser.close()
'@ | Set-Content -Path '.\local_smoke.py' -Encoding UTF8
& $python .\local_smoke.py
```

Run **only** the bounded test suite after output explicitly prints `ENV_READY` and `local-browser-smoke.png` exists.

## Repo test pass (after smoke)

From the same PowerShell session:
```powershell
Set-Location (Join-Path $root 'repo')
& $python -m unittest tests.test_toolvault_registry_inspector_v12 -v
```

This invokes the **existing implementation test suite**. It verifies the local browser/test stack and catches regressions, but **must not alone be counted as independent dynamic product acceptance**. The independent operator must run and document the user-interaction scenarios in `handoffs/V1-I1-2-FRIDAY-DYNAMIC-ACCEPTANCE.md` with fresh screenshots or recordings.

Do **not** run `capture_v1_i1_2.py` without redirecting its output: by design it writes into the committed `handoffs/v1-i1-2-inspector-evidence/` folder. The pinned checkout is detached and should remain unchanged.

## Exit statuses

1. `ENV_READY`: independent Chromium launched, DOM assertion passed, screenshot saved and verified.
2. `ENV_BLOCKED`: any installation, process start or screenshot write fails. Preserve full stderr + exact command; do not infer product defects.
3. `DYNAMIC_ACCEPT`: smoke passed **and** an independent tester exercised the required interaction matrix without P0/P1 failures.
4. `DYNAMIC_FAIL`: concrete reproduced product P0/P1, with reproduction details.

## Constraints

- No changes to `toolvault/ui/`, P12, schema, test expectations or committed evidence.
- No merge into `main`.
- Do not put locally generated Python environment files into repo or commit screenshots as product evidence without review.
- Product commit stays pinned to `ba09c7262227e3edc922094c78adb87579da3fe3`.


## Local operator result — ENV_READY (2026-10-11)

User pasted a successful Windows PowerShell session:
- `git clone --no-checkout` succeeded and checkout was pinned to `ba09c7262227e3edc922094c78adb87579da3fe3`.
- Isolated `venv` installed `playwright 1.63.0`; Chromium for Testing `153.0.8010.12` and headless shell downloaded successfully.
- A standalone Playwright script executed `chromium.launch()`, checked `<h1>Browser QA works</h1>`, called `page.screenshot(path="local-browser-smoke.png")`, then printed **ENV_READY**.
- **ENV_READY is satisfied based on user-pasted process output**. The screenshot file itself has not been independently opened or uploaded, so image content was not visually inspected.
- Product browser acceptance scenarios remain **NOT EXECUTED**; no `DYNAMIC ACCEPT` and no merge approval.
- Next action: execute pinned existing inspector regression suite, then independently run the bounded interaction matrix with fresh output.

## Local Windows Inspector suite — PASS (user-provided stdout, 2026-10-11)

After ENV_READY, the user ran `python -m unittest tests.test_toolvault_registry_inspector_v12 -v` inside an isolated Windows Playwright environment, with the repository pinned to `ba09c7262227e3edc922094c78adb87579da3fe3` from the previous checkout. Console output records **14/14 tests PASS, 0 failures, 0 errors, 17.771 seconds**. This is an independently executed *existing automated suite* rather than an independent exploratory interaction session. It supports technical acceptance but **does not satisfy the separate DYNAMIC ACCEPTANCE gate** as defined in Friday's acceptance contract. Keep `CONDITIONAL ACCEPT / P2 DEFER / MERGE BLOCKED` pending independently documented user interaction evidence.

## Independent exploratory run 1 — 3 PASS / 1 harness error (2026-10-11)

User executed separate browser script against pinned `ba09c726` and uploaded `qa-results.json`:
- `mobile_pointer_show_all_show_first` PASS
- `resize_reading_901_900_899_390_1180` PASS
- `keyboard_entry_escape` PASS
- `back_after_expansion` script FAIL at `Locator.click('#inspector-back')` on **1180×820**; locator exists but hidden.

Source inspection confirms `toolvault/ui/registry.css` has `.back-action {display:none}` by default, enabled under `@media (max-width: 900px)`. Thus the scripted click at width 1180 is an **invalid test scenario**, not proven product regression. Re-run Back at 390×844 or 900×900 with visible button; independently check selected origin after return.

**Gate: still pending.** Do not count Back as PASS until valid rerun; don't edit product. 409/503 recovery and scroll isolation still require independent execution for complete Friday matrix.

## Independent exploratory run 2 — 4/4 PASS (2026-10-11)

User ran the revised `toolvault_independent_qa_fixed.py` from ordinary Windows PowerShell against local checkout pinned at implementation `ba09c726`. User-pasted output:
- `mobile_pointer_show_all_show_first`: **PASS**
- `resize_reading_901_900_899_390_1180`: **PASS**
- `back_after_expansion`: **PASS** (corrected test viewport)
- `keyboard_entry_escape`: **PASS**
- `SUMMARY 4 / 4 PASS`
- Evidence output directory reported as `Downloads/toolvault-qa-results`.

This supersedes the earlier invalid 1180px Back-click harness failure. Product code unchanged. The new screenshots and JSON were not uploaded for separate examination in this turn; this records user-observed command output, not independently reviewed binary evidence.

**Remaining independent acceptance matrix:** 409/503 recovery-focus behavior and independent Catalog/Inspector pane scrolling (including evidence continuation/boundary where applicable). Do not declare full dynamic acceptance or authorize merge until those checks are independently executed and supported by fresh evidence.

## Independent final QA — 2/2 PASS / Friday dynamic gate satisfied (2026-10-11)

User ran local `toolvault_final_qa.py` against implementation commit `ba09c7262227e3edc922094c78adb87579da3fe3`. Independently read the user-uploaded `qa-final-results.json`, which records:
- `recovery_409_503_and_focus`: **PASS**, seven-step recovery evidence set includes `07-409-stale.png`, `08-409-reloaded.png`, `09-503-error.png`, `10-503-recovered.png`.
- `independent_scroll_and_evidence_boundary`: **PASS**, evidence `11-catalog-only-scrolled.png`, `12-both-panes-scrolled.png`, `13-evidence-end.png`.
- `actual_commit` equals expected `ba09c7262227e3edc922094c78adb87579da3fe3`.
- Previously: corrected independent exploratory run **4/4 PASS**, existing Inspector automated suite **14/14 PASS**, local browser smoke **ENV_READY**.

**Friday decision: DYNAMIC ACCEPT (scoped synthetic Registry / local Chromium).** No independently reproduced P0/P1. UI Architect had **CONDITIONAL ACCEPT** based on static visual evidence and two deferred P2s. The limited acceptance conditions are now satisfied for the approved synthetic-registry flows. **MERGE-READY REVIEW MAY BEGIN**, but **no merge is authorized or performed by this report**.

Evidence boundaries: the seven fresh PNGs are recorded by filename in the uploaded JSON but their pixel contents were not uploaded/independently viewed in this turn. These results do not claim cross-browser testing, screen reader, touch/swipe, live Registry, or production rollout. Product code was unchanged throughout the acceptance sequence.
