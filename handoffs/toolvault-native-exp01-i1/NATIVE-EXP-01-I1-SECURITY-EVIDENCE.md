# Native EXP-01 / I-1 — security and cleanup

Source **8fcb80945453fe2e538dd86824454bd497d626ef**, final Windows job114785230134, attempt1.
Assertions are corroborated by original logs, gate JSON, exact patch and SHA-256 evidence manifest.

## Process proof

Private non-inheritable KILL_ON_JOB_CLOSE Job exists before CreateProcessW.
STARTUPINFOEX carries JOB_LIST and exactly three pipe handles; CREATE_SUSPENDED holds the primary thread.
Job assignment occurs within OS creation, without a separate spawn-to-assignment window.
Before ResumeThread, tests check Job membership, suspended state, a live owned handle and zero READY bytes.
Killing the parent before resume terminates that exact child within5 s.
Serving-parent termination and Job close with stdin still open also terminate the child.
Close/error/timeout checks assert process exit, closed pipes/handle, no reader threads and absent listener.
Linux waits on a pidfd opened before parent death, then verifies the listener is absent.

Microsoft documents [Job assignment before execution](https://devblogs.microsoft.com/oldnewthing/20230209-00/?p=107812/)
and [JOB_LIST/HANDLE_LIST](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute).
No fallback assignment window is claimed.

## Effective socket endpoint

Child binds127.0.0.1, port0, reuse disabled; Windows SO_EXCLUSIVEADDRUSE is set before bind.
Another process cannot bind/listen on that exact endpoint with or without SO_REUSEADDR.
Windows permits wildcard binding while excluding the occupied specific address.
The first local assertion incorrectly demanded whole-port exclusion and failed; its unchanged log is preserved.
Corrected proof requires exact-endpoint denial, actual owned health/Registry bytes with a competing wildcard/dual-stack
listener alive, and FOREIGN_LISTENER from the OS detector. Both wildcard variants meet those checks.
Linux blocks all six overlapping attempts in this environment.
Whole-port reservation across all interfaces is not claimed; no LAN listener or threshold relaxation was introduced.

[Microsoft documents the specific-address/wildcard distinction](https://learn.microsoft.com/en-us/windows/win32/winsock/using-so-reuseaddr-and-so-exclusiveaddruse).
The temporary STOP interpretation was resolved by direct endpoint proof. No exclusive-effective-endpoint failure was observed;
a security design exception was not needed.

## Identity and read-only boundaries

READY: exact fields, at most512 bytes/10 s, matching private nonce/PID, strict integer port/API, no duplicate keys.
OS owner snapshots cover IPv4/IPv6, wildcard/mapped conflicts and exactly one owned loopback listener.
Only then direct proxy-free health/CSP/security-header/static-fingerprint verification occurs.
Genuine matching foreign health/static plus forged READY is rejected; health alone never proves identity.
Failures prevent browser opening; BROWSER_FAILED is explicit after successful verification.

Launcher is stdlib, without backend/core/Maya/Qt imports; only the shelf module imports Maya and was tested with fakes.
Child executes fixed reviewed code under isolated flags/minimal env, no catalog script or new endpoint.
Read-only mutation guards remain intact. Child bind avoids getfqdn/gethostbyaddr; request threads are limited to16.
Stderr retention is65536 bytes with no UI disclosure. No arbitrary retry/sleep or acceptance/CI suppression is used.
Same-account file replacement is outside the approved threat model; identity is a snapshot while the owned child holds its socket.
Actual Maya lifecycle compatibility is NOT PROVEN until G4.

## Final Windows OS facts

    {"health": 200, "job": ["job-member-and-suspended-before-resume"], "listener": "127.0.0.1", "os": "win32", "pid": 2020, "port": 60839, "proof": "N-1", "static": "exact-bytes"}
    {"bind_attempts": [{"address": "127.0.0.1", "blocked": true, "errno": 10048, "reuse": false}, {"address": "127.0.0.1", "blocked": true, "errno": 13, "reuse": true}, {"address": "0.0.0.0", "blocked": false, "reuse": false}, {"address": "0.0.0.0", "blocked": false, "reuse": true}, {"address": "::", "blocked": false, "reuse": false}, {"address": "::", "blocked": false, "reuse": true}], "os": "win32", "proof": "N-3-exclusive-effective-endpoint", "routing": [{"address": "0.0.0.0", "detector": "foreign_listener", "loopback_served_by_owned_child": true, "wildcard_bound": true}, {"address": "::", "detector": "foreign_listener", "loopback_served_by_owned_child": true, "wildcard_bound": true}]}
    {"listener_absent": true, "mechanism": "KILL_ON_JOB_CLOSE", "os": "win32", "proof": "N-6-close", "terminated": true}
    {"in_job_before_execution": true, "os": "win32", "proof": "N-6-parent-killed-before-resume", "terminated": true}
    {"listener_absent": true, "os": "win32", "proof": "N-6-parent-killed", "terminated": true}

These are actual assertions/facts, not inferred health labels. T3 shelf screenshots/video and real user manifests are NOT RUN.
**STOP FOR FRIDAY REVIEW.**
