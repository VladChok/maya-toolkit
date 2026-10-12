# G4 risk and STOP matrix

**BLOCKED: do not execute the pinned runner.**
Implementation 8fcb80945453fe2e538dd86824454bd497d626ef; evidence E-01…E-08 in G4-PREFLIGHT-REPORT.md. This report proposes review actions; it implements no product, module, runner, account, ACL or runtime change.

## Runner review

| ID | Direct evidence in tools/maya_native/run_isolated_maya.ps1 | Result / risk | Required action before authorization |
|---|---|---|---|
| R-01 | Line 11 checks FridayAuthorizedG4 before side effects | PASS: scope guard exists; flag is not proof of human authorization | Retain explicit contract and reviewed SHA; never use switch to expand scope |
| R-02 | Lines 12–16 resolve paths but validate executable basenames only | FAIL: no trusted build/hash pin, system-Python authenticity or reviewed checkout identity enforced | Verify canonical files, PE/hash and pinned repo, prevent renamed/unreviewed executable use |
| R-03 | Lines 17–22 accept a new GetFullPath result, create dirs before manifest | FAIL: no permitted-root containment or production-root exclusion; new child under real profile would satisfy existence check | Canonical owned parent/root guard, reject production/installation paths and ancestor reparse points before any write |
| R-04 | Lines 24–33 examine recursive files and file reparse attributes | FAIL: no directory/ancestor reparse refusal, directory state, size/time bounds or stable-read validation; missing root becomes empty list | Bounded fail-closed files/directories/root inventory, stable identity/mtime before and after hashes, explicit incomplete/error states |
| R-05 | Lines 36–58 override nine env keys only | FAIL: GUI inherits other env and cwd; MAYA_ENV_DIR, SCRIPT/PLUGIN/PACKAGE paths and Python hooks could redirect behavior | Explicit reviewed GUI environment, safe fixed cwd, controlled logs/project/temp; inspect remaining installation defaults |
| R-06 | Lines 40–51 use ordinary Python with -I -B and synthetic_batch | PASS: synthetic intent and isolated interpreter flags; exit/JSON validation not universally enforced across older hosts | Require tested PS host or explicit native exitcode/structured store identity check, owned store containment |
| R-07 | Lines 60–61 start GUI, then WaitForExit without timeout | FAIL: no GUI Job, watchdog, bounded exit or guaranteed cleanup after controller failure | Owned GUI containment and independent watchdog, explicit deadlines/exit status, closure tested before G4 |
| R-08 | Lines 62–67 restore env and write after manifest in finally | PARTIAL: restoration intent exists; FAIL for guaranteed process teardown and evidence completeness | Cleanup owner handles before snapshot; preserve original and cleanup errors, terminate deadline failures, record incomplete evidence |
| R-09 | GUI stdout/stderr, crash/hang, return code and invocation not captured | FAIL: launch/exit evidence insufficient; raw dumps could expose user data | Allowlisted invocation/build/path/process provenance, bounded logs and write trace, private raw evidence and redacted public summary |
| R-10 | Native launcher owns server child; runner owns no GUI Job | FAIL: server-child protection cannot contain surviving Maya or startup writes | Separate tested GUI supervisor ownership; retain accepted child ownership/security contract |
| R-11 | No shell min-version requirement; native error preference is host-dependent | NOT PROVEN on other PS versions; this host parses with zero errors on 7.6.5 | Pin supported host and test nonzero synthetic preparation failure without launching Maya |
| R-12 | Default-profile hash comparison only after process exit | NOT PROVEN: equal profile cannot prove no reads/execution or writes elsewhere | OS boundary/write monitoring plus new before/after profile manifests; separate containment from detection |

The current installation and evidence ancestors have no observed reparse points and current inherited Maya/Python variables are absent. These observations are favorable, but the runner does not enforce them. Same-user adversarial replacement is outside the approved threat model; ordinary mistaken paths, junctions and supervisor failure still require handling.

## Risk and STOP triggers

