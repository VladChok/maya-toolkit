# P03.2 — Minimal Native Read Contract Proposal

**DESIGN ONLY / NOT INSTALLED / ALL PROPOSED CAPABILITIES DENIED.** Current installed P04 still supports only source-bound status/inspect/cancel. The paths and fields below are proposals, not discovered methods. No new listener, second commandPort, arbitrary Python/JavaScript, filesystem path or recovery witness command is introduced.

## Admission on the existing owned host

After separate review, extend the existing P04 host/router on its existing loopback listener with closed versioned read submit/status/cancel schemas. Preserve exact Host/Origin/Bearer checks, duplicate-header/key rejection, original ownership, bounded request handling and pinned handler registration. Authentication must mint distinct client credentials/principals; a caller-supplied UUID and today's shared bearer do not prove separate ownership. Until an authenticated per-client admission source is reviewed, every read is denied. No fallback to commandPort, eval, imports or user-selected callable.

Proposed envelope version: `forge-native-read/0.1`. Closed fields: request_id, registry_version, session_id, authenticated client identity from trusted context, host_epoch, receiver_generation, scene_id, scene_revision, baseline_fingerprint, operation, bounded empty arguments, deadline_ms. Host mints scene UUID on new/open and tracks revision on edits; save-as, reference reload/import, animation/evaluation and undo/redo semantics need native tests. Host epoch is fresh per process; receiver generation derives from owned receiver lifecycle plus host epoch, never a client value. Existing internal `_STATE.generation` alone is not a persistent wire identity.

Request ID + exact canonical envelope SHA is immutable and retained with its owning principal. Same ID/same bytes returns original receipt; changed bytes or owner is denied. Missing status or restart cannot authorize replay. Bounded status lookup is read-only and uses existing transport; no native call is repeated to reconstruct a result. Record ACCEPTED/QUEUED/RUNNING before native dispatch; emit COMPLETED only with a validated result and preservation proof, otherwise FAILED/CANCELLED/UNKNOWN. A timed-out running operation stays UNKNOWN until its original native receipt is reconciled; cancellation ACK means intent, not successful interruption. No attempt to kill a working Maya on timeout.

## Minimal readers and budgets

| Proposed operation | Result | Initial native admission |
|---|---|---|
| scene.summary | bounded object identities/types/counts | DENIED |
| geometry.counts | per-mesh exact vertex/edge/face counts | DENIED |
| uv.summary | UV set names and bounded shell/error counts | DENIED |
| material.summary | bounded assignments + constrained texture dependency status | DENIED |
| diagnostics.status | explicit capability/completeness/receipt status | DENIED; not an alias granting existing inspect |

Start with no arguments; future object selectors must be opaque host-owned handles bound to scene/epoch, never Python/DAG expressions or file paths. Mesh limits must be checked from cheap counts before any bulk allocation. Texture existence checks must be restricted to already admitted dependency roots; no arbitrary filesystem oracle. Do not expose raw geometry in the first contract.

Proposed limits: 8 KiB request, 128 KiB result, 256 KiB audit record, max 16 queued tasks/256 retained IDs, 100–3000 ms admission deadline and bounded per-tick work. These are initial design bounds, not native timing guarantees. An uninterruptible API may exceed deadline; report UNKNOWN and stop future submissions until reconciliation instead of claiming cancellation. Keep significant errors outside truncatable rows; return exact totals, explicit complete/partial/not-run states, truncation reasons and bounded detail handles with retention/ownership. Result size failure must not be converted into an empty successful summary.

Every response echoes request_id, payload SHA, principal/session/scene/epoch/generation/revision and schema version. Reject a receipt from another baseline even if its counts look plausible. Include before/after fingerprints, check coverage, warnings/errors, native outcome separate from executor timeout, and audit reference. Before/after equality covers only the declared oracle; it does not prove no transient mutation or all plugin data preservation. Incomplete oracle coverage remains explicit.

## Required future evidence

Licensed isolated UI idle timer, main-thread-only readers, genuine between-request scene edits, epoch restart, two independently authenticated clients, lost ACK/native receipt, crash-consistent no-replay lookup, queue cancellation races, native limits/oversized errors and broader animated/reference/plugin fixtures. Implement only after FRIDAY contract review. The current licensing blocker means no integration recommendation and no production admission.
