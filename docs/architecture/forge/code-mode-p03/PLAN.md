# P03 plan — reconcile native jobs and reduce context over the existing Bridge

2026-11-13 · PLAN ONLY / NOT IMPLEMENTED / PRODUCTION HOLD. P02 integration approval does not authorize installing a new Bridge, changing the working scene, executing arbitrary source or starting paid model runs.

## Reference and license boundary

The Revit Bridge referred to in the owner's related chat is [nikolaikrasilnikov/Revit-Bridge](https://github.com/nikolaikrasilnikov/Revit-Bridge), reviewed at commit `cdfc25ec4f5f7e6cb03967b3b7cfd433e67d7248`. This is a different project from other similarly named Revit MCP servers.

Its [README](https://github.com/nikolaikrasilnikov/Revit-Bridge/blob/cdfc25ec4f5f7e6cb03967b3b7cfd433e67d7248/README.md) and [THIRD_PARTY.md](https://github.com/nikolaikrasilnikov/Revit-Bridge/blob/cdfc25ec4f5f7e6cb03967b3b7cfd433e67d7248/THIRD_PARTY.md) say the owner's original code has no selected license. GitHub reports no recognized repository license, and the inspected tree contains no owner LICENSE. Third-party licenses do not grant reuse of the owner's code. **No Revit source, translated implementation, binary, installer or dependency is copied into this PR.** This plan uses architectural observations and independent FORGE design. Any later code reuse needs an explicit grant/license check first.

## Architectural observations and FORGE proposals

| Observed reference design | Proposed FORGE P03 treatment |
|---|---|
| [Code Mode](https://github.com/nikolaikrasilnikov/Revit-Bridge/blob/cdfc25ec4f5f7e6cb03967b3b7cfd433e67d7248/docs/CODE_MODE.md) discovers schemas separately, calls original validated handlers and serializes native dispatch | Preserve P02's finite DSL and existing FORGE transport. Add a versioned read-capability registry only after its native admission contract is reviewed; never route around original authentication/queue. |
| [Dispatcher](https://github.com/nikolaikrasilnikov/Revit-Bridge/blob/cdfc25ec4f5f7e6cb03967b3b7cfd433e67d7248/server/code-mode.mjs) keeps request/job IDs when a script times out; native completion is separate | Give every run and native request stable IDs. Separate executor outcome, native job state and check completeness. A timeout can mean UNKNOWN, not cancelled, and never authorizes automatic replay. |
| [Main-thread bridge](https://github.com/nikolaikrasilnikov/Revit-Bridge/blob/cdfc25ec4f5f7e6cb03967b3b7cfd433e67d7248/bridge/RevitWorkspaceBridge.cs) marshals API work through Revit's host dispatcher | Use Maya's existing owned dispatcher/timer. Do not copy Revit ExternalEvent code, create another commandPort or run Maya APIs on HTTP threads. |
| [Workflow lease](https://github.com/nikolaikrasilnikov/Revit-Bridge/blob/cdfc25ec4f5f7e6cb03967b3b7cfd433e67d7248/bridge/WorkflowLease.cs) has ownership/expiry and explicitly does not cover manual model edits | Evaluate a host-owned read workflow lease tied to session, scene identity, receiver generation and queue ownership. A lease is neither authentication nor a scene lock; manual edits must invalidate the baseline independently. |
| [Execution guard](https://github.com/nikolaikrasilnikov/Revit-Bridge/blob/cdfc25ec4f5f7e6cb03967b3b7cfd433e67d7248/bridge/ExecutionGuard.cs) records preservation and cleanup outcomes | Keep P03 read-only. Collect independent before/after scene invariants; expose failed/incomplete preservation as failure. Do not introduce write transactions or treat Maya undo as a security boundary. |
| [Worker boundary](https://github.com/nikolaikrasilnikov/Revit-Bridge/blob/cdfc25ec4f5f7e6cb03967b3b7cfd433e67d7248/server/code-mode-worker.mjs) uses serialized JSON and acknowledges VM limits | Retain P02's constrained language. Apply request/intermediate/final/detail limits independently and preserve the existing Windows process containment for disposable QA. Do not replace it with arbitrary JS/C# execution or claim a VM is an adversarial sandbox. |

These are proposed adaptations, not claims of proven Maya integration or Revit runtime performance. The reference README itself distinguishes packaging/build evidence from loading into a live Revit session.

## Work packages and gates

1. **Contract inventory and admission.** Confirm the exact installed P04 version and ownership rules. Specify a read-only capability envelope with protocol version, session/scene/generation, request ID, deadline, result schema and declared limits. Decide whether bounded diagnostic artifacts already satisfy each query before adding any native read. Registry entries remain denied unless explicitly admitted by the existing host. Deliver a contract/negative-test review; no installed changes.
2. **Reconciliation protocol.** Design durable receipts for accepted, queued, running, completed, cancelled and unknown requests. Bind duplicate request IDs to one immutable payload/scene baseline; reject a different payload. On lost ACK, query/reconcile the same request instead of submitting again. Distinguish cancellation requested from terminal cancellation and retain evidence if cleanup cannot be confirmed.
3. **Isolated prototype.** Implement only in a disposable host after FRIDAY accepts the contract. Reuse current main-thread dispatch and owned queue. Test generation changes, stale receipts, scene edits, multiple clients, lease conflicts/expiry and queued cancellation. Reject unsupported or mutating capabilities. A native timeout must not terminate working Maya.
4. **Native preservation and recovery.** Run only on copied scenes or newly created fixtures. Compare geometry/connectivity/normals/UV/material/texture dependencies, transforms, identities, time/selection/modified state. Inject slow readers, missing ACK, interrupted result publication and failed audit writes. An unknown native outcome must leave the job held until reconciled. Original file hashes and rollback receipts remain external evidence.
5. **Fair A/B/C benchmark.** A must be the admitted existing Bridge RPC, not a new callable or simulator. B and C must read the same data through that transport. Include20–50 genuine dependent native operations as well as local reducers; explicitly count each separately. Retain the strong single-read/client-reducer baseline. Measure raw tool-output text, client truncation, full actual model input/usage where available, cumulative context replay, latency, accuracy and recovery. Offline BPE counts stay a separate metric. Select the model/harness and approve any additional cost before model runs.
6. **Review handoff.** Freeze SHA, source/runtime pins, full logs, independent oracle results, scene receipts and rollback. FRIDAY decides whether a scoped installation trial may be proposed. P03 tests or this plan do not grant production integration or merge.

## Acceptance matrix

| Area | Required proof |
|---|---|
| Auth/identity | Existing bearer/Origin/Host plus bound scene/session/generation; no model-controlled endpoint or auth override |
| Queue/lease | Two clients cannot claim one owned request; expiry/restart/manual edit invalidates stale reads; no late post-cancel dispatch |
| Timeout | Executor timeout stops future submissions; native running state reconciles by stable ID; hard stop limited to owned disposable process |
| Read-only | Only admitted readers, no arbitrary source/filesystem/commandPort; before/after proof and explicit unsupported checks |
| Results | Significant errors survive all reducers; exact values remain selectively accessible; page/TTL/response-budget boundaries are tested |
| Context | Same-result comparison with real client/model accounting and documented truncation; fewer calls alone is never a token claim |
| Rollback | Closing owned resources restores no production state because none was changed; any later install has its own exact owner-approved rollback |

Unresolved owner decisions: granular RPC contract, real host epoch source, durable receipt location/retention, lease semantics, approved model accounting path and any future source license grant. Until those gates are accepted, keep P02's prepared adapter and mock/recorded gateway under PRODUCTION HOLD.
