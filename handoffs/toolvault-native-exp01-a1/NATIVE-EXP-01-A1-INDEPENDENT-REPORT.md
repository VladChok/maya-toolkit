# TOOLVAULT NATIVE EXP-01 / A-1 — Independent acceptance

**Verdict: ACCEPT — scoped offline T1/T2 acceptance established.**

Reviewer: independent Codex review for FRIDAY. Review date: 2026-10-12. Authorization: REVIEW ONLY / TAKE=0. No implementation correction was made. This verdict does not authorize Maya/mayapy execution, installation, merging, production use, or runtime external ACCEPT.

## 1. Exact source and evidence identity

- Repository: `VladChok/maya-toolkit`.
- Accepted baseline: `705020b2f090e4579eaa608542538298a654b1e5`.
- Reviewed implementation: **`8fcb80945453fe2e538dd86824454bd497d626ef`**, branch `codex/toolvault-native-exp01`.
- Approved design: `8c8eec798993ae6d998d81f4ff8b61c4e7be4156`, branch `review/toolvault-native-exp01-design`; all five design documents inspected.
- Developer evidence: `2a294518a2a8607032d121c8d870e1c008d4085d`, branch `review/toolvault-native-exp01-report`. The supplied 39-character prefix resolves to this full 40-character commit. Evidence files were retrieved at that exact commit; a stale local report checkout was not used as the source of final claims.
- Final hosted run: `38241581162`, original attempt **1**, exact reviewed implementation SHA.

Independent Git tree comparison found **110 existing baseline files unchanged**, including their modes and blob identities. Exactly **11 added files / 1715 insertions / zero deletions** match the authorized G2 write-set. No existing product, UI, Registry, backend, core, fixture, workflow, inventory, threshold, test, or documentation file changed. C.4 is a separate line and was not incorporated. No change to main, PR #2, B10 or Graphite A0 was made.

SHA-256 of `git diff --binary <baseline> <implementation>`: `a6b9260fe648b7e27b38ab7a9a67e60390f7b4e85836789cfaf439b85183187c`.

| Authorized added path | SHA-256 of committed file bytes |
|---|---|
| `maya_module/ToolVaultNative.mod` | `ed8f15c35384f33259b693c477bb9eea2e26517cc381a794ab5194943f824852` |
| `maya_module/shelves/shelf_ToolVault.mel` | `3835c5d2e02a2ada9a299b39dbc76384b469cfb5cf98658a2fd8db6548c4a909` |
| `tests/test_toolvault_maya_native_launcher.py` | `b8436e07992e15e3d37a3bab80b1e845b3a562efd5372631e9b384c9e43c2df2` |
| `tools/maya_native/G4-RUNBOOK.md` | `bf84a6af56b992ac95195558b0cfab341b7a63afca1fb62e97b23d759f8d7d10` |
| `tools/maya_native/run_isolated_maya.ps1` | `3714ac21f00598ba0b5de764fe9bdfd8a7289caa3789ea000f03d99acd599152` |
| `toolvault/maya_native/__init__.py` | `11f3405bce7ad9995dfe8e9f2c3ef6eb4afd5bd143eb8945e5a04ab2d014e216` |
| `toolvault/maya_native/identity.py` | `ac15d7699848552feb8bebdb1a31f8fe7dfeb5098b0f56e3ed54d94ba6538db4` |
| `toolvault/maya_native/jobguard.py` | `c5b11071e33b17e5e98f47793eacc679733157879153592e1be557daafb4a407` |
| `toolvault/maya_native/launcher.py` | `4f16b460fbf5145892d3f0b4f99f52ac723c925b482bd4f161d7f099034b1b19` |
| `toolvault/maya_native/maya_shelf.py` | `3120e86b8552335d977dd7eea692859c7e7d2a1f141efef93e057b3c907a4538` |
| `toolvault/maya_native/server_entry.py` | `2d588ee999c59030bdc3d70c43ad98ebe8177164c90def740e0876404a3c4929` |

Source/history inspection found no donor imports, donor assets, dependency additions, or copied donor implementation identifiable in the reviewed patch. The launcher uses stdlib and its own package; the child reuses existing ToolVault modules. This is a bounded source audit, not a universal proof of authorship against unavailable donor archives. TAKE=0 was preserved.

## 2. Evidence classes and method

| Class | What was inspected or executed | Limit |
|---|---|---|
| Developer-reported | Exact pinned I-1 report, security/test evidence and implementation pins; earlier local controls and reported development failures | Reports are assertions unless corroborated below; their local runs were not relabeled independent |
| Independently reproduced | Clean pinned Windows checkout; existing 34-test Native suite; reviewer-owned scripts outside the checkout, real system-CPython child processes, synthetic stores, Win32 process/Job handles, TCP sockets and failure injections | Local Windows 10 build 19045, CPython 3.13.15; fake browser opener; no Maya and no local Linux execution |
| GitHub-hosted CI | Fresh API metadata for each original attempt, all six full job logs, all six artifact ZIPs and all 21 JSON members; independently recomputed identities/counts/hashes | Hosted Ubuntu and Windows Server 2022, CPython 3.13.16; no Maya; Linux observations belong to hosted CI, not reviewer-local execution |

