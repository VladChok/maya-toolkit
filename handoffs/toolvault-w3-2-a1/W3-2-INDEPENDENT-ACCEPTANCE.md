# TOOLVAULT W3.2-A1 — INDEPENDENT GATE CLOSURE

**Reviewer:** CODEX, independent backend reviewer  
**Review date:** 2026-10-12 (Asia/Krasnoyarsk; CI timestamps below are UTC)  
**Scope:** AUTHORIZED / REVIEW ONLY / TAKE=0  
**Baseline:** `ae357f3ad2d5d648f9e08d13bf8be3faf59888d7`  
**Reviewed implementation:** `705020b2f090e4579eaa608542538298a654b1e5`  
**Review branch:** `review/toolvault-w3-2-a1-independent-acceptance`

The W3.2 correction closes the raw-SKIP bypass and the required inventory promotion. **ACCEPT for the synthetic-only reusable CI gate and for proceeding to C.4 planning.** B10 remains an open reliability finding, **DEFERRED P3**, with the limits and closure criteria below. This does not accept C.4 execution or establish that B10 is fixed.

| Acceptance item | Independent verdict | Basis |
| --- | --- | --- |
| Raw SKIP policy / W3.1-A1-01 (P2) | **ACCEPT — CLOSED** | Every raw SKIP is checked before identity filtering; fixture, subtest and unknown kinds reject; real CLI controls pass on both runners. |
| Inventory v2 / required policy-test promotion | **ACCEPT — CLOSED** | 283 distinct IDs = original 254 + all 29 policy tests; deletion/replacement cannot be hidden by equal counts. |
| Reusable CI gate | **ACCEPT within the documented synthetic scope** | Attempt 2 passed on the exact implementation HEAD; no remaining acceptance-contract bypass found in the reviewed correction. |
| B10 / W3.2-A1-01 | **DEFERRED P3 — OPEN** | An intermittent click/readiness failure is established; a test synchronization gap is supported by source, but the failing request order and root cause remain unproven. |

## Evidence and review method

