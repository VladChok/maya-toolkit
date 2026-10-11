# ToolVault C.4-I0.1 — Acceptance Foundation Hardening: report

**Status:** implemented on a separate branch. CI ran on the final HEAD. **STOP FOR FRIDAY REVIEW.**
**No C.4 acceptance claim.** The synthetic positive control proves validator logic only. No workload ran (FULL, LEAN, W-OBS-25K). There was no merge, no PR change, no product write, no live intake and no deployment.

## 1. Identity

| Item | Value |
|---|---|
| Repository | `VladChok/maya-toolkit` |
| Base (C.4-I0) | `8a04d2102183dbdf20da8e811ef142478658b551` |
| Implementation branch | `codex/toolvault-c4-i0-1-hardening` |
| **Implementation SHA** | **`a32695948a2064a62e28dd96bc8469191d636eff`** |
| Independent FAIL addressed | `handoffs/toolvault-c4-i0-a1/C4-I0-INDEPENDENT-ACCEPTANCE.md` @ `f95ad9f` (that branch was not merged) |
| Approved design | `12f364b71aa4e9b094722460a837a8d55c6bf3fe` |
| `main` / PR #2 | untouched (`ef08c95…` / Draft) |

### Write set

The diff is `git diff 8a04d21 a326959`. Its stat is in `evidence/local/diff-stat.txt`. The three narrow edits are in `evidence/local/narrow-edits.diff`.

| File | Change |
|---|---|
| `tools/ci/toolvault_c4_acceptance.py` | Rewritten as validator v2 |
| `tools/ci/toolvault_c4_manifest.v2.json` | **new** |
| `tools/ci/toolvault_c4_thresholds.v2.json` | **new** |
| `tools/ci/toolvault_required_tests.v4.json` | **new** |
| `tests/toolvault_c4_support.py` | Detail/ABA oracle, privacy scanner, cleanup |
| `tests/test_toolvault_c4_support_selfcheck.py` | +6 tests |
| `tests/test_toolvault_c4_acceptance_policy.py` | 18 original IDs kept, +11 tests |
| `tools/ci/toolvault_ci_gate.py` | `DEFAULT_INVENTORY` → v4, plus the matching docstring/comment line only |
| `tests/test_toolvault_ci_gate_policy.py` | Inventory version/count/previous-digest only (v4, 331, v3 digest) |
| `.github/workflows/toolvault-ci.yml` | One branch-trigger line |

These were not touched:
- `toolvault/`, the schema and the UI;
- B10 and its test;
- other tests and workflows;
- `toolvault_c4_manifest.v1.json`, `toolvault_c4_thresholds.v1.json`, and inventories v1, v2 and v3.

The v1 contract hashes are still asserted by a test: `af275dbd…` and `22724b08…`.

## 2. Closure matrix (C4-I0-A1-01 … 10)

| Finding | Pri | Closure | Proof (tests / CLI controls) |
|---|---|---|---|
| **01** Class/profile not bound per subcase | P1 | **CLOSED** (validator + manifest v2) | `test_subcase_evidence_bindings`; CLI Task A ×10 |
| **02** A-15 summary trusted; nested evidence unchecked; no provenance contract | P1 | **CLOSED at logic level; final authentication OPEN** (see §6) | `test_cli_task_b_…` ×19; `test_cli_attestation_controls` ×5 |
| **03** C-02 400 records unread; grouped assertions incomplete | P2 | **CLOSED** | `test_grouped_scenarios_…`; CLI Task C ×13 |
| **04** Privacy coverage not per surface/field | P2 | **CLOSED** (validator + support scanner) | CLI Task D ×9; self-check `test_required_surfaces_designated_control_and_dynamic_sentinels` |
| **05** Invalid numbers, over-STOP sample passes | P2 | **CLOSED** | CLI Task E ×12 plus NaN, Infinity and 1e999 through the real CLI |
| **06** Raw outcomes vanish outside their OS; malformed input not fail-closed | P2 | **CLOSED** | CLI Task F ×7; duplicate key, truncated JSON, non-object manifest; stale ACCEPT file overwritten |
| **07** `satisfied_by` / metric schema not validated | P2 | **CLOSED** | `test_contract_schema_negative_controls` ×14 subtests; CLI cyclic alias |
| **08** Detail oracle compares a projection | P2 | **CLOSED** (support) | self-check `test_detail_negative_controls`, `test_aba_identity_and_pin_binding` |
| **09** Cleanup not guaranteed; Budget cooperative | P3 | **CLOSED** (support) | self-check `test_cleanup_on_fixture_creation_error`, `test_cleanup_on_failed_assertion`, `test_leaked_threads_and_unreleased_pins_are_failures` |
| **10** Approval date missing; runner metadata only declared | P3 | **CLOSED at contract level** | `test_threshold_contract_matches_design_and_approval`; CLI missing-runner-field / wrong-runner-class controls |

