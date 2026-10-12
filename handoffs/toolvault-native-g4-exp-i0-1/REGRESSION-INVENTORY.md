# G4-EXP-I0.1 regression inventory

Pinned independent QA review: `6047411a73209f2415b3fc23aefe001c7e54d3af`. All 26 tests below are FAKE / AUTHORED_NOT_RUN. They extend the 72 original tests; the 44 Windows experiment IDs remain unchanged.

## QA-01

Exact counterexample: `QA01Resume.test_exact_failed_creation_settled_caller_exit_never_resumes`.

- `QA01Resume.test_exact_failed_creation_settled_caller_exit_never_resumes`
- `QA01Resume.test_success_resume_is_bound_to_exact_owned_target`
- `QA01Resume.test_resume_requires_target_and_handle_remaining_owned`
- `QA01Resume.test_failure_cannot_smuggle_success_target`

## QA-02

Exact counterexample: `QA02Chronology.test_exact_STOP0_retired11_cleanup9_never_Q_and_sticky`.

- `QA02Chronology.test_exact_STOP0_retired11_cleanup9_never_Q_and_sticky`
- `QA02Chronology.test_cleanup_cannot_predate_timely_terminal_event`
- `QA02Chronology.test_STOP_cannot_predate_latest_event`
- `QA02Chronology.test_chronology_is_global_across_attempts`
- `QA02Chronology.test_post_STOP10_return_exit_and_repeat_STOP_rejected`
- `QA02Chronology.test_retirement_request_deadline_latch_survives_timely_later_cleanup`

## QA-03

Exact counterexample: `QA03BoundQ.test_exact_BEFORE300_Q50_AFTER100_200_cannot_finalize`.

- `QA03BoundQ.test_exact_BEFORE300_Q50_AFTER100_200_cannot_finalize`
- `QA03BoundQ.test_foreign_session_epoch_and_BEFORE_rejected`
- `QA03BoundQ.test_premature_outstanding_ledger_cannot_issue_or_bind_Q`
- `QA03BoundQ.test_same_context_and_digest_from_different_ledger_has_no_authority`
- `QA03BoundQ.test_changed_ledger_revokes_Q_even_after_valid_AFTER`
- `QA03BoundQ.test_valid_BEFORE_Q_AFTER_and_capture_before_Q_rejected`
- `QA03BoundQ.test_copied_certificate_fields_do_not_restore_live_issuance`

## QA-04

Exact counterexample: `QA04LateReturn.test_exact_late_success_account_retire_cleanup_Q_then_AFTER`.

- `QA04LateReturn.test_exact_late_success_account_retire_cleanup_Q_then_AFTER`
- `QA04LateReturn.test_late_target_must_be_accounted_before_retirement_and_Q`
- `QA04LateReturn.test_internal_normalization_does_not_weaken_canonical_wire_schema`
- `QA04LateReturn.test_late_failure_has_no_resume_and_serializes_to_Q`

## QA-05

Exact counterexample: `QA05Timeout.test_exact_first_released_after_timeout_second_never_begins`.

- `QA05Timeout.test_exact_first_released_after_timeout_second_never_begins`
- `QA05Timeout.test_repeat_default_run_offline_is_permanently_blocked`
- `QA05Timeout.test_case_admission_checks_deadline_without_waiting_for_watchdog`
- `QA05Timeout.test_late_worker_completion_cannot_overwrite_INCOMPLETE`
- `QA05Timeout.test_admitted_thread_remains_alive_until_cooperative_release`

No test was executed. Static reference/count checks are recorded separately.
