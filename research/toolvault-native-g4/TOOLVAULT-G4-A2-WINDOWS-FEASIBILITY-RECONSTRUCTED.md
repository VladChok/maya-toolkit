# ToolVault Native G4 — Windows Feasibility Research (Reconstruction)

**Status:** RECONSTRUCTED FROM CHAT / RESEARCH ONLY / TAKE=0  
**Date:** 2026-10-13  
**Provenance:** This document is an authored reconstruction of findings and recommendations provided in the FRIDAY conversation, **not** a byte-identical copy of `TOOLVAULT-G4-A2-WINDOWS-FEASIBILITY-RESEARCH.md`. The original report was not available. No runtime tests were performed for this reconstruction.

## 1. Pinned context

- Repository: https://github.com/VladChok/maya-toolkit
- Independent review G4-D1.1-A2: https://github.com/VladChok/maya-toolkit/blob/1cdcc09d21f8d8387c8f3e5717ae65a164e8937c/handoffs/toolvault-native-g4-d1-1-a2/G4-D1.1-A2-INDEPENDENT-REVIEW.md
- Design D1.1: `89a48a5e181286631bb0f7a492bc7922455fa045`
- Findings: **A2-01** (native-pending observation and timing), **A2-02** (real receipt transport authentication).
- Both findings remain **OPEN**. G4-I2 remains **HOLD**.

## 2. Executive conclusion

The two findings are distinct. Windows provides process lifecycle and debugging facilities, but a child-created event or creator-process handle does not establish that the calling thread is currently inside an outstanding `CreateProcessW` invocation. A2-01 needs a reproducible observation contract and a correction to contradictory timing requirements. A2-02 is feasible in principle with authenticated local IPC, but needs a pinned transport, trusted identities, mutual peer validation, replay defenses, and negative tests over the actual transport.

These are feasibility conclusions, **not verified ToolVault implementations**.

## 3. A2-01 — Native-pending observation

| Candidate | What it can establish | What it cannot establish by itself |
|---|---|---|
| Instrumented `CreateProcessW` entry/return | An observed interval between instrumented entry and matching return in a controlled caller | Continuous execution inside the kernel, or a still-pending call after loss of the caller/observer |
| ETW Process_V2 | Process creation/termination events | The caller-side API return boundary |
| `WaitForDebugEvent` | A debug event, including child creation | That the original `CreateProcessW` caller has not returned |
| TraceLogging + `QueryPerformanceCounter` | Correlated application-side timestamps | Events that were never recorded |
| Retained process/thread handles and Job accounting | Object lifetime and termination/containment evidence | Completion of every side effect or the caller's instruction pointer |

**Conservative candidate:** for a *separately approved synthetic experiment*, instrument a controlled caller immediately before entry and immediately after return, correlate call/thread/process identity with an independent observer and lifecycle events, and explicitly track observer health. Missing return evidence after caller death or observer loss is **UNKNOWN**, not positive native-pending proof. A debugger can perturb scheduling and termination; time spent deliberately holding a debug event must not be presented as a natural pending interval.

Production STOP should retain the independently held creator authority, registered attempts, Job accounting, and conservative predicate Q. Creator exit and zero Job count do not alone establish Q. If the outcome is unknown, do not claim CLEAN_EXIT or final AFTER.

### Timing contradiction

- D1.1 test plan caps the entire process case, including termination, at **10 seconds**.
- Security contract uses **STOP+5 / STOP+10 seconds** for escalation and verification.
- Mandatory real-W cases require an unresolved state **past the stop budget**.

A test that observes after the full STOP+10 boundary and still completes setup, observation, and cleanup within a total 10-second case limit is inconsistent.

Proposed amendment: distinguish production STOP bounds, fixture observation bounds, and outer test/cleanup bounds. For a full-envelope case, the outer budget must account for `T_setup,max + 10s + Δ_observation + T_cleanup,max` with `Δ_observation > 0`. Do not invent numeric values without fixture evidence. A shorter test deadline proves only the shortened deadline, not the full production envelope. Define outcomes when legitimate retirement wins and the requested late event never occurs; do not weaken retirement merely to produce evidence.

**Disposition:** A2-01 = PARTIAL FEASIBILITY / CONTRACT AMENDMENT REQUIRED. No mechanism is runtime-verified.

## 4. A2-02 — Receipt authentication

Two candidates for same-host, own-component communication:

**Named Pipes:** explicit restrictive DACL, local-only endpoint, distinct collector/probe tokens, client-token inspection through impersonation, explicit server authentication and session-bound signed messages. Default ACL and a SID/PID supplied inside JSON are not sufficient. Named-pipe permissions require careful review because generic write access may include instance-creation rights.

