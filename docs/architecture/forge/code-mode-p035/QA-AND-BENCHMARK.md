# FORGE Code Mode · P03.2b through P03.5

**Engineering recommendation: READY_FOR_PRODUCTION_REVIEW for the isolated integration candidate. PRODUCTION HOLD.** The passing scope is a licensed Maya 2026.3 UI, manufactured scenes, a privately staged copy of the existing P04 HTTP transport, the original Bridge dispatcher and a disposable receiver double for the import/recovery lane. The working installation has no new read routes. Its 17 pinned Bridge and Companion files match the P03.2a inventory.

## Native evidence

| Stage | Owned GUI run | What the independent checker verified |
|---|---|---|
| P03.2b | ui-stable-3 | 8 main-thread invocations, 11 IDs, 42 durable records. Autonomous timer before and after receiver restart, duplicate suppression, queued cancellation, UNKNOWN followed by the original completion, stale scene/generation refusal, equal full oracle and file pins, empty listener set, ordinary exit 0. |
| P03.3 | gui-wire-2 | 6 reads and 24 journal rows via one ephemeral P04 service. Two independently issued client tickets, denial of foreign receipt access, ACK loss, a real A/untitled/A cycle, two preservation intervals, stale epoch refusal and original completion lookup. |
| P03.4 | gui-code-1 | 3 reads through P02 Gateway/Engine and P04. The fixture contained 108 polygons over 3 mesh instances and 4 shells over 4 UV sets. Four unchecked overlap observations produced PARTIAL. The missing texture survived the filter for present textures. The scene, UV and material replies were 646, 669 and 595 UTF-8 bytes. Source detail retrieval required zero further native invocations. |
| P03.5 | gui-stdio-1 and gui-stdio-2 | 6 native invocations per fresh UI, one per arm and workload. B and C actually crossed separate MCP stdio processes. Independent comparison of all points, topology counts, per-set UV assignments, source finding counts and aggregate answers passed. The normal exit callback removed the original Timer. |

The QA launcher owns only its job tree. During shutdown, an observed Autodesk dialog titled *Secure UserSetup Checksum verification* prevented a normal exit. Inside the private runtime the fixture now disallows executing userSetup. The live attestation requires its execution setting to be 0 and its checksum protection to be 1. The successful runs above each returned exit code zero and preserved existing PID/listener observations. The early child-only queue PASS with a failed outer exit remains a HOLD in the evidence.

Forensic process-death QA kills only a tiny test worker after its durable RUNNING record and one invocation marker. The original journal refuses a new writer. A separate forensic copy recovers UNKNOWN and denies execution. 115 repository tests pass from the final candidate archive. Earlier immutable exports passed 101 tests at the queue development checkpoint, 109 at the corrected P03.2b/P03.3 checkpoint and 112 at P03.4. Import integrity checked 44 imported files, 42 protected files, 23 original registry entries and the one approved addition.

## Benchmark

Both GUI runs generated the same native data SHA-256, `52235ac9f6101b6c4797c51e186d5129e6cca3df0e24f74d3cde916bf622777c`. The dataset contained 8 mesh instances, 1,732 points and 1,563 polygons. A deliberately unassigned UV set produced 225 unmapped faces. Each result retained the finding across 20- and 50-step dependent programs.

**A** returned raw geometry via the experimental read extension of P04, followed by local reducers. **B** returned each step through a standard MCP tool. **C** ran the same program in P02 and returned the selected summary and scoped detail handles. Each case used one native geometry read. A and C each exposed one result to the caller. B exposed 20 or 50. The raw A baseline is unavailable on the unmodified production P04. P03.5 makes the point table available only to its bounded benchmark fixture, capped at 2,400 points.

| Steps | Mode | Tool-output tokens | Visible transcript tokens | Wall clock, ms (two runs) |
|---:|---|---:|---:|---:|
| 20 | A | 34,910 | 35,685 | 360–681 |
| 20 | B | 625,460 | 627,329 | 930–1,039 |
| 20 | C | 218–220 | 1,827–1,829 | 988–1,228 |
| 50 | A | 34,910 | 36,735 | 755–874 |
| 50 | B | 1,596,990 | 1,601,433 | 451–458 |
| 50 | C | 213–219 | 3,802–3,808 | 1,573–1,719 |

Counts are local tiktoken 0.12.0/o200k_base measurements on actual result text. The visible transcript includes the declared prompt, program, tool declarations, calls and replies. No model was invoked. Hidden Codex context and billed tokens were unmeasured. Warm wall time includes native work and reducers and, for B/C, MCP wire traffic. A's timing includes writing its geometry snapshot. Two observations per cell do not establish a general latency advantage. At 50 steps C was slower than both comparators. The earlier compact topology-only control had 195 tokens in A and 195/204 in C at 20/50 steps. Optional exact detail retrieval incurs its own output cost.

A further three-repetition standard-stdio replay used the same captured points and the original P02 benchmark workload. It includes the stronger one-read MCP baseline and full replay context and latency measurements. Its filter cutoffs differ from the live comparison. Keep its samples separate. See the evidence directory for the JSON measurements and ZIPs.

## Source and verification

FRIDAY accepted the exact P03.2b and P03.3 candidates with limits for the isolated UI and HTTP path. Its F05 finding requested a real connection failure between durable submission and delivery of the ACK. A separate follow-up on source `3cd7ff4` now exercises this window. The test waits until P04 has persisted QUEUED, closes the actual owned TCP socket with abortive linger before the handler can send the response, then releases the handler. The caller reads zero admission responses, observes UNKNOWN locally and obtains the original terminal receipt by status alone. The unique journal history is ACCEPTED → QUEUED → RUNNING → COMPLETED, with one submission and one native execution. Six total reads in that GUI run, two preservation intervals, a single P04 listener and ordinary exit 0 passed the independent verifier. This follow-up is submitted separately for FRIDAY to assess. [FRIDAY review of P03.2b and P03.3](https://github.com/VladChok/maya-toolkit/pull/36#issuecomment-6850534315)

| Native run | Source revision |
|---|---|
| ui-rich-1, ui-rich-2, ui-rich-3 | d560b98, 5dc0ec6, d20cf31 (queue-mode runtime) |
| ui-stable-1, ui-stable-2, ui-stable-3 | 4599271, becd799, 849cfe4 |
| gui-wire-1, gui-wire-2 | dfe4027, 849cfe4 |
| gui-code-1 | 245ebe2 |
| topology control, geometry control, stdio-1, stdio-2 | 0e53577, b5a20f3, fa65493, 294dfcd |

P03.2b's final security and exit fixes landed on the stacked P03.3 candidate. P03.5's final verifier and crash tests were added after the native runs. Earlier per-run failures remain in the relevant archives. The shared SHA manifest records both unredacted source-byte hashes and sanitized-entry hashes. Use the unredacted local journal to reproduce a hash chain containing local paths. Where paths are redacted, the shared-byte SHA verifies the shared copy.

The interactive GUI is limited to owned fixtures. A production ticket lifecycle, explicit recovery from a hard process crash and its orphan journal lock, scaling the full-scene oracle, opaque plugin states, and cross-project/user-scene preservation still require review. The real scene switch test recreated one non-storable vendor solver fixture strictly between its two preservation intervals. The logged startup module list includes system-installed modules. No production scene, production credential or working listener was used. See the P03.3 rollback plan.
