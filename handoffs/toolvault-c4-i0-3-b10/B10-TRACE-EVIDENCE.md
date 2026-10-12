# B10 Trace Evidence — C.4-I0.3

Accepted product/B10/validator baseline: [`f006e636958beb8e72950328ecdc611a2b7d3602`](https://github.com/VladChok/maya-toolkit/commit/f006e636958beb8e72950328ecdc611a2b7d3602). Independent acceptance: [`634d61e17f9678c0c53706066586675937f80aa4`](https://github.com/VladChok/maya-toolkit/blob/634d61e17f9678c0c53706066586675937f80aa4/handoffs/toolvault-c4-i0-2-3-a1/C4-I0-2-3-INDEPENDENT-ACCEPTANCE.md).

Pinned executed diagnostic source: [`c27d694978924adc0bc2b9b3c0826f71be4b6911`](https://github.com/VladChok/maya-toolkit/commit/c27d694978924adc0bc2b9b3c0826f71be4b6911); branch `codex/toolvault-c4-i0-3-b10-diagnostics`. Approved E-01…E-05 plan: [`12f364b71aa4e9b094722460a837a8d55c6bf3fe`](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md), Git blob `1a05a60b665723f3c2fb442e46a90fdf750ebd0d`, SHA-256 `b3c3fb1f813769b35a978d405c36519f309b5c89af27d2e3ebfdfe1defe43b2c`. The plan is in that final design revision, not the accepted implementation tree. Diagnostic code extends the exact accepted baseline; product/test/validator paths remain identical.

Actual hosted batch: [38202504931, attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38202504931/attempts/1). **Diagnostics only; B10 remains OPEN / DEFERRED P3. STOP FOR FRIDAY REVIEW.**

| OS artifact | ID / actual ZIP bytes | Verified SHA-256 | Contents |
|---|---|---|---|
| [b10-linux-attempt-1](https://github.com/VladChok/maya-toolkit/actions/runs/38202504931/artifacts/11726425179) | 11726425179 / 4559551 | `27bff011c75d707eb0e15dba7e8588f247256133d49f1530544372d5afc44227` | summary, environment, fixture identities, iterations.jsonl, resource samples, worker log, trace ZIPs and screenshots |
| [b10-windows-attempt-1](https://github.com/VladChok/maya-toolkit/actions/runs/38202504931/artifacts/11725248404) | 11725248404 / 1943321 | `fa3aea9a2f96d150c29f9b18561449c5058007507f22f4de8fbbd5692cf391b4` | summary, environment, fixture identities, iterations.jsonl, resource samples, worker log, trace ZIPs and screenshots |

Actual downloaded ZIP bytes match GitHub API digest/size. Every extracted member was hashed after a safe path check; every nested Playwright trace ZIP passed CRC validation. Raw ledgers and images were retained without replacement. Artifact member paths use forward slashes; native Windows ledger references use backslashes and refer to the same members.

## Three Windows failure traces

| Iteration | Trace / screenshot in Windows artifact | SHA-256 of trace | Action evidence |
|---|---|---|---|
| E-01.0017 | `traces/E-01.0017.zip` + `traces/E-01.0017.png` | `77623f453a111c5ffc9bfb2cb26d472f742e30488ec1a0aff10869f497e3889e` | click before/after callId joined; timeout error; actual detachment log; no trusted target click/detail request |
| E-01.0129 | `traces/E-01.0129.zip` + `traces/E-01.0129.png` | `e7b565a706bded3e4ecabade6671aa2a112a6529981b533545d83ed3fca9dfab` | click before/after callId joined; timeout error; actual detachment log; no trusted target click/detail request |
| E-01.0156 | `traces/E-01.0156.zip` + `traces/E-01.0156.png` | `4173801242065196e5c51b8fbda6222847284ac156c642c2527568f7b76ab6f5` | click before/after callId joined; timeout error; actual detachment log; no trusted target click/detail request |

For E-01.0017 and E-01.0129 the trace explicitly reports `element is not stable`, followed by `element was detached from the DOM, retrying`; E-01.0156 also waits for stability and detaches. Each ultimately times out at the unchanged 30,000 ms click default. There is no worker-added retry loop around the click. The representative E-01.0017 post-failure screenshot was visually inspected: the catalog is empty, the UI states `revision_mismatch`, and Reload is available.

## Representative and forced-order traces

| OS | Member | Evidence |
|---|---|---|
| Windows | `traces/E-01.0001.zip` and `.png` | Successful original B10 flow representative |
| Linux | `traces/E-01.0001.zip` and `.png` | Successful original flow representative |
| Linux | `traces/E-02.0001.zip` and `.png` | Before-dispatch categories hold; A catalog / B categories; rows removed |
| Linux | `traces/E-03.0001.zip` and `.png` | Before-dispatch catalog hold; categories A, catalog/detail B/200, categories stale |
| Linux | `traces/E-04.0001.zip` and `.png` | Both A pins/releases + JSON/DOM proof, actual stale-detail click/reload |
| Linux | `traces/E-05.0001.zip` and `.png` | Reload after E-02; B content; no invented selection obligation |

Windows hosted E-02…E-05 have no trace because the global three-failure STOP precedes them. Final valid local sample `local-current-stream-first/` contains all five phase traces at `ce4508dd302cbc1217dd6f77d56b306201b50db7`; its diagnostic Python/observer Git blobs are unchanged in executed c27d694, which adds only dispatcher/baseline-checkout configuration. Local E-01/E-04 each execute 1/200 and remain INCOMPLETE.

## Correlation and evidence boundaries

`iterations.jsonl` records per-case reached stage, outcome, exact exception/call log, request sequence IDs, server request/pin/send/release events, full observed JSON, DOM replace/application events, target node identities/geometry, trusted input events and evidence references. IDs are scoped to the iteration/page; node 2 in two pages is not a shared DOM object.

The browser observer adds one diagnostic request header. It observes and returns the original fetch/body promises, preserves payloads, and logs DOM replacement without changing product files. Passive layout/mutation observation still adds overhead; observed failure frequencies are not uninstrumented prevalence estimates. There is no routing in natural E-01/E-04. Forced E-02/E-03 routing disables the HTTP cache and holds requests before dispatch; its timing is not used as a natural performance measurement. Route and trace semantics follow the [official Playwright Route documentation](https://playwright.dev/python/docs/api/class-route) and [Tracing documentation](https://playwright.dev/python/docs/api/class-tracing).

Browser `performance.now` and host `perf_counter_ns` remain distinct clocks. Only in-domain ordering/durations are calculated; request seq and JSON revisions provide cross-domain edges. Readiness proof uses actual pins/releases, completed JSON, exact rendered item IDs/content, attached target and no pending startup requests. Shortened status text is a postcondition, never the proof.

## Original failure/prerequisite evidence retained

- Hosted first run [38202314137, attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38202314137/attempts/1), source c1189e6: both workers abort at `fatal: bad object f006...` before progress; 0 iterations, all targets INCOMPLETE. Both original artifact ZIPs/digests/logs are retained. The corrected run is a new source c27d694 with fetch-depth 0, not a rerun of that failed attempt.
- Local direct-script entrypoint launches: no progress/iteration recorded; import/version/resource probes succeeded; cause not established. Recorded as INCOMPLETE, not attributed to B10.
- `local-module-first` and accidental same-source invalid development repeat `local-observer-corrected-first`: the observer compared nonexistent catalog `family_id` rather than wire `tool_id`. Raw timeout traces are preserved and excluded from valid diagnostic counts. A local edit-script syntax failure allowed the unchanged invalid probe to start; subsequent shell sequences were made fail-fast. This is an instrumentation-development mistake, not an arbitrary rerun to turn a B10 failure green.
- `local-tool-id-first`: E-05 readiness selected historical startup requests as well as current Reload streams. The first E-05 assertion/trace is preserved and classified as invalid/INCOMPLETE; current-request selection was corrected. No product conclusion derives from it.

Raw evidence root on the worker host: `C:\Users\vladek\Documents\ChatGPT\MAYA\toolvault-c4-i0-3-b10-evidence`. `causal-audit-first.json` records the independent artifact, full render-content, request/pin/node and trace CRC checks; the original ledgers are not regenerated for the reports. Published Git handoff contains the five requested Markdown reports; browser traces/screenshots are available in the original diagnostic artifacts above.
