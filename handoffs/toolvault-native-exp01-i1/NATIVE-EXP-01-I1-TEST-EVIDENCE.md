# Native EXP-01 / I-1 — T1/T2 evidence

Pinned source: **8fcb80945453fe2e538dd86824454bd497d626ef**. Final run38241581162, attempt1.
Linux job114785230577, Windows job114785230134.
34 Native identities per OS; zero FAIL/ERROR/SKIP.
T1 includes fake opener/dependencies/Maya commands. Windows T2 uses actual Jobs, processes, sockets and Unicode paths.
Linux Job tests assert explicit unsupported behavior, not a Windows proof. T3 remains NOT RUN.

## Architect matrix

| Case | Evidence |
|---|---|
| N-1 | real identity, Job before execution, exact Registry bytes/health/URL |
| N-2 | missing/invalid config, invalid store identity, real exit/timeout,503, malformed health and injected failures |
| N-3 | foreign8765, matching foreign health/static with forged READY, wrong nonce/PID/port, duplicates/wildcards/mapped addresses, second-process binding and live routing |
| N-4 | ten opens, one child, debounce/BUSY/cancel, fake Maya one scriptJob |
| N-5 | same URL, false/raising browser opener, verified server retained |
| N-6 | idempotent close/restart/dead child, EOF/Job close, parent death after serving and before ResumeThread, exact completion before absent-listener assertion |
| N-7 | actual Unicode root/store/TEMP, spaces, apostrophe, Cyrillic |
| N-8 | loopback-only parent calls, minimal environment/isolated flags, child binding with reverse-DNS functions forbidden |
| N-9 | stdlib read-only launcher/no userSetup writes; real-user manifest equality is G4-only NOT RUN |
| N-10 / S-1 | AST bans/fixed shelf command, no backend/core import in launcher, source-preview404; hostile-name Maya visual case remains G4-only |
| S-2 | POST/PUT/PATCH/DELETE/OPTIONS405, no native/launch/execute routes |
| S-3 | fixed messages omit root/store/store-id; no raw stderr disclosure |
| S-4 | poisoned PYTHON/MAYA/proxy/token vars excluded, flags checked,100000 stderr bytes retain65536 |
| S-5 | exact CSP/READY/pinned Registry |
| C-1 | intentional nested failure still executes registered cleanup |
| R-1 | final full317-test gate,77 Chromium,46 JS,24 HTTP, fixtures; prior FAIL retained |

## Exact final test identities

| ID | Linux | Windows |
|---|---|---|
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_c1_cleanup_registered_before_mid_test_failure | PASS (0.371 s) | PASS (2.701 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_fingerprint_mismatch_fail_closed | PASS (0.364 s) | PASS (3.57 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_focus_rechecks_owner_health_before_debounce | PASS (0.358 s) | PASS (2.289 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_health_malformed_and_exact_contract | PASS (0.059 s) | PASS (2.272 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n1_real_identity_and_job_before_execution | PASS (0.364 s) | PASS (3.724 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n2_invalid_configuration | PASS (0.058 s) | PASS (3.04 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n2_invalid_store_identity_exits_before_ready | PASS (0.194 s) | PASS (1.761 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n2_missing_configuration_does_not_spawn | PASS (0.06 s) | PASS (2.425 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n2_real_child_exit_before_ready | PASS (0.068 s) | PASS (2.15 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n2_real_ready_timeout_cleanup | PASS (5.308 s) | PASS (7.649 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n2_registry_health_503_no_fallback | PASS (0.331 s) | PASS (3.836 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n3_actual_foreign_listener_rejected_before_health | PASS (0.054 s) | PASS (1.992 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n3_duplicate_and_wildcard_listeners_fail_closed | PASS (0.057 s) | PASS (2.118 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n3_forged_child_nonce_never_opens_browser | PASS (0.084 s) | PASS (2.637 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n3_forged_ready_matching_foreign_health_and_static | PASS (0.34 s) | PASS (4.87 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n3_ready_strict_invalid_and_forged_fields | PASS (0.054 s) | PASS (2.936 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n3_second_process_exclusive_endpoint_and_wildcards | PASS (0.32 s) | PASS (4.411 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n3_unrelated_port_collision_does_not_get_reused | PASS (0.356 s) | PASS (2.924 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n4_busy_during_start_and_close_cancels | PASS (0.324 s) | PASS (2.397 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n4_maya_layer_fake_one_script_job_no_maya_execution | PASS (0.43 s) | PASS (2.742 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n4_repeated_open_focus_debounce_one_child | PASS (0.456 s) | PASS (2.704 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n5_browser_failure_keeps_verified_server | PASS (0.588 s) | PASS (3.409 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n6_close_idempotent_restart_and_dead_child_focus | PASS (0.496 s) | PASS (3.351 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n6_eof_shutdown_and_job_close | PASS (0.304 s) | PASS (3.674 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n6_parent_killed_while_child_suspended_in_job | PASS (0.067 s) | PASS (2.846 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n6_parent_termination_owned_child_cleanup | PASS (0.409 s) | PASS (4.604 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n7_unicode_root_temp_store_paths | PASS (0.435 s) | PASS (4.858 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n8_child_binding_performs_no_reverse_dns | PASS (0.056 s) | PASS (2.519 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_n8_s4_environment_isolation_and_loopback_only | PASS (0.36 s) | PASS (2.705 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_s1_s3_no_catalog_execution_or_sensitive_messages | PASS (0.073 s) | PASS (2.06 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_s2_read_only_existing_routes_no_new_endpoints | PASS (0.368 s) | PASS (2.669 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_s4_stderr_retention_bounded_and_reader_cleanup | PASS (0.084 s) | PASS (2.643 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_t1_injected_identity_failures_cleanup_without_opener | PASS (1.222 s) | PASS (5.01 s) |
| test_toolvault_maya_native_launcher.NativeLauncherTests.test_t1_unexpected_probe_error_is_explicit_and_cleans_up | PASS (0.647 s) | PASS (4.686 s) |

Linux environment: Linux-6.17.0-1022-azure-x86_64-with-glibc2.39; Python3.13.16.
Windows environment: Windows-2022Server-10.0.20348-SP0; Python3.13.16, autocrlf=true.
Unchanged workflow installs Playwright1.56.0/Chromium. Native browser opener is fake.
Gate worktree_clean=false reflects generated untracked gate records; exact source diff is independently verified.

## Preserved development failures

Local first two-case security run: one PASS, one FAIL from an incorrectly broad whole-port assertion.
The required effective-endpoint proof and competing-wildcard routing/detection checks corrected that test.
Initial STOP interpretation was resolved by documentation and actual endpoint evidence, not a weakened security contract.
First hosted Linux Native cleanup failure is retained; exact-child pidfd replaced an unrelated pipe EOF.
Second hosted Linux L14 failure is retained without existing-file edits.
Local28-case and31-case full runs, staged Job/cleanup, injected dependency, no-DNS and corrected endpoint logs remain under evidence/local/.
Development shell parsing/UTF-8 metadata-script errors did not execute dependent tests because commands were fail-fast.
No SKIP or unfinished target is labeled as a Windows-specific PASS. Actual Maya assumptions remain NOT PROVEN.
