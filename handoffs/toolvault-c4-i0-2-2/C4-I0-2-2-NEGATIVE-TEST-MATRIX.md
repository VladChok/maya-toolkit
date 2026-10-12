# C4-I0-2-2 — Negative-Test Matrix

Implementation: `ba7646bd23c26cb49ee1161d6c2d35de12657f82`; baseline: `8fc6f6f88b10061a27465f9d580d96888ffc6d85`.

## Oracle and serialization

Expected domains/verdicts are declared in test code and the approved manifest/threshold contract. The validator result is never used as the expected-result oracle. Positive scaffolds compute producer summaries from raw rows, but all negative exit/verdict expectations are fixed independently. Every grid case constructs serialized JSON, rehashes an actual ZIP/member envelope, invokes a separate real CLI process, compares process exit and JSON verdict, requires a field diagnostic and verifies replacement of a stale ACCEPT output. Equivalent floats replace integer counters; 0/1 replaces boolean flags. Non-finite and duplicate-key controls use actual malformed JSON bytes.

## Complete final grid

| Scope | CLI cases |
|---|---:|
| payload | 5395 |
| envelope | 262 |
| inventory | 87 |

| Substitution | CLI cases |
|---|---:|
| null | 827 |
| boolean | 792 |
| float | 820 |
| integer | 605 |
| string | 427 |
| array | 798 |
| object | 686 |
| missing | 779 |
| unknown_string | 2 |
| not_run_string | 2 |
| empty_string | 2 |
| unknown_kind | 1 |
| fixture_kind | 1 |
| subtest_kind | 1 |
| empty_kind | 1 |

**5,744 cases: 5,710 FAIL / 1 and 34 NOT_COMPLETE / 1. No CONTROL_PASS negative case, no unexpected generic exception, no stale output.** The 34 missing-data cases preserve the documented absence policy; they are not failed malformed-present controls.

The grid covers 827 representative paths. The final ten cases replace all 32 Windows-only kinds with unknown/fixture/subtest/empty strings, or replace a full-suite outcome with unknown/empty/NOT_RUN while recomputing its reported counters. These expose value-domain bypasses that a wrong-type-only grid would miss.

## Paired pinned-baseline replay

Fresh actual ZIPs and CLI subprocesses were retained on both baseline and implementation. All 22 implementation probes give FAIL / 1 with the designated diagnostic. Baseline gives 21 false CONTROL_PASS / 3 and one malformed environment NOT_COMPLETE / 1. No product workload or performance measurement is involved.

| Case | Baseline | Implementation | Diagnostic field |
|---|---|---|---|
| windows_kind_unknown | CONTROL_PASS / 3 | FAIL / 1 | kind |
| windows_kind_fixture | CONTROL_PASS / 3 | FAIL / 1 | kind |
| windows_kind_subtest | CONTROL_PASS / 3 | FAIL / 1 | kind |
| windows_kind_empty | CONTROL_PASS / 3 | FAIL / 1 | kind |
| walk_float_pages | CONTROL_PASS / 3 | FAIL / 1 | pages |
| walk_float_ids | CONTROL_PASS / 3 | FAIL / 1 | ids |
| walk_float_unique_ids | CONTROL_PASS / 3 | FAIL / 1 | unique_ids |
| walk_int_ordered | CONTROL_PASS / 3 | FAIL / 1 | ordered |
| walk_int_terminal | CONTROL_PASS / 3 | FAIL / 1 | terminal |
| walk_int_revision_stable | CONTROL_PASS / 3 | FAIL / 1 | revision_stable |
| schedule_float_worker_exceptions | CONTROL_PASS / 3 | FAIL / 1 | worker_exceptions |
| schedule_float_open_pins_end | CONTROL_PASS / 3 | FAIL / 1 | open_pins_end |
| schedule_float_switch_after | CONTROL_PASS / 3 | FAIL / 1 | switch_after |
| privacy_float_hits | CONTROL_PASS / 3 | FAIL / 1 | hits |
| payload_float_version | CONTROL_PASS / 3 | FAIL / 1 | version |
| payload_float_manifest_version | CONTROL_PASS / 3 | FAIL / 1 | version |
| payload_float_thresholds_version | CONTROL_PASS / 3 | FAIL / 1 | version |
| process_float_exit_code | CONTROL_PASS / 3 | FAIL / 1 | exit_code |
| warmup_float | CONTROL_PASS / 3 | FAIL / 1 | warmup |
| environment_null | NOT_COMPLETE / 1 | FAIL / 1 | environment |
| suite_unknown_linux | CONTROL_PASS / 3 | FAIL / 1 | outcome |
| suite_unknown_windows | CONTROL_PASS / 3 | FAIL / 1 | outcome |

## Complementary controls

- Three additional required schema-only metadata omissions (workflow/event/job name) gave FAIL / 1 with field diagnostics and fresh output on the published SHA; their scalar domains remain questions for Friday.
- Six explicit malformed envelope roots (null, bool, int, float, string, array), without archives, now give FAIL. A genuinely absent envelope with archives also gives FAIL binding diagnostics; absence without archives remains NOT_COMPLETE.
- Valid integer samples and float-valued number metrics give CONTROL_PASS / 3; byte metrics and counts remain strict integers.
- Complete synthetic baseline gives CONTROL_PASS / 3; claimed-real envelope gives NOT_COMPLETE / 1. Runtime ACCEPT remains unavailable.
- Prior raw ZIP name/NUL/header/duplicate/extra/path controls and all historical 36 policy identities remain present.
- Previously downloaded legitimate Linux/Windows producer constituents, inserted unchanged into a synthetic aggregate, give CONTROL_PASS / 3. The current first-attempt CI producer constituents were also verified unchanged through a separate actual aggregate CLI control. This proves shape compatibility only; remaining workload/JS data and the envelope are synthetic.

## First attempts and failed evidence

| Attempt | Preserved outcome |
|---|---|
| Initial reduced generator | 2,359 CLI probes; one test failed with 11 subtest failures: five wrong missing-constituent expectations and six malformed-member AttributeError diagnostics. Both causes were corrected. Original log retained. |
| Expanded run interrupted by environment failure | 2,387 JSON/ZIP/results persisted before interruption. None had an exit/verdict mismatch. The PowerShell-buffered test stream was zero bytes when interrupted; no completed-suite claim is made. |
| First complete revised generator | 36 tests, 279.313 s, 220 diagnostic-spelling failures. All 5,734 exits/verdicts matched; no generic exceptions. ZIP/ledger/log retained. |
| Explicit null-envelope revision | 36 tests, 271.807 s, one old null-as-absence diagnostic expectation failed. All 5,744 grid cases matched exit/verdict/diagnostic rules. ZIP/ledger/log retained. |
| Final focused suite | 36 tests, 276.173 s, PASS. All 5,744 grid cases passed their independent assertions. ZIP/ledger/log retained. |

No earlier failed attempt was overwritten or rerun as CI attempt 2. Code/test corrections produced new development runs with distinct evidence destinations. No retry/quarantine or accepted-failure exception was introduced.

The final raw input ZIP is retained locally with its ledger and SHA-256 inventory. The roughly 198 MB bundles are not committed to source/review branches. The local evidence snapshot includes compact result ledgers, failure logs and paired-replay summaries; the published implementation includes the reproducible harness; the CI links supply first-attempt hosted gate records/logs. The local full archive is available to the workspace owner.

See `C4-I0-2-2-FIELD-DOMAIN-MATRIX.md` for every path, type, allowed value, absence rule, checker, coverage and open contract-format question. STOP FOR FRIDAY REVIEW.
