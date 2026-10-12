# B10 Reproduction — C.4-I0.3

Accepted product/B10/validator baseline: [`f006e636958beb8e72950328ecdc611a2b7d3602`](https://github.com/VladChok/maya-toolkit/commit/f006e636958beb8e72950328ecdc611a2b7d3602). Independent acceptance: [`634d61e17f9678c0c53706066586675937f80aa4`](https://github.com/VladChok/maya-toolkit/blob/634d61e17f9678c0c53706066586675937f80aa4/handoffs/toolvault-c4-i0-2-3-a1/C4-I0-2-3-INDEPENDENT-ACCEPTANCE.md).

Pinned executed diagnostic source: [`c27d694978924adc0bc2b9b3c0826f71be4b6911`](https://github.com/VladChok/maya-toolkit/commit/c27d694978924adc0bc2b9b3c0826f71be4b6911); branch `codex/toolvault-c4-i0-3-b10-diagnostics`. Approved E-01…E-05 plan: [`12f364b71aa4e9b094722460a837a8d55c6bf3fe`](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md), Git blob `1a05a60b665723f3c2fb442e46a90fdf750ebd0d`, SHA-256 `b3c3fb1f813769b35a978d405c36519f309b5c89af27d2e3ebfdfe1defe43b2c`. The plan is in that final design revision, not the accepted implementation tree. Diagnostic code extends the exact accepted baseline; product/test/validator paths remain identical.

Actual hosted batch: [38202504931, attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38202504931/attempts/1). **Diagnostics only; B10 remains OPEN / DEFERRED P3. STOP FOR FRIDAY REVIEW.**

Use the executed diagnostic source `c27d694978924adc0bc2b9b3c0826f71be4b6911`, not a report-only branch tip. Normal product/B10/validator source is pinned to `f006e636958beb8e72950328ecdc611a2b7d3602`. The original B10 method is [test_b10_detail_from_old_revision_is_rejected](https://github.com/VladChok/maya-toolkit/blob/f006e636958beb8e72950328ecdc611a2b7d3602/tests/test_toolvault_registry_browser.py#L288); `open()` retains the original single catalog-text readiness condition.

```powershell
git checkout c27d694978924adc0bc2b9b3c0826f71be4b6911
python -m pip install --retries 0 "playwright==1.56.0"
python -m playwright install chromium
python -B -m tools.c4.diagnostics.b10_diagnostics --out <NEW-DIRECTORY> --samples 200 --seconds 1200
```

Linux prerequisite command: `python -m playwright install --with-deps chromium`. A virtual environment is recommended for the pinned runtime; local global Playwright was 1.62 and was not used for the valid samples. The verified local package-module invocation used base Python 3.13.15 with PYTHONPATH pointing to the owned venv's Playwright 1.56 packages and PLAYWRIGHT_BROWSERS_PATH pointing to the owned Chromium-1194 directory. This preserves global installs.

The supervisor refuses an existing output directory. It bounds a single owned worker and its descendants, records memory/disk/phase progress, and stops at the approved deadline/resource limits. E-01 and E-04 targets remain 200 even when a lower development `--samples` cap is used. The sequence stops after three captured non-PASS traces; no click is wrapped in worker retries. An interrupted or unexecuted target is INCOMPLETE. A successful runner exit can still contain recorded failures and incomplete targets: inspect summary.json and iterations.jsonl.

## Schedules

| ID | Executed flow |
|---|---|
| E-01 | Original goto and catalog-text not-Loading wait; immediate store switch acknowledgement; original locator.filter(has_text=Tool 001).first.click; original stale-detail/reload assertions. No extra snapshot/RPC/readiness wait is inserted between original readiness and switch/click |
| E-02 | Route matches query-bearing categories URL before dispatch; coordinator waits for actual A catalog JSON + DOM, verifies held request has not pinned A, switches B, releases route; verifies B categories JSON, revision_mismatch and rows removed |
| E-03 | Hold catalog before dispatch; A categories JSON + DOM completes; switch/release; B catalog JSON + DOM; real click returns detail B/200; categories remains stale |
| E-04 | Both A startup requests pin and release, complete JSON, match actual DOM content, target attached, no pending startup; switch B; real click yields stale detail 409 and Reload |
| E-05 | Keep the E-02 page, remove routes, Reload; validate current B streams/DOM. No selection/detail obligation is created |

Holds have 10-second deadlines and finally release/unroute cleanup. The code uses exact `_main_records` and `_SwitchStore` definitions extracted from pinned test source, without running/importing its decorated unittest browser availability probe. Store delay/slow_next remain zero. Genuine synthetic Registry files preserve original generation/root identity and no real library/Maya data is used.

## Hosted reproduction and evidence

The new separate workflow was not registered on the default branch (404, no run). GitHub documents that [workflow_dispatch depends on default-branch workflow registration](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_dispatch). Therefore this diagnostic branch uses the existing registered `toolvault-ci.yml` dispatcher with dedicated `diagnostic` jobs. Original acceptance jobs have an explicit diagnostic-branch exclusion, and no acceptance result is inferred. Main and PR #2 are untouched. The standalone diagnostic workflow remains supplied for future separately authorized registration.

```powershell
gh workflow run toolvault-ci.yml --repo VladChok/maya-toolkit --ref codex/toolvault-c4-i0-3-b10-diagnostics
```

That command must be used only for a separately authorized new bounded batch, not to retry this evidence. First successful execution at c27d694 is run 38202504931, attempt 1. Prior c1189e6 run 38202314137 never passed its shallow-checkout baseline integrity prerequisite and executed zero iterations; it is retained, not substituted or relabelled successful.

## Offline verification

Download the original artifact by ID, verify its API SHA-256/size, then inspect summary.json, resources-first.json and iterations.jsonl. For each Windows failed label: match catalog/categories seq to actual pin revision; verify host catalog-A/switch/category-B ordering; verify browser JSON-B precedes catalog replacement removing family-001; verify no trusted family click or detail request; inspect joined trace click before/after callId and detachment logs. Never subtract browser and server clocks.

```powershell
python -m playwright show-trace <EXTRACTED-ARTIFACT>/traces/E-01.0017.zip
```

The screenshot at the matching `.png` is post-timeout evidence, not proof of a readiness state. Original wire JSON, pin ledger and DOM/input events establish causality. Full DOM text was independently compared with the pinned renderer's field/status/grade mapping for Linux's 200 E-04 proofs and E-05 B recovery, beyond the runtime ID predicate.

| OS artifact | ID / actual ZIP bytes | Verified SHA-256 | Contents |
|---|---|---|---|
| [b10-linux-attempt-1](https://github.com/VladChok/maya-toolkit/actions/runs/38202504931/artifacts/11726425179) | 11726425179 / 4559551 | `27bff011c75d707eb0e15dba7e8588f247256133d49f1530544372d5afc44227` | summary, environment, fixture identities, iterations.jsonl, resource samples, worker log, trace ZIPs and screenshots |
| [b10-windows-attempt-1](https://github.com/VladChok/maya-toolkit/actions/runs/38202504931/artifacts/11725248404) | 11725248404 / 1943321 | `fa3aea9a2f96d150c29f9b18561449c5058007507f22f4de8fbbd5692cf391b4` | summary, environment, fixture identities, iterations.jsonl, resource samples, worker log, trace ZIPs and screenshots |

Preserve all original outputs. Do not delete failed evidence, expand the iteration quota, force click, add sleeps/retries, quarantine B10, modify accepted thresholds/validator, or implement the proposal before Friday review.
