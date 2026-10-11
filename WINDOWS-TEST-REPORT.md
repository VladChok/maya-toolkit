# ToolVault W1-A — Windows backend QA report

## Scope and environment

- Pinned product commit: `2d12d361726f7fb79c6255a7372b59eff2c59f01`.
- Review branch: `review/toolvault-w1a-windows-qa-20261011`.
- Host: Windows 10 Pro 10.0.19045, x64; Python 3.13.15; SQLite 3.50.4; temporary volume NTFS.
- Definitive checkout used `core.autocrlf=false`; `toolvault/fixtures/sources/sample.py.txt` was LF and had SHA-256 `3988bcd0aa5fca5b6718c0110ea9faa6d9512b66cc80faf02bd0f61143548cff`, matching the pinned catalog.
- Runtime used `PYTHONDONTWRITEBYTECODE=1` and `-B`. `TEMP` and `TMP` pointed to a dedicated empty NTFS directory in the QA workspace.
- Product and test source files were not edited. The Git tracked-file diff was empty after the runs; the dedicated temporary directory was empty.

## Test safety review

The walker module creates a synthetic `TemporaryDirectory` and applies ACL, symlink, junction, long-name, and rename operations only inside it. The generation-store module creates `toolvault-private-*` stores in `tempfile.gettempdir()`; cleanup asserts the parent is that temp directory and the name has the expected prefix before `rmtree`. Its crash tests terminate only PIDs returned by their own `subprocess.Popen` calls. Damaged SQLite files and journals are in those disposable stores or copies. No user Maya tool root was supplied or scanned.

## Windows-only execution

The 19 handle-walker/ABI tests and 13 NTFS generation-store tests were identified from the Windows guards and the generation-store helper call sites, including the six crash tests that reach the helper indirectly. Both targeted groups passed in the definitive checkout; the same 32 tests passed again during full discovery.

| # | Test ID | Targeted result |
|---:|---|---|
| 1 | `tests.test_toolvault_windows_handle_walk.DirectoryBufferParserTests.test_bad_utf16_nul_and_short_name_length` | PASS |
| 2 | `tests.test_toolvault_windows_handle_walk.DirectoryBufferParserTests.test_exact_windows_abi_layout` | PASS |
| 3 | `tests.test_toolvault_windows_handle_walk.DirectoryBufferParserTests.test_name_cannot_cross_next_record_boundary` | PASS |
| 4 | `tests.test_toolvault_windows_handle_walk.DirectoryBufferParserTests.test_next_offset_alignment_progress_and_buffer_bounds` | PASS |
| 5 | `tests.test_toolvault_windows_handle_walk.DirectoryBufferParserTests.test_truncated_header_and_name_lengths` | PASS |
| 6 | `tests.test_toolvault_windows_handle_walk.DirectoryBufferParserTests.test_valid_final_without_padding_and_two_record_chain` | PASS |
| 7 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_child_handle_closes_after_recursive_depth_error` | PASS |
| 8 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_handle_closes_after_recursive_enumeration_error` | PASS |
| 9 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_mocked_identity_and_volume_mismatch_fail_closed` | PASS |
| 10 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_new_root_handle_closes_after_validation_error` | PASS |
| 11 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_concurrent_file_replacement_rejected_by_identity` | PASS |
| 12 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_concurrent_swap_to_external_symlink_rejected` | PASS |
| 13 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_depth_entry_and_time_bounds` | PASS |
| 14 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_directory_symlink_rejected` | PASS |
| 15 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_file_access_denied_is_fail_closed` | PASS |
| 16 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_junction_rejected` | PASS |
| 17 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_long_name_when_supported` | PASS |
| 18 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_metadata_only_unicode_and_nested_tree` | PASS |
| 19 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_missing_root_reports_win32_error` | PASS |
| 20 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_fresh_process_after_first_publication_d01` | PASS |
| 21 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_fresh_process_after_every_lineage_publication_d10` | PASS |
| 22 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_fresh_process_rejects_damaged_sealed_intent_d17` | PASS |
| 23 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_external_kill_before_build_d02` | PASS |
| 24 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_external_kill_after_build_d03` | PASS |
| 25 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_external_kill_after_file_verification_d05` | PASS |
| 26 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_external_kill_after_seal_d06` | PASS |
| 27 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_external_kill_during_pointer_transaction_d08` | PASS |
| 28 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_external_kill_after_pointer_commit_d09` | PASS |
| 29 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_multiprocess_reader_stays_pinned_d11` | PASS |
| 30 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_missing_and_truncated_active_fail_on_fresh_process_d13_d14` | PASS |
| 31 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_damaged_hot_journal_on_disposable_copies_d18` | PASS |
| 32 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_missing_and_truncated_control_fail_on_reopen_d18` | PASS |