**Local RPC (`ncalrpc`):** RPC security settings, interface permissions, per-call authorization and verification of expected peer/server identity. Potentially requires a native/MIDL adapter for the Python integration. RPC or a mutual-authentication flag alone must not be assumed to prove the expected server identity without checking actual configuration.

**Transport decision is NOT PINNED.** Named Pipes may be simpler to prototype in Python; local RPC may provide a stronger integrated framework depending on the chosen adapter and authentication package. A design decision and runtime proof are still needed.

### Receipt security properties

- Authenticate the connected collector and the connected receiver/probe against trusted identity pins, not payload claims.
- Maintain role separation and least privilege; do not grant the probe collector-only access.
- Bind receipts to session/epoch/nonce, stage BEFORE/AFTER, host/namespace, root identity, policy/version/source pins and ordered sequence.
- Reject replay within a session, across reconnect/restart, and across sessions.
- Bind AFTER to an accepted BEFORE and Q evidence. An invalid AFTER must not yield CLEAN_EXIT.
- Distinguish live channel authentication from durable receipt provenance after channel closure; the latter may require collector-only signatures and key lifecycle rules.
- Consider relay of a valid challenge as a separate negative case. Proving key possession is not necessarily proving the connected peer's expected identity.
- Cross-host/VM transport requires a separate authentication model; local SID assumptions do not automatically transfer.

### Mandatory real-transport negative tests

Unapproved collector token/endpoint; impersonated or substitute server; probe-generated receipt; modified receipt with recomputed SHA-256; replay in the same and another session and after restart; wrong nonce/host/root/policy/stage; stale or reordered receipt; invalid BEFORE and AFTER; challenge relay. Verify rejection **before** permitted session writes or payload creation, while the legitimate distinct-token exchange still succeeds.

**Disposition:** A2-02 = FEASIBLE IN PRINCIPLE / CONTRACT AND REAL NEGATIVE TESTS REQUIRED.

## 5. Evidence and implementation boundaries

- **DOCUMENTED / SOURCE-BASED:** semantics and limitations of the Windows APIs in the linked Microsoft documentation.
- **PROPOSED:** instrumented synthetic caller/observer; named-pipe or local-RPC receipt design.
- **NOT RUN:** process instrumentation, token impersonation, authenticated transport, Windows acceptance campaign, Maya/mayapy.
- **BLOCKED:** G4-I2 pending amended contract and independent review.

Next: supply this reconstruction alongside the original five-file R1-TOOLVAULT-NATIVE research, explicitly mark the original second research report as unavailable, and ask Windows Architect to resolve observer feasibility/timing and transport selection. Do not mark A2-01 or A2-02 CLOSED based on this text.

## 6. Source references

- [CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw)
- [ETW Process_V2](https://learn.microsoft.com/en-us/windows/win32/desktop/ETW/process-v2)
- [Debugging Events](https://learn.microsoft.com/en-us/windows/win32/debug/debugging-events)
- [WaitForDebugEvent](https://learn.microsoft.com/en-us/windows/win32/api/debugapi/nf-debugapi-waitfordebugevent)
- [TraceLogging](https://learn.microsoft.com/en-us/windows/win32/tracelogging/trace-logging-about)
- [QueryPerformanceCounter](https://learn.microsoft.com/en-us/windows/win32/api/profileapi/nf-profileapi-queryperformancecounter)
- [TerminateProcess](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-terminateprocess)
- [Named Pipe Security and Access Rights](https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipe-security-and-access-rights)
- [ImpersonateNamedPipeClient](https://learn.microsoft.com/en-us/windows/win32/api/namedpipeapi/nf-namedpipeapi-impersonatenamedpipeclient)
- [GetNamedPipeClientProcessId](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-getnamedpipeclientprocessid)
- [RPC Security QOS](https://learn.microsoft.com/en-us/windows/win32/api/rpcdce/ns-rpcdce-rpc_security_qos_v3_a)
- [RpcServerRegisterIf3](https://learn.microsoft.com/en-us/windows/win32/api/rpcdce/nf-rpcdce-rpcserverregisterif3)
- [Microsoft krabsetw](https://github.com/microsoft/krabsetw)
- [Microsoft TraceLogging](https://github.com/microsoft/tracelogging)
- [Windows Classic Samples](https://github.com/microsoft/Windows-classic-samples)

---
**RECONSTRUCTED FROM CHAT — NOT ORIGINAL RESEARCH FILE. STOP FOR FRIDAY REVIEW.**