| Trigger | Severity | Required immediate handling / evidence |
|---|---|---|
| Any startup suppression, module token or containment prerequisite unresolved | Launch blocker | STOP before Maya start; mark NOT PROVEN/FAIL; request review of bounded probe or correction |
| Owner profile or unrelated installation touched, or unreviewed startup path executes | Critical | STOP further input; close only owned session; preserve before/after delta and write trace; no automatic restoration |
| Reparse point, alias, changed executable/hash, wrong pinned revision or unsafe root | Critical | Refuse launch/writes; retain path-resolution evidence |
| Probe deadline, hang or supervisor loss | Critical | Independent owned-process watchdog closes containment; record INCOMPLETE, first failure and exact process exit evidence |
| Missing GUI or child ownership, unknown process identity or unclear kill target | Critical | Do not broad-kill; use previously verified containment handle; if unavailable escalate to Friday/owner and label cleanup NOT PROVEN |
| Child remains after normal Quit/owned forced termination, or old listener survives | High | Preserve PID + creation time + executable, Job and endpoint evidence; prevent restart; runtime row FAIL |
| Foreign8765 process changed, effective endpoint co-binding or wildcard conflict | High | STOP; preserve foreign listener identity and binding evidence; never terminate foreign listener |
| Store missing/unpublished/invalid; any live library needed | High | No browser or catalog execution; collect explicit error/no-orphan evidence, STOP if scope would expand |
| Imports outside approved scope, additional quit hook, repeated child on clicks | High | Stop clicks; record sys.path/module provenance, child and scriptJob counts; do not patch during G4 |
| Evidence cap, hash-read instability, incomplete snapshot or lost logs | High | Mark INCOMPLETE; do not infer PASS; retain partial evidence and cap/error reason |
| Unexpected network activity or proposed physical adapter disconnect | High | STOP observation stage; no adapter change without separate authorization |
| Screenshot/log contains tokens, library names or production script bodies | Evidence risk | Keep original private, redact public copy with mapping; do not publish secrets or third-party sources |

## Emergency STOP procedure (prepared, not executed)

1. Record a session ledger before launch: reviewed executable SHA/path, controller/GUI/child PID plus creation time, retained process handles, GUI containment Job, native child Job, endpoint, owned evidence/profile/temp/store roots. Refuse a session without trustworthy containment. A PID alone is insufficient.
2. On a trigger, stop shelf input and new launches. Preserve the first event, latest bounded logs and process/listener snapshot if this does not delay termination. The independent watchdog must act even if the controlling PowerShell dies.
3. If the owned GUI responds, invoke only the reviewed close/quit path. Allow at most five seconds of graceful stop. Then close/terminate the verified owned GUI containment handle. Test forced termination only in its separately authorized N-6 stage.
4. Verify actual GUI and owned server process exit using retained identity/handles and verify the owned listener is gone. A closed window, missing health label or STOP request is not proof of exit. Do not kill by broad maya/python name or listener port alone.
5. Capture bounded post-stop manifests/write evidence and disposition. A failed or incomplete comparison prevents PASS. Retain crash/hang records within reviewed privacy/resource limits.
6. Leave the user's browser, unrelated Maya sessions, foreign listeners and other Python processes intact. Browser ownership remains the user's under Native EXP-01.

The existing runner does not implement this enforcement. The procedure is PASS as a preparation deliverable; executable STOP behavior is FAIL/NOT PROVEN until separately implemented and tested.

## Rollback and preservation

Rollback is limited to owned experimental state. Restore controller process environment in guaranteed cleanup; do not change persistent user/machine env. Retain isolated profiles, synthetic stores and first-failure evidence for Friday. After review, removal may target only independently revalidated canonical owned paths with no reparse ancestors, no surviving process and no production-path overlap.

Never copy a stale snapshot onto production preferences, delete/rename production userSetup or shelves, remove third-party modules, reset autoload settings, or uninstall packages. The collected manifests are verification evidence, not a contents backup. If owner data differs, preserve the delta and stop for owner/Friday review; automatic "repair" could destroy concurrent owner changes.

Disposable-account/VM creation, ACL/licensing changes, source corrections and Maya execution are separate authorization matters. Proposed containment must leave the owner's profile inaccessible to the probe without modifying that production profile. No such preparation was performed here.

**STOP FOR FRIDAY REVIEW.**