Commands used from the repository root, after setting `TEMP` and `TMP` to the dedicated NTFS directory:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
py -3.13 -B -m unittest tests.test_toolvault_windows_handle_walk -v
$prefix = 'tests.test_toolvault_generation_store.GenerationStoreTests.'
$names = @(
  'test_fresh_process_after_first_publication_d01',
  'test_fresh_process_after_every_lineage_publication_d10',
  'test_fresh_process_rejects_damaged_sealed_intent_d17',
  'test_external_kill_before_build_d02',
  'test_external_kill_after_build_d03',
  'test_external_kill_after_file_verification_d05',
  'test_external_kill_after_seal_d06',
  'test_external_kill_during_pointer_transaction_d08',
  'test_external_kill_after_pointer_commit_d09',
  'test_multiprocess_reader_stays_pinned_d11',
  'test_missing_and_truncated_active_fail_on_fresh_process_d13_d14',
  'test_damaged_hot_journal_on_disposable_copies_d18',
  'test_missing_and_truncated_control_fail_on_reopen_d18'
)
$ids = $names | ForEach-Object { $prefix + $_ }
py -3.13 -B -m unittest @ids -v
py -3.13 -B -m unittest discover -s tests -p 'test_*.py' -v
```

Results: walker **19 PASS / 0 FAIL / 0 SKIP** in 0.044 s; generation store **13 PASS / 0 FAIL / 0 SKIP** in 5.639 s. Per-test durations were not measured.

## Full regression

| Run | Discovered | PASS | FAIL | ERROR | SKIP | Duration |
|---|---:|---:|---:|---:|---:|---:|
| Prior Linux audit, as supplied in the brief | 248 | 216 | 0 | 0 | 32 | not supplied |
| Initial Windows checkout with global `core.autocrlf=true` | 248 | 246 | 1 | 1 | 0 | 111.675 s |
| Definitive Windows checkout with `core.autocrlf=false` | **248** | **248** | **0** | **0** | **0** | 110.085 s |

The initial checkout converted the LF fixture `sample.py.txt` to CRLF. Its working-tree SHA-256 was `eec70699a01fe94b511a189d96f282b3962ba2bc2899f14ce57809da6c3e4bf8`, while the pinned catalog expects `3988bcd0aa5fca5b6718c0110ea9faa6d9512b66cc80faf02bd0f61143548cff`. Minimal reproduction: clone on Windows with `core.autocrlf=true`, run `test_toolvault_read_api.CatalogBehaviorTests.test_preview_is_literal_and_digest_checked` or `test_toolvault_read_api.HTTPTests.test_detail_evidence_and_preview`. Expected: source preview succeeds / HTTP 200. Actual: `CatalogError(409, stale_source)` / HTTP 409. A new checkout with `core.autocrlf=false` restored exact committed bytes and both tests passed. This is a checkout portability hazard; no product or test source was changed.

The definitive full-suite log contains four non-failing loopback HTTP server tracebacks, with WinError 10053 or 10054, during browser tests that cancel or close requests. The associated tests passed. These are recorded as diagnostic noise; they did not produce unittest failures or skips. Their origin is inferred from their position in the browser-test log and socket errors, not independently reproduced as a defect.

## Evidence and limits

- [Windows per-test JSON](windows-test-results.json): all 32 IDs, module, status, reason, and unmeasured duration.
- [Full-suite per-test JSON](qa-evidence/full-suite-results.json): all 248 IDs and statuses.
- [Walker raw log](qa-evidence/windows-walker.log), [generation raw log](qa-evidence/windows-generation.log), [definitive full-suite raw log](qa-evidence/full-suite.log), [redacted initial CRLF run log](qa-evidence/initial-crlf-full-suite.log).
- Logs replace the local user profile path with `<USER_ROOT>`. Test source files and the user’s Maya library were not accessed.
- The test result proves behavior on this Windows 10/NTFS/Python 3.13 environment and pinned SHA. It does not establish behavior on every Windows version, filesystem, Python version, or real Maya tool library.
- No P10/P11 backend defect was established by the definitive run. No source, schema, or recovery logic was modified.

**Conclusion: PASS WITH CONDITIONS.** W1-A execution and evidence criteria are met on the pinned SHA with byte-preserving checkout. Friday should account for the CRLF fixture portability hazard and the non-failing socket traces during broader integration review. This result does not authorize PR #2 merge or W2 work.
