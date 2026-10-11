# W1-B — independent C.1 / C.2 / P13 backend review

**Review date:** 2026-10-11. **Scope:** synthetic Registry and fixture only. **Reviewer:** separate W1-B review checkout, no product edits. **Integrated source:** `2d12d361726f7fb79c6255a7372b59eff2c59f01`.

| Gate | Verdict | Scope of verdict |
| --- | --- | --- |
| C.1 Registry Catalog Adapter | **ACCEPT** | Source and focused synthetic contract checks. Live inventory/runtime excluded. |
| C.2 HTTP Registry integration | **CONDITIONAL ACCEPT** | Read-only synthetic HTTP semantics pass; existing decoded static aliases and Windows fixture EOL portability remain open. |
| P13 static allow-list delta | **FAIL** | Intended asset set and traversal denial pass, but aliases and empty query marker are accepted despite the explicit W1-B fail-closed check. |

This is a new review. The alleged original C.1/C.2 “PASS WITH CONDITIONS” records were unavailable and were **not** treated as evidence.

## Sources and exact baselines

- C.1 `33dc080474e3f95dd76b83337409bc02c0becf07` (parent `878f00aa0adf19a9ef68012b5f7e15e91ce23601`): [adapter](https://github.com/VladChok/maya-toolkit/blob/33dc080474e3f95dd76b83337409bc02c0becf07/toolvault/core/registry_catalog_adapter.py) and 16 initial adapter tests.
- C.2 `b943c0382755cf9e09505ac773ca9fece1b69e34` (parent C.1): [HTTP integration](https://github.com/VladChok/maya-toolkit/blob/b943c0382755cf9e09505ac773ca9fece1b69e34/toolvault/backend/read_api.py), 9 Registry HTTP tests.
- P13 `d349088f7e6cee2d6578f92b2141e2afe4fcb01b` (parent `6e78c57253aa712cb1d8f664c9aba6e8e14dea8b`): [static delta](https://github.com/VladChok/maya-toolkit/commit/d349088f7e6cee2d6578f92b2141e2afe4fcb01b).
- Integrated `2d12d361726f7fb79c6255a7372b59eff2c59f01`: actual P11 schema, Generation Store pin, P12 adapter and later P13 UI were read as cross-contract evidence.
- [W1-B task](https://github.com/VladChok/maya-toolkit/blob/review/toolvault-w1a-friday-acceptance/handoffs/TOOLVAULT-W1B-C1-C2-INDEPENDENT-REVIEW.md), [W1-A Friday acceptance](https://github.com/VladChok/maya-toolkit/blob/review/toolvault-w1a-friday-acceptance/handoffs/FRIDAY-W1A-ACCEPTANCE.md). W1-A test gate was not rerun.

## What source inspection established

**C.1.** `toolvault/core/registry_catalog_adapter.py:59-69` requires an explicitly supplied `InventoryRegistry` with `PRAGMA query_only=1`; it never chooses the active generation. Catalog reads only `tool_family`, batches category/package/family-evidence queries, uses stable key + family ID ordering, bounds page size at 100, binds cursor to route/query/category/sort/revision and returns 400 for malformed/mismatched cursors and 409 for stale revision. `detail():206-324` preserves a zero-package family, caps packages and in-scope claims at 30 with 413 `detail_too_large`, includes at most 20 family-scoped evidence records with a continuation, and emits empty sources/compatibility plus unknown license/installed state. Candidate records are outside Catalog. Public provenance omits `local_ref_id`; evidence omits its private local reference. `InventoryRegistry._prepare():236-266` requires a family `VERIFIED` status to have a family `RUNTIME_RESULT` claim linked to `verified_runtime` evidence. This is a data-contract check over synthetic records, not proof of a real Maya runtime result.

**C.2.** `toolvault/backend/read_api.py:79-89` selects fixture by default or one explicit Registry store at startup. `:100-136` sets no-store, CSP, nosniff, loopback Host/Origin checks, 2048-character request-target limit and rejects bodies. `:143-218` allows health, catalog, categories, family detail and family evidence only in Registry mode; preview returns 404. Each Registry route calls `pin()` once and serializes under the pin; `:219-289` validates bounded parameters and ensures the next URL fits the request limits using the original target encoding. `:111-117` checks the complete JSON byte size (256 KiB) before sending headers, returning 413 without partial JSON. `:291-302` maps missing/corrupt Registry to 503 without fixture fallback. Actual `GenerationStore.pin():363-374` resolves one active generation and verifies its Registry file; separate path-based SQLite connection and file-handle identity are not a same-account adversary proof.

**P13.** `d349088` changes only the static asset map in `read_api.py`: fixture routes are `/`, `/index.html`, `/app.js`, `/tokens.css`; Registry routes are `/`, `/index.html`, `/registry.html`, `/registry-app.js`, `/registry.css`, `/tokens.css`, and three `/browser/adapters/registry/{index,view-models,request-controller}.js` files. No path is built from untrusted path components after map lookup; unknown paths, directories, `package.json`, fixture JSON and traversal probes returned 404. The raw request path is decoded with `unquote` before lookup, so syntactically different aliases can reach an allowed asset. That decode existed before P13; P13 extends its effect to Registry assets.

## Findings

| ID | Priority | Observation and reproduction | Risk / disposition |
| --- | --- | --- | --- |
| W1B-01 | **P2** | Real loopback HTTP: Registry `GET /%72egistry.html` and `GET /browser/adapters/%72egistry/index.js` → 200; fixture `GET /%61pp.js` and `GET /%69ndex.html` → 200. These raw paths are absent from the static maps. Empty query marker → 200; `?x=1` → 400. Source: `read_api.py:224-237` decodes before map lookup and only checks parsed parameters. | Contradicts P13's documented “exact match only” and W1-B alias/query gate. Observed responses contain only already allow-listed assets, so arbitrary-file exposure was **not** shown. Before final integration, decide canonical raw-path policy and add HTTP regressions for encoded alias and empty query marker; preserve fixture compatibility. |
| W1B-02 | **P2** | On this Windows checkout `core.autocrlf=true`: fixture source Git blob is 164 LF bytes, SHA256 `3988bcd0aa5fca5b6718c0110ea9faa6d9512b66cc80faf02bd0f61143548cff`, matching the catalog fingerprint; worktree is 167 CRLF bytes, SHA256 `eec70699a01fe94b511a189d96f282b3962ba2bc2899f14ce57809da6c3e4bf8`. In the 52-case focused command, preview had one error and one failure (409 instead of 200). | Checkout portability defect, previously accepted in W1-A. [Recommendation](CRLF-FIX-RECOMMENDATION.md) proposes a scoped rule; no fixture or code bytes were modified. |
| W1B-03 | **P2 observability** | W1-A full-suite log records four non-failing loopback `ConnectionAbortedError`/`ConnectionResetError` tracebacks. At least two occur when `_send` writes after a client abort; `_handle` then attempts an error response on the same disconnected socket. Two occur while `http.server` waits for a new request. | No failed assertion or evidence of data exposure. Treat as client-disconnect diagnostics, not a security PASS. Suppress or classify expected disconnects in a separately authorized server/logging change if operational logs require it. |
| W1B-04 | **P2 future-data gate** | `InventoryRegistry._free_text` rejects absolute local paths but accepts relative path-like prose. C.1 returns description, claim text and evidence limitations as data. | Synthetic scope is acceptable; privacy of future real free-text intake requires its own review. Do not claim that all source-derived prose is privacy-safe. |

No P0/P1 defect was reproduced within the authorized synthetic scope. W1B-01 is the concrete correction gate before claiming exact static routing. W1B-02 is the known W2 checkout gate.

## Commands and observed results

Platform: Windows 10 10.0.19045, NTFS; Python 3.13.15, SQLite 3.50.4. Review checkout started clean at the integrated SHA. All test data were synthetic/disposable.

| Command / probe | Observed result | Exit |
| --- | --- | --- |
| `git show -s --format="%H %P %s" 33dc080 b943c03 d349088 2d12d361726f7fb79c6255a7372b59eff2c59f01` | Full SHA and parent for all four refs confirmed | 0 |
| `git diff d349088^..d349088 -- toolvault/backend/read_api.py` and C.2 equivalent | Historical changes inspected | 0 |
| `py -B -m unittest tests.test_toolvault_registry_catalog_adapter tests.test_toolvault_read_api tests.test_toolvault_registry_ui_static -v` | 52 run, 50 pass, 1 FAIL + 1 ERROR, both CRLF-sensitive fixture preview | 1 |
| `py -B -m unittest tests.test_toolvault_registry_catalog_adapter tests.test_toolvault_read_api.RegistryHTTPTests tests.test_toolvault_registry_ui_static -q` | 38/38 pass, synthetic Registry/HTTP/static | 0 |
| Inline Python stdlib `http.client` probe with `_Server` and disposable synthetic Registry | Registry and fixture encoded aliases 200; traversal/unknown/private file paths 404; known asset routes 200; nonempty static query 400 | 0 |
| `git ls-files --eol toolvault/fixtures` | Both tracked fixtures `i/lf w/crlf` | 0 |
| SHA256 of source Git blob versus worktree bytes | 164 LF bytes vs 167 CRLF bytes, digests above | 0 |
| `git diff --check`; `git status --porcelain=v1` before report writing | No tracked diff; clean checkout | 0 |

The 248/248 Python and 32/32 Windows W1-A results are **reported accepted evidence**, not tests run in W1-B. The P13 Chromium result and the historical C.2 pin-test flake are published prior reports, not new observations here. C.4 load/concurrency/privacy acceptance, live intake, trusted-root bootstrap, cross-account isolation and power-loss durability remain **NOT PROVEN** by W1-B.

## Friday decision proposal

Accept C.1 for synthetic read-only projection. Conditionally accept C.2 for bounded synthetic HTTP behavior; mark P13 exact static-route acceptance FAIL pending W1B-01. Track W1B-02 as a separate W2 checkout gate. Do not treat these verdicts as merge approval or live-intake authorization. Friday owns final acceptance.
