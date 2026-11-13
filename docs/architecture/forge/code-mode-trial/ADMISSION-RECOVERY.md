# Read admission and queue recovery in licensed Maya 2026.3

The source candidate extends the existing FORGE P04 HTTP service. Supplying a local host-owned `forge-read/1` object at construction registers exactly four routes: context, submit, status and cancel. Without the object the original status, inspect and cancel routes are the only routes. The original Host, Origin, bearer, content type, body cap (1 KiB), socket admission and six HTTP worker slots apply. There is one listener. No read route can register another route, issue a grant, construct a path, run code or enqueue a mutation.

Two unified source diffs are the proposed changes to Mesh Scout, whose shipping sources are outside this repository. They apply at build time to byte-pinned local source copies. Both input and output hashes are verified. There is no runtime text injection in this path. The original 0.4-second Maya timer calls the registered queue after its usual tick. The registration is exclusive and bound to the active Bridge generation. The unregistered case preserves the existing callback and ordinary imports. PR #36 retains the earlier injection-based isolated experiment for its historical tests.

The trusted host selects an allowlist and grants a specific client only a subset, bound to session, scene and Bridge generation. Each credential is random, expires on a monotonic clock, has a unique principal for this host lifetime, and is irreversibly revoked in that generation. The host retains credential digests. The client cannot issue, refresh or revoke credentials via HTTP. The queue checks current authority and the full baseline again under its lock immediately before the durable RUNNING transition. Revocation prevents a queued operation from crossing that transition. An admitted in-flight read can finish. A revoked credential cannot retrieve that result. Scene change requires a fresh grant. A second host-owned capability is needed in addition to the paired P04 bearer.

No end-user enrollment UI, portable client identity or OS-level isolation from another process under the same Windows account is claimed. The fixture uses an in-memory import receiver and two locally provisioned principals. Integration into an installed operator host, consent for a real selected scene, tested migration/rollback in a trial installation, and custody of long-lived credentials remain subject to independent approval.

## Durable receipts

P03.7 uses a kernel-owned exclusive lease on a persistent inode (Windows byte-range locking, POSIX flock). The lease holds a boot UUID and a clean/open flag. The kernel releases ownership when the process dies. A second opener examines the orphan marker only after acquiring the lease. No PID, timeout, stale age or delete/unlink grants ownership. An older `.owner` sidecar blocks migration. A missing lineage, corrupt hash chain, invalid transition or incomplete tail blocks writable recovery. The journal is bounded and fsyncs each receipt before publishing it. An interrupted owner never reconstructs a runnable queue.

Fresh hosts can inspect the recovered journal locally. A new client grant does not automatically confer access to a previous principal's receipts. Live re-enrollment across a crashed host remains a separate trial requirement. UNKNOWN holds admission and preserves the original request ID and physical journal. There is no operator command to clear UNKNOWN in this candidate. The measured failure model is local process termination, not storage loss, OS power loss or an untrusted filesystem.

| Test | Source | Observed |
|---|---|---|
| P03.6 registered service and dispatcher | bdc43bacbe03aae8bd9ace82292f2b4766b0379e | Three original main-thread reads. Scope, foreign receipt, revoke and unknown operation rejected. Actual connection loss before ACK resolved by status. Exit 0. |
| P03.7 host lifecycle | 5cfe0eaeb6e7691348b561703557670cb3278f30 | Three completed reads and one pending cancellation with zero dispatch. An HTTP status lookup confirmed CANCELLED. Exit 0. |
| P03.7 process death | 5cfe0eaeb6e7691348b561703557670cb3278f30 | Kill one dedicated Python worker at QUEUED, RUNNING and COMPLETED in independent trials. Live contender denied. Reopen same journal. Outcomes UNKNOWN, UNKNOWN, COMPLETED. Original calls 0/1/1, successor calls 0/0/0. |

See the corresponding ZIPs and machine receipts in [evidence](evidence). The [rollback procedure](ROLLBACK.md) preserves both lease and journal.
