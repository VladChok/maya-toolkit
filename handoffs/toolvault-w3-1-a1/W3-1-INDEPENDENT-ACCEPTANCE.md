# TOOLVAULT W3.1-A1 — Independent Gate Closure

**Overall reusable CI gate: CONDITIONAL.** The final CI run and the submitted 254-ID inventory are independently corroborated. XFAIL rejection is closed. Required-ID and ordinary test-skip enforcement are fixed, but a remaining skip-row filtering defect prevents full closure of W3-A1-02.

**Reviewer:** CODEX / independent backend reviewer  
**Review date:** 2026-10-11, Asia/Krasnoyarsk  
**Authority:** AUTHORIZED / REVIEW ONLY / TAKE=0  
**Review branch:** `review/toolvault-w3-1-a1-independent-acceptance`  
**Disposition:** STOP FOR FRIDAY REVIEW.

## 1. Separate verdicts

| Subject | Verdict | Disposition |
| --- | --- | --- |
| W3-A1-01: XFAIL may pass | **ACCEPT / CLOSED** | FAIL, ERROR, XPASS and XFAIL recorded by the runner all become problems before coverage filtering; write() returns 1. |
| W3-A1-02: skip membership and missing required IDs | **CONDITIONAL / PARTIALLY CLOSED** | Exact required leaf IDs, normalization, uniqueness, missing-ID checks and ordinary Linux/Windows skip checks work. Non-leaf SKIP records can still be ignored; see W3.1-A1-01. |
| Reusable W3.1 CI gate | **CONDITIONAL** | Fix W3.1-A1-01 and preserve the policy regression suite as required before relying on the gate for C.4 acceptance. |
| Actual CI execution at the reviewed SHA | **VERIFIED SUCCESS** | Both OSes ran all 271 expected methods; no hidden skip was found in this run. |

The 17 policy tests should be promoted into a reviewed inventory v2 **before C.4 acceptance uses this gate**. This is an explicit acceptance recommendation, not an instruction to implement C.4 or modify the repository in this review.

## 2. Baselines and review method