Local existing-suite command: `py -3.13 -B -m unittest tests.test_toolvault_maya_native_launcher -v`. Result: **exit 0, 34 tests, 27.936 s, OK, zero skips**. The suite includes actual Windows T2 checks and fake/injected T1 dependencies. Passing a test name on Linux does not establish a Windows Job fact; the unsupported branches are explicitly identified in logs.

Reviewer-owned files reside under `toolvault-native-exp01-a1-evidence/`, outside the implementation checkout. They use `GenerationStore.create()` plus the existing synthetic batch only as fixture scaffolding. Expected outcomes, forged READY records, foreign HTTP service, socket competitors and parent-death witness were constructed by the reviewer. No browser UI, Maya, mayapy, live collector, donor code or catalog script was launched. Local full browser/JS regression was not rerun; its evidence is hosted CI.

## 3. G2 contract-conformance matrix

| G2 requirement | Independent assessment | Evidence / qualification |
|---|---|---|
| Exact baseline and 11-file write-set | PASS | Complete tree/blob comparison, not just a path-filtered diff |
| Strict configuration and pinned root | PASS | Absolute resolved root/store, immediate private-temp store, store-id/name domains, no store symlink, required files remain inside resolved root; normalized LF HTML pin plus exact local-byte HTTP fingerprint; invalid configurations rejected before spawn |
| Fixed shelf command / no catalog execution | PASS at source/T1 | Constant `import toolvault.maya_native.maya_shelf as s; s.open_catalog()`; no candidate text interpolation, eval/exec/compile/runpy/dynamic imports, shell execution, pickle/marshal or new execution route in Native runtime code |
| Lightweight Maya-side dependency boundary | PASS at source | Launcher/identity/jobguard do not import backend/core, Qt, third-party packages or Maya; thin shelf imports Maya; existing read API/store are imported only by the child |
| Fixed isolated child and environment | PASS | Explicit executable/argv, `-I -B -X utf8`, fixed reviewed entry file; Windows `CreateProcessW` with quoted argument list, Linux `Popen` list without shell; environment allow-list excludes Python/Maya/proxy/token variables |
| READY process identity | PASS | Private nonce, exact first-line framing and keys, strict numeric types, matching PID, bounded port; 512-byte/10-second ceiling; no trust from health alone |
| OS listener ownership / forged service | PASS | Windows IPv4/IPv6 owner tables; Linux socket-inode ownership; one exact owned 127.0.0.1 listener, wildcard/mapped conflicts rejected; genuine-looking foreign health/static rejected before opener |
| Exact health/security/static contract | PASS | Exact health keys/API/status/revision domain, CSP, DENY/no-store/nosniff; approved Server prefix; bounded direct numeric-loopback requests without proxies; exact Registry bytes; malformed and mismatch cases exercised by the independently rerun suite |
| Windows exclusive effective endpoint | PASS on observed Windows hosts | SO_EXCLUSIVEADDRUSE set before TCPServer bind, both reuse flags false; exact endpoint cannot be rebound; wildcard binding is possible but cannot take the owned loopback endpoint and is rejected by owner checks |
| Windows Job before execution | PASS, actual OS proof | KILL_ON_JOB_CLOSE Job exists before CreateProcess; JOB_LIST assignment inside creation, CREATE_SUSPENDED, HANDLE_LIST; reviewer killed parent at API-return boundary before wrapper stores child handle; exact child kernel handle signaled and execution marker absent |
| Inherited handles | PASS, actual OS proof | Inheritable unrelated event excluded; SetEvent in child fails ERROR_INVALID_HANDLE; Job handle is non-inheritable; closing Job kills child with stdin still open |
| Linux parent lifetime | PASS at source + hosted CI | stdin EOF cooperative shutdown; final Linux proof waits for an exact pidfd opened before killing parent, then checks listener absence. No Windows-style Job guarantee is claimed on Linux |
| Bounded errors and cleanup | PASS for exercised paths | Real early exit, timeout, failed CreateProcess, injected reader-start failure, pre-resume exception, dead-child focus/restart, repeated close; bounded readers/stderr and HTTP resource limits; details below |
| Read-only Registry / no HTTP mutations | PASS | Existing backend/core/UI unchanged, registry provider only; reviewer mutation requests 405, native execution routes 404, catalog 200; store bytes unchanged |
| Existing regressions and skip policy | PASS in final original CI | Exact required inventory plus 34 Native additions, no Native skips, exact 32 approved Linux skip identities/reasons; all required Windows identities pass |
| .mod / shelf / actual Maya lifecycle | NOT PROVEN | Static content matches approved integration form; fake Maya command tests are T1 only; all actual discovery, callback and runtime assumptions reserved for G4 |

The security model remains the approved one: a malicious same-account actor able to replace source/store files is outside scope. The HTML pin is not a signature over the entire application. Ownership is checked at startup and before focus; it is not a continuous service attestation. The browser belongs to the user and may open another tab. No new acceptance pathway, new HTTP mutation endpoint, fallback fixture mode or attachment to an existing foreign server was introduced.

