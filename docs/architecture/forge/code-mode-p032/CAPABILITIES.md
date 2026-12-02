# P03.2 — Confirmed and unconfirmed capabilities

| Capability | Evidence status |
|---|---|
| Installed P04 status/inspect/cancel, internal timer source | Confirmed by pinned source; previous isolated P03.1 transport/callback evidence is historical |
| P03.1 finite registry and durable no-replay state machine | Accepted-with-limits prerequisite; 40 offline tests rerun |
| P03.2 hook ordering/disable/error/thread admission guards | Confirmed by 6 new offline tests |
| Exact Maya executable and three Bridge source hashes | Verified for attempted launches; 17 selected installed source pins unchanged |
| Separate child lifecycle / production listener preservation | Observed by parent receipts; working Maya not contacted |
| Fully isolated successful Maya UI profile | NOT_CONFIRMED: exits during licensing before bootstrap/profile attestation |
| Original timer autonomous in ordinary UI idle | NOT_VERIFIED |
| Native UI main-thread queue, cancel/timeout/duplicate behavior | NOT_RUN |
| UI close/restart cleanup semantics | NOT_RUN; early process teardown is not equivalent |
| Animation/reference/plugin preservation in P03.2 | NOT_RUN; fixture/oracle source prepared only |
| Actual native scene edit between requests | NOT_RUN; current planned driver revision marker is insufficient |
| Two separately authenticated RPC clients | NOT_IMPLEMENTED; local principals are not wire authentication |
| Installed current-scene read RPC | UNAVAILABLE / NOT_ADMITTED |
| Proposed minimal read contract | DESIGN_ONLY / DEFAULT_DENY |
| Paid model benchmark / token savings | NOT_RUN / NO_CLAIM |

**Integration stays stopped.** Resolve normal licensing and review a disposable UI rerun before any next stage. No manual fallback, recovery-witness execution interface or production activation is accepted as substitute proof.
