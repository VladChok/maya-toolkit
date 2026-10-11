# C4-I0-2-1 — CI Evidence

**Implementation:** `8fc6f6f88b10061a27465f9d580d96888ffc6d85`  
**Status:** successful first-attempt CI evidence; independent acceptance pending.

## Complete run ledger for this correction

Exactly **one** workflow run exists for the new implementation branch in the API listing inspected after completion:

| Run | Event | Attempt | HEAD | Conclusion |
|---|---|---:|---|---|
| [38181837848](https://github.com/VladChok/maya-toolkit/actions/runs/38181837848) | workflow_dispatch | **1** | `8fc6f6f88b10061a27465f9d580d96888ffc6d85` | **success** |

Workflow ID **381332322**, path `.github/workflows/toolvault-ci.yml`; created 2026-10-11 **22:47:53 UTC**. The existing workflow was explicitly dispatched on `codex/toolvault-c4-i0-2-1-validator-closure`; no workflow edit was needed.

The all-attempt job listing contains these two jobs, each attempt 1. **No failed first attempt, retry, rerun, replacement run or quarantine occurred in this correction.** There is no additional successful run being substituted for an omitted failure.

| Evidence | Linux job [114595866418](https://github.com/VladChok/maya-toolkit/actions/runs/38181837848/job/114595866418) | Windows job [114595866223](https://github.com/VladChok/maya-toolkit/actions/runs/38181837848/job/114595866223) |
|---|---|---|
| Job conclusion | success | success |
| Full Python suite | **309 PASS / 32 SKIP**, total 341 | **341 PASS / 0 SKIP**, total 341 |
| Required-ID census | 341 unique, exact v5 set | 341 unique, exact v5 set |
| Skip membership | Exactly the approved 32 Windows-only IDs | Empty |
| Acceptance-policy module | **36 PASS** | **36 PASS** |
| Chromium required browser tests | **77 PASS** | **77 PASS** |
| Fixtures | PASS; preview 200 | PASS; preview 200; autocrlf=true |
| HTTP | **24/24**, zero fail | **24/24**, zero fail |
| P12 JavaScript | **46/46**, fail/skip 0 | **46/46**, fail/skip 0 |
| Separate Windows-only gate | Not applicable | **32/32 PASS**, exact inventory IDs |
| B10 | PASS | PASS |
| Python | 3.13.16 | 3.13.16 |
| Suite elapsed from log | 244.608 s | 581.938 s |
| Recorded runner | GitHub Actions 1000000147 | GitHub Actions 1000000146 |

Suite elapsed times are observations of these test runs, not C.4 workload measurements or threshold approvals. There was no timing adjustment or relaxation.

API references: [run metadata](https://api.github.com/repos/VladChok/maya-toolkit/actions/runs/38181837848), [all-attempt jobs](https://api.github.com/repos/VladChok/maya-toolkit/actions/runs/38181837848/jobs?filter=all&per_page=100), [artifacts](https://api.github.com/repos/VladChok/maya-toolkit/actions/runs/38181837848/artifacts).

## What was actually verified

The complete suite JSON records were read from downloaded archives. Required identities, uniqueness, approved skip membership, browser outcomes, all 36 policy outcomes and B10's individual PASS row were enumerated. There are no FAIL/ERROR/XFAIL/XPASS suite rows. Browser evidence is execution, not a skip inferred from a successful job.

HTTP records contain 24 distinct identities and all PASS. Windows-only contains exactly the approved 19 handle-walker +13 GenerationStore tests. Fixture records preserve the two baseline byte hashes:

- Catalog: `672c381519d4b57b0aa78cf15272be00d2790257bd01b8dea4d895f8703463c8`.
- Source: `3988bcd0aa5fca5b6718c0110ea9faa6d9512b66cc80faf02bd0f61143548cff`.

Both worktree/blob hashes match; both fixtures show `i/lf w/lf attr/-text`, text_attr unset, and preview 200 at the source revision. Windows reports core.autocrlf true; Linux reports "(unset)". Later gate records legitimately report worktree_clean false after evidence output creation.

JS totals are verified from job logs/step conclusions. These W3 gate archives do **not** contain a separate JS JSON file or completed C.4 workload payload; neither is claimed here.

## Downloaded byte verification

Both ZIP archives were downloaded through authenticated GitHub API access. SHA-256 was recomputed from the local **binary ZIP bytes**, independently of the API digest, and matched the API in each case. Every contained JSON member was also hashed before interpretation.

| Artifact | ID | Downloaded bytes | Recomputed ZIP SHA-256 |
|---|---:|---:|---|
| gate-linux | 11717783479 | 10047 | `efcc61d9ba3cdf32a285ec7e1663883a704c350797f05ddfc1532d16af3fe539` |
| gate-windows | 11718487986 | 11457 | `2504bf10e0479e7fc5c618961dabd7e15758fd513cbc83519865387963453344` |

| Artifact ID | Exact member | Member bytes | Recomputed member SHA-256 |
|---|---|---:|---|
| 11717783479 | `gate-linux-fixtures.json` | 1230 | `5c1b8c6cc11b5d69bcee8e83e686cf6e0224663f010ca21c02b5f4578fd98432` |
| 11717783479 | `gate-linux-http.json` | 3158 | `a8e042ae3cdde1eb351c827377a06cbf931d0bc498328ca31f3df9a9ac0682b7` |
| 11717783479 | `gate-linux-suite.json` | 69593 | `c6a8b3c312a04bf377f25318518c10969557fdeee9431ec2255ea6081c824880` |
| 11718487986 | `gate-windows-fixtures.json` | 1248 | `c7a4bc50dc48099e8237e988e06a607dd79640f3a40907942eb80ce14f5d43fc` |
| 11718487986 | `gate-windows-http.json` | 3303 | `e4a6d824df2fe33265ed4a71dd4de92ed4069e217f3ed48af7430e099906bc4b` |
| 11718487986 | `gate-windows-only.json` | 7423 | `4fc087fcb3076ff8d3c87ba1775db42bcfec4ba7262ae51df764de46b5c883b3` |
| 11718487986 | `gate-windows-suite.json` | 71010 | `e3f2db5d6da5c957ac2c194edc54bc5d38c23e47b339e9feca77962fcba73b4d` |

Every constituent environment reports HEAD `8fc6f6f88b10061a27465f9d580d96888ffc6d85` and github_run `38181837848`. ZIP metadata binds the artifacts to that same branch/HEAD/run. This manual evidence verification is not an implementation of the future trusted collector.

## Non-failing diagnostic output is preserved

The log deliberately prints `TOOLVAULT GATE unit: FAIL` inside the successful policy test `test_problems_make_the_gate_exit_nonzero`. This is an expected negative control; the full gate and job conclusions above are PASS/success.

Windows also printed **two non-failing ConnectionResetError tracebacks**, at **22:57:10 UTC** and **22:58:58 UTC**. Both stacks are the standard-library request read loop:

```text
socketserver.process_request_thread -> finish_request
http.server.handle -> handle_one_request
self.raw_requestline = self.rfile.readline(65537)
socket.readinto
ConnectionResetError: [WinError 10054]
```

These stacks do not contain an application response-write failure. They were not suppressed, retried or used to change any product/test behavior. The recorded suite has 341 PASS, no ERROR rows, and the Windows job succeeded.

## Historical failures remain historical evidence

This correction does not erase or replace earlier runs. In particular, I0.2 [38177891009 attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38177891009) remains the recorded Windows/B10 failure; I0.2 [38178603774 attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38178603774) remains its separate complete successful run at the older `3c0b582` HEAD. The earlier W3.2/I0 failures remain referenced by the independent review.

B10 stays **W3.2-A1-01 / OPEN / DEFERRED P3**. Passing in this correction is evidence for this attempt only. No B10 diagnosis or root-cause claim is made.

**STOP FOR FRIDAY REVIEW.**