### What each closure does

**01 — subcase binding**
- Every subcase now declares `evidence_class` and `profiles`. Workload subcases also declare `datasets`.
- Each result must match exactly. Recipe hashes come from the manifest. Dataset hashes must be separate 64-hex values, different from the recipe hash, and the same for a given profile within one OS.
- Fixed bindings: B03-F → H-SWITCH/FULL-A/T3-F; B03-R → H-REAL/W-OBS-25K/T3-R; A13-503 and A13-EMPTY → H-REAL; A13-413 → H-SWITCH.
- The H-REAL 503 vectors (V-P11, V-P12, V-67a…e, V-68, V-69) and their HEAD twins (A01-ERR-…) are H-REAL only.
- Mixed scenarios were split per class: A02-HSWITCH/A02-HREAL, A08-HSWITCH/A08-HREAL, D04-HSWITCH/D04-HREAL.

**02 — complete fast evidence**
- A fast record must carry the raw constituent gate records: suite, fixtures, http, js, and windows_only on Windows only.
- The suite is re-checked with `toolvault_ci_gate.evaluate_suite` against inventory v4. The recorded summary and counts must equal those recomputed from the raw rows. Linux must have exactly 32 skips, all Windows-only; Windows must have 0.
- Other constituent requirements:
  - fixtures: PASS, with blob SHA equal to worktree SHA and preview 200;
  - HTTP: 24/24, with every check `ok`;
  - JS: 46/46/0 with no skips, todo or cancelled tests;
  - Windows-only: 32/32 and exactly the inventory IDs.
- Nested `head`, `platform`, `github_run` and `runner` must agree with the record.
- Provenance contract:
  - fields are typed;
  - the fast records of both OSes come from the same run;
  - job and artifact IDs are distinct;
  - only run attempt 1 is permitted;
  - every record must match exactly one artifact in an attestation, with `job_conclusion=success`, and the record bytes' SHA-256 must be listed among that artifact's files.
- A synthetic attestation gives **CONTROL_PASS (exit 3)**, never ACCEPT. A missing attestation gives NOT_COMPLETE.

**03 — assertions and C-02**
- Exact assertion-ID sets are defined, for example:
  - A11-JOURNEY: initial load, LOAD-NEXT-1…9, terminal, search, category, sort, detail, evidence, Back and others;
  - A02-HSWITCH: 40 assertions; A02-HREAL: 10;
  - A08, C-03, C-04, D04, C-07/C-08 phases, C-09a/b, A12, A13 and others.
- A missing, extra or non-PASS assertion is a FAIL.
- The C-02 and B06 schedule must have:
  - exactly 400 records, 8 workers × 50, and 0 worker exceptions;
  - the exact `switch_after` and `switch_sequence`;
  - a distinct revision for each of A, B, A2 and B2, with observed revisions inside that set;
  - a status census over {200, 409} summing to 400;
  - 0 open pins at the end.

**04 — privacy**
- Each scenario has an exact list of mandatory surfaces, each needing items > 0 and bytes > 0. Unknown surfaces fail, so `unused:{items:0,bytes:1}` fails.
- The stored census needs a value > 0 for every hidden field.
- H-REAL dynamic sentinels: store root, generation file, generation ID, store ID.
- The designated public control is `tool_family.display_name` / `c4p-public-name`. Fixture fam-005's display name now carries it.
- The scanner self-control must report PASS, and hits must be 0.
- D-10 covers DOM text, DOM attributes, console, network bodies (catalog, categories, detail, evidence, static), network headers and URL.

