# TOOLVAULT W3 — Implementation & Integration Report

**Status:**

- W3 CI and gate implemented.
- **Actual GitHub Actions run: SUCCESS** (Linux + Windows).
- READY FOR FRIDAY / Backend Reviewer.
- NO MERGE, MAIN HOLD, PR #2 DRAFT, PRODUCTION HOLD, LIVE INTAKE BLOCKED.

**Refs:**

| Ref | Value |
| --- | --- |
| Baseline (W2) | `be675a3edb84d76650e2f85b706574bba456912a` (`codex/toolvault-w2-clean-integration`) |
| W3 branch | `codex/toolvault-w3-ci-gate` @ **`81bd68b3aaf37c38207733fd09eb37efcc6ee635`** (two commits on the W2 head: `2e3a8fc` CI and gate; `81bd68b` gate-doc count correction) |
| CI runs | [#38149062300](https://github.com/VladChok/maya-toolkit/actions/runs/38149062300) on **final HEAD `81bd68b`**: `push`, **completed / success**, 14:54:10–14:59:01 UTC. [#38148313697](https://github.com/VladChok/maya-toolkit/actions/runs/38148313697) on `2e3a8fc`: **completed / success**, 14:43:06–14:48:42 UTC. |

## 1. Changed files (allow-list) vs W2 `be675a3`

| File | Δ | Purpose |
| --- | --- | --- |
| `.github/workflows/toolvault-ci.yml` | +96 (new) | Two jobs, Linux and Windows. Read-only, pinned. |
| `tools/ci/toolvault_ci_gate.py` | +275 (new) | Gate runner. It runs only existing tests and checks and writes JSON gate records. |
| `tests/test_toolvault_read_api.py` | +24 | New `test_empty_query_marker_means_no_parameters` (item 8). |
| `docs/toolvault/ARCHITECTURE-OVERVIEW.md` | +5/−5 | Documents the `?` policy, links the historical W1-B finding, adds the CI status line, corrects the 19 + 13 split (see §5). |

No product code changed. `toolvault/` is identical to W2.

Relative to `main@ef08c95`: 63 added paths (W2's 61 + 2), 0 modified or deleted, 0 under `handoffs/`.

## 2. CI configuration (`.github/workflows/toolvault-ci.yml`)

- **Triggers:** `push` to `codex/toolvault-w3-ci-gate`, and `workflow_dispatch`. There is no deployment, no schedule and no `pull_request_target`.
- **Permissions and isolation:**
  - `permissions: contents: read`.
  - `persist-credentials: false`.
  - No secrets.
  - A `concurrency` group per ref.
- **Pinned:**

  | Component | Pin |
  | --- | --- |
  | `actions/checkout` | `11bd719…` (v4.2.2) |
  | `actions/setup-python` | `0b93645…` (v5.3.0) |
  | `actions/setup-node` | `39370e3…` (v4.1.0) |
  | `actions/upload-artifact` | `b4b15b8…` (v4.4.3) |
  | Runner images | `ubuntu-24.04`, `windows-2022` |
  | Python | 3.13 |
  | Node | 22 |
  | `playwright` | `==1.56.0` (Chromium 141.0.7390.37) |

  The action SHAs were resolved from the upstream tags with `git ls-remote`.
- **Linux job:** fixtures gate, HTTP gate, full suite (only the 32 Windows-only skips are allowed; any other skip fails, for example a missing browser), P12 JS.
- **Windows job:** `git config --global core.autocrlf true` **before** checkout, then:
  - the fixtures gate with `--require-autocrlf`;
  - the 32 named Windows-only tests;
  - the HTTP gate;
  - the full suite with **zero** skips allowed;
  - P12 JS.
- **Artifacts:** JSON gate records, retained for 30 days.

Each gate fails the job on any FAIL or ERROR, on a disallowed skip, or when fewer tests ran than the minimum (254).

## 3. Results: actual CI runs (identical outcomes on both heads)

| Job / gate | Result |
| --- | --- |
| Linux ([final](https://github.com/VladChok/maya-toolkit/actions/runs/38149062300/job/114498461448), [first](https://github.com/VladChok/maya-toolkit/actions/runs/38148313697/job/114496237778)): fixtures | PASS (byte = blob = fingerprint; preview HTTP 200) |
| Linux: HTTP | PASS 24/24 checks |
| Linux: full suite | **PASS: 254 run, 222 PASS, 32 SKIP.** The skip reasons are exactly the Windows-only set: 13 NTFS process, 13 real Windows, 6 ABI. |
| Linux: P12 JS | **46/46** |
| Windows ([final](https://github.com/VladChok/maya-toolkit/actions/runs/38149062300/job/114498461318), [first](https://github.com/VladChok/maya-toolkit/actions/runs/38148313697/job/114496237844)): fixtures, `autocrlf=true` | PASS (`w/lf`, `-text`, sha256 equal, preview 200) |
| Windows: Windows-only tests | **32/32 PASS**: 19 handle-walker (6 ABI + 13 real NTFS) and 13 NTFS Generation Store |
| Windows: HTTP | PASS 24/24 |
| Windows: full suite | **254/254 PASS, 0 SKIP** (includes all Chromium browser suites) |
| Windows: P12 JS | **46/46** |

## 4. Independent local confirmation (not CI)

| Environment | Result |
| --- | --- |
| Linux container, `2e3a8fc` (product and tests identical to `81bd68b`) | Gate suite PASS: 222 PASS + 32 Windows-only SKIP. JS 46/46. |
| Owner workstation, Windows 10 22H2, **non-admin**, fresh GitHub clone with `core.autocrlf=true`, `2e3a8fc` (product and tests identical to `81bd68b`) | fixtures PASS, Windows-only 32/32, HTTP 24/24, suite **254/254**, JS 46/46 |

## 5. W3-B checklist

| # | Requirement | Result | Evidence |
| --- | --- | --- | --- |
| 1 | Windows and Linux full suite | **PASS** | CI suite gates; local runs |
| 2 | All 32 Windows-only tests | **PASS** | CI `windows-only` gate; local non-admin run |
| 3 | CRLF preservation and fixture preview 200 | **PASS** | `fixtures` gate on the CI Windows runner and locally (`autocrlf=true`) |
| 4 | B2-C2-01 pin-release synchronization | **PASS** | `test_pin_closes_after_server_tail…`, `wait_closed()` assertions, in both suites. W2 stress logs are retained on the W2 report branch; no new stress run in W3. |
| 5 | B2-C2-02 socket disconnect | **PASS** | `test_disconnect_after_response_started…`, `test_connection_failure_before_headers…`, `test_failure_before_response_still_returns_503` |
| 6 | P13 static, once-decoded policy | **PASS** | `test_static_routes_match_once_decoded_path_only`; HTTP gate |
| 7 | Encoded aliases return only allow-listed content | **PASS** | HTTP gate: 3 aliases give identical bytes; 6 denied paths give 404 |
| 8 | Empty query marker `?` | **PASS, now documented** | `?` is the same as no query (200, same body); `?=`, `?&`, `?x=1` and `?v=1` on static assets give 400. New test plus a gate check. |
| 9 | No stale Registry fallback, invented statuses or mutation routes | **PASS** | HTTP gate: unavailable Registry gives 503 `catalog_unavailable` with no fixture data; POST/PUT/PATCH/DELETE/OPTIONS give 405 on both providers. Existing C.2/B/I1.2 status tests. |
| 10 | Graphite Library, Inspector, Back, D1H, D2, scroll, focus | **PASS** | Browser suites B, M1, L, S, v131 and I1.2 inside the 254-test suites (CI Linux and Windows) |

**Historical finding preserved.** The W1-B independent review ([@7ed056d](https://github.com/VladChok/maya-toolkit/blob/7ed056d3d8f54cd30630c3220b13b15c21171c48/handoffs/w1b-independent-review/C1-C2-INDEPENDENT-REVIEW.md), W1B-01) recorded aliases and `?` as a FAIL against the former raw-path policy. That review is not edited. The gate document links to it and records Friday's later approval of once-decoded matching.

**No new functional defect was found in W3.**

**Correction of my earlier reports.** The PR #2 audit, W1 and W2 stated the 32 Windows-only tests as 17 walker + 15 store. The CI gate enumerates them exactly: **19 walker** (6 `DirectoryBufferParserTests` + 13 `WindowsHandleWalkProof`) **+ 13 Generation Store**. The W1 report's tables already listed these 32 names. The total of 32 and every result are unchanged. The gate document is corrected in `81bd68b`; earlier reports remain as published.

## 6. Reproduce

```bash
# from the repository root at 81bd68b
python -m pip install playwright==1.56.0 && python -m playwright install chromium
python -B tools/ci/toolvault_ci_gate.py fixtures --out gate-fixtures.json            # Windows: add --require-autocrlf
python -B tools/ci/toolvault_ci_gate.py http --out gate-http.json
python -B tools/ci/toolvault_ci_gate.py windows-only --out gate-windows-only.json  # Windows only
python -B tools/ci/toolvault_ci_gate.py suite --platform linux --out gate-suite.json  # or --platform windows
node --test tests/js/registry-ui-adapter/request-controller.test.mjs tests/js/registry-ui-adapter/view-models.test.mjs
```

For Windows, `git config --global core.autocrlf true` must be set before cloning.

## 7. Limitations and remaining conditions

- **Branch protection: NOT AVAILABLE.** On the current private-repo plan, the protection and rulesets API returns 403, so CI is **not** a required merge check. This is a limitation, not a gate.
- **CI covers two push runs** (`2e3a8fc` and `81bd68b`). There is no scheduled CI and no run on `main` (out of scope).
- **The GitHub `windows-2022` runner runs as administrator,** so the symlink and junction cases ran with full privileges there. The local workstation run (non-admin, Windows 10) also passed 32/32.
- **Only the CI log is from GitHub.** I could not query the Actions API from the cloud workspace (the proxy blocks the Actions path). Run metadata, logs and artifacts were fetched with the owner's authenticated `gh` CLI on the linked workstation (read-only `run view` / `run download`) and are stored unchanged, apart from UTF-16 → UTF-8 conversion, in the review branch.
- **Unchanged HOLDs:**
  - C.4 (25 000 rows, concurrent publish/read, full privacy);
  - live intake (trusted root bootstrap);
  - Generation Store power-loss durability and cross-account / same-account adversary;
  - Maya install/run;
  - production;
  - merge into `main`;
  - PR #2 Draft.
- **Documentation residue carried over from W2:** relative `handoffs/…` links in `docs/ui/*`. The gate document holds the immutable links.

## 8. Evidence index (this review branch, `handoffs/toolvault-w3/`)

| Path | Content |
| --- | --- |
| `ci/run-38149062300/` | **Final HEAD:** run metadata JSON, complete log of both jobs, CI artifacts (`gate-linux/*.json`, `gate-windows/*.json`) |
| `ci/run-38148313697/` | The same for the first run on `2e3a8fc` |
| `local-windows/*` | Local non-admin Windows gate records and JS output; user profile sanitized |
| `local-linux-suite.json` | Local Linux gate record |

**STOP FOR FRIDAY REVIEW.** The independent Backend Reviewer performs W3 source and evidence acceptance separately.
