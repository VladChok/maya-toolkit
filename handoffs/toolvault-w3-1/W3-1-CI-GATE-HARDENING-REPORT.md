# TOOLVAULT W3.1 — CI Gate Hardening Report

**Status**

- W3-A1-01 and W3-A1-02 are implemented.
- **Actual GitHub Actions run on the final correction HEAD: SUCCESS** (Linux and Windows).
- STOP FOR FRIDAY REVIEW.
- NO MERGE, MAIN HOLD, PR #2 DRAFT (unchanged), PRODUCTION HOLD, LIVE INTAKE BLOCKED.

| Ref | Value |
| --- | --- |
| Baseline (W3 HEAD) | `81bd68b3aaf37c38207733fd09eb37efcc6ee635` |
| Implementation branch | `codex/toolvault-w3-1-gate-hardening` @ **`ae357f3ad2d5d648f9e08d13bf8be3faf59888d7`** (one commit on top of `81bd68b`) |
| Review basis | [W3-INDEPENDENT-ACCEPTANCE @ 25c1fb2](https://github.com/VladChok/maya-toolkit/blob/25c1fb2dfd33c5a180bea7826f192014e64a9994/handoffs/toolvault-w3-a1/W3-INDEPENDENT-ACCEPTANCE.md) |
| CI run | [#38152099343](https://github.com/VladChok/maya-toolkit/actions/runs/38152099343): `push`, `headSha` `ae357f3`, **completed / success**, 15:38:11–15:42:37 UTC |
| This report | `review/toolvault-w3-1-report`, branched from `ae357f3`. Only `handoffs/toolvault-w3-1/` is added. |
| Unchanged refs | `main` `ef08c95…`; PR #2 head `2d12d36…` (Draft); `codex/toolvault-w3-ci-gate` `81bd68b…` |

## 1. Diff vs `81bd68b` (write-set only)

| File | Δ | Change |
| --- | --- | --- |
| `tools/ci/toolvault_ci_gate.py` | +129 / −45 | Inventory-driven gate; XFAIL rejected; new `inventory-diff` subcommand |
| `tools/ci/toolvault_required_tests.v1.json` | +315 (new) | Versioned, reviewed inventory v1 |
| `tests/test_toolvault_ci_gate_policy.py` | +246 (new) | 17 focused policy tests and negative controls |
| `.github/workflows/toolvault-ci.yml` | +3 / −2 | Push trigger for this branch so the corrected gate runs; two step names. Commands, permissions, pins and jobs are unchanged. |

No other path changed. There are no changes to the Registry, HTTP API, P12, Graphite UI, Maya runtime, product tests or fixtures.

## 2. W3-A1-01: XFAIL rejection

- `REJECTED_OUTCOMES = ("FAIL", "ERROR", "XPASS", "XFAIL")`. Any test-level row with one of these outcomes is a gate problem.
- There is no exception list for expected failures.
- Any problem sets `verdict: FAIL`, and `write()` returns 1, so the step fails with a nonzero exit.
- The `windows-only` gate requires every one of the 32 tests to be `PASS`, so XFAIL fails there too.

## 3. W3-A1-02: versioned required-test inventory

### Inventory file `toolvault_required_tests.v1.json`

- `version: 1`.
- `seeded_from`: commit `81bd68b`, from the Windows suite record of CI run 38149062300, cross-checked against that run's Linux record.
- 254 IDs, sorted and unique, normalized without the `tests.` prefix.
- `required_sha256 = 5f0ee153d10e361d5f001f1d404b89c0a4a2274a038085366f74b1cdee6f765b`, the SHA-256 of the sorted IDs joined with `\n`.
- `windows_only` partition:
  - `handle_walker`: 19 IDs (6 `DirectoryBufferParserTests` + 13 `WindowsHandleWalkProof`);
  - `generation_store`: 13 IDs.
- `browser_modules` (6) and `browser_count: 77`.
- `update_policy`: an update requires a new versioned file (v2, …) in a reviewed commit. It must contain the full list with the new count and digest, and the gate must reference the new file explicitly.

### `load_inventory` refuses an inventory when

- the version is not an integer ≥ 1;
- any ID is unnormalized, duplicated or unsorted;
- the count or the digest does not match the list;
- the partition is not exactly 19 + 13, or the Windows-only IDs are not distinct members of `required`;
- the browser count does not match.

An edited list with no reviewed digest change is therefore rejected.

### `evaluate_suite` checks (test-level rows only)

| Platform | Rule |
| --- | --- |
| Both | Every required ID is present: "missing required test …", or "missing browser test …" for the 6 browser modules. |
| Both | No ID appears twice after normalization. |
| Both | Every rejected outcome fails. |
| Linux | The skipped set must **equal** the 32 Windows-only IDs. A skip outside the inventory fails even with a permitted reason. A Windows-only test with an unexpected reason fails. A Windows-only test that does not skip fails. |
| Windows | Any skip fails. |

Additions are allowed and listed under `inventory.additions`. They cannot replace a required ID, because every required ID must still be present by name.

### Other gate changes

- `--min-tests` was removed. Coverage is defined by the named inventory, not by a count.
- `windows-only` takes its 32 IDs from the inventory and records the 19 / 13 partition.
- `inventory-diff`: a read-only reviewer aid. It lists missing and added IDs against the inventory and is not run in CI.

## 4. Negative and positive controls

Each control is checked twice:

- **Pure policy:** `evaluate_suite` over the real v1 inventory.
- **Real CLI:** the gate CLI `suite --inventory … --start-dir …` run as a subprocess on synthetic test modules. The exit code and the problem text are asserted.

| # | Control | Pure-policy result | CLI result |
| --- | --- | --- | --- |
| 1 | One XFAIL (`@unittest.expectedFailure`) | `XFAIL <id>`; FAIL, ERROR and XPASS are also each rejected | **exit 1**, `XFAIL test_gatefixture.R.test_target` |
| 2 | Unrelated test skipped with the permitted reason "Windows NTFS process proof", count kept by a walker test passing | `skip outside the Windows-only inventory: …` and `Windows-only test did not skip off Windows: …` | **exit 1** |
| 3 | Required test removed and a lookalike added (total stays 254) | `missing required test …` | **exit 1** |
| 4 | Browser test missing | `missing browser test …` | **exit 1** |
| 5 | Unexpected Windows skip | `unexpected skip on Windows: …` | **exit 1** |
| + | Correct run, with or without the `tests.` prefix, and with additions | no problems | **exit 0**, `PASS` |
| + | Inventory tampering: unreviewed edit, 18 + 14 partition, unsorted list, prefixed ID | `InventoryError` | — |
| + | Duplicate ID after normalization | `duplicate test ID …` | — |

Focused run (local Linux): `python -B -m unittest tests.test_toolvault_ci_gate_policy -v` gives **17/17 OK** (`local-linux/local-policy-tests.log`). The same 17 tests also ran inside both CI suites; see §5.

## 5. Actual CI: run [#38152099343](https://github.com/VladChok/maya-toolkit/actions/runs/38152099343) on `ae357f3`

| Job / gate | Conclusion | Result |
| --- | --- | --- |
| **Linux** [job 114507479936](https://github.com/VladChok/maya-toolkit/actions/runs/38152099343/job/114507479936) (15:38:13–15:41:10) | **success** | |
| └ fixtures | PASS | |
| └ HTTP | PASS | 24/24 |
| └ suite (inventory v1) | PASS | **271 run = 239 PASS + 32 SKIP**. `required_present` 254/254. Skipped set = the 32 inventory IDs. **17 additions**, all `test_toolvault_ci_gate_policy`, all PASS. |
| └ P12 JS | PASS | 46/46 |
| **Windows** [job 114507479669](https://github.com/VladChok/maya-toolkit/actions/runs/38152099343/job/114507479669) (15:38:13–15:42:37), `core.autocrlf=true` | **success** | |
| └ fixtures with `--require-autocrlf` | PASS | |
| └ Windows-only tests | PASS | **32/32**, partition 19 handle-walker / 13 Generation Store |
| └ HTTP | PASS | 24/24 |
| └ suite (inventory v1) | PASS | **271/271 PASS, 0 SKIP**. `required_present` 254/254. 17 additions, all PASS. |
| └ P12 JS | PASS | 46/46 |

- Each gate record carries `head = ae357f3…` and `github_run = 38152099343`.
- The CI log shows a `TOOLVAULT GATE unit: FAIL` line. That line is printed by `test_problems_make_the_gate_exit_nonzero`, which exercises the failure branch of `write()` on purpose. It is test output, not a gate result.

**Local confirmation (not CI)**, Linux container at the committed `ae357f3` with a clean worktree:

- gate suite PASS: 239 PASS + 32 SKIP, 17 additions;
- `inventory-diff`: 271 discovered, 0 missing, 17 added;
- fixtures and HTTP gates PASS;
- JS 46/46.

## 6. Limitations

- **The 17 policy tests are not yet required.** They run and pass in CI, but they are additions outside inventory v1; the seed was fixed to the 254 tests at W3 HEAD. Making them required needs a reviewed **v2** inventory, which is proposed here and not done.
- **Branch protection is NOT AVAILABLE** on this plan (the API returns 403), so CI is not a required merge check.
- **The GitHub `windows-2022` runner is an administrator.** No new non-admin Windows run was made in W3.1; the non-admin local W3 result is unchanged, because product and tests are identical.
- **The push trigger now lists two branches**, W3 and W3.1. `workflow_dispatch` is unchanged.
- **The inventory enforces test IDs, not test bodies.** A required test whose assertions are weakened would still pass the gate; that is left to code review.
- **CI data came through the owner's workstation.** The cloud proxy blocks the Actions API, so metadata, logs and artifacts were fetched with the owner's authenticated `gh` (read-only `run view` / `run download`). They are stored unchanged. Check: no personal path or e-mail appears in them.
- **All HOLDs are unchanged:** C.4, live intake, Generation Store power-loss and adversary durability, Maya, production, merge into `main`, and PR #2 Draft.

## 7. Evidence index (`handoffs/toolvault-w3-1/`)

| Path | Content |
| --- | --- |
| `ci/run-38152099343/run.json` | Run and job metadata, with steps and conclusions |
| `ci/run-38152099343/run.log` | Complete log of both jobs |
| `ci/run-38152099343/gate-linux/*.json`, `gate-windows/*.json` | CI artifacts: the gate records |
| `local-linux/local-linux-suite.{json,log}` | Local gate suite at `ae357f3` |
| `local-linux/local-policy-tests.log` | The 17 focused policy tests |
| `local-linux/local-inventory-diff.json` | Reviewer diff, inventory vs discovered tests |

**STOP FOR FRIDAY REVIEW.**