**05 — numbers**
- Strict JSON rejects duplicate keys, NaN, Infinity and overflow such as `1e999`.
- Samples and values must be finite, ≥ 0 and not booleans. Bytes and counts must be integers. Unknown numeric keys fail.
- Every metric has a hard STOP. Any single sample above it fails, even when p95 passes: a 61,000 ms sample against a 60,000 ms STOP fails.
- p95 and max calculations and all limits are unchanged.

**06 — raw results**
- Every result is validated before filtering for:
  - known keys;
  - outcomes in {PASS, FAIL, ERROR, BLOCKED, NOT_RUN};
  - SKIP/XFAIL/XPASS, which are prohibited everywhere;
  - known subcase;
  - correct suite;
  - applicable OS.
- A Windows-only subcase inside a Linux record fails.
- Diagnostic records can never fill mandatory slots.
- The CLI writes a placeholder result first and always writes a fresh final result. Any exception gives FAIL with exit 1.

**07 — contract schema**
- The validator checks:
  - ID formats and kinds;
  - the suite set, and OS lists as non-empty subsets of the manifest OS set;
  - class/profile consistency, with NONE meaning no profiles;
  - only mandatory profiles in mandatory subcases, so LEAN is rejected;
  - aliases: no dangling, self, chained or diagnostic targets, and no alias with its own subcases;
  - metrics: `applies_to` matches the subcases in both directions; sampling statistic and unit match the metric; units and value types are valid; STOP ≥ limit;
  - 329 vector subcases;
  - the record count, per-OS count and digest.
- The pinned canonical hashes of manifest v2 and thresholds v2 are required.
- D-05 → A-09 is preserved, with no duplicate Table S evidence.

**08 — detail oracle**
- `Oracle.detail` builds the complete adapter document:
  - tool and package versions with provenance;
  - sources, compatibility, license and `installed_state`;
  - the evidence summary, total and exact `evidence_next_cursor`;
  - inventory claims with subject, evidence and provenance.
- `detect_detail` compares the whole document, so missing and extra fields fail, and binds it to the pinned revision. A and A2 have equal content but distinct revisions.
- Controls: removed cursor, wrong claim subject, wrong provenance, wrong pin, extra field and missing field.

**09 — cleanup**
- `addClassCleanup(budget.close)` is registered before the fallible build.
- Cleanup is verified on a fixture creation error and on a failed assertion.
- `assert_no_live_threads` and `Ledger.assert_released` make leaks visible failures.
- `Budget` is documented as **cooperative, not a process supervisor**.

**10 — approval and runner**
- Approval: `approved_by` FRIDAY, `authority` C.4-I0, `approval_date` 2026-10-12.
- The reference is the Friday C.4-I0 task text relayed by the owner. `evidence_form` states that no separate signed approval document exists. No external approval was manufactured.
- All 15 limits are unchanged.
- `runner_class.<os>.id` is pinned.
- `runner_environment_required` lists:
  - string fields: runner_class, cpu_model, image, image_version, python, sqlite, node, playwright, chromium, filesystem;
  - positive-integer fields: vcpu, ram_bytes, disk_bytes, concurrency.
- A workload record missing any of these is NOT_COMPLETE. A different runner class is a FAIL; it never widens a limit.

## 3. Versioned contracts and inventory

| Artifact | v1 / v3 (unchanged) | New version |
|---|---|---|
| Manifest | v1 `af275dbd…`, 826 records (413 per OS) | **v2** canonical `4387f66118b4f4edc31b707f4abb47ec286c515d30bd2a7da190297eb756e85e`; 61 scenarios; **832 mandatory records (416 per OS)**; **329 vector subcases per OS (unchanged)** |
| Thresholds | v1 `22724b08…` | **v2** canonical `c9a78e451150d608c3a30cc93566012a1352554cad5aeb41e32a784aa4205362`; limits identical; adds STOP, value_type, `applies_to`, approval date/reference and runner requirements |
| Required tests | v3 = 314, `2e882bf7…` | **v4 = 331**, `c9d9e376d0c0646428a02330424371b76b0a357dc85cc0162040030c6a9bcb60` = all 314 v3 IDs + 6 self-check + 11 acceptance-policy tests |

