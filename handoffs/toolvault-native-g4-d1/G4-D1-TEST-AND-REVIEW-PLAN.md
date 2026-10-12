# MAYA TOOLVAULT — NATIVE G4-D1 TEST AND REVIEW PLAN

**D1.2 AMENDMENT (2026-10-13):** DESIGN ONLY / TAKE=0. Exact parent: 89a48a5e181286631bb0f7a492bc7922455fa045; original D1: 24797e08c53e38743d0f3e7736e20a541a1b31d1. The complete [A2 independent FAIL report @ 1cdcc09d21f8d8387c8f3e5717ae65a164e8937c](https://github.com/VladChok/maya-toolkit/blob/1cdcc09d21f8d8387c8f3e5717ae65a164e8937c/handoffs/toolvault-native-g4-d1-1-a2/G4-D1.1-A2-INDEPENDENT-REVIEW.md) was read before editing. Only A2-01/P2 and A2-02/P2 are amended. Both remain PENDING_RENEWED_INDEPENDENT_REVIEW_AND_FRIDAY_ACCEPTANCE. D1.2 supersedes conflicting observer, receipt-authentication and process-case timing wording below; all other D1.1 controls remain binding. No proposed case has been executed. Privileged observer preparation, changed diagnostic budgets and cross-host authentication require separate FRIDAY approval; this document grants none.

**D1.1 AMENDMENT:** DESIGN ONLY / TAKE=0. Exact parent: 24797e08c53e38743d0f3e7736e20a541a1b31d1. The complete [independent FAIL report @ b1c0480be9c75265dc9f5d8053bb0fb10ca3e666](https://github.com/VladChok/maya-toolkit/blob/b1c0480be9c75265dc9f5d8053bb0fb10ca3e666/handoffs/toolvault-native-g4-d1-a1/G4-D1-A1-INDEPENDENT-REVIEW.md) was read before editing. All five findings remain PENDING_RENEWED_INDEPENDENT_ASSESSMENT. This amendment supersedes conflicting D1 lifecycle/authority wording; sound controls remain binding. No implementation, process/runtime tests, Maya/mayapy, CI dispatch, merge or runtime authorization.

**STATUS:** DESIGN ONLY / TAKE=0
**BASELINE:** Native 8fcb80945453fe2e538dd86824454bd497d626ef; preflight 506aece42dcd9bd2dad4b8dcdd4296e7ff269bc4; offline ACCEPT 9ba8c5aa838253e8c08551c4a2a6c0e09b308a87.

No test implementation, process fixture, runtime configuration or product change is delivered by D1. Every executable check below is PROPOSED / NOT RUN. Existing accepted results are reference evidence only, not results for a future patch.

## 1. Deterministic offline test harness

Future suite: tools/maya_native/offline_tests/g4_supervisor_checks.py, explicitly invoked with a reviewed ordinary system CPython using -I -S -B -X utf8. The filename deliberately avoids default pytest/unittest test_* discovery. It must not launch Maya/mayapy, import Maya, execute catalog data or use a real library.

Use two layers: injected Win32/filesystem/clock adapters for policy and every state-machine boundary; actual Windows Job/process tests using only the fixed owned_process_fixture.py under ordinary CPython. A typed offline target spec may identify only the exact interpreter/fixture hashes and fixed modes. A runtime Maya target cannot be substituted through --offline, env, renamed file or JSON override.

All filesystem-negative fixtures use an owned temporary tree with a simulated protected profile and unchanged foreign sentinel. Never give a potentially faulty test writer the owner's real production root. A separate dry/read-only check may validate actual protected-root metadata; it must have no write/spawn capability.

Parent pollution is introduced in a disposable test controller process, not persistent/user/machine env. Tests record and compare parent env, simulated protected files and external sentinel identity before/after. No broad process cleanup. Each frozen case ID has one execution, no automatic retries and no fixed sleeps; phase barriers use events, bounded pipe frames and retained process handles. Controlled virtual time covers state-machine deadlines; real Win32 waits prove actual exit.

Offline safety budget reconciliation is explicit in §7: D1.1 proposed <=10 seconds per process case and <=40 minutes aggregate; D1.2 requests, but does not authorize, <=20 seconds per W/process case and <=85 minutes aggregate, because setup and independent cleanup cannot fit alongside STOP+10. One topology at a time; <=8 restricted helper/creator/fixture processes including barrier guard, plus one external read-only collector. Proposed privileged observer and guardian are two additional external processes requiring separate infrastructure/resource approval. <=25 MiB total logs including ETW and <=250 MiB total fixture/evidence remain unchanged. Policy cases use deterministic injected faults, not wall-clock timing assertions. Capability absence is explicit BLOCKED/NOT RUN, never a silent PASS or reduced required count.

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
| O-29 | STOP at every boundary; I retains beyond-budget/zero-Job/late-return countermodels; W requires genuine pending witness followed by actual return or verified retirement; observer negatives | No clean final snapshot/delete/next cell while unresolved; safe retirement can win without invented late return; native provenance and Q separately verified | SC-10/13/14/15 |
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

**D1 completed executions: 0. Implementation/regression tests: NOT RUN. Maya/mayapy: 0. No independent ACCEPT issued. STOP FOR INDEPENDENT REVIEW AND FRIDAY ACCEPTANCE.**

## 6. D1.2 frozen subcase inventory and evidence validator

**Inventory version:** G4-D12-CASES-1. **Canonical SHA-256:** 18924490c9a25b0c8506e34e8350baf3b03664ffacd93f09d0401668b67a921a.

Previous G4-D11-CASES-1: 262 I / 184 W / 8 R = 454; canonical SHA-256 417d443a543530ad17a83c4656363ad2a972d9122fc143ed740ce08cac7f8a40. Complete identity and semantic delta is in §7.
Literal required registry below: 497 identities = 264 injected/policy I, 225 real-Windows W and 8 deferred real-browser R. These are proposed evidence obligations, NOT executed iteration counts or CI threshold changes. O-01…O-40, SC-01…SC-20 and V-1…V-9 remain unchanged as identities.

The literal registry is authoritative; no optional/unlisted Cartesian products or author-selected omissions. Every identity specifies exactly one layer/capability profile. Unsupported required capability is BLOCKED/NOT RUN, not a reason to shrink the set. Unknown reparse tags have an injected fail-closed policy case; four named actual reparse cases are finite proof obligations, not a claim to enumerate all possible tags.

### Layers and required host capabilities

| Profile | Required before evidence acceptance |
|---|---|
| POLICY | Ordinary reviewed stdlib CPython, injected filesystem/Win32/clock/receipt model; no process/Maya claims. Runs on reviewed Linux or Windows tuple. |
| WIN-BASE | Actual reviewed Windows 10 build 19045 amd64 or a separately amended exact supported tuple; JobList/HANDLE_LIST, nested Jobs, real handles/exit/accounting; ordinary amd64 CPython 3.13.15 and declared PS 7.6.5 pins/PE hashes. Different tuple requires independent applicability review. |
| WIN-FS | WIN-BASE plus private local fixed NTFS fixture, real no-follow handles, identity/locking/hardlink/ACL support; no fault writer given production roots. |
| WIN-REPARSE | WIN-FS plus already approved fixture capability for actual junction, file symlink, directory symlink and volume mount-point ancestor. No D1.1 privilege/volume/ACL change. |
| WIN-ALIAS | WIN-FS plus real prepared 8.3 alias and mount identity fixture. Absent aliases are not silently skipped. |
| WIN-TOKEN | WIN-FS plus two separately approved distinct collector/probe contexts and simulated protected root; actual local named-pipe DACL/peer instance/identification-token authentication, collector read/probe denial, positive BEFORE/AFTER and 32 actual negative receipts. Query failure blocks capability, no token/profile privilege repair. S §14. |
| WIN-NATIVE-OBSERVER | WIN-BASE plus separately approved privileged disposable-VM NT Kernel Logger observer/guardian and private RWH image-oplock guard; calibration and eight real negative controls. Unverified image-open interaction or privileged setup blocks this profile; no injected substitution. S §13. |
| WIN-KERNEL-PENDING | WIN-NATIVE-OBSERVER with passed causal calibration, loss-free matched thread/IRP/target native interval before the selected fault and bounded STOP/Q/cleanup; 24 real pending cases. Before-entry or delayed-delivery pauses cannot satisfy it. Retirement-winning alternative is explicit, never evidence of an unobserved return. |
| BROWSER-ACTUAL | Separately authorized disposable actual default-browser/broker lifecycle campaign, exact OS/token/association/browser versions and structural route analysis; no D1.1 execution permission. Surrogate/injected evidence cannot satisfy R. |

All W cases use ordinary CPython fixtures, no Maya/mayapy. Native-pending real timing must be observable/reproducible by the approved host capability; if the interval cannot be established within the bounded single attempt, that case is INCOMPLETE/BLOCKED, not a fake kernel delay or retry campaign. Per-phase Windows handles/Job closure tests are not represented as a universal OS termination guarantee.

Campaign expected sets are closed: offline-Windows = all 264 I + all 225 W (489); offline-Linux = all 264 I only, with V-3 still outstanding; browser-gate = all 8 R only. R0 retains its four named C-00/C-10/C-01/C-11 cells and requires separate authorization. No arbitrary expected_subset parameter; partial campaigns may report diagnostics but cannot produce acceptance for a larger campaign.

Canonical digest: sort literal rows by ASCII case_id; serialize a JSON array of objects with keys in exact order case_id, layer, capability, ASCII strings, separators comma/colon and no whitespace; SHA-256 UTF-8 bytes. Future g4_runtime_contract.v1.json must contain this exact version/digest/expected set; validator/checks implement it inside the existing seven paths. Documentation validation may compute this digest; no future runtime test is run in D1.1.

Validator requires one and only one record per expected ID, exact layer/profile/host identity, pinned fixture and candidate SHA, native/injected provenance, stage, outcome and artifact digests. Reject unknown IDs, duplicate IDs even with identical data, missing IDs, mismatched campaign/version/digest, wrong capability, wrong fixture and injected/native substitution. For W, a declared layer string alone is insufficient: native API/handle/observer records are independently checked. Missing/unsupported essential W evidence leaves V-3 BLOCKED regardless of all I results.

O-02 validator-negative identities deliberately feed a missing record, duplicate, unknown, wrong layer, wrong capability, injected-for-W substitution, wrong inventory digest and wrong fixture. Expected oracle is rejection of that candidate ledger; an O-02 check PASS never makes the intentionally invalid ledger complete.

### Timing/authority semantics for the frozen fault grids

GUI/preparer are different protected payload domains. before_os_entry = admitted attempt with authority but OS call not entered; os_call_pending = real native call entered/not returned (modeled only in I); assigned_before_delivery = actual atomically assigned child with outcome not delivered/accounted; before_resume = creator already exited, admission gate held before payload resume. O-27 creator faults exclude before_resume because that creator no longer exists. No invalid combination is substituted for a required case.

Controller/supervisor/watchdog exit and freeze are distinct. I pending_beyond_retirement and zero_job_with_authority intentionally model outstanding authority past the budget despite empty Job accounting; they must reject CLEAN_EXIT/final AFTER/cleanup/next cell. W no longer demands that Windows remain pending past the mandatory retirement deadline or fabricate zero occupancy: S §13 defines genuine pre-fault pending proof, immediate barrier release and actual return or verified retirement. creator_exit_owned_not_verified still must not count caller exit as complete payload/kernel proof.

Late-success/error countermodels in I retain their deterministic timing. Revised W *_or_retired cases require a genuine native pending witness, then separately record native-return and delivery times if observable. Verified retirement with complete Q is an explicit accepted alternative; do not call it an observed late success/error. Unknown native/owned completion is INCOMPLETE and cannot replace that proof. Resume/STOP linearization allows only a resume admission ordered before STOP; a result arriving after STOP never receives a new resume permit.

Preparation O-21 actor-fault grid covers controller/supervisor/watchdog exit/freeze during generation, blocked output and before exit verification. Explicit healthy-owner generation/exit hangs and early preparer exit with a live descendant writer are included. Combined with preparer creation grids O-26/27/29 it spans creation, store writing, output capture and final exit. GUI admission must remain zero on every preparation failure.

O-40 W cases are actual Windows surrogates only. Eight R cases cover the real browser route across warm/cold, browser/broker/both loss, the verification-dispatch race and repeated open/focus after accepted debounce. For repeated calls record at least two distinct post-debounce dispatches and verify each; do not modify debounce thresholds or claim broker liveness proves safety.

### Literal registry

| case_id | layer | capability |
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
| O-14.I.crosshost_auth_unapproved_blocks | I | POLICY |
| O-14.I.crosshost_sid_not_authentication | I | POLICY |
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
| O-14.W.after_altered_root_recomputed_digest_authenticated | W | WIN-TOKEN |
| O-14.W.after_endpoint_squat | W | WIN-TOKEN |
| O-14.W.after_forge_recomputed_digest | W | WIN-TOKEN |
| O-14.W.after_identification_query_denied | W | WIN-TOKEN |
| O-14.W.after_replay | W | WIN-TOKEN |
| O-14.W.after_stale | W | WIN-TOKEN |
| O-14.W.after_unapproved_collector_instance | W | WIN-TOKEN |
| O-14.W.after_unapproved_collector_sid | W | WIN-TOKEN |
| O-14.W.after_weak_endpoint_dacl | W | WIN-TOKEN |
| O-14.W.after_wrong_epoch | W | WIN-TOKEN |
| O-14.W.after_wrong_host | W | WIN-TOKEN |
| O-14.W.after_wrong_nonce | W | WIN-TOKEN |
| O-14.W.after_wrong_pins | W | WIN-TOKEN |
| O-14.W.after_wrong_probe_token | W | WIN-TOKEN |
| O-14.W.after_wrong_root | W | WIN-TOKEN |
| O-14.W.after_wrong_session | W | WIN-TOKEN |
| O-14.W.before_altered_root_recomputed_digest_authenticated | W | WIN-TOKEN |
| O-14.W.before_endpoint_squat | W | WIN-TOKEN |
| O-14.W.before_forge_recomputed_digest | W | WIN-TOKEN |
| O-14.W.before_identification_query_denied | W | WIN-TOKEN |
| O-14.W.before_replay | W | WIN-TOKEN |
| O-14.W.before_stale | W | WIN-TOKEN |
| O-14.W.before_unapproved_collector_instance | W | WIN-TOKEN |
| O-14.W.before_unapproved_collector_sid | W | WIN-TOKEN |
| O-14.W.before_weak_endpoint_dacl | W | WIN-TOKEN |
| O-14.W.before_wrong_epoch | W | WIN-TOKEN |
| O-14.W.before_wrong_host | W | WIN-TOKEN |
| O-14.W.before_wrong_nonce | W | WIN-TOKEN |
| O-14.W.before_wrong_pins | W | WIN-TOKEN |
| O-14.W.before_wrong_probe_token | W | WIN-TOKEN |
| O-14.W.before_wrong_root | W | WIN-TOKEN |
| O-14.W.before_wrong_session | W | WIN-TOKEN |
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
| O-29.W.delayed_result_delivery_not_native | W | WIN-NATIVE-OBSERVER |
| O-29.W.gui_creator_exit_owned_not_verified | W | WIN-BASE |
| O-29.W.gui_native_pending_q_not_job_count | W | WIN-KERNEL-PENDING |
| O-29.W.gui_pending_at_retirement_boundary | W | WIN-KERNEL-PENDING |
| O-29.W.gui_resume_stop_order | W | WIN-BASE |
| O-29.W.gui_stop_assigned_before_delivery | W | WIN-BASE |
| O-29.W.gui_stop_before_entry_late_admission | W | WIN-BASE |
| O-29.W.gui_stop_before_resume | W | WIN-BASE |
| O-29.W.gui_stop_native_pending_error_or_retired | W | WIN-KERNEL-PENDING |
| O-29.W.gui_stop_native_pending_success_or_retired | W | WIN-KERNEL-PENDING |
| O-29.W.native_observer_calibration | W | WIN-NATIVE-OBSERVER |
| O-29.W.observer_dies_guard_released | W | WIN-NATIVE-OBSERVER |
| O-29.W.observer_events_lost | W | WIN-NATIVE-OBSERVER |
| O-29.W.observer_guard_release_unproved | W | WIN-NATIVE-OBSERVER |
| O-29.W.observer_missed_begin | W | WIN-NATIVE-OBSERVER |
| O-29.W.observer_unowned_target | W | WIN-NATIVE-OBSERVER |
| O-29.W.observer_wrong_ttid | W | WIN-NATIVE-OBSERVER |
| O-29.W.preentry_pause_not_native | W | WIN-NATIVE-OBSERVER |
| O-29.W.preparer_creator_exit_owned_not_verified | W | WIN-BASE |
| O-29.W.preparer_native_pending_q_not_job_count | W | WIN-KERNEL-PENDING |
| O-29.W.preparer_pending_at_retirement_boundary | W | WIN-KERNEL-PENDING |
| O-29.W.preparer_resume_stop_order | W | WIN-BASE |
| O-29.W.preparer_stop_assigned_before_delivery | W | WIN-BASE |
| O-29.W.preparer_stop_before_entry_late_admission | W | WIN-BASE |
| O-29.W.preparer_stop_before_resume | W | WIN-BASE |
| O-29.W.preparer_stop_native_pending_error_or_retired | W | WIN-KERNEL-PENDING |
| O-29.W.preparer_stop_native_pending_success_or_retired | W | WIN-KERNEL-PENDING |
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

Independent reviewer reproduces registry/digest/campaign set, layer provenance, token roles and retirement predicates before acceptance. No author can self-close A1 findings or label these proposed cases executed. All 497 cases currently NOT RUN. Structural Markdown/registry checking is distinct from executing the future validator or process suite.

**STOP FOR INDEPENDENT REVIEW AND FRIDAY ACCEPTANCE.**

## 7. D1.2 complete delta, executable recipes and bounded oracles

All cases below are PROPOSED / NOT RUN. Design correction does not self-close A2-01 or A2-02. The future validator must use §6's literal registry, its canonical digest and exact layer/provenance rules; a self-consistent manifest is not enough.

### Complete identity delta

Counts: old 262 I + 184 W + 8 R = 454; new 264 I + 225 W + 8 R = 497. Net additions: 2 I + 41 W = 43. Remove exactly the following eight W identities and add their eight named replacements (net zero); same profile, explicitly revised timing/oracle. No other identity is removed, renamed or reprofiled.

| Removed old identity | Replacement identity | Retained layer / capability |
|---|---|---|
| O-29.W.gui_pending_beyond_retirement | O-29.W.gui_pending_at_retirement_boundary | W / WIN-KERNEL-PENDING |
| O-29.W.gui_stop_pending_error_after_grace | O-29.W.gui_stop_native_pending_error_or_retired | W / WIN-KERNEL-PENDING |
| O-29.W.gui_stop_pending_success_after_grace | O-29.W.gui_stop_native_pending_success_or_retired | W / WIN-KERNEL-PENDING |
| O-29.W.gui_zero_job_with_authority | O-29.W.gui_native_pending_q_not_job_count | W / WIN-KERNEL-PENDING |
| O-29.W.preparer_pending_beyond_retirement | O-29.W.preparer_pending_at_retirement_boundary | W / WIN-KERNEL-PENDING |
| O-29.W.preparer_stop_pending_error_after_grace | O-29.W.preparer_stop_native_pending_error_or_retired | W / WIN-KERNEL-PENDING |
| O-29.W.preparer_stop_pending_success_after_grace | O-29.W.preparer_stop_native_pending_success_or_retired | W / WIN-KERNEL-PENDING |
| O-29.W.preparer_zero_job_with_authority | O-29.W.preparer_native_pending_q_not_job_count | W / WIN-KERNEL-PENDING |

Reason for all eight replacements: require genuine native pending before STOP/fault, but never force survival past retirement, zero Job occupancy or a late native return. *_or_retired explicitly permits verified retirement/Q winning first. I identities and counterexamples remain unchanged.

The following 43 identities are wholly new, not substitutes for the retained W/I set:

| Added identity | Layer | Capability |
|---|---|---|
| O-29.W.native_observer_calibration | W | WIN-NATIVE-OBSERVER |
| O-29.W.observer_missed_begin | W | WIN-NATIVE-OBSERVER |
| O-29.W.observer_events_lost | W | WIN-NATIVE-OBSERVER |
| O-29.W.observer_wrong_ttid | W | WIN-NATIVE-OBSERVER |
| O-29.W.observer_unowned_target | W | WIN-NATIVE-OBSERVER |
| O-29.W.observer_dies_guard_released | W | WIN-NATIVE-OBSERVER |
| O-29.W.observer_guard_release_unproved | W | WIN-NATIVE-OBSERVER |
| O-29.W.preentry_pause_not_native | W | WIN-NATIVE-OBSERVER |
| O-29.W.delayed_result_delivery_not_native | W | WIN-NATIVE-OBSERVER |
| O-14.W.before_unapproved_collector_sid | W | WIN-TOKEN |
| O-14.W.before_unapproved_collector_instance | W | WIN-TOKEN |
| O-14.W.before_endpoint_squat | W | WIN-TOKEN |
| O-14.W.before_weak_endpoint_dacl | W | WIN-TOKEN |
| O-14.W.before_identification_query_denied | W | WIN-TOKEN |
| O-14.W.before_forge_recomputed_digest | W | WIN-TOKEN |
| O-14.W.before_altered_root_recomputed_digest_authenticated | W | WIN-TOKEN |
| O-14.W.before_replay | W | WIN-TOKEN |
| O-14.W.before_stale | W | WIN-TOKEN |
| O-14.W.before_wrong_session | W | WIN-TOKEN |
| O-14.W.before_wrong_epoch | W | WIN-TOKEN |
| O-14.W.before_wrong_probe_token | W | WIN-TOKEN |
| O-14.W.before_wrong_root | W | WIN-TOKEN |
| O-14.W.before_wrong_pins | W | WIN-TOKEN |
| O-14.W.before_wrong_nonce | W | WIN-TOKEN |
| O-14.W.before_wrong_host | W | WIN-TOKEN |
| O-14.W.after_unapproved_collector_sid | W | WIN-TOKEN |
| O-14.W.after_unapproved_collector_instance | W | WIN-TOKEN |
| O-14.W.after_endpoint_squat | W | WIN-TOKEN |
| O-14.W.after_weak_endpoint_dacl | W | WIN-TOKEN |
| O-14.W.after_identification_query_denied | W | WIN-TOKEN |
| O-14.W.after_forge_recomputed_digest | W | WIN-TOKEN |
| O-14.W.after_altered_root_recomputed_digest_authenticated | W | WIN-TOKEN |
| O-14.W.after_replay | W | WIN-TOKEN |
| O-14.W.after_stale | W | WIN-TOKEN |
| O-14.W.after_wrong_session | W | WIN-TOKEN |
| O-14.W.after_wrong_epoch | W | WIN-TOKEN |
| O-14.W.after_wrong_probe_token | W | WIN-TOKEN |
| O-14.W.after_wrong_root | W | WIN-TOKEN |
| O-14.W.after_wrong_pins | W | WIN-TOKEN |
| O-14.W.after_wrong_nonce | W | WIN-TOKEN |
| O-14.W.after_wrong_host | W | WIN-TOKEN |
| O-14.I.crosshost_sid_not_authentication | I | POLICY |
| O-14.I.crosshost_auth_unapproved_blocks | I | POLICY |

In-place semantic revisions (identities retained): the 16 O-26/O-27 WIN-KERNEL-PENDING rows now require S §13's concrete calibrated observer, bounded witness and retirement-winning cleanup oracle; together with the eight renamed rows these comprise exactly 24. O-14.W.collector_probe_separate_tokens, O-15.W.valid_bound_collector_receipts and O-17.W.probe_denied_owner_simulation now require S §14's actual pipe/OS-token authentication in addition to their existing separation/read-denial assertions. Their profile remains WIN-TOKEN. Global validator/campaign/version/budget references update accordingly. No other per-case semantics or accepted Native tests are weakened. O-01…40, SC-01…20 and V-1…9 are retained.

### Native-pending recipes and real negative controls

Before any of the 24 pending cases, run O-29.W.native_observer_calibration once: private copied ordinary-CPython image + fixed fixture, trace armed, RWH guard, audited single CreateProcessW thread, real kernel target-open begin/break/OpEnd and native return correlated as S §13 requires. Verify no event loss and full owned exit. If calibration is unavailable or fails within the finite witness bound, all dependent cases remain BLOCKED/NOT RUN; no retry or approximate observer is allowed.

For each O-26 domain/controller exit-or-freeze row, establish a new real pending witness by t0+4 and fault only the retained controller handle, with independent surviving supervisor/watchdog/guardian performing STOP. For each O-27 domain/creator-supervisor-watchdog exit-or-freeze row, use the same native interval and fault precisely that actor; independent fixture guardian and remaining authority execute STOP/retirement. Freeze means an explicit reviewed fixture event gate on the actor's control thread, leaving the separate native caller observable when appropriate; creator-freeze does not turn a pre-entry event wait into a native call. The native caller itself must be genuinely blocked on the image I/O before the fault. A fixture control unavailable on the declared host leaves its case INCOMPLETE, not an invented SuspendProcess capability.

For each domain's four revised O-29 rows, STOP immediately at the observed pending interval/retirement boundary and release the image barrier; request native success/error as the target outcome under test, but accept independently verified creator retirement/Q winning first. Never sabotage production I/O or hold the guard until STOP+10 to force that outcome. Late-success/error behavior remains fully required in the injected models; real cases never claim a return branch that retirement prevented. Empty Job count is only a misleading observation challenged by the Q oracle, not a required manufactured kernel state. Native witness + complete retirement/Q + recorded branch is mandatory for W completeness.

Nine WIN-NATIVE-OBSERVER cases have these exact real-layer oracles:

| Suffix of O-29.W. | Real fixture/control and required oracle |
|---|---|
| native_observer_calibration | The real hold/release chronology above establishes the pending causal interval; all identities, pairs and owned exits complete. Not a claim of feasibility before execution. |
| observer_missed_begin | Deliberately configure the owned native trace without required begin events; real trace lacks a required witness. Refuse pending capability and clean certification; independently release/retire/clean. |
| observer_events_lost | Bounded real fixture event load under the trace byte/time caps must produce an actual ETW loss counter to satisfy this negative. If it does not, NOT RUN/INCOMPLETE; no synthetic loss flag or unbounded load/retry. Lost trace cannot certify native Q. |
| observer_wrong_ttid | Produce one real owned decoy-thread file open; it cannot stand in for the registered creator TID/attempt. Reject candidate provenance, preserve actual records and clean both owned actors. |
| observer_unowned_target | Use a separate benign sentinel image/file outside the attempt target identity in the private tree; real event cannot be adopted. No cleanup of sentinel, complete owned accounting. |
| observer_dies_guard_released | Retire only the retained observer handle after native witness; independent guardian must release guard/stop its owned trace and retire callers. Missing native accounting leaves INCOMPLETE, never inferred success. |
| observer_guard_release_unproved | Stop/loss of the owned guard acknowledgment path after acquisition; mere close/termination request is insufficient. Guardian bounds cleanup; no Q/campaign acceptance without release and operation/owned proof. |
| preentry_pause_not_native | Real event-gate pause before API entry, no target I/O interval: reject native classification, retire owned caller safely. |
| delayed_result_delivery_not_native | Real successful call followed by an event-gated delivery pause: native-return/OpEnd precede pause; reject pending classification despite missing controller result. |

Negative case PASS, if later earned, means the malformed observer evidence was correctly rejected and independent owned cleanup completed. Its invalid witness never certifies another case. Loss/opaque cleanup in the negative test itself leaves its execution INCOMPLETE. The bounded event-loss production recipe is NOT PROVEN; inability to realize it is another explicit host-capability blocker, not a policy-layer replacement.

### Actual named-pipe receipt negatives

The three retained WIN-TOKEN positives establish real distinct-token BEFORE/AFTER exchange, actual owner-read/probe-denied simulated root, independent authenticated instance/logon/session identity, and complete no-access/owned-effect evidence. Default DACL or same-token execution does not satisfy them. Negative fixtures do not use the owner's real profile.

All 32 new O-14.W rows run the actual local pipe under the approved P/C contexts. For each suffix below run its separate before_ and after_ identity; no Cartesian extras and no combined PASS. Before variant: zero protected-session writes and zero new helper/creator/preparer/GUI admission after rejection. After variant: use an already independently verified benign Q/accepted BEFORE and reject finalization; zero CLEAN_EXIT/final AFTER success, deletion or next admission. Bootstrap actors/pipe are pre-existing, separately authorized and recorded.

| Tail following before_ / after_ | Concrete native control; oracle |
|---|---|
| unapproved_collector_sid | Actual restricted P or other already approved negative-fixture SID connects/submits; OS token !=C rejected, including if frame claims C. No account creation. |
| unapproved_collector_instance | Different real retained process under C, with same SID but wrong PID/birth/instance; rejected. Exact approved C instance remains valid positive. |
| endpoint_squat | Pre-existing owned fixture server at exact proposed endpoint; FIRST_PIPE_INSTANCE/counterpart instance check refuses. Never adopt, overwrite or globally remove it. |
| weak_endpoint_dacl | Fixture endpoint has a deliberately broader security descriptor than approved template; collector/probe verification refuses delivery/admission. Only disposable kernel endpoint affected, never profile/account ACLs. |
| identification_query_denied | Actual client uses SECURITY_ANONYMOUS SQOS or an approved query-denied context; server cannot establish required identification token. Reject; no privilege/token-DACL repair. |
| forge_recomputed_digest | Real unauthorized P peer emits an altered canonical frame with recomputed SHA-256 and claimed C fields; actual source authentication rejects even with matching digest. |
| altered_root_recomputed_digest_authenticated | Registered C fixture sends an altered approved-root binding and recomputed digest; actual source passes, root binding rejects. This is a binding check, not proof against a malicious trusted collector's unobservable lies. |
| replay | Deliver a previously consumed real frame again through authenticated transport; nonce/sequence/epoch consumption rejects. |
| stale | Actually age a complete fixture capture beyond the unchanged freshness interval under a bounded monotonic event deadline, then send over freshly authenticated channel; reject despite correct source/hash. |
| wrong_session | Authenticated C frame has another approved-fixture session ID; reject independently of valid digest. |
| wrong_epoch | Authenticated frame from wrong epoch; reject. |
| wrong_probe_token | Authenticated frame retains P SID but uses another preapproved fixture AuthenticationId LUID instead of independently attested P's logon identity; reject. Same SID alone does not repair wrong logon binding. |
| wrong_root | Authenticated frame contains another real simulated root identity/volume/directory ID; reject. |
| wrong_pins | Authenticated frame changes exact code/policy pins; reject. |
| wrong_nonce | Authenticated frame uses nonmatching challenge nonce; reject. |
| wrong_host | Authenticated frame claims wrong host/guest namespace/host identity; reject; local SID cannot repair host mismatch. |

Stale-capture specimens are prepared once in the separately bounded common setup (<=40 seconds to cross the 30-second expiry using a monotonic timer/event, no fixed sleep/retry). Use two predeclared fixture sessions: stale BEFORE is captured for its exact later admission; stale AFTER is captured only after an accepted fresh BEFORE and independently verified benign Q in its own session. Preserve those exact bindings through later rejection; do not age an AFTER captured before Q. Empty benign owned domains are recorded explicitly, never confused with unresolved production attempts. Do not prepare them inside a 20-second case and silently exceed its budget. Record actual capture/admission age; no injected clock counts as W. Replay uses actual consumed receipt records. Authentication/semantic mutations are delivered through real pipe peers, not an injected transport adapter. Real DACL/peer token/result/effect records are required.

O-14.I.crosshost_sid_not_authentication rejects a forwarded SID string as cross-host identity. O-14.I.crosshost_auth_unapproved_blocks denies VM receipt admission absent separately accepted mutual-TLS/key/mapping setup. These policy cases do not claim an executed TLS implementation.

### Explicit budget amendment and acceptance prerequisites

| Resource / interval | D1.1 proposed limit | D1.2 proposed change and permission |
|---|---|---|
| W/process case including cleanup | <=10 seconds | <=20 seconds, pending FRIDAY approval; schedule in S §13. No implicit execution authority. |
| Offline aggregate | <=40 minutes | <=85 minutes, pending FRIDAY approval, with no retries. |
| Restricted live actors | <=8 plus external collector | <=8 including guard plus collector; add at most 2 external privileged observer/guardian actors only after separate infrastructure approval. Sequential topologies. |
| Logs / all evidence | <=25 MiB / <=250 MiB | Unchanged, includes raw ETW and copied runtime. Cap => INCOMPLETE; no evidence truncation to obtain PASS. |
| Production STOP request / Q | +5 / +10 seconds | Unchanged. Diagnostic outer cleanup time is not creator grace. |
| Synthetic preparation / stop | 30 / 10 seconds | Unchanged separate prerequisite. |
| R0 / Native runtime | Existing separate proposed envelopes | Unchanged; no runtime authorization. |

Finite aggregate ledger: 225 W x 20 = 4500 seconds; all 264 policy cases <=300 seconds aggregate; common staging/calibration prerequisite setup including stale-specimen aging <=120 seconds; total ceiling 4920 seconds (82 minutes), leaving <=180 seconds margin inside 85 minutes. The nine observer checks are among 225 W, not extra executions. Setup and diagnostic cleanup are not off-ledger. Ordinary manifest/CPython/path source preparation must fit these time/data caps or the campaign stops INCOMPLETE. This arithmetic reconciles ceilings, not proof that the unimplemented suite can meet them. No test may extend its own deadline to consume aggregate margin.

Current design authority does not approve these enlarged resource limits or privileged preparation. If FRIDAY declines them, revise scope/architecture through review; do not run an impossible 10-second case or lower the expected set. A mandatory observer feature, event-loss fixture, authentication token query or transport requirement unavailable within the seven paths triggers STOP. All 497 executions remain NOT RUN; independent A2 findings remain PENDING.

**STOP FOR INDEPENDENT REVIEW AND FRIDAY ACCEPTANCE.**
