# C4-I0-2-2 — CI Evidence

**First attempt successful on both OSes. This is implementation verification, not independent acceptance.**

Implementation SHA: `ba7646bd23c26cb49ee1161d6c2d35de12657f82`. [Run 38189402554, attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38189402554/attempts/1), `workflow_dispatch`, unchanged `.github/workflows/toolvault-ci.yml`. The all-attempt jobs API contains exactly the two successful attempt-1 jobs; no rerun was requested.

| Evidence | Linux | Windows |
|---|---|---|
| Job | [114618706140](https://github.com/VladChok/maya-toolkit/actions/runs/38189402554/job/114618706140) | [114618706559](https://github.com/VladChok/maya-toolkit/actions/runs/38189402554/job/114618706559) |
| Runner | ubuntu-24.04 | windows-2022 |
| Job / every step | success | success |
| Full Python raw outcomes | 309 PASS / 32 SKIP | 341 PASS / 0 SKIP |
| Required inventory coverage | exact 341/341 | exact 341/341 |
| Policy methods | 36 PASS; 5,744 subprocess grid cases | 36 PASS; 5,744 subprocess grid cases |
| Chromium identities | 77 PASS; no browser skips | 77 PASS; no browser skips |
| HTTP | 24 PASS / 0 FAIL; exact frozen identities | 24 PASS / 0 FAIL; exact frozen identities |
| JavaScript from actual job log | 46 PASS / 0 FAIL; skip/todo/cancel 0 | 46 PASS / 0 FAIL; skip/todo/cancel 0 |
| Fixtures | digest/blob/EOL/text_attr/preview 200 PASS | same; core.autocrlf=true |
| Windows-only | not applicable; exactly declared 32 leaf skips | 32 PASS, exact IDs, recomputed 19 + 13 |
| Python reported seconds | 1115.098 | 1166.596 |

All result IDs and raw skip membership were independently enumerated from downloaded producer JSON. Every applicable producer record is bound to the implementation SHA and run ID. No passing count is inferred merely from job status.

## Actual downloaded ZIP and member hashes

The first downloaded artifact ZIP bytes were preserved, rehashed and compared to fresh GitHub API digest/size metadata. No archive was extracted to the filesystem. Every contained member was read and independently SHA-256 hashed.

| Artifact | Bytes | Recomputed ZIP SHA-256 | API digest/size |
|---|---:|---|---|
| gate-windows / 11721162288 | 11370 | `67e8259ac938bd751f5b4020766e46b51fddc74f2a3234465cb0c33ecc04ca71` | match |
| gate-linux / 11721008687 | 9997 | `2b10433b634c3728e8387a46d28dfd040b86ba82ce8f797e754517c469f01de0` | match |

| Member | Bytes | SHA-256 |
|---|---:|---|
| `gate-windows-fixtures.json` | 1248 | `3b3ff2f1f155dd5a4b8213c5927effe5c11b87344518787065294107994cadff` |
| `gate-windows-http.json` | 3303 | `dbf8588348dbcfa017841d0e39dae609ae6fe94bc108ca1a29a5af7664ac4e4a` |
| `gate-windows-only.json` | 7421 | `b3f9a2c465f86817ee8dda36108867b40dd2db7c5f0d8180c0ff00a9a5b05b58` |
| `gate-windows-suite.json` | 71011 | `f725278a0cc8a30311fc9034fe8d88940c5c2edbbcba6afb75407bc6caccac66` |
| `gate-linux-fixtures.json` | 1230 | `6be3887a3578d789524980fd3e0eb12748714f5fafed79577855b069c8796ac8` |
| `gate-linux-http.json` | 3158 | `019cc71e4b8a173d5ea3aae9c325a690a1bdc0d8d9d20f824c62a60880b5378c` |
| `gate-linux-suite.json` | 69588 | `17014ffc01fd6325ce7329813e725ac23e6c444b9165f9cfd74363f64256aedb` |

## Producer compatibility and trust

All applicable suite/fixture/HTTP/Windows-only objects from these exact ZIPs were inserted unchanged into newly serialized synthetic C.4 carrier payloads on the implementation SHA. A synthetic envelope bound those immutable carrier ZIP/member bytes to the run ID. The real aggregate CLI returned CONTROL_PASS / 3, no problems, and replaced a stale ACCEPT output. Workload, JS and collector envelope remain synthetic. This proves compatibility with actual producer shapes; it is not authenticated real aggregate evidence.

Previously downloaded baseline CI constituents likewise gave CONTROL_PASS / 3 in a separate retained synthetic aggregate. Claimed-real envelope controls remain NOT_COMPLETE / 1, and runtime ACCEPT remains unreachable until an authorized trusted collector exists.

## Log diagnostics retained

The deliberate `TOOLVAULT GATE unit: FAIL` appears in the successful `test_problems_make_the_gate_exit_nonzero` negative control; it is not a failed hosted job. Both raw job logs are retained.

Windows has two non-failing ConnectionResetError tracebacks at 01:06:46 and 01:08:14 UTC. Their inspected stacks end at stdlib `http.server.handle_one_request -> rfile.readline -> socket.readinto/recv_into`; they show request read-loop connection resets, not an observed application response-write stack. They are recorded without changing product code, skip policy or B10. All raw unittest outcomes and every job step still pass. Linux has no traceback.

The first raw Linux log retrieval was refused by gh because of terminal escape sequences. The next read captured allowed raw ANSI bytes only to a file, never to the terminal. This was artifact/log access correction, not a CI retry. The first ZIP download was not overwritten.

## Local first-run records and failed development evidence

Local final focused: 36 PASS in 276.173 s, all 5,744 saved negative cases. Local full Windows on the same SHA: 341 PASS / 0 SKIP in 446.313 s, exact required inventory. The earlier local standalone fixture, HTTP, JS and Windows-only producers identify the baseline checkout and passed 2 fixture paths/preview 200, HTTP 24/0, JS 46/0 and Windows 32 (19/13). Hosted records above provide those standalone checks on the final SHA.

Initial development failures, the environment interruption and all separately named result ledgers/logs remain preserved in the negative-test matrix. No retry/quarantine or failed-run replacement is introduced. Large input ZIP bundles remain local; hashes, the published source harness and hosted artifact links support independent reproduction; raw case ledgers remain local.

STOP FOR FRIDAY REVIEW.
