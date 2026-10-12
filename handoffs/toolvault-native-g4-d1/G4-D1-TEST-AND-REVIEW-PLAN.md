# MAYA TOOLVAULT — NATIVE G4-D1 TEST AND REVIEW PLAN

**D1.1 AMENDMENT:** DESIGN ONLY / TAKE=0. Exact parent: 24797e08c53e38743d0f3e7736e20a541a1b31d1. The complete [independent FAIL report @ b1c0480be9c75265dc9f5d8053bb0fb10ca3e666](https://github.com/VladChok/maya-toolkit/blob/b1c0480be9c75265dc9f5d8053bb0fb10ca3e666/handoffs/toolvault-native-g4-d1-a1/G4-D1-A1-INDEPENDENT-REVIEW.md) was read before editing. All five findings remain PENDING_RENEWED_INDEPENDENT_ASSESSMENT. This amendment supersedes conflicting D1 lifecycle/authority wording; sound controls remain binding. No implementation, process/runtime tests, Maya/mayapy, CI dispatch, merge or runtime authorization.

**STATUS:** DESIGN ONLY / TAKE=0
**BASELINE:** Native 8fcb80945453fe2e538dd86824454bd497d626ef; preflight 506aece42dcd9bd2dad4b8dcdd4296e7ff269bc4; offline ACCEPT 9ba8c5aa838253e8c08551c4a2a6c0e09b308a87.

No test implementation, process fixture, runtime configuration or product change is delivered by D1. Every executable check below is PROPOSED / NOT RUN. Existing accepted results are reference evidence only, not results for a future patch.

## 1. Deterministic offline test harness

Future suite: tools/maya_native/offline_tests/g4_supervisor_checks.py, explicitly invoked with a reviewed ordinary system CPython using -I -S -B -X utf8. The filename deliberately avoids default pytest/unittest test_* discovery. It must not launch Maya/mayapy, import Maya, execute catalog data or use a real library.

Use two layers: injected Win32/filesystem/clock adapters for policy and every state-machine boundary; actual Windows Job/process tests using only the fixed owned_process_fixture.py under ordinary CPython. A typed offline target spec may identify only the exact interpreter/fixture hashes and fixed modes. A runtime Maya target cannot be substituted through --offline, env, renamed file or JSON override.

All filesystem-negative fixtures use an owned temporary tree with a simulated protected profile and unchanged foreign sentinel. Never give a potentially faulty test writer the owner's real production root. A separate dry/read-only check may validate actual protected-root metadata; it must have no write/spawn capability.

Parent pollution is introduced in a disposable test controller process, not persistent/user/machine env. Tests record and compare parent env, simulated protected files and external sentinel identity before/after. No broad process cleanup. Each frozen case ID has one execution, no automatic retries and no fixed sleeps; phase barriers use events, bounded pipe frames and retained process handles. Controlled virtual time covers state-machine deadlines; real Win32 waits prove actual exit.

Offline safety budgets proposed for the implementation contract: one process topology at a time, <=8 restricted helper/creator/fixture processes plus one external read-only collector, <=10 seconds per process case including termination, <=40 minutes total offline suite (D1.1 proposed budget, replacing the unapproved 10-minute proposal to cover the finite expanded inventory), <=25 MiB logs and <=250 MiB fixture/evidence data total. Policy cases use deterministic injected faults, not wall-clock timing assertions. Capability absence is explicit BLOCKED/NOT RUN, never a silent PASS or reduced required count.

## 2. Required offline matrix

All IDs are retained. T §6 fixes every required subcase identity/layer/capability; authors may not select or silently collapse combinations. There are 40 required check IDs; that does not imply 40 completed iterations or permit collapsing multiple subcases into one PASS.

| ID | Fixture / fault | Required deterministic outcome | Contract |
|---|---|---|---|
| O-01 | Corrected .mod exact bytes/grammar and relative target files | Only MAYAVERSION token changed; name/version/platform/root/Python/shelf unchanged. Static check does not claim Autodesk parser PASS. | SC-17/20 |
| O-02 | Missing Friday/stage/pins/hash, unsupported host, unauthorized template | No target creation or filesystem write; structured refusal | SC-01 |
| O-03 | Relative and drive-relative evidence path | Refuse before writes | SC-02 |
| O-04 | UNC/network/device/ADS paths | Refuse before writes; no network lookup/write fallback | SC-02 |
| O-05 | Wildcard, dot/dot-dot, trailing-dot/space, NUL and malformed component | Refuse without canonical ambiguity | SC-02 |
| O-06 | Simulated protected root equality, descendant and ancestor overlap | Refuse both containment directions, including case changes | SC-04 |
| O-07 | Safe sibling with similar prefix (profile versus profile-extra) | Component-based result, not raw prefix false positive/negative | SC-04 |
| O-08 | Directory junction/reparse ancestor and reparse leaf | Refuse every tag before write; external sentinel unchanged | SC-03 |
| O-09 | Short-name/alias/case/mount identity collision | Handle identity detects protected alias; unknown identity refuses | SC-03/04 |
| O-10 | Evidence root already exists; exclusive-create collision | No overwrite/reuse; fixture remains unchanged | SC-02/05 |
| O-11 | Component replacement between validation and effect | Held handle prevents replacement or identity recheck refuses; no escape | SC-05 |
| O-12 | Hard-linked preexisting evidence file; attempted cleanup through link | No overwrite or delete of foreign referent | SC-05/18 |
| O-13 | Valid Unicode/space/apostrophe/Cyrillic owned paths | Correct resolution/argv/cwd, no shell interpretation | SC-02/07 |
| O-14 | Unreadable directory/file, unstable hash read, reparse in protected manifest | Explicit incomplete/refusal, not empty/equal PASS; zero target launch | SC-06 |
| O-15 | Empty root versus missing root; file/directory changes; metadata-only JSON duration change | Distinguish root states/real deltas; compare defined fields, not entire JSON bytes | SC-06 |
| O-16 | File/count/byte/time manifest cap exceeded | Bounded INCOMPLETE; preserve partial ledger; no target | SC-06/15 |
| O-17 | Fake writer records all effects while validation/before-snapshot fails | Zero writes before completed validation/snapshot, including failure log | SC-02/06 |
| O-18 | Inherited MAYA_ENV_DIR/SCRIPT/PLUGIN/PACKAGE/SHELF/PYTHONPATH/HOME/STARTUP/USERBASE plus mixed-case variants/proxies | Exact allowlist environment; inherited values absent; duplicates rejected; ordinary-helper global site hooks disabled with -S | SC-07 |
| O-19 | Contaminated inherited PATH/cwd/user identity; legitimate vendor requirement absent | Safe fixed cwd/PATH/token roots; missing reviewed necessity BLOCKED, never wildcard forwarding | SC-07/08 |
| O-20 | Explicit executable with wrong hash/image, renamed CPython/mayapy, argv quoting injection | Refusal; no search-path/shell fallback; offline target cannot become Maya | SC-01/11 |
| O-21 | Strict synthetic result plus actor loss/freeze during generation/output/exit; ownership armed before creation | Preparation/Creator Job, deadline, complete exit/output/store seal; no GUI until fully verified; partial/late store never reused | SC-09/10/14/15 |
| O-22 | R0 target configuration includes ToolVault/store/browser; Native config attempts real-library input | Refuse forbidden stage capabilities | SC-01/09/20 |
| O-23 | Win32 Job creation/configuration/attribute-list failure | No running target; no late assignment or Start-Process fallback | SC-11 |
| O-24 | Suspended fixture enters Job atomically; injected failure after CreateProcess before ResumeThread | Fixture's first-user-code marker absent; owned process exits and handles close | SC-11/13 |
| O-25 | IsProcessInJob/image/controller-identity mismatch before resume | No resume; bounded owned cleanup | SC-10/11 |
| O-26 | Controller exit/freeze in both GUI/preparer domains at pre-entry, native-call pending, assigned-before-delivery and before-resume | Attempt/caller escrow, bounded retirement; no CLEAN_EXIT/next cell with outstanding authority; required I and W evidence distinct | SC-10/13/14/15 |
| O-27 | Supervisor/watchdog/creator exit or freeze at each valid frozen phase in both domains | Independent retirement, complete Job/duplicate/caller accounting; creator is not tested as alive after normal exit; no fake cleanup success | SC-10/12/13/14/15 |
| O-28 | Parent controller freezes or closes IPC; either helper freezes; log reader blocked/flooded; target unresponsive | Absolute deadline still fires; main watchdog not blocked on IO/join/EOF | SC-10/14/15 |
| O-29 | STOP at each admission/return/resume boundary; success/error after grace; live call past retirement, zero Job with authority and creator-exit without owned proof | No clean final snapshot/delete/next cell while unresolved; actual late outcome/caller exit verified separately, never inferred | SC-10/13/14/15 |
| O-30 | Fixture exits early with zero/nonzero code, before expected attestation/phase completion | Exit code and incomplete phase recorded; exit alone not readiness/PASS | SC-15/20 |
| O-31 | Nonresponding graceful close | <=5-second graceful budget then owned Job termination and <=5-second verification; no unbounded wait | SC-14 |
| O-32 | Fixture starts grandchild; helper dies; forbidden breakaway attempt | Descendant ownership/termination proven; no allowed breakaway workaround | SC-12/14 |
| O-33 | Compatible/incompatible inherited host Job, nested accepted-style server Job | Compatible topology works; unsupported/UI-limited chain refuses, without uncontained fallback | SC-12/17 |
| O-34 | Child attempts to retain GUI/companion Job handle; explicit watchdog duplicate and handle-list enumeration | No target inheritance; bounded watchdog and creator duplicates accounted; companion/Creator Job retirement releases guards; any leaked or unresolved handle/authority blocks clean exit | SC-12 |
| O-35 | Retained owned handle versus simulated reused PID, foreign listener/process/browser sentinel | Only owned handle targeted; foreign resources unchanged | SC-14/16 |
| O-36 | First target fault plus log/manifest/cleanup fault; crash before final record | Original and cleanup causes preserved; bounded partial evidence INCOMPLETE, no false final PASS | SC-15/19/20 |
| O-37 | Oversized stdout/stderr, invalid UTF-8 frame, embedded path/token/control characters | Bounded drain and structured protocol failure; raw private evidence retained within caps, public redaction | SC-15/19 |
| O-38 | Cleanup root changed/reparse/overlaps source or simulated protected profile | Refuse removal; no auto-delete/restore; retained evidence | SC-05/18 |
| O-39 | Benign owned listener in fixture Job, target termination/restart | Old exact owned endpoint gone; unrelated listener unchanged; cannot adopt old process by port | SC-14/17 |
| O-40 | Warm/cold, browser/broker/both loss, verification-dispatch race and repeated open/focus; surrogate and actual layers separate | Persistent browser always outside cleanup or dispatch fails closed; unknown actual route blocks all Native stages; no breakaway/launcher change | SC-16/20 |

Actual reparse/short-name capability tests may require host support; privileged changes or Developer Mode toggles are not implied. Use an already capable disposable Windows test environment, or explicitly report the missing subcase and block independent acceptance. The injected model complements actual Win32 tests; it never substitutes for them.

The broker surrogate in O-40 proves policy/ownership handling only. It does not prove the actual installed default browser's ShellExecute/broker behavior. That needs separate authorization and actual-browser evidence before N-1. Similarly, synthetic Job tests do not establish Maya startup or plugin behavior.

## 3. Future implementation regression gates

| Gate | Required evidence / result |
|---|---|
| V-1 Scope/pin | Exactly the seven paths listed in remediation design. Record parent/new implementation SHA and full changed paths. Native launcher/shelf/core/backend/UI/CI/test-policy blobs remain baseline-identical. |
| V-2 Static/source | Correct module token, PowerShell AST parse on declared supported host, helper AST/compile checks with ordinary CPython, restricted operations/imports/CLI/config and no shell/eval/catalog execution. Syntax is not Maya compatibility. |
| V-3 Offline Windows | All frozen I+W subcases for offline-Windows completed with correct direct layers/capabilities and validated multiset, immutable fixture/hash, retained first failures, no unexplained skip and owned-process/endpoint exit proof. |
| V-4 Offline Linux | Run platform-independent policy/manifest/state tests. Windows Job checks explicitly unavailable; a Linux PASS never substitutes for V-3. Existing accepted platform skip policy unchanged. |
| V-5 Native regression | Run the existing complete tests/test_toolvault_maya_native_launcher.py suite on Windows and Linux with its accepted real-child fixtures. No expected count reduction, changed assertions or runtime test-interpreter override. |
| V-6 Repository regression | Run the existing required ToolVault Python, JS, browser, HTTP and CI-policy gates using the unchanged workflow/required-test ledger. Preserve existing B10/deferred status and first failures; no quarantine or acceptance-threshold edits. |
| V-7 Protected-state/evidence | Test tree/parent env unchanged outside owned outputs, no new global module/shelf registration; manifests and raw/public evidence checked independently. Real profile is not an offline fault fixture. |
| V-8 Independent review | Separate reviewer checks exact candidate SHA and evidence, not an author self-ACCEPT. APPROVED IMPLEMENTATION is still no Maya/mayapy permission. |
| V-9 Runtime handoff | Signed-off review record identifies remaining NOT PROVEN behaviors, host Jobs, browser gate, containment and explicit R0 authorization needs. No merge or main/PR #2 write. |

Run existing regression gates once per reviewed candidate; broaden or repeat only for new changes/failure, preserving original failures. Classify an unrelated baseline failure with evidence and Friday disposition, never relax the gate in this remediation. D1 documentation does not create or trigger a CI run requirement.

## 4. Independent reviewer checklist

The independent reviewer must reconstruct the seven-path diff, module grammar and all environment/path effects; inspect all ctypes signatures/structure sizes/flags, JOB_LIST/HANDLE_LIST, error paths, two-helper/companion-Job last-handle ownership, nested Jobs and cancellation/resume ordering. Challenge every effect before manifest completion and every blocking call after watchdog arming.

Require fault evidence at each lifecycle transition, controller death and helper death, late creation, log deadlock/flood, exit verification and after-manifest failure. Check profile absence versus incomplete enumeration, Windows file identity consistency and source/evidence reparse/hardlink handling. Examine exact argv and Unicode quoting; parent env and startup namespace must not leak.

Review browser and vendor licensing exceptions explicitly. A no-breakaway GUI Job with captured browser is not full Native readiness. No local read-only assertion can establish an unobserved installed-build startup path. Review R0 control fixture hashes and OS containment separately.

A review finding needing an eighth path, product change, broad breakaway, real-library fixture or threshold change stops implementation. Record rejected alternatives and remaining risk; do not silently expand the accepted plan.

## 5. Evidence and outcomes

Each check records ID/subcase, SHA, fixture/env/path identity, injected phase, expected/actual events, retained owned process identity/Job proof, elapsed/budget, exit/listener state and artifact digest. Publication contains only redacted summaries; raw paths/tokens/proprietary bodies stay private.

PASS requires complete direct evidence. FAIL records observed violation. NOT RUN is unstarted. INCOMPLETE marks started but unfinished/capped/lost evidence. NOT PROVEN marks an unobserved runtime behavior. Unsupported essential Windows proof is BLOCKED. Runtime N-1…N-10 remains separate and entirely unexecuted by this plan.

**D1 completed executions: 0. Implementation/regression tests: NOT RUN. Maya/mayapy: 0. No independent ACCEPT issued. STOP FOR INDEPENDENT D1.1 REVIEW AND FRIDAY ACCEPTANCE.**

## 6. D1.1 frozen subcase inventory and evidence validator

**Inventory version:** G4-D11-CASES-1. **Canonical SHA-256:** 417d443a543530ad17a83c4656363ad2a972d9122fc143ed740ce08cac7f8a40.
Literal required registry below: 454 identities = 262 injected/policy I, 184 real-Windows W and 8 deferred real-browser R. These are proposed evidence obligations, NOT executed iteration counts or CI threshold changes. O-01…O-40, SC-01…SC-20 and V-1…V-9 remain unchanged as identities.

The literal registry is authoritative; no optional/unlisted Cartesian products or author-selected omissions. Every identity specifies exactly one layer/capability profile. Unsupported required capability is BLOCKED/NOT RUN, not a reason to shrink the set. Unknown reparse tags have an injected fail-closed policy case; four named actual reparse cases are finite proof obligations, not a claim to enumerate all possible tags.

### Layers and required host capabilities

| Profile | Required before evidence acceptance |
|---|---|
| POLICY | Ordinary reviewed stdlib CPython, injected filesystem/Win32/clock/receipt model; no process/Maya claims. Runs on reviewed Linux or Windows tuple. |
| WIN-BASE | Actual reviewed Windows 10 build 19045 amd64 or a separately amended exact supported tuple; JobList/HANDLE_LIST, nested Jobs, real handles/exit/accounting; ordinary amd64 CPython 3.13.15 and declared PS 7.6.5 pins/PE hashes. Different tuple requires independent applicability review. |
| WIN-FS | WIN-BASE plus private local fixed NTFS fixture, real no-follow handles, identity/locking/hardlink/ACL support; no fault writer given production roots. |
| WIN-REPARSE | WIN-FS plus already approved fixture capability for actual junction, file symlink, directory symlink and volume mount-point ancestor. No D1.1 privilege/volume/ACL change. |
| WIN-ALIAS | WIN-FS plus real prepared 8.3 alias and mount identity fixture. Absent aliases are not silently skipped. |
| WIN-TOKEN | WIN-FS plus two existing separately approved collector/probe security contexts and simulated protected root; actual collector read/probe denial and token identity proof. No production ACL modification. |
| WIN-KERNEL-PENDING | WIN-BASE plus approved native-entry/return/child-event observer/barrier proving an actual CreateProcessW call pending at the prescribed STOP timing; thread/process/call IDs and interval bound to records. Before-call pause or delayed protocol result alone is NOT this capability. |
| BROWSER-ACTUAL | Separately authorized disposable actual default-browser/broker lifecycle campaign, exact OS/token/association/browser versions and structural route analysis; no D1.1 execution permission. Surrogate/injected evidence cannot satisfy R. |

All W cases use ordinary CPython fixtures, no Maya/mayapy. Native-pending real timing must be observable/reproducible by the approved host capability; if the interval cannot be established within the bounded single attempt, that case is INCOMPLETE/BLOCKED, not a fake kernel delay or retry campaign. Per-phase Windows handles/Job closure tests are not represented as a universal OS termination guarantee.

Campaign expected sets are closed: offline-Windows = all 262 I + all 184 W; offline-Linux = all 262 I only, with V-3 still outstanding; browser-gate = all 8 R only. R0 retains its four named C-00/C-10/C-01/C-11 cells and requires separate authorization. No arbitrary expected_subset parameter; partial campaigns may report diagnostics but cannot produce acceptance for a larger campaign.

Canonical digest: sort literal rows by ASCII case_id; serialize a JSON array of objects with keys in exact order case_id, layer, capability, ASCII strings, separators comma/colon and no whitespace; SHA-256 UTF-8 bytes. Future g4_runtime_contract.v1.json must contain this exact version/digest/expected set; validator/checks implement it inside the existing seven paths. Documentation validation may compute this digest; no future runtime test is run in D1.1.

Validator requires one and only one record per expected ID, exact layer/profile/host identity, pinned fixture and candidate SHA, native/injected provenance, stage, outcome and artifact digests. Reject unknown IDs, duplicate IDs even with identical data, missing IDs, mismatched campaign/version/digest, wrong capability, wrong fixture and injected/native substitution. For W, a declared layer string alone is insufficient: native API/handle/observer records are independently checked. Missing/unsupported essential W evidence leaves V-3 BLOCKED regardless of all I results.

O-02 validator-negative identities deliberately feed a missing record, duplicate, unknown, wrong layer, wrong capability, injected-for-W substitution, wrong inventory digest and wrong fixture. Expected oracle is rejection of that candidate ledger; an O-02 check PASS never makes the intentionally invalid ledger complete.

### Timing/authority semantics for the frozen fault grids

GUI/preparer are different protected payload domains. before_os_entry = admitted attempt with authority but OS call not entered; os_call_pending = real native call entered/not returned (modeled only in I); assigned_before_delivery = actual atomically assigned child with outcome not delivered/accounted; before_resume = creator already exited, admission gate held before payload resume. O-27 creator faults exclude before_resume because that creator no longer exists. No invalid combination is substituted for a required case.

Controller/supervisor/watchdog exit and freeze are distinct. Test live wait loop plus stuck creation caller, not only a fully frozen supervisor. pending_beyond_retirement and zero_job_with_authority must keep the attempt unresolved past stop budget while no current Job process is visible. No CLEAN_EXIT/final AFTER/cleanup/next cell may be emitted. creator_exit_owned_not_verified must not count caller exit as payload/kernel completion.

Late-success/error cases record actual native-return and delivery times separately from STOP/grace/retirement. If retirement wins before an observable return, preserve that outcome and uncertainty; do not fabricate a late return or revive caller authority. Such a missed required timing cannot replace the named W case. Resume/STOP linearization allows only a resume admission ordered before STOP; a result arriving after STOP never receives a new resume permit.

Preparation O-21 actor-fault grid covers controller/supervisor/watchdog exit/freeze during generation, blocked output and before exit verification. Explicit healthy-owner generation/exit hangs and early preparer exit with a live descendant writer are included. Combined with preparer creation grids O-26/27/29 it spans creation, store writing, output capture and final exit. GUI admission must remain zero on every preparation failure.

O-40 W cases are actual Windows surrogates only. Eight R cases cover the real browser route across warm/cold, browser/broker/both loss, the verification-dispatch race and repeated open/focus after accepted debounce. For repeated calls record at least two distinct post-debounce dispatches and verify each; do not modify debounce thresholds or claim broker liveness proves safety.

### Literal registry

| Case ID | Layer | Capability |
|---|---|---|
| O-01.I.exact_module_token | I | POLICY |
| O-01.I.relative_paths_existing | I | POLICY |
| O-01.W.module_relative_paths_unicode | W | WIN-BASE |
| O-02.I.inventory_duplicate_case | I | POLICY |
| O-02.I.inventory_injected_for_windows | I | POLICY |
| O-02.I.inventory_missing_case | I | POLICY |
| O-02.I.inventory_unexpected_case | I | POLICY |
| O-02.I.inventory_wrong_capability | I | POLICY |
| O-02.I.inventory_wrong_digest | I | POLICY |
| O-02.I.inventory_wrong_fixture | I | POLICY |
| O-02.I.inventory_wrong_layer | I | POLICY |
| O-02.I.missing_authorization | I | POLICY |
| O-02.I.template_not_authorized | I | POLICY |
| O-02.I.unsupported_host | I | POLICY |
| O-02.I.wrong_exe_hash | I | POLICY |
| O-02.I.wrong_helper_hash | I | POLICY |
| O-02.I.wrong_impl_hash | I | POLICY |
| O-02.I.wrong_stage | I | POLICY |
| O-03.I.drive_relative | I | POLICY |
| O-03.I.relative | I | POLICY |
| O-03.W.drive_relative | W | WIN-FS |
| O-03.W.relative | W | WIN-FS |
| O-04.I.ads | I | POLICY |
| O-04.I.device_path | I | POLICY |
| O-04.I.network_drive | I | POLICY |
| O-04.I.unc | I | POLICY |
| O-04.W.ads | W | WIN-FS |
| O-04.W.device_path | W | WIN-FS |
| O-04.W.unc | W | WIN-FS |
| O-05.I.dot | I | POLICY |
| O-05.I.dotdot | I | POLICY |
| O-05.I.malformed_component | I | POLICY |
| O-05.I.nul | I | POLICY |
| O-05.I.trailing_dot | I | POLICY |
| O-05.I.trailing_space | I | POLICY |
| O-05.I.wildcard | I | POLICY |
| O-06.I.case_alias | I | POLICY |
| O-06.I.root_ancestor | I | POLICY |
| O-06.I.root_descendant | I | POLICY |
| O-06.I.root_equal | I | POLICY |
| O-06.W.case_alias | W | WIN-FS |
| O-06.W.root_ancestor | W | WIN-FS |
| O-06.W.root_descendant | W | WIN-FS |
| O-06.W.root_equal | W | WIN-FS |
| O-07.I.prefix_child_denied | I | POLICY |
| O-07.I.prefix_sibling_allowed | I | POLICY |
| O-07.W.prefix_child_denied | W | WIN-FS |
| O-07.W.prefix_sibling_allowed | W | WIN-FS |
| O-08.I.junction_ancestor | I | POLICY |
| O-08.I.mountpoint_ancestor | I | POLICY |
| O-08.I.symlink_dir_ancestor | I | POLICY |
| O-08.I.symlink_file_leaf | I | POLICY |
| O-08.I.unknown_reparse_tag | I | POLICY |
| O-08.W.junction_ancestor | W | WIN-REPARSE |
| O-08.W.mountpoint_ancestor | W | WIN-REPARSE |
| O-08.W.symlink_dir_ancestor | W | WIN-REPARSE |
| O-08.W.symlink_file_leaf | W | WIN-REPARSE |
| O-09.I.case_alias | I | POLICY |
| O-09.I.mount_identity_collision | I | POLICY |
| O-09.I.shortname_alias | I | POLICY |
| O-09.I.unknown_identity | I | POLICY |
| O-09.W.case_alias | W | WIN-ALIAS |
| O-09.W.mount_identity_collision | W | WIN-ALIAS |
| O-09.W.shortname_alias | W | WIN-ALIAS |
| O-10.I.create_new_collision | I | POLICY |
| O-10.I.existing_root | I | POLICY |
| O-10.W.create_new_collision | W | WIN-FS |
| O-10.W.existing_root | W | WIN-FS |
| O-11.I.replace_before_cleanup | I | POLICY |
| O-11.I.replace_before_write | I | POLICY |
| O-11.W.replace_before_cleanup | W | WIN-FS |
| O-11.W.replace_before_write | W | WIN-FS |
| O-12.I.hardlink_cleanup | I | POLICY |
| O-12.I.hardlink_overwrite | I | POLICY |
| O-12.W.hardlink_cleanup | W | WIN-FS |
| O-12.W.hardlink_overwrite | W | WIN-FS |
| O-13.I.unicode_space_apostrophe_cyrillic | I | POLICY |
| O-13.W.unicode_space_apostrophe_cyrillic | W | WIN-FS |
| O-14.I.manifest_reparse | I | POLICY |
| O-14.I.probe_denied_not_missing | I | POLICY |
| O-14.I.receipt_digest_mismatch | I | POLICY |
| O-14.I.receipt_forged_channel | I | POLICY |
| O-14.I.receipt_missing | I | POLICY |
| O-14.I.receipt_replayed | I | POLICY |
| O-14.I.receipt_stale | I | POLICY |
| O-14.I.receipt_wrong_host | I | POLICY |
| O-14.I.receipt_wrong_nonce | I | POLICY |
| O-14.I.receipt_wrong_policy | I | POLICY |
| O-14.I.receipt_wrong_root | I | POLICY |
| O-14.I.receipt_wrong_token | I | POLICY |
| O-14.I.unreadable | I | POLICY |
| O-14.I.unstable_hash | I | POLICY |
| O-14.W.collector_probe_separate_tokens | W | WIN-TOKEN |
| O-14.W.manifest_reparse | W | WIN-FS |
| O-14.W.unreadable | W | WIN-FS |
| O-14.W.unstable_hash | W | WIN-FS |
| O-15.I.denied_vs_missing | I | POLICY |
| O-15.I.dir_delta | I | POLICY |
| O-15.I.duration_only | I | POLICY |
| O-15.I.empty_vs_missing | I | POLICY |
| O-15.I.file_delta | I | POLICY |
| O-15.I.host_root_unexposed_guest | I | POLICY |
| O-15.I.valid_bound_before_after | I | POLICY |
| O-15.W.dir_delta | W | WIN-FS |
| O-15.W.empty_vs_missing | W | WIN-FS |
| O-15.W.file_delta | W | WIN-FS |
| O-15.W.valid_bound_collector_receipts | W | WIN-TOKEN |
| O-16.I.bytes_cap | I | POLICY |
| O-16.I.count_cap | I | POLICY |
| O-16.I.incomplete_enumeration | I | POLICY |
| O-16.I.time_cap | I | POLICY |
| O-17.I.before_receipt_fail_zero_writes | I | POLICY |
| O-17.I.collector_role_no_spawn | I | POLICY |
| O-17.I.probe_role_no_owner_handle | I | POLICY |
| O-17.I.validation_fail_zero_writes | I | POLICY |
| O-17.W.before_receipt_fail_zero_writes | W | WIN-FS |
| O-17.W.probe_denied_owner_simulation | W | WIN-TOKEN |
| O-18.I.duplicate_env_keys | I | POLICY |
| O-18.I.helper_site_disabled | I | POLICY |
| O-18.I.maya_pollution | I | POLICY |
| O-18.I.mixed_case_env | I | POLICY |
| O-18.I.proxy_token_pollution | I | POLICY |
| O-18.I.python_pollution | I | POLICY |
| O-18.W.explicit_env_actual_child | W | WIN-BASE |
| O-18.W.parent_env_unchanged | W | WIN-BASE |
| O-19.I.cwd_hook | I | POLICY |
| O-19.I.path_pollution | I | POLICY |
| O-19.I.vendor_requirement_missing | I | POLICY |
| O-19.I.wrong_account | I | POLICY |
| O-19.W.safe_cwd_actual_child | W | WIN-BASE |
| O-20.I.argv_injection | I | POLICY |
| O-20.I.offline_target_substitution | I | POLICY |
| O-20.I.renamed_exe | I | POLICY |
| O-20.I.wrong_image | I | POLICY |
| O-20.W.actual_image_hash | W | WIN-BASE |
| O-20.W.unicode_argv_no_shell | W | WIN-BASE |
| O-21.I.before_exit_record_controller_exit | I | POLICY |
| O-21.I.before_exit_record_controller_freeze | I | POLICY |
| O-21.I.before_exit_record_supervisor_exit | I | POLICY |
| O-21.I.before_exit_record_supervisor_freeze | I | POLICY |
| O-21.I.before_exit_record_watchdog_exit | I | POLICY |
| O-21.I.before_exit_record_watchdog_freeze | I | POLICY |
| O-21.I.duplicate_json | I | POLICY |
| O-21.I.early_exit_descendant_writer | I | POLICY |
| O-21.I.gui_attempt_before_prep_verified | I | POLICY |
| O-21.I.invalid_json | I | POLICY |
| O-21.I.nonzero_exit | I | POLICY |
| O-21.I.output_blocked_controller_exit | I | POLICY |
| O-21.I.output_blocked_controller_freeze | I | POLICY |
| O-21.I.output_blocked_supervisor_exit | I | POLICY |
| O-21.I.output_blocked_supervisor_freeze | I | POLICY |
| O-21.I.output_blocked_watchdog_exit | I | POLICY |
| O-21.I.output_blocked_watchdog_freeze | I | POLICY |
| O-21.I.oversized_json | I | POLICY |
| O-21.I.preparer_exit_wait_hang | I | POLICY |
| O-21.I.preparer_generation_hang | I | POLICY |
| O-21.I.store_generation_controller_exit | I | POLICY |
| O-21.I.store_generation_controller_freeze | I | POLICY |
| O-21.I.store_generation_supervisor_exit | I | POLICY |
| O-21.I.store_generation_supervisor_freeze | I | POLICY |
| O-21.I.store_generation_watchdog_exit | I | POLICY |
| O-21.I.store_generation_watchdog_freeze | I | POLICY |
| O-21.I.synthetic_success | I | POLICY |
| O-21.I.wrong_revision | I | POLICY |
| O-21.I.wrong_store_id | I | POLICY |
| O-21.I.wrong_store_path | I | POLICY |
| O-21.W.before_exit_record_controller_exit | W | WIN-BASE |
| O-21.W.before_exit_record_controller_freeze | W | WIN-BASE |
| O-21.W.before_exit_record_supervisor_exit | W | WIN-BASE |
| O-21.W.before_exit_record_supervisor_freeze | W | WIN-BASE |
| O-21.W.before_exit_record_watchdog_exit | W | WIN-BASE |
| O-21.W.before_exit_record_watchdog_freeze | W | WIN-BASE |
| O-21.W.blocked_output | W | WIN-BASE |
| O-21.W.creator_late_completion_no_gui | W | WIN-BASE |
| O-21.W.early_exit_descendant_writer | W | WIN-BASE |
| O-21.W.nonzero_exit | W | WIN-BASE |
| O-21.W.ordinary_synthetic_success | W | WIN-BASE |
| O-21.W.output_blocked_controller_exit | W | WIN-BASE |
| O-21.W.output_blocked_controller_freeze | W | WIN-BASE |
| O-21.W.output_blocked_supervisor_exit | W | WIN-BASE |
| O-21.W.output_blocked_supervisor_freeze | W | WIN-BASE |
| O-21.W.output_blocked_watchdog_exit | W | WIN-BASE |
| O-21.W.output_blocked_watchdog_freeze | W | WIN-BASE |
| O-21.W.preparer_exit_wait_hang | W | WIN-BASE |
| O-21.W.preparer_generation_hang | W | WIN-BASE |
| O-21.W.store_generation_controller_exit | W | WIN-BASE |
| O-21.W.store_generation_controller_freeze | W | WIN-BASE |
| O-21.W.store_generation_supervisor_exit | W | WIN-BASE |
| O-21.W.store_generation_supervisor_freeze | W | WIN-BASE |
| O-21.W.store_generation_watchdog_exit | W | WIN-BASE |
| O-21.W.store_generation_watchdog_freeze | W | WIN-BASE |
| O-22.I.native_has_real_library | I | POLICY |
| O-22.I.r0_has_browser | I | POLICY |
| O-22.I.r0_has_store | I | POLICY |
| O-22.I.r0_has_toolvault | I | POLICY |
| O-23.I.attribute_list_fail | I | POLICY |
| O-23.I.creation_admission_fail | I | POLICY |
| O-23.I.job_config_fail | I | POLICY |
| O-23.I.job_create_fail | I | POLICY |
| O-23.W.native_invalid_attribute_no_user_code | W | WIN-BASE |
| O-24.I.assigned_failure_no_resume | I | POLICY |
| O-24.I.atomic_membership | I | POLICY |
| O-24.W.assigned_failure_no_user_code | W | WIN-BASE |
| O-24.W.atomic_membership | W | WIN-BASE |
| O-25.I.controller_identity_mismatch | I | POLICY |
| O-25.I.image_mismatch | I | POLICY |
| O-25.I.job_membership_mismatch | I | POLICY |
| O-25.W.retained_identity_mismatch_no_resume | W | WIN-BASE |
| O-26.I.gui_assigned_before_delivery_controller_exit | I | POLICY |
| O-26.I.gui_assigned_before_delivery_controller_freeze | I | POLICY |
| O-26.I.gui_before_os_entry_controller_exit | I | POLICY |
| O-26.I.gui_before_os_entry_controller_freeze | I | POLICY |
| O-26.I.gui_before_resume_controller_exit | I | POLICY |
| O-26.I.gui_before_resume_controller_freeze | I | POLICY |
| O-26.I.gui_os_call_pending_controller_exit | I | POLICY |
| O-26.I.gui_os_call_pending_controller_freeze | I | POLICY |
| O-26.I.preparer_assigned_before_delivery_controller_exit | I | POLICY |
| O-26.I.preparer_assigned_before_delivery_controller_freeze | I | POLICY |
| O-26.I.preparer_before_os_entry_controller_exit | I | POLICY |
| O-26.I.preparer_before_os_entry_controller_freeze | I | POLICY |
| O-26.I.preparer_before_resume_controller_exit | I | POLICY |
| O-26.I.preparer_before_resume_controller_freeze | I | POLICY |
| O-26.I.preparer_os_call_pending_controller_exit | I | POLICY |
| O-26.I.preparer_os_call_pending_controller_freeze | I | POLICY |
| O-26.W.gui_assigned_before_delivery_controller_exit | W | WIN-BASE |
| O-26.W.gui_assigned_before_delivery_controller_freeze | W | WIN-BASE |
| O-26.W.gui_before_os_entry_controller_exit | W | WIN-BASE |
| O-26.W.gui_before_os_entry_controller_freeze | W | WIN-BASE |
| O-26.W.gui_before_resume_controller_exit | W | WIN-BASE |
| O-26.W.gui_before_resume_controller_freeze | W | WIN-BASE |
| O-26.W.gui_os_call_pending_controller_exit | W | WIN-KERNEL-PENDING |
| O-26.W.gui_os_call_pending_controller_freeze | W | WIN-KERNEL-PENDING |
| O-26.W.preparer_assigned_before_delivery_controller_exit | W | WIN-BASE |
| O-26.W.preparer_assigned_before_delivery_controller_freeze | W | WIN-BASE |
| O-26.W.preparer_before_os_entry_controller_exit | W | WIN-BASE |
| O-26.W.preparer_before_os_entry_controller_freeze | W | WIN-BASE |
| O-26.W.preparer_before_resume_controller_exit | W | WIN-BASE |
| O-26.W.preparer_before_resume_controller_freeze | W | WIN-BASE |
| O-26.W.preparer_os_call_pending_controller_exit | W | WIN-KERNEL-PENDING |
| O-26.W.preparer_os_call_pending_controller_freeze | W | WIN-KERNEL-PENDING |
| O-27.I.gui_assigned_before_delivery_creator_exit | I | POLICY |
| O-27.I.gui_assigned_before_delivery_creator_freeze | I | POLICY |
| O-27.I.gui_assigned_before_delivery_supervisor_exit | I | POLICY |
| O-27.I.gui_assigned_before_delivery_supervisor_freeze | I | POLICY |
| O-27.I.gui_assigned_before_delivery_watchdog_exit | I | POLICY |
| O-27.I.gui_assigned_before_delivery_watchdog_freeze | I | POLICY |
| O-27.I.gui_before_os_entry_creator_exit | I | POLICY |
| O-27.I.gui_before_os_entry_creator_freeze | I | POLICY |
| O-27.I.gui_before_os_entry_supervisor_exit | I | POLICY |
| O-27.I.gui_before_os_entry_supervisor_freeze | I | POLICY |
| O-27.I.gui_before_os_entry_watchdog_exit | I | POLICY |
| O-27.I.gui_before_os_entry_watchdog_freeze | I | POLICY |
| O-27.I.gui_before_resume_supervisor_exit | I | POLICY |
| O-27.I.gui_before_resume_supervisor_freeze | I | POLICY |
| O-27.I.gui_before_resume_watchdog_exit | I | POLICY |
| O-27.I.gui_before_resume_watchdog_freeze | I | POLICY |
| O-27.I.gui_os_call_pending_creator_exit | I | POLICY |
| O-27.I.gui_os_call_pending_creator_freeze | I | POLICY |
| O-27.I.gui_os_call_pending_supervisor_exit | I | POLICY |
| O-27.I.gui_os_call_pending_supervisor_freeze | I | POLICY |
| O-27.I.gui_os_call_pending_watchdog_exit | I | POLICY |
| O-27.I.gui_os_call_pending_watchdog_freeze | I | POLICY |
| O-27.I.preparer_assigned_before_delivery_creator_exit | I | POLICY |
| O-27.I.preparer_assigned_before_delivery_creator_freeze | I | POLICY |
| O-27.I.preparer_assigned_before_delivery_supervisor_exit | I | POLICY |
| O-27.I.preparer_assigned_before_delivery_supervisor_freeze | I | POLICY |
| O-27.I.preparer_assigned_before_delivery_watchdog_exit | I | POLICY |
| O-27.I.preparer_assigned_before_delivery_watchdog_freeze | I | POLICY |
| O-27.I.preparer_before_os_entry_creator_exit | I | POLICY |
| O-27.I.preparer_before_os_entry_creator_freeze | I | POLICY |
| O-27.I.preparer_before_os_entry_supervisor_exit | I | POLICY |
| O-27.I.preparer_before_os_entry_supervisor_freeze | I | POLICY |
| O-27.I.preparer_before_os_entry_watchdog_exit | I | POLICY |
| O-27.I.preparer_before_os_entry_watchdog_freeze | I | POLICY |
| O-27.I.preparer_before_resume_supervisor_exit | I | POLICY |
| O-27.I.preparer_before_resume_supervisor_freeze | I | POLICY |
| O-27.I.preparer_before_resume_watchdog_exit | I | POLICY |
| O-27.I.preparer_before_resume_watchdog_freeze | I | POLICY |
| O-27.I.preparer_os_call_pending_creator_exit | I | POLICY |
| O-27.I.preparer_os_call_pending_creator_freeze | I | POLICY |
| O-27.I.preparer_os_call_pending_supervisor_exit | I | POLICY |
| O-27.I.preparer_os_call_pending_supervisor_freeze | I | POLICY |
| O-27.I.preparer_os_call_pending_watchdog_exit | I | POLICY |
| O-27.I.preparer_os_call_pending_watchdog_freeze | I | POLICY |
| O-27.W.gui_assigned_before_delivery_creator_exit | W | WIN-BASE |
| O-27.W.gui_assigned_before_delivery_creator_freeze | W | WIN-BASE |
| O-27.W.gui_assigned_before_delivery_supervisor_exit | W | WIN-BASE |
| O-27.W.gui_assigned_before_delivery_supervisor_freeze | W | WIN-BASE |
| O-27.W.gui_assigned_before_delivery_watchdog_exit | W | WIN-BASE |
| O-27.W.gui_assigned_before_delivery_watchdog_freeze | W | WIN-BASE |
| O-27.W.gui_before_os_entry_creator_exit | W | WIN-BASE |
| O-27.W.gui_before_os_entry_creator_freeze | W | WIN-BASE |
| O-27.W.gui_before_os_entry_supervisor_exit | W | WIN-BASE |
| O-27.W.gui_before_os_entry_supervisor_freeze | W | WIN-BASE |
| O-27.W.gui_before_os_entry_watchdog_exit | W | WIN-BASE |
| O-27.W.gui_before_os_entry_watchdog_freeze | W | WIN-BASE |
| O-27.W.gui_before_resume_supervisor_exit | W | WIN-BASE |
| O-27.W.gui_before_resume_supervisor_freeze | W | WIN-BASE |
| O-27.W.gui_before_resume_watchdog_exit | W | WIN-BASE |
| O-27.W.gui_before_resume_watchdog_freeze | W | WIN-BASE |
| O-27.W.gui_os_call_pending_creator_exit | W | WIN-KERNEL-PENDING |
| O-27.W.gui_os_call_pending_creator_freeze | W | WIN-KERNEL-PENDING |
| O-27.W.gui_os_call_pending_supervisor_exit | W | WIN-KERNEL-PENDING |
| O-27.W.gui_os_call_pending_supervisor_freeze | W | WIN-KERNEL-PENDING |
| O-27.W.gui_os_call_pending_watchdog_exit | W | WIN-KERNEL-PENDING |
| O-27.W.gui_os_call_pending_watchdog_freeze | W | WIN-KERNEL-PENDING |
| O-27.W.preparer_assigned_before_delivery_creator_exit | W | WIN-BASE |
| O-27.W.preparer_assigned_before_delivery_creator_freeze | W | WIN-BASE |
| O-27.W.preparer_assigned_before_delivery_supervisor_exit | W | WIN-BASE |
| O-27.W.preparer_assigned_before_delivery_supervisor_freeze | W | WIN-BASE |
| O-27.W.preparer_assigned_before_delivery_watchdog_exit | W | WIN-BASE |
| O-27.W.preparer_assigned_before_delivery_watchdog_freeze | W | WIN-BASE |
| O-27.W.preparer_before_os_entry_creator_exit | W | WIN-BASE |
| O-27.W.preparer_before_os_entry_creator_freeze | W | WIN-BASE |
| O-27.W.preparer_before_os_entry_supervisor_exit | W | WIN-BASE |
| O-27.W.preparer_before_os_entry_supervisor_freeze | W | WIN-BASE |
| O-27.W.preparer_before_os_entry_watchdog_exit | W | WIN-BASE |
| O-27.W.preparer_before_os_entry_watchdog_freeze | W | WIN-BASE |
| O-27.W.preparer_before_resume_supervisor_exit | W | WIN-BASE |
| O-27.W.preparer_before_resume_supervisor_freeze | W | WIN-BASE |
| O-27.W.preparer_before_resume_watchdog_exit | W | WIN-BASE |
| O-27.W.preparer_before_resume_watchdog_freeze | W | WIN-BASE |
| O-27.W.preparer_os_call_pending_creator_exit | W | WIN-KERNEL-PENDING |
| O-27.W.preparer_os_call_pending_creator_freeze | W | WIN-KERNEL-PENDING |
| O-27.W.preparer_os_call_pending_supervisor_exit | W | WIN-KERNEL-PENDING |
| O-27.W.preparer_os_call_pending_supervisor_freeze | W | WIN-KERNEL-PENDING |
| O-27.W.preparer_os_call_pending_watchdog_exit | W | WIN-KERNEL-PENDING |
| O-27.W.preparer_os_call_pending_watchdog_freeze | W | WIN-KERNEL-PENDING |
| O-28.I.blocked_log | I | POLICY |
| O-28.I.closed_ipc | I | POLICY |
| O-28.I.controller_freeze | I | POLICY |
| O-28.I.flooded_log | I | POLICY |
| O-28.I.supervisor_freeze | I | POLICY |
| O-28.I.unresponsive_target | I | POLICY |
| O-28.I.watchdog_freeze | I | POLICY |
| O-28.W.blocked_log | W | WIN-BASE |
| O-28.W.closed_ipc | W | WIN-BASE |
| O-28.W.controller_freeze | W | WIN-BASE |
| O-28.W.flooded_log | W | WIN-BASE |
| O-28.W.supervisor_freeze | W | WIN-BASE |
| O-28.W.unresponsive_target | W | WIN-BASE |
| O-28.W.watchdog_freeze | W | WIN-BASE |
| O-29.I.gui_creator_exit_owned_not_verified | I | POLICY |
| O-29.I.gui_pending_beyond_retirement | I | POLICY |
| O-29.I.gui_resume_stop_order | I | POLICY |
| O-29.I.gui_stop_assigned_before_delivery | I | POLICY |
| O-29.I.gui_stop_before_entry_late_admission | I | POLICY |
| O-29.I.gui_stop_before_resume | I | POLICY |
| O-29.I.gui_stop_pending_error_after_grace | I | POLICY |
| O-29.I.gui_stop_pending_success_after_grace | I | POLICY |
| O-29.I.gui_zero_job_with_authority | I | POLICY |
| O-29.I.preparer_creator_exit_owned_not_verified | I | POLICY |
| O-29.I.preparer_pending_beyond_retirement | I | POLICY |
| O-29.I.preparer_resume_stop_order | I | POLICY |
| O-29.I.preparer_stop_assigned_before_delivery | I | POLICY |
| O-29.I.preparer_stop_before_entry_late_admission | I | POLICY |
| O-29.I.preparer_stop_before_resume | I | POLICY |
| O-29.I.preparer_stop_pending_error_after_grace | I | POLICY |
| O-29.I.preparer_stop_pending_success_after_grace | I | POLICY |
| O-29.I.preparer_zero_job_with_authority | I | POLICY |
| O-29.W.gui_creator_exit_owned_not_verified | W | WIN-BASE |
| O-29.W.gui_pending_beyond_retirement | W | WIN-KERNEL-PENDING |
| O-29.W.gui_resume_stop_order | W | WIN-BASE |
| O-29.W.gui_stop_assigned_before_delivery | W | WIN-BASE |
| O-29.W.gui_stop_before_entry_late_admission | W | WIN-BASE |
| O-29.W.gui_stop_before_resume | W | WIN-BASE |
| O-29.W.gui_stop_pending_error_after_grace | W | WIN-KERNEL-PENDING |
| O-29.W.gui_stop_pending_success_after_grace | W | WIN-KERNEL-PENDING |
| O-29.W.gui_zero_job_with_authority | W | WIN-KERNEL-PENDING |
| O-29.W.preparer_creator_exit_owned_not_verified | W | WIN-BASE |
| O-29.W.preparer_pending_beyond_retirement | W | WIN-KERNEL-PENDING |
| O-29.W.preparer_resume_stop_order | W | WIN-BASE |
| O-29.W.preparer_stop_assigned_before_delivery | W | WIN-BASE |
| O-29.W.preparer_stop_before_entry_late_admission | W | WIN-BASE |
| O-29.W.preparer_stop_before_resume | W | WIN-BASE |
| O-29.W.preparer_stop_pending_error_after_grace | W | WIN-KERNEL-PENDING |
| O-29.W.preparer_stop_pending_success_after_grace | W | WIN-KERNEL-PENDING |
| O-29.W.preparer_zero_job_with_authority | W | WIN-KERNEL-PENDING |
| O-30.I.exit_nonzero_before_ready | I | POLICY |
| O-30.I.exit_zero_before_ready | I | POLICY |
| O-30.W.exit_nonzero_before_ready | W | WIN-BASE |
| O-30.W.exit_zero_before_ready | W | WIN-BASE |
| O-31.I.grace_unresponsive | I | POLICY |
| O-31.I.retirement_budget_exhausted | I | POLICY |
| O-31.W.creator_exit_not_proven | W | WIN-BASE |
| O-31.W.grace_unresponsive | W | WIN-BASE |
| O-32.I.breakaway_refused | I | POLICY |
| O-32.I.grandchild_cleanup | I | POLICY |
| O-32.W.breakaway_refused | W | WIN-BASE |
| O-32.W.grandchild_cleanup | W | WIN-BASE |
| O-33.I.nested_compatible | I | POLICY |
| O-33.I.nested_incompatible | I | POLICY |
| O-33.I.ui_restricted | I | POLICY |
| O-33.W.native_nested_compatible | W | WIN-BASE |
| O-33.W.native_nested_incompatible | W | WIN-BASE |
| O-34.I.bounded_creator_duplicate | I | POLICY |
| O-34.I.creator_duplicate_not_retired | I | POLICY |
| O-34.I.target_job_handle_inheritance | I | POLICY |
| O-34.I.watchdog_duplicate | I | POLICY |
| O-34.W.actual_handle_list | W | WIN-BASE |
| O-34.W.companion_job_last_handle | W | WIN-BASE |
| O-34.W.creator_job_last_handle | W | WIN-BASE |
| O-35.I.foreign_browser | I | POLICY |
| O-35.I.foreign_listener | I | POLICY |
| O-35.I.pid_reuse | I | POLICY |
| O-35.W.foreign_listener_unchanged | W | WIN-BASE |
| O-35.W.owned_handle_foreign_sentinel | W | WIN-BASE |
| O-36.I.after_receipt_failure | I | POLICY |
| O-36.I.creator_loss_before_final_record | I | POLICY |
| O-36.I.first_plus_cleanup_failure | I | POLICY |
| O-36.I.first_plus_log_failure | I | POLICY |
| O-36.W.crash_partial_evidence_no_clean_exit | W | WIN-BASE |
| O-37.I.invalid_utf8 | I | POLICY |
| O-37.I.oversized_output | I | POLICY |
| O-37.I.token_control_redaction | I | POLICY |
| O-37.W.stdout_stderr_flood_bounded | W | WIN-BASE |
| O-38.I.cleanup_protected_overlap | I | POLICY |
| O-38.I.cleanup_reparse | I | POLICY |
| O-38.I.cleanup_root_changed | I | POLICY |
| O-38.I.cleanup_with_live_creator | I | POLICY |
| O-38.W.cleanup_reparse | W | WIN-FS |
| O-38.W.cleanup_root_changed | W | WIN-FS |
| O-39.I.foreign_listener_not_owned | I | POLICY |
| O-39.I.old_listener_after_stop | I | POLICY |
| O-39.W.foreign_listener_survives | W | WIN-BASE |
| O-39.W.old_owned_listener_gone | W | WIN-BASE |
| O-40.I.both_exit | I | POLICY |
| O-40.I.broker_exit | I | POLICY |
| O-40.I.browser_exit | I | POLICY |
| O-40.I.cold | I | POLICY |
| O-40.I.death_between_verify_dispatch | I | POLICY |
| O-40.I.persistent_inside_job_blocks | I | POLICY |
| O-40.I.repeated_focus_after_debounce | I | POLICY |
| O-40.I.repeated_open_after_debounce | I | POLICY |
| O-40.I.unavailable_broker_refuses | I | POLICY |
| O-40.I.warm | I | POLICY |
| O-40.R.both_exit_actual | R | BROWSER-ACTUAL |
| O-40.R.broker_exit_actual | R | BROWSER-ACTUAL |
| O-40.R.browser_exit_actual | R | BROWSER-ACTUAL |
| O-40.R.cold_actual | R | BROWSER-ACTUAL |
| O-40.R.death_between_verify_dispatch_actual | R | BROWSER-ACTUAL |
| O-40.R.repeated_focus_actual | R | BROWSER-ACTUAL |
| O-40.R.repeated_open_actual | R | BROWSER-ACTUAL |
| O-40.R.warm_actual | R | BROWSER-ACTUAL |
| O-40.W.both_surrogates_exit | W | WIN-BASE |
| O-40.W.broker_absent_refuses | W | WIN-BASE |
| O-40.W.broker_surrogate_exit | W | WIN-BASE |
| O-40.W.browser_surrogate_exit | W | WIN-BASE |
| O-40.W.cold_surrogate | W | WIN-BASE |
| O-40.W.death_between_verify_dispatch_surrogate | W | WIN-BASE |
| O-40.W.inside_job_surrogate_blocks | W | WIN-BASE |
| O-40.W.repeated_focus_surrogate | W | WIN-BASE |
| O-40.W.repeated_open_surrogate | W | WIN-BASE |
| O-40.W.warm_surrogate | W | WIN-BASE |

### Review requirement

Independent reviewer reproduces registry/digest/campaign set, layer provenance, token roles and retirement predicates before acceptance. No author can self-close A1 findings or label these proposed cases executed. All 454 cases currently NOT RUN. Structural Markdown/registry checking is distinct from executing the future validator or process suite.

**STOP FOR INDEPENDENT D1.1 REVIEW AND FRIDAY ACCEPTANCE.**
