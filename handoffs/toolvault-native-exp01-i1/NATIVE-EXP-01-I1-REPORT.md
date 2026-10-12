# Native EXP-01 / I-1 — implementation report

**READY_FOR_INDEPENDENT_REVIEW**, T1/T2 only.
No Maya-runtime PASS, Maya compatibility or final ACCEPT is claimed.
**STOP FOR FRIDAY REVIEW.**

## Pins and exact write-set

Repository: VladChok/maya-toolkit.
Baseline: **705020b2f090e4579eaa608542538298a654b1e5**, initial product tree df09aca9a449a79cb19d311f2770435fba3b4566.
Design: **8c8eec798993ae6d998d81f4ff8b61c4e7be4156**; all five documents read; hashes in [pins](implementation-pins.json).
Implementation: **8fcb80945453fe2e538dd86824454bd497d626ef**, branch **codex/toolvault-native-exp01**.
Report branch: **review/toolvault-native-exp01-report**, separately based on the same baseline.
Eleven new files, zero existing-file modifications/deletions: [exact diff](implementation-exact.diff).
Diff SHA-256: a6b9260fe648b7e27b38ab7a9a67e60390f7b4e85836789cfaf439b85183187c.

    maya_module/ToolVaultNative.mod              |   3 +
     maya_module/shelves/shelf_ToolVault.mel      |   6 +
     tests/test_toolvault_maya_native_launcher.py | 690 +++++++++++++++++++++++++++
     tools/maya_native/G4-RUNBOOK.md              |  59 +++
     tools/maya_native/run_isolated_maya.ps1      |  69 +++
     toolvault/maya_native/__init__.py            |   2 +
     toolvault/maya_native/identity.py            | 182 +++++++
     toolvault/maya_native/jobguard.py            | 223 +++++++++
     toolvault/maya_native/launcher.py            | 332 +++++++++++++
     toolvault/maya_native/maya_shelf.py          |  47 ++
     toolvault/maya_native/server_entry.py        | 102 ++++
     11 files changed, 1715 insertions(+)

Existing product, UI, API, Registry, fixtures, CI, inventory, C.4 and B10 files are unchanged.
No main/PR #2 changes, donor imports, real library intake or catalog execution.
Source history retains the initial incomplete checkpoint and all subsequent changes; no force-push.

## Implemented behavior

open_catalog/focus_catalog/close_catalog manage one owned child with explicit statuses,
bounded READY/HTTP/cleanup waits, debounce and idempotent close.
Opening requires owned child/Job, strict private nonce/PID/port READY, OS listener ownership,
exact health/security headers and local Registry fingerprint.
A forged READY targeting a genuine matching foreign health/static server is rejected.
Browser-opener failure returns BROWSER_FAILED and retains the verified READY server.

Parent code uses stdlib and validated paths. Child flags are -I -B -X utf8, with minimal environment
and fixed reviewed code. It serves only the existing read-only Registry API, numeric loopback,
an OS-assigned port, and no reverse DNS. Stderr retention is64 KiB; child request threads are bounded to16.
Windows applies a non-inheritable KILL_ON_JOB_CLOSE Job atomically during process creation,
proves membership while suspended, then resumes. Only three pipe handles are inherited.
Both serving-child and pre-resume parent termination are proven. Linux uses stdin EOF and exact-child pidfd.
Windows Job support is explicitly unsupported on Linux; Linux tests do not claim Windows-specific proof.

## All CI attempts retained

| Run | SHA | Attempt | Linux suite | Windows suite | Overall |
|---|---|---|---|---|---|
| [38239890348](https://github.com/VladChok/maya-toolkit/actions/runs/38239890348) | cc30502d1b76 | 1 | {'PASS': 282, 'SKIP': 32, 'FAIL': 1} | {'PASS': 315} | failure |
| [38240678731](https://github.com/VladChok/maya-toolkit/actions/runs/38240678731) | c0326f32ad32 | 1 | {'PASS': 283, 'SKIP': 32, 'FAIL': 1} | {'PASS': 316} | failure |
| [38241581162](https://github.com/VladChok/maya-toolkit/actions/runs/38241581162) | 8fcb80945453 | 1 | {'PASS': 285, 'SKIP': 32} | {'PASS': 317} | success |

Final reviewed run: **34/34 Native PASS per OS, zero Native SKIP**;
**77/77 Chromium browser tests**, **46/46 P12 JS**, **24/24 HTTP**, fixture gates PASS per OS.
The full suite contains317 tests: Linux285 PASS plus exactly32 existing approved Windows-only SKIP;
Windows317 PASS, zero SKIP. Inventory v2 is unchanged:283 required/present,34 additions.

Every listed run is attempt1 on its own SHA; no rerun was used. This is not a clean first-ever CI history.
First CI Linux failed the new parent-death test because it observed parent stderr EOF instead of child
completion and immediately tested the still-closing listener. The corrected test waits on the exact
child pidfd with the same5 s limit; no sleep or retry was added. Final proof confirms child exit and no listener.
Second CI Native33/33 passed per OS, while unchanged Linux L14 failed:
expected a terminal-catalog announcement, observed 'No additional tools on this page.'
That failure, raw logs and gate record remain visible. No L14, UI or B10 correction was made;
its root cause is not established by this Native task. Final77/77 is sample evidence and does not close historical failures.
The final run follows a no-DNS source change; it is not an isolated browser retry.

[Per-test/matrix evidence](NATIVE-EXP-01-I1-TEST-EVIDENCE.md),
[security evidence](NATIVE-EXP-01-I1-SECURITY-EVIDENCE.md),
[CI audit](ci-audit.json) and [evidence hashes](evidence-manifest.json) give exact references.
All three runs' gate JSON and original decoded job logs are published under evidence/.
Original ZIP bytes/digests are preserved locally and via native Actions artifact references in the audit.
A terminal GitHub transport failure interrupted final result retrieval; GitHub connector confirmed success
and delivered the original ZIPs, whose size/digest/member integrity was independently verified.

## Maya assumptions and G4

No Maya GUI, mayapy or real shelf callback was executed. Python3.11 syntax parsing passed;
it is not mayapy runtime evidence. Maya2026 build/Python, interpreter path/flags, module syntax,
relative paths, shelf discovery, quitApplication/scriptJob lifecycle, external browser from Maya,
abnormal Maya termination and unchanged real user prefs remain **NOT PROVEN**.

G4-RUNBOOK.md and run_isolated_maya.ps1 are prepared in tools/maya_native/.
PowerShell was parsed only, not executed. G4 needs separate Friday authorization and startup-suppression
verification before launching Maya; the script switch does not grant that permission.
The default G4 fixture does not prove hostile-name visual behavior; the runbook requests a reviewed synthetic case.
No merge, activation or G4 execution is performed. **STOP FOR FRIDAY REVIEW.**
