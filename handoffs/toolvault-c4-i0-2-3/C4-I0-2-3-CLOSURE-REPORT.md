# C4-I0-2-3 — Closure Report

**Developer status: READY_FOR_INDEPENDENT_REVIEW.**

Implementation: [`f006e636958beb8e72950328ecdc611a2b7d3602`](https://github.com/VladChok/maya-toolkit/commit/f006e636958beb8e72950328ecdc611a2b7d3602). Sole parent: `ba7646bd23c26cb49ee1161d6c2d35de12657f82`. Independent FAIL review: `cbe7f9d6b931727528202ba5a49ab568f7bfdce5`.

Implementation branch: `codex/toolvault-c4-i0-2-3-output-precedence`. Separate reports: `codex/toolvault-c4-i0-2-3-review`, `handoffs/toolvault-c4-i0-2-3/`. First CI: [38195807693, attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38195807693/attempts/1).

| Finding | Correction | Evidence / disposition |
|---|---|---|
| C4-I0.2.2-A1-01 / P2 | Reject isolated decoded surrogates in keys/values; serialize before file opening, atomically replace verdict; encoding-safe stdout/stderr; distinct output I/O failure | Unicode regression report: 60 controls/interpreter, Python 3.12.14 + 3.13.15, both profiles/encodings; baseline crashes reproduced. Implemented; independent review pending |
| C4-I0.2.2-A1-02 / P3 | Present-field/domain checks and hard STOP run independently of incomplete counts/warmup/outcome; non-PASS present conditional families validated | Precedence matrix: 66 compound controls/interpreter, all expected verdicts/diagnostics; required five patterns × both profiles reproduced. Implemented; independent review pending |

Complete synthetic evidence remains CONTROL_PASS / 3. Well-typed incomplete evidence remains NOT_COMPLETE / 1; malformed-present or proven STOP evidence is FAIL / 1. Runtime ACCEPT remains unreachable. Ordinary sampled statistic thresholds retain complete timed/warmup/unit prerequisites; no samples or values are invented. All earlier contract/domain controls remain intact.

The source diff contains exactly three validator/test files, +343/-44. The 832 slots, 341 frozen IDs, 15 threshold pairs, exact Linux/Windows skip rules and all historical contract blobs are unchanged. Product/UI/Graphite/Registry/B10/main/PR #2 and collectors remain untouched. No retries or quarantine.

Five deliverables:

1. [Closure report](C4-I0-2-3-CLOSURE-REPORT.md)
2. [Unicode regression](C4-I0-2-3-UNICODE-REGRESSION.md)
3. [Precedence and updated 827-path field-domain matrix](C4-I0-2-3-PRECEDENCE-MATRIX.md)
4. [CI evidence](C4-I0-2-3-CI-EVIDENCE.md)
5. [Contract delta](C4-I0-2-3-CONTRACT-DELTA.md)

From a clean checkout of `f006e636958beb8e72950328ecdc611a2b7d3602` (no server, browser, collector or workload required for these controls):

```powershell
python -B -m tests.toolvault_c4_output_precedence --sha f006e636958beb8e72950328ecdc611a2b7d3602 --group all --evidence <NEW-EMPTY-DIRECTORY>
python -B -m unittest tests.test_toolvault_c4_acceptance_policy.ValidatorCliTests.test_cli_exit_codes tests.test_toolvault_c4_acceptance_policy.ValidatorCliTests.test_cli_task_e_numeric_controls -v
python -B -m unittest tests.test_toolvault_c4_acceptance_policy -v
```

Use each Python interpreter explicitly to compare 3.12 and 3.13. The standalone command records envelope/member ZIP bytes, fresh verdict bytes, exit code, decoded stdout/stderr and per-case expectations; its directory must not already exist. Frozen valid suite/OS bindings are held separately from mutations; all member/ZIP hashes and byte lengths are recomputed. Expected verdicts and diagnostic tokens are test-owned. ZIP entries use a fixed timestamp. Evidence profiles named Linux/Windows in local runs do not claim two local operating systems.

Raw input ZIPs, parsed result ledgers, original logs and actual hosted artifact ZIPs are retained locally under `C:\Users\vladek\Documents\ChatGPT\MAYA\toolvault-c4-i0-2-3-evidence`. They are not in the report branch. This branch publishes exactly the five requested Markdown reports. Hosted artifacts remain available through the original CI run.

**READY_FOR_INDEPENDENT_REVIEW. No self-awarded ACCEPT. STOP FOR FRIDAY REVIEW.**
