# P13 M1 Fix Pass — Browser Evidence

**Branch:** `codex/p13-ui-m1-fix-pass` (from P13 `d647a5b5557f291086f5d7dfd941bec0f440fe43`)
**Scope:** UI2-B stage M1 only (R0.1, R0.2, R1.1–R1.5, R2.2, R2.3). Product doc: [`docs/ui/P13-UI-M1-FIX-PASS.md`](../../docs/ui/P13-UI-M1-FIX-PASS.md).

| Part | PASS | FAIL | BLOCKED | NOT RUN |
| --- | --- | --- | --- | --- |
| UI2-A replay (the 53 original checks) | 50 | 3 | 0 | 0 |
| M1 acceptance checks | 47 | 0 | 2 | 2 |

Before M1, UI2-A scored 34 PASS / 19 FAIL / 0 BLOCKED on the baseline. The three remaining replay FAILs are expected under the specification: C3-mouse (replaced by the R2.2 boundary) and E5 at 1500 and 1180 (R2.1, deferred to V1). See [`m1-report.md`](m1-report.md).

## Contents

| Path | What |
| --- | --- |
| `m1-report.md` | Browser test report: per-requirement results, UI2-A before/after, regression and soak, limits, open points |
| `m1-matrix.json` | Every observation (steps, input, viewport, measurements, expected value, result, evidence), plus SHA-256 of all screenshots and recordings |
| `capture_m1.py` | Script that produced this folder: UI2-A replay plus M1 scenarios |
| `screenshots/` | Key states. UI2-A names (`A-…`–`E-…`) are kept for side-by-side comparison with `review/p13-ui2a-interaction-evidence`; M1 frames start with `M-` |
| `recordings/` | WebM per scenario (VP8, viewport size, `slow_mo` 150 ms) |

## Environment

Chromium 141.0.7390.37 headless via Playwright 1.56.0, Python 3.13, Linux, device scale 1. Light scheme, plus dark for R1.3. 390×844 uses touch emulation (tap); scrolling uses the wheel. The server is the real C.2 `read_api.make_server(provider="registry")` on 127.0.0.1 with the test-only switchable store. Data are synthetic only: the UI2-A long catalog, plus long Inspector fields on family-003 and 25 evidence records on family-007.

## Reproduce

```
PYTHONDONTWRITEBYTECODE=1 python3 handoffs/p13-ui-m1-fix-pass/capture_m1.py
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_toolvault_registry_browser tests.test_toolvault_registry_browser_m1
```

The capture ran on the working tree that became this commit (`m1-matrix.json` → `source_head` is the baseline and `product_files_uncommitted: true`). SHA-256 of the product files tested:

| File | SHA-256 |
| --- | --- |
| `toolvault/ui/registry.html` | `29c289b8ed2a9e9c7d742eea6a8e3ba8a3f98a69bb1acd93fb889d7108dbb59d` |
| `toolvault/ui/registry.css` | `7807cc703e7608231e97e24716d67f2675cab144e08f042cc8bb22589eebbdf6` |
| `toolvault/ui/registry-app.js` | `54a8ee85fbbe2c44f8af799b43dc5c6331ec43faeaa3c7dbda6a6665180cc33c` |