## 4. Reviewer-owned challenge matrix

All results below are actual local Windows observations unless labeled source/injection. Status strings are the launcher API outcomes; this launcher has no separate acceptance-verdict CLI. Python test-process exit codes must not be confused with application statuses.

| Challenge | Construction | Actual result |
|---|---|---|
| Forged READY nonce | Owned harmless child reads nonce but prints 32 `f` characters instead | `identity_mismatch`; opener 0; child exited |
| Forged READY PID | Owned child prints PID -1 or boolean true | `identity_mismatch`; opener 0; cleanup complete |
| Forged port/type/version/API | Port true, 80, 65536; version true; API 0.2 | Every case `identity_mismatch`; opener 0 |
| Genuine-looking foreign service | Separate process serves passing health/security headers and exact pinned Registry bytes; owned child reports its port with its own correct nonce/PID | `foreign_listener`; opener 0; foreign service survives, owned forged child stopped |
| Exact competing endpoint | Separate process attempts 127.0.0.1 on owned port, reuse off/on | Both denied: errno 10048 / Python EACCES 13 |
| IPv4 wildcard competitor | Separate 0.0.0.0 listener, reuse off/on | Bind succeeds; three requests each still return owned Registry bytes; owner snapshot sees both PIDs; focus `foreign_listener`; foreign process untouched |
| IPv6 dual-stack wildcard competitor | Separate :: listener with IPV6_V6ONLY=0, reuse off/on | Bind succeeds; owned bytes still served on 127.0.0.1; mapped/wildcard conflict detected; focus `foreign_listener`; foreign process untouched |
| Child exits before READY | Real owned child exits 73 | `start_failed`; exit 73 observed; child handle closed |
| Parent killed before child resume | Real CreateProcessW called through observing wrapper, suspended inside Job; parent killed before WindowsChild stores handle | Child PID 31016 kernel handle signaled in 0.002 s; IsProcessInJob true; marker absent before and after; no child Python execution |
| Parent killed after serving | Reviewer parent launches real Native child then is terminated | Child PID 38272 kernel handle signaled in 0.309 s; owned listener absent |
| Browser opener false / exception | Fake opener returns false or raises after real process verification | Both `browser_failed`; verified child retained; replacing opener succeeds with `focused`; subsequent close stops child |
| Repeated lifecycle | Three open/10-focus/close cycles; repeated close | One child per cycle (PIDs 2500, 7848, 41076), 30 focus calls, three opener calls with debounce, all child processes/pipes/handles/readers closed |
| Stale child | Kill own serving child; focus; reopen | `start_failed` on dead PID 42836; restart `ready` with new PID 46004 |
| Partial reader initialization | Inject exception when starting Native stderr reader after real child creation | `start_failed`; child and reader list cleared; close idempotent |
| Invalid configuration | Relative/absent root, invalid uppercase store ID, wrong store parent | `config_invalid`; zero spawn calls |
| Unicode paths | Real copied reviewed root and private TEMP/store with spaces, apostrophe, Cyrillic, CJK and emoji | `ready`, PID 16184, port 52441; actual listener ownership and exact static bytes verified |
| Invalid path characters | Nonexistent paths containing unpaired high/low surrogate or NUL | Each `config_invalid`; no child |
| Failed OS process creation | Ordinary file used as executable, eight initial and 24 follow-up attempts | Each launcher result `start_failed`; no retained child/guard/readers; stable handle count after initial failure; exact-resource follow-up below |
| Exception before ResumeThread | Raise from observing test hook after proving real Job membership | PID 46320 terminated; exact kernel handle signaled; suspended true; marker absent |
| Extraneous inherited handle | Create inheritable event; child attempts SetEvent on its handle value | SetEvent false / error 6; parent event remains unsignaled; Job handle non-inheritable |
| Job close with live stdin | Close Job while harmless child blocks on stdin still open | Exact child handle signaled within five seconds; excludes reliance on EOF alone |
| Actual READY timeout | Owned child reads nonce but sleeps; reviewer timeout 0.15 s | `ready_timeout` after 5.161 s including graceful wait/forced cleanup; process exited, all pipes closed, no readers |
| Registry mutation boundary | POST/PUT/PATCH/DELETE/OPTIONS health; GET execute/launch/catalog | 405 for all five mutations, 404 for execute/launch, 200 catalog; all three synthetic store files byte-identical before/after |

### Process creation and socket interpretation

The creation-window control wraps the **real** `CreateProcessW`, pauses immediately after it returns successfully, reads its PROCESS_INFORMATION and calls the real `IsProcessInJob`. The wrapper has not returned to `WindowsChild`, so the implementation has not yet assigned `self.handle/self.pid`. An independent observer opens the exact child process kernel handle, kills only the witness parent, waits on that handle, and checks that the child execution marker never appeared. This tests the early failure window more directly than merely observing the later `before_resume` hook.

Microsoft documents JOB_LIST assignment at process creation and the HANDLE_LIST inheritance contract; this is consistent with the observed membership and termination. JOB_LIST requires Windows 10 / Windows Server 2016 or later; this review makes no claim for older Windows. [Microsoft process-thread attribute documentation](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute).

