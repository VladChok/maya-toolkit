# W1 Task A — Windows Test Report

**Result:** **32/32 Windows-only tests PASS.** None was skipped, and none of the tests' own conditional skips was triggered.

Full suite: **248/248 PASS** on an LF checkout. On a default CRLF checkout it gives **246 PASS / 1 FAIL / 1 ERROR**; the cause is line-ending conversion (see §4) and is not a code regression.

**Pinned commit:** `2d12d361726f7fb79c6255a7372b59eff2c59f01` (PR #2 review head; product `ba09c72` + one handoff file)  
**Operator:** Maya Architect, through Desktop Commander on the owner's Windows workstation (linked device). Non-elevated user. No product, test or configuration edits.

## 1. Environment

| Item | Value |
| --- | --- |
| OS | Windows 10 Pro 22H2, `10.0.19045` (`platform`: `Windows-10-10.0.19045-SP0`), x64 |
| Shell | Windows PowerShell 5.1.19041.4957 |
| Python | CPython 3.13.15 (user install, `py -0p`: single 3.13 runtime) |
| Git | 2.55.0.windows.4. The system `core.autocrlf=true` is Git for Windows' default. |
| Playwright | 1.62.0 with Chromium (already installed; browser suites ran) |
| Privileges | `IsUserAnAdmin() = False` / `elevated=False`. Nothing was elevated, and no security setting was changed. |
| Temp volume | `%TEMP%` on local **NTFS** (all fixtures are created there by the tests themselves) |
| Workspace | Disposable `%TEMP%\toolvault-w1-20261011-082645\` with two fresh partial clones. The user's existing repositories, Maya folders and documents were not used for test execution. |

## 2. Commands

The checkouts were made from PowerShell in the disposable folder:

```powershell
git clone --no-checkout --filter=blob:none https://github.com/VladChok/maya-toolkit.git repo
git -C repo checkout --detach 2d12d361726f7fb79c6255a7372b59eff2c59f01           # default autocrlf=true
git -c core.autocrlf=false clone --no-checkout --filter=blob:none https://github.com/VladChok/maya-toolkit.git repo-lf
git -C repo-lf config core.autocrlf false
git -C repo-lf checkout --detach 2d12d361726f7fb79c6255a7372b59eff2c59f01        # byte-exact LF checkout
```

The tests were run from the repo root, with `PYTHONDONTWRITEBYTECODE=1` and `PYTHONIOENCODING=utf-8`:

```powershell
python -B ..\w1_runner.py win32 ..\win32-results.json      # the 32 named Windows-only tests
python -B ..\w1_runner.py full  ..\full-results.json       # unittest discover -s tests (CRLF checkout)
python -B ..\w1_runner.py full  ..\full-lf-results.json    # same, LF checkout
```

[`logs/w1_runner.py`](logs/w1_runner.py) is a thin `unittest` driver. It loads the 32 tests by exact name, or runs `discover("tests")`, and records each test's outcome and time plus the HEAD SHA and worktree cleanliness. It does not alter test logic. Both worktrees reported `git status --porcelain` empty before and after the runs.

**Harness error, recorded and not counted.** The first attempt loaded 0 tests (`ModuleNotFoundError: tests`), because the runner sits outside the repo and Python put the script folder, not the working directory, on `sys.path`. The fix was a single `sys.path.insert(0, os.getcwd())` line in the runner. Log: [`logs/harness-error-1-win32-console.log`](logs/harness-error-1-win32-console.log).

## 3. Windows-only subset: 32 named tests

Source: [`logs/win32-results.json`](logs/win32-results.json) and [`logs/win32-console.log`](logs/win32-console.log). Result: **32 run in 6.6 s, 32 PASS, 0 FAIL / ERROR / SKIP.**

| Group | Tests | Result |
| --- | --- | --- |
| Handle walker: `DirectoryBufferParserTests` (Windows ABI) | `test_exact_windows_abi_layout`, `test_valid_final_without_padding_and_two_record_chain`, `test_truncated_header_and_name_lengths`, `test_name_cannot_cross_next_record_boundary`, `test_next_offset_alignment_progress_and_buffer_bounds`, `test_bad_utf16_nul_and_short_name_length` | 6/6 PASS |
| Handle walker: `WindowsHandleWalkProof` (real NTFS) | `test_real_ntfs_metadata_only_unicode_and_nested_tree`, `test_real_ntfs_depth_entry_and_time_bounds`, `test_real_ntfs_file_access_denied_is_fail_closed`, `test_real_ntfs_directory_symlink_rejected`, `test_real_ntfs_junction_rejected`, `test_real_ntfs_concurrent_swap_to_external_symlink_rejected`, `test_real_ntfs_concurrent_file_replacement_rejected_by_identity`, `test_real_ntfs_missing_root_reports_win32_error`, `test_real_ntfs_long_name_when_supported`, `test_handle_closes_after_recursive_enumeration_error`, `test_child_handle_closes_after_recursive_depth_error`, `test_new_root_handle_closes_after_validation_error`, `test_mocked_identity_and_volume_mismatch_fail_closed` | 11/11 PASS (17 walker in total) |
| Generation Store NTFS process proofs (`GenerationStoreTests`) | `d01` fresh process after first publication; `d02`, `d03`, `d05`, `d06`, `d08`, `d09` external kill before build / after build / after file verification / after seal / during pointer transaction / after pointer commit; `d10` fresh process after every lineage publication; `d11` multiprocess reader stays pinned; `d13_d14` missing/truncated active on fresh process; `d17` fresh process rejects damaged sealed intent; `d18` missing/truncated control on reopen; `d18` damaged hot journal on disposable copies | 15/15 PASS |

**Conditional skips that could have fired but did not.** All were exercised for real:

- the NTFS volume check;
- the `icacls /deny` ACL;
- the directory symlink and file symlink (as a non-admin user, so symlink creation is permitted on this host);
- the `mklink /J` junction;
- the long name.

## 4. Full suite: 248 tests

| Run | Tests | PASS | FAIL | ERROR | SKIP | Wall time | Logs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| LF checkout (`core.autocrlf=false`) | 248 | **248** | 0 | 0 | 0 | 111.6 s | [`full-lf-results.json`](logs/full-lf-results.json), [`full-lf-console.log`](logs/full-lf-console.log) |
| Default Git for Windows checkout (`autocrlf=true`) | 248 | 246 | 1 | 1 | 0 | 110.9 s | [`full-results.json`](logs/full-results.json), [`full-console.log`](logs/full-console.log) |

On Windows, the full suite includes the 32 Windows-only tests and all browser suites: B, M1, L, S, v131 and I1.2.

**CRLF defect (new finding, P2, not a code regression).** In the `autocrlf=true` checkout, P10 fixture tests fail:

- ERROR: `test_toolvault_read_api.CatalogBehaviorTests.test_preview_is_literal_and_digest_checked` (`CatalogError 409 stale_source`).
- FAIL: `test_toolvault_read_api.HTTPTests.test_detail_evidence_and_preview` (409 ≠ 200).

`git ls-files --eol` shows `i/lf w/crlf` for `toolvault/fixtures/sources/sample.py.txt` and `catalog-v0.1.json`. The CRLF worktree bytes no longer match the fixture SHA-256 (worktree file `eec706…e4bf8`), so the P10 digest guard correctly refuses the preview.

The repo has no `.gitattributes`, so **a default Windows clone breaks the P10 fixture Code Preview** (fixture mode is the default provider). The same commit with `core.autocrlf=false` passes 248/248.

The fix belongs to W2 (outside this TAKE=0 task): add `.gitattributes` marking `toolvault/fixtures/**` as `-text`, or as `eol=lf`. This is a scope change for Friday to approve.

## 5. Observed side effects

- The tests created and removed their own fixtures under `%TEMP%` (`TemporaryDirectory`, `toolvault-private-*`, `toolvault-journal-copy-*`).
- After both full runs, there were no leftover `toolvault-*` or new `tmp*` folders in `%TEMP%` besides the W1 workspace.
- The ACL deny, symlinks and the junction were applied only inside per-test temporary roots and were removed by the tests.
- Child processes were spawned and killed by the D-series tests themselves. No stray `python` processes remained.
- No elevation, driver, service, registry or security-setting change.
- No Maya files, user documents or production data were scanned or modified.
- The W1 workspace (two clones, runner and logs) remains in `%TEMP%` and can be deleted by the owner.

## 6. Log integrity (SHA-256 of committed logs)

```
7e00d2d108038ee4ebdf93f486390bbd25fca9273fc0cf835bb6a21624998d88  logs/win32-results.json
469a30d827a7be98c520fe14f147e323e819656af9109f2d16c36b0600e30f0d  logs/win32-console.log
a27e095f71dc55f7979fbdeaabf2594ad7b0736297bf62ec9c0120fac68948c7  logs/full-results.json
0711eb5972bc2049845b322a05377f21b9b5ba8bd5bd950d0f773ba2120b8d44  logs/full-console.log
b5276edef68c1d5041598e0e65a4e0fcfdc910abc620a95137f9dc1f7c5b623f  logs/full-lf-results.json
672781a908f9b76f5911b0b6b6cbfc1e5f25f8dcde8d231e333aeaa5ace380d9  logs/full-lf-console.log
7d7addf7f1b85e732c34fce18198e87720ef1a7b70d016c2594928538cd8323c  logs/harness-error-1-win32-console.log
46f14b95c9427f7983f8190b5c99fac8736677c68283327f9565fc0bc15b54e0  logs/w1_runner.py
```

The logs were sanitized before export: the user profile path became `%USERPROFILE%` and the account name became `<user>`. Nothing else was changed.