| Reference | Value |
| --- | --- |
| W3 | `81bd68b3aaf37c38207733fd09eb37efcc6ee635` |
| W3.1 | `ae357f3ad2d5d648f9e08d13bf8be3faf59888d7` |
| Implementation branch | `codex/toolvault-w3-1-gate-hardening`; live ref matches W3.1 |
| Implementation report | [immutable report](https://github.com/VladChok/maya-toolkit/blob/c0085813953bb2126ce113a73ef2c2a8df381d20/handoffs/toolvault-w3-1/W3-1-CI-GATE-HARDENING-REPORT.md) |
| Original findings | [W3 independent acceptance](https://github.com/VladChok/maya-toolkit/blob/25c1fb2dfd33c5a180bea7826f192014e64a9994/handoffs/toolvault-w3-a1/W3-INDEPENDENT-ACCEPTANCE.md) |
| Final CI | [run 38152099343](https://github.com/VladChok/maya-toolkit/actions/runs/38152099343), push, attempt 1 |

Live GitHub API reads independently supplied the comparison, source files/trees/ref, run metadata, job/step conclusions, complete decoded job logs and artifact metadata. The implementation report was treated as evidence to corroborate, not as authority for the verdict.

The W3 source inventory previously reviewed in this same review session was reused only after confirming that all 16 existing Python test modules have unchanged Git blob SHAs at W3.1. The added policy file defines 17 real test methods; its synthetic module source strings are not counted as discovered repository tests. All 271 IDs were matched to both live logs and both archived suite records.

For the remaining skip case, source analysis was checked against the exact CI Python version's [CPython 3.13.16 unittest suite implementation](https://github.com/python/cpython/blob/v3.13.16/Lib/unittest/suite.py#L233) and [case implementation](https://github.com/python/cpython/blob/v3.13.16/Lib/unittest/case.py#L54). Static counterexamples were evaluated using a JavaScript transcription of evaluate_suite. They are **not** claimed as fresh Python CLI reproductions. The reviewer shell could not start because of a host helper error; no local Python test execution or CI rerun was performed.

Only review evidence under `handoffs/toolvault-w3-1-a1/` is published. No product, test or CI implementation changes; no merge, PR edits or C.4 work.

## 3. Authorized diff and workflow

[W3 → W3.1 comparison](https://github.com/VladChok/maya-toolkit/compare/81bd68b3aaf37c38207733fd09eb37efcc6ee635...ae357f3ad2d5d648f9e08d13bf8be3faf59888d7) confirms one commit ahead, zero behind, W3 as merge base, and exactly four authorized paths:

| File | Delta |
| --- | --- |
| `tools/ci/toolvault_ci_gate.py` | +129 / −45 |
| `tools/ci/toolvault_required_tests.v1.json` | new, +315 |
| `tests/test_toolvault_ci_gate_policy.py` | new, +246 |
| `.github/workflows/toolvault-ci.yml` | +3 / −2 |

The workflow change adds the W3.1 branch to the push allow-list and updates two step names. Commands, job platforms, permissions, action SHA pins, dependency setup and upload settings are unchanged. The workflow still uses `contents: read`, checkout with `persist-credentials: false`, Python 3.13, Node 22, Playwright 1.56.0 and Linux/Windows jobs. It has no deployment, main/PR trigger or review-branch push trigger. No `continue-on-error` masks gate failure.

## 4. W3-A1-01: outcome rejection is closed

[REJECTED_OUTCOMES](https://github.com/VladChok/maya-toolkit/blob/ae357f3ad2d5d648f9e08d13bf8be3faf59888d7/tools/ci/toolvault_ci_gate.py#L40) includes all four outcomes: FAIL, ERROR, XPASS and XFAIL. [evaluate_suite](https://github.com/VladChok/maya-toolkit/blob/ae357f3ad2d5d648f9e08d13bf8be3faf59888d7/tools/ci/toolvault_ci_gate.py#L87) examines **every raw row** for these outcomes before excluding any row from identity/coverage analysis. Failures in subtests and errors in class/module fixtures therefore remain rejected.

The chain is:

`Recorder.addFailure/addError/addUnexpectedSuccess/addExpectedFailure → result.rows → evaluate_suite problems → write verdict FAIL / return 1 → sys.exit(main())`.

The [Windows-only command](https://github.com/VladChok/maya-toolkit/blob/ae357f3ad2d5d648f9e08d13bf8be3faf59888d7/tools/ci/toolvault_ci_gate.py#L195) rejects every non-PASS row and requires its normalized PASS list to equal the inventory's 32 IDs. Exceptions while loading inventory or executing the command also terminate nonzero; they cannot generate a successful gate, although an exception may prevent JSON creation.

The policy test [test_control_1_xfail_and_other_bad_outcomes_fail](https://github.com/VladChok/maya-toolkit/blob/ae357f3ad2d5d648f9e08d13bf8be3faf59888d7/tests/test_toolvault_ci_gate_policy.py#L99) exercises all four outcomes. The [real CLI XFAIL control](https://github.com/VladChok/maya-toolkit/blob/ae357f3ad2d5d648f9e08d13bf8be3faf59888d7/tests/test_toolvault_ci_gate_policy.py#L213) creates an actual expectedFailure unittest, runs the actual gate subprocess, and asserts exit 1, verdict FAIL, one XFAIL and the specific problem. The writer contract test separately verifies return 1/FAIL versus return 0.

**Boundary:** FAIL/ERROR/XPASS each have pure evaluator coverage; they do not each have a separate CLI negative-control test. Source inspection confirms their Recorder callbacks and the shared rejection/exit path. This is not described as four independent CLI executions.

No exception list for expected failures remains. No new closure condition is attached to W3-A1-01.

## 5. Inventory v1 and required-ID enforcement

The [submitted inventory](https://github.com/VladChok/maya-toolkit/blob/ae357f3ad2d5d648f9e08d13bf8be3faf59888d7/tools/ci/toolvault_required_tests.v1.json) contains exactly:

- **254** sorted, distinct, normalized required IDs, identical to the previously reviewed W3 source/CI inventory.
- **32 Windows-only IDs**, identical to the original named list: 19 handle walker (6 DirectoryBufferParserTests + 13 WindowsHandleWalkProof) and 13 GenerationStoreTests.
- **77 browser IDs** across six modules: B 17, M1 14, Inspector 14, Library 16, Scroll v13 9 and Scroll v131 7.
- A recomputed SHA-256 of the sorted IDs joined with newline, without a trailing newline: `5f0ee153d10e361d5f001f1d404b89c0a4a2274a038085366f74b1cdee6f765b`. It matches the declared value.

[load_inventory](https://github.com/VladChok/maya-toolkit/blob/ae357f3ad2d5d648f9e08d13bf8be3faf59888d7/tools/ci/toolvault_ci_gate.py#L54) validates normalized required strings, sort order, uniqueness, list/count/digest consistency, distinct 19+13 partition members that are contained in required, and browser count consistency.

[evaluate_suite](https://github.com/VladChok/maya-toolkit/blob/ae357f3ad2d5d648f9e08d13bf8be3faf59888d7/tools/ci/toolvault_ci_gate.py#L87) then:

1. Normalizes a single leading `tests.` prefix, matching explicit loading against unittest discovery.
2. Rejects duplicate normalized leaf IDs, including mixed prefixed/unprefixed duplicates.
3. Rejects every missing required ID; browser IDs receive the specific “missing browser test” message.
4. Allows extra IDs, reports them as additions, and still checks their ordinary outcomes.
5. On Linux, rejects ordinary leaf skips outside the 32-ID set, rejects disallowed reasons and rejects a present Windows-only method that did not skip. A missing Windows-only method is caught by required coverage.
6. On Windows, rejects ordinary leaf skips.
7. Removes the old count-floor shortcut: replacing a required method with a lookalike no longer preserves acceptance.

For the actual run, the Linux skipped set equals the 32 inventory IDs exactly; explicit Windows-only IDs match and all pass; every one also passes in the Windows full suite. No duplicate, missing, substituted or unnormalized required ID was found.

**Remaining boundary:** the list called `tests` excludes any row whose ID contains `" ("` before computing skip membership. That is the defect in section 8, not a failure of the submitted 254-ID list itself.

### What inventory validation does not certify

The validator checks **self-consistency**, not approval provenance or immutable version identity:

- The expected digest is stored in the same JSON as the list. A coordinated edit of list, count and digest is not an independently authenticated approval.
- It does not enforce that a changed v1 must become a new file/version, authenticate seeded_from, or pin the exact 254 IDs outside that file.
- Partition validation enforces sizes/subset/uniqueness, not module/class ownership; the submitted policy test adds ownership and 6-ABI assertions. Browser metadata is checked for consistency, not against a separately pinned set of six modules.
- The CLI deliberately accepts `--inventory`; the CLI tests use a valid synthetic **36-ID version-1** inventory. That is expected test configuration, not proof that the default CI used 36 IDs. Actual workflow commands use the reviewed default inventory.
- IDs do not authenticate test assertions or defend against malicious changes to tests/gate/workflow in the same checkout.

These are review/governance trust boundaries. The fetched default v1 is correct. No actual inventory substitution or digest mismatch occurred. “SHA-256 locked” must not be interpreted as tamper-proof approval enforcement. With repository write access, code review remains necessary; adding another editable checksum would not replace it.

## 6. Review of all 17 policy tests

The [test file](https://github.com/VladChok/maya-toolkit/blob/ae357f3ad2d5d648f9e08d13bf8be3faf59888d7/tests/test_toolvault_ci_gate_policy.py) contains **2 inventory tests + 9 policy/writer tests + 6 subprocess controls**.

| Coverage group | Assessment |
| --- | --- |
| Seed inventory and partition | Verifies version, W3 seed, 254 count, 19+13 module ownership, six ABI IDs and 77 browser IDs. |
| Inventory mutations | Exercises appended ID without count/digest update, 18+14 partition, unsorted required list and prefixed ID; requires InventoryError. |
| Positive policy | Both platforms and both ID prefixes; additions accepted/reported. |
| Negative policy | All four bad outcomes; wrong skipped ID with total retained; missing required ID replaced by lookalike; missing browser ID; Windows skip; duplicate normalized ID. |
| Writer contract | Problems produce return 1 and JSON FAIL; no problems produce return 0. |
| Real CLI controls | Five negative cases plus a passing positive case; real discovery, Recorder, evaluator, JSON writer and process exit. |

The [subprocess helper](https://github.com/VladChok/maya-toolkit/blob/ae357f3ad2d5d648f9e08d13bf8be3faf59888d7/tests/test_toolvault_ci_gate_policy.py#L171) writes disposable synthetic unittest modules and a synthetic inventory, then invokes the actual `tools/ci/toolvault_ci_gate.py suite --platform … --inventory … --start-dir … --out …` using `sys.executable`. It captures the process result and reads the resulting JSON. It does not mock subprocess.run, Recorder or evaluate_suite.

The five negative scenarios are actual expectedFailure; an unrelated skip with an allowed reason while preserving 32 skips; replacement of a required method; disappearance of a browser method; and unexpected Windows skips. The positive scenario exits 0 with PASS and no problems. XFAIL asserts both verdict and code explicitly; the other four assert code 1 and the relevant problem, relying on the separately tested shared writer for verdict mapping. The Windows negative scenario deliberately generates 32 skipped synthetic methods, so it is a skip-policy control, not a native NTFS execution proof.

**These tests exercise the actual failure contract, not only mocked rows.** They do not cover class/module fixture SKIPs or skipped subtests. The pure-policy “rows_for” helper intentionally fabricates leaf rows, which is useful for policy isolation but misses those unittest record shapes.

The live logs show all 17 tests passing on both OSes. The embedded `TOOLVAULT GATE unit: FAIL` line is deliberately printed by the passing writer-contract test. It is followed by its positive case and `ok`; it is neither the suite gate result nor a failed CI job.

## 7. Actual final CI and artifact evidence

[Run 38152099343](https://github.com/VladChok/maya-toolkit/actions/runs/38152099343) has head SHA `ae357f3ad2d5d648f9e08d13bf8be3faf59888d7`, event push, attempt 1, completed/success, 2026-10-11 15:38:11–15:42:37 UTC (22:38:11–22:42:37 Krasnoyarsk). Both checkout logs show the same SHA.

| Check | Linux | Windows |
| --- | --- | --- |
| Job | [114507479936](https://github.com/VladChok/maya-toolkit/actions/runs/38152099343/job/114507479936), success | [114507479669](https://github.com/VladChok/maya-toolkit/actions/runs/38152099343/job/114507479669), success |
| Fixtures | PASS; preview 200 | PASS; autocrlf=true; preview 200 |
| HTTP | **24 PASS / 0 FAIL** | **24 PASS / 0 FAIL** |
| Explicit Windows-only | Not a Linux step | **32 PASS / 0 SKIP** |
| Full Python | **271 run: 239 PASS / 32 SKIP** | **271 PASS / 0 SKIP** |
| Inventory coverage | **254/254**, 17 policy additions | **254/254**, 17 policy additions |
| Browser methods | **77 PASS** | **77 PASS** |
| P12 JavaScript | **46 PASS**, fail=0, skipped=0 | **46 PASS**, fail=0, skipped=0 |

Every one of the 271 archived result IDs/outcomes/reasons matches its live log. The ID set equals 254 unchanged W3 methods plus the 17 policy methods. No raw skipped holder/subtest row is present in this run. All seven JSON gate records name the correct head/run and have PASS with no problems. Fixture hashes/line endings remain consistent with the unchanged W3 files.

The two Windows ConnectionResetError traces at 15:40:40.866 and 15:41:57.523 UTC again terminate in `http.server.handle_one_request → rfile.readline → socket.recv_into`, with no application response-write frame. They are unrelated to the policy-test FAIL text and do not show a new response-write regression.

| Artifact | ID | Size | Reported ZIP SHA-256 |
| --- | ---: | ---: | --- |
| [gate-linux](https://github.com/VladChok/maya-toolkit/actions/runs/38152099343/artifacts/11707181752) | 11707181752 | 8521 | `6e62b1b65c60d4dc7d24aa05e7f4faf818c5a78047355fc4305b265ad6356986` |
| [gate-windows](https://github.com/VladChok/maya-toolkit/actions/runs/38152099343/artifacts/11707590333) | 11707590333 | 9840 | `63f199e685c4f488760d6efb671d92b6cbf777bbe5a630d91e9ccf1495e9889e` |

Artifact API metadata binds both to this run, branch, repository and SHA; each digest matches the live upload log. Both were unexpired, with expiry on 2026-11-10. Gate JSON content was read at the immutable implementation-evidence commit and semantically matched to live logs. This review does not claim a fresh ZIP rehash/extraction or byte-for-byte certification of archived JSON against ZIP entries.

Records: [Linux suite](https://github.com/VladChok/maya-toolkit/blob/c0085813953bb2126ce113a73ef2c2a8df381d20/handoffs/toolvault-w3-1/ci/run-38152099343/gate-linux/gate-linux-suite.json), [Windows suite](https://github.com/VladChok/maya-toolkit/blob/c0085813953bb2126ce113a73ef2c2a8df381d20/handoffs/toolvault-w3-1/ci/run-38152099343/gate-windows/gate-windows-suite.json), [Windows-only](https://github.com/VladChok/maya-toolkit/blob/c0085813953bb2126ce113a73ef2c2a8df381d20/handoffs/toolvault-w3-1/ci/run-38152099343/gate-windows/gate-windows-only.json). Independent decoded logs and verification data are retained in this review package.

## 8. Remaining finding: W3.1-A1-01 — P2 — Non-leaf SKIPs bypass the full-suite gate

**Location:** [evaluate_suite lines 89–102](https://github.com/VladChok/maya-toolkit/blob/ae357f3ad2d5d648f9e08d13bf8be3faf59888d7/tools/ci/toolvault_ci_gate.py#L89), with [Recorder.addSkip](https://github.com/VladChok/maya-toolkit/blob/ae357f3ad2d5d648f9e08d13bf8be3faf59888d7/tools/ci/toolvault_ci_gate.py#L153).

The first pass rejects FAIL/ERROR/XPASS/XFAIL, but not SKIP. The next line removes every row whose ID contains `" ("`. Only the remaining rows feed the skip checks.

Unittest uses that same shape for:

- `setUpClass (module.Class)`, `tearDownClass (module.Class)` and module fixture holders;
- parameterized subtests such as `module.Class.test_case (case=1)`.

This is not an arbitrary fabricated outcome. CPython's [fixture exception handling](https://github.com/python/cpython/blob/v3.13.16/Lib/unittest/suite.py#L233) calls result.addSkip for SkipTest; its [class teardown path](https://github.com/python/cpython/blob/v3.13.16/Lib/unittest/suite.py#L285) uses that handler. [Subtest SkipTest](https://github.com/python/cpython/blob/v3.13.16/Lib/unittest/case.py#L54) likewise calls addSkip, with [a parenthesized subtest ID](https://github.com/python/cpython/blob/v3.13.16/Lib/unittest/case.py#L1457). Recorder preserves these SKIP rows, then evaluate_suite discards them for skip accounting.

**Concrete source-derived witnesses:**

| Witness | Raw recorded outcomes | Gate's skip summary | Result from current policy |
| --- | --- | ---: | --- |
| Existing required class raises SkipTest from tearDownClass after all methods completed; Windows | 271 PASS + 1 SKIP holder | 0 | PASS / exit 0 |
| Same on Linux | 239 PASS + 33 SKIP | 32 | PASS / exit 0 |
| Optional GateCliNegativeControls setUpClass raises SkipTest; Windows | 265 PASS + 1 SKIP holder; six CLI controls never run | 0 | PASS / exit 0 |
| Added parameterized subtest raises SkipTest; Windows | Existing 271 PASS + 1 SKIP subtest | 0 | PASS / exit 0 |

The first case retains **all required IDs** and remains a bypass even after the 17 policy tests are promoted. The added-subtest case uses an optional parent; for a required parent, missing-parent coverage would ordinarily catch the absence of its success result. A required class skipped in setUpClass is also caught through missing IDs. These distinctions prevent overstating the defect.

The witnesses were derived from CPython/source and evaluated by the retained policy transcription; they were not run as new Python CLI probes in this session. The actual CI has none of these extra SKIPs.

**Impact:** the documented “Windows has no skips” and “Linux only the 32 named Windows-only skips” contract can be violated while the full-suite gate exits successfully. Its inventory.skipped summary can undercount the raw SKIP records.

**Closure criteria:**

1. Apply skip validation to every raw SKIP record before any coverage-only filtering. Windows must reject all such records; Linux may permit only the exact approved normalized leaf IDs with allowed reasons.
2. Keep leaf-ID uniqueness/required coverage separate from fixture/subtest outcome validation; do not discard outcomes based on a string-shape shortcut.
3. Add actual CLI negative controls for skipped class/module setup or teardown and parameterized subtests, including an optional class and a teardown after every required ID has completed.
4. Assert exit nonzero, JSON FAIL, a specific diagnostic and accurate skip accounting; retain positive controls for the ordinary 32 Linux skips and zero Windows skips.
5. Recheck a justified CI run after an authorized fix. No rerun of the unchanged current commit is needed to duplicate its already verified success.

## 9. Disposition of the 17 policy additions

**Recommendation: promote all 17 to inventory v2 before C.4 acceptance relies on this reusable gate.**

The current behavior is intentional and documented: inventory v1 is the 254-method W3 seed, and additions are optional. It is not evidence that any policy test was missed in this CI run. Nevertheless, removing the policy module leaves all 254 required IDs present and causes the current evaluator to return PASS on both platforms. The real CLI controls and inventory validation assertions could disappear without the gate detecting their absence.

This is an **acceptance condition**, not an allegation that v1 is malformed. For this already reviewed SHA, all 17 are independently confirmed. For a continuing acceptance barrier, the tests that protect that barrier should be required.

Closure should preserve v1 as historical evidence, add a reviewed versioned inventory containing the 17 policy IDs plus any new corrective regressions, update the gate's explicit default, and adapt version/count-specific policy assertions to the reviewed new baseline. Verify that deleting/replacing any required policy method or removing its module fails even if totals are preserved. Existing 254 IDs, the 32 Windows partition and 77 browser IDs must remain accounted for.

Promotion alone does **not** fix W3.1-A1-01; skip validation also needs correction. Do not treat the two actions as interchangeable.

## 10. Limitations, next gate and stop

Live main metadata still reports protected=false. The rulesets API still returns the plan-specific 403 requiring GitHub Pro or a public repository. CI is **not a required merge check**. These results are push evidence for an exact SHA, not automatic merge authorization.

Other boundaries remain unchanged: synthetic fixtures only; administrator Windows CI; no new non-admin proof; no C.4 25,000-row/concurrency/privacy acceptance; no live intake, trusted-root bootstrap, Maya installation/runtime, power-loss durability, adversarial isolation or production acceptance. Test IDs do not prove test-body strength. Branch protection and code-review governance remain separate from the local gate policy.

Friday can accept W3-A1-01 as closed and the observed W3.1 CI as valid evidence. Recommended next action is a separately authorized narrow gate follow-up for W3.1-A1-01 and inventory v2 promotion, followed by independent closure review. This report does not authorize or perform that work.

**STOP FOR FRIDAY REVIEW.**

## Appendix A. All 17 policy tests in final CI

Prefix for every row: `test_toolvault_ci_gate_policy.`.

| # | Test | Linux | Windows |
| --- | --- | --- | --- |
| 1 | `InventoryTests.test_seeded_inventory_and_confirmed_partition` | PASS | PASS |
| 2 | `InventoryTests.test_tampered_inventory_is_rejected` | PASS | PASS |
| 3 | `PolicyTests.test_correct_runs_pass_with_either_id_prefix` | PASS | PASS |
| 4 | `PolicyTests.test_reviewed_additions_are_allowed` | PASS | PASS |
| 5 | `PolicyTests.test_control_1_xfail_and_other_bad_outcomes_fail` | PASS | PASS |
| 6 | `PolicyTests.test_control_2_unrelated_skip_with_permitted_reason_fails` | PASS | PASS |
| 7 | `PolicyTests.test_control_3_required_test_replaced_with_same_total_fails` | PASS | PASS |
| 8 | `PolicyTests.test_control_4_missing_browser_test_fails` | PASS | PASS |
| 9 | `PolicyTests.test_control_5_unexpected_windows_skip_fails` | PASS | PASS |
| 10 | `PolicyTests.test_duplicate_ids_after_normalization_fail` | PASS | PASS |
| 11 | `PolicyTests.test_problems_make_the_gate_exit_nonzero` | PASS | PASS |
| 12 | `GateCliNegativeControls.test_positive_control_exit_zero` | PASS | PASS |
| 13 | `GateCliNegativeControls.test_cli_control_1_one_xfail_exits_nonzero` | PASS | PASS |
| 14 | `GateCliNegativeControls.test_cli_control_2_permitted_reason_on_unrelated_test_exits_nonzero` | PASS | PASS |
| 15 | `GateCliNegativeControls.test_cli_control_3_replaced_required_test_exits_nonzero` | PASS | PASS |
| 16 | `GateCliNegativeControls.test_cli_control_4_missing_browser_test_exits_nonzero` | PASS | PASS |
| 17 | `GateCliNegativeControls.test_cli_control_5_unexpected_windows_skip_exits_nonzero` | PASS | PASS |

## Appendix B. Independent evidence package

- [live-api-snapshot.json](evidence/live-api-snapshot.json): comparison, run/job metadata, source ref, artifacts and branch-protection limitation.
- [verification.json](evidence/verification.json): inventory digest/identity checks, all required and policy IDs, live-log matching, artifact checks and explicitly labelled static counterexamples with their evaluator transcription.
- [Linux decoded job log](evidence/run-38152099343-linux.log).
- [Windows decoded job log](evidence/run-38152099343-windows.log).

Archived gate records remain attributed to [the implementation evidence directory](https://github.com/VladChok/maya-toolkit/tree/c0085813953bb2126ce113a73ef2c2a8df381d20/handoffs/toolvault-w3-1/ci/run-38152099343); they are not presented as newly extracted ZIP files.
