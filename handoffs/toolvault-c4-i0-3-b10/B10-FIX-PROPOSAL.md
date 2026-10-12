# B10 Fix Proposal — C.4-I0.3

**Proposal only. No B10/product correction is authorized or implemented.**

Accepted product/B10/validator baseline: [`f006e636958beb8e72950328ecdc611a2b7d3602`](https://github.com/VladChok/maya-toolkit/commit/f006e636958beb8e72950328ecdc611a2b7d3602). Independent acceptance: [`634d61e17f9678c0c53706066586675937f80aa4`](https://github.com/VladChok/maya-toolkit/blob/634d61e17f9678c0c53706066586675937f80aa4/handoffs/toolvault-c4-i0-2-3-a1/C4-I0-2-3-INDEPENDENT-ACCEPTANCE.md).

Pinned executed diagnostic source: [`c27d694978924adc0bc2b9b3c0826f71be4b6911`](https://github.com/VladChok/maya-toolkit/commit/c27d694978924adc0bc2b9b3c0826f71be4b6911); branch `codex/toolvault-c4-i0-3-b10-diagnostics`. Approved E-01…E-05 plan: [`12f364b71aa4e9b094722460a837a8d55c6bf3fe`](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md), Git blob `1a05a60b665723f3c2fb442e46a90fdf750ebd0d`, SHA-256 `b3c3fb1f813769b35a978d405c36519f309b5c89af27d2e3ebfdfe1defe43b2c`. The plan is in that final design revision, not the accepted implementation tree. Diagnostic code extends the exact accepted baseline; product/test/validator paths remain identical.

Actual hosted batch: [38202504931, attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38202504931/attempts/1). **Diagnostics only; B10 remains OPEN / DEFERRED P3. STOP FOR FRIDAY REVIEW.**

The proposed narrow correction targets the B10 test prerequisite. Its current [open readiness wait](https://github.com/VladChok/maya-toolkit/blob/f006e636958beb8e72950328ecdc611a2b7d3602/tests/test_toolvault_registry_browser.py#L151) can return while categories has not pinned/completed. The controller's [reconcile](https://github.com/VladChok/maya-toolkit/blob/f006e636958beb8e72950328ecdc611a2b7d3602/toolvault/ui/browser/adapters/registry/request-controller.js#L174) then correctly marks the older catalog stale; [renderCatalog](https://github.com/VladChok/maya-toolkit/blob/f006e636958beb8e72950328ecdc611a2b7d3602/toolvault/ui/registry-app.js#L621) clears its rows. The captured failures occur before a trusted click/detail request. A timeout increase or retry would not establish the intended old-detail scenario.

## Candidate correction A — test-owned startup readiness barrier

If separately approved, make the B10 setup prove that **both startup catalog/categories streams have pinned A, completed and applied A to the DOM**, with the target attached and no startup request pending, before switching to B. Use full JSON revisions and test-store request/pin instrumentation plus actual render content; a status label alone is insufficient. Then retain the real unforced click, old `expected_revision=A` detail request, HTTP 409 rejection, discard and original Reload assertions. Product/Graphite/Native Launcher and acceptance thresholds remain unchanged.

Direct support: the natural Windows failures are A catalog / late B categories; deterministic E-02 reproduces precisely that conflict. Linux E-04 performs 200 proven-ready flows without failure. The local Windows barrier flow passes once. Alternative: an unrelated Windows product render race may still occur after a proper barrier. Hosted Windows E-04 is unexecuted due the trace STOP, so that alternative has not been cleared. Confidence: **high that this barrier removes the demonstrated startup-pin mismatch; insufficient evidence to claim all Windows B10 races closed.**

The barrier must not use arbitrary sleeps, global timeouts, force click, repeated attempts, quarantine or a shortened revision/status display. It must distinguish historical Reload streams from the current request IDs and map catalog wire `tool_id` to DOM `data-family-id`; initial observer development errors demonstrate why these details matter.

## Candidate correction B — product rendering change

No production change is proposed for the demonstrated invalidation: dropping an A catalog after a B categories response is required for revision consistency. Retaining old rows through that mismatch would change the product contract. A future product correction requires a failure **after proven readiness** with direct render/input evidence. Linux's zero-failure sample and one local Windows pass do not establish universal safety. Current support: **none for changing product behavior to resolve these three failures**.

## Candidate correction C — browser/runner mitigation

Do not change Playwright/Chromium versions, runner labels or timeouts as a remedy based on these traces. The browser correctly waits for actionability and detects a real missing node; the runner produces valid data/pins with no measured resource exhaustion in the failed cases. Different scheduling may expose the test gap, but no browser/runner defect is identified. Version/runner experiments would require a separate bounded diagnostic contract and comparable request/pin/DOM evidence.

## Recommended Friday decisions

1. Review the three actual Windows traces and the TEST_DEFECT classification for this captured signature.
2. If warranted, authorize a fresh bounded Windows E-04/readiness batch: it is currently 0/200 hosted, with E-02/E-03/E-05 also unexecuted after STOP. This is an outstanding target, not PASS evidence.
3. If the test-only correction is then authorized, implement the named barrier and retain the existing B10 assertions; validate on both OSes with original failures retained and exact source/traces recorded.
4. Evaluate any failure after proven readiness as a product-defect candidate unless a documented harness/browser/runner fault explains it.

A green diagnostic workflow, a proposed barrier or successful repetitions do not close B10. **B10 remains OPEN / DEFERRED P3. STOP FOR FRIDAY REVIEW.**