Record changes from v1 to v2 (+3 per OS):

| v1 subcase (removed) | v2 subcases (added) |
|---|---|
| A02-ALL | A02-HSWITCH, A02-HREAL |
| A08-ALL | A08-HSWITCH, A08-HREAL |
| D04-ALL | D04-HSWITCH, D04-HREAL |

All other subcase identities are unchanged. The gate keeps its XFAIL, raw-SKIP and required-ID policies; only the default inventory changed.

New verdict model:

| Verdict | Exit | Meaning |
|---|---|---|
| ACCEPT | 0 | Every check passed and every record is externally attested |
| CONTROL_PASS | 3 | Every check passed but the attestation is synthetic |
| FAIL / BLOCKED / NOT_COMPLETE | 1 | Anything else |

## 4. CLI outcomes (real `toolvault_c4_acceptance.py` subprocess)

The table is in `evidence/local/cli-outcomes.json`: 74 rows, all with the expected exit code, verdict and diagnostic.

| Control | Exit | Verdict | Diagnostic (abbreviated) |
|---|---|---|---|
| POSITIVE synthetic (synthetic attestation) | **3** | **CONTROL_PASS** | "validator-logic control only, not a C.4 acceptance" |
| No attestation | 1 | NOT_COMPLETE | artifacts not externally authenticated |
| Swapped class B03-R | 1 | FAIL | evidence class 'H-SWITCH' != required 'H-REAL' |
| Absent class / wrong / missing profile / LEAN for FULL / wrong dataset | 1 | FAIL | per-subcase class/profile/dataset diagnostics |
| A15 without constituents / missing JS / missing Windows-only | 1 | NOT_COMPLETE | constituent … missing |
| JS 45/46, HTTP 23/24, fixtures FAIL, Windows-only 31/32, contradictory nested counts, wrong nested SHA/OS/run | 1 | FAIL | constituent-specific |
| Rerun attempt 2 / different runs / shared job / bool run_id | 1 | FAIL | provenance-specific |
| Missing LOAD-NEXT-7, A02-413-CSP, MANIFEST-AFTER, … | 1 | FAIL | missing mandatory assertion … |
| C-02: 399 records / worker exception / wrong schedule / foreign revision / A=A2 / open pins / bad status census | 1 | FAIL | schedule … |
| Planted hit / deleted surface / `unused` surface / zero items / wrong public control / missing sentinel | 1 | FAIL | privacy … |
| Negative / bool / string / 61 s sample / fractional bytes / over-STOP / unknown key | 1 | FAIL | numeric … |
| Windows-only subcase in Linux record / XFAIL / XPASS / unknown outcome / unknown key | 1 | FAIL | raw-result … |

Further CLI controls are asserted by the test suite but not listed in the table:
- 5 attestation controls;
- NaN, Infinity and 1e999;
- duplicate key, truncated JSON, cyclic-alias manifest, duplicate-key manifest and non-object manifest. These five also overwrite a pre-existing stale ACCEPT file with a fresh FAIL.

The in-process test `test_positive_synthetic_control_accepts` also checks that a fabricated in-process non-synthetic attestation reaches ACCEPT. This only shows the ACCEPT branch is reachable and that the attestation is the only remaining gate. **It is not evidence.**

## 5. Test results

