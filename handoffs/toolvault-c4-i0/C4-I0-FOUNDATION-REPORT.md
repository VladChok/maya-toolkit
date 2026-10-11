# TOOLVAULT C.4-I0 — Acceptance Foundation Report

**Status:**

- I0 implemented: manifest, threshold contract, aggregate validator, small-fixture support, inventory v3.
- **Fast CI on the final I0 HEAD: attempt 1 FAIL (Windows, B10), attempt 2 SUCCESS (Linux and Windows).**
- **No C.4 acceptance claim.** No workload was generated or run. NO MERGE, MAIN HOLD, PR #2 DRAFT.
- STOP FOR FRIDAY REVIEW.

| Ref | Value |
| --- | --- |
| Baseline | `705020b2f090e4579eaa608542538298a654b1e5` |
| Approved design | `12f364b71aa4e9b094722460a837a8d55c6bf3fe` (C.4-D0.1b) |
| Implementation | `codex/toolvault-c4-i0-foundation` @ **`8a04d2102183dbdf20da8e811ef142478658b551`**, one commit on `705020b` |
| CI run | [#38168464063](https://github.com/VladChok/maya-toolkit/actions/runs/38168464063): attempt 1 **failure**, attempt 2 **success** |
| This report | `review/toolvault-c4-i0-report`, branched from `8a04d21`. It adds only `handoffs/toolvault-c4-i0/`. |

## 1. Diff vs `705020b`: exactly the allowed write-set

| File | Δ | Content |
| --- | --- | --- |
| `tools/ci/toolvault_c4_manifest.v1.json` | +4,329 (new) | Mandatory manifest |
| `tools/ci/toolvault_c4_thresholds.v1.json` | +355 (new) | Threshold contract v1 |
| `tools/ci/toolvault_c4_acceptance.py` | +292 (new) | Aggregate validator and CLI |
| `tests/toolvault_c4_support.py` | +538 (new) | Support module; not a test module |
| `tests/test_toolvault_c4_support_selfcheck.py` | +240 (new) | 13 self-checks |
| `tests/test_toolvault_c4_acceptance_policy.py` | +276 (new) | 18 validator, manifest and threshold tests |
| `tools/ci/toolvault_required_tests.v3.json` | +386 (new) | Inventory v3 |
| `tools/ci/toolvault_ci_gate.py` | +3 / −2 | `DEFAULT_INVENTORY` → v3, plus the matching docstring phrase. No policy logic changed. |
| `tests/test_toolvault_ci_gate_policy.py` | +10 / −4 | Version and count assertions only (v3, 314, previous = v2 digest, v2 preserved) |
| `.github/workflows/toolvault-ci.yml` | +1 | Branch trigger |

**Unchanged** (verified with `git diff`):

- `toolvault/` (product, UI, schema, fixtures);
- `tests/test_toolvault_registry_browser.py` (B10);
- inventories v1 and v2.

## 2. Manifest integrity (`toolvault_c4_manifest.v1.json`)

**Content:**

| Item | Value |
| --- | --- |
| Scenarios | **61**: 48 mandatory (37 fast, 11 workload) and 13 diagnostic (`suite=diagnostic`, `kind=diagnostic`) |
| Mandatory records | **826** scenario × subcase × OS, with digest `mandatory_records_sha256` |
| Vector subcases per OS | **329** subcase IDs (not HTTP requests): A-05 75 · A-06 7 · A-01 86 · A-07 9 · A-09 (Table S) 36 · D-03 44 · D-06 58 · D-07 14 |
| D-05 | `satisfied_by: A-09`: one record set, no duplicates |
| OS-specific subcases | `C-09b-L` is Linux only, `C-09b-W` Windows only; every other subcase runs on both |
| Evidence classes | Fixed per scenario, for example C-07 and C-08 accept only `H-REAL` |

**Profiles:**

| Profile | Status | Unit | Rows |
| --- | --- | --- | ---: |
| FULL-A | mandatory | `tool_family` rows | 200,003 |
| FULL-B | mandatory | `tool_family` rows | 198,489 |
| FULL-A2, FULL-B2 | mandatory | `tool_family` rows | (same content as A / B) |
| W-OBS-25K | mandatory | intake observations | 24,753 |
| W-OBS-B | mandatory | intake observations | — |
| LEAN | diagnostic | `tool_family` rows | 75,005 |

Each profile carries a `recipe_sha256`: the canonical hash of its frozen recipe specification.

**Hashes:**

| File | File SHA-256 | Canonical SHA-256 |
| --- | --- | --- |
| Manifest | `contracts-integrity.json` | `af275dbdc624cc41d80ea6fe4471524c925a2468c9e4cdd0d75fce11992429da` |

`generators/gen_c4_contracts.py` regenerates both JSON files **byte-identically** from the design.

## 3. Threshold contract (`toolvault_c4_thresholds.v1.json`)

**Approval:** `APPROVED`, by FRIDAY, authority C.4-I0, version 1. These are prospective targets, not measured results; numbers may not change after measurement.

| Metric | Linux | Windows | Kind |
| --- | ---: | ---: | --- |
| T1 build | 120 s | 180 s | target |
| T2 file size | 96 MiB | 96 MiB | target |
| T3-F | p95 1,500 ms | 2,500 ms | target |
| T3-R | p95 3,000 ms | 4,500 ms | target |
| T4 | p95 2,000 ms | 3,000 ms | target |
| T5 | p95 2,500 ms | 3,500 ms | target |
| T6 | p95 2,000 ms | 3,000 ms | target |
| T7 walk | 600 s | 900 s | target |
| T8 RSS | 512 MiB | 512 MiB | target |
| **T9** | 262,144 B | 262,144 B | **existing product bound** |
| T10 ingest | 180 s | 240 s | target |
| T10-RB rollback | 180 s | 240 s | target |
| T11 control | 64 MiB | 64 MiB | target |
| T12a first page | max 5,000 ms | 7,000 ms | target |
| T12b Load next at 600 | max 3,000 ms | 5,000 ms | target |

**Also in the contract:**

- Statistics: p95 = 29th of 30 samples, with 3 warm-ups excluded; `max` over 10 trials.
- Runner class: GitHub-hosted standard private runners; the hardware fields to record; approval bound to that class.
- STOP limits and budgets from design §8.3 and §8.

T12 is stored as **T12a/T12b** (design (a)/(b)); the numbers are unchanged. `test_threshold_contract_matches_design_and_approval` compares every number with an independent copy of design §5.1.

## 4. Aggregate validator (`toolvault_c4_acceptance.py`)

**Possible verdicts:** ACCEPT, NOT_COMPLETE, BLOCKED, FAIL. Exit 0 **only** for ACCEPT.

**What it checks:**

- **Contracts:** manifest and threshold integrity, including the 329 vector count, the record digest and recipe hashes.
- **Every evidence record:** identity, source SHA = `--expected-sha`, manifest and threshold hashes and versions, artifact provenance, exit code and hidden assertion failures.
- **Fast gate summary:** inventory v3, and skips exactly 32 (Linux) or 0 (Windows), all of leaf kind.
- **Workload recipe hashes.**
- **Coverage:** exactly one fast and one workload record per OS; every mandatory subcase exactly once with PASS and an allowed evidence class.
- **Measurements:** sample counts and units; **statistics recomputed** against the threshold of that OS; T9 body sizes; complete B-05 walks; C-02F record counts; privacy coverage and hits.

**Controls through the real CLI** (`controls/controls-summary.json`; also asserted by the committed tests):

| # | Control | Exit | Verdict |
| --- | --- | ---: | --- |
| 00 | Positive synthetic complete set | 0 | **ACCEPT** |
| 01 | Fast records only | 1 | NOT_COMPLETE |
| 02 | Missing workload (Windows) | 1 | NOT_COMPLETE |
| 03 | Missing subcase (V-67c) | 1 | NOT_COMPLETE |
| 04 | Duplicate subcase (A06-R2) | 1 | FAIL |
| 05 | Wrong SHA | 1 | FAIL |
| 06 | Wrong recipe hash | 1 | FAIL |
| 07 | Unapproved (PROPOSED) thresholds | 1 | NOT_COMPLETE |
| 08 | 29 of 30 samples | 1 | NOT_COMPLETE |
| 09 | Unauthorized SKIP | 1 | FAIL |
| 10 | Missing OS | 1 | NOT_COMPLETE |
| 11 | Zero privacy coverage | 1 | FAIL |
| 12 | Partial walk (249 pages) | 1 | FAIL |
| 13 | Diagnostic substituted (C-11X for C-11) | 1 | FAIL |
| 14 | FAIL result behind exit 0 | 1 | FAIL |

The committed tests add these controls:

- a threshold exceeded (T12a at 7,001 ms on Windows) → FAIL;
- a wrong evidence class → FAIL;
- a BLOCKED outcome → BLOCKED;
- a gate fixture SKIP → FAIL;
- a mandatory subcase moved into a diagnostic record → NOT_COMPLETE;
- CLI exit codes.

## 5. Small-fixture support (`tests/toolvault_c4_support.py`)

| Component | Content |
| --- | --- |
| Recipes | FX-UI (300 families, 30/31-package and 100-evidence families, Unicode ties); GEN-B (B: −10 families, 100 renamed, `[gB]`); FX-BOUND. All deterministic, with `recipe_sha256`. **No FULL, LEAN or W-OBS data is generated.** |
| Oracle | Expected catalog, categories, detail and evidence computed from the recipe records only. Self-checked against the real Registry projection: all pages at limits 1, 30 and 100; name and category sort; Unicode query; category filter; detail; evidence. |
| Evidence classes | `SwitchHarness` (H-SWITCH): path captured under the lock, own Registry per pin, monotonic ledger. `RealStoreLedger` (H-REAL): wraps a real `GenerationStore`, candidate-only, cannot switch. `evidence_record()` refuses relabelling. |
| Mixed-generation detector | Whole-page oracle equality. Rejects a mixed page, a missing tag, an empty list where data is expected, a wrong or unknown revision, a vacuous expectation, and a wrong or removed family detail. |
| Canary scanner | Hidden canaries verified as **stored** by direct SQLite read; JSON, URL and byte decoding; coverage accounting. Positive control `c4p-public-name` must be found. Zero coverage, missing control and planted hits (including encoded forms) each → FAIL. Illegal canaries are rejected. |
| Resource bounds | `Budget` (byte cap, deadline, guaranteed `rmtree`); `bounded_join`. No `toolvault-c4-*` temporary directories remain after the runs. |

**Finding during implementation.** `casefold()` does not strip accents, so `Eclair` does not match `éclair`. The oracle and the product agreed; only my first expectation was wrong.

## 6. Inventory v3

| Item | Value |
| --- | --- |
| Total | **314** = v2's 283 (unchanged; v2 digest in `previous`) + 13 self-checks + 18 acceptance-policy tests |
| Partition and browser count | Windows-only 19 + 13 unchanged; browser 77 unchanged |
| SHA-256 | `2e882bf771dddbedb18793993f95a8043e405f8a695c192e916c72d804f37856` |
| Gate | Default → v3 |
| Policy tests | All 29 IDs and behaviour preserved; only the version and count lines changed |

## 7. CI on `8a04d21` (run 38168464063)

| Attempt / job | Result |
| --- | --- |
| 1 · Linux [114555846152](https://github.com/VladChok/maya-toolkit/actions/runs/38168464063/job/114555846152) | success: suite 314 = 282 PASS + 32 SKIP (inventory v3) |
| 1 · Windows [114555846281](https://github.com/VladChok/maya-toolkit/actions/runs/38168464063/job/114555846281) | **failure**: suite 313 PASS + **1 ERROR**, B10 `test_b10_detail_from_old_revision_is_rejected` (`Locator.click` timeout; "element is not stable", then "detached from the DOM"). The JS step was skipped. Fixtures, Windows-only 32/32 and HTTP 24/24 passed. |
| 2 · Linux [114557253091](https://github.com/VladChok/maya-toolkit/actions/runs/38168464063/job/114557253091) | **success**: suite **314 = 282 PASS + 32 SKIP**, `required_present` 314/314, skips all leaf (32 approved); fixtures PASS; HTTP 24/24; JS 46/46 |
| 2 · Windows [114557252979](https://github.com/VladChok/maya-toolkit/actions/runs/38168464063/job/114557252979) | **success**: suite **314/314 PASS, 0 SKIP**; Windows-only 32/32; HTTP 24/24; fixtures PASS (`autocrlf=true`); JS 46/46 |

- The 31 C.4 tests and the 29 policy tests PASS on both OSes in both attempts.
- Attempt 2 artifacts:
  - `gate-linux` 11713730814, `sha256:e912cae3…fb7`;
  - `gate-windows` 11713800350, `sha256:c39ac06d…76b`.
- Attempt-1 records were saved before the rerun.
- The rerun was the same `gh run rerun` of the same SHA, the procedure used in W3.2.

**B10 (W3.2-A1-01, DEFERRED P3):**

- This is the **second** observed failure: **2 of 7** Windows CI full-suite executions so far (W3 ×2, W3.1 ×1, W3.2 ×2, I0 ×2); Linux 0 of 7.
- B10 and its assertions are unchanged. No retry policy was added; the rerun is reported as such.
- The increased frequency is reported to Friday for the scheduling decision on the E-diagnostics.

**Local Linux at `8a04d21` (not CI):**

- suite PASS, 282 + 32;
- the 60 I0 and policy tests OK;
- `inventory-diff` 314 / 0 / 0;
- fixtures and HTTP PASS;
- JS 46/46.

## 8. Limitations

- **The validator is not yet fed with real evidence records.** No suite emits `toolvault-c4-evidence` records yet; that is I1 and later. It is proven only on synthetic record sets.
- **The validator trusts record contents.** It checks provenance fields and digests for presence and consistency, but does not download artifacts or verify ZIP digests cryptographically.
- **Recipe hashes cover the frozen recipe specification**, not dataset bytes. The future workload runner must reproduce the same spec hash and record dataset hashes separately.
- **Non-vector scenarios use coarse subcase IDs** (for example `A02-ALL`, `C-03`). Refining them requires a reviewed manifest v2.
- **FX-WORST, FX-URI and FX-CAN-HTTP fixtures are not implemented in I0.** The canary mechanism is proven on FX-UI projections.
- **The runner class text follows GitHub documentation;** the hardware is not yet recorded by any run.
- **Branch protection is unavailable.**
- **HOLDs unchanged:** C.4 execution and acceptance, live intake, Maya, durability, production, merge.

## 9. Evidence index (`handoffs/toolvault-c4-i0/`)

| Path | Content |
| --- | --- |
| `ci/run-38168464063/attempt-1/`, `attempt-2/` | `run.json`, full log, 7 gate records each |
| `ci/run-38168464063/attempt{1,2}-jobs.json`, `artifacts-api.json` | Job and artifact API data |
| `controls/` | `controls-summary.json`, the verdict of each control, `controls_demo.py` |
| `contracts-integrity.json` | Manifest, threshold and inventory v3 hashes and counts |
| `generators/` | `gen_c4_contracts.py` (byte-identical regeneration), `gen_v3.py` |
| `local-linux/` | Local suite, tests and `inventory-diff` |

**STOP FOR FRIDAY REVIEW.**
