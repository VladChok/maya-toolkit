# C4-I0-2-1-A1 — Independent Acceptance Review

**Final technical review verdict: FAIL.**  
**STOP FOR FRIDAY REVIEW.**

## 1. Exact reviewed SHA and scope

| Item | Reviewed identity |
|---|---|
| Repository | `VladChok/maya-toolkit` |
| Baseline | `3c0b5825cb2180f529cd1c920a397e71fd83192c` |
| Implementation | [`8fc6f6f88b10061a27465f9d580d96888ffc6d85`](https://github.com/VladChok/maya-toolkit/commit/8fc6f6f88b10061a27465f9d580d96888ffc6d85) |
| Implementation branch | `codex/toolvault-c4-i0-2-1-validator-closure` |
| Previous independent FAIL | [`554f20210f93331e4df1b7c76dd4eb98ad96826d`](https://github.com/VladChok/maya-toolkit/blob/554f20210f93331e4df1b7c76dd4eb98ad96826d/handoffs/toolvault-c4-i0-2-a1/C4-I0-2-INDEPENDENT-ACCEPTANCE.md) |
| Implementation reports | [`a42a8609d134af56731695c7a3fb3c43f8da7907`](https://github.com/VladChok/maya-toolkit/tree/a42a8609d134af56731695c7a3fb3c43f8da7907/handoffs/toolvault-c4-i0-2-1) |
| CI | [38181837848, attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38181837848/attempts/1) |
| Review date | 2026-10-12 |
| Review branch | `review/toolvault-c4-i0-2-1-a1-independent` |

**Independence limitation:** this Codex conversation also authored I0.2.1. This is a fresh verification pass with separately written challenge packaging and actual subprocesses, not a review by a separate human or independent agent. Findings below are reproducible technical evidence; the report does not claim organizational or author independence. Friday retains the acceptance decision.

The review performed source/diff reads, read-only GitHub API/log/artifact retrieval, fresh byte/hash calculations and bounded synthetic CLI challenges. No implementation, tests, contracts, workflow, product or UI file was changed. No CI run, workload, browser/B10 diagnostic, live collector, merge or PR action was performed. The clean pinned implementation checkout remained unchanged. This branch adds review documentation only.

### Dispositions

| Item | Disposition |
|---|---|
| C4-I0.2-A1-01 original seven counterexamples | **Reproduced as FAIL / 1; those exact cases are closed.** The broader malformed-nested-evidence claim remains incomplete: new P2 findings below. |
| C4-I0.2-A1-02 NUL/raw ZIP member identity | **CLOSED at the reviewed contract scope.** Original NUL suffix and bounded archive variants rejected. |
| Contract/inventory preservation | **Verified:** 832 slots, 15 limit pairs, 341 identities, historical files and skip policy preserved. |
| Actual CI | **Verified successful attempt 1 on exact HEAD.** Does not override the new counterexamples. |
| External trust guard | **Preserved.** Claimed-real evidence gives NOT_COMPLETE / 1; external ACCEPT remains unavailable. |
| Overall I0.2.1 closure | **FAIL:** malformed nested evidence can still produce CONTROL_PASS / 3. |
| B10 / W3.2-A1-01 | **OPEN / DEFERRED P3, unchanged.** No diagnostic or closure claimed. |

## 2. Independent counterexample matrix

Local review runtime: Python **3.12.14**, Windows. Hosted CI runtime: Python **3.13.16**. Local controls simulate both OS evidence profiles; they are not Linux execution or product measurements.

The committed `synthetic_records(sha=HEAD)` helper was used only to construct a complete positive payload set. Review-owned code applied mutations, serialized fresh immutable JSON bytes, created actual ZIPs, recomputed ZIP/member SHA-256 and sizes, wrote envelopes and invoked the pinned CLI in separate Python subprocesses. It did not use the validator's pure `evaluate()` result as the oracle. Each initial invocation started with a stale `{"verdict":"ACCEPT","exit_code":0,"stale":true}` output file; all 112 initial outputs replaced it.

There were **145 actual CLI invocations**: 112 initial controls/probes, 27 targeted follow-ups, five executions of the appendix recipe and one isolated local-header check, including confirmation repeats. Outcomes: **115 FAIL / 1, 26 CONTROL_PASS / 3, 4 NOT_COMPLETE / 1**. Three CONTROL_PASS invocations were valid positive controls (including the appendix baseline replay). The other 23 were exploratory/confirmation probes, described below; they must not be counted as passing negative tests.

| Input family | Executed invocations | Observed result |
|---|---:|---|
| Original EOL array, numeric SHA, contradictory EOL, environment array and negative duration, each Linux + Windows | 10 | FAIL / 1, field-specific diagnostics |
| Original Windows-only float test count | 1 | FAIL / 1 |
| Original boolean run/job attempt | 1 | FAIL / 1 |
| Original NUL-suffixed ZIP member | 1 | FAIL / 1, raw path diagnostic |
| Additional SHA substitutions: null, bool, float, array, short string, newline suffix | 6 | FAIL / 1 |
| EOL conflicting/duplicate/substring/CRLF/wrong-attribute/suffix/NUL token variants | 7 | FAIL / 1 |
| Every fast-gate environment scalar substituted with an invalid type | 8 | FAIL / 1 |
| Every required workload environment scalar: array for string, bool for positive integer | 14 | FAIL / 1 |
| Duration bool/string/null/array/NaN/Infinity/negative fraction | 7 | FAIL / 1 |
| Suite/HTTP/JS/inventory count substitutions: bool, float, negative integer, string | 16 | FAIL / 1 |
| Run and job attempt substitutions: float, string, array, false, attempt 2 | 10 | FAIL / 1 |
| Additional ZIP variants (listed below) | 18 | FAIL / 1 |
| Valid complete synthetic baseline | 1 | CONTROL_PASS / 3 |
| Downloaded legitimate producer constituents in a synthetic aggregate | 1 | CONTROL_PASS / 3 |
| Claimed-real envelope, otherwise valid | 1 | NOT_COMPLETE / 1 |
| Initial additional nested-evidence probes | 10 | 8 CONTROL_PASS / 3; 2 NOT_COMPLETE / 1 |
| Windows-only non-leaf/unknown/empty kinds, all 32 rows | 4 | CONTROL_PASS / 3 — P2 finding 01 |
| Walk integer/boolean type substitutions, six fields separately | 6 | CONTROL_PASS / 3 — P2 finding 02 |
| Schedule worker-exception/open-pin float counters, separately | 2 | CONTROL_PASS / 3 — P2 finding 02 |
| Missing envelope with supplied archives | 1 | FAIL / 1, archives cannot be bound |
| Raw fixture/subtest/unknown SKIPs on both profiles | 6 | FAIL / 1 |
| Raw FAIL, ERROR, XFAIL, XPASS on both profiles | 8 | FAIL / 1 |
| Exact appendix recipe replay | 5 | Valid baseline CONTROL_PASS / 3; three false CONTROL_PASS / 3; malformed environment NOT_COMPLETE / 1 |
| NUL in local header only, approved central-directory name retained | 1 | FAIL / 1; directory/header filename mismatch |

The 18 additional ZIP cases were control suffixes SOH, TAB, CR, LF and DEL; non-ASCII suffix; uppercase/case variant; leading `./`, `../`, `/`, drive prefix and backslash; directory entry; trailing dot/space; a NUL change only in the local header; duplicate member; extra member. These supplement the original NUL mutation in both headers. The additional isolated header check retained the exact approved central-directory name and replaced only the first local-header name byte with NUL. It failed with `File name in directory 'c4-evidence-fast-linux.json' and header b'\\x004-evidence-fast-linux.json' differ.` This distinguishes header-consistency rejection from a central-name mismatch. No archive was extracted to the filesystem.

## 3. CLI results and diagnostics

All original counterexamples were repackaged against `8fc6f6f88b10061a27465f9d580d96888ffc6d85`. The output below is taken from the new CLI executions, not copied from implementation test assertions.

| Review case | Verdict / process exit | First diagnostic |
|---|---|---|
| `original_eol_array_linux` | FAIL / 1 | FAIL: record #0 (fast/linux): constituent fixtures toolvault/fixtures/catalog-v0.1.json EOL/text attributes wrong: eol must be 'w/lf' or 'i/lf w/lf attr/-text' tokens; text_attr must be 'unset' |
| `original_numeric_sha_linux` | FAIL / 1 | FAIL: record #0 (fast/linux): constituent fixtures toolvault/fixtures/catalog-v0.1.json digests are not SHA-256 hex: worktree_sha256/blob_sha256 must be 64-character lowercase hex strings |
| `original_contradictory_eol_linux` | FAIL / 1 | FAIL: record #0 (fast/linux): constituent fixtures toolvault/fixtures/catalog-v0.1.json EOL/text attributes wrong: eol must be 'w/lf' or 'i/lf w/lf attr/-text' tokens; text_attr must be 'unset' |
| `original_environment_array_linux` | FAIL / 1 | FAIL: record #0 (fast/linux): constituent suite environment.machine must be a non-empty string |
| `original_negative_duration_linux` | FAIL / 1 | FAIL: record #0 (fast/linux): constituent suite results[0].seconds must be finite, numeric, nonnegative and not boolean |
| `original_eol_array_windows` | FAIL / 1 | FAIL: record #1 (fast/windows): constituent fixtures toolvault/fixtures/catalog-v0.1.json EOL/text attributes wrong: eol must be 'w/lf' or 'i/lf w/lf attr/-text' tokens; text_attr must be 'unset' |
| `original_numeric_sha_windows` | FAIL / 1 | FAIL: record #1 (fast/windows): constituent fixtures toolvault/fixtures/catalog-v0.1.json digests are not SHA-256 hex: worktree_sha256/blob_sha256 must be 64-character lowercase hex strings |
| `original_contradictory_eol_windows` | FAIL / 1 | FAIL: record #1 (fast/windows): constituent fixtures toolvault/fixtures/catalog-v0.1.json EOL/text attributes wrong: eol must be 'w/lf' or 'i/lf w/lf attr/-text' tokens; text_attr must be 'unset' |
| `original_environment_array_windows` | FAIL / 1 | FAIL: record #1 (fast/windows): constituent suite environment.machine must be a non-empty string |
| `original_negative_duration_windows` | FAIL / 1 | FAIL: record #1 (fast/windows): constituent suite results[0].seconds must be finite, numeric, nonnegative and not boolean |
| `original_float_windows_count` | FAIL / 1 | FAIL: record #1 (fast/windows): constituent windows_only tests_run must be a nonnegative integer (not bool or float) |
| `original_boolean_attempt` | FAIL / 1 | FAIL: envelope: run 1001 run_attempt must be an integer equal to 1 |
| `original_nul_suffix` | FAIL / 1 | FAIL: envelope: archive artifact-0.zip raw member path contains forbidden controls/non-ASCII: ['c4-evidence-fast-linux.json\x00AIL'] |

The NUL challenge constructed `c4-evidence-fast-linux.jsonQAIL`, then replaced both header names with equal-length bytes `c4-evidence-fast-linux.json\0AIL`. The declared envelope path remained the approved ASCII path. ZIP hash and size were recomputed after mutation. The failure is therefore raw-member identity validation, not an incidental outer digest mismatch.

Source corroboration: strict non-coercing SHA and numeric helpers [tools/ci/toolvault_c4_acceptance.py:124](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L124-L140); permitted EOL token tuples [tools/ci/toolvault_c4_acceptance.py:768](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L768-L773); nested gate scalar checks [tools/ci/toolvault_c4_acceptance.py:834](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L834-L855); counters/durations [tools/ci/toolvault_c4_acceptance.py:858](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L858-L911); run/job attempts [tools/ci/toolvault_c4_acceptance.py:639](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L639-L659); original-name/control/identity/header checks [tools/ci/toolvault_c4_acceptance.py:710](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L710-L750). Equality to an approved ASCII member path is required after examining `ZipInfo.orig_filename`; `archive.read()` retains ZIP header-consistency and CRC checks.

Valid baseline: **CONTROL_PASS / 3, problems []**. It retains boolean `worktree_clean=false` and Linux `core.autocrlf="(unset)"`. The compatibility control substituted all applicable suite/fixture/HTTP/Windows-only objects from the newly downloaded CI ZIPs without changing their constituent fields; its fast envelope run binding was 38181837848. JS and workload evidence remained synthetic, and the envelope was explicitly synthetic. This confirms producer-shape compatibility; it is not a real aggregate acceptance.

Claimed-real control: **NOT_COMPLETE / 1**, with the diagnostic that external collector authentication is not implemented or authorized and caller-supplied `synthetic:false` is not proof. The final fail-closed guard remains [tools/ci/toolvault_c4_acceptance.py:564](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L564-L579). No external ACCEPT was observed or inferred.

## 4. Contract-preservation verification

The [exact baseline-to-implementation diff](https://github.com/VladChok/maya-toolkit/compare/3c0b5825cb2180f529cd1c920a397e71fd83192c...8fc6f6f88b10061a27465f9d580d96888ffc6d85) contains one implementation commit and only two files:

| File | Added / removed lines |
|---|---:|
| `tests/test_toolvault_c4_acceptance_policy.py` | +131 / -1 |
| `tools/ci/toolvault_c4_acceptance.py` | +126 / -29 |

No product, B10, workflow or `toolvault_ci_gate.py` changes are present. Existing policy test methods were expanded: **36 policy identities before and after**, with no change to the required-ID list.

Direct enumeration of the manifest yields **832 unique OS-specific mandatory slots**, **416 per OS** (380 fast + 36 workload); these are result slots, not Python test counts. Inventory v5 has **341 unique required IDs** and preserves every ID in v1–v4. Its 32 Windows-only IDs remain **19 handle walker + 13 GenerationStore**, and its six Chromium modules account for **77 IDs**. Full hosted suite raw identities exactly match the inventory, and the Linux SKIP set equals the declared 32 IDs.

| Identity | Recomputed value |
|---|---|
| Manifest v3 canonical SHA-256 | `ac8091aba30d2594967a33903a2a9b56e742020d4331a57223a0c6cce18ca373` |
| Threshold v2 canonical SHA-256 | `c9a78e451150d608c3a30cc93566012a1352554cad5aeb41e32a784aa4205362` |
| Inventory v5 required-ID SHA-256 | `8c645145a02d1b8fa914b396d87aba384aa1bd486e7a92455be5decdf00af336` |

All historical and current contract files have equal baseline/HEAD Git blobs:

| File | Preserved Git blob |
|---|---|
| `tools/ci/toolvault_c4_manifest.v1.json` | `7c75b6faf21fd3017cf9b8226f7e212bc4d6d967` |
| `tools/ci/toolvault_c4_manifest.v2.json` | `e2f36273aab3e9f2ea636187c2c60e2173bf100c` |
| `tools/ci/toolvault_c4_manifest.v3.json` | `ecd2317de70617cddc3d682efaa38d2e5969fc9b` |
| `tools/ci/toolvault_c4_thresholds.v1.json` | `ef8f59c8492813a9a0c7d4a34b2768feb54c2d9c` |
| `tools/ci/toolvault_c4_thresholds.v2.json` | `a8042546bd18cf011d02935afa843985582eeccb` |
| `tools/ci/toolvault_required_tests.v1.json` | `4d237391e297d88475a3e09d021052d1df94a608` |
| `tools/ci/toolvault_required_tests.v2.json` | `7844e8b78aee43735b24e8cd9692922fce35f0f1` |
| `tools/ci/toolvault_required_tests.v3.json` | `1733860685e43aafb369c2130ce357e32f2115e0` |
| `tools/ci/toolvault_required_tests.v4.json` | `d43764b8de4618d8e288c69002329ef42cec12ab` |
| `tools/ci/toolvault_required_tests.v5.json` | `6b532bf3cc63a1b7afade6c18ae4b40e5c0a3d62` |

The complete 15 numerical limit pairs are unchanged:

| Metric | Linux | Windows |
|---|---:|---:|
| T1 | 120 | 180 |
| T2 | 100663296 | 100663296 |
| T3-F | 1500 | 2500 |
| T3-R | 3000 | 4500 |
| T4 | 2000 | 3000 |
| T5 | 2500 | 3500 |
| T6 | 2000 | 3000 |
| T7 | 600 | 900 |
| T8 | 536870912 | 536870912 |
| T9 | 262144 | 262144 |
| T10 | 180 | 240 |
| T10-RB | 180 | 240 |
| T11 | 67108864 | 67108864 |
| T12a | 5000 | 7000 |
| T12b | 3000 | 5000 |

Units and associated STOP/measurement rules remain those of the unchanged threshold v2 file. No performance result, threshold relaxation or workload readiness is inferred.

The Linux/Windows skip rules in the unchanged gate were additionally challenged through the aggregate CLI. All six fixture/subtest/unknown raw SKIP cases fail; all eight FAIL/ERROR/XFAIL/XPASS cases fail. This preserves raw skip rejection while the separate Windows-only PASS-kind gap in finding 01 remains.

## 5. CI evidence assessment

Fresh GitHub API reads confirm run **38181837848**, event `workflow_dispatch`, `run_attempt=1`, workflow `.github/workflows/toolvault-ci.yml`, exact HEAD `8fc6f6f88b10061a27465f9d580d96888ffc6d85`. The all-attempt jobs response contains only the two successful attempt-1 jobs. A branch-filtered run listing contains this one run. No rerun or new workflow was requested during review.

| Evidence | Linux | Windows |
|---|---|---|
| Job | [114595866418](https://github.com/VladChok/maya-toolkit/actions/runs/38181837848/job/114595866418) | [114595866223](https://github.com/VladChok/maya-toolkit/actions/runs/38181837848/job/114595866223) |
| Runner label | ubuntu-24.04 | windows-2022 |
| Job/steps | Success; all steps successful | Success; all steps successful |
| Python suite | **309 PASS / 32 SKIP**, 341 total | **341 PASS / 0 SKIP** |
| Exact inventory coverage | 341/341 | 341/341 |
| Acceptance-policy identities | 36 PASS | 36 PASS |
| Chromium identities | 77 PASS, none skipped | 77 PASS, none skipped |
| HTTP | 24 PASS / 0 FAIL | 24 PASS / 0 FAIL |
| JavaScript, job log | 46 PASS / 0 FAIL, skip/todo/cancel 0 | 46 PASS / 0 FAIL, skip/todo/cancel 0 |
| Fixtures | PASS; preview 200 | PASS; preview 200; autocrlf=true |
| Windows-only gate | Not applicable | 32 PASS; exact 19 + 13 partition |
| Python suite reported time | 244.608 s | 581.938 s |

The logs' deliberate `TOOLVAULT GATE unit: FAIL` occurs inside a successful negative policy control. It is not a failed job. The two non-failing Windows ConnectionResetError tracebacks at **22:57:10** and **22:58:58 UTC** terminate in stdlib `http.server.handle_one_request -> self.rfile.readline -> socket.readinto/recv_into`. They are request read-loop diagnostics; the inspected stacks do not show an application response-write failure.

### Downloaded ZIP and member bytes

Both artifact ZIPs were **downloaded again during this review** using read-only GitHub artifact endpoints. SHA-256 was recomputed over each actual ZIP file and compared with fresh API metadata. Every contained member was read without extraction and independently hashed. Thus the table is byte verification, not merely a transcription of API digests.

| Artifact | Bytes | Recomputed ZIP SHA-256 | API digest |
|---|---:|---|---|
| linux / 11717783479 | 10047 | `efcc61d9ba3cdf32a285ec7e1663883a704c350797f05ddfc1532d16af3fe539` | Match |
| windows / 11718487986 | 11457 | `2504bf10e0479e7fc5c618961dabd7e15758fd513cbc83519865387963453344` | Match |

| Contained member | Bytes | Recomputed SHA-256 |
|---|---:|---|
| `gate-linux-fixtures.json` | 1230 | `5c1b8c6cc11b5d69bcee8e83e686cf6e0224663f010ca21c02b5f4578fd98432` |
| `gate-linux-http.json` | 3158 | `a8e042ae3cdde1eb351c827377a06cbf931d0bc498328ca31f3df9a9ac0682b7` |
| `gate-linux-suite.json` | 69593 | `c6a8b3c312a04bf377f25318518c10969557fdeee9431ec2255ea6081c824880` |
| `gate-windows-fixtures.json` | 1248 | `c7a4bc50dc48099e8237e988e06a607dd79640f3a40907942eb80ce14f5d43fc` |
| `gate-windows-http.json` | 3303 | `e4a6d824df2fe33265ed4a71dd4de92ed4069e217f3ed48af7430e099906bc4b` |
| `gate-windows-only.json` | 7423 | `4fc087fcb3076ff8d3c87ba1775db42bcfec4ba7262ae51df764de46b5c883b3` |
| `gate-windows-suite.json` | 71010 | `e3f2db5d6da5c957ac2c194edc54bc5d38c23e47b339e9feca77962fcba73b4d` |

All seven records bind their environment HEAD to the reviewed implementation and `github_run` to 38181837848. Linux raw SKIPs are exactly the approved Windows-only IDs; no replacement or missing required ID was found. Fixture worktree/blob digests match on both OSes, with `i/lf w/lf attr/-text` and `text_attr="unset"`; their hashes are catalog `672c381519d4b57b0aa78cf15272be00d2790257bd01b8dea4d895f8703463c8` and source `3988bcd0aa5fca5b6718c0110ea9faa6d9512b66cc80faf02bd0f61143548cff`.

These are W3 fast-gate artifacts. They do not contain a completed C.4 workload or an authenticated collector envelope. Read-only retrieval for this review does not implement the future live collector. The runtime external-trust boundary remains unchanged.

## 6. Remaining findings, reproductions and closure criteria

### C4-I0.2.1-A1-01 — P2 — Windows-only PASS rows need not be tests

**Observed:** changing the first Windows-only row's `kind` to `"fixture"` or `"unknown"` yields **CONTROL_PASS / 3 / problems []**. Stronger follow-ups independently changed **all 32 rows** to each of `"fixture"`, `"subtest"`, `"unknown"` and `""`; all four returned **CONTROL_PASS / 3 / problems []**. IDs, outcomes, counters and partition were otherwise unchanged.

**Source:** [tools/ci/toolvault_c4_acceptance.py:871](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L871-L889) validates that `kind` is a string. [tools/ci/toolvault_c4_acceptance.py:986](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L986-L998) counts every PASS ID without requiring a leaf-test kind and compares `tests_run` with `len(rows)`. Consequently a record can declare 32 tests even when it contains **zero leaf-test rows**. The unchanged reusable gate defines fixtures, subtests and unknown rows separately and excludes them from required test identity coverage: [tools/ci/toolvault_ci_gate.py:123](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_ci_gate.py#L123-L145).

**Impact:** a malformed mandatory Windows-only constituent is accepted as 32/32 proof. The complete full-suite Windows record remains valid in this challenge, so this does not demonstrate that Windows-only tests can be omitted from both sources. It does demonstrate that the separately required constituent can be internally contradictory. This is a contract-validation defect, not a product/NTFS failure or external ACCEPT bypass.

**Closure:** require each of the exact 32 required IDs to be backed by a unique `kind="test"`, `outcome="PASS"` row; recompute tests_run from leaf-test records and reject unsupported/non-leaf substitutions with a Windows-only field/row diagnostic. Add actual ZIP + CLI controls for one-row and all-row substitutions, and retain legitimate downloaded producer compatibility. Every malformed case must be FAIL / 1. The correction must preserve the 19/13 identity partition and skip policy.

### C4-I0.2.1-A1-02 — P2 — Nested walk and cleanup scalars still use coercive numeric equality

**Observed against Linux workload record, all other fields valid:**

| Mandatory result / field changed alone | Supplied value | Actual result |
|---|---|---|
| B-05 / B05-WALK / walk.pages | `250.0` | CONTROL_PASS / 3 |
| B-05 / B05-WALK / walk.ids | `25000.0` | CONTROL_PASS / 3 |
| B-05 / B05-WALK / walk.unique_ids | `25000.0` | CONTROL_PASS / 3 |
| B-05 / B05-WALK / walk.ordered | `1` | CONTROL_PASS / 3 |
| B-05 / B05-WALK / walk.terminal | `1` | CONTROL_PASS / 3 |
| B-05 / B05-WALK / walk.revision_stable | `1` | CONTROL_PASS / 3 |
| B-06 / B06-SCHEDULE / schedule.worker_exceptions | `0.0` | CONTROL_PASS / 3 |
| B-06 / B06-SCHEDULE / schedule.open_pins_end | `0.0` | CONTROL_PASS / 3 |

Every result has **problems []**. Initial probes and follow-ups independently confirm overlapping cases.

**Source:** [tools/ci/toolvault_c4_acceptance.py:1221](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L1221-L1225) compares dictionaries, which treats `25000.0 == 25000` and `1 == True`; it only rejects booleans in the count fields. [tools/ci/toolvault_c4_acceptance.py:1091](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L1091-L1097) and [tools/ci/toolvault_c4_acceptance.py:1110](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L1110-L1113) reject boolean cleanup counters but admit floating zero. These are nearby instances of the same Python equality/type problem as the original float test-count finding. The new strict counter helper is not used on these nested fields.

**Impact:** malformed typed walk/cleanup evidence can be labelled a successful control. This does not show that an actual unordered walk or actual leaked pin passes: the challenge is about the accepted evidence domain. It undermines the requested field-level contract; no external ACCEPT or product race is demonstrated.

**Closure:** use actual nonnegative integers for walk counts and exception/pin counts, and actual booleans for ordered/terminal/revision_stable, then separately check the required values. Add real CLI controls for each field and each applicable evidence profile, with FAIL / 1 and field-specific diagnostics. Retain valid zero counters, true booleans, integer counts and the baseline CONTROL_PASS / 3. Do not change thresholds or historical contracts to legalize malformed values.

Two adjacent exploratory probes also returned CONTROL_PASS / 3: payload `version=3.0` and `process.exit_code=0.0`. Their schemas do not state the strict Python scalar rule as explicitly as the requested integer counters. They are recorded for completeness and should be reconciled in the same field-domain audit; they are **not the sole basis** of this FAIL verdict.

### C4-I0.2.1-A1-03 — P3 — Present malformed workload environment is reported as absent

Replacing the workload environment object with either `[]` or `null` returns **NOT_COMPLETE / 1**, with the sole problem:

```text
INCOMPLETE: record #2 (workload/linux): workload runner environment missing
```

Source: [tools/ci/toolvault_c4_acceptance.py:1010](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tools/ci/toolvault_c4_acceptance.py#L1010-L1015) conflates a missing field with a present value of the wrong type. This fails closed and cannot yield CONTROL_PASS; severity is P3 for diagnostic/verdict classification. It nevertheless does not satisfy the requested “all malformed inputs FAIL / 1” oracle.

**Closure:** distinguish an absent environment key from a present non-object. Keep absence NOT_COMPLETE as intended, but reject present null/array/scalar with FAIL / 1 and an environment-type diagnostic. Preserve the legitimate required scalar values and valid producer records.

The new findings identify pre-existing gaps exposed by this review; the two-file diff did not introduce these acceptance paths. Their relevance is the requested typed-evidence closure and the explicit FAIL / 1 malformed-input contract. The original counterexamples are not being reported as still passing.

### Carry-forward limitations

The external guard means none of the above is a demonstrated external ACCEPT bypass. Arbitrary valid-looking synthetic statements still require the future authenticated collector/trusted-review boundary before external use. Fixture hashes remain relationally checked rather than pinned to the committed approved fixture bytes; the prior recommendation for a later contract revision is unchanged.

B10 remains OPEN / DEFERRED P3. Its ordinary test passed in this CI run on both OSes, including Windows without rerun. This does not close historical flaky failures. No B10 diagnostic was executed or proposed as part of this patch review. Live intake, C.4 workload results, Maya runtime, power-loss durability, adversarial isolation and production acceptance remain unproven.

## 7. Final independent technical verdict

**FAIL.** The exact original seven malformed-scalar counterexamples and the NUL-member counterexample are now rejected. Raw ZIP identity closure is corroborated. However, the additional bounded nested-evidence controls above reproduce false CONTROL_PASS, so the broader contract closure cannot be accepted.

Recommend a bounded correction of findings **C4-I0.2.1-A1-01 and -02**, plus the small classification correction **-03**, followed by a fresh review. Preserve all current tests, versioned contracts, thresholds, skip policies and the external trust guard. No implementation or CI correction was made in this review.

An eventual review **ACCEPT** would concern I0.2.1's contract scope only. It would not enable or substitute for the runtime validator's external ACCEPT.

**STOP FOR FRIDAY REVIEW.**

## Appendix — Minimal reproducible CLI probes

The five-case recipe below was also executed during this review, with the shown outcomes. Run from a clean checkout of the pinned implementation, with Python available. This recipe uses the committed helper solely for the valid payload/envelope construction. All mutations are applied before fresh ZIP packaging; the verdict comes from the real CLI. The review's executions used a separately written packager and the exact same field mutations, not mocked validator results.

```python
import copy, importlib.util, json, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path.cwd()
HEAD = "8fc6f6f88b10061a27465f9d580d96888ffc6d85"
assert subprocess.check_output(
    ["git", "rev-parse", "HEAD"], text=True).strip() == HEAD
spec = importlib.util.spec_from_file_location(
    "control_builder", ROOT / "tests/test_toolvault_c4_acceptance_policy.py")
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
base = p.synthetic_records(sha=HEAD)

def rec(records, suite, os_name):
    return next(x for x in records
                if x["suite"] == suite and x["os"] == os_name)

def run(name, mutate):
    records = copy.deepcopy(base)
    mutate(records)
    envelope, archives = p.package(records, sha=HEAD)
    with tempfile.TemporaryDirectory(prefix="c4-review-") as td:
        td = Path(td)
        ep, out = td / "envelope.json", td / "verdict.json"
        ep.write_text(json.dumps(envelope), encoding="utf-8")
        args = [sys.executable, "-B",
                str(ROOT / "tools/ci/toolvault_c4_acceptance.py"),
                "--expected-sha", HEAD, "--envelope", str(ep),
                "--out", str(out)]
        for filename, blob in archives:
            file = td / filename
            file.write_bytes(blob)
            args += ["--archive", str(file)]
        result = subprocess.run(args, capture_output=True, text=True,
                                timeout=30)
        verdict = json.loads(out.read_text(encoding="utf-8"))
        print(name, result.returncode, verdict["verdict"],
              verdict["problems"])

def all_non_tests(records):
    wo = rec(records, "fast", "windows")["constituents"]["windows_only"]
    for row in wo["results"]:
        row["kind"] = "unknown"

def walk_integer_boolean(records):
    row = next(x for x in rec(records, "workload", "linux")["results"]
               if x["scenario"] == "B-05" and x["subcase"] == "B05-WALK")
    row["walk"]["ordered"] = 1

def cleanup_float(records):
    row = next(x for x in rec(records, "workload", "linux")["results"]
               if x["scenario"] == "B-06" and x["subcase"] == "B06-SCHEDULE")
    row["schedule"]["open_pins_end"] = 0.0

run("valid", lambda records: None)                  # CONTROL_PASS / 3
run("32 non-tests", all_non_tests)                  # CONTROL_PASS / 3: defect
run("ordered integer 1", walk_integer_boolean)      # CONTROL_PASS / 3: defect
run("open pins float 0", cleanup_float)             # CONTROL_PASS / 3: defect
run("environment array",
    lambda r: rec(r, "workload", "linux").update(environment=[]))
# Last case: NOT_COMPLETE / 1, malformed-present classification defect.
```
