# FORGE V1 experimental fixture admission

Base candidate `20a0ef115365233223b1ee29924783693d59dad1`, draft PR #36. Production remains on hold. A separate stacked draft preserves the independently reviewed read-only candidate.

| Stage | Implementation | Acceptance observation |
| --- | --- | --- |
| P04.1 | Existing P04 HTTP server, additional opt-in fixture ABI, one exclusive queue registration on the original MTimerMessage dispatcher, durable client identity and request receipts | Socket reset before ACK, owner-bound status after later revisions, explicit disconnect, host-side revoke and a denied second lifecycle owner |
| P04.2 | Nine fixed inspection sections, paged results and P02 finite reductions over live reads | Raw fixture counts compared to all pages, exact source findings survive projection, a retained result can be paged |
| P04.3 | Strict typed schema, one owner-issued model grant, owner-scoped object UUID, one completed preview per apply, immediate native readback and named Maya undo chunk | Cube and plane, translation, rename, material assignment, UV translation and named material repair, failure injected after a Maya command |
| P04.4 | Real local Codex app-server and standard stdio MCP, offline deterministic planner, verified document-sized JSON summaries | Inspect before planning, compare scope and dry run, consume receipts, validate authored objects and repair the diagnosed material finding |
| P04.5 | Immutable profile editions, pinned host sources, exclusive lifecycle journal, atomic activation, retained prior edition, offline recovery | Upgrade, restore, reactivate, run installed payload, preserve saved files after process death, revoke old credentials |

## Decisions

Keep the existing P04 HTTP authentication, Host and Origin checks, 1 KiB body limit and listener. An optional `forge-control/1` registration adds five fixture endpoints. The read-only API keeps its own registry. Host issue and revoke use the local operator interface. The client compares the session, scene and Bridge generation to its private grant before making an intent. The recorded receipt additionally binds the original fingerprint, revision, client, payload and request ID. Closing a single transport connection leaves the logical session available.

An edit is possible only after the same principal completes a dry-run against the same baseline. The host remembers preview consumption, including cancelled, failed and recovered writes. Authorization and baseline are checked again at dispatch. The durable RUNNING record precedes all Maya calls. On uncertainty the client observes the original ID. The host holds further work if it cannot verify a write. A verified failure can undo its own named chunk. Generic command execution, model-controlled file paths, node expressions and arbitrary scene opening are outside the interface.

The full native snapshots and dependency reads stay local. A summary carries exact counts and explicitly names incomplete checks. Plans use the existing P02 engine, finite language, result limits and audit store. An inspection page is limited to 16 rows. Local plans retain up to 4 MiB, bound intermediate data at 8 MiB and tool results at 8 KiB. Client/session receipts and full snapshots are independent of the optional retained-result cache.

## Preservation scope and limits

Native QA uses a disposable scene with a reference and reference edit, present and missing textures, keyframed transforms, multiple UV sets and a loaded Autodesk IK node with fixture data. The oracle covers point and polygon arrays, normals, UV assignment and coordinates, shading-engine membership, observed scalar attributes and connections, selection, time, units, local dependencies and the saved fixture hashes. Verification compares the full snapshots again after rollback. A failed-write test exposed the signed-zero side effect of Maya transform decomposition. Writing the translation compound directly preserves the rotation-axis representation across undo.

V1 edits are limited to newly created root-level uninstanced meshes owned by the current client. A plane and cube are supported. Repairs address the named fixture material policy. UV overlap, self-intersection, arbitrary custom plug-in payloads, animated edits and general hand-authored production scenes have no V1 admission. The disposable receiver uses the existing in-memory fixture double for the unrelated Mesh Scout mailbox. The real P04 HTTP handler and original Maya main-thread dispatcher are exercised. The tests issue Codex MCP calls through app-server and make zero inference turns. They establish tool-driven execution and deterministic planning for the tested chain.

An exclusive journal protects a single fixture. The 256-intent bound is a hard stop. An unresolved write remains held for owner review even when process-death evidence proves an in-memory change happened. The on-disk fixture can be reused as evidence. Full same-user compromise, a malicious local administrator, and power loss in the underlying storage hardware are outside this test.

See the [operator and rollback guide](OWNER-GUIDE.md).
