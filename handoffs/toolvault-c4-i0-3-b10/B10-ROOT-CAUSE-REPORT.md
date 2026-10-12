# B10 Root-Cause Report — C.4-I0.3

**Classification: TEST_DEFECT, high confidence for the three reproduced Windows failures.**

Accepted product/B10/validator baseline: [`f006e636958beb8e72950328ecdc611a2b7d3602`](https://github.com/VladChok/maya-toolkit/commit/f006e636958beb8e72950328ecdc611a2b7d3602). Independent acceptance: [`634d61e17f9678c0c53706066586675937f80aa4`](https://github.com/VladChok/maya-toolkit/blob/634d61e17f9678c0c53706066586675937f80aa4/handoffs/toolvault-c4-i0-2-3-a1/C4-I0-2-3-INDEPENDENT-ACCEPTANCE.md).

Pinned executed diagnostic source: [`c27d694978924adc0bc2b9b3c0826f71be4b6911`](https://github.com/VladChok/maya-toolkit/commit/c27d694978924adc0bc2b9b3c0826f71be4b6911); branch `codex/toolvault-c4-i0-3-b10-diagnostics`. Approved E-01…E-05 plan: [`12f364b71aa4e9b094722460a837a8d55c6bf3fe`](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md), Git blob `1a05a60b665723f3c2fb442e46a90fdf750ebd0d`, SHA-256 `b3c3fb1f813769b35a978d405c36519f309b5c89af27d2e3ebfdfe1defe43b2c`. The plan is in that final design revision, not the accepted implementation tree. Diagnostic code extends the exact accepted baseline; product/test/validator paths remain identical.

Actual hosted batch: [38202504931, attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38202504931/attempts/1). **Diagnostics only; B10 remains OPEN / DEFERRED P3. STOP FOR FRIDAY REVIEW.**

The B10 test switches the store after only the catalog loading text has changed. Catalog and categories startup requests are independent. That wait does not establish that both requests have pinned, completed and applied the same revision. In the three captured failures, catalog pins A and renders the target; the store switches; the still-pending categories request pins B. The controller then deliberately invalidates the mismatched A catalog and removes its rows. Locator.click is still waiting for stability when the target disappears. No trusted target click or detail request occurs, so the test never reaches its intended old-detail HTTP 409 assertion.

This is directly observed causality for E-01.0017, E-01.0129 and E-01.0156 at the pinned source. Matching text from an older untraced failure is corroboration, not an independently reconstructed historical timeline. Attribution of each historical occurrence remains bounded by its missing evidence.

## Direct causal chain

A = `f0fce3fba09969545fe99ff3bff11c005412012e17fc4320d4e82f1d791afc6f`. B = `dc9464d60fae4cb14b8954f8a7de457b5fe0d90ef3d0c7eaf1f5f6bad22eb6eb`. These full revisions are identical across the tested OS fixtures, despite different SQLite versions.

| Failure | Catalog request / actual pin | Categories request / actual pin | DOM / actual click evidence |
|---|---|---|---|
| E-01.0017 | `E-01.0017.1` → A before switch | `E-01.0017.2` → B after switch | Categories JSON B precedes removal of target node 2; no trusted click; no detail request; trace contains stability/detachment wait |
| E-01.0129 | `E-01.0129.1` → A before switch | `E-01.0129.2` → B after switch | Categories JSON B precedes removal of target node 2; no trusted click; no detail request; trace contains stability/detachment wait |
| E-01.0156 | `E-01.0156.1` → A before switch | `E-01.0156.2` → B after switch | Categories JSON B precedes removal of target node 2; no trusted click; no detail request; trace contains stability/detachment wait |

Server timestamps establish `catalog pin A < switch acknowledgement B < categories pin B` within one host clock. Browser events establish `catalog JSON A → A rows attached → categories JSON B → catalog nodes removed` within each page clock. Correlation uses the same request sequence IDs; no browser/server clock subtraction is used. Screenshots show the empty catalog and explicit `revision_mismatch` recovery state.

The same mechanism was forced in Linux E-02: categories was held **before dispatch**, catalog A rendered, switch was acknowledged, then categories pinned B and catalog rows were removed. The final valid local Windows instrumentation check also executed E-02/E-03/E-05 once and E-04 once. These are labelled small local development samples, not completed 200-iteration Windows targets.

## Causes, alternatives and confidence

| Proposed cause | Direct evidence | Alternatives / limits | Confidence |
|---|---|---|---|
| Test readiness is too weak (TEST_DEFECT) | All three natural Windows failures have A catalog / B categories, precise pin order, the same row removal and the exact Locator.click detachment signature; Linux forced E-02 and valid local Windows E-02 reproduce the mechanism | Diagnostic observers can alter timing/frequency. The historical attempt has no comparable timeline. These limits do not change the observed request/pin/DOM chain | High for these three captured failures; not universal historical attribution |
| Unrelated product render/readiness race (PRODUCT_DEFECT candidate) | No direct evidence in these three failures: row removal follows the controller's specified revision-consistency invalidation | Hosted Windows E-04 is 0/200 due STOP; local Windows E-04 is only 1/200. Other Windows product races remain unexcluded. Linux E-04 has 0 failures in 200 proven-ready iterations | Low support for this captured signature; residual broader question UNDETERMINED |
| Playwright/Chromium actionability defect | Trace logs correctly wait for visible/enabled/stable, then report the real DOM detachment. The actual native click is never dispatched; no page or transport error was recorded in the three failing iterations | No differential browser-version experiment was authorized/executed; both hosted OSes use Playwright 1.56.0 / Chromium 141.0.7390.37 | No direct defect evidence for this signature; timing sensitivity is not proof of a browser defect |
| Runner/environment defect | No resource STOP, missing memory measurement, page error or request failure in the three iterations. Both actual JSON streams and pins are internally correct | Windows/Linux kernel, scheduler and SQLite versions differ. CPU scheduling was not separately profiled. Environmental timing may expose the weak test prerequisite without being defective | Low support for a runner defect as the cause; OS-dependent timing exposure is established |
| Diagnostic harness defect | Initial readiness-oracle development used the wrong raw tool key and later selected historical Reload requests; first hosted checkout lacked the pinned base object | Those attempts are retained and excluded/INCOMPLETE. The corrected hosted failures pass the independent seq/body/node/trace audit | High for the explicitly separate preflight errors; they are not B10 root causes |

## Completed work and STOP boundary

| Scenario | Linux hosted | Windows hosted | Target status / interpretation |
|---|---|---|---|
| E-01 | 200/200: 200 PASS, 0 FAIL | 156/200: 153 PASS, 3 FAIL | Linux COMPLETE; Windows INCOMPLETE (3-trace STOP) |
| E-02 | 1/1: 1 PASS, 0 FAIL | 0/1: 0 PASS, 0 FAIL | Linux COMPLETE; Windows INCOMPLETE (3-trace STOP) |
| E-03 | 1/1: 1 PASS, 0 FAIL | 0/1: 0 PASS, 0 FAIL | Linux COMPLETE; Windows INCOMPLETE (3-trace STOP) |
| E-04 | 200/200: 200 PASS, 0 FAIL | 0/200: 0 PASS, 0 FAIL | Linux COMPLETE; Windows INCOMPLETE (3-trace STOP) |
| E-05 | 1/1: 1 PASS, 0 FAIL | 0/1: 0 PASS, 0 FAIL | Linux COMPLETE; Windows INCOMPLETE (3-trace STOP) |

Hosted Linux completed **403 iterations**; hosted Windows completed **156 iterations**, 153 successful flows plus three exact click failures. Windows stops after its third captured failing trace. Its remaining E-01 44 iterations and E-02/E-03/E-04/E-05 targets are **INCOMPLETE**, not PASS. No stopped batch was resumed or hidden by a workflow success conclusion. No B10 correction is implemented or authorized.

| Scope | Runtime | Sampled owned RSS peak | Owned temp/artifact peak | Evidence peak | Connections / readers peak | STOP |
|---|---:|---:|---:|---:|---|---|
| linux | 283.602 s | 985427968 B | 296691396 B | 26022688 B | 9 / 3 | none |
| windows | 178.003 s | 443273216 B | 101211155 B | 9295292 B | 5 / 2 | 3 captured failing traces |

All sampled resources were within the approved bounds: 20 min per batch, 4 GiB/70% available RAM cap, 1.5 GiB server/builder process cap, 2 GiB owned temp/artifacts, 512 MiB evidence, ≤2 pages, ≤64 connections and ≤16 readers. A supervisor polls owned-process RSS and disk once per second; this is sampled accounting, not a proof against every sub-second spike. Route holds in the successful forced-order schedules were independently checked below 10 s; routed timing is separate from natural E-01 evidence.

## Preserved scope

Product, Native Launcher, Graphite UI, B10 test and assertions, C.4 validator, inventories, contracts and numeric thresholds are unchanged. B10 test Git blob remains `0ede5de119d2d5571a19b736f83ff78cdf85e115`. Instrumentation lives in `tools/c4/diagnostics/`, outside normal test discovery. No main/PR #2 edit or merge, B10 quarantine, force click, added test retry or sleep-based correction occurred. Playwright's own existing locator auto-wait/re-resolution remains observable in the traces.

The diagnostic branch's registered workflow dispatcher explicitly skips normal acceptance jobs and runs separate diagnostic jobs. That workflow result carries no acceptance meaning. This branch must not be promoted as a replacement acceptance workflow.

Evidence and reproducible commands are in the other four requested reports. **B10 remains OPEN. STOP FOR FRIDAY REVIEW.**
