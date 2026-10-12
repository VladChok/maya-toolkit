# G4-EXP-I0 matrix v2

All 44 REAL_WINDOWS cases are **NOT RUN**. Offline counterparts are **AUTHORED / NOT RUN**. Retain exact D1.2 IDs; replay rows revise their oracle to v2 per independent R1 review. No new campaign IDs or retries.

| ID | Oracle | Offline test | Runtime |
|---|---|---|---|
| O-29.W.native_observer_calibration | v1: release → matching OpEnd → native return → target accounting; retirement cannot substitute | ObserverCases.test_native_observer_calibration | NOT RUN |
| O-29.W.observer_missed_begin | v1: missing begin rejects pending; independent guard/trace/owned cleanup | ObserverCases.test_observer_missed_begin | NOT RUN |
| O-29.W.observer_events_lost | v1: actual bounded ETW loss required; zero loss cannot satisfy negative; no injected W substitution | ObserverCases.test_observer_events_lost | NOT RUN |
| O-29.W.observer_wrong_ttid | v1: real owned decoy-thread open rejected by TID + thread/process lifetime | ObserverCases.test_observer_wrong_ttid | NOT RUN |
| O-29.W.observer_unowned_target | v1: private sentinel file rejected; sentinel never adopted or cleaned | ObserverCases.test_observer_unowned_target | NOT RUN |
| O-29.W.observer_dies_guard_released | v1: independent guardian releases guard/stops only owned trace; opaque completion INCOMPLETE | ObserverCases.test_observer_dies_guard_released | NOT RUN |
| O-29.W.observer_guard_release_unproved | v1: release request/close is not proof; unresolved release forbids Q | ObserverCases.test_observer_guard_release_unproved | NOT RUN |
| O-29.W.preentry_pause_not_native | v1: pre-entry event pause rejected as native pending | ObserverCases.test_preentry_pause_not_native | NOT RUN |
| O-29.W.delayed_result_delivery_not_native | v1: native return/OpEnd before STOP defeats pending even with delayed delivery | ObserverCases.test_delayed_result_delivery_not_native | NOT RUN |
| O-14.W.collector_probe_separate_tokens | v1: Distinct approved P/C tokens and authenticated reverse local pipe | TransportPositives.test_collector_probe_separate_tokens | NOT RUN |
| O-15.W.valid_bound_collector_receipts | v1: Fresh independently authenticated BEFORE → verified Q → authenticated AFTER | TransportPositives.test_valid_bound_collector_receipts | NOT RUN |
| O-17.W.probe_denied_owner_simulation | v1: C reads simulated protected roots; P actual read denied; no real owner roots | TransportPositives.test_probe_denied_owner_simulation | NOT RUN |
| O-14.W.before_unapproved_collector_sid | v1: Actual OS SID differs from C, regardless of claimed fields | TransportNegatives.test_before_unapproved_collector_sid | NOT RUN |
| O-14.W.before_unapproved_collector_instance | v1: C SID with different retained PID/birth/image/instance is rejected | TransportNegatives.test_before_unapproved_collector_instance | NOT RUN |
| O-14.W.before_endpoint_squat | v1: Owned squatter at exact bootstrap endpoint; first-instance collision refuses, no adoption | TransportNegatives.test_before_endpoint_squat | NOT RUN |
| O-14.W.before_weak_endpoint_dacl | v1: Actual broader disposable kernel endpoint DACL rejects, no account/root ACL edits | TransportNegatives.test_before_weak_endpoint_dacl | NOT RUN |
| O-14.W.before_identification_query_denied | v1: Actual anonymous SQOS/query denial rejects; no widening privileges or token ACL | TransportNegatives.test_before_identification_query_denied | NOT RUN |
| O-14.W.before_forge_recomputed_digest | v1: Unauthorized P source recomputes digest; fresh OS authentication still rejects | TransportNegatives.test_before_forge_recomputed_digest | NOT RUN |
| O-14.W.before_altered_root_recomputed_digest_authenticated | v1: Registered C passes source; altered root/recomputed digest fails binding | TransportNegatives.test_before_altered_root_recomputed_digest_authenticated | NOT RUN |
| O-14.W.before_replay | v2: v2: accept frame, restart real receiver, reauthenticate C on fresh reviewed endpoint, resend still-fresh old frame; reject old authority, no expiry-only oracle | TransportNegatives.test_before_replay | NOT RUN |
| O-14.W.before_stale | v1: Actual monotonic age >30s, specimens aged in <=120s setup; AFTER captured only after valid BEFORE and Q | TransportNegatives.test_before_stale | NOT RUN |
| O-14.W.before_wrong_session | v1: Authenticated C, mismatched fixture session | TransportNegatives.test_before_wrong_session | NOT RUN |
| O-14.W.before_wrong_epoch | v1: Authenticated C, mismatched epoch | TransportNegatives.test_before_wrong_epoch | NOT RUN |
| O-14.W.before_wrong_probe_token | v1: Authenticated C, same P SID but mismatched approved AuthenticationId | TransportNegatives.test_before_wrong_probe_token | NOT RUN |
| O-14.W.before_wrong_root | v1: Authenticated C, wrong simulated volume/directory identity | TransportNegatives.test_before_wrong_root | NOT RUN |
| O-14.W.before_wrong_pins | v1: Authenticated C, altered pinned code/policy digest | TransportNegatives.test_before_wrong_pins | NOT RUN |
| O-14.W.before_wrong_nonce | v1: Authenticated C, wrong live challenge | TransportNegatives.test_before_wrong_nonce | NOT RUN |
| O-14.W.before_wrong_host | v1: Authenticated C, wrong local host/namespace; no host/VM acceptance | TransportNegatives.test_before_wrong_host | NOT RUN |
| O-14.W.after_unapproved_collector_sid | v1: Actual OS SID differs from C, regardless of claimed fields | TransportNegatives.test_after_unapproved_collector_sid | NOT RUN |
| O-14.W.after_unapproved_collector_instance | v1: C SID with different retained PID/birth/image/instance is rejected | TransportNegatives.test_after_unapproved_collector_instance | NOT RUN |
| O-14.W.after_endpoint_squat | v1: Owned squatter at exact bootstrap endpoint; first-instance collision refuses, no adoption | TransportNegatives.test_after_endpoint_squat | NOT RUN |
| O-14.W.after_weak_endpoint_dacl | v1: Actual broader disposable kernel endpoint DACL rejects, no account/root ACL edits | TransportNegatives.test_after_weak_endpoint_dacl | NOT RUN |
| O-14.W.after_identification_query_denied | v1: Actual anonymous SQOS/query denial rejects; no widening privileges or token ACL | TransportNegatives.test_after_identification_query_denied | NOT RUN |
| O-14.W.after_forge_recomputed_digest | v1: Unauthorized P source recomputes digest; fresh OS authentication still rejects | TransportNegatives.test_after_forge_recomputed_digest | NOT RUN |
| O-14.W.after_altered_root_recomputed_digest_authenticated | v1: Registered C passes source; altered root/recomputed digest fails binding | TransportNegatives.test_after_altered_root_recomputed_digest_authenticated | NOT RUN |
| O-14.W.after_replay | v2: v2: accept frame, restart real receiver, reauthenticate C on fresh reviewed endpoint, resend still-fresh old frame; reject old authority, no expiry-only oracle | TransportNegatives.test_after_replay | NOT RUN |
| O-14.W.after_stale | v1: Actual monotonic age >30s, specimens aged in <=120s setup; AFTER captured only after valid BEFORE and Q | TransportNegatives.test_after_stale | NOT RUN |
| O-14.W.after_wrong_session | v1: Authenticated C, mismatched fixture session | TransportNegatives.test_after_wrong_session | NOT RUN |
| O-14.W.after_wrong_epoch | v1: Authenticated C, mismatched epoch | TransportNegatives.test_after_wrong_epoch | NOT RUN |
| O-14.W.after_wrong_probe_token | v1: Authenticated C, same P SID but mismatched approved AuthenticationId | TransportNegatives.test_after_wrong_probe_token | NOT RUN |
| O-14.W.after_wrong_root | v1: Authenticated C, wrong simulated volume/directory identity | TransportNegatives.test_after_wrong_root | NOT RUN |
| O-14.W.after_wrong_pins | v1: Authenticated C, altered pinned code/policy digest | TransportNegatives.test_after_wrong_pins | NOT RUN |
| O-14.W.after_wrong_nonce | v1: Authenticated C, wrong live challenge | TransportNegatives.test_after_wrong_nonce | NOT RUN |
| O-14.W.after_wrong_host | v1: Authenticated C, wrong local host/namespace; no host/VM acceptance | TransportNegatives.test_after_wrong_host | NOT RUN |

Before negatives require zero protected writes/admissions; AFTER negatives require zero CLEAN_EXIT/final AFTER/deletion/next admission. Every expected negative requires independent completed fixture cleanup. Model rejections are not real negative PASS. Calibration is the first of nine observer cases, not extra setup. The three transport positives precede negatives. Replay rows require real process restart and fresh source authentication; model reconstruction tests do not satisfy W.

Setup ≤120s includes bounded stale aging, with stale AFTER captured after valid BEFORE and verified benign Q. Each case and its transitions/drainage/evidence ≤20s, STOP ≤t0+4, retirement request ≤STOP+5, Q or INCOMPLETE ≤STOP+10; total ≤1000s. Real restart time/freshness/campaign performance is NOT PROVEN. No available implementation executes this matrix.
