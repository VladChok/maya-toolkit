# C4-I0-2-2-A1 — Independent Acceptance Review

**Final verdict: FAIL.**  
**Original findings C4-I0.2.1-A1-01, -02 and -03: CLOSED at their specific reproduced scope.**  
**STOP FOR FRIDAY REVIEW.**

## 1. Reviewed source identity

| Item | Pinned identity |
|---|---|
| Repository | `VladChok/maya-toolkit` |
| Implementation branch | `codex/toolvault-c4-i0-2-2-field-domains` |
| Reviewed implementation | [`ba7646bd23c26cb49ee1161d6c2d35de12657f82`](https://github.com/VladChok/maya-toolkit/commit/ba7646bd23c26cb49ee1161d6c2d35de12657f82) |
| Sole implementation parent / baseline | `8fc6f6f88b10061a27465f9d580d96888ffc6d85` |
| Prior review | [`a07f8fcce7d76d9640d4cb20eb1feffc7183aa88`](https://github.com/VladChok/maya-toolkit/blob/a07f8fcce7d76d9640d4cb20eb1feffc7183aa88/handoffs/toolvault-c4-i0-2-1-a1/C4-I0-2-1-INDEPENDENT-ACCEPTANCE.md) |
| Implementation reports | [`764ee9d45712a2d5db6405c207e71538dab39b33`](https://github.com/VladChok/maya-toolkit/tree/764ee9d45712a2d5db6405c207e71538dab39b33/handoffs/toolvault-c4-i0-2-2) |
| Actual CI | [38189402554, attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38189402554/attempts/1) |
| Review date | 2026-10-12, Asia/Krasnoyarsk |
| Review-only branch | `review/toolvault-c4-i0-2-2-a1-independent` |

The [exact comparison](https://github.com/VladChok/maya-toolkit/compare/8fc6f6f88b10061a27465f9d580d96888ffc6d85...ba7646bd23c26cb49ee1161d6c2d35de12657f82) is one commit and three files:

| File | Added / removed |
|---|---:|
| `tools/ci/toolvault_c4_acceptance.py` | +161 / -37 |
| `tests/test_toolvault_c4_acceptance_policy.py` | +30 / -6 |
| `tests/toolvault_c4_field_domains.py` | +247 / -0 |

No product, UI, B10, Registry/API, workflow, reusable gate or contract file changed. Review activity was source inspection, read-only GitHub retrieval, reading retained evidence and fresh offline JSON/ZIP/CLI controls. No validator/test edit, workload, CI dispatch, B10 diagnostic, live collector, merge or PR action occurred. This review branch adds one Markdown report.

## 2. Original findings closure matrix

| Original finding | Independent result | Disposition |
|---|---|---|
| C4-I0.2.1-A1-01 / P2, Windows-only leaf identity | All 32 rows changed to unknown/fixture/subtest/empty kinds: all FAIL / 1, row-kind diagnostics. Source recomputes leaf tests, PASS identities and 19/13 partition. | **CLOSED** |
| C4-I0.2.1-A1-02 / P2, walk/cleanup types | Equivalent float walk counts, integer boolean flags, float worker-exception/open-pin counts and switch positions: all FAIL / 1 with relevant field diagnostics. | **CLOSED** |
| C4-I0.2.1-A1-03 / P3, environment classification | Present null environment: FAIL / 1. Truly absent required environment: NOT_COMPLETE / 1. | **CLOSED** |

Sources: Windows-only checks [tools/ci/toolvault_c4_acceptance.py:1059](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L1059-L1080), environment [tools/ci/toolvault_c4_acceptance.py:1093](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L1093-L1117), schedule [tools/ci/toolvault_c4_acceptance.py:1171](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L1171-L1220), walk [tools/ci/toolvault_c4_acceptance.py:1334](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L1334-L1349). These are substantive corrections. The new findings below do not re-label the original controls as still passing.

All **22 prior problematic controls** were independently reconstructed and submitted to real CLI subprocesses against the pinned implementation. All returned FAIL / 1. These include privacy-hit floats, payload/contract-version floats, process exit-code floats, warmup floats and coherent unknown full-suite outcomes on both OS profiles, beyond the three headline findings. See the complete execution ledger in Appendix A.

## 3. Field-domain coverage audit

The [published matrix](https://github.com/VladChok/maya-toolkit/blob/764ee9d45712a2d5db6405c207e71538dab39b33/handoffs/toolvault-c4-i0-2-2/C4-I0-2-2-FIELD-DOMAIN-MATRIX.md) contains **827 typed representative paths**. Enumerating the committed helper yields the same **827 paths** and **5,744 cases**, with no path-set difference. Scope counts match: **5,395 payload, 262 envelope, 87 inventory**. This corroborates the matrix-to-generator relationship, not completeness over all values or combinations.

The helper deduplicates repeated paths and tests one mutation at a time against a complete PASS scaffold. Its generic wrong-type values are null, false, 1, 1.0, the ASCII string `wrong-domain`, empty array and empty object; equivalent numeric substitutions and omissions are added. Ten explicit outcome/kind cases supplement that grid. Source: [tests/toolvault_c4_field_domains.py:14](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tests/toolvault_c4_field_domains.py#L14-L113).

| Consumed field family | Source audit | Coverage conclusion |
|---|---|---|
| Payload identity/version, suite/OS, pinned contract identities, process counters | [tools/ci/toolvault_c4_acceptance.py:483](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L483-L526) | Fields represented; equality follows integer checks where required. Non-string identities compared to exact strings cannot gain equality through bool/float coercion. |
| Raw result identity/outcome and mandatory membership | [tools/ci/toolvault_c4_acceptance.py:535](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L535-L606) | Top-level types/outcomes validated. Nested mandatory fields are checked only for PASS; the NOT_RUN branch bypasses their type validation. See finding 02. |
| Suite/Windows-only raw rows, counters, environment, fixture digests/EOL, HTTP/JS | [tools/ci/toolvault_c4_acceptance.py:860](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L860-L1086) | Representative domains align with source. New outcome enum rejects coherent unknown-outcome records. Windows-only requires leaf PASS records. |
| Workload environment strings, positive integers, head/class binding | [tools/ci/toolvault_c4_acceptance.py:1093](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L1093-L1117) | Present malformed vs absent is correctly distinguished for this original finding. |
| Profiles, datasets, assertion values, schedule, privacy | [tools/ci/toolvault_c4_acceptance.py:1120](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L1120-L1265) | Types/identity requirements represented for the successful mandatory scaffold. Dynamic key text is not safe over the complete decoded-JSON string domain; finding 01. |
| Samples, warmup, unit, scalar metrics, body bound, walk | [tools/ci/toolvault_c4_acceptance.py:1268](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L1268-L1349) | Single-field probes match intended domains. Chained early returns suppress later malformed fields and STOP diagnostics when evidence is incomplete; finding 02. |
| Envelope identity, runs/jobs/artifacts/member hashes and integer bindings | [tools/ci/toolvault_c4_acceptance.py:630](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L630-L814) | Typed/bound decision fields represented. Schema-only metadata remains explicitly unresolved, rather than silently authenticated. |
| Inventory consumed fields; pinned manifest and thresholds | [tools/ci/toolvault_c4_acceptance.py:449](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L449-L479) and [gate loader](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_ci_gate.py#L60-L90) | Seven consumed inventory groups represented. Canonical manifest/threshold pins reject altered documents. Historical inventory metadata is not consumed as a decision field. |
| Strict JSON input and final JSON/stdout encoding | [tools/ci/toolvault_c4_acceptance.py:92](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L92-L116), [tools/ci/toolvault_c4_acceptance.py:1353](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L1353-L1391) | Matrix lists UTF-8/duplicate-key/nonfinite inputs, but omits escaped lone-surrogate handling and diagnostic-output encoding. Reproducible gap, finding 01. |

The review found no additional unnamed **mandatory scalar field family** absent from both the table and its explicit exclusions. It did find inadequate domain/branch coverage for fields already named there. A path list is not evidence that every legal JSON spelling or every combination reaches the documented checker.

Explicit boundaries in the matrix are preserved: run `workflow`/`event` and job `name` are required keys with unspecified scalar domains; optional `note`, unused extra environment/process/schedule metadata and historical inventory metadata are not newly constrained. Repository/timestamp/software strings retain existing parsers/bindings. Full inventory/partition pinning and authenticated workflow provenance remain future contract decisions. This review does not invent stricter requirements for those acknowledged exclusions.

## 4. Independent adversarial CLI results

Local execution used Python **3.12.14 on Windows**. Hosted evidence uses Python **3.13.16**. Linux/Windows in the local control names identify evidence profiles, not two locally executed operating systems.

The reviewer used the committed builder only to obtain valid complete synthetic payloads. Review-owned code froze envelope bindings, mutated inputs, serialized fresh member bytes, created real ZIPs, recomputed member/ZIP SHA-256 and lengths, then invoked `tools/ci/toolvault_c4_acceptance.py` in separate subprocesses with `--expected-sha ba7646bd23c26cb49ee1161d6c2d35de12657f82`. No pure-policy verdict or implementation-worker expected-result function was used as the oracle. No ZIP extraction or product execution was needed.

**Completed new CLI evidence: 140 invocations**:

| Group | Calls | Result |
|---|---:|---|
| Original-control reconstruction | 22 | 22 FAIL / 1 |
| Additional ordinary single-field, absence, outcome, trust, archive and compound controls, including valid baseline | 95 | 76 FAIL / 1; 18 NOT_COMPLETE / 1; 1 CONTROL_PASS / 3 |
| Unicode keys: three locations × high surrogate / low surrogate / valid emoji, default Windows stdout | 9 | 6 exit 1 with empty JSON output; 3 JSON FAIL / 1 but stdout UnicodeEncodeError |
| Same nine Unicode cases, explicit `PYTHONIOENCODING=utf-8` as in CI | 9 | 6 exit 1 with empty JSON output; 3 clean JSON FAIL / 1 |
| Current downloaded producer compatibility in a synthetic aggregate | 1 | CONTROL_PASS / 3, problems [] |
| Executed Appendix C reproduction recipe | 4 | 1 CONTROL_PASS / 3; 2 NOT_COMPLETE / 1; 1 exit 1 with empty JSON output |

Of the 18 ordinary NOT_COMPLETE results, **eight are expected absence/trust controls** and **ten violate the malformed-present/STOP oracle** in finding 02. No ordinary malformed control produced CONTROL_PASS. Overall totals: **3 CONTROL_PASS, 104 JSON FAIL, 20 NOT_COMPLETE and 13 empty/unparseable output files**. All cases except the three valid positives exited 1.

Every initial ordinary case began with a stale `{"verdict":"ACCEPT","exit_code":0,"stale":true}` output. All 117 ordinary controls and the producer compatibility control replaced it with fresh parseable JSON. The Unicode controls also began with a stale ACCEPT: the old ACCEPT did not survive, but the six lone-surrogate cases in each encoding mode left a **zero-byte** file. Thus safe stale-result replacement is not fully established.

The complete synthetic baseline returns **CONTROL_PASS / 3**. Current CI suite/fixture/HTTP/Windows-only constituents, inserted unchanged with their actual run binding into a synthetic aggregate, also return CONTROL_PASS / 3. JS and workload data in that aggregate remain synthetic; it is a producer-shape compatibility control only.

Claimed-real evidence (`synthetic:false`) returns **NOT_COMPLETE / 1** with the external-authentication diagnostic. No envelope/no inputs returns NOT_COMPLETE; archives without a bindable envelope return FAIL. The explicit final guard at [tools/ci/toolvault_c4_acceptance.py:610](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L610-L618) still makes runtime ACCEPT unreachable.

## 5. CI and artifact verification

### Hosted run

Fresh API responses and job logs confirm **38189402554**, `workflow_dispatch`, **attempt 1**, exact HEAD `ba7646bd23c26cb49ee1161d6c2d35de12657f82`, workflow `.github/workflows/toolvault-ci.yml`. The all-attempt jobs list contains exactly two successful attempt-1 jobs; the branch-filtered run list contains this one run. No additional run was requested during review.

| Evidence | Linux | Windows |
|---|---|---|
| Job | [114618706140](https://github.com/VladChok/maya-toolkit/actions/runs/38189402554/job/114618706140) | [114618706559](https://github.com/VladChok/maya-toolkit/actions/runs/38189402554/job/114618706559) |
| Label / conclusion | ubuntu-24.04 / success | windows-2022 / success |
| Steps | All successful | All successful |
| Python | **309 PASS / 32 SKIP**, 341 total | **341 PASS / 0 SKIP** |
| Required identities | Exact 341/341; exact approved SKIP membership | Exact 341/341 |
| Existing acceptance-policy methods | 36 PASS | 36 PASS |
| Chromium identities | 77 PASS, no skips | 77 PASS, no skips |
| HTTP | 24 PASS / 0 FAIL | 24 PASS / 0 FAIL |
| JS from logs | 46 PASS, fail/skip/todo/cancel 0 | 46 PASS, fail/skip/todo/cancel 0 |
| Fixture gate | PASS; preview 200 | PASS; preview 200; autocrlf=true |
| Windows-only gate | Not applicable | 32 PASS; exact IDs and 19/13 partition |
| Python suite elapsed, producer-reported | 1115.098 s | 1166.596 s |

Intentional `TOOLVAULT GATE unit: FAIL` lines are negative controls inside a successful test method. They are not failed CI jobs.

The two Windows ConnectionResetError traces at **01:06:46** and **01:08:14 UTC** end in stdlib `http.server.handle_one_request -> rfile.readline -> socket.readinto/recv_into`. These inspected stacks identify read-loop diagnostics, not an application response-write frame. B10's ordinary test passed on both OSes; its historical **OPEN / DEFERRED P3** status is unchanged. No B10 diagnostics were run.

### Independently downloaded bytes

Both ZIPs were freshly downloaded during this review. Their actual SHA-256 and size match fresh API metadata. All seven contained JSON members were read and rehashed without extraction:

| Artifact | Bytes | Recomputed ZIP SHA-256 |
|---|---:|---|
| linux / 11721008687 | 9997 | `2b10433b634c3728e8387a46d28dfd040b86ba82ce8f797e754517c469f01de0` |
| windows / 11721162288 | 11370 | `67e8259ac938bd751f5b4020766e46b51fddc74f2a3234465cb0c33ecc04ca71` |

| Member | Bytes | Recomputed SHA-256 |
|---|---:|---|
| `gate-linux-fixtures.json` | 1230 | `6be3887a3578d789524980fd3e0eb12748714f5fafed79577855b069c8796ac8` |
| `gate-linux-http.json` | 3158 | `019cc71e4b8a173d5ea3aae9c325a690a1bdc0d8d9d20f824c62a60880b5378c` |
| `gate-linux-suite.json` | 69588 | `17014ffc01fd6325ce7329813e725ac23e6c444b9165f9cfd74363f64256aedb` |
| `gate-windows-fixtures.json` | 1248 | `3b3ff2f1f155dd5a4b8213c5927effe5c11b87344518787065294107994cadff` |
| `gate-windows-http.json` | 3303 | `dbf8588348dbcfa017841d0e39dae609ae6fe94bc108ca1a29a5af7664ac4e4a` |
| `gate-windows-only.json` | 7421 | `b3f9a2c465f86817ee8dda36108867b40dd2db7c5f0d8180c0ff00a9a5b05b58` |
| `gate-windows-suite.json` | 71011 | `f725278a0cc8a30311fc9034fe8d88940c5c2edbbcba6afb75407bc6caccac66` |

All member environment records bind HEAD/run to the pinned implementation and 38189402554. Raw test identities, outcomes and exact skip membership were independently recomputed from those records. Test durations, fixture worktree facts and runner details are producer-reported values whose record bytes were verified; this is not a reconstruction of the hosted filesystems or a new test execution. JS is corroborated from job logs, not a JS artifact member.

### Worker-reported 5,744 local probes

The raw artifacts were **available locally and checked**, so they are not labelled unavailable. The retained source was `toolvault-c4-i0-2-2-evidence/domain-verified-first`:

| Retained artifact | Bytes | SHA-256 recomputed in this review |
|---|---:|---|
| `inputs.zip` | 198007778 | `f83c1ce2d9ee8e96198eb04e61ac31d295473d2908cf67be3ec41d06e15cc720` |
| `results.jsonl` | 10734913 | `9c379fdb8ba163d8eeeca33b2aa394c355d1be112f67fb9b5fd29d69afce7c4a` |

The ledger contains unique indices 0–5743, **5,710 FAIL / 1 and 34 NOT_COMPLETE / 1**. Every embedded `case.json` matches its ledger row. No exit/expected-verdict disagreement, generic-exception diagnostic or retained stale marker was found in those records. The reviewer opened **22,976 inner ZIPs** and read their member bytes. Of the artifact bindings, 22,896 match; the remaining 80 belong to 59 deliberately malformed **envelope** cases (artifact/member collection, path/hash/length substitutions), not unexplained archive damage.

This verifies the retained record/byte consistency. It does **not** mean 5,744 new independent CLI executions, nor does a locally supplied ledger authenticate its historical execution or source revision. Its synthetic source SHA is the policy scaffold's `c4…c4`, not a GitHub attestation. The 140 fresh review invocations are reported separately.

The implementation report preserves earlier development failures/interruption. They were not CI reruns. The final local log reports 36 policy methods passed. An evidence-location correction is needed: the negative-test report says compact ledgers/logs are included in its review branch, but the pinned report tree under `handoffs/toolvault-c4-i0-2-2` contains only five Markdown reports. The full raw evidence used here was local, not downloaded from that report commit. External availability/authentication of those local bundles remains **UNVERIFIED**.

## 6. Contract invariants

Direct source-tree and JSON enumeration confirms:

- **832 unique mandatory OS-specific slots**, **416 per OS** (380 fast + 36 workload).
- **341 unique required test IDs**, retaining all v1–v4 identities; 32 Windows-only (19 + 13) and 77 Chromium identities.
- **15 numerical threshold pairs unchanged**, with all associated metric/STOP data byte-preserved.
- Manifest v1–v3, threshold v1–v2, inventory v1–v5 retain identical baseline/HEAD Git blobs.
- The reusable skip-policy source and workflow are unchanged. Actual CI has only the approved Linux 32 SKIPs and zero Windows SKIPs.
- No product/UI/B10/Registry/API change, collector implementation or removal of the external trust guard.

| Contract | Recomputed identity |
|---|---|
| Manifest v3 canonical SHA-256 | `ac8091aba30d2594967a33903a2a9b56e742020d4331a57223a0c6cce18ca373` |
| Threshold v2 canonical SHA-256 | `c9a78e451150d608c3a30cc93566012a1352554cad5aeb41e32a784aa4205362` |
| Inventory v5 required-ID SHA-256 | `8c645145a02d1b8fa914b396d87aba384aa1bd486e7a92455be5decdf00af336` |

| Preserved file | Exact Git blob |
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

| Metric | Linux limit | Windows limit |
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

These are unchanged acceptance limits, not new performance measurements. The new helper expands an existing test method; it does not add or remove a frozen test identity.

## 7. Remaining findings and closure criteria

### C4-I0.2.2-A1-01 — P2 — Escaped Unicode can crash final verdict serialization and empty the output

**Reproduction:** begin with the complete synthetic baseline and add one assertion key `"unexpected_\\ud800"` (JSON escape, decoded to a lone high surrogate), value `"PASS"`, to A-02/A02-HSWITCH's assertion object. Serialize ASCII JSON, package it into the ordinary exact-name ZIP, and update both member and ZIP hashes/lengths. No archive-name ambiguity or hash mismatch is involved.

**Expected:** process exit 1, fresh JSON verdict FAIL and an unknown-field/Unicode diagnostic.

**Actual:** process exit **1**, **no JSON verdict**, `verdict.json` size **0 bytes**, unhandled `UnicodeEncodeError`. The same result occurs for high and low surrogates in each of three key locations: assertion names, privacy surface names, numeric metric names—six cases, repeated under default Windows encoding and explicit UTF-8. The UTF-8 repetition rules out a Windows stdout-codepage explanation for the empty JSON.

**Source:** input JSON decoding [tools/ci/toolvault_c4_acceptance.py:109](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L109-L116) permits escaped surrogate code points in Python strings. Unknown-key diagnostics interpolate them directly at [tools/ci/toolvault_c4_acceptance.py:1151](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L1151-L1152), [tools/ci/toolvault_c4_acceptance.py:1233](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L1233-L1234) and [tools/ci/toolvault_c4_acceptance.py:1301](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L1301-L1302). The final writer uses `ensure_ascii=False` and UTF-8 [tools/ci/toolvault_c4_acceptance.py:1353](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L1353-L1354); its invocation at [tools/ci/toolvault_c4_acceptance.py:1382](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L1382-L1390) is outside the exception boundary. The file is opened/truncated before encoding fails.

Observed traceback terminates:

```text
main -> _write(args.out, result)
out.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n",
               encoding="utf-8")
UnicodeEncodeError: 'utf-8' codec can't encode character '\ud800':
surrogates not allowed
```

A valid emoji in the same unknown key yields proper JSON FAIL under UTF-8. Under the local default cp1251 stdout it writes valid JSON FAIL but then raises an unhandled print-time UnicodeEncodeError. This is a related diagnostic-output boundary; hosted CI sets PYTHONIOENCODING=utf-8. It must not be confused with the lone-surrogate file-write failure, which persists with UTF-8.

**Impact:** the documented structured FAIL / 1 and fresh-output contract is violated by untrusted input text. The old ACCEPT is removed, but replaced by an unusable empty file. No runtime ACCEPT or false CONTROL_PASS was demonstrated.

**Closure:** reject invalid Unicode scalars with a safe field/path diagnostic and/or serialize diagnostic text safely; make the final JSON write and diagnostic-print path exception-safe. Preserve a fresh parseable failure verdict even if message rendering fails. Add real ZIP/CLI controls for high/low surrogates and legitimate non-ASCII text under UTF-8 and a restricted stdout codec. All malformed cases must yield FAIL / 1 without an unhandled traceback, and valid Unicode must retain its intended semantic verdict. Add the string-encoding/output boundary to the field-domain matrix.

### C4-I0.2.2-A1-02 — P3 — Incompleteness suppresses validation of other present fields

**Reproduced on both Linux and Windows evidence profiles:**

| Mutation, otherwise valid aggregate | Contract-based expected result | Actual result / sole diagnostic |
|---|---|---|
| B-03/B03-F: 29 samples, `warmup=true` | FAIL / 1, warmup type | NOT_COMPLETE / 1: incomplete sample count (29 of 30) |
| B-03/B03-F: 29 samples, `unit=[]` | FAIL / 1, unit type | NOT_COMPLETE / 1: incomplete sample count (29 of 30) |
| B-03/B03-F: missing warmup, `unit=[]` | FAIL / 1, unit type | NOT_COMPLETE / 1: warm-up count None != 3 |
| A-01/A01-OK-01: NOT_RUN plus `profiles=[{}]` | FAIL / 1 for malformed present profiles | NOT_COMPLETE / 1: outcome NOT_RUN |
| B-03/B03-F: 30 samples, one above hard STOP, missing warmup | FAIL / 1, STOP diagnostic | NOT_COMPLETE / 1: warm-up count None != 3 |

**Source:** the `elif` chain at [tools/ci/toolvault_c4_acceptance.py:1270](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L1270-L1288) stops at incomplete sample/warmup evidence before checking later field domains or an already-present STOP breach. Mandatory non-PASS handling at [tools/ci/toolvault_c4_acceptance.py:601](https://github.com/VladChok/maya-toolkit/blob/ba7646bd23c26cb49ee1161d6c2d35de12657f82/tools/ci/toolvault_c4_acceptance.py#L601-L606) skips all nested result validation. These cases are absent from the one-mutation-at-a-time PASS scaffold and contradict the matrix's unconditional malformed-present FAIL promise.

**Impact/severity:** P3 classification and diagnostic loss. All cases still exit 1 and prevent successful evidence; no acceptance bypass is claimed. The explicit requested FAIL vs NOT_COMPLETE contract is nevertheless not satisfied. This finding is separate from the closed workload-environment distinction.

**Closure:** validate the types of all present decision fields before applying completeness/outcome short-circuits; check any supplied finite sample against hard STOP independently of missing warmup/sample-count completeness. Retain NOT_COMPLETE for merely missing or insufficient but well-typed evidence. Add bounded paired mutations and state conditional field rules explicitly in the matrix. If diagnostic/non-PASS fields are intentionally exempt, that requires an explicit reviewed contract boundary rather than an unconditional completeness claim.

## 8. Independence, evidence limitations and final verdict

Fresh challenge code and expected outcomes were reviewer-owned; only the positive scaffold was reused. The matrix's generator and worker ledgers were inspected as implementation evidence, not used to define the new Unicode/compound-case oracle. This conversation has earlier ToolVault implementation and review history; it is not a separate human/organizational attestation. The I0.2.2 implementation was not edited during this review.

Fresh controls ran locally on Windows/Python 3.12.14; Linux and Python 3.13.16 behavior is supported here by the downloaded CI evidence, not new local execution. The Unicode failure is reproduced in the local CLI, including CI-like UTF-8 I/O. Its occurrence in the hosted 3.13.16 runtime was **not executed or independently verified**. No claim is made that a passing CI suite includes these new controls.

The 5,744 retained outputs were accessible and byte-checked but not re-executed or authenticated by a trusted collector. Some local review-launcher attempts stalled before producing case evidence; only completed observed subprocesses enter the 140-call ledger. No CI attempt was retried, hidden or replaced.

**Final verdict: FAIL.** The three original findings are closed, contracts and actual attempt-1 CI are corroborated, but the new P2 output-contract violation and P3 conditional-domain mismatch are reproducible. A bounded correction is needed before contract-scope acceptance.

No external runtime ACCEPT is reachable through the reviewed guard. A future reviewer ACCEPT would still concern the offline contract only, not authenticated C.4 workload or production acceptance. B10 remains OPEN / DEFERRED P3; real workload execution, live intake, Maya runtime, durability and production remain unproven.

**STOP FOR FRIDAY REVIEW.**

## Appendix A — Complete ordinary CLI ledger

Expected verdicts below come from the contract, not observed implementation output. All expected non-success cases require process exit 1; valid CONTROL_PASS requires 3. Diagnostics are copied from fresh result JSON. Error/XFAIL/XPASS diagnostics identify the actual outcome and test ID even where they do not contain the literal word “outcome.”

| Case / mutation | Expected | Actual exit / JSON | Diagnostic |
|---|---|---|---|
| `valid`: Complete synthetic evidence | CONTROL_PASS | 3 / CONTROL_PASS | problems [] |
| `prior_kind_unknown`: All 32 Windows-only kinds = 'unknown' | FAIL | 1 / FAIL | FAIL: record #1 (fast/windows): constituent windows_only results[0].kind must be 'test' |
| `prior_kind_fixture`: All 32 Windows-only kinds = 'fixture' | FAIL | 1 / FAIL | FAIL: record #1 (fast/windows): constituent windows_only results[0].kind must be 'test' |
| `prior_kind_subtest`: All 32 Windows-only kinds = 'subtest' | FAIL | 1 / FAIL | FAIL: record #1 (fast/windows): constituent windows_only results[0].kind must be 'test' |
| `prior_kind_empty`: All 32 Windows-only kinds = '' | FAIL | 1 / FAIL | FAIL: record #1 (fast/windows): constituent windows_only results[0].kind must be 'test' |
| `prior_walk_pages`: walk.pages = equivalent float | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/windows.walk.pages must be a nonnegative integer |
| `prior_walk_ids`: walk.ids = equivalent float | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/windows.walk.ids must be a nonnegative integer |
| `prior_walk_unique_ids`: walk.unique_ids = equivalent float | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/windows.walk.unique_ids must be a nonnegative integer |
| `prior_walk_ordered`: walk.ordered = 1 | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/windows.walk.ordered must be a boolean |
| `prior_walk_terminal`: walk.terminal = 1 | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/windows.walk.terminal must be a boolean |
| `prior_walk_revision_stable`: walk.revision_stable = 1 | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/windows.walk.revision_stable must be a boolean |
| `prior_schedule_worker_exceptions`: C-02 schedule.worker_exceptions = 0.0 | FAIL | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.worker_exceptions must be a nonnegative integer |
| `prior_schedule_open_pins_end`: C-02 schedule.open_pins_end = 0.0 | FAIL | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.open_pins_end must be a nonnegative integer |
| `prior_switch_after`: C-02 schedule.switch_after entries = floats | FAIL | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.switch_after must be an array of integers |
| `prior_privacy_hits`: D-01 privacy.hits = 0.0 | FAIL | 1 / FAIL | FAIL: D-01/D01-FXCAN/windows: hidden canary disclosed (0.0 hits) |
| `prior_version`: [0, 'version'] = 3.0 | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux): not a C.4 producer payload v3 (record/version) |
| `prior_manifest_version`: [0, 'manifest_version'] = 3.0 | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux).manifest_version must be a nonnegative integer |
| `prior_thresholds_version`: [0, 'thresholds_version'] = 2.0 | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux).thresholds_version must be a nonnegative integer |
| `prior_exit`: [0, 'process', 'exit_code'] = 0.0 | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux): process exit_code (process exit code) 0.0 |
| `prior_warmup`: Sampled warmup = equivalent float | FAIL | 1 / FAIL | FAIL: B-03/B03-F/linux: warmup must be a nonnegative integer |
| `prior_environment`: [2, 'environment'] = None | FAIL | 1 / FAIL | FAIL: record #2 (workload/linux): workload runner environment must be an object |
| `prior_unknown_linux`: Unknown raw outcome; reported counts recomputed | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux): constituent suite results[0].outcome is not an approved raw gate outcome |
| `prior_unknown_windows`: Unknown raw outcome; reported counts recomputed | FAIL | 1 / FAIL | FAIL: record #1 (fast/windows): constituent suite results[0].outcome is not an approved raw gate outcome |
| `walk_pages_null`: walk.pages = None | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.pages must be a nonnegative integer |
| `walk_pages_array`: walk.pages = [] | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.pages must be a nonnegative integer |
| `walk_pages_negative`: walk.pages = -1 | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.pages must be a nonnegative integer |
| `walk_pages_float_zero`: walk.pages = 0.0 | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.pages must be a nonnegative integer |
| `walk_ids_null`: walk.ids = None | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.ids must be a nonnegative integer |
| `walk_ids_array`: walk.ids = [] | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.ids must be a nonnegative integer |
| `walk_ids_negative`: walk.ids = -1 | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.ids must be a nonnegative integer |
| `walk_ids_float_zero`: walk.ids = 0.0 | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.ids must be a nonnegative integer |
| `walk_unique_ids_null`: walk.unique_ids = None | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.unique_ids must be a nonnegative integer |
| `walk_unique_ids_array`: walk.unique_ids = [] | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.unique_ids must be a nonnegative integer |
| `walk_unique_ids_negative`: walk.unique_ids = -1 | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.unique_ids must be a nonnegative integer |
| `walk_unique_ids_float_zero`: walk.unique_ids = 0.0 | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.unique_ids must be a nonnegative integer |
| `walk_ordered_null`: walk.ordered = None | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.ordered must be a boolean |
| `walk_ordered_array`: walk.ordered = [] | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.ordered must be a boolean |
| `walk_ordered_negative`: walk.ordered = -1 | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.ordered must be a boolean |
| `walk_ordered_float_zero`: walk.ordered = 0.0 | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.ordered must be a boolean |
| `walk_terminal_null`: walk.terminal = None | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.terminal must be a boolean |
| `walk_terminal_array`: walk.terminal = [] | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.terminal must be a boolean |
| `walk_terminal_negative`: walk.terminal = -1 | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.terminal must be a boolean |
| `walk_terminal_float_zero`: walk.terminal = 0.0 | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.terminal must be a boolean |
| `walk_revision_stable_null`: walk.revision_stable = None | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.revision_stable must be a boolean |
| `walk_revision_stable_array`: walk.revision_stable = [] | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.revision_stable must be a boolean |
| `walk_revision_stable_negative`: walk.revision_stable = -1 | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.revision_stable must be a boolean |
| `walk_revision_stable_float_zero`: walk.revision_stable = 0.0 | FAIL | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.revision_stable must be a boolean |
| `schedule_worker_exceptions_true`: schedule.worker_exceptions = True | FAIL | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.worker_exceptions must be a nonnegative integer |
| `schedule_worker_exceptions_array`: schedule.worker_exceptions = [] | FAIL | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.worker_exceptions must be a nonnegative integer |
| `schedule_worker_exceptions_negative`: schedule.worker_exceptions = -1 | FAIL | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.worker_exceptions must be a nonnegative integer |
| `schedule_worker_exceptions_string`: schedule.worker_exceptions = '0' | FAIL | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.worker_exceptions must be a nonnegative integer |
| `schedule_open_pins_end_true`: schedule.open_pins_end = True | FAIL | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.open_pins_end must be a nonnegative integer |
| `schedule_open_pins_end_array`: schedule.open_pins_end = [] | FAIL | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.open_pins_end must be a nonnegative integer |
| `schedule_open_pins_end_negative`: schedule.open_pins_end = -1 | FAIL | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.open_pins_end must be a nonnegative integer |
| `schedule_open_pins_end_string`: schedule.open_pins_end = '0' | FAIL | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.open_pins_end must be a nonnegative integer |
| `schedule_nested_revisions_seen`: schedule.revisions_seen = [{}] | FAIL | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.revisions_seen must be an array of strings |
| `schedule_nested_switch_sequence`: schedule.switch_sequence = [[]] | FAIL | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.switch_sequence must be an array of strings |
| `schedule_nested_per_worker`: schedule.per_worker = [True, True, True, True, True, True, True, True] | FAIL | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.per_worker must be an array of integers |
| `schedule_nested_statuses`: schedule.statuses = {'200': []} | FAIL | 1 / FAIL | FAIL: C-02/C-02/linux: schedule status census {'200': []} is not 400 records of [200, 409] |
| `schedule_nested_revisions`: schedule.revisions = {'A': []} | FAIL | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.revisions.B2 missing |
| `outcome_linux_60`: Suite outcome = '' | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux): constituent suite results[0].outcome is not an approved raw gate outcome |
| `outcome_windows_61`: Suite outcome = '' | FAIL | 1 / FAIL | FAIL: record #1 (fast/windows): constituent suite results[0].outcome is not an approved raw gate outcome |
| `outcome_linux_62`: Suite outcome = 'NOT_RUN' | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux): constituent suite results[0].outcome is not an approved raw gate outcome |
| `outcome_windows_63`: Suite outcome = 'NOT_RUN' | FAIL | 1 / FAIL | FAIL: record #1 (fast/windows): constituent suite results[0].outcome is not an approved raw gate outcome |
| `outcome_linux_64`: Suite outcome = 'ERROR' | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux): constituent suite fails the gate policy on recheck: ['ERROR test_toolvault_c4_acceptance_policy.ArchiveProvenanceTests.test_real_acceptance_claims_never_accept'] |
| `outcome_windows_65`: Suite outcome = 'ERROR' | FAIL | 1 / FAIL | FAIL: record #1 (fast/windows): constituent suite fails the gate policy on recheck: ['ERROR test_toolvault_c4_acceptance_policy.ArchiveProvenanceTests.test_real_acceptance_claims_never_accept'] |
| `outcome_linux_66`: Suite outcome = 'XFAIL' | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux): constituent suite fails the gate policy on recheck: ['XFAIL test_toolvault_c4_acceptance_policy.ArchiveProvenanceTests.test_real_acceptance_claims_never_accept'] |
| `outcome_windows_67`: Suite outcome = 'XFAIL' | FAIL | 1 / FAIL | FAIL: record #1 (fast/windows): constituent suite fails the gate policy on recheck: ['XFAIL test_toolvault_c4_acceptance_policy.ArchiveProvenanceTests.test_real_acceptance_claims_never_accept'] |
| `outcome_linux_68`: Suite outcome = 'XPASS' | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux): constituent suite fails the gate policy on recheck: ['XPASS test_toolvault_c4_acceptance_policy.ArchiveProvenanceTests.test_real_acceptance_claims_never_accept'] |
| `outcome_windows_69`: Suite outcome = 'XPASS' | FAIL | 1 / FAIL | FAIL: record #1 (fast/windows): constituent suite fails the gate policy on recheck: ['XPASS test_toolvault_c4_acceptance_policy.ArchiveProvenanceTests.test_real_acceptance_claims_never_accept'] |
| `outcome_linux_70`: Suite outcome = [] | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux): constituent suite results[0].outcome must be a string |
| `outcome_windows_71`: Suite outcome = [] | FAIL | 1 / FAIL | FAIL: record #1 (fast/windows): constituent suite results[0].outcome must be a string |
| `outcome_linux_72`: Suite outcome = {} | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux): constituent suite results[0].outcome must be a string |
| `outcome_windows_73`: Suite outcome = {} | FAIL | 1 / FAIL | FAIL: record #1 (fast/windows): constituent suite results[0].outcome must be a string |
| `raw_scenario`: [0, 'results', 0, 'scenario'] = [] | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux) result #0.scenario must be a string |
| `raw_subcase`: [0, 'results', 0, 'subcase'] = {} | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux) result #0.subcase must be a string |
| `raw_outcome`: [0, 'results', 0, 'outcome'] = {} | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux) result #0.outcome must be a string |
| `raw_profiles`: [0, 'results', 0, 'profiles'] = [{}] | FAIL | 1 / FAIL | FAIL: A-01/A01-OK-01/linux: profiles [{}] != required ['FX-UI'] |
| `raw_evidence_class`: [0, 'results', 0, 'evidence_class'] = [] | FAIL | 1 / FAIL | FAIL: A-01/A01-OK-01/linux: evidence class [] != required 'H-SWITCH' |
| `bool_version`: [0, 'version'] = True | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux): not a C.4 producer payload v3 (record/version) |
| `bool_manifest_version`: [0, 'manifest_version'] = True | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux).manifest_version must be a nonnegative integer |
| `bool_thresholds_version`: [0, 'thresholds_version'] = True | FAIL | 1 / FAIL | FAIL: record #0 (fast/linux).thresholds_version must be a nonnegative integer |
| `environment_cpu_model`: [2, 'environment', 'cpu_model'] = [] | FAIL | 1 / FAIL | FAIL: record #2 (workload/linux): runner environment field cpu_model must be a non-empty string |
| `environment_runner_class`: [2, 'environment', 'runner_class'] = False | FAIL | 1 / FAIL | FAIL: record #2 (workload/linux): runner environment field runner_class must be a non-empty string |
| `environment_head`: [2, 'environment', 'head'] = {} | FAIL | 1 / FAIL | FAIL: record #2 (workload/linux): runner environment head differs from the source SHA |
| `environment_missing`: Delete workload environment | NOT_COMPLETE | 1 / NOT_COMPLETE | INCOMPLETE: record #2 (workload/linux): workload runner environment missing |
| `missing_results`: Delete fast.results | NOT_COMPLETE | 1 / NOT_COMPLETE | INCOMPLETE: record #0 (fast/linux): empty report |
| `missing_constituents`: Delete fast.constituents | NOT_COMPLETE | 1 / NOT_COMPLETE | INCOMPLETE: record #0 (fast/linux): fast constituent evidence missing |
| `missing_samples`: Delete samples from sampled result | FAIL | 1 / FAIL | FAIL: B-03/B03-F/linux: samples contain negative, non-finite, boolean or non-numeric values |
| `missing_warmup`: Delete warmup | NOT_COMPLETE | 1 / NOT_COMPLETE | INCOMPLETE: B-03/B03-F/linux: warm-up count None != 3 |
| `missing_values`: Delete required values | NOT_COMPLETE | 1 / NOT_COMPLETE | INCOMPLETE: B-02/B02-BUILD-1/linux: missing measured values ['T1', 'T2'] |
| `missing_body`: Delete required body bound | NOT_COMPLETE | 1 / NOT_COMPLETE | INCOMPLETE: B-04/B04-H1/linux: missing max JSON body size (T9) |
| `short_samples_bool_warmup_linux`: 29 samples; warmup=true | FAIL | 1 / NOT_COMPLETE | INCOMPLETE: B-03/B03-F/linux: incomplete sample count (29 of 30) |
| `short_samples_array_unit_linux`: 29 samples; unit=[] | FAIL | 1 / NOT_COMPLETE | INCOMPLETE: B-03/B03-F/linux: incomplete sample count (29 of 30) |
| `missing_warmup_array_unit_linux`: Missing warmup; unit=[] | FAIL | 1 / NOT_COMPLETE | INCOMPLETE: B-03/B03-F/linux: warm-up count None != 3 |
| `not_run_bad_profiles_linux`: Mandatory NOT_RUN; profiles=[{}] | FAIL | 1 / NOT_COMPLETE | INCOMPLETE: A-01/A01-OK-01/linux: outcome NOT_RUN |
| `short_samples_bool_warmup_windows`: 29 samples; warmup=true | FAIL | 1 / NOT_COMPLETE | INCOMPLETE: B-03/B03-F/windows: incomplete sample count (29 of 30) |
| `short_samples_array_unit_windows`: 29 samples; unit=[] | FAIL | 1 / NOT_COMPLETE | INCOMPLETE: B-03/B03-F/windows: incomplete sample count (29 of 30) |
| `missing_warmup_array_unit_windows`: Missing warmup; unit=[] | FAIL | 1 / NOT_COMPLETE | INCOMPLETE: B-03/B03-F/windows: warm-up count None != 3 |
| `not_run_bad_profiles_windows`: Mandatory NOT_RUN; profiles=[{}] | FAIL | 1 / NOT_COMPLETE | INCOMPLETE: A-01/A01-OK-01/windows: outcome NOT_RUN |
| `hard_stop_missing_warmup_linux`: 30 finite samples; one above hard STOP; missing warmup | FAIL | 1 / NOT_COMPLETE | INCOMPLETE: B-03/B03-F/linux: warm-up count None != 3 |
| `hard_stop_missing_warmup_windows`: 30 finite samples; one above hard STOP; missing warmup | FAIL | 1 / NOT_COMPLETE | INCOMPLETE: B-03/B03-F/windows: warm-up count None != 3 |
| `claimed_real`: synthetic=false; no authentication | NOT_COMPLETE | 1 / NOT_COMPLETE | INCOMPLETE: external collector authentication is not implemented or authorized (C.4-I0.2 trust boundary): a caller-supplied envelope, synthetic:false or a method string is not proof; no ACCEPT is possible from this validator |
| `null_envelope`: Envelope JSON null | FAIL | 1 / FAIL | FAIL: malformed input: MalformedInput: envelope.json: envelope must be a JSON object |
| `no_envelope`: Archives supplied without envelope | FAIL | 1 / FAIL | FAIL: envelope: collector envelope missing or not an object; archives cannot be bound |
| `absent_all`: No envelope, no records, no archives | NOT_COMPLETE | 1 / NOT_COMPLETE | INCOMPLETE: artifacts not externally authenticated: no collector envelope supplied |
| `attempt_runs_bool`: runs.run_attempt = True | FAIL | 1 / FAIL | FAIL: envelope run 1001.run_attempt must be an integer equal to 1 |
| `attempt_runs_float`: runs.run_attempt = 1.0 | FAIL | 1 / FAIL | FAIL: envelope run 1001.run_attempt must be an integer equal to 1 |
| `attempt_runs_array`: runs.run_attempt = [] | FAIL | 1 / FAIL | FAIL: envelope run 1001.run_attempt must be an integer equal to 1 |
| `attempt_jobs_bool`: jobs.run_attempt = True | FAIL | 1 / FAIL | FAIL: envelope job 11.run_attempt must be an integer equal to 1 |
| `attempt_jobs_float`: jobs.run_attempt = 1.0 | FAIL | 1 / FAIL | FAIL: envelope job 11.run_attempt must be an integer equal to 1 |
| `attempt_jobs_array`: jobs.run_attempt = [] | FAIL | 1 / FAIL | FAIL: envelope job 11.run_attempt must be an integer equal to 1 |
| `zip_nul`: NUL suffix in both raw ZIP headers | FAIL | 1 / FAIL | FAIL: envelope: archive artifact-0.zip raw member path contains forbidden controls/non-ASCII: ['c4-evidence-fast-linux.json\x00AIL'] |
| `zip_local_header`: Approved central name; local header begins NUL | FAIL | 1 / FAIL | FAIL: envelope: archive artifact-0.zip unreadable: File name in directory 'c4-evidence-fast-linux.json' and header b'\x004-evidence-fast-linux.json' differ. |
| `json_duplicate_key`: duplicate_key inside archived member | FAIL | 1 / FAIL | FAIL: envelope: archive artifact-0.zip member c4-evidence-fast-linux.json: malformed JSON payload (duplicate JSON key 'version') |
| `json_nan`: nan inside archived member | FAIL | 1 / FAIL | FAIL: envelope: archive artifact-0.zip member c4-evidence-fast-linux.json: malformed JSON payload (non-standard JSON constant NaN) |
| `json_overflow`: overflow inside archived member | FAIL | 1 / FAIL | FAIL: envelope: archive artifact-0.zip member c4-evidence-fast-linux.json: malformed JSON payload (non-finite JSON number 1e999) |