Reviewed the [implementation report](https://github.com/VladChok/maya-toolkit/blob/d08f217998a8923bbbeecfe13034caf58a4d7364/handoffs/toolvault-w3-2/W3-2-SKIP-POLICY-REPORT.md) as a claim set, then independently fetched commit comparisons, Git trees, source, attempt-specific GitHub run/job metadata, all four live job logs, and the current artifact API. Compared every full-suite test ID/outcome and SKIP reason in those logs with the committed gate records. Recomputed inventory SHA-256 and set/uniqueness checks independently in JavaScript.

The earlier [W3.1 independent finding](https://github.com/VladChok/maya-toolkit/blob/1f4c47b8cffe110b84e4325a3bf2da6650eaed17/handoffs/toolvault-w3-1-a1/W3-1-INDEPENDENT-ACCEPTANCE.md) is the closure baseline; W1–W3 product acceptance was not repeated. This branch contains only this report and read-only review evidence:

- [Independent verification data](evidence/verification.json), including all 29 policy IDs, inventory checks and CI comparisons.
- [Live GitHub metadata snapshot](evidence/github-snapshot.json).
- [Attempt 1 Linux log](evidence/attempt-1-linux-job.log) and [Windows log](evidence/attempt-1-windows-job.log).
- [Attempt 2 Linux log](evidence/attempt-2-linux-job.log) and [Windows log](evidence/attempt-2-windows-job.log).

The local execution service was unavailable before process launch. **No fresh local Python/Playwright execution or CI rerun was performed by this reviewer.** CLI execution evidence consists of the actual GitHub runs of the committed tests; separately supplied mutation, before/after and stress results are identified as implementation-author evidence, checked against source and CI where possible.

## Authorized diff

The [W3.1 → W3.2 comparison](https://github.com/VladChok/maya-toolkit/compare/ae357f3ad2d5d648f9e08d13bf8be3faf59888d7...705020b2f090e4579eaa608542538298a654b1e5) is one commit ahead, zero behind, with exactly four files:

| File | Change |
| --- | --- |
| `.github/workflows/toolvault-ci.yml` | +1/-0: adds the W3.2 implementation branch to push triggers. |
| `tests/test_toolvault_ci_gate_policy.py` | +220/-16: raw-record CLI controls and required-policy inventory coverage. |
| `tools/ci/toolvault_ci_gate.py` | +58/-18: record classification, raw SKIP checks/accounting, default inventory v2. |
| `tools/ci/toolvault_required_tests.v2.json` | New, 355 lines. |

Git-tree comparison confirms all `toolvault/` product blobs and `tests/test_toolvault_registry_browser.py` are unchanged. Inventory v1 is byte-for-byte unchanged (Git blob `4d237391e297d88475a3e09d021052d1df94a608`). Workflow text is identical after removing the one new branch line; existing permissions, actions, environments and commands are preserved. The full-suite commands use the default inventory v2; the review branch does not match any push trigger.

## Raw SKIP closure and failure contract

[Recorder classification](https://github.com/VladChok/maya-toolkit/blob/705020b2f090e4579eaa608542538298a654b1e5/tools/ci/toolvault_ci_gate.py#L139) checks CPython `_SubTest` before `TestCase`, recognizes fixture `_ErrorHolder`, and classifies other result objects as unknown. Every Recorder callback records a kind. This removes the old `" ("` string filter that discarded fixture and parameterized-subtest results.

In [evaluate_suite](https://github.com/VladChok/maya-toolkit/blob/705020b2f090e4579eaa608542538298a654b1e5/tools/ci/toolvault_ci_gate.py#L90), all raw FAIL/ERROR/XPASS/XFAIL rows produce problems at line 97. All raw SKIPs are processed at lines 100–118 **before** leaf identities are collected at line 120:

- Fixture, subtest and unknown/missing kind SKIPs always reject on either platform, even with an approved Windows reason and even when all required leaf tests already passed.
- Windows rejects every ordinary leaf SKIP.
- Linux permits only a normalized ID from the fixed 32 Windows-only set with an approved reason. It rejects unrelated leaf skips and Windows-only tests that ran instead of skipping.
- Duplicate normalized identities and missing required IDs still reject. A `tests.` prefix cannot conceal duplicates or replace a required ID.
- Raw `skipped` and `skipped_by_kind` counts include rejected non-leaf records; `approved_windows_only_skips` is separately reported.

[write / cmd_suite](https://github.com/VladChok/maya-toolkit/blob/705020b2f090e4579eaa608542538298a654b1e5/tools/ci/toolvault_ci_gate.py#L217) converts every nonempty problem list to JSON FAIL and exit 1; `main` propagates the exit status. FAIL, ERROR, XPASS and XFAIL remain rejected for fixture/subtest records as well as leaf tests. The explicit Windows-only gate still requires the exact 32 IDs to PASS.

The policy tests exercise the actual code, with a clear distinction between pure policy tests and Python CLI controls:

| Tests | Count | What is established |
| --- | ---: | --- |
| InventoryTests | 2 | v2 selection/count/partition and inconsistent inventory rejection. |
| PolicyTests | 9 | Bad outcomes, leaf SKIP membership, missing/duplicate normalized IDs, browser coverage and exit/JSON writer behavior. |
| RequiredPolicyInventoryTests | 5 | v1 preservation, exact policy inventory, delete/replace/module removal, and fabricated non-leaf/unknown SKIPs. |
| GateCliNegativeControls | 6 | Existing real CLI controls, including expected failure, unrelated SKIP, missing/replaced test and a positive control. |
| GateCliSkipRecordControls | 7 | Six real SKIP scenarios plus positive controls, each for Linux and Windows policy. |

The [CLI harness](https://github.com/VladChok/maya-toolkit/blob/705020b2f090e4579eaa608542538298a654b1e5/tests/test_toolvault_ci_gate_policy.py#L237) writes temporary unittest modules and an explicit temporary inventory, then invokes the real gate script using `sys.executable -B`. It parses the emitted JSON and the subprocess return code; it does not mock Recorder, discovery or the gate result.

The [new controls](https://github.com/VladChok/maya-toolkit/blob/705020b2f090e4579eaa608542538298a654b1e5/tests/test_toolvault_ci_gate_policy.py#L320) cover optional setUpClass, setUpModule, tearDownClass and tearDownModule, optional parameterized subtests and required parameterized subtests. They assert exit **1**, JSON **FAIL**, a **specific diagnostic**, raw SKIP count **33 on Linux / 1 on Windows**, the specific record kind count, and approved Windows-only skips **32 / 0**. Teardown controls add the already-passed leaf to the required inventory and assert no missing-test diagnostic; the class-teardown control also asserts full required coverage. This directly tests the former false-PASS case rather than depending on missing identities to fail. Positive controls assert exit 0 with exactly 32 Linux skips and zero Windows skips.

Unknown kinds are covered by a deliberately fabricated raw row in the pure policy test, not by a claimed natural CPython CLI event. Real class/module and parameterized-subtest classifications are exercised by the subprocess controls. All **29** outer policy tests PASS in every one of the four live full-suite job logs.

The committed [before/after script](https://github.com/VladChok/maya-toolkit/blob/d08f217998a8923bbbeecfe13034caf58a4d7364/handoffs/toolvault-w3-2/controls/before_after_controls.py) and [results](https://github.com/VladChok/maya-toolkit/blob/d08f217998a8923bbbeecfe13034caf58a4d7364/handoffs/toolvault-w3-2/controls/before-after-controls.json) additionally record the same five scenarios × two platforms: W3.1 returns PASS/0 in all ten bypass cases; W3.2 returns FAIL/1 in all ten with correct raw counts. Both gates' positive controls pass. These are author-supplied comparative runs, not fresh reviewer executions.

The intentionally printed `TOOLVAULT GATE unit: FAIL` belongs to `test_problems_make_the_gate_exit_nonzero`, which verifies the writer's negative contract and finishes `ok`. It is not a failed job.

## Inventory v2 closure

[Inventory v2](https://github.com/VladChok/maya-toolkit/blob/705020b2f090e4579eaa608542538298a654b1e5/tools/ci/toolvault_required_tests.v2.json) contains **283 sorted, normalized, unique required IDs**. Independent set comparison verifies:

- Every original v1 ID is retained: **254**.
- The exact set difference is **all 29 source policy test IDs**, including the original 17 and 12 new tests. There are no unrelated additions.
- The original **32 Windows-only identities** are unchanged: 19 handle-walker tests (6 ABI + 13 NTFS) and 13 Generation Store tests.
- All **77 Chromium test identities** and their module membership are unchanged.
- SHA-256 of the UTF-8, newline-joined IDs, without a trailing newline, is `21503fd7db15edf9fee8b0597293d8a8c1553daf3594813d34fe1a2386b98fbf`, matching the file.
- v1's digest remains `5f0ee153d10e361d5f001f1d404b89c0a4a2274a038085366f74b1cdee6f765b`.

Required presence uses identity sets, not a test-count floor. Source review, passing real missing/replaced-ID CLI controls and the policy checks establish the rejection path. The author also committed full-suite Linux mutation evidence:

| Mutation | Observed total / required present | Gate result |
| --- | --- | --- |
| [Rename a required method so it is no longer discovered](https://github.com/VladChok/maya-toolkit/blob/d08f217998a8923bbbeecfe13034caf58a4d7364/handoffs/toolvault-w3-2/mutations/mut-delete.patch) | 282 / 282 of 283 | FAIL; exact required policy ID missing, plus two inventory-consistency failures. |
| [Replace its ID while keeping the total](https://github.com/VladChok/maya-toolkit/blob/d08f217998a8923bbbeecfe13034caf58a4d7364/handoffs/toolvault-w3-2/mutations/mut-replace.patch) | 283 / 282 of 283 | FAIL; same missing ID, replacement reported as an addition. |
| [Remove the policy module](https://github.com/VladChok/maya-toolkit/blob/d08f217998a8923bbbeecfe13034caf58a4d7364/handoffs/toolvault-w3-2/mutations/mut-module-linux-suite.json) | 254 / 254 of 283 | FAIL; all 29 policy IDs missing despite 222 PASS / 32 SKIP and no ordinary test failures. |

The [delete record](https://github.com/VladChok/maya-toolkit/blob/d08f217998a8923bbbeecfe13034caf58a4d7364/handoffs/toolvault-w3-2/mutations/mut-delete-linux-suite.json) and [replacement record](https://github.com/VladChok/maya-toolkit/blob/d08f217998a8923bbbeecfe13034caf58a4d7364/handoffs/toolvault-w3-2/mutations/mut-replace-linux-suite.json) agree with those patches. This closes the earlier required promotion; no policy tests remain optional in the default inventory.

No remaining W3.2 bypass affecting this acceptance contract was found. The explicit `--inventory` override used by synthetic controls and the inventory's self-digest are not an authentication boundary. Coordinated edits to the gate/inventory/tests still require source review. The real workflow passes no alternate inventory. Acceptance concerns the reviewed default invocation, not malicious replacement of its inputs or unittest internals.

## Actual CI, including the failed attempt

[Run 38156277055](https://github.com/VladChok/maya-toolkit/actions/runs/38156277055) is a push run for `codex/toolvault-w3-2-skip-policy`. Both attempt-specific metadata and checkout logs identify the exact `705020b2f090e4579eaa608542538298a654b1e5`. Attempt 1 concluded failure at 2026-10-11 16:44:20Z. Attempt 2 started at 16:46:06Z and concluded success at 16:51:05Z.

| Attempt / job | Python full suite | Chromium subset | Policy subset | HTTP | P12 JS | Job conclusion |
| --- | --- | --- | --- | --- | --- | --- |
| 1 [Linux 114519808272](https://github.com/VladChok/maya-toolkit/actions/runs/38156277055/job/114519808272) | 251 PASS / 32 SKIP | 77 PASS | 29 PASS | 24/24 | 46/46 | success |
| 1 [Windows 114519808031](https://github.com/VladChok/maya-toolkit/actions/runs/38156277055/job/114519808031) | **282 PASS / 1 ERROR** | 76 PASS / **B10 ERROR** | 29 PASS | 24/24 | **step skipped after suite failure** | **failure** |
| 2 [Linux 114521424687](https://github.com/VladChok/maya-toolkit/actions/runs/38156277055/job/114521424687) | **251 PASS / 32 SKIP** | **77 PASS** | **29 PASS** | **24/24** | **46/46** | **success** |
| 2 [Windows 114521424490](https://github.com/VladChok/maya-toolkit/actions/runs/38156277055/job/114521424490) | **283 PASS / 0 SKIP** | **77 PASS** | **29 PASS** | **24/24** | **46/46** | **success** |

Each suite has exactly 283 unique leaf identities and all required IDs present; live ID/outcome/SKIP-reason comparisons match the archived JSON records for all four jobs. Each Linux skip set is exactly the 32 approved IDs. The separate Windows-only gate passes all 32 in both attempts. Attempt 2 therefore supplies complete evidence for both operating systems, without borrowing Windows JS success from another run.

Both runners installed Playwright 1.56.0 and Chromium 141.0.7390.37, build v1194, and used CPython 3.13.16. Chromium tests actually ran: 77 PASS per OS in attempt 2, with zero browser skips.

[Attempt 2 fixture records](https://github.com/VladChok/maya-toolkit/blob/d08f217998a8923bbbeecfe13034caf58a4d7364/handoffs/toolvault-w3-2/ci/run-38156277055/attempt-2/gate-windows/gate-windows-fixtures.json) report clean initial checkouts, preview HTTP 200, LF bytes equal to Git blobs on both OSes, including Windows `core.autocrlf=true`. Catalog hash: `672c381519d4b57b0aa78cf15272be00d2790257bd01b8dea4d895f8703463c8`; source/preview hash: `3988bcd0aa5fca5b6718c0110ea9faa6d9512b66cc80faf02bd0f61143548cff`. Later records report `worktree_clean=false`; prior gate JSON files are written into the checkout, so this flag alone is not evidence of a tracked source edit.

Artifact API provenance and upload logs agree for the current, unexpired attempt-2 artifacts:

| Artifact | ID / bytes | Upload ZIP SHA-256 |
| --- | --- | --- |
| gate-linux | 11708619190 / 8749 | `e30eea162220363cb984393abb29615676707b1ccf7b2cc23020de443c0e7fef` |
| gate-windows | 11709450434 / 10109 | `d5f9307029114eb01da85019b24318e73ea70492f6771066fffd0652161bcaf7` |

Both artifact API entries reference this run and HEAD. The current listing contains only attempt-2 artifacts. Attempt-1 uploads are separately established by the original logs: Linux ID 11708980142 / 8755 bytes / `d21bd5b01c69ef5f27808ea3769d02de92a8cfbcd090eb4b9d341a803ad0c9ba`; Windows ID 11708568871 / 10995 bytes / `d5fc6f7b163527812ecc0e79907ba4a193916205210d7952364be17c1b3d2e58`.

The ZIP archives were not independently downloaded, unpacked and rehashed. Digest agreement is between GitHub's API and live upload logs; record-content corroboration is against the separately committed JSON and live test output. This is not a claim of cryptographic equality between those archived JSON files and ZIP members.

## W3.2-A1-01 — B10 reliability finding

**Priority:** P3. **Disposition:** DEFERRED, open. **Tracking:** this finding ID and report; recommended owner is the ToolVault browser-test maintainer, with Friday deciding follow-up scheduling during C.4 planning. No issue or PR was created or edited.

**Observed failure.** Attempt-1 Windows fails [B10](https://github.com/VladChok/maya-toolkit/blob/705020b2f090e4579eaa608542538298a654b1e5/tests/test_toolvault_registry_browser.py#L288) at `self.select("Tool 001")`, before the stale-detail assertions. The [live Windows job](https://github.com/VladChok/maya-toolkit/actions/runs/38156277055/job/114519808031) reports `Locator.click: Timeout 30000ms exceeded`: the locator resolves to the `family-001` option, waits for visibility/enabled/stable state, then says the element was detached from the DOM and retries. The final suite record has exactly one ERROR, the gate prints FAIL, exits 1, and the job fails. There is no successful click or failed HTTP-409 assertion in that traceback.

**Source-supported explanation, not a proven reconstruction.** The [test helper](https://github.com/VladChok/maya-toolkit/blob/705020b2f090e4579eaa608542538298a654b1e5/tests/test_toolvault_registry_browser.py#L151) waits only until catalog text is no longer “Loading catalog…”. B10 immediately switches the test store to another generation before clicking. The [store pins its selected generation separately per request](https://github.com/VladChok/maya-toolkit/blob/705020b2f090e4579eaa608542538298a654b1e5/tests/test_toolvault_registry_browser.py#L69). Meanwhile [application startup](https://github.com/VladChok/maya-toolkit/blob/705020b2f090e4579eaa608542538298a654b1e5/toolvault/ui/registry-app.js#L1221) starts catalog and categories independently. If a categories request is pinned after the switch, it can return the new revision while the displayed catalog belongs to the old one. [Revision reconciliation](https://github.com/VladChok/maya-toolkit/blob/705020b2f090e4579eaa608542538298a654b1e5/toolvault/ui/browser/adapters/registry/request-controller.js#L174) deliberately marks the catalog stale; [renderCatalog](https://github.com/VladChok/maya-toolkit/blob/705020b2f090e4579eaa608542538298a654b1e5/toolvault/ui/registry-app.js#L621) then removes its rows. That is a concrete mechanism compatible with the detached target and a missing readiness barrier in the test.

The available failure evidence has no Playwright trace, DOM snapshot or response-order capture identifying which transition detached this row. Therefore **a test synchronization defect is the leading source-supported hypothesis; the exact cause is unresolved, and a pre-existing product race cannot be excluded**. Product/test source being unchanged in W3.2 does not prove the absence of such a race.

**Retry and stress evidence.** Attempt 2 passes B10 on Windows and Linux on the same HEAD. Author-supplied [Linux 25-run log](https://github.com/VladChok/maya-toolkit/blob/d08f217998a8923bbbeecfe13034caf58a4d7364/handoffs/toolvault-w3-2/local-linux/b10-stress.log) and [Windows 30-run log](https://github.com/VladChok/maya-toolkit/blob/d08f217998a8923bbbeecfe13034caf58a4d7364/handoffs/toolvault-w3-2/local-windows/b10-stress-30x.log) report 25/25 and 30/30 isolated passes. They support intermittency but do not reproduce the failing scheduling conditions, measure a reliable failure rate, or close the finding. The Windows stress log contains PowerShell wrappers around unittest's stderr progress output; each run still reports OK. A successful retry is evidence for that attempt only.

**Impact and deferral rationale.** The observed defect causes a red CI run, delays acceptance and risks encouraging habitual retries. It did not produce a false PASS: the gate rejected it, and the next complete attempt independently executed all required tests. There is no observed stale-data acceptance or lost assertion in the successful attempt. The scope is gate-policy closure and C.4 planning, so this reliability issue is not a blocker for that decision. Future red B10 runs must still be investigated; this disposition does not authorize ignoring or skipping B10.

**Closure criteria for a separately authorized correction:**

1. Capture a failing request/DOM timeline or reproduce the ordering deterministically, including delayed categories versus catalog responses, to distinguish a test precondition error from a product race.
2. If synchronization is confirmed, establish that both initial catalog and categories belong to the intended starting revision before switching the test store. Preserve the real user click and assertions for HTTP 409, discarded stale detail, and reload recovery. Do not close with sleeps, force-clicks, retries or quarantine alone.
3. Keep B10 required and demonstrate the correction with controlled-order tests plus repeated un-retried Windows full-suite runs and Linux confirmation; document runtime versions, counts and any remaining failures.
4. If evidence shows incorrect product revision handling after valid readiness, reclassify and resolve that product defect before claiming its acceptance. Reassess this open P3 at the next integration acceptance gate.

## Limits and next gate

This is acceptance of the reviewed synthetic integration and gate contract. It excludes C.4 execution, live intake, Maya runtime, power-loss durability, adversarial isolation and production. Classification relies on the reviewed CPython unittest implementation; a runtime upgrade requires the fixture/subtest controls to remain green. Additional future tests still need inventory promotion through review.

GitHub currently reports `main.protected=false`; the rulesets API returns the account-plan restriction (“Upgrade to GitHub Pro or make this repository public”). CI is **not an enforced required merge check**. The workflow's existing branch triggers and manual dispatch do not themselves enforce merges.

**Recommendation:** accept W3.2 raw-SKIP closure and inventory v2; proceed to **C.4 planning only**, retaining W3.2-A1-01 as the explicit deferred P3 above. No further gate-policy correction is required by this review. No product/test/CI changes, merges, PR edits, live intake or C.4 execution were made.

**STOP FOR FRIDAY REVIEW.**
