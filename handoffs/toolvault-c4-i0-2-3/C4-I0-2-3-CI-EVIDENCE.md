# C4-I0-2-3 — CI Evidence

Implementation: [`f006e636958beb8e72950328ecdc611a2b7d3602`](https://github.com/VladChok/maya-toolkit/commit/f006e636958beb8e72950328ecdc611a2b7d3602). Sole parent: `ba7646bd23c26cb49ee1161d6c2d35de12657f82`. Independent FAIL review: `cbe7f9d6b931727528202ba5a49ab568f7bfdce5`.

First and only dispatch: [38195807693, attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38195807693/attempts/1), workflow `.github/workflows/toolvault-ci.yml`, event `workflow_dispatch`, implementation branch `codex/toolvault-c4-i0-2-3-output-precedence`. Head/attempt were pinned from the initial API response. No retry/rerun was requested.

| Job | Runner labels | Python | Full Python gate | Elapsed | JS | Tracebacks in original job log |
|---|---|---|---|---:|---|---:|
| [114638059996](https://github.com/VladChok/maya-toolkit/actions/runs/38195807693/job/114638059996) | ['ubuntu-24.04'] | 3.13.16 | {'PASS': 309, 'SKIP': 32}; exact 341 IDs, 36 policy, 77 Chromium | 1163.455 s | 46 PASS, failure/skip/todo/cancel 0 | 0 |
| [114638060170](https://github.com/VladChok/maya-toolkit/actions/runs/38195807693/job/114638060170) | ['windows-2022'] | 3.13.16 | {'PASS': 341}; exact 341 IDs, 36 policy, 77 Chromium | 1503.212 s | 46 PASS, failure/skip/todo/cancel 0 | 2 |

All two jobs/steps concluded success, run_attempt=1, exact implementation head. Suite raw leaf identities/counts/skips were verified against inventory v5; HTTP 24 PASS / 0 FAIL; fixture SHA worktree=Git blob, preview 200, unset text attribute and w/lf. Windows-only 32 PASS, exact identity set and 19/13 partition.

Actual downloaded ZIP bytes were checked against API size and SHA-256, and every member was hashed without extraction:

| Artifact | Actual bytes | SHA-256 |
|---|---:|---|
| gate-windows / 11724261687 | 11404 | `d44595cbbb269082fe60e79cb8d1d674ffb608dbad59a9cbe4f4449915dfc92e` |
| ↳ gate-windows-fixtures.json | 1248 | `2003ce48da4de76cb3c5d7af68ca0dc50e7a84edd65771aca670f56603b36be0` |
| ↳ gate-windows-http.json | 3303 | `37f45acbdee27358d690da6edc4c5d9d3fb0fb314b68b582b9d476058e917ba9` |
| ↳ gate-windows-only.json | 7422 | `7a0e942d616fef65c80e46e24f7995d6caad752523255960e29c69406a7c460e` |
| ↳ gate-windows-suite.json | 71020 | `6dcbbc206b411c1fb8b28c0bb9a7c6883ea06a8ec266b15277de80240fd2b85f` |
| gate-linux / 11724015902 | 9987 | `4f9b54afc8f50fb5b864beb8dd4be29e80800e6044d3963b3aceb848cc702d67` |
| ↳ gate-linux-fixtures.json | 1230 | `22767adce7203d752d4c3fa155a35a972141635a4dd8d434949909c2f0fd943d` |
| ↳ gate-linux-http.json | 3158 | `ddd0a50423bcca66c2cee64058f44baf6f71d148c8a164f788a5eaf9b5c9c77e` |
| ↳ gate-linux-suite.json | 69583 | `a996264dc69da59ec4812dd310b8355f24537bdc84242210c778ea6a7c9c7d5b` |

Unmodified downloaded suite/fixture/HTTP/Windows-only constituent objects were inserted into a synthetic carrier with the actual run/head binding: real aggregate CLI returned **CONTROL_PASS / 3, problems []**, fresh JSON. JS and workload portions of that aggregate remain synthetic; this is producer-shape compatibility, not runtime acceptance.

Original-log traceback inspection: {"linux_tracebacks": 0, "windows_tracebacks": 2, "windows_gate": "341 PASS / 0 SKIP; all steps success", "analysis": "Both retained traces are non-failing request-read connection resets; no Unicode verdict serialization/stdout failure. No product/B10 change or new diagnostic run.", "events": [{"timestamp_utc": "2026-10-12T02:51:02.1899622Z", "exception": "ConnectionResetError / WinError 10054", "stack": "stdlib http.server.handle_one_request -> rfile.readline -> socket.readinto/recv_into", "phase": "request read", "application_response_write_frame": false}, {"timestamp_utc": "2026-10-12T02:52:33.8836903Z", "exception": "ConnectionResetError / WinError 10054", "stack": "stdlib http.server.handle_one_request -> rfile.readline -> socket.readinto/recv_into", "phase": "request read", "application_response_write_frame": false}]}

Local verification:

- First full focused module selection: **36 PASS in 317.662 s**, including unchanged 5,744 domain probes and the initial 124 new controls. It preceded the final narrow ordinary-limit/warmup guard refinement and two supplemental preservation controls.
- Final source: **126/126 recorded CLI controls** on Python 3.12.14 and 3.13.15, exact published SHA in payload/envelope/expected-sha bindings. Per interpreter: 116 FAIL / 1, six NOT_COMPLETE / 1, four CONTROL_PASS / 3. Fresh JSON parsing, useful diagnostics, stale-field absence and no unhandled traceback verified.
- Final-source two relevant CLI methods on Python 3.12.14: **2 PASS in 27.867 s**, including 10 direct input-boundary CLI controls and two distinct output-I/O CLI failures; serialization/atomic replacement failure controls also pass.
- Final-source prior-findings replay on Python 3.12.14: all **22 review-owned original controls FAIL / 1**, specific diagnostics present, stale result replaced, stderr empty. Only source root/SHA and the prior22 case selection were changed in the earlier independent review harness. Actual case files and result ledger are retained in `prior22-final-first`.
- Earlier smoke selection named a nonexistent `ValidatorPolicyTests` class: one unittest loader error, with both real CLI methods PASS (10.253 s). This selection error is retained in `initial-smoke-selection.json`; module discovery corrected the selection. It was not a hosted CI retry.
- Earlier valid targeted runs (124/124 each interpreter) and paired baseline execution are preserved under distinct first-attempt names. No first log or verdict was overwritten.

A successful CI is regression evidence only. Independent Friday acceptance remains required.

Raw input ZIPs, parsed result ledgers, original logs and actual hosted artifact ZIPs are retained locally under `C:\Users\vladek\Documents\ChatGPT\MAYA\toolvault-c4-i0-2-3-evidence`. They are not in the report branch. This branch publishes exactly the five requested Markdown reports. Hosted artifacts remain available through the original CI run.