Windows specific-endpoint exclusivity is not whole-port reservation across every interface. The competing wildcard listeners above really bound and listened, while 127.0.0.1 traffic still reached the owned server. The launcher rejected those conflicts at its next identity check. This matches the documented specific-address/wildcard distinction and does not constitute successful rebinding of the protected endpoint. [Microsoft SO_REUSEADDR / SO_EXCLUSIVEADDRUSE documentation](https://learn.microsoft.com/en-us/windows/win32/winsock/using-so-reuseaddr-and-so-exclusiveaddruse).

Timing limits are distinct: READY wait is at most 10 s, graceful cleanup can add 5 s plus bounded forced waits and reader joins; an HTTP timeout is a per-socket-operation timeout, not a universal wall-clock deadline. The timeout control's 5.161 s is therefore reported as observed, not mislabeled a 0.15 s total operation. OS API scheduling and arbitrary same-user code are not claimed to have a hard real-time bound.

### Reviewer harness corrections and retained first failures

The initial 28-case ledger contains **27 PASS and one reviewer assertion failure**: the competing bind was correctly denied, but the reviewer initially allowed WinSock 10013/10048 and omitted Python's EACCES 13. A focused corrected control observed `bound=false, errno=13`. No implementation/test change followed.

The seven-case follow-up ledger contains six PASS and one overstrict aggregate handle-count assertion: eight rejected process creations changed the host count from 181 to 182. A separate 24-attempt control observed `[163, 165, 165, ... 165]`, stable after its initial failure. This does not establish zero process-wide initial allocations. An additional exact-resource audit observed all **seven owned kernel handles** (Job plus six pipes) invalid with error 6 and all **six CRT descriptors** closed after failed CreateProcessW. The actual invalid-image code was **216**, not the reviewer's initial expected 193; the corrected control permits the two invalid-image variants. No per-attempt owned handle leak was reproduced.

Two optional `py`-launcher diagnostic invocations produced no completed result and were cancelled; they are not counted as passes. The exact-resource control was then run directly with the system CPython executable and a watchdog active before imports, and completed successfully. The raw diagnostic and corrected logs are preserved. CI summarization also needed UTF-8 output, and explicit Windows-only test IDs needed removal of their standard `tests.` prefix; those were reviewer tooling corrections, not product failures or altered evidence.

## 5. Hosted CI — all three original attempts

Metadata was checked using `/actions/runs/<id>/attempts/1` and its jobs endpoint. Job SHA, run attempt, gate environment HEAD and run ID all agree. No rerun or newly dispatched CI is substituted for an original failure.

| Original run / SHA | OS job | Result | Python raw outcomes | Native | Browser | JS |
|---|---|---|---|---|---|---|
| 38239890348 / `cc30502d1b76c80d9ce6fa47a6995a8f907d7557` / attempt 1 | Linux 114779605691 | FAIL | 282 PASS + 32 SKIP + 1 FAIL = 315 | 31 PASS + 1 FAIL | 77 PASS | step skipped after suite failure |
| same | Windows 114779605884 | PASS | 315 PASS | 32 PASS | 77 PASS | 46 PASS |
| 38240678731 / `c0326f32ad32da8bbcf79c9f638cd86af52432b7` / attempt 1 | Linux 114782224201 | FAIL | 283 PASS + 32 SKIP + 1 FAIL = 316 | 33 PASS | 76 PASS + 1 FAIL (L14) | step skipped after suite failure |
| same | Windows 114782224405 | PASS | 316 PASS | 33 PASS | 77 PASS | 46 PASS |
| 38241581162 / `8fcb80945453fe2e538dd86824454bd497d626ef` / attempt 1 | Linux 114785230577 | PASS | 285 PASS + 32 SKIP = 317 | 34 PASS | 77 PASS | 46 PASS |
| same | Windows 114785230134 | PASS | 317 PASS | 34 PASS | 77 PASS | 46 PASS |

Every run/OS had HTTP **24 PASS / 0 FAIL** and fixture gate PASS, preview HTTP 200, fixture bytes matching Git blobs. Each Windows run additionally executed the exact **32 Windows-only identities**, 19 handle-walker and 13 GenerationStore, all PASS. Each Linux suite skipped exactly those 32 identities with the existing three approved reasons; no other skip, Native skip, missing/duplicate identity or unexpected outcome was accepted.

The unchanged v2 inventory has **283 required identities**, including **77 browser identities**. Its sorted-ID SHA-256 is `21503fd7db15edf9fee8b0597293d8a8c1553daf3594813d34fe1a2386b98fbf`. Independently parsed ASTs at the three exact SHAs contain 32, 33 and 34 Native methods respectively; each suite's identities equal the required inventory union that exact Native set. The final total of 317 is therefore 283 + 34. Native additions remain additions, not newly edited required inventory entries.

Hosted environment: Linux `Linux-6.17.0-1022-azure-x86_64-with-glibc2.39`; Windows `Windows-2022Server-10.0.20348-SP0`, `core.autocrlf=true`; Python 3.13.16 on both. The unchanged workflow uses Playwright 1.56.0/Chromium and Node 22. Native opener tests use fakes; the 77 existing browser tests are actual hosted Chromium tests.

Fixture catalog SHA-256: `672c381519d4b57b0aa78cf15272be00d2790257bd01b8dea4d895f8703463c8`; fixture source/preview revision: `3988bcd0aa5fca5b6718c0110ea9faa6d9512b66cc80faf02bd0f61143548cff`. Gate `worktree_clean=false` after the initial fixture step is consistent with generated untracked gate files; it is not used as a substitute for source pinning or the independent tree comparison.

### Historical failures

**First run, Linux Native N-6:** `test_n6_parent_termination_owned_child_cleanup` failed because `connect_ex` still returned 0 when the test expected listener absence. Its original test waited on the witness parent's stderr EOF, which did not prove that the separate owned child had exited. The next source revision opens the child's exact pidfd before killing the parent and waits for it before checking the listener. The changed proof, subsequent Linux original runs and independent Windows exact-handle controls support closure of that specific proof race. The original failing run remains FAIL; no stronger conclusion about its instant of failure is invented.

**Second run, Linux L14:** `test_toolvault_registry_library_v1.RegistryLibraryV1Tests.test_l14_d2_empty_pages_intercepted` failed at line 379. Expected announcer: `End of the catalog. No additional tools were returned.` Actual: `No additional tools on this page.` The call log repeatedly resolved that unexpected text. Final CI passed the same unchanged test. **Root cause is not established; the historical L14 failure remains an explicit P3 residual observation.** A subsequent pass is not a root-cause explanation or proof that intermittency has been eliminated. No existing UI/test was changed, and no B10 diagnostics were performed.

Original run: [38239890348, attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38239890348/attempts/1).

Original run: [38240678731, attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38240678731/attempts/1).

Original run: [38241581162, attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38241581162/attempts/1).

### Artifact verification

All six ZIP downloads were retrievable. Each archive passed CRC validation; independently computed byte size and SHA-256 matched GitHub artifact metadata. All 21 JSON members parsed, and each environment HEAD/run matched its original run. These hashes establish correspondence with the retrieved GitHub artifacts; they are not an independent signature on every behavioral assertion inside a test.

| Run | Artifact ID / name | ZIP bytes | ZIP SHA-256 |
|---|---|---:|---|
| 38239890348 | 11742857672 / gate-windows | 11063 | `5c5febd168deed1eed7666da9ad08fa311ad4be77f486d0e24dcb02d43f663a4` |
| 38239890348 | 11742212180 / gate-linux | 9949 | `493bc1234cdde94def5ff166fcf43e1469f7d76ac67786e52579d5dc4665de9a` |
| 38240678731 | 11743013578 / gate-windows | 11162 | `e69ad1dc1eb30af1a6a6ab53f66287b34cfce1b8d4db1082aa960b3d48bf2e84` |
| 38240678731 | 11742919009 / gate-linux | 10368 | `ad4107dd00f5534b95d4d99c2c727dd15a39c1093ef174c310ff7b5fd3cbf4e3` |
| 38241581162 | 11743380592 / gate-linux | 9716 | `6ae9526d2a899bd6951a4b688c7895b02bc0978b76929f071ae3c7bb1fcd4a96` |
| 38241581162 | 11743221883 / gate-windows | 11299 | `804a0e6baf50bd9faeb8e0e7fa83192567387a176d8e966317e7a615e19f87fa` |

| Run | ZIP member | Uncompressed bytes | SHA-256 |
|---|---|---:|---|
| 38239890348 | `gate-windows-fixtures.json` | 1248 | `1ea60f79eaf4356d8f2d0f9cdb7a2c4e3961258dfbc7cf92a1a76f2da7f5bc44` |
| 38239890348 | `gate-windows-http.json` | 3303 | `e4297df6e32d2cd3499fb7493bf26d37e075e734d6fa851b1b6f4055f0e8441e` |
| 38239890348 | `gate-windows-only.json` | 7424 | `06c2fefabc700b30cc0f362a6c395e7f93cda98d9ed2b067a081c4f1974ca65f` |
| 38239890348 | `gate-windows-suite.json` | 69485 | `6a0f23a0b9357e9633834e131b087db7948a267fed3fa75e69c6598d8674b1f3` |
| 38239890348 | `gate-linux-fixtures.json` | 1230 | `b485a035ca534bd58de8019648a3808300db318c17801d96e2581597baac2e3b` |
| 38239890348 | `gate-linux-http.json` | 3158 | `f5a836740d30b8ce3e404ed9cf4a1bb2cbe75c8a0a06f320a6fd2c854e182949` |
| 38239890348 | `gate-linux-suite.json` | 68724 | `697ca7159f6a1c5ae88a5013e57bae9d24fb0c417f2a434f6e3d4285ef63220f` |
| 38240678731 | `gate-windows-fixtures.json` | 1248 | `efc0dd8d96f3a1db3b6d7a8a702845d326775ac5a8a08dd08d42b44d70c78bad` |
| 38240678731 | `gate-windows-http.json` | 3303 | `f7e06ea92c38c2ed3a667bd9aa4452b3b1029de01d06bd476f62fbe778619484` |
| 38240678731 | `gate-windows-only.json` | 7423 | `1d1950d828e1f90c3149640607ce601994d0d950d09b445e2f06c8b7c5792424` |
| 38240678731 | `gate-windows-suite.json` | 69858 | `4700ebca56e4c2f5906fa866260e56140fbc5f119b4b66ba55eac96797298e76` |
| 38240678731 | `gate-linux-fixtures.json` | 1230 | `1d6a210940381953d87f2e25039f0469f8a2d02b0cabdd6a16757aee84e5a8a0` |
| 38240678731 | `gate-linux-http.json` | 3158 | `14edd42c31fba09e42592d0c56a6d7e3e66075d0d739b6a8bafdaf035ee5fd17` |
| 38240678731 | `gate-linux-suite.json` | 70495 | `b6670a943432d3b8fc2954f3454a7629746d3e2755fca970d3e8f022130c6cdc` |
| 38241581162 | `gate-linux-fixtures.json` | 1230 | `90bf4530a18f995969cfe6f495a5a828623fb6757b84db2fc7f3fded3f1ac0d5` |
| 38241581162 | `gate-linux-http.json` | 3158 | `77647391f1f31e4f24de06bf6141901bb6abc5868f8c704b2574a09fd5d6bdf6` |
| 38241581162 | `gate-linux-suite.json` | 68849 | `9a29341f2d874745ff827d64965deeab5bb61d091a395d95e0da1089fa4484ae` |
| 38241581162 | `gate-windows-fixtures.json` | 1248 | `5d2e6b03287a365c6ca6db95e10ca510271734b8f7ded77ae146f47524ed2952` |
| 38241581162 | `gate-windows-http.json` | 3303 | `0f7d895be8536698aa90faeabe9221b8045a0a8800bf27dfd99c59648b7e11c1` |
| 38241581162 | `gate-windows-only.json` | 7422 | `7adf9fe10f704ca918eee74569e84d7ac2a43c2a7b8bb70c131c325e3c0ce9c0` |
| 38241581162 | `gate-windows-suite.json` | 70153 | `10aa16b43e6991e89de1b19fef90c987caa512b33800ae58c3133cc580df342f` |

| Run | Original job log | SHA-256 |
|---|---|---|
| 38239890348 | [114779605691](https://github.com/VladChok/maya-toolkit/actions/runs/38239890348/job/114779605691) | `f0ca21543d15f8255a46f1a096c4f0dcfad880043da8f0965a691b6a8337be12` |
| 38239890348 | [114779605884](https://github.com/VladChok/maya-toolkit/actions/runs/38239890348/job/114779605884) | `a77ca25b2164b4469f30bfc68b58435958ea30b0ada5e659383a39f0590e5ce0` |
| 38240678731 | [114782224201](https://github.com/VladChok/maya-toolkit/actions/runs/38240678731/job/114782224201) | `3710c97e5d02dcfa1d9c6077994b4389f4f30b9f9477568943d3e5c81f2364cb` |
| 38240678731 | [114782224405](https://github.com/VladChok/maya-toolkit/actions/runs/38240678731/job/114782224405) | `1edcc264c3b16949140f7d621384349a3cabcf0157d65e3bfe303c8fba325b00` |
| 38241581162 | [114785230134](https://github.com/VladChok/maya-toolkit/actions/runs/38241581162/job/114785230134) | `ce1b2147887ee65a5fb7539664323b5f786712de406516e5f0de3e184818807e` |
| 38241581162 | [114785230577](https://github.com/VladChok/maya-toolkit/actions/runs/38241581162/job/114785230577) | `e294bc71147a46de25cdb459be5ed119da1500863fc5df69d798b73c5661cb05` |

## 6. Windows / Linux T1-T2 boundaries

- **Windows locally reproduced:** real processes and loopback sockets, exact endpoint denial, allowed wildcard binding/routing plus rejection, Job membership before execution, parent termination before wrapper ownership assignment and after serving, Job-close kill, excluded inheritable sentinel, Unicode root/TEMP, cleanup after partial initialization. Local OS is Windows 10; final hosted Windows evidence separately covers Server 2022.
- **Linux hosted evidence:** actual numeric-loopback ownership by socket inode, all six competing endpoint/wildcard binds denied with errno 98, EOF shutdown and exact-pidfd parent-death proof in final run. Source uses no Linux Job emulation. The Windows-suspended-child test's Linux unsupported assertion is not represented as a Windows OS test executed on Linux.
- **T1 injection/fakes:** invalid identity/health/static responses, fake browser behavior, fake Maya commands/scriptJob and controlled exceptions. These strengthen failure-path coverage without being called real Maya observations.
- **Not executed independently:** local Linux session, local full browser/JS suite, actual browser launch from Maya, actual Maya or mayapy, isolated G4 script. No result for these is invented.

## 7. G4 readiness conditions — NOT PROVEN

The `.mod`, fixed shelf MEL, Maya adapter and prepared PowerShell/runbook were inspected statically. Their shape matches the G2 write-set and integration plan. The runbook explicitly requires separate authorization and stops if startup suppression cannot be proven. Its `FridayAuthorizedG4` switch is a scope guard, not authorization in itself.

Before separately authorized G4, require:

1. Pin this implementation and record the exact Windows, Maya 2026, mayapy and browser builds. Confirm mayapy path derivation, Python syntax/stdlib availability, `-I -B -X utf8` behavior, Windows Job nesting/ownership and TCP owner APIs inside the real Maya environment. CPython 3.13 evidence is not Maya 2026 compatibility evidence.
2. Verify Autodesk module syntax, relative module/shelf paths, shelf discovery, `quitApplication`/`scriptJob` semantics and startup/plugin suppression for that exact Maya build. Review inherited script/module/plugin paths and both Python and MEL startup surfaces before launch; setting one environment variable is not proof of total isolation.
3. Use only the new isolated Unicode profile and synthetic store. Confirm the actual user-profile locations, redirections and reparse points before before/after manifests; the prepared script's default Documents/maya assumption and file-only reparse check alone do not establish coverage of every possible profile location. No user-profile installation is authorized.
4. Execute the runbook's actual N-1 through N-10 matrix, retaining screenshots/logs, exact PID/Job/listener proof, repeated-click/scriptJob observations, normal quit and forced termination of only the isolated Maya instance, and byte/mtime/name manifests. Prepare separately reviewed hostile-looking synthetic display names for N-10; the ordinary default batch does not prove that visual case.
5. Record browser failure/focus behavior and all first failures. Do not close the user's browser or disconnect the machine's network without the separate scope the runbook requires. Stop for profile changes, missing ownership/cleanup proof or any need for implementation/API/UI corrections.

Every Maya-specific item above is **NOT PROVEN**, including native import behavior, module/shelf loading, callbacks, browser launch, normal and abnormal Maya termination and user-profile non-interference. G4 readiness means a prepared, reviewable next experiment, not permission to execute it.

## 8. Remaining findings and independent decision

| ID | Severity / status | Assessment |
|---|---|---|
| A1-R01 — historical L14 announcer failure | P3 residual, OPEN | Reproduced in original hosted evidence; final pass does not explain it. Existing browser behavior remains a separate observation; no Native-caused regression was established |
| G4 runtime assumptions | Boundary, NOT PROVEN | Require separate authorization and actual Maya verification; not a T1/T2 pass or a newly discovered Native implementation defect |
| Reviewer process-wide initial handle increase | Measurement limitation | Initial +1/+2 observed; no further growth across 24 failures; exact owned Job/pipes/descriptors closed. No reproducible owned-resource leak established |

**No reproducible P0/P1/P2 Native implementation violation remains in the reviewed scope.** All required negative-control families were exercised, actual Windows Job/socket facts were observed, final original CI supplies Linux/Windows T1/T2 and unchanged regression evidence, and the exact 11-file boundary holds. The evidence supports **ACCEPT — scoped T1/T2 acceptance established**, with historical L14 explicitly retained and G4 entirely unproven.

This report does not clear unrelated historical B10 work, authorize merging, establish production readiness or grant runtime external ACCEPT. No CI was dispatched and no implementation or existing tests were edited by the reviewer. The report is published only on a separate review branch.

## 9. Evidence manifest and reproducibility

Local evidence directory: `C:/Users/vladek/Documents/ChatGPT/MAYA/toolvault-native-exp01-a1-evidence/`. Raw hosted metadata/logs/ZIPs are under the three run-ID directories. Reviewer scripts are outside the implementation tree. Synthetic stores created by completed controls were removed only after checking their resolved owned path. Unicode copied source/evidence is retained in this evidence directory for review.

Reviewer control commands (ordinary system CPython, never mayapy):

```text
py -3.13 -B reviewer_controls.py
py -3.13 -B reviewer_extra.py
py -3.13 -B repeat_create_failure.py
<system-python.exe> -B -c "import faulthandler,runpy,sys;faulthandler.dump_traceback_later(8,exit=True);sys.path.insert(0,'toolvault-native-exp01-a1-evidence');runpy.run_path('toolvault-native-exp01-a1-evidence/create_resource_audit.py',run_name='__main__')"
```

The first three scripts are invoked by their full evidence-directory path (or from that directory); the fourth is from the workspace parent. `reviewer_controls.py` intentionally retains its original errno assertion, so an unchanged replay reproduces that reviewer-ledger failure; `reviewer_extra.py` contains the corrected focused endpoint control. Likewise the extra script retains the stricter process-wide count assertion; the separate repeat/resource audits document the narrower verified conclusion. These are evidence of the review as performed, not a proposed product test patch.

| Local evidence file | SHA-256 |
|---|---|
| `reviewer_controls.py` | `f713dfeb675664bd0000ecdb55479627f2370dae58730bb4731c697c6acd507f` |
| `parent_witness.py` | `ce51195cdf28fe6badf8130f206d46f7148dc6a36068575828aabb28344426d9` |
| `socket_witness.py` | `6f3f0b99c10769615a0a3dff826788176fa18fa88fb4ce3ded7a73356b2ca059` |
| `reviewer_extra.py` | `9d32ba06172ae0e289099dd9a034384f20f717a8fc126c3e3b14ef148bd0113e` |
| `repeat_create_failure.py` | `7d09fa0570e79528cbadfbb627bcd8cb7232282c317f78ba27909b26514f3a65` |
| `create_resource_audit.py` | `e090dd44cdb79db49a06393ffc11ef4cc0db82e5c88decab2cb930112626851a` |
| `reviewer-results.json` | `4ebad51021e20083b12e385ce72dd29485e078e6bbd1bdbdf40b0fba429068c0` |
| `reviewer-extra-results.json` | `9475a7083c4de9c8ed8d11f1147a0e70469169c920945db336f0fe43fc868af8` |
| `create-failure-results.json` | `1d7add2b2896d76727bc2a97cabe14e50c652e40631804c14cc4517986982fd5` |
| `create-failure-resource-results.json` | `f91c5952c82c886ff9d9496861d06e9e2034e135fc8c7183b948d65012aa731f` |
| `native-suite-independent.log` | `43b7488df93d3e90352478394eaf4198c61a4410f4d130ace7118bb550e23ab6` |
| `reviewer-controls.log` | `754f3771b051d3c1cc6e274ecb5fd832a2d1477d7dec793ffcd31f5a6fd26ece` |
| `reviewer-extra.log` | `831599cb9be0fa7e1400cc76a91e171842f06ed1dbc9fac0f99750444ab91fa6` |
| `create-resource-direct.log` | `38338ff6bc86bfa9199640f12b87d1a4116f401291bda5e30b38f30138da730f` |
| `create-resource-final.log` | `8ee603a1db2117caf76e0b2df1cdd9a16d72ec88b004f0b72fc57261f2271481` |
| `ci-independent.json` | `4ff62d789cd546df2dc539e422ee41bddafc6c3a0f8c31e94f650b06edbb3187` |
| `audit-verified.json` | `081c94753de8c2ea1410430abf68c00cc009433f99a291c4b06208c988ec1246` |
| `capture_ci.py` | `03bac105890601444399eabadbdbd3c8b206423c6587861d2cd0e47533b16692` |
| `verify_audit.py` | `352a2df6895e35e26723db3893423981de8abf120ceb9839699b307de1d8baae` |

### Exact final Native identities

Each identity below is prefixed `test_toolvault_maya_native_launcher.NativeLauncherTests.` and was PASS in both final hosted OS suites and the independently executed Windows Native suite. Platform-conditional semantics remain as described above.

```text
test_c1_cleanup_registered_before_mid_test_failure
test_fingerprint_mismatch_fail_closed
test_focus_rechecks_owner_health_before_debounce
test_health_malformed_and_exact_contract
test_n1_real_identity_and_job_before_execution
test_n2_invalid_configuration
test_n2_invalid_store_identity_exits_before_ready
test_n2_missing_configuration_does_not_spawn
test_n2_real_child_exit_before_ready
test_n2_real_ready_timeout_cleanup
test_n2_registry_health_503_no_fallback
test_n3_actual_foreign_listener_rejected_before_health
test_n3_duplicate_and_wildcard_listeners_fail_closed
test_n3_forged_child_nonce_never_opens_browser
test_n3_forged_ready_matching_foreign_health_and_static
test_n3_ready_strict_invalid_and_forged_fields
test_n3_second_process_exclusive_endpoint_and_wildcards
test_n3_unrelated_port_collision_does_not_get_reused
test_n4_busy_during_start_and_close_cancels
test_n4_maya_layer_fake_one_script_job_no_maya_execution
test_n4_repeated_open_focus_debounce_one_child
test_n5_browser_failure_keeps_verified_server
test_n6_close_idempotent_restart_and_dead_child_focus
test_n6_eof_shutdown_and_job_close
test_n6_parent_killed_while_child_suspended_in_job
test_n6_parent_termination_owned_child_cleanup
test_n7_unicode_root_temp_store_paths
test_n8_child_binding_performs_no_reverse_dns
test_n8_s4_environment_isolation_and_loopback_only
test_s1_s3_no_catalog_execution_or_sensitive_messages
test_s2_read_only_existing_routes_no_new_endpoints
test_s4_stderr_retention_bounded_and_reader_cleanup
test_t1_injected_identity_failures_cleanup_without_opener
test_t1_unexpected_probe_error_is_explicit_and_cleans_up
```

Source links: [reviewed implementation](https://github.com/VladChok/maya-toolkit/tree/8fcb80945453fe2e538dd86824454bd497d626ef), [approved G2 design](https://github.com/VladChok/maya-toolkit/tree/8c8eec798993ae6d998d81f4ff8b61c4e7be4156/handoffs/toolvault-native-exp01), [pinned developer report](https://github.com/VladChok/maya-toolkit/tree/2a294518a2a8607032d121c8d870e1c008d4085d/handoffs/toolvault-native-exp01-i1).

**STOP FOR FRIDAY REVIEW.**
