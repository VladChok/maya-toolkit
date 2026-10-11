# TOOLVAULT W2 — Clean Synthetic Integration Report

**Status:** PREPARED / READY FOR FRIDAY REVIEW / NO MERGE / PR #2 STAYS DRAFT / `main` UNCHANGED  
**Branch:** `codex/toolvault-w2-clean-integration` @ **`be675a3edb84d76650e2f85b706574bba456912a`**  
**Base:** `main@ef08c952affb1ed90a236ccdf4fe995775ed54b1`  
**Source pin:** `2d12d361726f7fb79c6255a7372b59eff2c59f01`  
**Review basis:** [W1-B2 C.1/C.2 independent source review @ 2b14b66](https://github.com/VladChok/maya-toolkit/blob/2b14b6654ca3df949482dfcd3423d9428f2419b0/handoffs/toolvault-w1-b2/C1-C2-INDEPENDENT-SOURCE-REVIEW.md)

This report sits on a separate review branch, so the integration branch carries no handoff files.

## 1. Commits (five, linear on `main`)

| SHA | Content |
| --- | --- |
| `ee6d817b14597fb0ffeef7091652397b2207e4be` | Imports the **60** code/test/doc paths byte-identical from `2d12d36`. No `handoffs/`, PNG/WebM or review packages. |
| `e5b23392c09e3feafd95d87c72f466a568fcc81f` | Adds `.gitattributes`: `toolvault/fixtures/** -text`. |
| `d86379870d1c919e218a70049e0a46c639c07b3a` | Fixes B2-C2-02 in `read_api.py`; fixes B2-C2-01 in tests; documents B2-P13-01 with a comment and a test. |
| `f8de52e2905a6d9da914388dc97ce19bcb01d475` | Refreshes the single gate/status document `docs/toolvault/ARCHITECTURE-OVERVIEW.md`. |
| `be675a3edb84d76650e2f85b706574bba456912a` | Follow-up to B2-C2-01: isolates requests in the pin-alive test. The long stress run found 1/1800; see §3. |

## 2. Diff and tree audit

| Check | Result |
| --- | --- |
| `main..W2` | **61 added paths**, 0 modified or deleted: the 60 source paths plus `.gitattributes`. `git diff --check` is clean (Markdown hard breaks excluded). |
| W2 vs `2d12d36`, excluding `handoffs/` | Exactly **4 files** differ: `.gitattributes` (+2), `ARCHITECTURE-OVERVIEW.md` (+33/−22), `read_api.py` (+21/−2 code and comments), `test_toolvault_read_api.py` (+147/−4). |
| `handoffs/` | `2d12d36` has 504 evidence/handoff paths (about 98 MB); W2 has **0**. The first commit's tree equals `2d12d36` minus exactly those 504 paths. |
| Branch size | Git bundle of the whole branch history (`main` + W2): about **434 KB**. |
| PR #2 / `main` | PR still `draft:true`, head `2d12d36`; `main` still `ef08c95`. |
| Tree identity | Windows GitHub clone and bundle clone: `HEAD^{tree}` = `3ac56b68a12cc71af44e2c153a66263b85a7ae37`; 105 tracked files, 0 under `handoffs/`. |

### Imported paths by class

| Class | Paths |
| --- | --- |
| Product (`toolvault/`) | 23 |
| Tests | 19 |
| Docs | 18 |

## 3. Fixes and their verification

### B2-C2-02: second response after a socket failure

**Change.**

- `_headers()` records that a response has started.
- If any handled exception follows a started response, or is a client `ConnectionError` (BrokenPipe, ConnectionReset or ConnectionAborted), `_handle()` sends nothing and sets `close_connection = True`.
- Pre-response failures keep the existing envelopes: 4xx `CatalogError`, Registry 503 and fixture 500.
- Pins are still released by the `with registry_store.pin()` context while the exception unwinds.

**New tests.**

- `test_disconnect_after_response_started_sends_nothing_more`. Uses the real header and write path with a writer that raises `BrokenPipeError`, for catalog, detail and static `/registry.html`. Asserts one status `[200]`, no exception, the connection closed and `open_pins == 0`.
- `test_connection_failure_before_headers_is_not_answered`. Reproduces the W1-B2 probe's shape: `_send` raises `BrokenPipeError`. Asserts attempts `[200]` and no escape.
- `test_failure_before_response_still_returns_503`. A store whose pin raises `OSError` still returns 503 `catalog_unavailable` for GET and 503 for HEAD.

**Before/after.**

| Check | Old `read_api.py` (`2d12d36`) | W2 |
| --- | --- | --- |
| The new C.2 tests | **4 ERROR** (BrokenPipeError escapes, `[200, 503]`) | PASS |
| W1-B2 `reproduce-c2` probe | Prints `send_status_attempts [200, 503]`, `escaped_exception BrokenPipeError` | Its own defect assertion fails: "expected unhandled second send". The defect no longer reproduces. |

### B2-C2-01: `open_pins == 0` race

**Change** (tests only).

- `_SelectedRegistryStore` updates its counters under a `threading.Condition` and notifies on release.
- `wait_closed()` waits on that event-driven condition. It is not a sleep.
- The three racy assertions now first wait for the server's release, then assert `0`.
- `test_pin_alive_during_serialization…` additionally asserts that the pin is still `1` **after** the response write.

**New deterministic proof.** `test_pin_closes_after_server_tail_not_before_client_read` holds the server tail. After the client has read the complete 200 response, `open_pins == 1`. After release, `wait_closed()` returns and the count is 0.

**Stress runs.**

| Run | Old tests (`2d12d36`) | W2 tests |
| --- | --- | --- |
| Linux, 150 iterations × 3 pin tests | **4/450 FAIL** (`test_all_routes_zero_package_and_private_data`; the old flake reproduced) | 0/450 (`d863798`) |
| Linux, 600 iterations × 3, during a parallel full suite (`d863798`) | — | **1/1800 FAIL** in `test_pin_alive…` (see below) |
| Linux, 3 parallel processes × 400 iterations × 4 tests (incl. tail test), `be675a3` | — | **0/4800** |
| Windows, 300 iterations × 4 tests, `d863798` | — | 0/1200 |
| Windows, 300 iterations × 4 tests, `be675a3` | — | **0/1200** |

**Follow-up found by the stress run.** At `d863798`, the new `written` assertion in `test_pin_alive_during_serialization_and_closed_on_errors` read a server-side record appended *after* the socket write. Under load the test could read it before the server thread did, the same race class as B2-C2-01. Commit `be675a3` now waits for the server's pin release after every request and before asserting the records. No product change.

### B2-P13-01: encoded aliases

**Kept:** the path is decoded once, then must match an allow-list key exactly. This contract is documented in `read_api.py` and in the gate document.

**Test `test_static_routes_match_once_decoded_path_only`.**

- **Served:** these aliases return 200 with bytes and MIME identical to the canonical route:
  - `/%72egistry.html`, `/browser/adapters/registry/%69ndex.js`, `/registry%2Dapp.js` (Registry mode);
  - `/%61pp.js`, `/%69ndex.html` (fixture mode);
  - `//registry.html` (the standard library collapses leading slashes).
- **404:** everything else, including other-provider files, encoded `..`, `read_api.py`, `package.json`, `/REGISTRY.HTML`, a NUL suffix, a trailing slash, `//evil.example/…`, `%2F` and `/fixtures/catalog-v0.1.json`.

### `.gitattributes`

On a fresh Windows checkout with `core.autocrlf=true`:

- `git ls-files --eol` shows `i/lf w/lf attr/-text` for both fixtures; ordinary sources (for example `app.js`) still get `w/crlf`.
- Fixture SHA-256 values equal the git blobs: `catalog-v0.1.json` `672c3815…63c8`, `sample.py.txt` `3988bcd0…8cff`. The latter is the P10.3-documented digest.

## 4. Regression

| Suite | Environment | Result |
| --- | --- | --- |
| Full Python (`discover -s tests`) | Linux, Python 3.13, Chromium 141 | **253 run: 221 PASS / 0 FAIL / 32 SKIP** (Windows-only) |
| P12 JS (`node --test`) | Linux | **46/46 PASS** |
| `test_toolvault_read_api` (C.2 / P13 static) | Linux | 28/28 PASS (23 existing + 5 new) |
| **Fresh Windows clone, `core.autocrlf=true`**, full suite @ `be675a3` (bundle clone) | Windows 10 22H2, Python 3.13.15, Playwright 1.62 / Chromium, non-admin | **253/253 PASS, 0 SKIP**, worktree clean |
| Same, **fresh GitHub clone** @ `be675a3` | same | **253/253 PASS, 0 SKIP**, worktree clean |
| Windows-only subset (17 walker + 15 NTFS store) @ `be675a3` | same | **32/32 PASS** |
| Earlier Windows run @ `f8de52e` (bundle) | same | 253/253, 32/32 |

The suite covers:

- C.1: catalog adapter, 16 tests.
- C.2: read API, 28 tests.
- P13: static/page and browser B, 30 tests.
- M1: 14 tests.
- V1 Graphite: L 16, S 9, v131 7 and I1.2 14 tests.
- The P10 fixture.

**Windows provenance.** At first run, GitHub was unreachable from the workstation (TCP 443 failed). The branch was delivered as a git bundle and cloned with `core.autocrlf=true`; the bundle commit SHAs equal GitHub's.

Once GitHub was reachable again, a fresh GitHub clone (`autocrlf=true`) checked out the same `be675a3` with the same tree (`3ac56b68…`) and ran the full suite.

Logs: [`logs/`](logs/). The profile path is sanitized to `%USERPROFILE%`.

## 5. Differences from the source tree (summary)

1. `.gitattributes` (new).
2. `read_api.py`: the response-started guard plus the B2-P13-01 comment. No route, limit, header, status code or API shape changed.
3. `test_toolvault_read_api.py`: synchronized closure assertions, one extra post-write assertion and 5 new tests. No existing expectation was weakened.
4. `ARCHITECTURE-OVERVIEW.md`: header, Browser UI row and the gate/status section were rewritten.

Nothing else changed: no UI files, P12, schema, Registry, Generation Store, walker or other tests.

## 6. Open conditions and limitations

- **Friday decision needed:**
  - accept the C.2 conditions as closed (W1-B2 → W2);
  - formally accept the B2-P13-01 alias contract;
  - lift P10.3's historical `Merge: HOLD`.
- **HOLD, out of W2:**
  - C.4 (HTTP/Chromium smoke, 25 000 rows, privacy, concurrent publish/read);
  - W3 CI and branch protection (protection unavailable on this plan);
  - live intake (trusted root bootstrap);
  - Generation Store durability (power loss, D20 cross-account, D21/D22 same-account).
- **Known documentation residue.**
  - `docs/ui/*` evidence links point to `handoffs/…`, which is absent here. The gate document lists immutable links to each evidence pack.
  - Older status lines in `docs/ui/P12…`, `P13…` and `MAYA-ARCHITECT-CURRENT-HANDOFF.md` remain as historical records. The gate document states that it overrides them.
  - Changing those files was outside W2's write-set.
- **B2-C2-02 coverage limit:** proven with deterministic injected writers on the real write path. A real OS-level disconnect timing matrix is not claimed.
- **Not tested here:** live Registry, Maya, other browsers, install/run.

**STOP FOR FRIDAY REVIEW.**

## Log index (`logs/`)

| File | Content |
| --- | --- |
| `w2b-win32-*`, `w2b-full-*`, `w2b-stress.log` | Windows bundle clone @ `be675a3`, `autocrlf=true`: 32/32, 253/253, stress 0/1200 |
| `w2gh-full-*` | Windows fresh GitHub clone @ `be675a3`, `autocrlf=true`: 253/253 |
| `w2-full-results.json`, `w2-win32-results.json`, `w2-stress.log` | Windows bundle clone @ `f8de52e`: 253/253, 32/32, stress 0/1200 |
| `linux-stress-600-d863798.log` | Linux 600 × 3 @ `d863798`: 1/1800 (the follow-up trigger) |
| `linux-stress-parallel-{a,b,c}.log` | Linux 3 parallel × 400 × 4 @ `be675a3` tests: 0/1600 each |
| `stress_windows.py`, `stress_linux.py` | Stress drivers: plain `unittest` loops, no test changes |

Windows runner: the W1 driver `w1_runner.py` @ [206aad9](https://github.com/VladChok/maya-toolkit/blob/206aad91c7b069c6aaaad3774ce8d9012fba558c/handoffs/toolvault-w1/logs/w1_runner.py).
