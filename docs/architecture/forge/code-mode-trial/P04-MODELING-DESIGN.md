# P04 modeling capability proposal

Status: design for independent review. No public write route, handler or grant is registered. The read registry continues to reject every proposed write ID. This is the FORGE Code Mode modeling phase; the existing Mesh Scout P04 HTTP service keeps its current purpose.

## Candidate operations

| Proposed capability | Accepted typed input | Preview and verification |
|---|---|---|
| geometry.create_primitive | Box or plane, finite dimensions, bounded segment counts, host-selected target group | Compute expected vertex, face and edge counts, world bounds and a unique owned name. Verify the new node identity and attributes. |
| geometry.move_points | Mesh UUID, instance path, ordered unique vertex IDs, finite object-space displacements | Cap vertices, displacement and bounds. Shared geometry affects every instance, so preview all affected paths. Verify untouched topology, normals policy, and every unchanged vertex. |
| uv.move_coordinates | Existing UV set and unique UV indices plus finite 2-D offsets | Preview affected UVs and face corners, preserve other sets and topology. Report overlap as unchecked until an independently approved overlap oracle exists. |
| material.assign_faces | Mesh/instance ID, bounded face ranges, existing permitted shading-group ID | Preview per-instance changes. Verify affected face assignments and unchanged neighboring faces and instances. No file path, texture import or shader source. |
| scene.validate | Bounded read checks referring to an approved scope | Return findings and explicit partial coverage. Validation never executes a proposed fix. |
| repair.apply_named | One versioned repair ID, precisely matched finding digest and typed target | Each repair has its own allowlist, dry run, preconditions and postconditions. Start with one reviewed repair; unknown IDs and partial prerequisites deny. |

## Consent, execution and undo

1. The operator selects a disposable copy in Maya. Capture its file hash, session, scene epoch, Bridge generation, instance UUIDs and full supported baseline. Read permission alone cannot authorize a proposal or an apply.
2. A local planner validates typed inputs and emits a bounded immutable plan, its SHA, affected objects and expected before/after deltas. The approval UI must show instance fan-out, expected geometry/UV/material changes, undo support and oracle limits. Mark an unsupported or external effect as blocked.
3. An authenticated owner approves that exact plan digest, scope, baseline, expiry and one request ID. The approval is single-use and is claimed durably with the original receipt. A conflicting ID or changed scene rejects admission. Model-generated text cannot satisfy owner approval.
4. On the existing main-thread dispatcher, recheck the baseline, active grant, scene and undo state before dispatch. Keep a verified, operator-owned disposable file checkpoint. Open one named undo chunk and close it in a finally block. Do not interleave another write or allow save/export/reference edits. Only pre-reviewed, undoable Maya operations belong inside the chunk.
5. Compare actual outputs with the preview and with all protected observations. On mismatch, use undo only when the host can still prove it owns the latest chunk. Compare the restored state to the original oracle. If undo is ambiguous, unavailable or incomplete, retain UNKNOWN/HOLD, preserve evidence, and use the known checkpoint in a separate host after explicit owner review. Never silently reload a user's working scene.
6. A broken TCP connection triggers status lookup. Process death after dispatch leaves UNKNOWN, the grant spent and no replay, rollback or reapply by a successor. An owner must inspect the isolated checkpoint and observed state before deciding how to proceed.

Trial requirements: independent proof of undo per approved command, distinguish before/during/after crash windows, negative tests for stale plans and multi-instance changes, exact restoration of supported data, explicit incomplete domains, verified checkpoint custody, and a reviewed rollback rehearsal. Mutating activation requires a separate FRIDAY decision and explicit owner authorization.
