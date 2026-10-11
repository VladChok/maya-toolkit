# ToolVault C.4 — Integration Acceptance Plan (design only)

**Status:**

- DESIGN ONLY / TAKE=0 / NOTHING EXECUTED.
- No product, test, workflow or schema change. No 25,000-record workload has been generated.
- No live intake, no Maya, no real user library.
- STOP FOR FRIDAY REVIEW.

**Baseline:** accepted synthetic CI gate `705020b2f090e4579eaa608542538298a654b1e5` ([W3.2-A1 acceptance @ ab14ad2](https://github.com/VladChok/maya-toolkit/blob/ab14ad27aaf88a8707f20c6a14d8b8fbb0b50aed/handoffs/toolvault-w3-2-a1/W3-2-INDEPENDENT-ACCEPTANCE.md)).

**Scope:** the existing read-only system:

- C.2 HTTP server (`toolvault/backend/read_api.py`);
- C.1 Registry projection (`registry_catalog_adapter.py`);
- Registry v1 (`inventory_registry.py`);
- the Generation Store (`generation_store.py`);
- the P12 adapter, the P13 browser and V1 Graphite UI.

All numbers in this plan are **specifications or proposed limits**, not results. Section 0 lists facts read from the source at the baseline. They shape the plan and must be confirmed by Friday where they need a decision.

---

## 0. Source facts that constrain C.4

| # | Fact at `705020b` | Where | Consequence for C.4 |
| --- | --- | --- | --- |
| F1 | The only publication path, `GenerationStore.ingest` → `to_registry_records`, writes **only `provenance` and `file_candidate`**. `tool_family`, `tool_package`, `evidence`, `claim` and `package_candidate` are always empty. | `inventory_intake.py` L345–383 | A generation published through the real store has an **empty catalog**. Family-bearing generations exist only through `build_registry`, and existing tests select them with test-only stores (`_SwitchStore`, `_SelectedRegistryStore`). See D1. |
| F2 | Every request calls `pin()`, which does all of the following: <br>• re-validates the stored batch JSON; <br>• SHA-256s the generation file twice; <br>• opens `InventoryRegistry`, running `integrity_check` and `foreign_key_check` and recomputing the full revision hash over every row of every table; <br>• counts every table. | `generation_store.py` `_verify_file`; `inventory_registry.py` `InventoryRegistry.__init__` | Per-request cost grows with generation size. This is the main performance risk at 25,000 records (R1). |
| F3 | `MAX_ROWS = 25,000` applies **per input collection** in `build_registry`. `MAX_OBSERVATIONS = 25,000` applies per intake batch. | `inventory_registry.py` L31; `inventory_intake.py` L38 | "25,000 records" has several possible meanings. See §2 and D2. |
| F4 | Catalog and evidence pages use `LIMIT/OFFSET`. Search is `instr(search_key, ?)`, a full scan. `limit` ranges from 1 to 100. | `registry_catalog_adapter.py` | Deep pages and searches are the worst-case latency points. |
| F5 | Responses are capped at 256 KiB (`MAX_RESPONSE`), with a 413 `response_too_large` envelope. A schema-valid worst-case catalog item is about **5,077 bytes**: 120-character name and 512-character summary of 4-byte UTF-8 characters, 32 categories of 64 characters. So a valid `limit=100` page is about 508 KB, and only about 51 such items fit in 256 KiB. | `read_api.py` L24 and L117 (arithmetic, not executed) | A valid request can return 413. See D5. |
| F6 | `ThreadingHTTPServer` starts one thread per connection, with no connection cap and no idle timeout. The stdlib handles some errors itself: request line over 65,536 bytes, more than 100 headers, unknown method (501), malformed request line. These answers are HTML, without the JSON envelope or security headers. | `read_api.py` L337; CPython `http.server` | Resource-bound and contract gaps. See D6 and D7. |
| F7 | `Host` must be `127.0.0.1:<port>` or `localhost:<port>`, compared case-insensitively. `Origin`, if present, must equal `http://<host>`. A request body (Content-Length > 0, or any Transfer-Encoding) is rejected. The server binds 127.0.0.1. Request logging is suppressed. | `read_api.py` L99 and L129–147 | Inputs to the D-area tests. |
| F8 | The UI requests 30 rows per page, at most 1,000 pages. `renderCatalog` rebuilds every row (`replaceChildren` over all items) whenever its render key changes: each loaded page, the selection, or the status. Catalog and categories load independently at startup, and `reconcile()` marks one stale if their revisions differ. | `request-controller.js` L90 and L174; `registry-app.js` L621 and L1221 | UI scale cost (B-08); the B10 mechanism (area E). |
| F9 | Generation retention is 128 generations and 4,096 events. Readers open control SQLite with `busy_timeout` 5 s. | `generation_store.py` L40–43 | Bounds for the C-area schedules. |

---

## 1. Common rules

### 1.1 Status policy (applies to every test)

| Status | Mandatory C.4 gate (`M`) | Diagnostic (`D`) |
| --- | --- | --- |
| **PASS** | Executed by GitHub Actions at the exact C.4 implementation HEAD, on every OS listed for the test, with every listed assertion true and its evidence archived. Local runs are confirmation only. | Executed as specified, with an archived result. Informational only; never counted as acceptance. |
| **FAIL** | Any assertion false, any unexpected 5xx, any FAIL / ERROR / XFAIL / XPASS / unauthorized SKIP (W3.2 gate rules), or any STOP condition caused by product behaviour. | Recorded with its evidence. Escalated if it reveals a product defect. |
| **BLOCKED** | A prerequisite is missing (Chromium, runner resource, approval), or a STOP condition was hit for environmental reasons. Never reported as PASS and never replaced by an earlier run. | Same. |
| **NOT RUN** | Not allowed for acceptance: every M test must be PASS. | Allowed. Default until Friday authorizes the run. |

**Further rules:**

- Thresholds are tagged `T*`. Exceeding an **approved** threshold is a FAIL. While a threshold is still only proposed, the measured value is reported as a measurement, with no PASS or FAIL claimed for it.
- No retries, sleeps-as-synchronization, quarantines, or relaxed assertions are permitted to reach PASS.

### 1.2 Reproduction strategies (the `Repro` column)

| Code | Strategy |
| --- | --- |
| R1 | Deterministic generator: fixed IDs, no RNG (or a fixed seed recorded in JSON). The same input gives the same revision and file SHA-256, and both are recorded. |
| R2 | Event/barrier scheduling through test-side hooks: a harness `pin()` hook, or patching `Handler._send` as the existing C.2 test does. No timing sleeps. |
| R3 | Playwright request gating (`page.route` holds a request until an event, then `continue`) plus a server-side pin log. |
| R4 | Fixed-N repetition (N recorded), sequential, same seed. Used only for measurements and diagnostics. |
| R5 | Child process killed at a named phase (existing `CRASH_CHILD` pattern) plus a fresh-process reopen. |

### 1.3 Fixtures and harnesses (all synthetic, all under the OS temp directory)

| ID | Content | Built with |
| --- | --- | --- |
| FX-S | 5 to 40 families, as in the existing browser fixtures | `build_registry` |
| FX-UI | 300 families; 12 categories; 1 family with 30 packages; 1 with 31; 1 with 100 evidence; Unicode names | `build_registry` |
| FX-WORST | 120 families with every field at its schema maximum (F5) | `build_registry` |
| FX-CAN | FX-UI plus privacy canaries in every non-exposed field (§D) | `build_registry` |
| W-FAM-25K | §2.1 | `build_registry` |
| W-OBS-25K | §2.2 | real `GenerationStore.ingest` |
| GEN-A / B / A₂ | Distinguishable generations. Every exposed string carries a generation tag (`·gA`, `·gB`, `·gA2`); family sets overlap only partly. | `build_registry` |
| H-SWITCH | Test-only store. It points at one genuine Registry file and swaps under a lock. `pin()` opens a verified `InventoryRegistry` and records `(route, generation, revision, t_pin, t_release)`. It is a labelled harness, not the product store (D1). | test support |
| H-REAL | Real `GenerationStore.create()`; candidate-only generations (F1) | product |

**Mixed-generation detector, used in every C test.** A map from revision to tag is computed when the fixture is built. For every 200 response, every tagged field must carry the tag of that response's `catalog_revision`. Every ID must belong to that generation's ID set.

---

## 2. Workload specification (area B): the unit is named and never substituted

### 2.1 W-FAM-25K: **25,000 `tool_family` rows** (the catalog-visible unit)

Proposed composition, profile **FULL**. Every collection is at or under the 25,000 per-collection maximum (F3):

| Table | Rows | Rule (family index `i` = 0…24,999, zero-padded `family-00000`) |
| --- | ---: | --- |
| `tool_family` | **25,000** | `display_name` = `Tool i·gA`. One in every 50 names uses non-ASCII (Cyrillic, CJK, emoji). `description` is 40–512 characters (deterministic length = 40 + (i·37 mod 473)). |
| `family_category` | 49,999 | `1 + (i mod 3)` categories, drawn from 200 IDs `cat-000…cat-199` |
| `tool_package` | 25,000 | `family-00000`: 30 (detail boundary). `family-00001`: 31 (expected 413). Families 2…24,940: 1 each. Total 30 + 31 + 24,939. |
| `evidence` | 25,000 | `family-00002`: 100 (5 inline + continuation; grades cycle). `family-00003`: 21. Families 4…24,882: 1 each. |
| `claim` | 25,000 | 1 `REPORTED` family claim per family, with no evidence link |
| `file_candidate` | 25,000 | Relative paths `lib/dir-(i mod 250)/tool-i.py`, carrying canaries (§D) |
| `package_candidate` | 25,000 | Package *k* linked to candidate *k* |
| `provenance` | 3 | — |
| `registry_meta` | 1 | — |
| **Total database rows** | **200,003** | Computed from the specification, not measured |

**Profile LEAN** is offered as an alternative for decision D2:

- 25,000 families and 49,999 `family_category` rows;
- 1 package, 1 evidence row and 1 claim, all on `family-00000`;
- 1 candidate and 1 provenance row;
- total 75,005 rows.

It isolates catalog cost from the cost of verifying a large file.

**Generator procedure** (`tools/c4/toolvault_c4_workload.py`, future):

1. Build the records dictionary in memory, R1.
2. Call `build_registry(path, records, generation_id="c4-fam-25k-a", root_id="c4-synthetic", built_at="UNKNOWN")`.
3. Record:
   - revision;
   - file SHA-256 and size;
   - `PRAGMA page_count` and `page_size`;
   - per-table counts from `registry_meta.record_counts`, which must equal the table above;
   - build wall time;
   - builder peak RSS.

Generation B (`c4-fam-25k-b`) changes the tag, 5% of names, and removes 1% of families.

### 2.2 W-OBS-25K: **25,000 intake observations** through the real store

- One `SYNTHETIC_FIXTURE` batch:
  - 250 `DIRECTORY` observations plus 24,750 `FILE` observations, for 25,000 observations in total;
  - provenance: 1 generation row plus 1 source row.
- Published with `GenerationStore.ingest`. The resulting Registry has 24,750 `file_candidate` rows, 2 provenance rows and 0 families (F1).
- Purpose: real-store publication and `pin()` cost, control-database growth (each generation's batch JSON is stored in the control database), and rollback cost.
- This workload is **not** a catalog workload and is never reported as one.

### 2.3 Measurement points (B tests)

**Clock and sampling:**

- `time.perf_counter` on the client.
- The server-side pin duration comes from the H-SWITCH log, or from a wrapper around `GenerationStore.pin` in test code only.
- Each route measurement takes 3 warm-up requests, then 30 timed sequential requests on new connections. Report p50, p95 and max.
- Runner hardware is recorded in JSON: OS image, CPU count, RAM, Python version and SQLite version.

**Memory:**

- Peak RSS of a **separate server process** (`python -m toolvault.backend.read_api` is not usable for H-SWITCH, so a test launcher hosts `make_server`).
- Linux: `/proc/<pid>/status` `VmHWM`.
- Windows: `GetProcessMemoryInfo().PeakWorkingSetSize` through `ctypes`. No new dependency (D11).

**Size:**

- generation file bytes;
- control-database bytes;
- per-response `Content-Length`;
- cursor length;
- next-page URI length.

### 2.4 Proposed thresholds (for Friday approval; none is a result)

| ID | Metric | Linux (ubuntu-24.04) | Windows (windows-2022) |
| --- | --- | ---: | ---: |
| T1 | W-FAM-25K build wall time | ≤ 120 s | ≤ 180 s |
| T2 | W-FAM-25K generation file size | ≤ 96 MiB | same |
| T3 | `pin()` (open + verify), W-FAM-25K, p95 | ≤ 1,500 ms | ≤ 2,500 ms |
| T4 | catalog first page, `limit=30`, p95 (includes `pin`) | ≤ 2,000 ms | ≤ 3,000 ms |
| T5 | deepest page (offset 24,970), search (all hits / no hits), largest category, p95 | ≤ 2,500 ms | ≤ 3,500 ms |
| T6 | detail (30 packages) and evidence page, p95 | ≤ 2,000 ms | ≤ 3,000 ms |
| T7 | full walk, 250 × `limit=100` pages | ≤ 10 min | ≤ 15 min |
| T8 | server peak RSS during B-04 to B-06 | ≤ 512 MiB | ≤ 512 MiB |
| T9 | every 200 response | ≤ 262,144 B (hard product limit) | same |
| T10 | W-OBS-25K ingest wall time | ≤ 180 s | ≤ 240 s |
| T11 | W-OBS-25K control-database size after 3 generations | ≤ 64 MiB | same |
| T12 | Chromium: first 30 cards after navigation; one "Load next" at 600 rows | ≤ 5 s; ≤ 3 s | ≤ 7 s; ≤ 5 s |

**How to read T3 to T6.** These bounds reflect F2: every request verifies the whole generation. If they fail, the failure is a **product performance finding** for Friday, and the threshold is not to be lowered by the test author (D4).

### 2.5 STOP conditions (abort the run and mark BLOCKED, or FAIL when product-caused)

| Resource | STOP when |
| --- | --- |
| Wall time | a single test exceeds 10 min (M functional) or 30 min (workload); the whole C.4 job exceeds 75 min Linux / 90 min Windows |
| Single request | no complete response within 60 s (FAIL for that request) |
| Memory | server or builder RSS above 1.5 GiB |
| Disk | C.4 temp directory above 2 GiB; any generation file above 256 MiB |
| Parallelism | more than 16 reader threads, 64 concurrent connections (256 in diagnostic DX-01 only), 2 browser pages, or 16 generations per store |
| Store limits | 64 events or 16 generations per C schedule (far below 4,096 and 128) |

---

## 3. Acceptance matrix

**Column key:**

- **Type:** M = mandatory gate; D = diagnostic.
- **OS:** L = Linux; W = Windows; both if not stated.
- **Evidence:** the JSON gate record (test IDs and outcomes) always applies, plus the items listed.
- **Status policy:** §1.1 applies.

### A. HTTP / Chromium against the real C.2 server

| ID | Type | Requirement | Setup | Action → expected | Fails when | OS | Evidence | Repro |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A-01 | M | GET/HEAD parity on every route | FX-UI, H-SWITCH | Each API route and each static path, with GET and with HEAD. HEAD has the same status, headers and Content-Length as GET, and an empty body. | Any mismatch or a body on HEAD | L, W | route table: status, length, header hash | R1 |
| A-02 | M | Security headers on every response | FX-UI | All 200, 400, 403, 404, 405, 409, 413, 414 and 503 responses produced by the server carry CSP, nosniff, `no-store`, DENY and `no-referrer` | Any missing header (stdlib-generated responses: see DX-02) | L, W | header matrix | R1 |
| A-03 | M | Complete, ordered, duplicate-free pagination | FX-UI | Walk catalog (`sort` name/category × query × category), categories and evidence at `limit` 1, 30 and 100. The union equals the expected set in generator order; the last `next_cursor` is null. A cursor reused with changed parameters gives 400 `bad_cursor`. | Gap, duplicate, wrong order, or a cursor accepted across parameters | L, W | page log: count, IDs hash | R1 |
| A-04 | M | Revision coherence | GEN-A | Every response's `catalog_revision` equals health. A mismatched `expected_revision` gives 409 `stale_revision`. A cursor from another revision gives 409 `stale_cursor`. | Any other outcome | L, W | revision log | R1 |
| A-05 | M | Error matrix 400/403/404/405/409/413/414/503 (about 70 vectors, listed in the test module) | FX-UI, FX-WORST, H-REAL empty | Each vector returns the exact status and `error.code`. The envelope is `{error:{code,message,request_id}}` with `request_id` matching `[0-9a-f]{16}` and unique. | Wrong status or code; extra keys; traceback; non-unique `request_id` | L, W | vector table | R1 |
| A-06 | M | Next-page URI boundary | Families whose query brings the next URI to exactly 2,048 / 2,049 bytes | Exactly 2,048 → 200 with a cursor; 2,049 → 414 `uri_too_long`, no partial body | Off-by-one, or 200 above the cap | L, W | lengths | R1 |
| A-07 | M | Response bound | FX-WORST | `limit=100` → 413 `response_too_large` (envelope < 1 KiB, HEAD identical). `limit=30` → 200 ≤ 262,144 B. Every A, B and C response ≤ T9. | Response larger than 256 KiB, or partial JSON | L, W | max Content-Length | R1 |
| A-08 | M | Read-only invariance | All A fixtures | SHA-256 and mtime of every generation file and `control.sqlite`, and the directory listing, are identical before and after each test module. No `-journal`, `-wal` or `-shm` files appear. | Any change | L, W | before/after manifests | R1 |
| A-09 | M | Static allow-list (Registry and fixture modes) | — | Every allowed path returns 200 with bytes equal to the file. Accepted B2-P13-01 aliases return the same bytes. Static path plus query → 400. Everything else → 404 (vectors in D-05). | Other bytes served | L, W | path → SHA table | R1 |
| A-10 | M | HTTP/1.1 keep-alive framing | FX-UI | 100 mixed requests, including errors, on one connection. Every response is parsed correctly. | Desynchronized framing or a hang | L, W | transcript hash | R1 |
| A-11 | M | Chromium core journeys | FX-UI | Load; Load next to the end (10 pages); search; category filter; sort; open detail; evidence continuation; Back; keyboard focus. No page or console errors, no `securitypolicyviolation`, only allow-listed URLs. | Any error or unexpected request | L, W | Playwright trace (on failure), request log, screenshots | R1 |
| A-12 | M | Chromium revision change and recovery | GEN-A → B | Publish B while A is shown and a family is selected. Selection gives 409; "Registry changed" appears; Reload; every card is tagged `·gB` and no `·gA` remains. | Any mixed tag, or no recovery | L, W | DOM tag census before and after, pin log | R2, R3 |
| A-13 | M | Chromium 503 and 413 states | H-REAL empty; FX-UI `family-00001` | 503: "unavailable" with no data and no fallback; it recovers after publication. 413: detail shows "too large", the list stays usable. | Fallback data, or a dead UI | L, W | DOM snapshots | R1 |
| A-14 | M | Chromium at scale (functional) | W-FAM-25K | First page, 20 × Load next (630 cards), search, category filter; card content matches the API | Wrong content, an error, or a STOP | L, W | trace, timings (B-08) | R1, R4 |
| A-15 | M | P12/M1/V1 compatibility | — | The W3.2 gate runs unchanged: 283 required tests (77 Chromium, 32 Windows-only), plus P12 JS 46/46, plus HTTP and fixture gates, at the C.4 HEAD | Any gate FAIL | L, W | gate JSON | — |

### B. Large Registry

| ID | Type | Requirement | Setup | Action → expected | Fails when | OS | Evidence | Repro |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B-01 | M | Generator exactness and determinism | W-FAM-25K ×2 | Two builds give the same revision and file SHA-256. Table counts equal §2.1 exactly; `record_counts` matches. | Any difference | L, W | workload JSON | R1 |
| B-02 | M | Build cost and size | W-FAM-25K | Record build time, file size, pages and builder RSS against T1 and T2 | Over an approved T | L, W | metrics JSON | R1 |
| B-03 | M | `pin()` cost | W-FAM-25K (H-SWITCH opening and verifying like `InventoryRegistry`); W-OBS-25K (H-REAL) | 30 timed pins each → T3 | Over an approved T3 | L, W | per-sample durations | R4 |
| B-04 | M | Route latency at scale | W-FAM-25K | Health; catalog first page (`limit` 30, 100); deepest page; search (all hits, rare, no hits); largest and smallest category; `sort=category`; categories pages; detail with 0 and 30 packages; evidence pages → T4 to T6 | Over an approved T | L, W | p50/p95/max per route | R4 |
| B-05 | M | Full walk | W-FAM-25K | 250 × `limit=100`: 25,000 unique IDs in order; max response, cursor and URI lengths recorded → T7, T9 | Gap, duplicate, over T | L, W | walk log | R1 |
| B-06 | M | Server memory | W-FAM-25K, during B-04, B-05 and C-02 at 8 readers | Peak RSS → T8 | Over T8 or STOP | L, W | RSS samples | R4 |
| B-07 | M | Real-store scale | W-OBS-25K | Ingest A; ingest B (1% changed); rollback to A₂. Record ingest time, generation and control sizes, pin p95, empty-catalog latency → T3, T10, T11. The catalog stays `items: []`. | Over T, or non-empty catalog | L, W | metrics JSON | R1, R4 |
| B-08 | M | Chromium scale timing | W-FAM-25K | Time to the first 30 cards; Load next at 30, 300 and 600 rows; JS heap (CDP `Performance.getMetrics`) → T12. STOP if one step takes more than 10 s. | Over T12 | L, W | trace, metrics | R4 |
| B-09 | D | UI growth curve | W-FAM-25K | Load next to 1,500 rows; per-step time vs rows (F8: all rows rebuilt on every render-key change) | — (informational) | L, W | curve CSV | R4 |
| B-10 | D | LEAN vs FULL comparison | both profiles | B-03 and B-04 on both, to separate verification cost from query cost | — | L | metrics | R4 |

### C. Concurrent publish / read

All C tests run the mixed-generation detector on every 200 response.

| ID | Type | Requirement | Setup | Action → expected | Fails when | OS | Evidence | Repro |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C-01 | M | A reader pinned to A survives publication of B | GEN-A/B on H-SWITCH; H-REAL (candidate-only) | Reader paused after pin (A); publish B; release. The response is entirely A; the next request is entirely B. | Any B data or B revision in the paused response | L, W | pin log, response hashes | R2 |
| C-02 | M | Simultaneous readers | GEN-A / B / A₂ / B₂ on H-SWITCH | 8 threads × 50 mixed requests. A publisher thread switches generation after every 25th completed request, using a barrier counter. Every response is internally single-generation, every revision is in the published set, there is no unplanned 5xx, and the pin count returns to 0. | Any mixed response, unknown revision, 5xx, or leaked pin | L, W | per-response (revision, tag set) | R2 |
| C-03 | M | Publication during catalog and category pagination | GEN-A → B | Walk pages; publish B after page k. Page k+1 with an A cursor → 409 `stale_cursor`. A categories page with `expected_revision` A → 409. Restart → B only. | 200 with A cursor after publication, or a mixed page | L, W | page log | R2 |
| C-04 | M | Publication during detail and evidence | GEN-A → B, family with 100 evidence | detail(A); publish B; evidence continuation with an A cursor → 409; detail with `expected_revision` A → 409 `stale_revision` | Any 200 carrying A data under B, or mixed data | L, W | request log | R2 |
| C-05 | M | A → B → A₂ | H-SWITCH (rebuild of A's content as A₂); H-REAL (`rollback`) | Revision A₂ ≠ A. A cursors and `expected_revision` A → 409 under A₂. Chromium: "Registry changed", then Reload recovers to A₂. | A revision accepted under A₂ | L, W | revisions, DOM census | R2, R3 |
| C-06 | M | Stale cursor recovery in the UI | GEN-A → B, FX-UI-sized | Load next after publication → stale state; Reload restarts from page 1 with B tags only | Mixed list, or no recovery | L, W | trace, DOM census | R3 |
| C-07 | M | Publication failure leaves A serving | H-REAL; fault at each of `after_build`, `before_seal`, `after_seal`, `before_pointer_commit`, `after_pointer_commit` | 4 readers loop while `ingest` raises at each phase. Before the pointer commit, readers see only A, with no 5xx. `after_pointer_commit` → B. `recover()` reports aborted and pending entries. | B visible before the commit; 5xx; A lost | L, W | fault phase → observed revisions | R2 |
| C-08 | M | Process-crash recovery (not power loss) | H-REAL; publisher in a child process killed at each phase; server in the test process | Readers unaffected (A) during and after the kill. A fresh-process `recover()` gives the expected report; retrying the operation publishes B. | Reader error or wrong active generation | L, W | child exit codes, `recover()` JSON | R5 |
| C-09 | M | Active generation unavailable | H-REAL with A active; delete the active file between requests | Requests already pinned complete with A. Subsequent requests → 503 `catalog_unavailable` with no fallback to any earlier generation. Publishing B → 200. | Any 200 after deletion before B; a fallback | L (W: delete of an open file can fail, recorded as such) | status sequence | R2 |
| C-10 | M | Active generation corrupted | H-REAL; flip one byte in the active file between requests | → 503 (digest mismatch) on the next pin; never a partial 200; no fallback | 200 or partial JSON | L, W | status sequence | R2 |
| C-11 | M | Control-database contention bound | H-REAL; a test thread holds `BEGIN IMMEDIATE` on `control.sqlite` | Readers either succeed or return 503 within the 5 s busy timeout + 1 s; nothing hangs | Hang longer than 6 s | L, W | latency per request | R2 |
| C-12 | D | Retention boundaries | H-REAL, small batches | Publish up to the generation limit; the next publish → `GenerationError`; readers are unaffected | — | L | event counts | R1 |

**Not covered:** power-loss durability, cross-account and same-account adversaries. These remain HOLD, and no C test may be cited for them.

### D. Privacy / security: synthetic canaries only, no real library

**Canaries.** Each is a unique token `C4CANARY-<field>-<n>`. They are placed in:

- `provenance.local_ref_id`, `evidence.local_ref_id`;
- `file_candidate.relative_path` and `suffix`, `package_candidate`;
- `candidate_id`, `root_id`, `generation_id`, `built_at`;
- the store directory name and the generation file name;
- the batch `source_id` and `operation_id`.

**Scanned surfaces:**

- every response body and header (all routes and errors);
- server stdout and stderr;
- Chromium DOM text, console and network bodies.

| ID | Type | Requirement | Setup | Action → expected | Fails when | OS | Evidence | Repro |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| D-01 | M | No hidden field reaches any response | FX-CAN, W-FAM-25K canary variant | Run A-01, A-03, A-05 and C-02 traffic; scan every byte for canaries, the temp root and the user profile path | Any hit | L, W | scan report (hit count = 0, bytes scanned) | R1 |
| D-02 | M | Candidate-only data never exposed | H-REAL with canary candidates | catalog and categories are empty; detail of any canary-derived ID → 404; `sources` is always `[]` | Any candidate field in output | L, W | responses | R1 |
| D-03 | M | Exposed free text cannot carry absolute paths | `build_registry` inputs | `C:\…`, `c:/…`, `\\host\share`, `/abs/…`, and a path after `(`, `=` or `:` in display name, description, claim, limitations, version label or claim value → `RegistryError`. Relative path-like text is accepted and exposed (D9). | An absolute path is accepted | L, W | vector table | R1 |
| D-04 | M | Error bodies are fixed strings | A-05 vectors | Each `message` belongs to the fixed message set. No SQL, path, exception text, or revision of another generation. | Any other content | L, W | message census | R1 |
| D-05 | M | Encoded routes, traversal and unsupported resources | Registry and fixture modes | About 45 vectors: `..` and `%2e%2e`, `%252e`, `%5c` and `\`, `%2f`, `%00`, overlong `%c0%ae`, `;param`, trailing `/` and `.`, case variants, `//host/…`, `/api/v1/tools/x/sources/y/preview` in Registry mode, `/fixtures/…`, `read_api.py`, `.git/config`. All → 404 or 400; no response body contains bytes of any non-allow-listed repository file (checked against their SHA-256 and distinctive substrings). | Any non-allow-listed bytes | L, W | vector table | R1 |
| D-06 | M | Host / Origin restriction | FX-UI | Allowed: exact `Host` (any case), with no `Origin` or the matching `Origin`. Denied with 403 `host_denied` / `origin_denied` JSON on API, static and 405 paths: missing or empty Host, other port, `0.0.0.0`, `[::1]`, `localhost.`, other host; Origin `null`, `https://…`, other port, trailing `/`. | Any denied variant served | L, W | matrix | R1 |
| D-07 | M | Non-mutating behaviour | FX-UI, H-REAL | POST, PUT, PATCH, DELETE, OPTIONS on every route → 405. A body (Content-Length > 0, chunked) → 413 / 400. A-08 invariance holds. Other methods: see DX-02. | Any 2xx, or a state change | L, W | matrix plus manifests | R1 |
| D-08 | M | Loopback only | any | `getsockname()` is 127.0.0.1. A connection to the runner's non-loopback IPv4 is refused. If there is no non-loopback interface, the check is BLOCKED. | Bound or reachable off loopback | L, W | socket info | R1 |
| D-09 | M | No request or content logging | FX-CAN | stdout and stderr are empty for normal traffic. During induced client resets (B2-C2-02 pattern), stderr may contain only stdlib socket tracebacks, with no canary or path from the data. | Canary or path in the logs | L, W | captured streams | R2 |
| D-10 | M | Browser exposure | FX-CAN, Chromium | DOM text, console and network bodies contain no canary; only allow-listed URLs are requested | Any hit | L, W | trace, scan | R1 |

### E. B10 reliability: W3.2-A1-01 (P3, DEFERRED), diagnostics only

**Constraints for area E:**

- B10, its assertions, retries and quarantine status are **not touched**.
- Diagnostics live outside `tests/` (`tools/c4/diagnostics/`), so they are not in the inventory and not in the gate.
- Each run captures:
  - the server pin log `(route, store mode, revision, t)`;
  - a Playwright trace (zip);
  - DOM snapshots of `#catalog-state`, `#category-state`, `#registry-status` and `#catalog-list`;
  - controller state through the page's existing `#registry-status` text.

| ID | Type | Scenario | Expected per product contract | Classification evidence | OS | Repro |
| --- | --- | --- | --- | --- | --- | --- |
| E-01 | D | Instrumented replica of the B10 flow (open → switch to `other` → select "Tool 001"), 200 repetitions, unmodified readiness wait | Either the flow passes, or the failure signature appears (row detached, click timeout) | Timelines of every failure: was categories pinned after the switch? | L, W | R4 |
| E-02 | D | Forced late categories: `page.route` holds `/api/v1/categories` until after the store switches to `other` | The catalog (A) is marked stale with `revision_mismatch`; rows are removed; "Registry changed" is shown. This is the never-mix contract. | If E-02's DOM, pin-log and trace signature equals E-01's failures → **test readiness problem** | L, W | R3 |
| E-03 | D | Forced late catalog: hold `/api/v1/catalog` until after the switch | Categories are marked stale; the catalog renders B; the click gives detail 200, not 409 | Shows the alternative ordering and its signature | L, W | R3 |
| E-04 | D | Valid readiness: wait for both catalog and categories responses pinned to A (pin log) with the UI ready, then switch and click; 200 repetitions | 409 `stale_revision`, then "Registry changed", then Reload → 5 families | **Any** failure here, after valid readiness → **product revision-handling defect candidate**, escalated | L, W | R2, R3, R4 |
| E-05 | D | Reload after E-02 | Consistent B state, no A tags | Reload failure → product defect candidate | L, W | R3 |

**Decision rule** (reported to Friday; no fix is authorized here):

- E-02 reproduces the E-01 signature and E-04 has 0 failures in 200 runs per OS → **readiness problem in B10**.
- Any E-04 or E-05 failure → **product defect candidate**.
- Neither → unresolved; keep the P3 finding open.

### Diagnostic experiments outside the gate (DX)

| ID | Purpose | Action | Expected / recorded | OS |
| --- | --- | --- | --- | --- |
| DX-01 | Connection and thread bound (F6) | Open 16, 64, then 256 idle TCP connections, each sending a partial request line; probe `/api/v1/health` | Record probe latency, thread count and RSS. STOP at 256 or RSS above 1.5 GiB. There is no product requirement yet (D6). | L, W |
| DX-02 | Stdlib-generated responses (F6) | Request line over 65,536 bytes, 101 headers, TRACE, CONNECT, PROPFIND, a malformed request line, absolute-form target (`GET http://127.0.0.1:p/registry.html`) | Record status, body type and headers (expected: stdlib HTML without CSP). Contract decision: D7, D8. | L, W |
| DX-03 | Slow client | Read a 200 KiB response at 1 KiB/s | Pin held time recorded (pins are released after the write) | L |

---

## 4. Risks

| ID | Risk | Effect | Mitigation in this plan |
| --- | --- | --- | --- |
| R1 | Per-request full verification (F2) grows with size | T3 to T6 likely to fail at 25,000 families | Measured honestly (B-03, B-10). A fail goes to Friday as a product finding; thresholds are not relaxed (D4). |
| R2 | The real store cannot publish families (F1) | C tests on catalog content need a harness | H-SWITCH is labelled; real-store C tests (C-01 and C-07 to C-11) use candidate-only data; D1 |
| R3 | A valid `limit=100` request can return 413 (F5) | The client sees an error for valid input | A-07 asserts the current contract; D5 |
| R4 | Unbounded threads and no idle timeout (F6) | Local denial of service | DX-01; D6 |
| R5 | UI rebuilds all rows on every render-key change (F8) | Quadratic cost at scale | B-08 (T12), B-09 curve |
| R6 | CI runner variance (private-repo hosted runners) | Unstable thresholds | Hardware recorded; p95 over 30 samples; thresholds per OS; re-baselining needs approval |
| R7 | Windows file semantics (open handles block delete or overwrite) | C-09 and C-10 behave differently | Per-OS expected outcome recorded; no silent skip |
| R8 | B10 intermittency during C.4 CI | Red runs | Area E; no retry policy |
| R9 | Job time (current jobs 30 / 40 min) | C.4 cannot run inside existing jobs | A separate dispatch-only workflow for the B workload (D10) |

---

## 5. Prerequisites

1. Friday decisions D1 to D13.
2. Approval of thresholds T1 to T12 and the STOP table, or replacements for them.
3. Authorization of the implementation write-set (§6) and of the CI minutes for two OS × (fast C.4 + workload job).
4. Unchanged pins: Python 3.13, Playwright 1.56.0 / Chromium 141, `windows-2022`, `ubuntu-24.04`, Node 22.
5. Inventory v3 review: every M test in `tests/` becomes required. Diagnostics and the workload runner stay outside discovery.

## 6. Implementation write-set (proposed for a later, separate authorization; nothing created now)

| Path | Content |
| --- | --- |
| `tests/toolvault_c4_support.py` | Not a test module. Generators (FX-*, GEN-*, W-*), H-SWITCH, mixed-generation detector, canary scanner, pin log, manifest snapshots. |
| `tests/test_toolvault_c4_http.py` | A-01 to A-10, D-01 to D-09 (HTTP part) |
| `tests/test_toolvault_c4_browser.py` | A-11 to A-13, C-05 and C-06 UI parts, D-10 |
| `tests/test_toolvault_c4_concurrency.py` | C-01 to C-11 |
| `tools/c4/toolvault_c4_workload.py` | B-01 to B-10 and A-14 runner; writes metrics JSON; compares against approved thresholds |
| `tools/ci/toolvault_c4_thresholds.v1.json` | Approved T1 to T12 and STOP limits (versioned like the inventory) |
| `tools/c4/diagnostics/*.py` | E-01 to E-05, DX-01 to DX-03 |
| `tools/ci/toolvault_required_tests.v3.json` | v2 + C.4 M tests. Gate default changes to v3, with the policy-test version assertions updated. |
| `.github/workflows/toolvault-ci.yml` | Branch trigger only |
| `.github/workflows/toolvault-c4-workload.yml` | `workflow_dispatch` only, read-only permissions, pinned actions, longer timeout, artifact upload |

**Out of the write-set:** all `toolvault/` product files, existing tests (including B10), fixtures and schema.

## 7. Unresolved decisions for Friday

| ID | Decision | Recommendation |
| --- | --- | --- |
| D1 | Publish/read with family data: the real store cannot publish families (F1) | Accept H-SWITCH (labelled harness over genuine Registry files) for content-level C tests, plus the real store for candidate-only atomicity and failure tests. A product extension is out of scope. |
| D2 | Unit of "25,000" | Primary unit: **25,000 `tool_family` rows** (W-FAM-25K). Also required: W-OBS-25K (25,000 observations, real store). Choose FULL (200,003 rows) or LEAN (75,005). |
| D3 | Thresholds T1 to T12 and the STOP table | Approve as proposed, or edit |
| D4 | If T3 to T6 fail because of per-request verification (F2) | Treat as a product performance finding (a separate task), not a test change |
| D5 | Valid `limit=100` page above 256 KiB → 413 (F5) | Keep as the accepted contract for C.4; review the product limits later |
| D6 | Connection and idle bounds (F6): mandatory requirement or diagnostic | Diagnostic now (DX-01); add a requirement only by product decision |
| D7 | Stdlib HTML responses without security headers (F6, DX-02) | Record; accept as out of contract for C.4 or schedule a product fix |
| D8 | Absolute-form request target handling (DX-02) | Specify the expected status before C.4 implementation |
| D9 | Relative path-like text in exposed free text is accepted (D-03) | Confirm as the documented privacy contract |
| D10 | CI layout: fast C.4 in the existing gate (inventory v3) plus the workload in a dispatch-only workflow | Approve |
| D11 | Memory measurement without new dependencies (`/proc`, `ctypes`) | Approve; psutil is not needed |
| D12 | B10 diagnostics in CI: 200 repetitions per OS, trace artifacts | Approve as diagnostic runs only, with no change to B10 |
| D13 | Runner hardware drift | Thresholds bind to the recorded runner class; re-baselining needs approval |

**STOP FOR FRIDAY REVIEW.**
