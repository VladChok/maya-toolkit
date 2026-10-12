# C4-I0.2.3-A1 — Independent Acceptance Review

**Verdict: ACCEPT — scoped I0.2.3 findings closed.**

`C4-I0.2.2-A1-01 / P2` and `C4-I0.2.2-A1-02 / P3` are closed at the pinned implementation below. No remaining reproducible finding was identified in this bounded review. This is reviewer acceptance of the offline validator correction, not external runtime ACCEPT or production readiness.

**STOP FOR FRIDAY REVIEW.**

## 1. Identity, authority and scope

| Item | Reviewed identity |
|---|---|
| Repository | `VladChok/maya-toolkit` |
| Implementation branch | `codex/toolvault-c4-i0-2-3-output-precedence` |
| Exact implementation | [f006e636958beb8e72950328ecdc611a2b7d3602](https://github.com/VladChok/maya-toolkit/commit/f006e636958beb8e72950328ecdc611a2b7d3602) |
| Sole parent | `ba7646bd23c26cb49ee1161d6c2d35de12657f82` |
| Previous independent FAIL | [cbe7f9d6b931727528202ba5a49ab568f7bfdce5](https://github.com/VladChok/maya-toolkit/blob/cbe7f9d6b931727528202ba5a49ab568f7bfdce5/handoffs/toolvault-c4-i0-2-2-a1/C4-I0-2-2-INDEPENDENT-ACCEPTANCE.md) |
| Developer reports read | [1ee2a9567539a257f2da25d1943f30e2e67fac2d](https://github.com/VladChok/maya-toolkit/tree/1ee2a9567539a257f2da25d1943f30e2e67fac2d/handoffs/toolvault-c4-i0-2-3), all five Markdown reports |
| Hosted evidence | [38195807693, attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38195807693/attempts/1) |
| This separate report branch | `codex/toolvault-c4-i0-2-3-a1-independent` |
| Review date | 2026-10-12, Asia/Krasnoyarsk |
| Local runtime | Python 3.13.15; Windows-10-10.0.19045-SP0 |

The pinned implementation checkout was clean. Ancestor and repository searches found no applicable AGENTS.md. The actual parent-to-target diff is exactly three files: validator +101/-44; existing policy module +4/-0; new output/precedence helper +238/-0. No product/UI/Registry/B10, workflow, gate-policy, manifest, threshold or inventory file changed.

Read-only scope covered the full validator's decoding, collection, evaluation, constituent, conditional evidence and output paths; associated policy/builders/helpers; frozen manifests/thresholds/inventories; actual diff; previous independent findings; developer reports; original GitHub API responses, job logs and ZIP/member bytes. Only this report is published. Review scripts, synthetic ZIPs, logs and output files were created separately from the repository. No product/test edits, dependency installation, new CI dispatch, product/browser execution, B10 diagnostic, live collector, main/PR #2/Graphite change or merge was performed.

## 2. Closure and counterexample matrix

| Finding | Original counterexample and contract | Correction actually verified | Closure criterion and disposition |
|---|---|---|---|
| C4-I0.2.2-A1-01 / P2 | Escaped lone surrogate in assertion/privacy/metric key reaches diagnostic serialization; old writer truncates verdict and raises UnicodeEncodeError. Valid emoji diagnostics can also crash restricted stdout. Malformed input requires FAIL / 1 with fresh parseable output when writable. | [strict_loads, lines 107–127](https://github.com/VladChok/maya-toolkit/blob/f006e636958beb8e72950328ecdc611a2b7d3602/tools/ci/toolvault_c4_acceptance.py#L107) checks every decoded key/value before consumption; [_write/_emit, lines 1385–1409](https://github.com/VladChok/maya-toolkit/blob/f006e636958beb8e72950328ecdc611a2b7d3602/tools/ci/toolvault_c4_acceptance.py#L1385) pre-serializes escaped JSON, writes a same-directory temporary, flushes/fsyncs, replaces and cleans; [CLI I/O handling, lines 1438–1450](https://github.com/VladChok/maya-toolkit/blob/f006e636958beb8e72950328ecdc611a2b7d3602/tools/ci/toolvault_c4_acceptance.py#L1438) separates destination OSError. | Fresh real CLI cases across both evidence profiles, UTF-8/cp1252/ASCII and cp1251 boundary controls: surrogate FAIL / 1, useful diagnostic, fresh nonempty parseable JSON, no traceback; valid text preserved. Output errors distinguished; atomic publication observed. **CLOSED.** |
| C4-I0.2.2-A1-02 / P3 | Short samples or missing warmup hide malformed unit/warmup and STOP; NOT_RUN bypasses malformed present profiles. FAIL must outrank incompleteness. | [mandatory non-PASS validation, lines 615–627](https://github.com/VladChok/maya-toolkit/blob/f006e636958beb8e72950328ecdc611a2b7d3602/tools/ci/toolvault_c4_acceptance.py#L615), [conditional families, lines 1140–1189](https://github.com/VladChok/maya-toolkit/blob/f006e636958beb8e72950328ecdc611a2b7d3602/tools/ci/toolvault_c4_acceptance.py#L1140), [measurements, lines 1289–1356](https://github.com/VladChok/maya-toolkit/blob/f006e636958beb8e72950328ecdc611a2b7d3602/tools/ci/toolvault_c4_acceptance.py#L1289) run present-field, hard-STOP and completeness checks independently. | Five original patterns × Linux/Windows reproduced on both parent and target; bounded variants cover non-PASS conditional families, mixed bad/STOP samples, scalar siblings and ordinary-limit preservation. Malformed/STOP FAIL, well-typed incomplete NOT_COMPLETE, complete synthetic CONTROL_PASS. **CLOSED.** |
| C4-I0.2.1-A1-01 / P2 (previously closed) | Unknown/fixture/subtest/empty Windows-only row kinds could falsely establish the 32-test proof. | [Windows-only leaf identity checks, lines 1080–1099](https://github.com/VladChok/maya-toolkit/blob/f006e636958beb8e72950328ecdc611a2b7d3602/tools/ci/toolvault_c4_acceptance.py#L1080); independent mutations of all 32 rows and hosted identity reconstruction. | All four kind mutations FAIL / 1; actual hosted gate has exactly the frozen 32 leaf PASS IDs, partition 19/13. **REMAINS CLOSED.** |
| C4-I0.2.1-A1-02 / P2 (previously closed) | Numerically equal float counters and integer boolean flags bypass field domains. | [schedule fields, lines 1192–1242](https://github.com/VladChok/maya-toolkit/blob/f006e636958beb8e72950328ecdc611a2b7d3602/tools/ci/toolvault_c4_acceptance.py#L1192) and [walk domains, lines 1368–1381](https://github.com/VladChok/maya-toolkit/blob/f006e636958beb8e72950328ecdc611a2b7d3602/tools/ci/toolvault_c4_acceptance.py#L1368); review-owned exact-equivalent substitutions. | Each walk count/flag, cleanup counter and switch position mutation FAIL / 1, with field diagnostics. **REMAINS CLOSED.** |
| C4-I0.2.1-A1-03 / P3 (previously closed) | Present null environment misclassified as missing evidence. | [environment absence sentinel, lines 1112–1137](https://github.com/VladChok/maya-toolkit/blob/f006e636958beb8e72950328ecdc611a2b7d3602/tools/ci/toolvault_c4_acceptance.py#L1112); both profiles. | Absent environment NOT_COMPLETE / 1; present null FAIL / 1. **REMAINS CLOSED.** |

No new required correction remains for these findings. Broader earlier protections—provenance/hash binding, raw outcomes, exact constituent identities, privacy classes, assertions, schedules, numeric types, no unauthorized skips and trust guard—were checked through source inspection, review-owned regression controls and the 35 existing offline methods listed in the retained log. This is bounded regression assurance, not a proof over every JSON combination.

## 3. Independently reproduced CLI evidence

The reviewer reused only the valid synthetic payload builder. A separate packer fixed original suite/OS bindings, serialized actual JSON, created actual ZIPs, recomputed member/ZIP SHA-256 and lengths, built a collector envelope, then invoked the pinned CLI in separate subprocesses. Review-owned mutations and expected exit/verdict/diagnostic rules were not derived from observed validator verdicts. Every target invocation began with stale `{"verdict":"ACCEPT","exit_code":0,"stale":true}`.

**185 completed review-owned target CLI invocations: 161 FAIL / 1, 13 NOT_COMPLETE / 1, 8 CONTROL_PASS / 3 and 3 explicit output-I/O failures / 1. All 185 matched the intended oracle.** The 182 writable-destination runs produced fresh parseable verdicts; all 185 had no unhandled traceback. The three destination failures retained the old file where applicable and explicitly reported that JSON was not written; these are not fresh FAIL verdicts and are not counted as malformed-input success.

Separately, **16 parent CLI invocations** reproduced the regression boundary: all ten original compound cases were NOT_COMPLETE / 1; four surrogate-key cases left zero-byte output with traceback; valid emoji gave JSON FAIL in both modes, but cp1252 stdout raised while UTF-8 did not. The identical serialized ZIP inputs passed the expected target oracle.

Also separately, **35 existing offline acceptance-policy methods passed, zero errors/failures/skips**. The full-field-domain method `test_cli_task_f_raw_and_schema_controls` was intentionally not rerun locally; its 5,744-case generator was enumerated and its hosted test identity passed. Existing methods reuse developer test code; they are regression re-executions, not 35 additional independent oracles. Their internal subprocess counts are not added to the 185-case ledger.

### Required precedence pairs

All rows below ran on both profiles. Original sample target is B-03/B03-F, STOP 60000 ms. The exact source SHA expected by CLI/payload/envelope was the target SHA even in parent-validator comparison, so only validator implementation changed.

| Mutation | Parent exit / verdict | Target exit / verdict | Target diagnostic |
|---|---|---|---|
| 29 samples + warmup=true | 1 / NOT_COMPLETE | 1 / FAIL | warmup must be a nonnegative integer |
| 29 samples + unit=[] | 1 / NOT_COMPLETE | 1 / FAIL | unit [] != ms |
| warmup absent + unit=[] | 1 / NOT_COMPLETE | 1 / FAIL | unit [] != ms |
| NOT_RUN + profiles=[{}] | 1 / NOT_COMPLETE | 1 / FAIL | profiles [{}] != required profile list |
| 30 samples of 60001 + warmup absent | 1 / NOT_COMPLETE | 1 / FAIL | sample 60001 exceeds hard STOP 60000 ms |

Additional bounded pairs included: one STOP sample; `[false,60001]` with no warmup (both sample-domain and STOP diagnostics); empty samples + float warmup; missing environment + malformed present conditional family under NOT_RUN; BLOCKED + STOP; scalar STOP with missing unit or extra key; malformed scalar with missing sibling; missing environment/values/warmup; short well-typed samples; NOT_RUN identity only; ordinary sampled limit exceeded without warmup. The latter remains NOT_COMPLETE because ordinary statistics retain approved count/warmup/unit prerequisites. Typed STOP evidence alone suffices for FAIL. Missing sampling fields on PASS retain their pre-existing schema policies; this correction does not redefine every absent required field as NOT_COMPLETE.

### Unicode and output safety

| Boundary / challenge | Independent observation |
|---|---|
| High/low surrogate dynamic keys in assertions, privacy surfaces and metric names | Both profiles × UTF-8/cp1252/ASCII: FAIL / 1; path/code-point diagnostic; fresh JSON |
| High/low surrogate dynamic values, nested in optional note metadata | Both profiles and all three encodings: FAIL / 1, including U+DBFF/U+DFFF endpoints |
| Envelope, manifest, thresholds, inventory and loose JSON | High key/low value controls under cp1251: FAIL / 1, no traceback |
| Reversed surrogate pair, separated high/low pair, invalid UTF-8 surrogate bytes | FAIL / 1 with fresh verdict |
| Duplicate keys and NaN control | Still FAIL / 1 |
| Cyrillic, Chinese, combining text and emoji in permitted fields | Six profile/encoding controls: CONTROL_PASS / 3 |
| Valid emoji in unknown assertion key | FAIL for unknown key; exact emoji survives JSON round-trip; restricted stdout escaped safely |
| Stale ACCEPT at writable destination | Replaced in every completed malformed/incomplete/valid target run |
| Missing parent, directory as destination, read-only existing file | Exit 1; stderr `OUTPUT I/O FAILURE: JSON verdict was not written`; no success banner/traceback; stale sibling or existing bytes preserved; no temporary residue |

Python's [JSON documentation](https://docs.python.org/3.13/library/json.html#character-encodings) confirms that default decoding can retain unpaired surrogate code points, making the explicit post-decode scan necessary. Escaped valid surrogate pairs decode to ordinary emoji and were accepted in permitted text fields. ASCII JSON escaping preserves valid text; it does not delete it.

### Atomic publication

Observed `_write` with a large Unicode payload at actual fsync/replace boundaries: before fsync and immediately before replace, the original target bytes were intact and the temporary file parsed as the complete new payload; immediately after the real replace, the target parsed as the complete new payload. Serialization, fsync and replace fault injections each preserved old bytes and left no temporary residue.

A separate concurrent-reader experiment made **20 actual replacement attempts: 17 succeeded, 3 were blocked by Windows file sharing**. It recorded **298 parseable old/new observations, 20 sharing-related read errors, zero empty/truncated/malformed reads**, and zero leftover temporaries. Sharing failures are genuine filesystem errors, not malformed-input failures. They are reported rather than silently accepted. The CLI's read-only-file destination control independently exercised that error classification.

The implementation uses one same-directory temporary file and [os.replace](https://docs.python.org/3.13/library/os.html#os.replace); serialization precedes opening output files. This establishes the scoped atomic-publication behavior observed here. It does not establish power-loss durability, killed-process freshness, guaranteed progress under competing handles, or behavior of arbitrary network filesystems. No such broader claim is needed for this acceptance.

## 4. Contract and field-domain integrity

Direct pinned Git/JSON/AST enumeration confirmed:

- **832 unique mandatory slots: 416 Linux + 416 Windows.**
- **341 unique required test identities**, exactly the statically discovered test methods; no missing or added identity. Inventories v1–v4 remain subsets of v5.
- **15 threshold pairs** and all metric/STOP contract bytes unchanged.
- All ten historical/current manifest, threshold and required-inventory blobs unchanged from the sole parent.
- Gate policy and workflow blobs unchanged; actual CI keeps exact Linux 32-skip membership and Windows zero-skip policy.
- No product/UI/Registry/B10 change. The only changed existing test methods add calls to the output/precedence helper.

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

| Contract | Unchanged Git blob |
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

The updated field-domain document contains exactly **827 paths**. Independently enumerating the committed generator reproduced **827 paths and 5,744 cases**, with no path, expected-domain or missing-policy differences. The new documented global Unicode rule and non-PASS conditional-family rule match the source branches and independently exercised cases. The table is explicitly representative; matching it to the generator is not exhaustive semantic verification over all values or combinations. Workflow/event/job-name domains, unused metadata, and inventory provenance/partition pinning remain the document's stated prior contract questions; no stricter domain was invented in this review.

The external trust boundary remains at [lines 631–639](https://github.com/VladChok/maya-toolkit/blob/f006e636958beb8e72950328ecdc611a2b7d3602/tools/ci/toolvault_c4_acceptance.py#L631): caller-supplied `synthetic:false` produces NOT_COMPLETE / 1; a final guard converts any otherwise reachable ACCEPT to NOT_COMPLETE. Complete synthetic inputs produce CONTROL_PASS / 3. No runtime acceptance pathway was added. Existing attestation tests and the independent claimed-real CLI control confirm this distinction.

## 5. GitHub-hosted CI evidence (separate class)

Fresh API retrieval confirmed run **38195807693**, **attempt 1**, event workflow_dispatch, workflow `.github/workflows/toolvault-ci.yml`, exact HEAD `f006e636958beb8e72950328ecdc611a2b7d3602`. The attempt-specific jobs endpoint returned the two successful jobs below; step conclusions were successful. No CI was dispatched or retried during review.

| Evidence | Linux | Windows |
|---|---|---|
| Job | [114638059996](https://github.com/VladChok/maya-toolkit/actions/runs/38195807693/job/114638059996) | [114638060170](https://github.com/VladChok/maya-toolkit/actions/runs/38195807693/job/114638060170) |
| Runner | ubuntu-24.04 | windows-2022 |
| Hosted Python | 3.13.16 | 3.13.16 |
| Full Python suite | 309 PASS + exact 32 allowed SKIP | 341 PASS, no SKIP |
| Exact frozen required IDs | 341/341 | 341/341 |
| Policy methods | 36 PASS | 36 PASS |
| Chromium/browser identities | 77 PASS | 77 PASS |
| HTTP | Exact 24 check identities; all ok; 24 PASS / 0 FAIL | Same |
| JavaScript (job log) | 46 tests / 46 pass; fail, cancelled, skipped, todo all 0 | Same |
| Fixtures | PASS; preview 200; worktree/blob digests match pinned Git bytes | Same; core.autocrlf=true |
| Windows-only gate | Not applicable | Exact 32 leaf PASS IDs, 19 handle-walker + 13 generation-store |

Both ZIPs were freshly downloaded through GitHub during this review. Actual byte sizes and recomputed ZIP SHA-256 matched the API. ZIP CRC checks passed; every JSON member was read and hashed without extraction. Member environment HEAD/run fields bind to the requested SHA/run. Fixture blob hashes were independently recomputed from pinned Git object bytes, not merely compared with each other in a producer report.

| Artifact or member | Bytes | Recomputed SHA-256 |
|---|---:|---|
| **gate-windows / 11724261687 ZIP** | 11404 | `d44595cbbb269082fe60e79cb8d1d674ffb608dbad59a9cbe4f4449915dfc92e` |
| `gate-windows-fixtures.json` | 1248 | `2003ce48da4de76cb3c5d7af68ca0dc50e7a84edd65771aca670f56603b36be0` |
| `gate-windows-http.json` | 3303 | `37f45acbdee27358d690da6edc4c5d9d3fb0fb314b68b582b9d476058e917ba9` |
| `gate-windows-only.json` | 7422 | `7a0e942d616fef65c80e46e24f7995d6caad752523255960e29c69406a7c460e` |
| `gate-windows-suite.json` | 71020 | `6dcbbc206b411c1fb8b28c0bb9a7c6883ea06a8ec266b15277de80240fd2b85f` |
| **gate-linux / 11724015902 ZIP** | 9987 | `4f9b54afc8f50fb5b864beb8dd4be29e80800e6044d3963b3aceb848cc702d67` |
| `gate-linux-fixtures.json` | 1230 | `22767adce7203d752d4c3fa155a35a972141635a4dd8d434949909c2f0fd943d` |
| `gate-linux-http.json` | 3158 | `ddd0a50423bcca66c2cee64058f44baf6f71d148c8a164f788a5eaf9b5c9c77e` |
| `gate-linux-suite.json` | 69583 | `a996264dc69da59ec4812dd310b8355f24537bdc84242210c778ea6a7c9c7d5b` |

The actual downloaded suite/fixture/HTTP/Windows-only objects, inserted unchanged into a synthetic carrier bound to their real run ID, passed the aggregate CLI as CONTROL_PASS / 3 with no problems (case 184). The JS and workload parts remain synthetic. This is producer-format compatibility, not authenticated workload or external acceptance.

The original Windows log contains two ConnectionResetError/WinError 10054 traces at 02:51:02 and 02:52:33 UTC. Their stacks end in stdlib request reading (`http.server.handle_one_request → rfile.readline → socket.readinto/recv_into`), not Unicode verdict output. Linux has no traceback. These existing log observations do not close or reopen B10's previously deferred status; no B10 diagnostic was run. A green job is not described as a log without errors.

## 6. Evidence classes, limitations and false-PASS boundaries

| Class | Evidence used | What it establishes |
|---|---|---|
| Developer-reported local controls | Five reports at 1ee2a956; claims of 126 final CLI controls per interpreter and earlier full matrix runs | Read as claims/context. Their historical execution and reported two-interpreter totals are not substituted for this review's results. |
| Independently reproduced controls | 185 reviewer-owned target CLI calls, 16 parent comparisons, atomic observations/fault injections; 35 existing offline methods rerun | Observed Windows/Python 3.13.15 behavior against pinned source. Linux/Windows names in local cases denote evidence profiles, not two host OS executions. Existing-method replays are distinguished from review-owned oracles. |
| GitHub-hosted CI | Fresh attempt-specific API data, both job logs, both ZIPs and seven hashed JSON members | Hosted Linux/Windows Python 3.13.16 suite evidence at exact HEAD, including 36 policy methods and 77 browser identities per OS. This review did not independently execute its custom cases on a Linux host. |

Potential false PASS interpretations explicitly excluded:

- An exit code alone is insufficient: every independent writable-output case checks parsed verdict, freshness and relevant diagnostics; parent Unicode failures also exit 1 but are not compliant FAIL results.
- An output-I/O failure may leave old ACCEPT bytes. Consumers must heed exit/stderr and freshness. The three output-error controls are not counted as fresh FAIL verdicts.
- Atomic visibility does not promise progress under Windows sharing conflicts, crash durability or a fresh output after forced termination.
- Synthetic CONTROL_PASS never means product acceptance; externally unauthenticated claimed-real evidence remains NOT_COMPLETE.
- The 827-path table and passing single-field cases do not prove every compound permutation. The bounded additional combinations are enumerated here; all 5,744 generated cases were not freshly rerun locally.
- Test method counts are not counts of independently verified workload scenarios. CI here is fast regression evidence, not FULL/LEAN/W-OBS workload evidence or a live collector attestation.
- Fault injections around serialization/fsync/replace are mechanism controls, not real disk-full or power-cut experiments.
- The reviewer did not author or modify the implementation in this turn. Shared positive scaffolding and project history do not constitute separate human/organizational attestation.

Initial infrastructure attempts to use the sandbox failed before source execution; read-only/escalated execution was then used. The first GitHub-log capture was rejected by gh's terminal-escape protection; raw-byte capture was explicitly enabled and succeeded. These were review-harness setup failures, not validator failures or CI reruns. No target-case failure was discarded or overwritten.

## 7. Retained evidence and complete target ledger

Local evidence directory: `C:/Users/vladek/Documents/ChatGPT/MAYA/toolvault-c4-i0-2-3-a1-evidence`.
It contains review-owned scripts, each case's envelope/four ZIPs/verdict/stdout/stderr/execution record, the parent source snapshot and comparison outputs, API responses, original logs, downloaded artifacts and audit ledgers. Only this Markdown report is published; local evidence paths do not imply remote availability. The hosted artifacts remain linked through the original CI run while retained by GitHub.

| Local evidence file | SHA-256 |
|---|---|
| `independent_controls.py` | `0575bd06a47fe76d6c921758fe076da88f65a65b263f1f743ec863cfaed0baaf` |
| `additional_controls.py` | `5be17a6d59e31b62b7f95795623a865890cd044d4d31d9b74e4494f1ee75d438` |
| `producer_compatibility.py` | `43b9af509fb0ed190cdee4282aae51d5d4c2af0a1722434421ff60bbc26c5483` |
| `independent-ledger.json` | `0d0aec245bbc7f4da89abfcb44a20e3d1b954eb2593deda84d16eb3ce6e13b1c` |
| `parent-comparison.json` | `9b178316eefbb43116a3d0786939c1a633587e41651f7b3051ec4aab0d494bba` |
| `audit_invariants_atomic.py` | `12cedcfad35b7737ef5f5600d15cfeb19e21e0a03305d31bc9f6b8adf17f519a` |
| `invariants-atomic.json` | `167fdc45fc35dd10c50cd4bc9d8521a668502acfab9a7effa7b57081d8405599` |
| `verify_hosted.py` | `647398265d628e6d3f26b53a4690a59ba64f7d2d916cc05b1b6159b0417356c1` |
| `hosted-verification.json` | `935c4a63cd69eee9a4c6d50ecedcd1ad1e144533dfc6fa323864a822ab267a83` |
| `hosted-extra-checks.json` | `56c2593baa69f87a3148597956b034870f0090bbcea0772cfd5f40f0fc8ba34c` |
| `run_policy_selected.py` | `082c2cd721171a1f4261221a333a1db6467466b72db79f336f5df698f0fbce15` |
| `policy-selected.json` | `bc007d318673e450df795636ee148bcbef50aabc9ec2dcc61ed1e60fefcaa416` |
| `policy-selected.log` | `07d6796cb0232f72825f5788c23c123b4585380c9a089550d5a903dd37b5cb35` |

Each target command used the local Python executable, `-B tools/ci/toolvault_c4_acceptance.py --expected-sha f006e636958beb8e72950328ecdc611a2b7d3602 --out <case>/verdict.json --envelope <case>/envelope.json --archive <case>/0.zip ... --archive <case>/3.zip`, except the explicitly named direct JSON boundaries and output destinations. Exact argv and full diagnostics are retained in each `execution.json`. Selected diagnostic excerpts below are shortened only for table readability; no verdict or failure is omitted. IO FAILURE rows deliberately identify stale output instead of treating its old ACCEPT as the current verdict.

| ID | Case / mutation | stdout encoding | Actual exit / verdict | Diagnostic excerpt |
|---|---|---|---|---|
| 000 | `complete-valid` | utf-8 | 3 / CONTROL_PASS | problems [] |
| 001 | `claimed-real` | utf-8 | 1 / NOT_COMPLETE | INCOMPLETE: external collector authentication is not implemented or authorized (C.4-I0.2 trust boundary): a caller-supplied envelope, synthetic:false or a method string is not proof; no ACCEPT is possible from this validator |
| 002 | `linux:short-bool-warmup` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/linux: warmup must be a nonnegative integer |
| 003 | `linux:short-array-unit` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/linux: unit [] != ms |
| 004 | `linux:missing-warmup-array-unit` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/linux: unit [] != ms |
| 005 | `linux:stop-missing-warmup` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/linux: sample 60001 exceeds hard STOP 60000 ms |
| 006 | `linux:short-stop` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/linux: sample 60001 exceeds hard STOP 60000 ms |
| 007 | `linux:mixed-bad-stop` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/linux: sample 60001 exceeds hard STOP 60000 ms |
| 008 | `linux:empty-bad-warmup` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/linux: warmup must be a nonnegative integer |
| 009 | `linux:notrun-malformed-profiles` | utf-8 | 1 / FAIL | FAIL: A-01/A01-OK-01/linux: profiles [{}] != required ['FX-UI'] |
| 010 | `linux:notrun-missing-env-bad-datasets` | utf-8 | 1 / FAIL | INCOMPLETE: record #2 (workload/linux): workload runner environment missing |
| 011 | `linux:notrun-missing-env-bad-assertions` | utf-8 | 1 / FAIL | INCOMPLETE: record #2 (workload/linux): workload runner environment missing |
| 012 | `linux:notrun-missing-env-bad-privacy` | utf-8 | 1 / FAIL | INCOMPLETE: record #2 (workload/linux): workload runner environment missing |
| 013 | `linux:notrun-missing-env-bad-schedule` | utf-8 | 1 / FAIL | INCOMPLETE: record #2 (workload/linux): workload runner environment missing |
| 014 | `linux:notrun-missing-env-bad-values` | utf-8 | 1 / FAIL | INCOMPLETE: record #2 (workload/linux): workload runner environment missing |
| 015 | `linux:notrun-missing-env-bad-walk` | utf-8 | 1 / FAIL | INCOMPLETE: record #2 (workload/linux): workload runner environment missing |
| 016 | `linux:notrun-missing-env-bad-max_json_body_bytes` | utf-8 | 1 / FAIL | INCOMPLETE: record #2 (workload/linux): workload runner environment missing |
| 017 | `linux:notrun-missing-env-bad-samples` | utf-8 | 1 / FAIL | INCOMPLETE: record #2 (workload/linux): workload runner environment missing |
| 018 | `linux:notrun-missing-env-bad-warmup` | utf-8 | 1 / FAIL | INCOMPLETE: record #2 (workload/linux): workload runner environment missing |
| 019 | `linux:notrun-missing-env-bad-unit` | utf-8 | 1 / FAIL | INCOMPLETE: record #2 (workload/linux): workload runner environment missing |
| 020 | `linux:absent-env` | utf-8 | 1 / NOT_COMPLETE | INCOMPLETE: record #2 (workload/linux): workload runner environment missing |
| 021 | `linux:short-samples` | utf-8 | 1 / NOT_COMPLETE | INCOMPLETE: B-03/B03-F/linux: incomplete sample count (7 of 30) |
| 022 | `linux:missing-warmup` | utf-8 | 1 / NOT_COMPLETE | INCOMPLETE: B-03/B03-F/linux: warm-up count None != 3 |
| 023 | `linux:absent-values` | utf-8 | 1 / NOT_COMPLETE | INCOMPLETE: B-02/B02-BUILD-1/linux: missing measured values ['T1', 'T2'] |
| 024 | `linux:notrun-only-identity` | utf-8 | 1 / NOT_COMPLETE | INCOMPLETE: A-01/A01-OK-01/linux: outcome NOT_RUN |
| 025 | `linux:present-null-env` | utf-8 | 1 / FAIL | FAIL: record #2 (workload/linux): workload runner environment must be an object |
| 026 | `linux:float-walk-count` | utf-8 | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.pages must be a nonnegative integer |
| 027 | `linux:integer-walk-flag` | utf-8 | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.ordered must be a boolean |
| 028 | `linux:float-worker_exceptions` | utf-8 | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.worker_exceptions must be a nonnegative integer |
| 029 | `linux:float-open_pins_end` | utf-8 | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.open_pins_end must be a nonnegative integer |
| 030 | `linux:float-switch` | utf-8 | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.switch_after must be an array of integers |
| 031 | `linux:float-privacy-hits` | utf-8 | 1 / FAIL | FAIL: D-01/D01-FXCAN/linux: hidden canary disclosed (0.0 hits) |
| 032 | `linux:float-exit` | utf-8 | 1 / FAIL | FAIL: record #2 (workload/linux): process exit_code (process exit code) 0.0 |
| 033 | `linux:float-version` | utf-8 | 1 / FAIL | FAIL: record #2 (workload/linux): not a C.4 producer payload v3 (record/version) |
| 034 | `linux:float-warmup` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/linux: warmup must be a nonnegative integer |
| 035 | `linux:assertions-key-high` | utf-8 | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][86]['assertions'] object key 'independent-\ud800') |
| 036 | `linux:assertions-key-low` | utf-8 | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][86]['assertions'] object key 'independent-\udc00') |
| 037 | `linux:privacy-key-high` | utf-8 | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][257]['privacy']['surfaces'] object key 'independent-\ud800') |
| 038 | `linux:privacy-key-low` | utf-8 | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][257]['privacy']['surfaces'] object key 'independent-\udc00') |
| 039 | `linux:values-key-high` | utf-8 | 1 / FAIL | FAIL: envelope: archive 2.zip member c4-evidence-workload-linux.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][2]['values'] object key 'independent-\ud800') |
| 040 | `linux:values-key-low` | utf-8 | 1 / FAIL | FAIL: envelope: archive 2.zip member c4-evidence-workload-linux.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][2]['values'] object key 'independent-\udc00') |
| 041 | `linux:dynamic-value-high` | utf-8 | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+DBFF at $['results'][0]['note']['nested'][0]) |
| 042 | `linux:dynamic-value-low` | utf-8 | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+DFFF at $['results'][0]['note']['nested'][0]) |
| 043 | `linux:valid-unicode` | utf-8 | 3 / CONTROL_PASS | problems [] |
| 044 | `linux:emoji-key-diagnostic` | utf-8 | 1 / FAIL | FAIL: A-02/A02-HSWITCH/linux: unknown assertion unknown-Ж😀 |
| 045 | `linux:assertions-key-high` | cp1252 | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][86]['assertions'] object key 'independent-\ud800') |
| 046 | `linux:assertions-key-low` | cp1252 | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][86]['assertions'] object key 'independent-\udc00') |
| 047 | `linux:privacy-key-high` | cp1252 | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][257]['privacy']['surfaces'] object key 'independent-\ud800') |
| 048 | `linux:privacy-key-low` | cp1252 | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][257]['privacy']['surfaces'] object key 'independent-\udc00') |
| 049 | `linux:values-key-high` | cp1252 | 1 / FAIL | FAIL: envelope: archive 2.zip member c4-evidence-workload-linux.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][2]['values'] object key 'independent-\ud800') |
| 050 | `linux:values-key-low` | cp1252 | 1 / FAIL | FAIL: envelope: archive 2.zip member c4-evidence-workload-linux.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][2]['values'] object key 'independent-\udc00') |
| 051 | `linux:dynamic-value-high` | cp1252 | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+DBFF at $['results'][0]['note']['nested'][0]) |
| 052 | `linux:dynamic-value-low` | cp1252 | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+DFFF at $['results'][0]['note']['nested'][0]) |
| 053 | `linux:valid-unicode` | cp1252 | 3 / CONTROL_PASS | problems [] |
| 054 | `linux:emoji-key-diagnostic` | cp1252 | 1 / FAIL | FAIL: A-02/A02-HSWITCH/linux: unknown assertion unknown-Ж😀 |
| 055 | `linux:assertions-key-high` | ascii | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][86]['assertions'] object key 'independent-\ud800') |
| 056 | `linux:assertions-key-low` | ascii | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][86]['assertions'] object key 'independent-\udc00') |
| 057 | `linux:privacy-key-high` | ascii | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][257]['privacy']['surfaces'] object key 'independent-\ud800') |
| 058 | `linux:privacy-key-low` | ascii | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][257]['privacy']['surfaces'] object key 'independent-\udc00') |
| 059 | `linux:values-key-high` | ascii | 1 / FAIL | FAIL: envelope: archive 2.zip member c4-evidence-workload-linux.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][2]['values'] object key 'independent-\ud800') |
| 060 | `linux:values-key-low` | ascii | 1 / FAIL | FAIL: envelope: archive 2.zip member c4-evidence-workload-linux.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][2]['values'] object key 'independent-\udc00') |
| 061 | `linux:dynamic-value-high` | ascii | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+DBFF at $['results'][0]['note']['nested'][0]) |
| 062 | `linux:dynamic-value-low` | ascii | 1 / FAIL | FAIL: envelope: archive 0.zip member c4-evidence-fast-linux.json: malformed JSON payload (isolated Unicode surrogate U+DFFF at $['results'][0]['note']['nested'][0]) |
| 063 | `linux:valid-unicode` | ascii | 3 / CONTROL_PASS | problems [] |
| 064 | `linux:emoji-key-diagnostic` | ascii | 1 / FAIL | FAIL: A-02/A02-HSWITCH/linux: unknown assertion unknown-Ж😀 |
| 065 | `windows:short-bool-warmup` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/windows: warmup must be a nonnegative integer |
| 066 | `windows:short-array-unit` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/windows: unit [] != ms |
| 067 | `windows:missing-warmup-array-unit` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/windows: unit [] != ms |
| 068 | `windows:stop-missing-warmup` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/windows: sample 60001 exceeds hard STOP 60000 ms |
| 069 | `windows:short-stop` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/windows: sample 60001 exceeds hard STOP 60000 ms |
| 070 | `windows:mixed-bad-stop` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/windows: sample 60001 exceeds hard STOP 60000 ms |
| 071 | `windows:empty-bad-warmup` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/windows: warmup must be a nonnegative integer |
| 072 | `windows:notrun-malformed-profiles` | utf-8 | 1 / FAIL | FAIL: A-01/A01-OK-01/windows: profiles [{}] != required ['FX-UI'] |
| 073 | `windows:notrun-missing-env-bad-datasets` | utf-8 | 1 / FAIL | INCOMPLETE: record #3 (workload/windows): workload runner environment missing |
| 074 | `windows:notrun-missing-env-bad-assertions` | utf-8 | 1 / FAIL | INCOMPLETE: record #3 (workload/windows): workload runner environment missing |
| 075 | `windows:notrun-missing-env-bad-privacy` | utf-8 | 1 / FAIL | INCOMPLETE: record #3 (workload/windows): workload runner environment missing |
| 076 | `windows:notrun-missing-env-bad-schedule` | utf-8 | 1 / FAIL | INCOMPLETE: record #3 (workload/windows): workload runner environment missing |
| 077 | `windows:notrun-missing-env-bad-values` | utf-8 | 1 / FAIL | INCOMPLETE: record #3 (workload/windows): workload runner environment missing |
| 078 | `windows:notrun-missing-env-bad-walk` | utf-8 | 1 / FAIL | INCOMPLETE: record #3 (workload/windows): workload runner environment missing |
| 079 | `windows:notrun-missing-env-bad-max_json_body_bytes` | utf-8 | 1 / FAIL | INCOMPLETE: record #3 (workload/windows): workload runner environment missing |
| 080 | `windows:notrun-missing-env-bad-samples` | utf-8 | 1 / FAIL | INCOMPLETE: record #3 (workload/windows): workload runner environment missing |
| 081 | `windows:notrun-missing-env-bad-warmup` | utf-8 | 1 / FAIL | INCOMPLETE: record #3 (workload/windows): workload runner environment missing |
| 082 | `windows:notrun-missing-env-bad-unit` | utf-8 | 1 / FAIL | INCOMPLETE: record #3 (workload/windows): workload runner environment missing |
| 083 | `windows:absent-env` | utf-8 | 1 / NOT_COMPLETE | INCOMPLETE: record #3 (workload/windows): workload runner environment missing |
| 084 | `windows:short-samples` | utf-8 | 1 / NOT_COMPLETE | INCOMPLETE: B-03/B03-F/windows: incomplete sample count (7 of 30) |
| 085 | `windows:missing-warmup` | utf-8 | 1 / NOT_COMPLETE | INCOMPLETE: B-03/B03-F/windows: warm-up count None != 3 |
| 086 | `windows:absent-values` | utf-8 | 1 / NOT_COMPLETE | INCOMPLETE: B-02/B02-BUILD-1/windows: missing measured values ['T1', 'T2'] |
| 087 | `windows:notrun-only-identity` | utf-8 | 1 / NOT_COMPLETE | INCOMPLETE: A-01/A01-OK-01/windows: outcome NOT_RUN |
| 088 | `windows:present-null-env` | utf-8 | 1 / FAIL | FAIL: record #3 (workload/windows): workload runner environment must be an object |
| 089 | `windows:float-walk-count` | utf-8 | 1 / FAIL | FAIL: B-05/B05-WALK/windows.walk.pages must be a nonnegative integer |
| 090 | `windows:integer-walk-flag` | utf-8 | 1 / FAIL | FAIL: B-05/B05-WALK/windows.walk.ordered must be a boolean |
| 091 | `windows:float-worker_exceptions` | utf-8 | 1 / FAIL | FAIL: C-02/C-02/windows.schedule.worker_exceptions must be a nonnegative integer |
| 092 | `windows:float-open_pins_end` | utf-8 | 1 / FAIL | FAIL: C-02/C-02/windows.schedule.open_pins_end must be a nonnegative integer |
| 093 | `windows:float-switch` | utf-8 | 1 / FAIL | FAIL: C-02/C-02/windows.schedule.switch_after must be an array of integers |
| 094 | `windows:float-privacy-hits` | utf-8 | 1 / FAIL | FAIL: D-01/D01-FXCAN/windows: hidden canary disclosed (0.0 hits) |
| 095 | `windows:float-exit` | utf-8 | 1 / FAIL | FAIL: record #3 (workload/windows): process exit_code (process exit code) 0.0 |
| 096 | `windows:float-version` | utf-8 | 1 / FAIL | FAIL: record #3 (workload/windows): not a C.4 producer payload v3 (record/version) |
| 097 | `windows:float-warmup` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/windows: warmup must be a nonnegative integer |
| 098 | `windows:assertions-key-high` | utf-8 | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][86]['assertions'] object key 'independent-\ud800') |
| 099 | `windows:assertions-key-low` | utf-8 | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][86]['assertions'] object key 'independent-\udc00') |
| 100 | `windows:privacy-key-high` | utf-8 | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][257]['privacy']['surfaces'] object key 'independent-\ud800') |
| 101 | `windows:privacy-key-low` | utf-8 | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][257]['privacy']['surfaces'] object key 'independent-\udc00') |
| 102 | `windows:values-key-high` | utf-8 | 1 / FAIL | FAIL: envelope: archive 3.zip member c4-evidence-workload-windows.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][2]['values'] object key 'independent-\ud800') |
| 103 | `windows:values-key-low` | utf-8 | 1 / FAIL | FAIL: envelope: archive 3.zip member c4-evidence-workload-windows.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][2]['values'] object key 'independent-\udc00') |
| 104 | `windows:dynamic-value-high` | utf-8 | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+DBFF at $['results'][0]['note']['nested'][0]) |
| 105 | `windows:dynamic-value-low` | utf-8 | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+DFFF at $['results'][0]['note']['nested'][0]) |
| 106 | `windows:valid-unicode` | utf-8 | 3 / CONTROL_PASS | problems [] |
| 107 | `windows:emoji-key-diagnostic` | utf-8 | 1 / FAIL | FAIL: A-02/A02-HSWITCH/windows: unknown assertion unknown-Ж😀 |
| 108 | `windows:assertions-key-high` | cp1252 | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][86]['assertions'] object key 'independent-\ud800') |
| 109 | `windows:assertions-key-low` | cp1252 | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][86]['assertions'] object key 'independent-\udc00') |
| 110 | `windows:privacy-key-high` | cp1252 | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][257]['privacy']['surfaces'] object key 'independent-\ud800') |
| 111 | `windows:privacy-key-low` | cp1252 | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][257]['privacy']['surfaces'] object key 'independent-\udc00') |
| 112 | `windows:values-key-high` | cp1252 | 1 / FAIL | FAIL: envelope: archive 3.zip member c4-evidence-workload-windows.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][2]['values'] object key 'independent-\ud800') |
| 113 | `windows:values-key-low` | cp1252 | 1 / FAIL | FAIL: envelope: archive 3.zip member c4-evidence-workload-windows.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][2]['values'] object key 'independent-\udc00') |
| 114 | `windows:dynamic-value-high` | cp1252 | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+DBFF at $['results'][0]['note']['nested'][0]) |
| 115 | `windows:dynamic-value-low` | cp1252 | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+DFFF at $['results'][0]['note']['nested'][0]) |
| 116 | `windows:valid-unicode` | cp1252 | 3 / CONTROL_PASS | problems [] |
| 117 | `windows:emoji-key-diagnostic` | cp1252 | 1 / FAIL | FAIL: A-02/A02-HSWITCH/windows: unknown assertion unknown-Ж😀 |
| 118 | `windows:assertions-key-high` | ascii | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][86]['assertions'] object key 'independent-\ud800') |
| 119 | `windows:assertions-key-low` | ascii | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][86]['assertions'] object key 'independent-\udc00') |
| 120 | `windows:privacy-key-high` | ascii | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][257]['privacy']['surfaces'] object key 'independent-\ud800') |
| 121 | `windows:privacy-key-low` | ascii | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][257]['privacy']['surfaces'] object key 'independent-\udc00') |
| 122 | `windows:values-key-high` | ascii | 1 / FAIL | FAIL: envelope: archive 3.zip member c4-evidence-workload-windows.json: malformed JSON payload (isolated Unicode surrogate U+D800 at $['results'][2]['values'] object key 'independent-\ud800') |
| 123 | `windows:values-key-low` | ascii | 1 / FAIL | FAIL: envelope: archive 3.zip member c4-evidence-workload-windows.json: malformed JSON payload (isolated Unicode surrogate U+DC00 at $['results'][2]['values'] object key 'independent-\udc00') |
| 124 | `windows:dynamic-value-high` | ascii | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+DBFF at $['results'][0]['note']['nested'][0]) |
| 125 | `windows:dynamic-value-low` | ascii | 1 / FAIL | FAIL: envelope: archive 1.zip member c4-evidence-fast-windows.json: malformed JSON payload (isolated Unicode surrogate U+DFFF at $['results'][0]['note']['nested'][0]) |
| 126 | `windows:valid-unicode` | ascii | 3 / CONTROL_PASS | problems [] |
| 127 | `windows:emoji-key-diagnostic` | ascii | 1 / FAIL | FAIL: A-02/A02-HSWITCH/windows: unknown assertion unknown-Ж😀 |
| 128 | `windows-only-kind-unknown` | utf-8 | 1 / FAIL | FAIL: record #1 (fast/windows): constituent windows_only results[0].kind must be 'test' |
| 129 | `windows-only-kind-fixture` | utf-8 | 1 / FAIL | FAIL: record #1 (fast/windows): constituent windows_only results[0].kind must be 'test' |
| 130 | `windows-only-kind-subtest` | utf-8 | 1 / FAIL | FAIL: record #1 (fast/windows): constituent windows_only results[0].kind must be 'test' |
| 131 | `windows-only-kind-` | utf-8 | 1 / FAIL | FAIL: record #1 (fast/windows): constituent windows_only results[0].kind must be 'test' |
| 132 | `--envelope:b'{"bad\\ud800":1}'` | cp1251 | 1 / FAIL | FAIL: malformed input: MalformedInput: envelope.json: isolated Unicode surrogate U+D800 at $ object key 'bad\ud800' |
| 133 | `--envelope:b'{"bad":"\\udc00"}'` | cp1251 | 1 / FAIL | FAIL: malformed input: MalformedInput: envelope.json: isolated Unicode surrogate U+DC00 at $['bad'] |
| 134 | `--manifest:b'{"bad\\ud800":1}'` | cp1251 | 1 / FAIL | FAIL: malformed input: MalformedInput: input.json: isolated Unicode surrogate U+D800 at $ object key 'bad\ud800' |
| 135 | `--manifest:b'{"bad":"\\udc00"}'` | cp1251 | 1 / FAIL | FAIL: malformed input: MalformedInput: input.json: isolated Unicode surrogate U+DC00 at $['bad'] |
| 136 | `--thresholds:b'{"bad\\ud800":1}'` | cp1251 | 1 / FAIL | FAIL: malformed input: MalformedInput: input.json: isolated Unicode surrogate U+D800 at $ object key 'bad\ud800' |
| 137 | `--thresholds:b'{"bad":"\\udc00"}'` | cp1251 | 1 / FAIL | FAIL: malformed input: MalformedInput: input.json: isolated Unicode surrogate U+DC00 at $['bad'] |
| 138 | `--inventory:b'{"bad\\ud800":1}'` | cp1251 | 1 / FAIL | FAIL: inventory input.json invalid: input.json: isolated Unicode surrogate U+D800 at $ object key 'bad\ud800' |
| 139 | `--inventory:b'{"bad":"\\udc00"}'` | cp1251 | 1 / FAIL | FAIL: inventory input.json invalid: input.json: isolated Unicode surrogate U+DC00 at $['bad'] |
| 140 | `loose:b'{"bad\\ud800":1}'` | cp1251 | 1 / FAIL | FAIL: malformed input: MalformedInput: input.json: isolated Unicode surrogate U+D800 at $ object key 'bad\ud800' |
| 141 | `loose:b'{"bad":"\\udc00"}'` | cp1251 | 1 / FAIL | FAIL: malformed input: MalformedInput: input.json: isolated Unicode surrogate U+DC00 at $['bad'] |
| 142 | `output-absent-parent` | ascii | 1 / OUTPUT I/O FAILURE; old file unchanged | TOOLVAULT C.4 OUTPUT I/O FAILURE: JSON verdict was not written: FileNotFoundError: [Errno 2] No such file or directory: 'C:\\Users\\vladek\\Documents\\ChatGPT\\MAYA\\toolvault-c4-i0-2-3-a1-evidence\\cases\\142\\missing-parent\\... |
| 143 | `output-directory` | ascii | 1 / OUTPUT I/O FAILURE; old file unchanged | TOOLVAULT C.4 OUTPUT I/O FAILURE: JSON verdict was not written: PermissionError: [WinError 5] Access is denied: 'C:\\Users\\vladek\\Documents\\ChatGPT\\MAYA\\toolvault-c4-i0-2-3-a1-evidence\\cases\\.c4-verdict-b2um4o9e' -> 'C:\... |
| 144 | `output-readonly` | ascii | 1 / OUTPUT I/O FAILURE; old file unchanged | TOOLVAULT C.4 OUTPUT I/O FAILURE: JSON verdict was not written: PermissionError: [WinError 5] Access is denied: 'C:\\Users\\vladek\\Documents\\ChatGPT\\MAYA\\toolvault-c4-i0-2-3-a1-evidence\\cases\\144\\.c4-verdict-ykcvxc6i' ->... |
| 145 | `linux:exact-equivalent-walk-pages` | utf-8 | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.pages must be a nonnegative integer |
| 146 | `linux:exact-equivalent-walk-ids` | utf-8 | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.ids must be a nonnegative integer |
| 147 | `linux:exact-equivalent-walk-unique_ids` | utf-8 | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.unique_ids must be a nonnegative integer |
| 148 | `linux:exact-equivalent-walk-ordered` | utf-8 | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.ordered must be a boolean |
| 149 | `linux:exact-equivalent-walk-terminal` | utf-8 | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.terminal must be a boolean |
| 150 | `linux:exact-equivalent-walk-revision_stable` | utf-8 | 1 / FAIL | FAIL: B-05/B05-WALK/linux.walk.revision_stable must be a boolean |
| 151 | `linux:exact-equivalent-switches` | utf-8 | 1 / FAIL | FAIL: C-02/C-02/linux.schedule.switch_after must be an array of integers |
| 152 | `linux:fast-version-float` | utf-8 | 1 / FAIL | FAIL: record #0 (fast/linux): not a C.4 producer payload v3 (record/version) |
| 153 | `linux:fast-manifest_version-float` | utf-8 | 1 / FAIL | FAIL: record #0 (fast/linux).manifest_version must be a nonnegative integer |
| 154 | `linux:fast-thresholds_version-float` | utf-8 | 1 / FAIL | FAIL: record #0 (fast/linux).thresholds_version must be a nonnegative integer |
| 155 | `linux:coherent-unknown-outcome` | utf-8 | 1 / FAIL | FAIL: record #0 (fast/linux): constituent suite results[0].outcome is not an approved raw gate outcome |
| 156 | `linux:scalar-missing-unit-stop` | utf-8 | 1 / FAIL | FAIL: B-02/B02-BUILD-1/linux: T1 1801 exceeds hard STOP 1800 |
| 157 | `linux:scalar-missing-value-bad-unit` | utf-8 | 1 / FAIL | FAIL: B-02/B02-BUILD-1/linux: T1 has unknown keys []; missing keys ['value'] |
| 158 | `linux:scalar-missing-unit-bad-value` | utf-8 | 1 / FAIL | FAIL: B-02/B02-BUILD-1/linux: T1 has unknown keys []; missing keys ['unit'] |
| 159 | `linux:scalar-extra-key-stop` | utf-8 | 1 / FAIL | FAIL: B-02/B02-BUILD-1/linux: T1 1801 exceeds hard STOP 1800 |
| 160 | `linux:ordinary-limit-missing-warmup` | utf-8 | 1 / NOT_COMPLETE | INCOMPLETE: B-03/B03-F/linux: warm-up count None != 3 |
| 161 | `linux:blocked-stop` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/linux: sample 60001 exceeds hard STOP 60000 ms |
| 162 | `windows:exact-equivalent-walk-pages` | utf-8 | 1 / FAIL | FAIL: B-05/B05-WALK/windows.walk.pages must be a nonnegative integer |
| 163 | `windows:exact-equivalent-walk-ids` | utf-8 | 1 / FAIL | FAIL: B-05/B05-WALK/windows.walk.ids must be a nonnegative integer |
| 164 | `windows:exact-equivalent-walk-unique_ids` | utf-8 | 1 / FAIL | FAIL: B-05/B05-WALK/windows.walk.unique_ids must be a nonnegative integer |
| 165 | `windows:exact-equivalent-walk-ordered` | utf-8 | 1 / FAIL | FAIL: B-05/B05-WALK/windows.walk.ordered must be a boolean |
| 166 | `windows:exact-equivalent-walk-terminal` | utf-8 | 1 / FAIL | FAIL: B-05/B05-WALK/windows.walk.terminal must be a boolean |
| 167 | `windows:exact-equivalent-walk-revision_stable` | utf-8 | 1 / FAIL | FAIL: B-05/B05-WALK/windows.walk.revision_stable must be a boolean |
| 168 | `windows:exact-equivalent-switches` | utf-8 | 1 / FAIL | FAIL: C-02/C-02/windows.schedule.switch_after must be an array of integers |
| 169 | `windows:fast-version-float` | utf-8 | 1 / FAIL | FAIL: record #1 (fast/windows): not a C.4 producer payload v3 (record/version) |
| 170 | `windows:fast-manifest_version-float` | utf-8 | 1 / FAIL | FAIL: record #1 (fast/windows).manifest_version must be a nonnegative integer |
| 171 | `windows:fast-thresholds_version-float` | utf-8 | 1 / FAIL | FAIL: record #1 (fast/windows).thresholds_version must be a nonnegative integer |
| 172 | `windows:coherent-unknown-outcome` | utf-8 | 1 / FAIL | FAIL: record #1 (fast/windows): constituent suite results[0].outcome is not an approved raw gate outcome |
| 173 | `windows:scalar-missing-unit-stop` | utf-8 | 1 / FAIL | FAIL: B-02/B02-BUILD-1/windows: T1 1801 exceeds hard STOP 1800 |
| 174 | `windows:scalar-missing-value-bad-unit` | utf-8 | 1 / FAIL | FAIL: B-02/B02-BUILD-1/windows: T1 has unknown keys []; missing keys ['value'] |
| 175 | `windows:scalar-missing-unit-bad-value` | utf-8 | 1 / FAIL | FAIL: B-02/B02-BUILD-1/windows: T1 has unknown keys []; missing keys ['unit'] |
| 176 | `windows:scalar-extra-key-stop` | utf-8 | 1 / FAIL | FAIL: B-02/B02-BUILD-1/windows: T1 1801 exceeds hard STOP 1800 |
| 177 | `windows:ordinary-limit-missing-warmup` | utf-8 | 1 / NOT_COMPLETE | INCOMPLETE: B-03/B03-F/windows: warm-up count None != 3 |
| 178 | `windows:blocked-stop` | utf-8 | 1 / FAIL | FAIL: B-03/B03-F/windows: sample 60001 exceeds hard STOP 60000 ms |
| 179 | `strict-boundary-extra-b'{"bad":"\\udc00\\ud800"}'` | ascii | 1 / FAIL | FAIL: malformed input: MalformedInput: envelope.json: isolated Unicode surrogate U+DC00 at $['bad'] |
| 180 | `strict-boundary-extra-b'{"bad":"\\ud800x\\udc00"}'` | ascii | 1 / FAIL | FAIL: malformed input: MalformedInput: envelope.json: isolated Unicode surrogate U+D800 at $['bad'] |
| 181 | `strict-boundary-extra-b'{"bad":"\xed\xa0\x80"}'` | ascii | 1 / FAIL | FAIL: malformed input: MalformedInput: envelope.json: malformed JSON ('utf-8' codec can't decode byte 0xed in position 8: invalid continuation byte) |
| 182 | `strict-boundary-extra-b'{"bad":NaN}'` | ascii | 1 / FAIL | FAIL: malformed input: MalformedInput: envelope.json: non-standard JSON constant NaN |
| 183 | `strict-boundary-extra-b'{"bad":1,"bad":2}'` | ascii | 1 / FAIL | FAIL: malformed input: MalformedInput: envelope.json: duplicate JSON key 'bad' |
| 184 | `hosted-constituents-synthetic-carrier` | utf-8 | 3 / CONTROL_PASS | problems [] |

**Final independent verdict: ACCEPT — scoped I0.2.3 findings closed. No external runtime ACCEPT, production-readiness approval or next-stage authorization is granted. STOP FOR FRIDAY REVIEW.**
