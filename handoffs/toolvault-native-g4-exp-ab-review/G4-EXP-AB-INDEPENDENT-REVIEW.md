# TOOLVAULT NATIVE — EXP-A/B INDEPENDENT FEASIBILITY REVIEW

**Verdict: PASS WITH CONDITIONS — isolated feasibility experiment only.** Unconditional execution authorization is **not** recommended until R1 restart-replay coverage and pinned prerequisites are resolved. G4-I2 remains HOLD.

**Provenance:** Transcription of the complete reviewer report supplied to FRIDAY in conversation. This is not a separately authenticated original file or independently rerun review. No runtime experiments were executed.

## 1. Sources and scope

- [Feasibility specification @ e5931f7](https://github.com/VladChok/maya-toolkit/blob/e5931f7dc979d8cebb93bb1e24cb839c5f6b6b9a/handoffs/toolvault-native-g4-exp-ab/G4-EXP-AB-FEASIBILITY-SPEC.md)
- G4-D1.2 design @ `a2dd10c2ec631950e213e8f42476abd62f12bf7b`
- Independent A3 @ `847676b5b06dd180205bf8ee99cb0d17c66aa7f1`

The reviewer reports **44 unique IDs: 9 observer, 3 transport positive, 16 BEFORE negative, 16 AFTER negative**. No P0/P1 identified. Two P2: R1 affects isolated feasibility; R2 affects the future full suite. All runtime checks: **NOT RUN**.

## 2. EXP-A — PASS WITH CONDITIONS / native-pending NOT PROVEN

The witness is sufficient only if the entire chain is established: registered attempt → exact process lifetime/TID → opening the pinned target file → matching IRP → `ACK_REQUIRED` → held interval → release and operation completion.

`FileIo_Create` exposes TTID, IRP, FileObject and path but does not independently prove stable volume/file identity or that the call is inside `CreateProcessW`. Attribution remains a causal inference based on an audited caller and correlation; reused IRP/TID values must be distinguished by lifetime. [Microsoft FileIo_Create](https://learn.microsoft.com/en-us/windows/win32/etw/fileio-create), [FileIo_OpEnd](https://learn.microsoft.com/en-us/windows/win32/etw/fileio-opend).

The specification correctly rejects pre-entry pause, delayed result delivery and a late `OpEnd` showing completion before STOP. Zero loss counters and absence of delivered `OpEnd` do not independently prove pending; require complete drainage and temporal consistency. `ProcessTrace` may delay or reorder delivery. [Spec lines 23–29](https://github.com/VladChok/maya-toolkit/blob/e5931f7dc979d8cebb93bb1e24cb839c5f6b6b9a/handoffs/toolvault-native-g4-exp-ab/G4-EXP-AB-FEASIBILITY-SPEC.md#L23-L29), [ProcessTrace](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-processtrace).

Calibration must retain D1.2's stricter requirement: release → matching `OpEnd` → observed native return and target accounting. Retirement is an allowed fault-case outcome, not a substitute for successful calibration. Creator exit alone does not prove Q. [D1.2 lines 197–206](https://github.com/VladChok/maya-toolkit/blob/a2dd10c2ec631950e213e8f42476abd62f12bf7b/handoffs/toolvault-native-g4-d1/G4-D1-SECURITY-CONTRACT.md#L197-L206).

Oplock documentation does not guarantee that image-open on the selected Windows build will wait on this particular oplock. `ERROR_IO_PENDING` when requesting an oplock means the oplock was obtained, **not** that `CreateProcessW` is pending. If the interaction or actual ETW loss cannot be induced within approved limits, mark the case BLOCKED/INCOMPLETE without retries or substituted evidence. [FSCTL_REQUEST_OPLOCK](https://learn.microsoft.com/en-us/windows/win32/api/winioctl/ni-winioctl-fsctl_request_oplock).

## 3. EXP-B — PASS WITH CONDITIONS / real transport NOT RUN

Reverse topology: restricted probe P is server, trusted collector C is client with `SecurityIdentification`. Masks:

| Party | Mask | Important property |
|---|---|---|
| P | `0x0012019f` | Includes `FILE_CREATE_PIPE_INSTANCE` |
| C | `0x00120083` | Data read/write, read attributes, READ_CONTROL, SYNCHRONIZE; no instance creation |

Avoid `GENERIC_WRITE` for C because it can include instance-creation rights. Verify actual owner/DACL and rights of opened connection. [Named Pipe Security](https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipe-security-and-access-rights).

Serialize full message read → identity check → impersonation → token query → checked reversion. The impersonation context corresponds to the last message read. `OpenAsSelf=TRUE` does not bypass token DACL. [ImpersonateNamedPipeClient](https://learn.microsoft.com/en-us/windows/win32/api/namedpipeapi/nf-namedpipeapi-impersonatenamedpipeclient), [OpenThreadToken](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-openthreadtoken).

Reciprocal instance checks, separate AFTER authentication, nonce/epoch/sequence and BEFORE→Q→AFTER binding are appropriate. Client-side `GetNamedPipeServerProcessId` and metadata-query availability remain capability probes, not proven.

If `RevertToSelf` fails, the future candidate must terminate authentication processing, never return that worker to the service loop or perform cleanup under uncertain identity; an external actor verifies shutdown. [RevertToSelf](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-reverttoself).

Archived JSON/digest alone cannot preserve OS channel authentication after disconnect; importing it does not restore authority. Host↔VM delivery is not accepted by this local experiment.

## 4. R1 / P2 — Restart replay oracle insufficient (OPEN)

[Spec lines 54–62](https://github.com/VladChok/maya-toolkit/blob/e5931f7dc979d8cebb93bb1e24cb839c5f6b6b9a/handoffs/toolvault-native-g4-exp-ab/G4-EXP-AB-FEASIBILITY-SPEC.md#L54-L62) requires replay rejection, but [inherited replay oracle](https://github.com/VladChok/maya-toolkit/blob/a2dd10c2ec631950e213e8f42476abd62f12bf7b/handoffs/toolvault-native-g4-d1/G4-D1-TEST-AND-REVIEW-PLAN.md#L772) only repeats a consumed frame, without a required receiver restart.

Counterexample: receiver rejects duplicates using memory, but loses consumed-state after restart. Existing replay cases can pass while this defect persists.

**Required fix:** pin a restart policy, such as unconditional invalidation of old authority with fresh nonce/epoch, or separately verified protected consumed-state recovery. Both `before_replay` and `after_replay` must perform a real receiver restart and resend a **still-fresh** previously accepted frame through authenticated transport. Failure due only to freshness expiration does not prove restart replay protection. If this modifies existing IDs, version their oracles and timing; retaining the number 44 does not preserve semantics automatically.

## 5. R2 / P2 — Full-suite preparer deadline conflict (OPEN, future full suite)

The full suite retains real `preparer_generation_hang` and `preparer_exit_wait_hang`, a 20-second W-case cap, and a separate 30-second preparation + 10-second STOP envelope. No shortened offline deadline is defined. [Cases](https://github.com/VladChok/maya-toolkit/blob/a2dd10c2ec631950e213e8f42476abd62f12bf7b/handoffs/toolvault-native-g4-d1/G4-D1-TEST-AND-REVIEW-PLAN.md#L375-L376), [Budgets](https://github.com/VladChok/maya-toolkit/blob/a2dd10c2ec631950e213e8f42476abd62f12bf7b/handoffs/toolvault-native-g4-d1/G4-D1-TEST-AND-REVIEW-PLAN.md#L790-L798).

Counterexample: healthy-owner generation hang waits 30 seconds before STOP, exceeding the whole 20-second case budget.

**Required fix:** specify separate budgets or an explicitly shortened test deadline with its limited evidentiary meaning; then recalculate the full-suite ledger. R2 does not block the arithmetic of the separate EXP-A/B campaign, which does not include those O-21 cases.

## 6. Timing assessment

| Budget | Independent assessment |
|---|---|
| Shared setup ≤120s | Acceptable as a cap; performance NOT PROVEN. Includes staging, capability probes and aging stale specimens |
| Per case ≤20s | STOP by t0+4, Q/INCOMPLETE by t0+14, leaving at most 6s for diagnostics/evidence |
| STOP+5 / STOP+10 | Preserved as request/decision deadlines, not guaranteed Windows exit |
| 44-case campaign | `120 + 44×20 = 1000s`, with no time outside this cap |
| Future full suite | `225×20 + 300 + 120 = 4920s = 82min`; 180s margin to 85min, contingent on R2 correction |

Calibration counts as one of the nine EXP-A cases. Case transitions, final drainage and evidence generation cannot escape the cap. Stale AFTER must be prepared only after valid BEFORE and Q. Exceeding deadlines does not permit truncated traces or counting late exit as timely Q.

## 7. Recommendation / authorization boundary

**PASS WITH CONDITIONS** for preparing an isolated feasibility experiment, **not** an unconditional execution grant.

Before any execution grant, close R1 and pin:
- fixture hashes, source/ABI review;
- exact Windows/CPython tuple;
- disposable VM, approved identities, minimal handle/token rights;
- ETW schema/flags/QPC/buffers and oplock parameters;
- ordered 44-case schedule and independent cleanup path;
- inherited 25 MiB log / 250 MiB evidence limits and actor cap.

Unknown release/exit, unexpected observer/guardian failure or cap breach stops the campaign. An expected negative PASS requires correct rejection **and** independently completed fixture cleanup; unresolved authority prohibits the next case.

Feasibility evidence would not itself accept the 24 WIN-KERNEL-PENDING fault cases, full suite, G4-I2, Maya or production Native readiness. Keep the 85-minute full suite HOLD until R2.

**NOT RUN:** implementation, Windows experiments, Maya, dependencies. No repository modifications by the original reviewer.

**STOP FOR FRIDAY REVIEW.**