Current producer-compatibility control, additional to this table: exit 3 / CONTROL_PASS / problems [].

## Appendix B — Unicode case ledger

Each key is added as `unexpected_` plus the indicated character to an otherwise complete payload; all member/ZIP bytes are rehashed. Each case expects JSON FAIL / exit 1 for the unknown key or invalid Unicode. “No verdict” means the file is zero bytes and JSON parsing fails, not NOT_COMPLETE.

| Input key location | Character | Default Windows stdout | Explicit UTF-8 stdout |
|---|---|---|---|
| A-02/A02-HSWITCH assertions | Lone high surrogate U+D800 | Exit 1, no verdict, write traceback | Exit 1, no verdict, write traceback |
| D-01/D01-FXCAN privacy.surfaces | Lone high surrogate U+D800 | Exit 1, no verdict, write traceback | Exit 1, no verdict, write traceback |
| B-02/B02-BUILD-1 values | Lone high surrogate U+D800 | Exit 1, no verdict, write traceback | Exit 1, no verdict, write traceback |
| A-02/A02-HSWITCH assertions | Lone low surrogate U+DFFF | Exit 1, no verdict, write traceback | Exit 1, no verdict, write traceback |
| D-01/D01-FXCAN privacy.surfaces | Lone low surrogate U+DFFF | Exit 1, no verdict, write traceback | Exit 1, no verdict, write traceback |
| B-02/B02-BUILD-1 values | Lone low surrogate U+DFFF | Exit 1, no verdict, write traceback | Exit 1, no verdict, write traceback |
| A-02/A02-HSWITCH assertions | Valid U+1F600 | Exit 1, JSON FAIL, print traceback | Exit 1, JSON FAIL, no traceback |
| D-01/D01-FXCAN privacy.surfaces | Valid U+1F600 | Exit 1, JSON FAIL, print traceback | Exit 1, JSON FAIL, no traceback |
| B-02/B02-BUILD-1 values | Valid U+1F600 | Exit 1, JSON FAIL, print traceback | Exit 1, JSON FAIL, no traceback |

