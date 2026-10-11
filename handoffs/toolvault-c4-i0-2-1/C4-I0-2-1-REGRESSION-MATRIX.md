# C4-I0-2-1 — Regression Matrix

**Implementation:** `8fc6f6f88b10061a27465f9d580d96888ffc6d85`  
**Reference:** [independent review `554f2021`](https://github.com/VladChok/maya-toolkit/blob/554f20210f93331e4df1b7c76dd4eb98ad96826d/handoffs/toolvault-c4-i0-2-a1/C4-I0-2-INDEPENDENT-ACCEPTANCE.md).  
**Role:** implementation verification; independent closure remains pending.

## Required counterexamples

Every negative below was submitted to the actual `toolvault_c4_acceptance.py` CLI in a fresh subprocess, using real ZIP files and a matching envelope. Payload/archive hashes were recomputed after mutations so that unrelated hash failure could not hide the target defect. Before invocation the output file contained a stale ACCEPT, which the CLI had to overwrite.

Local replay used Python 3.12.14 on Windows, evaluating both Linux and Windows record profiles. The same required test methods execute under Python 3.13 in the hosted Linux and Windows suites.

| Required case | Concrete input | Tested profiles | Result / diagnostic |
|---|---|---|---|
| Malformed EOL array | `eol=["w/lf"]` | Linux + Windows | **FAIL / 1**; `EOL/text attributes wrong: eol must be…` |
| Numeric SHA | Both catalog `worktree_sha256` and `blob_sha256` equal `int("1"*64)` | Linux + Windows | **FAIL / 1**; `worktree_sha256/blob_sha256 must be 64-character lowercase hex strings` |
| Contradictory EOL | `i/crlf w/crlf not-w/lf` | Linux + Windows | **FAIL / 1**; field-specific EOL diagnostic |
| Invalid environment scalar | Every applicable nested gate `environment.machine=[]` | Linux + Windows | **FAIL / 1**; each affected constituent names `environment.machine` |
| Negative duration | First suite row `seconds=-1` | Linux + Windows | **FAIL / 1**; `results[0].seconds must be finite, numeric, nonnegative and not boolean` |
| Float test count | Linux suite `tests_run=341.0`; Windows-only `tests_run=32.0` | Linux + Windows | **FAIL / 1**; `tests_run must be a nonnegative integer (not bool or float)` |
| Boolean run attempt | Every envelope run/job `run_attempt=true` | Envelope covering both OSes | **FAIL / 1**; `run_attempt must be an integer equal to 1` |
| NUL-bearing raw ZIP name | Both ZIP headers contain `c4-evidence-fast-{os}.json\0AIL`; envelope declares the unsuffixed name | Linux + Windows | **FAIL / 1**; `raw member path contains forbidden controls/non-ASCII` |

The NUL control is constructed from a member ending in `TAIL`, replacing that four-byte suffix in the local and central headers with `\0AIL`. This reproduces the reviewed ambiguity without relying on a ZIP writer that sanitizes the name on creation. The ZIP is rehashed; member data, digest and byte count remain intact. No extraction is performed.

The rejected archive leaves its fast record unavailable. Additional missing-slot diagnostics are therefore expected; the explicit path FAIL remains decisive and the final verdict is FAIL, not NOT_COMPLETE.

## Expanded committed coverage

All additions live under existing required v5 IDs; no existing test method or assertion was removed.

| Existing required test method | Added CLI coverage |
|---|---|
| `ValidatorCliTests.test_cli_i02_constituent_type_controls` | Every gate-environment scalar, suite/Windows-only duration negative/bool/string/NaN/±Infinity, integer tests_run/outcome/inventory/skipped-by-kind/partition counters, HTTP and JS counters, workload environment strings and positive integers |
| `ValidatorCliTests.test_cli_i02_fixture_identity_controls` | Both fixture paths and both OS records; integer/bool/list/newline digests, EOL array/contradictory/duplicate/unknown tokens, exact equal-integer-hash counterexample |
| `ValidatorCliTests.test_cli_attestation_controls` | Run-only, job-only and combined attempts using true/false/1.0/"1"; raw ZIP C0/DEL controls, non-ASCII, duplicate/extra/directory/parent/wrong path, local-vs-central header mismatch; both fast OS archives |

Source: [tests/test_toolvault_c4_acceptance_policy.py:850](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tests/test_toolvault_c4_acceptance_policy.py#L850-L917), [tests/test_toolvault_c4_acceptance_policy.py:1046](https://github.com/VladChok/maya-toolkit/blob/8fc6f6f88b10061a27465f9d580d96888ffc6d85/tests/test_toolvault_c4_acceptance_policy.py#L1046-L1197). Existing controls for missing/null constituents, identity substitution, raw outcomes, approval/version checks, strict JSON, measurements, workload completeness and the external trust boundary remain in the same full policy module.

Positive compatibility controls preserve:

- The original synthetic baseline: **CONTROL_PASS / 3**, no problems.
- Full Git producer EOL text `i/lf    w/lf    attr/-text`, plus `worktree_clean=false` and `core.autocrlf="(unset)"`: **CONTROL_PASS / 3**.
- Claimed-real complete envelope: **NOT_COMPLETE / 1**, explicit external collector authentication diagnostic.
- Missing evidence remains NOT_COMPLETE where specified; malformed present evidence is FAIL.

## Executed local verification

```text
python -B -m unittest tests.test_toolvault_c4_acceptance_policy -v
Ran 36 tests in 66.633s
OK

python -B tools/ci/toolvault_ci_gate.py inventory-diff --out <evidence-path>
PASS; discovered=341; missing=[]; added=[]
```

All acceptance-policy and existing validator regression methods ran. The 36-test policy run succeeded on its first local execution; there was no failing CI attempt hidden behind a local repair.

A separate replay at the committed implementation SHA executed **18 CLI cases**: 16 malformed cases (the table above expanded across profiles, plus float run_attempt), one valid synthetic baseline and one claimed-real envelope. All had the expected exit and JSON verdict. The 16 malformed cases all returned FAIL / 1.

## Compatibility with downloaded producer structures

The strengthened `_check_constituents` was run over the exact JSON bytes previously downloaded from successful I0.2 CI run **38178603774**:

| OS | Artifact ID | Record HEAD | New validator problems |
|---|---:|---|---|
| Linux | 11717047390 | `3c0b5825cb2180f529cd1c920a397e71fd83192c` | [] |
| Windows | 11717261965 | `3c0b5825cb2180f529cd1c920a397e71fd83192c` | [] |

Those JSON objects were not rewritten. The W3 artifacts have no structured JS JSON; their 46/46 JS summary was reconstructed from the previously verified job log and clearly treated as compatibility input. This is a constituent-structure check, not a C.4 acceptance or an authenticated collector.

Hosted complete-suite, HTTP/fixture/JS/Windows-only results are recorded separately in [CI evidence](C4-I0-2-1-CI-EVIDENCE.md).

**READY_FOR_INDEPENDENT_REVIEW only after the accompanying CI evidence is considered. STOP FOR FRIDAY REVIEW.**
