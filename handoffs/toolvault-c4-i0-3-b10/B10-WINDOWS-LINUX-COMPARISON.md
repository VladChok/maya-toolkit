# B10 Windows/Linux Comparison — C.4-I0.3

Accepted product/B10/validator baseline: [`f006e636958beb8e72950328ecdc611a2b7d3602`](https://github.com/VladChok/maya-toolkit/commit/f006e636958beb8e72950328ecdc611a2b7d3602). Independent acceptance: [`634d61e17f9678c0c53706066586675937f80aa4`](https://github.com/VladChok/maya-toolkit/blob/634d61e17f9678c0c53706066586675937f80aa4/handoffs/toolvault-c4-i0-2-3-a1/C4-I0-2-3-INDEPENDENT-ACCEPTANCE.md).

Pinned executed diagnostic source: [`c27d694978924adc0bc2b9b3c0826f71be4b6911`](https://github.com/VladChok/maya-toolkit/commit/c27d694978924adc0bc2b9b3c0826f71be4b6911); branch `codex/toolvault-c4-i0-3-b10-diagnostics`. Approved E-01…E-05 plan: [`12f364b71aa4e9b094722460a837a8d55c6bf3fe`](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md), Git blob `1a05a60b665723f3c2fb442e46a90fdf750ebd0d`, SHA-256 `b3c3fb1f813769b35a978d405c36519f309b5c89af27d2e3ebfdfe1defe43b2c`. The plan is in that final design revision, not the accepted implementation tree. Diagnostic code extends the exact accepted baseline; product/test/validator paths remain identical.

Actual hosted batch: [38202504931, attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38202504931/attempts/1). **Diagnostics only; B10 remains OPEN / DEFERRED P3. STOP FOR FRIDAY REVIEW.**

| Scenario | Linux hosted | Windows hosted | Target status / interpretation |
|---|---|---|---|
| E-01 | 200/200: 200 PASS, 0 FAIL | 156/200: 153 PASS, 3 FAIL | Linux COMPLETE; Windows INCOMPLETE (3-trace STOP) |
| E-02 | 1/1: 1 PASS, 0 FAIL | 0/1: 0 PASS, 0 FAIL | Linux COMPLETE; Windows INCOMPLETE (3-trace STOP) |
| E-03 | 1/1: 1 PASS, 0 FAIL | 0/1: 0 PASS, 0 FAIL | Linux COMPLETE; Windows INCOMPLETE (3-trace STOP) |
| E-04 | 200/200: 200 PASS, 0 FAIL | 0/200: 0 PASS, 0 FAIL | Linux COMPLETE; Windows INCOMPLETE (3-trace STOP) |
| E-05 | 1/1: 1 PASS, 0 FAIL | 0/1: 0 PASS, 0 FAIL | Linux COMPLETE; Windows INCOMPLETE (3-trace STOP) |

The Windows batch is deliberately truncated at its third exact failure. The descriptive result 3 failures / 156 completed original-flow iterations is not a general Windows failure-rate estimate. Linux's 0/200 original-flow and 0/200 proven-readiness samples do not prove absence of all races. The OSes share product/test source, viewport 1280×900, headless Chromium and fixture content, while runner/kernel/SQLite differ.

| Environment | Linux hosted | Windows hosted |
|---|---|---|
| platform | `Linux-6.17.0-1022-azure-x86_64-with-glibc2.39` | `Windows-2022Server-10.0.20348-SP0` |
| python | `3.13.16` | `3.13.16` |
| sqlite | `3.45.1` | `3.50.4` |
| playwright | `1.56.0` | `1.56.0` |
| chromium | `141.0.7390.37` | `141.0.7390.37` |
| b10_test_blob | `0ede5de119d2d5571a19b736f83ff78cdf85e115` | `0ede5de119d2d5571a19b736f83ff78cdf85e115` |
| observer_sha256 | `dd6b62af74cc2bfed0c671af83351567619bd5f8fb4d706cc1279e40864cb8d2` | `cecaf60f3fad4e5c1e9bc9d3501cc4beaa9a12cd85469c700b90373c733ad61a` |

Observer worktree hashes differ because Windows checkout uses CRLF; text loaded for injection is newline-normalized. Both are the same Git blob/code; normalized SHA-256 is `dd6b62af74cc2bfed0c671af83351567619bd5f8fb4d706cc1279e40864cb8d2`. The full observed A/B revisions are identical across OSes (`f0fce3fba09969545fe99ff3bff11c005412012e17fc4320d4e82f1d791afc6f`, `dc9464d60fae4cb14b8954f8a7de457b5fe0d90ef3d0c7eaf1f5f6bad22eb6eb`). SQLite file-byte hashes remain individually recorded rather than assumed equal.

| Scope | Runtime | Sampled owned RSS peak | Owned temp/artifact peak | Evidence peak | Connections / readers peak | STOP |
|---|---:|---:|---:|---:|---|---|
| linux | 283.602 s | 985427968 B | 296691396 B | 26022688 B | 9 / 3 | none |
| windows | 178.003 s | 443273216 B | 101211155 B | 9295292 B | 5 / 2 | 3 captured failing traces |

Windows actual failures have the same late categories-B pin and A-row removal sequence; no unrelated page exception or transport failure occurs in those iterations. Linux forced E-02 demonstrates that this readiness mechanism exists on Linux as well, even though its natural 200-iteration sample never reproduces it. This supports timing-dependent exposure of a shared test setup gap, rather than proof of a Windows-only product or browser defect.

The valid local Windows-10 / Python 3.13.15 / SQLite 3.50.4 / Playwright 1.56.0 / Chromium 141.0.7390.37 instrumentation check completes one iteration per E phase. It confirms forced-order/recovery behavior in that local environment but is insufficient to complete the 200-iteration E-01/E-04 targets. Hosted Windows-2022 E-04 remains 0/200. No product-readiness clearance follows from the Linux results or the single local barrier control.

Remaining questions for Friday: whether to authorize a fresh bounded Windows proven-readiness batch; whether an approved test-only barrier correction closes this specific flake; whether broader render/runner profiling is warranted. No such extra batch or correction was performed after the three-trace STOP.