## Appendix C — Minimal real ZIP/CLI reproduction

Run from a clean checkout of the pinned SHA. The committed helper supplies the valid scaffold and ZIP packaging; mutations and assertions below are explicit. The independently executed review harness used its own frozen-binding ZIP packager. This recipe does not start a server, browser or workload. The exact four-call recipe was executed during review and produced the annotated outcomes: CONTROL_PASS / 3, empty JSON / exit 1, NOT_COMPLETE / 1 and NOT_COMPLETE / 1 respectively.

```python
import copy, importlib.util, json, os, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path.cwd()
HEAD = "ba7646bd23c26cb49ee1161d6c2d35de12657f82"
assert subprocess.check_output(["git", "rev-parse", "HEAD"],
                               text=True).strip() == HEAD
spec = importlib.util.spec_from_file_location(
    "scaffold", ROOT / "tests/test_toolvault_c4_acceptance_policy.py")
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
base = p.synthetic_records(sha=HEAD)

def select(records, suite="fast"):
    return next(r for r in records if r["suite"] == suite and r["os"] == "linux")

def run(label, mutate, synthetic=True):
    records = copy.deepcopy(base)
    mutate(records)
    env, archives = p.package(records, sha=HEAD, synthetic=synthetic)
    with tempfile.TemporaryDirectory(prefix="c4-a122-review-") as tmp:
        tmp = Path(tmp)
        ep, out = tmp / "envelope.json", tmp / "verdict.json"
        ep.write_text(json.dumps(env), encoding="utf-8")
        out.write_text('{"verdict":"ACCEPT","stale":true}', encoding="utf-8")
        args = [sys.executable, "-B",
                str(ROOT / "tools/ci/toolvault_c4_acceptance.py"),
                "--expected-sha", HEAD, "--envelope", str(ep),
                "--out", str(out)]
        for filename, blob in archives:
            file = tmp / filename
            file.write_bytes(blob)
            args += ["--archive", str(file)]
        proc = subprocess.run(args, capture_output=True, text=True,
                              encoding="utf-8", timeout=30,
                              env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        raw = out.read_bytes()
        print(label, "exit", proc.returncode, "output bytes", len(raw))
        if raw:
            result = json.loads(raw)
            print(result["verdict"], result["problems"][:2])
        print(proc.stderr)

def surrogate(records):
    row = next(x for x in select(records)["results"] if "assertions" in x)
    row["assertions"]["unexpected_" + chr(0xD800)] = "PASS"

def incomplete_and_malformed(records):
    row = next(x for x in select(records, "workload")["results"]
               if "samples" in x)
    row.update(samples=[1] * 29, warmup=True)

run("valid", lambda records: None)              # CONTROL_PASS / 3
run("surrogate", surrogate)                    # exit 1, empty JSON, traceback
run("compound", incomplete_and_malformed)       # NOT_COMPLETE / 1, should FAIL
run("claimed-real", lambda records: None, False) # NOT_COMPLETE / 1
```
