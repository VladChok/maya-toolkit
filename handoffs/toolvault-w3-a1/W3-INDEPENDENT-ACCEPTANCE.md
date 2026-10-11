# TOOLVAULT W3-A1 — Independent CI & Integration Acceptance

**Verdict: CONDITIONAL.** The actual synthetic integration results at W3 HEAD are independently corroborated. Two P2 weaknesses in the new gate's acceptance policy prevent unconditional acceptance of that gate as a continuing regression barrier. Neither weakness was exercised in the reviewed CI runs.

**Reviewer:** CODEX / independent backend reviewer  
**Review date:** 2026-10-11 (Asia/Krasnoyarsk)  
**Authority:** SOURCE + CI EVIDENCE REVIEW ONLY / TAKE=0  
**Review branch:** `review/toolvault-w3-a1-independent-acceptance`  
**Disposition:** STOP FOR FRIDAY REVIEW.

## 1. Scope and decision

| Reference | Immutable value |
| --- | --- |
| Repository | `VladChok/maya-toolkit` |
| W2 baseline | `be675a3edb84d76650e2f85b706574bba456912a` |
| W3 reviewed HEAD | `81bd68b3aaf37c38207733fd09eb37efcc6ee635` |
| W3 source branch | `codex/toolvault-w3-ci-gate`; live ref still pointed at the reviewed HEAD |
| Implementation report/evidence | [W3 report at `9b36d50`](https://github.com/VladChok/maya-toolkit/blob/9b36d50e22eee79e2bf740b77342c07c23ec0d36/handoffs/toolvault-w3/W3-IMPLEMENTATION-REPORT.md) |
| Final CI | [38149062300](https://github.com/VladChok/maya-toolkit/actions/runs/38149062300), push, attempt 1, completed/success |
| Earlier CI | [38148313697](https://github.com/VladChok/maya-toolkit/actions/runs/38148313697), push, attempt 1, completed/success, head `2e3a8fcd069aba43a6f8b754af2ffd81ce84c284` |

The final run is on W3 HEAD, not merely on its predecessor. Both jobs checked out that exact SHA. The final run lasted 14:54:10–14:59:01 UTC on 2026-10-11 (21:54:10–21:59:01 Krasnoyarsk). The earlier run is corroborating evidence, not a substitute for the final run.

**Ready for Friday's conditional acceptance review:** yes. **Unconditional acceptance of the reusable W3 gate:** no, pending W3-A1-01 and W3-A1-02 below, or an explicit Friday disposition limited to this exact reviewed SHA. This report authorizes no implementation work or expansion of scope.

No product/test/workflow edits, test execution, CI reruns, merge, PR status changes, or deployment were performed by this review. The publication adds only this review package under `handoffs/toolvault-w3-a1/`, based directly on W3 HEAD. W1/W2 implementation was not repeated.

## 2. Independent evidence method

Live GitHub API reads were used for run metadata, job/step conclusions, complete decoded job logs, artifact metadata and digests, source refs, comparison, trees, files, and upstream action tag refs. The implementation report was treated as a claim to check.

- Source inventory: all 16 Python test modules at W3 HEAD were inspected for class/test declarations, producing 254 test IDs. This was a source inventory, not a new Python discovery execution.
- Each final/earlier full-suite JSON record was matched against its corresponding live job log by test ID, outcome and skip reason. All 254 entries matched on each OS in each run. No source test was absent, no unexpected ID was present, and full-suite IDs were unique.
- The 32 named gate IDs, Windows-only record, full Windows results and Linux skip IDs were compared after normalizing the `tests.` prefix used by explicit loading.
- Browser launch code and all 77 browser-result IDs were checked, rather than relying on installation or aggregate totals.
- Gate-policy counterexamples were evaluated by a JavaScript transcription of the source conditions. They are **static policy analysis**, not executions of the Python gate or CI reruns.
- The workspace shell and Node runtime could not start (host helper/runtime errors). Review continued using GitHub APIs and in-memory analysis. No local clone or local test pass is claimed.

The accompanying [verification.json](evidence/verification.json) records the inventory, matches, hashes and static counterexamples. [live-api-snapshot.json](evidence/live-api-snapshot.json) preserves selected API responses with provenance. The four complete decoded job logs are retained alongside this report.

## 3. Source scope and workflow

[W2 → W3 comparison](https://github.com/VladChok/maya-toolkit/compare/be675a3edb84d76650e2f85b706574bba456912a...81bd68b3aaf37c38207733fd09eb37efcc6ee635) reports two commits ahead, zero behind, with W2 as merge base, and exactly these four files:

| File | Change |
| --- | --- |
| `.github/workflows/toolvault-ci.yml` | Added, +96 |
| `tools/ci/toolvault_ci_gate.py` | Added, +275 |
| `tests/test_toolvault_read_api.py` | Modified, +24 / −0; empty-query regression |
| `docs/toolvault/ARCHITECTURE-OVERVIEW.md` | Modified, +5 / −5 |

No `toolvault/` product file changed. The documentation corrects 17+15 to 19+13, records the accepted once-decoded/empty-query policy and W3 review status, and preserves the immutable historical W1-B finding link.

The [workflow](https://github.com/VladChok/maya-toolkit/blob/81bd68b3aaf37c38207733fd09eb37efcc6ee635/.github/workflows/toolvault-ci.yml) has:

- Top-level `contents: read`; no elevated job permissions, secrets references, environment deployment, release, publish or deploy step.
- `persist-credentials: false` on checkout. Dependency downloads and gate artifact uploads occur; “read-only” describes repository permissions and product scope.
- Push trigger **only** on `codex/toolvault-w3-ci-gate`, plus `workflow_dispatch`. No pull-request, pull_request_target, main, schedule or review-branch push trigger.
- Per-ref concurrency with cancellation; 30-minute Linux and 40-minute Windows limits.
- `ubuntu-24.04` and `windows-2022`, Python `3.13`, Node `22`, Playwright `1.56.0`; actual logs show Python 3.13.16 and Chromium 141.0.7390.37, build 1194.
- Windows sets `core.autocrlf=true` **before checkout**. Browser installation precedes tests. No `continue-on-error` hides gate failures.
- Artifact upload uses `if: always()`, 30-day retention, `if-no-files-found: warn`. Earlier failed gate steps would still fail a job; artifact success alone is not test success.

All action refs are full 40-character commit SHAs, independently matched to upstream tag refs:

| Action | SHA / upstream tag |
| --- | --- |
| checkout | `11bd71901bbe5b1630ceea73d27597364c9af683` / v4.2.2 |
| setup-python | `0b93645e9fea7318ecaed2b359559ac225c90a2b` / v5.3.0 |
| setup-node | `39370e3970a6d050c480ffad4ff0ed4d3fdee5af` / v4.1.0 |
| upload-artifact | `b4b15b8c7c6ac21ea08fcf65892d2ee8f75cf882` / v4.4.3 |

These pins do not make the whole environment immutable: runner images, Python/Node patch versions, OS packages and transitive pip dependencies can move. This is a reproducibility limitation, not evidence of failure in these runs.

## 4. Actual CI results

| Check | Final Linux | Final Windows |
| --- | --- | --- |
| Job | [114498461448](https://github.com/VladChok/maya-toolkit/actions/runs/38149062300/job/114498461448), success | [114498461318](https://github.com/VladChok/maya-toolkit/actions/runs/38149062300/job/114498461318), success |
| Fixtures | PASS; preview 200 | PASS; autocrlf=true; preview 200 |
| Windows-only explicit gate | Not a Linux step | 32 PASS / 0 SKIP |
| HTTP gate | 24 PASS / 0 FAIL | 24 PASS / 0 FAIL |
| Full Python suite | 254 run: **222 PASS / 32 SKIP** | 254 run: **254 PASS / 0 SKIP** |
| P12 JavaScript | **46 PASS**, fail=0, skipped=0 | **46 PASS**, fail=0, skipped=0 |
| Gate-record upload | success; 3 JSON files | success; 4 JSON files |

The earlier run's [Linux job](https://github.com/VladChok/maya-toolkit/actions/runs/38148313697/job/114496237778) and [Windows job](https://github.com/VladChok/maya-toolkit/actions/runs/38148313697/job/114496237844) both completed successfully with the same counts. Both are separately checked in the retained logs and verification data.

### Chromium actually ran

All six browser classes launch `sync_playwright().start().chromium.launch()` and run browser interactions/assertions. Their “Playwright with Chromium is not available” class skip reason is not accepted by the gate on either platform. All individual tests below are `ok` in live logs and PASS in records, with no browser skips:

| Suite | Tests per OS |
| --- | ---: |
| RegistryBrowserTests / B | 17 |
| RegistryBrowserM1Tests / M1 | 14 |
| RegistryInspectorV12Tests / I1.2 | 14 |
| RegistryLibraryV1Tests / Library | 16 |
| RegistryScrollV13Tests / scroll | 9 |
| RegistryScrollV131Tests / focus | 7 |
| **Total** | **77** |

This covers the existing Graphite Library, Inspector, Back, D1H/D2, scroll and focus tests. It does not claim a new independent visual acceptance, C.4 workload, other browsers, or Maya runtime execution.

## 5. Specific integration checks

**B2-C2-01 — covered and passed on both OSes.** [The tail/pin regression](https://github.com/VladChok/maya-toolkit/blob/81bd68b3aaf37c38207733fd09eb37efcc6ee635/tests/test_toolvault_read_api.py#L726) uses events to hold the server tail after the client finishes reading, asserts one open pin, releases the tail, waits for closure and asserts zero pins. Existing serialization/error pin tests also pass. This is synchronization evidence, not a sleep-based assumption.

**B2-C2-02 — covered and passed within the stated regression boundary.** [The three tests](https://github.com/VladChok/maya-toolkit/blob/81bd68b3aaf37c38207733fd09eb37efcc6ee635/tests/test_toolvault_read_api.py#L763) verify: BrokenPipe after a response begins produces only the initial 200 attempt, closes the connection and releases the pin; a connection failure before headers does not cause a 503 retry; an ordinary pre-response store failure still returns 503 for GET/HEAD. [Product handling](https://github.com/VladChok/maya-toolkit/blob/81bd68b3aaf37c38207733fd09eb37efcc6ee635/toolvault/backend/read_api.py#L297) distinguishes a started response/ConnectionError from a pre-response application failure. These synthetic injections do not prove every possible error-response socket-write path.

**Fixture LF integrity — confirmed.** [`.gitattributes`](https://github.com/VladChok/maya-toolkit/blob/81bd68b3aaf37c38207733fd09eb37efcc6ee635/.gitattributes) sets `toolvault/fixtures/** -text`. Both final fixture records report `i/lf w/lf attr/-text`, `text_attr=unset`, and equality of worktree/blob SHA-256; Windows reports autocrlf=true. Independently hashing the UTF-8 source content fetched at W3 HEAD reproduced:

| Fixture | SHA-256 |
| --- | --- |
| catalog-v0.1.json | `672c381519d4b57b0aa78cf15272be00d2790257bd01b8dea4d895f8703463c8` |
| sources/sample.py.txt | `3988bcd0aa5fca5b6718c0110ea9faa6d9512b66cc80faf02bd0f61143548cff` |

Neither fetched fixture contains CR. The sample digest equals the catalog fingerprint and reported preview source revision; both CI previews return 200. See [Windows fixture record](https://github.com/VladChok/maya-toolkit/blob/9b36d50e22eee79e2bf740b77342c07c23ec0d36/handoffs/toolvault-w3/ci/run-38149062300/gate-windows/gate-windows-fixtures.json) and [Linux fixture record](https://github.com/VladChok/maya-toolkit/blob/9b36d50e22eee79e2bf740b77342c07c23ec0d36/handoffs/toolvault-w3/ci/run-38149062300/gate-linux/gate-linux-fixtures.json).

**Once-decoded static routing — confirmed by source and exercised examples.** [Routing](https://github.com/VladChok/maya-toolkit/blob/81bd68b3aaf37c38207733fd09eb37efcc6ee635/toolvault/backend/read_api.py#L225) applies `urlsplit`, one `unquote`, then exact membership in the provider-specific static dictionary; filesystem traversal is not used to resolve request paths. The [regression](https://github.com/VladChok/maya-toolkit/blob/81bd68b3aaf37c38207733fd09eb37efcc6ee635/tests/test_toolvault_read_api.py#L838) checks aliases return the same allowed content/type and denies traversal, wrong-provider, case, NUL, suffix and encoded-separator cases. The gate separately checks three aliases and six denied paths. The historical raw-path policy failure remains historical; this review evaluates the documented once-decoded policy. Double-encoded aliases are implied to remain unmatched by the one-decode implementation but are not separately asserted by these tests.

**Empty `?` — confirmed.** The new [test](https://github.com/VladChok/maya-toolkit/blob/81bd68b3aaf37c38207733fd09eb37efcc6ee635/tests/test_toolvault_read_api.py#L814) exercises both providers, static and health/catalog routes: a bare marker returns 200, static bodies match, API key sets match. Static `?=`, `?&`, `?x=1` and `?v=1` are rejected with 400/bad_parameter. The HTTP gate independently checks `/` versus `/?` and non-empty query rejection. API-body equality beyond matching key sets is not claimed by this new assertion.

**Read-only / unavailable Registry — confirmed in the HTTP gate.** POST/PUT/PATCH/DELETE/OPTIONS each return 405 for both providers. An absent Registry returns 503 with catalog_unavailable and no fixture fallback. The existing browser/status tests also pass. No new mutation routes or product status behavior were introduced by W3.

### The two Windows ConnectionResetError tracebacks

The final Windows live log contains exactly two, at **14:56:59.495 UTC** and **14:58:16.328 UTC**, adjacent to the B and Library browser-suite boundaries. Each stack is:

`socketserver.process_request_thread → finish_request → RequestHandlerClass.__init__ → http.server.handle → handle_one_request → self.rfile.readline(65537) → socket.readinto → recv_into → ConnectionResetError [WinError 10054]`.

Both are standard-library request-read-loop diagnostics. Neither stack contains `toolvault/backend/read_api.py`, `_send`, `_error`, `end_headers`, `wfile.write` or `sendall`. Thus these two logs do **not** show a remaining application response-write failure or a second 503 response. Browser teardown/connection closure is consistent with their timing, but the exact peer action is not proven by the trace alone.

They are non-failing background request-thread diagnostics, not unittest failures. The gate does not generally turn arbitrary background-thread stderr tracebacks into failures; this review classified these specific traces instead of treating every green summary as sufficient proof. No suppression/change is proposed in this review.

## 6. Artifact provenance and record integrity

The final artifact metadata binds both artifacts to repository ID 1410338770, run 38149062300, branch `codex/toolvault-w3-ci-gate` and full W3 SHA. Each API digest matches the upload action's independently fetched live log:

| Artifact | ID | ZIP bytes | Reported SHA-256 |
| --- | ---: | ---: | --- |
| [gate-linux](https://github.com/VladChok/maya-toolkit/actions/runs/38149062300/artifacts/11706516299) | 11706516299 | 8062 | `3deabf35e306209b547c317d737c8208adad291e5f5a34fbed24a61f29b0cc0c` |
| [gate-windows](https://github.com/VladChok/maya-toolkit/actions/runs/38149062300/artifacts/11706576366) | 11706576366 | 9375 | `53eb0bb1d5204b07dcd657666ca7d3c56e06a115fd5866e929ac5703adc08396` |

Both were unexpired when queried, with expiry on 2026-11-10. Earlier-run artifact IDs/digests are also saved and match that run's upload logs.

All seven final gate records at the immutable W3 evidence commit have verdict=PASS, problems=[], the correct head and github_run, expected counts, and consistent runner/OS data. The equivalent seven earlier records have the earlier SHA/run. All HTTP check entries are true. Full-suite and Windows-only result identities/outcomes are corroborated by the live logs.

Fixture records report worktree_clean=true. Later records report false: earlier gate JSON files are written untracked into the checkout, so this is expected from the workflow sequence. It is not evidence of a tracked product diff; conversely, that boolean alone does not independently prove tracked-file integrity after tests.

**Evidence qualification:** the connector successfully returned downloadable ZIP references, but this session could not run a local ZIP/hash reader. The ZIP bytes were not independently rehashed or extracted for a byte-for-byte comparison against the published JSON copies. Artifact provenance and **reported** ZIP digests were checked against live API/log evidence; the gate-record content was read from `9b36d50e22eee79e2bf740b77342c07c23ec0d36` and semantically corroborated as described. Do not interpret this report as a cryptographic certification that every archived JSON byte equals its ZIP entry. A future byte-level archive audit would require only downloading/hashing/extracting those existing artifacts, not rerunning CI.

The prior combined log has CLI job/step prefixes and an encoding residue at its beginning; it is not byte-identical to a raw job log. This review's retained logs come directly from the job-log API, avoiding dependence on that transformed copy.

## 7. Findings and closure criteria

### W3-A1-01 — P2 — XFAIL can produce a green full-suite gate

**Location:** [toolvault_ci_gate.py:95](https://github.com/VladChok/maya-toolkit/blob/81bd68b3aaf37c38207733fd09eb37efcc6ee635/tools/ci/toolvault_ci_gate.py#L95) and [126–140](https://github.com/VladChok/maya-toolkit/blob/81bd68b3aaf37c38207733fd09eb37efcc6ee635/tools/ci/toolvault_ci_gate.py#L126).

Recorder creates XFAIL rows, but cmd_suite only rejects FAIL, ERROR and XPASS. An existing non-Windows-only required regression marked expectedFailure can fail, yield 253 PASS + 1 XFAIL on Windows, satisfy testsRun=254 and zero skips, and make write() emit PASS/exit 0. The analogous Linux case also passes its count/skip checks. There is no approved expected-failure allow-list.

**Impact:** “254 run / zero skips” does not enforce “254 passed”; an unresolved regression can be admitted by the CI gate.

**Current evidence:** no expectedFailure declarations or XFAIL/XPASS results were found at reviewed HEAD. The actual 254 Windows PASS / 222 Linux PASS are corroborated and remain valid.

**Closure:** reject all XFAIL unless a separately approved, exact-ID exception policy is explicitly introduced; verify gate failure/exit nonzero for a synthetic expected failure while preserving normal pass/fail/error/XPASS behavior. A check of unittest.wasSuccessful() alone is insufficient for expected failures. Any implementation or tests require a separate authorized follow-up; none were changed here.

### W3-A1-02 — P2 — Linux skip membership and required-test identity are not enforced

**Location:** [toolvault_ci_gate.py:129–138](https://github.com/VladChok/maya-toolkit/blob/81bd68b3aaf37c38207733fd09eb37efcc6ee635/tools/ci/toolvault_ci_gate.py#L129).

Linux accepts any 32 skipped rows whose reason text belongs to three strings. It never compares their normalized IDs with WINDOWS_ONLY_TESTS. Changing one genuine Windows-only row from SKIP to PASS and one unrelated regression from PASS to SKIP using an allowed reason preserves 222 PASS + 32 SKIP and returns PASS. Separately, a count floor cannot detect removal of a required test when another test replaces its count or the suite has grown above the floor.

**Impact:** the new gate's assertion that “only the 32 Windows-only tests may skip,” and its protection against missing required tests, are weaker than their names imply.

**Current evidence:** all actual skipped IDs match the named list exactly; all 254 source IDs occur once in the actual suites. No test is missing in these runs.

**Closure:** normalize discovery/explicit-load ID prefixes, enforce exact Linux skip-ID membership, preserve zero skips on Windows, and verify presence/uniqueness of the required test inventory (while allowing explicitly reviewed additions). Verify failure for an allowed-reason skip on an unrelated ID, removal of a required ID despite preserved totals, missing browser tests, and unexpected platform skips. Maintain the 19+13 named Windows partition.

No P0/P1 defect was found in this W3 source/evidence scope. These two P2 items justify CONDITIONAL for the gate; they do not justify relabeling the observed CI execution as failed.

## 8. Branch protection and remaining limitations

Live `main` branch metadata reports **protected=false**. The rulesets API returns **403: “Upgrade to GitHub Pro or make this repository public to enable this feature.”** The branch-protection endpoint separately returns **403: “Resource not accessible by integration”**; that second error is an integration-permission limitation, not by itself proof of the repository plan. Together with main metadata and the plan-specific rulesets response, the stated limitation is corroborated: **CI is not a required merge check.**

This workflow also has no main/PR trigger. Existing push results must be checked manually against the exact candidate SHA; a review-branch publication must not be mistaken for a new product CI run.

Unchanged synthetic-only boundaries:

- Windows CI runs as the hosted runneradmin account; its NTFS/symlink/ACL success does not establish non-admin behavior. The author's separate workstation claim was not independently rerun.
- Only disposable synthetic fixtures and the existing test workloads are covered.
- Process termination/restart proofs do not establish power-loss durability.
- C.4 (25,000 rows, concurrent publication/read, full privacy acceptance), live intake/trusted bootstrap, adversarial same-account/cross-account isolation, Maya installation/runtime and production remain out of scope and on HOLD.
- Browser results do not constitute a fresh human visual review or cross-browser validation.
- Merge into main and PR #2 Draft/status remain unchanged.

## 9. Recommendation and stop

Friday may accept the **observed integration evidence at `81bd68b3aaf37c38207733fd09eb37efcc6ee635`** as corroborated synthetic-only CI evidence. Before relying on W3 as an ongoing acceptance barrier, authorize a narrow follow-up to close W3-A1-01 and W3-A1-02, then independently verify the changed gate and any CI run justified by that change. A waiver, if Friday chooses one, should be explicitly limited to this exact source/evidence snapshot and its manually verified test inventory.

Do not rerun the unchanged green CI merely to duplicate evidence. Do not start C.4 or expand into any other HOLD without a new authorization.

**STOP FOR FRIDAY REVIEW.**

## Appendix A. Exact Windows-only IDs

Explicit Windows loading uses a `tests.` prefix; full-suite discovery omits it. Normalized identity equality was checked, not inferred from totals. Columns refer to the final run.

| # | ID | Windows-only gate | Windows full suite | Linux full suite |
| --- | --- | --- | --- | --- |
| 1 | `tests.test_toolvault_windows_handle_walk.DirectoryBufferParserTests.test_bad_utf16_nul_and_short_name_length` | PASS | PASS | SKIP |
| 2 | `tests.test_toolvault_windows_handle_walk.DirectoryBufferParserTests.test_exact_windows_abi_layout` | PASS | PASS | SKIP |
| 3 | `tests.test_toolvault_windows_handle_walk.DirectoryBufferParserTests.test_name_cannot_cross_next_record_boundary` | PASS | PASS | SKIP |
| 4 | `tests.test_toolvault_windows_handle_walk.DirectoryBufferParserTests.test_next_offset_alignment_progress_and_buffer_bounds` | PASS | PASS | SKIP |
| 5 | `tests.test_toolvault_windows_handle_walk.DirectoryBufferParserTests.test_truncated_header_and_name_lengths` | PASS | PASS | SKIP |
| 6 | `tests.test_toolvault_windows_handle_walk.DirectoryBufferParserTests.test_valid_final_without_padding_and_two_record_chain` | PASS | PASS | SKIP |
| 7 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_child_handle_closes_after_recursive_depth_error` | PASS | PASS | SKIP |
| 8 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_handle_closes_after_recursive_enumeration_error` | PASS | PASS | SKIP |
| 9 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_mocked_identity_and_volume_mismatch_fail_closed` | PASS | PASS | SKIP |
| 10 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_new_root_handle_closes_after_validation_error` | PASS | PASS | SKIP |
| 11 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_concurrent_file_replacement_rejected_by_identity` | PASS | PASS | SKIP |
| 12 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_concurrent_swap_to_external_symlink_rejected` | PASS | PASS | SKIP |
| 13 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_depth_entry_and_time_bounds` | PASS | PASS | SKIP |
| 14 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_directory_symlink_rejected` | PASS | PASS | SKIP |
| 15 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_file_access_denied_is_fail_closed` | PASS | PASS | SKIP |
| 16 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_junction_rejected` | PASS | PASS | SKIP |
| 17 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_long_name_when_supported` | PASS | PASS | SKIP |
| 18 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_metadata_only_unicode_and_nested_tree` | PASS | PASS | SKIP |
| 19 | `tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof.test_real_ntfs_missing_root_reports_win32_error` | PASS | PASS | SKIP |
| 20 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_damaged_hot_journal_on_disposable_copies_d18` | PASS | PASS | SKIP |
| 21 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_external_kill_after_build_d03` | PASS | PASS | SKIP |
| 22 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_external_kill_after_file_verification_d05` | PASS | PASS | SKIP |
| 23 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_external_kill_after_pointer_commit_d09` | PASS | PASS | SKIP |
| 24 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_external_kill_after_seal_d06` | PASS | PASS | SKIP |
| 25 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_external_kill_before_build_d02` | PASS | PASS | SKIP |
| 26 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_external_kill_during_pointer_transaction_d08` | PASS | PASS | SKIP |
| 27 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_fresh_process_after_every_lineage_publication_d10` | PASS | PASS | SKIP |
| 28 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_fresh_process_after_first_publication_d01` | PASS | PASS | SKIP |
| 29 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_fresh_process_rejects_damaged_sealed_intent_d17` | PASS | PASS | SKIP |
| 30 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_missing_and_truncated_active_fail_on_fresh_process_d13_d14` | PASS | PASS | SKIP |
| 31 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_missing_and_truncated_control_fail_on_reopen_d18` | PASS | PASS | SKIP |
| 32 | `tests.test_toolvault_generation_store.GenerationStoreTests.test_multiprocess_reader_stays_pinned_d11` | PASS | PASS | SKIP |

Partition: **6 DirectoryBufferParserTests + 13 WindowsHandleWalkProof = 19 handle walker; 13 GenerationStoreTests; total 32.** Some handle-walker tests deliberately use mocks while requiring Windows APIs; the entire set must not be described as 19 independent real-filesystem race proofs.

## Appendix B. Retained independent evidence

- [Live API snapshot](evidence/live-api-snapshot.json): runs, jobs, artifact provenance/digests, source ref, branch-protection/ruleset evidence and action tag refs.
- [Verification data](evidence/verification.json): source inventory, record/live-log matches, 32 IDs, fixture hashes, browser groups, static gate-policy counterexamples and evidence-content hashes.
- [Final Linux log](evidence/run-38149062300-linux.log).
- [Final Windows log](evidence/run-38149062300-windows.log).
- [Earlier Linux log](evidence/run-38148313697-linux.log).
- [Earlier Windows log](evidence/run-38148313697-windows.log).

The gate JSON copies remain linked to their immutable original [final-run evidence directory](https://github.com/VladChok/maya-toolkit/tree/9b36d50e22eee79e2bf740b77342c07c23ec0d36/handoffs/toolvault-w3/ci/run-38149062300), rather than being silently presented as newly extracted ZIP contents.
