# TOOLVAULT C.4-I0-A1 — Independent Foundation Acceptance

**Verdict: FAIL for foundation acceptance / HOLD C.4-I1 authorization pending a narrow I0.1 correction.** The inventory and reported second CI attempt are valid. The new aggregate validator has concrete paths to false ACCEPT, including a positive control that labels the real-pin measurement H-SWITCH. This is a finding about acceptance infrastructure, not evidence of a product defect or a performance failure.

Reviewer: CODEX, independent backend review. Date: 2026-10-12. Mode: SOURCE + EXISTING CI EVIDENCE / REVIEW ONLY / TAKE=0. **STOP FOR FRIDAY REVIEW.**

| Reviewed item | Pinned reference |
| --- | --- |
| Accepted baseline | `705020b2f090e4579eaa608542538298a654b1e5` |
| I0 implementation | `8a04d2102183dbdf20da8e811ef142478658b551`, parent exactly `705020b`; tree `2bd34477c3821671800eaa10e85fd0910392f807` |
| Approved design supplied by Friday | [docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md) |
| Implementation report and its evidence | [handoffs/toolvault-c4-i0/C4-I0-FOUNDATION-REPORT.md](https://github.com/VladChok/maya-toolkit/blob/860e44559d803074c217bad08f8268ef8df7484f/handoffs/toolvault-c4-i0/C4-I0-FOUNDATION-REPORT.md); branch resolved to `860e44559d803074c217bad08f8268ef8df7484f` for this review |
| CI | [run 38168464063](https://github.com/VladChok/maya-toolkit/actions/runs/38168464063), attempts 1 and 2, both exact I0 SHA |
| This review | `review/toolvault-c4-i0-a1-independent`, based on I0; only this report is added |

**Separate dispositions**

| Area | Verdict | Scope / reason |
| --- | --- | --- |
| Manifest integrity | CONDITIONAL | Arithmetic, unique IDs, vector expansion and current D-05 alias are correct. Subcase class/profile bindings and C-02 assertion contract need correction (01, 03, 07). |
| Threshold contract | ACCEPT for numerical transcription; metadata follow-up | Every threshold, unit, STOP value and job quota agrees with the supplied design. No measured compliance is asserted. Add the approval timestamp/reference before I2 (10); validation/enforcement gaps belong to 05 and 02. |
| Aggregate validator | FAIL | False ACCEPT paths in 01–07. Fast-only rejection and ordinary negative controls do work. |
| Synthetic support / harness | CONDITIONAL | Useful small fixtures, independent core oracle and separate pin wrappers; whole-document/detail and coverage guarantees are incomplete (04, 08), with cleanup follow-up (09). |
| Inventory v3 and actual CI | ACCEPT as recorded evidence | 314 exact required IDs = 283 + 31; 32 Windows-only and 77 browser IDs preserved. Attempt 1 failed; attempt 2 passed. Neither result closes C.4. |
| Overall C.4-I0 foundation | FAIL | Correct acceptance infrastructure before authorizing I1 consumers. No need to repeat W1–W3.2 acceptance. |
| B10 reliability | W3.2-A1-01 remains OPEN / DEFERRED P3 | Same click/detached-DOM signature recurred. Recommend bounded E-01…E-05 diagnostics before I1 browser work is authorized, rather than postponing until expensive workload execution. Historical causality remains unresolved. |

**Review method and limits**

Read the pinned implementation, approved plan, all ten changed files, the two new test modules, implementation-report controls, four live job logs, run/attempt/job metadata and artifact metadata. Independently reconstructed inventory additions, vector ID sets, scenario × subcase × OS keys and SHA-256 values in memory. Downloaded both attempt-2 ZIP artifacts through GitHub CLI, independently hashed their bytes, and compared all seven extracted JSON files with the pinned handoff copies. No Python tests, validator CLI controls, server, browser, workload or CI were executed by this reviewer. Counterexamples below are static control-flow proofs, explicitly not claimed as local reproduction runs. Existing CI and off-branch control reports are attributed as such.

No product, test, workflow, inventory or threshold changes were made. No PR status, merge, deployment, live intake or C.4 execution was performed. GitHub `main.protected` is false at review time; the previously documented branch-protection limitation remains, so CI is not an enforced required merge check.

**A. Write-set and inventory**

The [baseline comparison](https://github.com/VladChok/maya-toolkit/compare/705020b2f090e4579eaa608542538298a654b1e5...8a04d2102183dbdf20da8e811ef142478658b551) is one commit and exactly these ten authorized files:

| File | Change verified |
| --- | --- |
| `.github/workflows/toolvault-ci.yml` | One added I0 push branch trigger |
| `tools/ci/toolvault_c4_manifest.v1.json` | New, 4,329 lines |
| `tools/ci/toolvault_c4_thresholds.v1.json` | New, 355 lines |
| `tools/ci/toolvault_c4_acceptance.py` | New, 292 lines |
| `tests/toolvault_c4_support.py` | New, 538 lines |
| `tests/test_toolvault_c4_support_selfcheck.py` | New, 240 lines, 13 test IDs |
| `tests/test_toolvault_c4_acceptance_policy.py` | New, 276 lines, 18 test IDs |
| `tools/ci/toolvault_required_tests.v3.json` | New, 386 lines |
| `tools/ci/toolvault_ci_gate.py` | v3 default plus explanatory comments/docstring only |
| `tests/test_toolvault_ci_gate_policy.py` | v2 historical constants/load and v3 version/count/preservation assertions only; 9 added / 5 removed lines in GitHub's diff |

No gate outcome, Recorder, raw-SKIP, ID normalization or skip-policy logic changed. All 29 earlier policy test identities remain. The earlier inventories, B10 test and all product files are unchanged. In particular v1 blob is `4d237391e297d88475a3e09d021052d1df94a608`, v2 blob `7844e8b78aee43735b24e8cd9692922fce35f0f1`, and B10 module blob `0ede5de119d2d5571a19b736f83ff78cdf85e115`.

Independent static source enumeration of the two new modules produced exactly the 31 IDs listed at the end of this report. Their set equals v3 minus v2, with no extra or missing ID; all 314 IDs are unique and normalized without a leading `tests.`. All 283 v2 IDs are retained; Windows partitions remain 19 handle-walker + 13 GenerationStore; the six existing browser modules still contribute exactly 77 required IDs.

| Integrity value | Independently recomputed SHA-256 |
| --- | --- |
| v3 sorted required IDs, LF joined without final LF | `2e882bf771dddbedb18793993f95a8043e405f8a695c192e916c72d804f37856` |
| v3 file bytes | `eca4ff1c1cefa98f93c2b9e9dfb31337821356c29600edee554f6da0d1732078` |
| v2 prior required-ID digest | `21503fd7db15edf9fee8b0597293d8a8c1553daf3594813d34fe1a2386b98fbf` |
| Manifest file bytes | `1e2aeab6f2201d52faf7042b95a1c38ee36ae7e3934c83299759aa9f4f7b7b82` |
| Manifest canonical JSON | `af275dbdc624cc41d80ea6fe4471524c925a2468c9e4cdd0d75fce11992429da` |
| Mandatory record keys, sorted and LF joined | `55977e147e50c68c54cf1b40c3adde9d1abde6cff64a48e6054d142bc47b806a` |
| Threshold file bytes | `1960ce0035a31b98d1ae0ea2c5c9e76d49c9f31eb6db64cd9a57bb3b8435fba3` |
| Threshold canonical JSON | `22724b08c9d4b002094f2efe7caf42d9ea867bb689f84ae46a3070fd911fbc95` |

These match the pinned implementation evidence. All seven profile recipe hashes also recompute correctly. Those hashes identify the encoded recipe specification, not generated dataset bytes; the recipes refer to the pinned plan for details.

**B. Manifest and threshold cross-check**

61 scenario definitions = 48 mandatory + 13 diagnostic; mandatory = 37 fast + 11 workload. There are **826 unique mandatory record keys**, exactly **413 per OS = 377 fast + 36 workload**. The 37/11 counts are scenario counts, not record counts. There are no duplicate scenario IDs, no duplicate subcase IDs even across scenarios, and no duplicate full keys. Only `C-09b-L` and `C-09b-W` have single-OS applicability; all other executable subcases require both OSes.

| Vector scenario | Exact subcases per OS |
| --- | ---: |
| A-05 / Table V | 75 |
| A-06 | 7 |
| A-01 / GET–HEAD pairs | 86 |
| A-07 | 9 |
| A-09 / Table S | 36 |
| D-03 | 44 |
| D-06 | 58 |
| D-07 | 14 |
| Total | **329** |

Reconstructed the expansion independently from design §3.4: V-66a/b, V-67a…e; A-01 excludes the eight non-GET V cases; D-03 is six fields × seven negative vectors + two positive controls; D-06 is 32 denied-host + 16 denied-origin + 9 allowed combinations + one precedence case. Manifest spelling `claim_value` denotes the plan's claim `value`; `GETSTATIC`, `POST405`, `NOORIGIN/MATCH/MATCHUPPER` make the D-06 combinations explicit. A-01 records are pairs, so 329 is not an HTTP request count.

Current D-05 has zero own subcases and `satisfied_by: A-09`; A-09's S01…S36 are still required on both OSes. Therefore current Table S coverage is represented once, with neither 72 duplicated D-05 records nor a missing target. Generic alias validation is nevertheless absent (07).

FULL-A / B rows are correctly recorded as 200,003 / 198,489; A2/B2 refer to identical A/B content under new identities; W-OBS-25K projects 24,753 rows; LEAN's 75,005 is diagnostic. No workload has been generated by I0's committed implementation or its reviewed CI commands. W-OBS-B lacks a redundant total-row field but its pinned recipe preserves the W-OBS row composition; this is not itself a failure.

All 15 metric entries transcribe the design numerically:

| Metric | Unit / statistic | Linux | Windows |
| --- | --- | ---: | ---: |
| T1 | seconds, each build | 120 | 180 |
| T2 | bytes, each build | 100,663,296 | 100,663,296 |
| T3-F | ms, p95 of 30 | 1,500 | 2,500 |
| T3-R | ms, p95 of 30 | 3,000 | 4,500 |
| T4 | ms, p95 of 30 | 2,000 | 3,000 |
| T5 | ms, p95 of 30 | 2,500 | 3,500 |
| T6 | ms, p95 of 30 | 2,000 | 3,000 |
| T7 | seconds, full walk | 600 | 900 |
| T8 | bytes, server resident high-water per fresh scope | 536,870,912 | 536,870,912 |
| T9 | bytes, existing JSON product cap | 262,144 | 262,144 |
| T10 | seconds, each ingest A/B | 180 | 240 |
| T10-RB | seconds, rollback A2 | 180 | 240 |
| T11 | bytes, closed control DB after A/B/A2 | 67,108,864 | 67,108,864 |
| T12a | ms, maximum of 10 first-page trials | 5,000 | 7,000 |
| T12b | ms, maximum of 10 Load-next-at-600 trials | 3,000 | 5,000 |

Three warm-ups / 30 timed values and p95 index 28 are correct; T12a/b are an exact millisecond encoding of design T12(a)/(b), not changed targets. T9 remains `product_bound`; all others are prospective performance targets. Approval metadata says APPROVED / FRIDAY / C.4-I0 / version 1. The supplied design still calls the numbers PROPOSED and explicitly delegates approval to the later threshold contract; this review preserves Friday's stated acceptance of I0 rather than inventing new approval or measurements. Missing date is recorded in 10.

STOP values match: 600/1,800 s scenario ceilings; 60 s ordinary response, 10 s browser/barrier/join, DX03 240 s exception; 1.5 GiB per builder/server; aggregate min(4 GiB, 70% available RAM); temp plus artifacts 2 GiB; generation 256 MiB; evidence 512 MiB; three failure traces; 16 readers / 64 connections / two pages, DX01 256 sockets; ordinary 16 generations / 64 events, C12 exception 128 publications / 129 attempts / 520 events. Fast internal/outer 25/30 and 35/40 minutes; workload 70/75 and 85/90. Every per-scenario quota matches design §8.2 and sums to 70/85; outer mandatory allocation is 235 runner-minutes. The E batch limit is 20 minutes per OS. These are encoded limits, not a demonstrated runtime enforcement result.

**C. Findings and closure criteria**

All counterexamples start from the existing `synthetic_records()` positive control unless stated otherwise. A statement “ACCEPT remains reachable” follows the unchanged source branches; it is not a claim that this reviewer executed that mutation.

**C4-I0-A1-01 — P1 — Evidence class and profile are not bound to the individual subcase.**

Location: [tools/ci/toolvault_c4_manifest.v1.json:3522–3565](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_manifest.v1.json#L3522-L3565), [tools/ci/toolvault_c4_acceptance.py:208–211](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_acceptance.py#L208-L211), [tests/test_toolvault_c4_acceptance_policy.py:37–50](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tests/test_toolvault_c4_acceptance_policy.py#L37-L50). Related A-13 definition: [tools/ci/toolvault_c4_manifest.v1.json:2032–2068](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_manifest.v1.json#L2032-L2068); design [docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md:83–90](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md#L83-L90) and [docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md:665–680](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md#L665-L680).

The validator accepts any class from the scenario-wide list. B03-F and B03-R share [H-SWITCH, H-REAL], so B03-R can use H-SWITCH while claiming T3-R, and B03-F can use H-REAL. The existing positive control selects the first class for every subcase: **its B03-R is already H-SWITCH**, and `test_positive_synthetic_control_accepts` / the CLI positive control pass in actual CI. Similarly A13-503/EMPTY can claim H-SWITCH and A13-413 can claim H-REAL, despite the latter having no family detail path. V-67a…e/68/69 and their HEAD twins also need H-REAL rather than a scenario-wide union.

The result's profile is not validated at all: the envelope merely lists recipe hashes. A result with `profile: "LEAN"` in a FULL-required cell is ignored as an extra field; absent profiles are also accepted. This permits accidental use of a different harness/workload while retaining a correct list of recipe declarations.

Impact: cheaper test-harness pinning can satisfy the real-store performance gate; candidate-only and family-bearing evidence can be conflated. This directly defeats the explicit H-SWITCH/H-REAL boundary.

Closure before I1: assign required class and profile(s) at subcase level and validate them. B03-F must bind H-SWITCH/FULL-A; B03-R H-REAL/W-OBS-25K. Audit mixed-class A cases, fixtures and Registry/fixture-mode rows. Bind the selected generated dataset identity to each measurement, retaining specification hash versus dataset hash as distinct fields. Add real-CLI controls for swapped class, missing/wrong profile and LEAN substitution, plus a correctly labelled positive control.

**C4-I0-A1-02 — P1 — A-15 and provenance validation accept a summary without the complete fast evidence or consistent nested records.**

Location: [tools/ci/toolvault_c4_acceptance.py:125–156](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_acceptance.py#L125-L156), [tools/ci/toolvault_c4_manifest.v1.json:2070–2086](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_manifest.v1.json#L2070-L2086), [tests/test_toolvault_c4_acceptance_policy.py:63–75](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tests/test_toolvault_c4_acceptance_policy.py#L63-L75); required inputs [docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md:775–801](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md#L775-L801).

Only outer `source_sha`, five nonempty provenance fields, `gate.verdict`, `gate.problems`, inventory version and three skip counters are checked. The passing fixture contains **no suite test list/counts, fixtures result, HTTP result, JS result, Windows-only result or inventory digest/required-present count**. A15-GATE is just PASS. Thus missing JS/HTTP/fixtures proof is already accepted by the positive control.

Concrete inconsistent-record counterexample: retain `gate.verdict: "PASS"`, `problems: []` and the expected skip fields, but add `gate.counts: {"ERROR": 1}`, `gate.inventory.required_present: 0` and `gate.environment.head` set to another SHA. ACCEPT remains reachable because those fields are unread. This is more than the acknowledged inability to authenticate GitHub artifacts: even contradictions in supplied nested evidence are not rejected. The four positive-control envelopes also reuse the same run/job/artifact IDs across different OS/suite slots, with no consistency check.

Impact: an incomplete or incorrectly assembled wrapper record can claim compatibility and one-HEAD evidence while actual constituent gates are missing, failed or from another build. The matching outer SHA check alone is insufficient.

Closure before I1: define the evidence envelope and ingestion boundary for all required constituents. Require the suite inventory identity/digest, required-present IDs/counts and allowed raw outcomes; fixtures; HTTP 24/24; JS 46/46; Windows-only 32/32 where applicable. Check nested source/platform/run/attempt/job relationships and constituent outcomes. Validate provenance types/digest syntax and explicitly bind the accepted run attempts through a trusted collector or reviewed provenance manifest. Require the workload hardware/environment and completion/STOP records needed to apply runner-bound limits. This does not require the offline validator itself to call GitHub, but the final acceptance procedure must authenticate artifacts and their permitted attempts externally. A nonempty artifact ID is not proof of that step.

**C4-I0-A1-03 — P2 — C-02's 400-record requirement is stored at an unread level; grouped assertions have no completeness contract.**

Location: [tools/ci/toolvault_c4_manifest.v1.json:2134–2156](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_manifest.v1.json#L2134-L2156), [tools/ci/toolvault_c4_acceptance.py:211–211](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_acceptance.py#L211-L211), [tools/ci/toolvault_c4_acceptance.py:257–259](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_acceptance.py#L257-L259); design [docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md:503–517](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md#L503-L517).

`records: 400` is attached to the C-02 **scenario**. `_check_measurements` receives only its subcase, and checks `subcase.get("records")`. Consequently `C-02/C-02` with PASS/H-SWITCH and `records: 0, worker_exceptions: 1` is accepted. B06-SCHEDULE puts 400 in the correct subcase and rejects a missing/wrong count; the small schedule does not.

Beyond this concrete mismatch, A02-ALL, A04-ALL, A08-ALL, A11-JOURNEY, C-03/C-04, D04-ALL and similar grouped records contain only an outcome/class obligation. They do not enumerate completion of their required headers/routes/limits/steps. For example a PASS A11-JOURNEY has no evidence that all nine Load-next steps, terminal behavior, filters and evidence navigation ran. The 329 vector IDs are correctly expanded, but they do not eliminate omissions inside the remaining grouped scenarios.

Closure before I1: fix C-02's schema placement and require 400 records, zero worker exceptions, switch schedule/known revisions and closed pins. Freeze required assertion/step identities or a structured completion record for grouped scenarios, and make future emitters issue PASS only after all are consumed. Missing a mandatory assertion must reject even if the outer result says PASS. Preserve the 826 identities or version/review any changed manifest; do not silently redefine what an existing PASS means. Negative controls must omit individual steps and submit explicit partial counts.

**C4-I0-A1-04 — P2 — Nonzero privacy scanning does not establish the required surface/field coverage.**

Location: [tools/ci/toolvault_c4_acceptance.py:260–269](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_acceptance.py#L260-L269), [tests/toolvault_c4_support.py:156–162](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tests/toolvault_c4_support.py#L156-L162), [tests/toolvault_c4_support.py:325–377](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tests/toolvault_c4_support.py#L325-L377), [tests/test_toolvault_c4_support_selfcheck.py:140–171](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tests/test_toolvault_c4_support_selfcheck.py#L140-L171); design [docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md:533–542](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md#L533-L542) and [docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md:591–602](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md#L591-L602).

The aggregate accepts any nonempty `surfaces` map whose byte sum is positive; it does not require per-route body/header/URL coverage or DOM/console/network coverage for D-10. `items` is not checked. It also accepts any positive `public_found` key instead of the designated control. Its positive control supplies only one generic `http` surface for every privacy scenario, including browser exposure.

Static counterexample: leave all seven `stored` counts positive, set `surfaces: {"unused": {"items": 0, "bytes": 1}}`, `public_found: {"unrelated": 1}`, `hits: 0`. The validator accepts this without the required routes, body scans, public sentinel or browser surfaces. The support scanner has the analogous limitation: with positive stored counts, scanning only the public-control string produces PASS even if every real public output was omitted. These checks prove some scanning, not the design's complete coverage.

The field registry is also narrower than the plan: it lacks explicit candidate-ID, candidate numeric-field and registry_meta.root_id coverage; dynamic H-REAL sentinels are not represented. The public control is placed in **description**, while design §3.3.1 specifies **display_name**. Registry projection self-checks are useful evidence, but not FX-CAN-HTTP or D-10 coverage.

Closure before I1: freeze route/surface/class requirements and designated positive-control keys per scenario; check counts and coverage against the completed request/DOM ledger. Assert each required hidden field is stored and exercised, with explicit collision-safe handling of numeric sentinels and H-REAL runtime identities. Restore the specified display-name control or obtain a documented design amendment. Delete-one-surface, zero-items/positive-bytes, wrong-positive-control and partial-route controls must fail through the CLI. Keep intentionally public relative path-like text separate from hidden canaries and stdlib request reflection.

**C4-I0-A1-05 — P2 — Invalid numeric values and an over-STOP timed request can pass threshold validation.**

Location: [tools/ci/toolvault_c4_acceptance.py:217–249](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_acceptance.py#L217-L249) and [tools/ci/toolvault_c4_acceptance.py:280–283](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_acceptance.py#L280-L283).

For single `values`, the validator checks numeric type and `value > limit`, with no finite/nonnegative check and no exclusion of booleans. Replace B02-BUILD-1's T1 with `{"value": -1, "unit": "s"}`: ACCEPT remains reachable. `NaN` also passes this branch because it is a float and comparison with the limit is false; `-Infinity` passes. The CLI uses default `json.loads`, which accepts these constants. See [Python 3.13 JSON nonfinite values](https://docs.python.org/3.13/library/json.html#infinite-and-nan-number-values).

Sample validation does reject negative values and NaN, but accepts booleans and positive infinity. A p95 series of 29 values at 1 ms followed by `Infinity` still has a 29th value of 1 ms. A wholly finite example, 29 × 1 ms plus 61,000 ms for B04-H1, also passes T4 while exceeding the approved 60-second per-response STOP. The last observation must be retained; it need not make p95 fail, but it must not erase an independent STOP violation. T9 accepts boolean `true` as an integer byte count. Byte metrics also allow nonsensical negative/fractional values.

Closure before I1: exact scalar types (exclude bool), finite numbers, nonnegative durations, integer byte/count domains and bounded numeric sizes. Reject nonstandard JSON constants at decode, and explicitly reject over-STOP samples or require an independently validated STOP outcome. Keep nearest-rank p95 and all approved thresholds unchanged. Test negative/NaN/infinite/bool/fractional-byte values, boundary values, retained outliers and per-response STOP separately.

**C4-I0-A1-06 — P2 — Raw result outcomes can disappear outside their applicable OS; malformed input lacks a fail-closed JSON result.**

Location: [tools/ci/toolvault_c4_acceptance.py:135–143](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_acceptance.py#L135-L143), [tools/ci/toolvault_c4_acceptance.py:171–206](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_acceptance.py#L171-L206), [tools/ci/toolvault_c4_acceptance.py:272–288](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_acceptance.py#L272-L288).

The input loop recognizes (scenario, subcase) but never checks that record OS belongs to that subcase. Outcomes are validated later only for required OS slots. Append to the otherwise complete **Linux fast** record:
`{"scenario":"C-09","subcase":"C-09b-W","outcome":"SKIP","evidence_class":"H-REAL"}`.
All legitimate mandatory keys remain present. The extra SKIP is stored under Linux and never examined by the Windows-only expectation; the early failure scan only catches FAIL/ERROR. Therefore ACCEPT remains reachable. XFAIL, XPASS, BLOCKED or an unknown outcome in that extra slot behaves similarly. FAIL/ERROR there is caught early, and the same SKIP in its legitimate required slot is correctly rejected. Duplicate inapplicable records are also ignored. Diagnostic outcomes are not comprehensively classified; FAIL/ERROR happen to taint the aggregate via the envelope check, while other non-PASS values may be ignored.

Malformed JSON/object shapes can raise before a verdict is written: record `null`, a result `null`, non-dict provenance, unhashable scenario IDs, or missing contract keys. This exits nonzero, so it is not itself ACCEPT, but it breaks the structured failure contract and can leave an old `--out` file untouched. Duplicate JSON keys are silently last-wins: a raw `"outcome":"FAIL","outcome":"PASS"` pair loses the recorded FAIL before validation. Default decoding behavior is documented in [Python 3.13 JSON repeated names](https://docs.python.org/3.13/library/json.html#repeated-names-within-an-object). Unknown result metric fields are silently ignored.

Closure before I1: validate every raw result's shape, allowed identity, OS, suite and outcome before any filtering. Define diagnostic severity policy explicitly without allowing diagnostic results to satisfy mandatory slots. Reject duplicate JSON object keys, unknown measurement keys, invalid types and inapplicable records. Emit a fresh machine-readable non-ACCEPT result and nonzero exit for parse/schema failures; prevent reuse of a stale verdict. Add real CLI controls for these inputs.

**C4-I0-A1-07 — P2 — Contract validation does not validate satisfied_by relationships or the full metric/subcase schema.**

Location: [tools/ci/toolvault_c4_acceptance.py:63–94](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_acceptance.py#L63-L94) and [tools/ci/toolvault_c4_acceptance.py:188–191](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_acceptance.py#L188-L191); valid current alias [tools/ci/toolvault_c4_manifest.v1.json:2836–2847](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_manifest.v1.json#L2836-L2847).

Current D-05→A-09 is correct, as verified above. However, any truthy `satisfied_by` suppresses a mandatory scenario without validating its target, kind, suite, OS, cycles or whether it also has its own subcases.

Static alternate-contract counterexample: add `"satisfied_by":"NO-SUCH-SCENARIO"` to A-07, update only the evidence envelope's canonical manifest hash, and omit all A-07 results. Its subcase IDs and recorded mandatory-key digest remain unchanged, so `check_contracts` still passes; A-07 is then skipped and ACCEPT remains reachable. No threshold or product data change is needed. This requires changing the supplied manifest; it is a schema-validation defect, **not** an assertion that an attacker can silently change a pinned trusted checkout.

The contract check also only checks scenario-level `metrics`. It does not cross-check subcase `metric`/`values`, sample rules/statistic, threshold `applies_to`, per-scenario vector counts or permitted kind/suite/OS enums comprehensively. Bad references may crash later, while unknown optional fields can be ignored.

Closure before I1: validate the complete contract schema and alias graph before accepting records; aliases must target compatible existing mandatory coverage with no cycles or own executable subcases. Check the required metric mapping both directions and exact sampling contract. Pin approved contract hashes/version through the trusted invocation. Current D-05 must remain a single Table S record set. Add alias-to-missing/diagnostic/self/cycle, alias-with-own-subcases and unknown-metric controls.

**C4-I0-A1-08 — P2 — The detail detector compares a projection, not the complete response promised by the design.**

Location: [tests/toolvault_c4_support.py:258–321](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tests/toolvault_c4_support.py#L258-L321), [tests/test_toolvault_c4_support_selfcheck.py:80–89](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tests/test_toolvault_c4_support_selfcheck.py#L80-L89) and [tests/test_toolvault_c4_support_selfcheck.py:114–133](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tests/test_toolvault_c4_support_selfcheck.py#L114-L133); design [docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md:102–124](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md#L102-L124).

`project_detail` discards `evidence_next_cursor`, inventory statuses/family provenance, claim subject/evidence/provenance references, package tool/source/provenance references, sources, compatibility, installed state and license. Concrete counterexample: take a valid fam-002 detail with 100 evidence records and set `evidence_next_cursor = null`; `detect_detail` still returns no problems because the cursor is not projected. Likewise changing a claim's `subject_id` to another family leaves the comparison unchanged. This contradicts whole-document/nested-reference and continuation-presence coverage; it can miss mixed or incomplete data.

Catalog controls correctly reject mixed items, missing tags, missing/empty expected items, unknown revision and a B revision on A-tagged content. But the detector selects its oracle from the **response's own revision**; it does not bind to a request's pinned revision. ABA content A/A2 is intentionally identical, so relabelling A content with a known A2 revision cannot be detected without the request/ledger binding. H-REAL empty responses need their separate ledger/epoch check, which these populated catalog/detail helpers do not implement.

Closure before I1: compare the full defined response schema, including all nested references, fixed empty/unknown fields and cursor presence. Bind expected revision/generation to the observed request pin where the scenario requires it; treat ABA semantic equality and identity separately. Add removed-cursor, wrong nested subject/provenance, extra/missing field and A/A2 wrong-pin controls. Retain the independent recipe-derived oracle rather than importing the adapter as the expected-result implementation.

**C4-I0-A1-09 — P3 — Self-check cleanup is not guaranteed after setup failure, and Budget is cooperative.**

Location: [tests/test_toolvault_c4_support_selfcheck.py:26–38](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tests/test_toolvault_c4_support_selfcheck.py#L26-L38), [tests/test_toolvault_c4_support_selfcheck.py:212–236](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tests/test_toolvault_c4_support_selfcheck.py#L212-L236), [tests/toolvault_c4_support.py:492–538](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tests/toolvault_c4_support.py#L492-L538).

If building a fixture or `budget.check()` raises inside `setUpClass`, cleanup is not registered with `addClassCleanup`; `tearDownClass` will not run. A static example is a failed second build after A.sqlite exists: its temporary directory remains. [Python 3.13 unittest](https://docs.python.org/3.13/library/unittest.html#unittest.TestCase.addClassCleanup) explicitly distinguishes cleanup registered before setup failure. The resource self-checks also close manually after assertions instead of registering cleanup first.

`Budget.check` runs only when invoked, the fixture class checks once after setup, and `bounded_join` reports live threads without terminating them. It is not the supervisor deadline, process-tree memory/child termination or total-temp enforcement of design §8.3. This does not establish an unbounded workload ran; I0 only exercised small cooperative checks.

Closure: register class/test cleanup immediately after acquisition; use context management/finally for partial setup and assertion failures; test failure-path cleanup. Before I1 starts server/browser workers, explicitly connect cooperative helpers to bounded ownership/supervision and require live-thread/open-pin failures to propagate. Report cleanup failures; do not suppress them. This is a bounded P3 infrastructure correction, not the principal acceptance blocker.

**C4-I0-A1-10 — P3 — Approval provenance lacks the design's date field; runner metadata is a declaration.**

Location: [tools/ci/toolvault_c4_thresholds.v1.json:9–35](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_thresholds.v1.json#L9-L35), [tools/ci/toolvault_c4_acceptance.py:87–94](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tools/ci/toolvault_c4_acceptance.py#L87-L94); design [docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md:708–709](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md#L708-L709) and [docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md:769–772](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md#L769-L772).

The contract records FRIDAY/C.4-I0/version/status and immutable-number policy, but no approval date or immutable approval reference. The evaluator checks only status, not approver/authority/version consistency. The runner class and required hardware fields are text in the contract; neither the current evidence envelope nor positive fixture must supply them. The current CI logs identify images/software, but are not workload hardware measurements.

Closure before I2 measurement: record approval date/reference and the reviewed contract hash, validate required metadata/version, and require actual hardware/software/filesystem/concurrency evidence from the workload runner (see 02). If measured on another class, report incompatibility rather than widening limits. No change to the accepted numerical targets is recommended.


**D. What the existing controls do establish**

The ordinary mandatory-path logic is sound in several respects: fast-only evidence cannot ACCEPT; both fast and workload slots are required for each OS; outer SHA and contract hash mismatches reject; missing mandatory keys are NOT_COMPLETE; duplicated expected keys/slots fail; diagnostic evidence cannot fill mandatory slots; missing mandatory recipe declarations fail; PROPOSED thresholds and insufficient sample counts prevent acceptance. Required-slot SKIP/XFAIL/XPASS/FAIL/ERROR are failures, BLOCKED remains BLOCKED and NOT_RUN becomes NOT_COMPLETE. Process nonzero or reported assertion failures cause FAIL even when individual outcomes say PASS. Correctly shaped full walks, B06's 400-record counter and T9 oversize values are checked. p95 is recomputed from sorted samples at index 28; max is recomputed over ten trials. These positives do not negate the exceptional paths above.

The 18 new acceptance-policy tests include three contract tests, fourteen direct evaluator-control methods and one CLI method. The **committed real CLI method** ([tests/test_toolvault_c4_acceptance_policy.py:252–272](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tests/test_toolvault_c4_acceptance_policy.py#L252-L272)) invokes three cases: complete positive → exit 0/ACCEPT; fast-only → exit 1/NOT_COMPLETE; no records → exit 1/NOT_COMPLETE. Most semantic negative controls call `evaluate` directly. They are real evaluator calls, not mocked results, but they do **not** all test the CLI failure contract in CI.

The separate [handoffs/toolvault-c4-i0/controls/controls_demo.py](https://github.com/VladChok/maya-toolkit/blob/860e44559d803074c217bad08f8268ef8df7484f/handoffs/toolvault-c4-i0/controls/controls_demo.py) launches the actual CLI for the fifteen saved demonstrations. Its [handoffs/toolvault-c4-i0/controls/controls-summary.json](https://github.com/VladChok/maya-toolkit/blob/860e44559d803074c217bad08f8268ef8df7484f/handoffs/toolvault-c4-i0/controls/controls-summary.json) records:

| Control | Recorded exit / verdict |
| --- | --- |
| Positive synthetic complete set | 0 / ACCEPT |
| Fast-only; missing Windows workload; missing subcase; missing OS; PROPOSED thresholds; 29/30 samples | 1 / NOT_COMPLETE |
| Duplicate subcase; wrong SHA; wrong recipe; mandatory SKIP; zero privacy coverage; partial walk; diagnostic in fast; FAIL behind exit 0 | 1 / FAIL |

This script actually invokes the CLI, but **records** return codes/verdicts rather than asserting the expected ones, is not a committed required CI test, and deletes its input files after each control. The saved results and deterministic source support the implementation report's demonstration, not a claim that all failure contracts are protected by the current CI test inventory. Its “diagnostic substituted” demonstration adds a diagnostic while keeping the original mandatory record; the committed direct test separately covers removal and wrong-suite substitution. Each correction above should add non-mocked subprocess controls asserting exit, fresh JSON verdict and specific diagnostic. No extra test run was performed during this review.

**E. Small-fixture support assessment**

Source calls and existing CI show FX-UI A/B and FX-BOUND only: 300 versus 290 families, 61 packages in A, 100 evidence entries for fam-002, independent 30/31 package and claim boundaries, 20+1 evidence boundary, Unicode casefold ties and per-family package IDs. The self-check rebuild compares revision and file hash within one runtime. The oracle derives search/order/category/evidence/core-detail expectations from recipe records and does not call the adapter to calculate expected results. Comparing the adapter to that independently calculated oracle is appropriate.

The 13 self-checks cover five catalog query/filter combinations at limits 1/30/100, category output, selected detail/evidence projections, fixture boundary errors, good A/B detector inputs and injected mixed/missing/empty/wrong-revision cases, real stored-canary counts, planted plain/URL-encoded/JSON/byte hits, zero scan/public control/storage failures, two pin wrappers and cooperative resource helpers. They do not cover every complete response field, every C.4 public surface or every cleanup failure path.

H-SWITCH captures the selected immutable path under a lock and opens its own Registry outside it; switching while a pin is open preserves that pin's A view, and a subsequent pin gets B. H-REAL delegates to real `GenerationStore.pin()`, captures actual generation/revision and rejects `switch()`; its observed catalog is empty. `evidence_record` rejects conflicting class relabelling. These are useful boundaries within a trusted harness; they do not authenticate an arbitrary caller's Python object or compensate for the aggregate's per-scenario class union.

No FULL, LEAN or W-OBS-25K builder/run is present in the reviewed I0 execution path; large recipes exist as specification strings. FX-WORST, FX-URI, full HTTP canary fixtures, actual C.4 HTTP/Chromium/concurrency scenario emitters and workload runner are still future work. I0's live CI proves support self-checks, not the 826 scenario records or C.4 acceptance.

**F. Actual CI, with both attempts retained**

Live GitHub run/attempt/job metadata and checkout logs all identify `8a04d2102183dbdf20da8e811ef142478658b551`. Attempt 1 concluded failure; attempt 2 concluded success. The second attempt did not replace the first in this assessment.

| Attempt / job | Python full suite | Existing browser IDs | New I0 IDs | HTTP / JS / fixtures |
| --- | --- | --- | --- | --- |
| 1 [Linux 114555846152](https://github.com/VladChok/maya-toolkit/actions/runs/38168464063/job/114555846152) | 282 PASS / 32 SKIP | 77 PASS | 31 PASS | 24/24; 46/46; PASS |
| 1 [Windows 114555846281](https://github.com/VladChok/maya-toolkit/actions/runs/38168464063/job/114555846281) | **313 PASS / 1 ERROR (B10)** | 76 PASS / 1 ERROR | 31 PASS | 24/24; **JS step SKIPPED**; PASS |
| 2 [Linux 114557253091](https://github.com/VladChok/maya-toolkit/actions/runs/38168464063/job/114557253091) | **282 PASS / 32 SKIP** | 77 PASS | 31 PASS | **24/24; 46/46; PASS** |
| 2 [Windows 114557252979](https://github.com/VladChok/maya-toolkit/actions/runs/38168464063/job/114557252979) | **314 PASS / 0 SKIP** | 77 PASS | 31 PASS | **24/24; 46/46; PASS** |

All four suite JSONs contain precisely the 314 required test identities. The 31 source-enumerated new IDs each appear with `... ok` in all four live logs and PASS in all four suite records. Every Linux skip is one of the exact 32 Windows-only leaf IDs with approved reasons; Windows attempt 2 has none. The separate Windows-only step passed all 32 in both attempts. Browser tests actually executed; they were not skipped.

Environment evidence: Python 3.13.16, Node 22.23.3, Playwright 1.56.0, Chromium 141.0.7390.37 / build 1194. Runner image versions in the logs are Ubuntu `20261004.327.1` and Windows `20261004.326.1`; these are not a workload hardware profile. Windows `core.autocrlf=true` is recorded. Both fixture byte hashes match their Git blobs, LF is preserved, and preview is 200 on both OSes in both attempts. Suite records show `worktree_clean=false` after earlier gates have written untracked JSON; the initial fixtures record is clean. The workflow's ordered commands explain this without evidence of tracked-source modification.

The printed `TOOLVAULT GATE unit: FAIL` is emitted inside the passing negative policy test. Its method completes successfully; it is not a CI failure. The real first-attempt failure is the B10 ERROR and suite-windows exit 1.

The two Windows `ConnectionResetError` diagnostics in each attempt are separate from B10. Their stacks run through stdlib `http.server.handle_one_request → self.rfile.readline(65537) → socket.recv_into`; there is no application response-write frame. They do not prove an application write regression or identify B10's cause. D-09's future log boundary still needs its own scenario evidence.

**Artifact provenance verified independently**

GitHub's current artifact list exposes the attempt-2 artifacts. Downloaded their ZIP bytes independently, hashed them locally, and matched both API digests and the corresponding job uploads:

| OS | Artifact ID / size | SHA-256 |
| --- | --- | --- |
| Linux | 11713730814 / 9,436 B | `e912cae396e40bcf6dfbb2eb13e0791cab1d6ea624605f80cebfa39f2dfd3fb7` |
| Windows | 11713800350 / 10,791 B | `c39ac06d88c1c277db9f2248df5bd005e2cda89874170b1eee4d9a144ee2e76b` |

Their API `workflow_run.head_sha` is exact I0. All seven independently downloaded JSON files match the pinned handoff copies byte-for-byte by SHA-256:

| File | SHA-256 |
| --- | --- |
| `gate-linux-fixtures.json` | `f0d17f1efc46e9f55112656e4a91ea8e3dba34afc4bf0c16e3dff499472d0bdd` |
| `gate-linux-http.json` | `566478be2d0ad83180b503dbf71c05eb5f7518751f777599fa49d6f508b03d1c` |
| `gate-linux-suite.json` | `746c72bfc5bb505f2030e0e1fb911acc1add416f679f6942a865f89b833b6da2` |
| `gate-windows-fixtures.json` | `45e4cd1d77ceffc3faefcc17654da932194f045fc10fa4f60115f7666542483a` |
| `gate-windows-http.json` | `0e8a3550864e466728f36e98dfce2dca2472ec8dfdbea4151e682a20a24d2efd` |
| `gate-windows-only.json` | `e50572dbdccd72481b59a79d54d5d0f8f55ce8f59ae5871ad2d8919874f037f7` |
| `gate-windows-suite.json` | `f540e7c373e0f7cc87b01787cc5313770c230219dae0d6c187a8035deb48edad` |

Attempt-1 uploads in the live logs were IDs 11713625109 (Linux, 9,385 B) and 11713345342 (Windows, 11,746 B). Its archived suite records match the live counts, IDs and B10 failure; this review did **not** independently retrieve/hash those historical ZIPs. The immutable [handoffs/toolvault-c4-i0/ci/run-38168464063/attempt-1/gate-windows/gate-windows-suite.json](https://github.com/VladChok/maya-toolkit/blob/860e44559d803074c217bad08f8268ef8df7484f/handoffs/toolvault-c4-i0/ci/run-38168464063/attempt-1/gate-windows/gate-windows-suite.json) is supplementary evidence; the live failed job log is the independent failure source.

This artifact verification was performed by the reviewer through GitHub, not by `toolvault_c4_acceptance.py`. The aggregate currently checks record declarations, not actual artifact authenticity. A future same-SHA aggregate must preserve the distinction.

**G. B10 reliability recommendation — W3.2-A1-01 / OPEN / DEFERRED P3**

Both failure traces were read from live job logs:

- [W3.2 attempt 1 / Windows 114519808031](https://github.com/VladChok/maya-toolkit/actions/runs/38156277055/job/114519808031): line 291 `self.select("Tool 001")`, then line 164 locator click; 30,000 ms timeout after the locator resolved `family-001` and the element detached.
- [I0 attempt 1 / Windows 114555846281](https://github.com/VladChok/maya-toolkit/actions/runs/38168464063/job/114555846281): same test and source lines, same target/timeout/detachment, with an additional “element is not stable” step before detachment.

Both fail **before** line 292's expected 409 assertion. I0 attempt 2 passes the unchanged B10. This corroborates recurring signature, not a fixed defect.

The read-only history check confirms seven Windows full-suite executions across [W3 intermediate](https://github.com/VladChok/maya-toolkit/actions/runs/38148313697), [W3 final](https://github.com/VladChok/maya-toolkit/actions/runs/38149062300), [W3.1](https://github.com/VladChok/maya-toolkit/actions/runs/38152099343), [W3.2 attempts 1/2](https://github.com/VladChok/maya-toolkit/actions/runs/38156277055) and [I0 attempts 1/2](https://github.com/VladChok/maya-toolkit/actions/runs/38168464063). Two Windows attempts failed at B10, five succeeded; corresponding Linux jobs succeeded. This is **2/7 observed executions**, including manual reruns and several SHAs, not an estimate of an independent population failure probability.

Source supports a plausible readiness gap: [tests/test_toolvault_registry_browser.py:151–164](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tests/test_toolvault_registry_browser.py#L151-L164) waits only for catalog text to cease loading; [tests/test_toolvault_registry_browser.py:288–297](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/tests/test_toolvault_registry_browser.py#L288-L297) then switches immediately. [toolvault/ui/registry-app.js:1221–1225](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/toolvault/ui/registry-app.js#L1221-L1225) starts catalog and categories independently. [toolvault/ui/browser/adapters/registry/request-controller.js:164–178](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/toolvault/ui/browser/adapters/registry/request-controller.js#L164-L178) invalidates catalog on a different categories revision; [toolvault/ui/registry-app.js:621–666](https://github.com/VladChok/maya-toolkit/blob/8a04d2102183dbdf20da8e811ef142478658b551/toolvault/ui/registry-app.js#L621-L666) rebuilds/clears its DOM rows. A late categories request pinning B after catalog A has rendered could therefore remove the intended A row during the click.

Neither failed CI attempt captured the causal request/pin/response/render timeline. The logs do not establish that ordering, and detached DOM alone cannot distinguish it from another render race or runner/harness fault. **No product defect is established; a product race is not excluded.**

Reliability impact: the mandatory fast gate has twice gone red before exercising the intended stale-detail contract; a rerun consumes CI time and risks turning retries into an informal acceptance policy. The second attempt remains valid evidence for that attempt only. Do not skip, quarantine, change B10 or add retries under this review.

Recommendation to Friday: retain P3 tracking but bring the already-designed bounded E-01…E-05 diagnostics forward **before I1 browser/concurrency acceptance work is authorized**, not merely before I2 workload execution. This is a scheduling recommendation; no diagnostic was run or newly authorized here. Apply the existing 20-minute/OS batch cap, 10-second holds released in finally, three captured failure traces maximum, compact records and explicit incomplete targets. E-02 must prove categories was held before dispatch and pins B; E-04 must prove both A streams completed/applied, target attached and no startup request pending before switching. E-05 must verify exact recovery. Forced ordering alone does not retrospectively prove either historical failure's cause.

Closure requires a causal captured failure, an explicit readiness/product/harness disposition reviewed by Friday, preserved real-click → stale rejection → discard → reload assertions, and separately authorized corrective work followed by unretried Windows full-suite and Linux evidence. Any failure after E-04's proven readiness, or E-05 recovery failure, becomes a product-defect candidate and may warrant escalation. Successful repetition alone cannot close the issue.

**H. Minimal next correction and acceptance boundary**

Request a narrowly authorized **C.4-I0.1**, not C.4-I1 execution:

1. Freeze and validate the subcase schema: evidence class/profile bindings, C-02 counters, grouped assertions, privacy surface/field census, aliases and metric relationships (01, 03, 04, 07).
2. Define complete constituent fast/workload evidence, nested identity/provenance consistency, approved-at/runner/STOP records and the external artifact-authentication procedure (02, 10).
3. Reject every raw invalid outcome/OS/shape, ambiguous JSON and invalid numeric measurement; preserve a fresh structured non-ACCEPT CLI result (05, 06).
4. Complete detail/ABA pin oracles and failure-path cleanup (08, 09); retain the valid small-fixture and separate-harness design.
5. Add real-CLI negative controls for each counterexample, version the reviewed manifest/inventory as needed while preserving every prior required test, and obtain new same-HEAD CI evidence under explicit authorization. Keep workload generation and product edits outside that correction.
6. Schedule bounded E diagnostics with Friday before the I1 browser phase; keep B10 open independently of infrastructure corrections.

I0 **does prove** that the ten-file change preserves the prior required test set, adds 31 passing foundation tests, encodes the reviewed numeric targets/counts, provides useful small synthetic fixture/oracle/wrapper mechanisms, and has a genuine successful fast CI attempt on both OSes. Its first failed attempt is part of that evidence.

I0 **does not prove** complete execution of any C.4 matrix, safe aggregate acceptance for arbitrary admissible evidence, full privacy coverage, bounded actual workload runtime/memory, performance against T1–T12, real family publication, repaired B10, or enforced merge protection. I1 must supply the corrected small HTTP/Chromium/concurrency scenario implementations and complete evidence emitters. I2 must supply actual FULL/W-OBS generation, dataset identities, same-HEAD OS workloads, measured samples/resources, externally authenticated artifacts and a corrected aggregate result.

Eventual C.4 remains synthetic-only: family projection/HTTP/UI under H-SWITCH; candidate-only real-store publication/pinning under H-REAL; observed sentinel non-disclosure and performance on the named profiles/runners. It cannot establish live-library privacy, Maya behavior, adversarial isolation, power-loss durability, universal connection limits, production readiness or family-bearing production integration.

**Appendix — independently enumerated 31 I0 required IDs**

```text
test_toolvault_c4_acceptance_policy.ContractIntegrityTests.test_mandatory_and_diagnostic_scenarios_are_distinct
test_toolvault_c4_acceptance_policy.ContractIntegrityTests.test_manifest_counts_and_identity
test_toolvault_c4_acceptance_policy.ContractIntegrityTests.test_threshold_contract_matches_design_and_approval
test_toolvault_c4_acceptance_policy.ValidatorCliTests.test_cli_exit_codes
test_toolvault_c4_acceptance_policy.ValidatorControls.test_diagnostic_substituted_for_mandatory
test_toolvault_c4_acceptance_policy.ValidatorControls.test_failed_assertions_hidden_behind_exit_zero
test_toolvault_c4_acceptance_policy.ValidatorControls.test_fast_records_alone_never_accept
test_toolvault_c4_acceptance_policy.ValidatorControls.test_incomplete_sample_count_and_threshold_exceeded
test_toolvault_c4_acceptance_policy.ValidatorControls.test_missing_and_duplicate_subcase
test_toolvault_c4_acceptance_policy.ValidatorControls.test_missing_os
test_toolvault_c4_acceptance_policy.ValidatorControls.test_missing_workload_record
test_toolvault_c4_acceptance_policy.ValidatorControls.test_partial_catalog_walk
test_toolvault_c4_acceptance_policy.ValidatorControls.test_positive_synthetic_control_accepts
test_toolvault_c4_acceptance_policy.ValidatorControls.test_unapproved_threshold_contract
test_toolvault_c4_acceptance_policy.ValidatorControls.test_unauthorized_skip
test_toolvault_c4_acceptance_policy.ValidatorControls.test_wrong_evidence_class_and_blocked
test_toolvault_c4_acceptance_policy.ValidatorControls.test_wrong_sha_and_wrong_recipe_hash
test_toolvault_c4_acceptance_policy.ValidatorControls.test_zero_privacy_coverage
test_toolvault_c4_support_selfcheck.CanaryScannerTests.test_registry_projection_has_no_hidden_canary_and_full_coverage
test_toolvault_c4_support_selfcheck.CanaryScannerTests.test_scanner_detects_planted_hits_in_encoded_forms
test_toolvault_c4_support_selfcheck.CanaryScannerTests.test_scanner_rejects_zero_coverage_missing_control_and_unverified_storage
test_toolvault_c4_support_selfcheck.DetectorTests.test_negative_controls_reject
test_toolvault_c4_support_selfcheck.DetectorTests.test_positive_both_generations
test_toolvault_c4_support_selfcheck.HarnessClassTests.test_real_store_ledger_is_candidate_only_and_cannot_switch
test_toolvault_c4_support_selfcheck.HarnessClassTests.test_switch_harness_ledger_and_inflight_isolation
test_toolvault_c4_support_selfcheck.RecipeAndOracleTests.test_bound_fixture_limits
test_toolvault_c4_support_selfcheck.RecipeAndOracleTests.test_oracle_matches_catalog_pages_sorts_and_filters
test_toolvault_c4_support_selfcheck.RecipeAndOracleTests.test_oracle_matches_categories_detail_and_evidence
test_toolvault_c4_support_selfcheck.RecipeAndOracleTests.test_recipes_are_deterministic_and_counted
test_toolvault_c4_support_selfcheck.ResourceBoundTests.test_bounded_join_reports_stuck_workers
test_toolvault_c4_support_selfcheck.ResourceBoundTests.test_budget_bounds_and_cleanup
```

**STOP FOR FRIDAY REVIEW. No implementation, rerun, workload, merge or PR action is authorized by this report.**
