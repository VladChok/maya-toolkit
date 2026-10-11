# TOOLVAULT W3.2 — Skip Policy Closure & Inventory v2 Report

**Status:**

- W3.1-A1-01 fix and inventory v2 are implemented.
- **Actual GitHub Actions run on the final W3.2 HEAD: SUCCESS** (Linux and Windows, run attempt 2). Attempt 1 failed on Windows with a browser-test timeout; see §6. It is kept as evidence and not hidden.
- STOP FOR FRIDAY REVIEW.
- NO MERGE · MAIN HOLD · PR #2 DRAFT (unchanged) · PRODUCTION HOLD · LIVE INTAKE BLOCKED.

| Ref | Value |
| --- | --- |
| Baseline (W3.1 HEAD) | `ae357f3ad2d5d648f9e08d13bf8be3faf59888d7` |
| Implementation branch | `codex/toolvault-w3-2-skip-policy` @ **`705020b2f090e4579eaa608542538298a654b1e5`**, one commit on top of `ae357f3` |
| Review basis | [W3.1-INDEPENDENT-ACCEPTANCE @ 1f4c47b](https://github.com/VladChok/maya-toolkit/blob/1f4c47b8cffe110b84e4325a3bf2da6650eaed17/handoffs/toolvault-w3-1-a1/W3-1-INDEPENDENT-ACCEPTANCE.md) |
| CI run | [#38156277055](https://github.com/VladChok/maya-toolkit/actions/runs/38156277055), `push`, `headSha` `705020b` |
| CI attempt 1 | **failure**, 16:38:07–16:44:19 UTC. Linux success. Windows full suite FAIL: 1 ERROR, browser test B10. |
| CI attempt 2 | Full rerun of the same SHA: **success**, 16:46:07–16:51:05 UTC. Linux and Windows success. |
| This report | `review/toolvault-w3-2-report`, branched from `705020b`. It adds only `handoffs/toolvault-w3-2/`. |
| Unchanged refs | `main` `ef08c95…`; PR #2 head `2d12d36…` (Draft); W3 `81bd68b…`; W3.1 `ae357f3…` |

## 1. Exact diff and write-set audit (`ae357f3..705020b`)

| File | Δ | Change |
| --- | --- | --- |
| `tools/ci/toolvault_ci_gate.py` | +58 / −18 | Validates every raw SKIP record; adds the record kind; default inventory is v2 |
| `tools/ci/toolvault_required_tests.v2.json` | +355 (new) | Inventory v2: 283 IDs |
| `tests/test_toolvault_ci_gate_policy.py` | +220 / −16 | 12 new policy tests; v2-specific assertions; shared CLI harness |
| `.github/workflows/toolvault-ci.yml` | +1 | Push trigger for `codex/toolvault-w3-2-skip-policy` only |

**Also confirmed:**

- `tools/ci/toolvault_required_tests.v1.json` is byte-unchanged; it is kept as history.
- Nothing else changed: Registry, HTTP API, P12, Graphite UI, fixtures, product tests, live intake and Maya runtime are untouched.
- The workflow's permissions, action pins, jobs and commands are unchanged.

## 2. Task A: every SKIP record is validated (W3.1-A1-01)

### Recorder

Each row now carries a record kind, `kind`, derived from the unittest object rather than from the ID string:

| `kind` | Source object |
| --- | --- |
| `test` | `TestCase` |
| `subtest` | `unittest.case._SubTest` |
| `fixture` | `unittest.suite._ErrorHolder`: `setUpClass`, `tearDownClass`, `setUpModule` or `tearDownModule` |
| `unknown` | anything else |

### `evaluate_suite`, in order

1. **FAIL, ERROR, XPASS and XFAIL** are rejected on all raw rows. This is unchanged.
2. **Every raw SKIP row is validated before any identity filtering.**
   - A non-leaf SKIP (`fixture`, `subtest` or `unknown`) is always a problem: `unauthorized <kind> skip on Windows|off Windows: <raw id> (<reason>)`.
   - Windows: every leaf SKIP gives `unexpected skip on Windows: …`.
   - Linux: a leaf SKIP is approved only if its ID is one of the inventory's 32 Windows-only IDs **and** its reason is approved. Otherwise the gate reports `skip outside the Windows-only inventory` or `Windows-only skip with an unexpected reason`.
3. **Identity checks use leaf `test` rows only:** uniqueness, missing required or browser tests, and "Windows-only test did not skip off Windows". Fixture and subtest rows are never dropped; they were already judged on their outcome in steps 1 and 2. A row without a kind is `unknown`. It is never a permitted skip and never counts as present (fail-closed).

**Summary block.** `skipped` is now the **raw** SKIP-record count. It is accompanied by:

- `skipped_by_kind`;
- `approved_windows_only_skips`;
- the existing `required`, `required_present` and `additions`.

**Any unauthorized SKIP** produces `verdict: FAIL` and exit 1. The writer is unchanged.

## 3. Task B: inventory v2

| Field | v2 |
| --- | --- |
| `version` | 2 (`toolvault_required_tests.v2.json`; the gate's explicit `DEFAULT_INVENTORY`) |
| `previous` | v1 file, 254 IDs, `5f0ee153…765b` |
| `required_count` | **283**, derived by `unittest` discovery and not chosen in advance. It is v1's 254 + 17 W3.1 policy tests + 12 W3.2 policy tests. |
| `required_sha256` | `21503fd7db15edf9fee8b0597293d8a8c1553daf3594813d34fe1a2386b98fbf` |
| `windows_only` | Identical to v1: 19 walker (6 ABI + 13 NTFS) + 13 Generation Store |
| Browser | Same 6 modules, **77** IDs |
| Order and format | Sorted, unique, normalized (no `tests.` prefix) |

**Cross-checks.** CI attempt 2 recorded, on both OSes:

- 283 tests run;
- `required_present` 283/283;
- 0 additions.

The local `inventory-diff` found 283 discovered tests, 0 missing and 0 added.

**Note.** `required_sha256` is an internal consistency check, not an authenticated approval. This is stated in the file's `update_policy`. Inventory changes still require code review.

**Version-specific assertions changed in existing W3.1 tests.** No W3.1 test ID changed.

- `test_seeded_inventory_and_confirmed_partition`:
  - default file is v2;
  - `version == 2`;
  - `previous.required_sha256 == v1`;
  - 283 IDs;
  - partition and browser checks unchanged.
- `PolicyTests.test_control_3…`: the same-total check uses `len(inventory.required)` instead of the literal 254.
- Fabricated rows carry `kind: "test"`.
- The CLI helper moved into a non-`TestCase` mixin, `GateCliHarness`. `test_cli_control_5…` now asks for synthetic Windows-only skips explicitly, because the helper's default now matches the platform.

## 4. Negative-control matrix

### 4.1 Real `unittest` through the real gate CLI (committed tests, exit code and JSON asserted)

| Scenario (synthetic module, real unittest behaviour) | Linux | Windows | Committed test |
| --- | --- | --- | --- |
| `tearDownClass` raises `SkipTest` after every required method passed; all required IDs present | **exit 1 / FAIL**; 33 raw SKIPs, `fixture` 1 | **exit 1 / FAIL**; 1 raw SKIP | `test_cli_teardown_class_skip_after_required_passed_fails` |
| Optional class `setUpClass` raises `SkipTest` | exit 1 / FAIL | exit 1 / FAIL | `test_cli_optional_setup_class_skip_fails` |
| `setUpModule` raises `SkipTest` | exit 1 / FAIL | exit 1 / FAIL | `test_cli_setup_module_skip_fails` |
| `tearDownModule` raises `SkipTest` after a required test passed | exit 1 / FAIL | exit 1 / FAIL | `test_cli_teardown_module_skip_fails` |
| Optional parameterized subtest skip (`case=1`) | exit 1 / FAIL; `subtest` 1 | exit 1 / FAIL | `test_cli_optional_parameterized_subtest_skip_fails` |
| Required parent with a skipped subtest | exit 1 / FAIL, plus `missing required test` | exit 1 / FAIL | `test_cli_required_parameterized_subtest_skip_fails` |
| **Positive:** exactly the 32 Windows-only leaf skips on Linux, zero skips on Windows | **exit 0 / PASS**; skipped 32, approved 32 | **exit 0 / PASS**; skipped 0 | `test_positive_controls_exact_linux_skips_and_zero_windows_skips` |
| W3.1 CLI controls 1–5 and the W3.1 positive control | unchanged; all pass | | `GateCliNegativeControls.*` |

**Assertions in each rejection test:**

- exit 1 and `verdict: FAIL`;
- the exact diagnostic;
- the raw SKIP count equals the baseline + 1, both in `counts` and in `inventory.skipped`;
- `skipped_by_kind[kind] == 1`;
- `approved_windows_only_skips` equals the baseline.

The `tearDownClass` and `tearDownModule` cases also assert that **no** `missing…` problem exists, so the skip itself is the reason for failure.

### 4.2 Before and after on identical scenarios (evidence script, not a committed test)

`controls/before_after_controls.py` reuses the committed harness. It runs the same five real-unittest skip scenarios and the positive control through the **W3.1 gate (`ae357f3`)** and the **W3.2 gate**:

| Gate | 5 skip scenarios × 2 platforms | Positive control |
| --- | --- | --- |
| **W3.1 `ae357f3`** | **10 / 10 PASS, exit 0.** The defect reproduces in a real Python CLI: raw SKIPs 33 or 1, but reported 32 or 0. | PASS |
| **W3.2** | **10 / 10 FAIL, exit 1.** Reported skip counts equal the raw counts. | PASS, exit 0 |

The reviewer's witnesses were static. This is the first real Python CLI reproduction, and it closes the reviewer's "not claimed as fresh Python CLI reproductions" gap.

### 4.3 Required policy tests: deletion and replacement (v2)

**Pure policy over the real v2 inventory** (committed in `RequiredPolicyInventoryTests`):

| Mutation | Result |
| --- | --- |
| Delete one required W3.2 policy test | Exactly `missing required test …`, on both platforms |
| Replace a W3.1 policy test with a look-alike, total kept at 283 | `missing required test …` |
| Remove the whole policy module | Exactly 29 `missing required test …` problems |
| v2 is v1 plus the discovered policy-module IDs exactly, and v1 is unchanged | Asserted |
| Fabricated `fixture`, `subtest` and kind-less SKIP rows | Rejected; raw count and approved count asserted |

**End-to-end on the real full Linux suite** (`mutations/`, applied to clones of `705020b`):

| Mutation (patch in `mutations/`) | Gate result |
| --- | --- |
| Delete `test_cli_teardown_class_skip_after_required_passed_fails`, by renaming it to a non-test helper | **exit 1 / FAIL**: 282 run, `required_present` 282/283, `missing required test …`. Two v2 consistency tests also FAIL. |
| Replace that test with a look-alike, total kept at 283 | **exit 1 / FAIL**: `required_present` 282/283, `missing required test …` |
| Delete `tests/test_toolvault_ci_gate_policy.py` | **exit 1 / FAIL**: 254 run, `required_present` 254/283, 29 `missing required test …` |

## 5. Verification results

| # | Check | Result |
| --- | --- | --- |
| 1 | Focused policy tests, local Linux | **29/29 OK** (17 W3.1 + 12 W3.2) |
| 2 | Real CLI exit codes and JSON verdicts | §4.1 and §4.2: every rejection is exit 1 / FAIL; every positive is exit 0 / PASS |
| 3 | Full suites | CI attempt 2 Linux: **283 = 251 PASS + 32 SKIP** (all approved leaf Windows-only skips). Windows: **283/283 PASS, 0 SKIP**. In both, `required_present` 283/283, every row `kind: test`, 29/29 policy tests and 77/77 browser tests PASS. |
| 4 | Windows-only tests | CI Windows **32/32 PASS**, partition 19 / 13 |
| 5 | HTTP, fixtures, P12 JavaScript | CI Linux and Windows: HTTP 24/24, fixtures PASS (Windows `autocrlf=true`), JS 46/46 |
| 6 | Real GitHub Actions on the final HEAD | Run 38156277055 on `705020b`: attempt 1 **failure** (§6), attempt 2 **success** |
| 7 | Diff and write-set audit | §1: exactly the 4 permitted paths; v1 byte-unchanged |

Every attempt-2 gate record carries `head = 705020b…` and `github_run = 38156277055`.

**Local Linux confirmation (not CI),** at the committed `705020b` with a clean worktree:

- gate suite PASS, 251 PASS + 32 SKIP;
- fixtures and HTTP PASS;
- JS 46/46;
- `inventory-diff` 283/0/0.

**Local Windows confirmation (not CI).** Owner workstation, Windows 10 22H2, **non-admin** (`admin=False`). Fresh GitHub clone with `core.autocrlf=true` at `705020b`, clean worktree:

| Gate | Result |
| --- | --- |
| fixtures (`--require-autocrlf`) | PASS |
| Windows-only | **32/32** |
| HTTP | 24/24 |
| suite (inventory v2) | **283/283 PASS, 0 SKIP**; `required_present` 283/283 |
| JS | 46/46 |
| B10 stress | **30/30** |

The user profile path is sanitized to `%USERPROFILE%`.

## 6. CI attempt 1: browser-test timeout (pre-existing flake, not a W3.2 change)

**Attempt 1, Windows** ([job 114519808031](https://github.com/VladChok/maya-toolkit/actions/runs/38156277055/job/114519808031)):

- the full-suite gate was **FAIL** with 282 PASS + 1 **ERROR**;
- the failing test was `test_toolvault_registry_browser.RegistryBrowserTests.test_b10_detail_from_old_revision_is_rejected`;
- the error was a Playwright `Locator.click: Timeout 30000ms exceeded`: "element was detached from the DOM, retrying";
- the P12 JS step was skipped because the previous step failed.

All other Windows gates in attempt 1 passed: fixtures, Windows-only 32/32, HTTP 24/24. The Linux job in attempt 1 succeeded.

**The gate behaved correctly:** ERROR gave FAIL and a red job.

**Why this is not a W3.2 regression:**

- `tests/test_toolvault_registry_browser.py` and all of `toolvault/` are unchanged since W2 `be675a3`.
- W3.2 touches only CI-policy files.
- B10 passed in all earlier Windows CI runs: W3 ×2 and W3.1 ×1.
- B10 passed in attempt 2.
- Stress runs at `705020b`: local Linux **25/25** and local Windows non-admin **30/30**.

**Action taken.** A full rerun of the same SHA (`gh run rerun`, attempt 2), with no code change. Attempt 1 logs and artifacts were saved **before** the rerun. GitHub replaces same-name artifacts on a rerun, and the API now lists only attempt-2 artifacts.

**Finding for Friday (out of the W3.2 write-set; not fixed):**

- **W3.2-F1 (P3, flaky browser test).** B10 clicks a catalog row immediately after switching the synthetic store to `other`. On a slow Windows runner the row can be re-rendered while Playwright clicks it. This is a test-timing risk, not a policy defect. A fix would touch a product browser test, which this task forbids.

## 7. Limitations

- **The SHA-256 is self-consistency, not authentication.** Coordinated edits to the list, count and digest, or to the gate, tests and workflow in the same checkout, are only caught by code review.
- **Record kinds depend on CPython `unittest` internals** (`_SubTest`, `_ErrorHolder`; verified on 3.13.16, the CI version). If a future Python renamed them, rows would become `unknown`. That is fail-closed for skips and for identity, so it cannot pass silently.
- **Branch protection is NOT AVAILABLE** on this plan (403), so CI is not a required merge check.
- **The GitHub Windows runner runs as administrator.** The local Windows confirmation is non-admin.
- **The green result is attempt 2 of the same run,** after an attempt-1 flake (§6). Both attempts are reported.
- **Test IDs do not prove test-body strength.**
- **All HOLDs are unchanged:** C.4, live intake, power-loss and adversary durability, Maya, production, merge into `main`, PR #2 Draft.
- **Push triggers now list the W3, W3.1 and W3.2 branches.**

## 8. Evidence index (`handoffs/toolvault-w3-2/`)

| Path | Content |
| --- | --- |
| `ci/run-38156277055/attempt-1/` | `run.json`, full `run.log` and the 7 gate records from attempt 1, saved before the rerun (Windows suite FAIL, B10 ERROR) |
| `ci/run-38156277055/attempt-2/` | `run.json`, full `run.log` and the 7 gate records from attempt 2 (all PASS) |
| `ci/run-38156277055/attempt{1,2}-jobs.json`, `artifacts-api.json` | Per-attempt job API data and artifact metadata with digests (artifact ZIP SHA-256: `gate-linux` `e30eea16…`, `gate-windows` `d5f93070…`) |
| `controls/before_after_controls.py`, `.json`, `.txt` | W3.1 vs W3.2 on identical real-unittest skip scenarios. Run it with `git show ae357f3:tools/ci/toolvault_ci_gate.py > gate_w3_1.py` as the first argument. |
| `mutations/mut-{delete,replace,module}.patch` + `-linux-suite.{json,log}` | End-to-end deletion and replacement checks on the full Linux suite. Scratch paths are shown as `<scratch>`. |
| `local-linux/` | Local gate suite, fixtures, HTTP, JS, policy-test log, `inventory-diff`, B10 stress 25× |
| `local-windows/` | Local non-admin Windows gates (fixtures, Windows-only, HTTP, suite, JS), run summary, B10 stress 30×; profile path sanitized |

**STOP FOR FRIDAY REVIEW.**