| # | Check | Where | Result |
|---|---|---|---|
| 1 | Focused: acceptance policy 29 + self-check 19 | local Linux | **PASS** 48/48 |
| 2 | Real CLI negative controls | local Linux | **PASS** 74/74 table + suite-asserted extras |
| 3 | Correctly labelled positive control | local Linux + CI (in suite) | **PASS** (CONTROL_PASS, exit 3) |
| 4a | Full fast suite, Linux | local container | **PASS** 299 + 32 SKIP (Windows-only), inventory v4 331/331 |
| 4b | Full fast suite, Linux | **CI** run 38173786554 attempt 1, job 114571747992 | **PASS** 299 + 32 SKIP |
| 4c | Full fast suite, Windows | **CI** run 38173786554 attempt 1, job 114571748229 | **PASS** 331/331, 0 skips |
| 5 | HTTP 24/24, fixtures, JS 46/46 (Linux and Windows); Windows-only 32/32 | **CI** + local | **PASS** |
| 6 | GitHub Actions on final HEAD `a326959` | run **38173786554**, **attempt 1** (only attempt), conclusion success | **PASS** |
| 7 | Diff / write-set audit | local | **PASS**: only allowed paths; v1/v2/v3 files byte-identical |
| — | FULL / LEAN / W-OBS-25K / workload | — | **NOT RUN** (prohibited) |
| — | C.4 acceptance | — | **NOT CLAIMED** |

CI artifacts:

| Artifact | ID | Digest |
|---|---|---|
| gate-linux | 11714479238 | `sha256:c79cd1d5…` |
| gate-windows | 11715381554 | `sha256:e251c921…` |

The artifacts are stored under `evidence/ci/run-38173786554/attempt-1/`. JS counts are taken from the job logs (`run.json`). There was no rerun.

## 6. Evidence-authentication limitations (explicit)

1. The validator is offline. It does not download or authenticate GitHub artifacts. It authenticates through an **attestation file**. Real ACCEPT requires `synthetic:false` and method `github-api-download-sha256`, but nothing in I0.1 *produces* such an attestation.
   - A trustworthy producer (a CI job or operator step using `gh api` and hashing every artifact) is future I1 work and needs Friday's design decision.
   - Until then an attestation is only as trustworthy as whoever produced it. **No real attestation exists, so no ACCEPT is possible today.**
2. The C.4 evidence-record builder (fast/workload v2 records with constituents) is not implemented yet; that is I1. In I0.1 the constituent schema is enforced against synthetic records only.
3. Only `run_attempt = 1` is accepted. A rerun can never replace a failed attempt.
   - This is a fail-closed policy choice and needs Friday's confirmation.
   - Given the B10 flake (Windows), acceptance may require a fresh run rather than a rerun.
4. JS evidence in the current workflow exists only as TAP in the job log, not as an uploaded JSON artifact. The validator's `js` constituent assumes a future structured record.
5. The CI artifacts here were fetched with `gh` from the owner's workstation. The zip digest was recorded from the API; the downloaded files were not re-hashed against it.
6. Labelling defects found in my own code (cosmetic, no logic impact, not fixed to avoid moving the reviewed HEAD):
   - the comment in `check_contracts` and the docstring of `test_contract_schema_negative_controls` cite "C4-I0-A1-08"; schema validation is finding **07**;
   - the comment "C4-I0-A1-06" on raw validation is correct.

## 7. Outstanding B10 finding (unchanged, DEFERRED P3)

W3.2-A1-01 / B10 (Windows browser `Locator.click` timeout: element not stable, then detached) was not modified, skipped, quarantined or retried.

| Run | Windows result |
|---|---|
| I0.1 run 38173786554 attempt 1 | passed |
| Earlier failures (preserved on their review branches) | W3.2 run 38156277055 attempt 1; I0 run 38168464063 attempt 1 |

Cumulative record: 2 of 8 Windows executions failed (Linux: 0 of 8). The mechanism hypothesis is unchanged. The E-01…E-05 diagnostics are still recommended before any I1 browser work.

## 8. Decisions for Friday

1. Accept validator v2, manifest v2, thresholds v2 and inventory v4?
2. Confirm the permitted-attempt policy (attempt 1 only).
3. Choose the attestation producer design for I1.
4. Decide whether to correct the "A1-08 → A1-07" comment labels in the next bounded change.

**STOP FOR FRIDAY REVIEW.**
