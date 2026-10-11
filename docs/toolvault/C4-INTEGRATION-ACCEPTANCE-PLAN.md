# ToolVault C.4 — Integration Acceptance Plan (C.4-D0.1, design only)

**Status:**

- DESIGN AMENDMENT / TAKE=0 / NOTHING EXECUTED.
- No product, test, workflow or schema change. No Registry, workload or CI run was produced for this document.
- STOP FOR FRIDAY REVIEW.

| Ref | Value |
| --- | --- |
| Product/CI baseline | `705020b2f090e4579eaa608542538298a654b1e5` (accepted W3.2 gate) |
| Amends | C.4-D0 `04817ec2801d3f2be9727ff5637cf1adb61dc97d` → C.4-D0.1 `60a95353b312dca7aa2f0efa744fa50eafb019e6` → **C.4-D0.1b** (this revision). The file is updated in place; there is no competing plan. |
| Review closed by this amendment | [C4-D0-A1 @ dc041ad](https://github.com/VladChok/maya-toolkit/blob/dc041ad8b122040ecaabe5e192936fd6142448bc/handoffs/toolvault-c4-d0-a1/C4-PLAN-INDEPENDENT-REVIEW.md), findings 01–10 |

**Nature of the numbers in this document.** Every number is one of three kinds:

- read from source at `705020b`;
- arithmetic over the frozen recipes in §2 (labelled *computed*);
- a *proposed* limit awaiting Friday (§12).

Nothing here is a measured result.

## 0.1 Closure matrix (C4-D0-A1 → this document)

| Finding | Priority | Closed in |
| --- | --- | --- |
| A1-01: publication, crash and missing-active oracles | P1 | §3.2: C-07 / C-08 phase table, C-09, C-10, C-11; §6 C-11X |
| A1-02: aggregate C.4 acceptance | P1 | §7 (manifest, validator, same-HEAD rule); §1.1 |
| A1-03: workload recipes and expected outputs | P2 | §2 (FULL, LEAN, W-OBS, B, A₂, FX-*); §4 B-01 |
| A1-04: HTTP and Chromium oracles | P2 | §3.1: A-01 to A-15, vector tables V and S |
| A1-05: evidence classes, ABA, non-vacuous detector | P2 | §1.2, §1.4, §2.5, C-05 |
| A1-06: concurrency bounds, contention, read-only intervals | P2 | §3.2, A-08, §8 |
| A1-07: canary placement and scan boundaries | P2 | §3.3 (field map, scan classes, controls) |
| A1-08: metrics, thresholds, budgets | P2 | §5, §8, §12 |
| A1-09: B10 causality, bounded diagnostics | P2 | §6 (E-01 to E-05, decision rule, DX) |
| A1-10: inventory v3 write-set | P2 | §10 |

**C.4-D0.1b narrow corrections.** Friday's correction request; no other D0.1 decision changes.

| Item | Correction | Where |
| --- | --- | --- |
| 1 (P1) | The A-06 recipe in D0.1 could not reach 2,048/2,049 bytes: at most 422 B incoming and 656 B next. FX-URI had too few matches for a nonterminal replacement cursor. Replaced with a frozen recipe whose arithmetic reaches the exact boundary, and FX-URI now has 130 matches. | §2.6 FX-URI, §3.1 A-06 recipe, Table V rows 64–66, §3.4 |
| 2 | Every grouped vector row is split into stable executable subcase IDs. Logical and executed counts are stated. The validator requires every subcase. | Table V, §3.4, §7 |
| 3 | FX-WORST IDs, categories and payload frozen by formula; byte sizes computed. | §2.6 FX-WORST |
| 4 | Cross-check: unchanged items listed. | §3.5 |

---

## 0. Source facts at `705020b` (corrected)

| # | Fact | Consequence |
| --- | --- | --- |
| F1 | Neither supported publication path creates families. Both `GenerationStore.ingest` and `rollback` project through `to_registry_records`, which emits only `provenance` and FILE `file_candidate` rows. Family, package, evidence, claim and package-candidate tables come only from direct `build_registry`. | Family content requires the H-SWITCH harness. The real store (H-REAL) yields only candidate-only, empty catalogs (§1.2). |
| F2 | An **H-REAL** `pin()` runs five steps: <br>1. control schema, integrity, foreign-key and ledger checks inside a read transaction; <br>2. `_verify_file`, which re-validates the stored batch JSON; <br>3. hashes the generation file twice; <br>4. opens a verified `InventoryRegistry` (integrity, foreign keys, full revision recomputation); <br>5. counts every table. <br>An **H-SWITCH** pin (test harness) performs only the `InventoryRegistry` verification. Static routes and every rejection before routing (414, 403, 400, 404 on unknown parameter or route) do not pin. | Per-request cost grows with generation size: risk R1. T3 is split into T3-F (H-SWITCH) and T3-R (H-REAL). |
| F3 | `MAX_ROWS` is 25,000 **per input collection** in `build_registry`. `MAX_OBSERVATIONS` is 25,000 per intake batch, with a 32 MiB canonical envelope cap and strict path, identity and ancestor rules. Derived `family_category` rows may exceed 25,000. | The unit is named per workload (§2). |
| F4 | Catalog, categories and evidence use `count` plus `LIMIT/OFFSET`. Search is `instr()` over `search_key` = casefold of name, description and category IDs. | Deep pages and search are hypothesised hot spots, not proven worst cases. |
| F5 | The 262,144-byte cap (`MAX_RESPONSE`) applies to **serialized JSON bodies produced by `_send`**. Serialization happens before headers, so overflow gives a complete 413 `response_too_large` envelope. It does not apply to headers, static files or stdlib output. | T9 is this existing product limit, not a calibration. FX-WORST is a frozen payload (§2.6); no "N items fit" claim is derived from estimates. |
| F6 | `ThreadingHTTPServer`: one daemon thread per connection, no connection cap, no idle timeout. The stdlib parser handles these cases itself, bypassing the application's JSON and security headers: <br>• request line above 65,536 bytes; <br>• more than 100 **physical** header lines, counting the terminating blank line; <br>• unknown method (501); <br>• malformed request line. <br>An absolute-form target (`GET http://127.0.0.1:p/registry.html`) is **not** a stdlib error: `urlsplit` uses its path. | Diagnostics DX-01 and DX-02; decisions D6 to D8. |
| F7 | `_check_request` order: <br>1. `len(self.path) > 2048` → 414; <br>2. Host not in {`127.0.0.1:p`, `localhost:p`} (lower-cased) → 403 `host_denied`; <br>3. Origin present and ≠ `http://<host>` (lower-cased) → 403 `origin_denied`; <br>4. non-empty Transfer-Encoding → 400 `body_denied` (an empty value is falsy and passes); <br>5. Content-Length not ASCII decimal → 400; <br>6. Content-Length > 0 → 413 `body_denied`. <br>This runs only for implemented methods (GET, HEAD, POST, PUT, PATCH, DELETE, OPTIONS). The request body is **not drained**. | A-05 precedence, D-06, D-07, A-10. |
| F8 | The UI requests pages of 30 (`pageLimit`, `evidenceLimit`), up to 1,000 pages. Detail shows 20 inline evidence items (`MAX_INLINE_EVIDENCE`), separate from the continuation limit of 30. `renderCatalog` rebuilds every row whenever its render key changes. Startup loads catalog and categories independently, and `reconcile()` marks a stream stale when the revisions differ. | B-08, B-09, area E. |
| F9 | Hard ledger capacities: 128 generation rows and 4,096 events; there is no automatic eviction. Readers use the SQLite `busy_timeout` of 5 s, which is not an HTTP deadline. One publication adds 4 events, except the first, which adds 3 (no RETIRED event). | C-12, C-11, §8 budgets. |

---

## 1. Common rules

### 1.1 Outcome policy

| Status | Mandatory (`M`) | Diagnostic (`D`) |
| --- | --- | --- |
| **PASS** | Executed in GitHub Actions at the exact implementation HEAD, on every OS required by the manifest (§7). Every assertion holds, evidence is archived and recorded in the aggregate manifest. A performance cell is PASS only against an **APPROVED** threshold version. | Executed as specified and archived. Informational; never counts toward acceptance. |
| **MEASURED / PENDING-APPROVAL** | A performance cell measured against a PROPOSED threshold. The functional assertions may PASS. **The aggregate cannot be ACCEPT.** | — |
| **FAIL** | Any false assertion; any FAIL, ERROR, XFAIL or XPASS; an unauthorized SKIP (W3.2 gate); an approved threshold exceeded; a product-caused STOP. | Recorded; escalated if it indicates a product defect. |
| **BLOCKED** | Demonstrated infrastructure shortage, or a missing prerequisite (Chromium, memory API, non-loopback interface, approval). Never reported as PASS; never replaced by an older run. | Same. |
| **NOT RUN** | Not allowed for any manifest-listed M scenario. Aggregate = NOT COMPLETE. | Default until authorized. |

**Further rules:**

- Unknown attribution of a failure is reported as such and never yields PASS.
- No retries, sleeps-as-synchronization, quarantine, outlier deletion, smaller samples, a LEAN substitution or a widened threshold may be used to obtain PASS.
- Approved numbers are never revised after poor results; a performance failure goes to Friday.

### 1.2 Evidence classes (every C, UI and B case is labelled)

| Class | What it is | What it proves | What it cannot prove |
| --- | --- | --- | --- |
| **H-SWITCH** | Test-only store over genuine `build_registry` files. A lock is held **only** to capture the currently selected immutable file path. `pin()` then opens its own verified `InventoryRegistry` outside the lock and records `(req_seq, gen_name, revision, t_enter, t_acquired, t_released)` in a monotonic ledger. `switch(name)` swaps the selected path under the lock and returns an acknowledgement. In-flight readers keep their own Registry. | Registry projection, HTTP and UI behaviour, cursors, pagination and family content under test-controlled selection | Real-store publication, control ledger, verification cost of the real pin |
| **H-REAL** | Real `GenerationStore.create()` (directory `toolvault-private-[a-z0-9_]+`, `gen-<uuid>.sqlite`). Candidate-only generations (F1). Test-side wrapper object (no product change): delegates `pin()` and records the same ledger. | Supported publication, verification, pointer epochs, fault and crash boundaries, `recover()` ledger, fail-closed reads, request lifetime | Non-empty catalogs, catalog cursors, successful family detail or evidence, populated UI |

H-SWITCH results are never labelled real-store or production integration.

### 1.3 Reproduction strategies

| Code | Strategy |
| --- | --- |
| R1 | Frozen recipe (§2), deterministic. Same Python and SQLite build gives the same revision and file SHA-256 (H-SWITCH). H-REAL compares `content_sha256` and `input_receipt_sha256`; actual UUID identities are recorded. |
| R2 | Server-side barriers: a patched `Handler._send` (existing C.2 pattern) or ledger hooks, coordinated by a supervisor thread. Every wait has a deadline (10 s small fixture). Release happens in `finally`. No timing sleeps. |
| R3 | Playwright `page.route` interception **before dispatch**, released by a coordinator outside the routed callback. Unroute in `finally`. Routed timing is separate evidence: routing stalls requests and disables the HTTP cache. |
| R4 | Fixed sample count, sequential, recorded (§5). Measurements and diagnostics only. |
| R5 | Owned child process reaches a named phase, prints READY, and is killed by the parent (existing `CRASH_CHILD` pattern). A fresh process reopens the store. |

### 1.4 Mixed-generation detector (non-vacuous)

- **Applies to:** successful (200) Registry JSON routes carrying `catalog_revision`. It does not apply to static, HEAD or error bodies.
- **Expected value:** for each `(generation, route, parameters)`, the **exact expected JSON** computed from the recipe manifest (§2). This includes:
  - item IDs, order and cardinality;
  - every field and nested reference (category IDs, package and claim IDs, evidence IDs);
  - `next_cursor` presence;
  - the revision of that generation.
- **Comparison:** whole-document equality. Matching tags are not enough. An empty list or a missing tag where data is expected fails.
- **Tag-bearing JSON paths:**
  - `items[].display_name`, `items[].summary`;
  - `tool.display_name`, `tool.summary`;
  - `package_versions[].version_label`;
  - `evidence_summary[].claim`, `items[].claim` (evidence route);
  - `inventory.claims[].value`.

  IDs, enums, timestamps and fixed `unknown` / `not_observed` values carry no tag.
- **H-REAL** (empty projections): assert `items: []`, the revision equal to the pinned generation from the ledger, and the pointer epoch.
- **Self-controls (fast suite, §10):** the detector must reject all four of:
  1. a page mixing A and B items;
  2. a page with one tag removed;
  3. an empty list where A data is expected;
  4. a correct body with B's revision.

### 1.5 OS applicability (no new silent skips)

Inventory v2 allows exactly 32 Linux-only skips (the Windows-only tests) and **zero** Windows skips. C.4 adds no test that skips on either OS.

OS-specific behaviour is expressed as **subcases that both execute assertions**. Example: C-09b expects Windows to deny deletion of a pinned file (§3.2).

Checks that can be BLOCKED (memory APIs, non-loopback interface) live in the workload runner (§4), which has an explicit BLOCKED state.

---

## 2. Frozen workload and fixture recipes

### Common notation

- **Index:** `i` = family index; `k` = package / evidence / candidate index.
- **Zero-padding:** five digits (`family-00042`).
- **Generation tag:** `[gA]` or `[gB]`, ASCII, 5 characters, placed inside the length bounds. A₂ and B₂ reuse the content of A and B, including tags (§2.5).

### 2.1 FULL: the mandatory primary unit is **25,000 `tool_family` rows**

**Build call:** `build_registry(path, records, generation_id="c4-full-a", root_id="c4h-root", built_at="c4h-built")`.

| Collection | Rows A | Exact rule |
| --- | ---: | --- |
| `provenance` | 3 | `prov-c4-fam`, `prov-c4-pkg`, `prov-c4-cand`. All `origin_kind=manual_record`, `trust_level=UNKNOWN`, `observed_at=UNKNOWN`. `local_ref_id` = `c4h-provref-fam` / `-pkg` / `-cand` (hidden). |
| `tool_families` | 25,000 | See the family-field table below. |
| ↳ `family_category` (derived) | 49,999 *computed* | 8,333 × (1+2+3) + 1. Category usage: 199 categories × 250 families, `cat-001` × 249. |
| `tool_packages` | 25,000 | `pkg-00000…00029` → `family-00000` (30); `pkg-00030…00060` → `family-00001` (31); `pkg-(00061+m)` → `family-(00002+m)` for m = 0…24,938 (families 2…24,940, one each). `version_label=f"1.{k%10}.0 [gA]"`. `source_kind` cycles PURCHASED / OWN / EXTERNAL / UNKNOWN by `k%4`. `license_status` cycles cleared / restricted / unknown by `k%3`. `provenance_id=prov-c4-pkg`. |
| `evidence` | 25,000 | `ev-00000…00099` → `family-00002` (100); `ev-00100…00120` → `family-00003` (21); `ev-(00121+m)` → `family-(00004+m)` for m = 0…24,878 (families 4…24,882). `subject_type=family`; `grade = GRADE_ORDER[k%5]`; `claim=f"Synthetic evidence {k:05d} [gA]"`; `local_ref_id=c4h-evref`; `limitations=["Synthetic only [gA]"]`; `recorded_at="2026-03-01"`, so the order is by `evidence_id`; `provenance_id=prov-c4-fam`. |
| `claims` | 25,000 | `clm-(i)` → family `i`; `field=c4_note`; `value=f"Reported note {i:05d} [gA]"`; `claim_class=REPORTED`; `evidence_id=null`; `provenance_id=prov-c4-fam`. |
| `file_candidates` | 25,000 | `cand-(k)`, `root_id=c4h-root`, `relative_path=f"lib/d{k%250:03d}/c4h-path-{k:05d}.py"`, `size_bytes=1000+k`, `mtime_ns=1_700_000_000_000_000_000+k`, `suffix=".py"`, `inventory_status=DISCOVERED`, `provenance_id=prov-c4-cand`. |
| `package_candidates` | 25,000 | `(pkg-k, cand-k, MANUAL_REVIEW, evidence_id=null)` |
| `registry_meta` | 1 | Singleton, asserted separately. `record_counts` covers the eight data tables only. |
| **Total database rows** | **200,003** *computed* | |

**Family fields** (`tool_families`, `family_id=family-(i)`):

| Field | Rule |
| --- | --- |
| `display_name` | `f"Tool {i:05d} {W} [gA]"`, where `W` = `"Сцена"` if `i%50==0`, `"道具"` if `i%50==25`, else `DOM[i%7].capitalize()`. `DOM = (rigging, animation, modeling, shading, lighting, pipeline, utility)`. Maximum 25 characters. |
| `description` | Length `L = 40 + (i·37 mod 121)` (40…160 characters). `base = f"Synthetic {i:05d} {DOM[i%7]}"`, plus `" c4rare"` when `i%5000==4999`, plus `" [gA] "`. Then `description = (base + "lorem ipsum dolor sit amet consectetur adipiscing elit " × 4)[:L]`. |
| `category_ids` | `cat-((i+j) mod 200)` for j = 0…(i mod 3); 3-digit padded, ordinal = j |
| `inventory_status` | `(UNKNOWN, DISCOVERED, BLOCKED, METADATA_RECORDED)[i%4]` |
| `verification_status` | `(UNKNOWN, REPORTED, STATIC_CHECKED)[i%3]`. No VERIFIED: that would require RUNTIME_RESULT and verified_runtime evidence. |
| `provenance_id` | `prov-c4-fam` |

Every input collection is ≤ `MAX_ROWS`. Every ID is ASCII and ≤ 64 characters. References are valid under `_prepare`.

**Computed oracle facts (FULL A):**

| Fact | Value |
| --- | --- |
| Name order | `name.casefold()` then `family_id`, which equals index order because of the `Tool ddddd` prefix |
| Category sort | First category (`cat-(i mod 200)`), then name, then ID |
| Search `synthetic` | 25,000 hits |
| Search `c4rare` | 5 hits: families 4,999, 9,999, 14,999, 19,999 and 24,999 |
| Search `zzc4nohit` | 0 hits |
| Largest category | `cat-000` (250), the lowest ID among the 199 tied categories |
| Smallest category | `cat-001` (249) |
| Families with 0 packages | 24,941…24,999 |
| Maximum catalog item | ≤ 569 B |
| `limit=100` page | ≤ 57,344 B, so every ordinary page fits T9 |
| Maximum cursor length | 230 characters |

### 2.2 FULL B (for C-02F and publication cases): **198,489 rows** *computed*

B differs from A in four ways:

1. **Removed:** families 24,750…24,999, with all their category, claim, evidence and package rows and the `package_candidate` links of those packages. Candidates are retained (unassigned).
2. **Renamed:** for the 1,250 survivors `i = 19k+3` (k = 0…1,249; maximum 23,734), `W` becomes `renamed`.
3. **Tag:** `[gA]` → `[gB]` everywhere.
4. **Generation ID:** `generation_id=c4-full-b`.

| Table | B rows |
| --- | ---: |
| `tool_family` | 24,750 |
| `family_category` | 49,500 |
| `tool_package` | 24,809 |
| `evidence` | 24,867 |
| `claim` | 24,750 |
| `file_candidate` | 25,000 |
| `package_candidate` | 24,809 |
| `provenance` | 3 |
| `registry_meta` | 1 |

The boundary families 0…3 are retained.

### 2.3 LEAN (diagnostic only): **75,005 rows** *computed*

| Table | Rows |
| --- | --- |
| `tool_family` | 25,000 (as FULL) |
| `family_category` | 49,999 |
| `tool_package` | 1 (`pkg-00000` → `family-00000`) |
| `evidence` | 1 (`ev-00000` → `family-00000`) |
| `claim` | 1 (`clm-00000`) |
| `file_candidate` | 1 |
| `package_candidate` | **0** |
| `provenance` | 1 (`prov-c4-fam`; all rows reference it) |
| `registry_meta` | 1 |

### 2.4 W-OBS-25K (mandatory): **25,000 intake observations**, real store

**Batch:**

| Field | Value |
| --- | --- |
| `source_id` | `c4h-obs-source` |
| `root_id` | `c4h-obs-root` |
| `operation_id` | `c4h-obs-op-a` |
| `expected_parent_id` | `None` |
| `producer_kind` | `SYNTHETIC_FIXTURE` |
| `policy_version` | `synthetic-v1` |
| `generation_provenance_id` | `prov-gen` |

**Provenance:**

| ID | Scope | `local_ref_id` | `observed_at` |
| --- | --- | --- | --- |
| `prov-gen` | GENERATION | `c4h-obsref-gen` | `UNKNOWN` |
| `prov-src` | SOURCE | `c4h-obsref-src` | `2026-10-01T00:00:00Z` |

Both use `manual_record` and `UNKNOWN` trust.

**Observations:**

| Kind | Path | Ordinal | Size |
| --- | --- | --- | --- |
| DIRECTORY (j = 0…249) | `d{j:03d}` | `100·j` | 0 |
| FILE (m = 0…98) | `d{j:03d}/f{m:02d}.py` | `100·j + 1 + m` | `1000 + ordinal` |

- The ordinals are contiguous 0…24,999.
- `observation_id=f"obs-{ordinal:05d}"`.
- One volume: `volume_serial=0xC4`.
- `file_id=f"{ordinal+1:032x}"` (non-zero).
- `mtime_ticks = FILETIME_UNIX_EPOCH + 10_000_000·(1_700_000_000 + ordinal)`.
- `source_provenance_id=prov-src`.
- Paths are NFC and every ancestor is present.
- Canonical envelope: about 5.5 MB *estimated*, below the 32 MiB cap. `validate_batch` is the authority.

**Registry projection:** 24,750 candidates + 2 provenance + 1 metadata = **24,753 rows**. Every family-bearing table is empty.

**Publication sequence:**

1. **B:** `operation_id=c4h-obs-op-b`, `expected_parent_id=<A generation_id>`. The files with `m==0` (250 files, 1%) get `size+1`. This is not a content no-op.
2. **A₂:** `rollback(A, "c4h-obs-op-a2", expected_parent_id=<B id>)`. Its `content_sha256` must equal A's, with a new `generation_id`, a new revision and epoch 3.

### 2.5 ABA identity

- **H-SWITCH:** A₂ is built from the **exact A records** under `generation_id=c4-full-a2`. The revision differs because `generation_id` is hashed into `_revision`. The content (and tags) are identical to A. Identity is asserted through the revision and generation; semantic equality through the detector oracle for A.
- **H-REAL:** A₂ comes from `rollback`, as in §2.4.

### 2.6 Small fixtures (fast suite)

| ID | Recipe (built with `build_registry`; tags as above) |
| --- | --- |
| FX-UI | 300 families `fam-000…299` and 12 categories. `fam-000` has 30 packages (detail 200). `fam-001` has 31 packages (detail 413). `fam-002` has 100 evidence items, 0 packages (detail 200: 20 inline + 80 continuation). Unicode tie set: `fam-010…013` named `Éclair`, `éclair`, `Eclair`, `ÉCLAIR`, so the casefold ties are ordered by `family_id`. Package IDs are unique per family (`pkg-<fam>-nn`); the existing helper's restart at 0 is not reused. |
| FX-BOUND | `fb-pkg30` (30 packages), `fb-pkg31` (31), `fb-clm30` (30 family claims), `fb-clm31` (31), `fb-ev21` (21 evidence: 20 + 1). Independent IDs. |
| FX-WORST | **Catalog families (120):** `family_id = "w-" + "x"×59 + f"{n:03d}"` for n = 0…119 (64 characters, `[A-Za-z0-9_-]`, unique). `display_name = "😀"×115 + " [gA]"` (120 code points). `description = "😀"×507 + " [gA]"` (512 code points). `category_ids` = `"k" + f"{c:02d}" + "y"×61` for c = 0…31 (32 IDs of 64 characters, ordinals 0…31). Status UNKNOWN / UNKNOWN; no packages, evidence or claims; `provenance_id=prov-c4-worst`. **Evidence family:** `"wev-" + "e"×60` (64 characters), `display_name = "😀"×115 + " [gE]"`, one category `k00…`; 100 evidence `wev-ev-000…099`, each with 8 limitations of `"L"×512`, `claim="Worst evidence [gE]"`, `recorded_at="2026-03-01"`. It sorts after every `w-x…` ID (`'-' < 'e'`), so it is outside the first 100 catalog items. **Computed body sizes** (independent JSON serialization of the frozen items; revision placeholder of 64 hex characters): catalog `limit=100` = **494,541 B** > 262,144 → 413 `response_too_large`; catalog `limit=30` = **148,600 B** → 200. Evidence `limit=100` > 400,000 B (8 × 512 × 100 limitation bytes alone) → 413; evidence `limit=30` → 200. The test recomputes these from the built fixture before asserting. |
| FX-URI | **130 matching families** `fu-000…129` (`display_name=f"URI {n:03d} [gA]"`, so name order equals n). Each `description = Q + " [gA]"`, where **Q = "😀" × 128** (128 code points, the `query` maximum; UTF-8 4 bytes each). Each has the single category **`CU = "c4ucat" + "z"×58`** (64 characters). **10 decoys** `fu-d00…d09`, without Q, with category `cat-other`. The A-06 query (Q plus category `CU`) therefore matches exactly 130 families: nonterminal at cursor indexes 30 and 70, terminal at 120. |
| FX-CAN | FX-UI plus the hidden canaries of §3.3 and the public positive controls. |
| GEN-A / B / A₂ / B₂ (small) | FX-UI as A. B removes `fam-290…299`, renames `fam-1xx`, and swaps the tag. A₂ / B₂ are the same content as A / B under new generation IDs. |

---

## 3. Fast matrix: mandatory, small fixtures, both OSes, inventory v3

### 3.1 Area A: HTTP and Chromium

| ID | Class | Requirement → oracle | Fails when |
| --- | --- | --- | --- |
| A-01 | H-SWITCH FX-UI; H-REAL | **GET/HEAD parity** on a frozen generation, for every API route, every static path, and the 200 and every application-error row of V. Equal: status, Content-Type, security and cache headers, Content-Length. HEAD has 0 body bytes. `Date` is excluded. `request_id` is compared by shape and equal length, not value (HEAD pins and serializes the would-be body). | Any listed field differs, or a HEAD body is present |
| A-02 | as A-01 | **Application responses** (200, and every V row) carry CSP, `nosniff`, `no-store`, `DENY` and `no-referrer`. Stdlib responses are excluded (DX-02). | A header is missing on an application response |
| A-03 | H-SWITCH FX-UI | **Ordering and cursor binding.** Expected order is computed independently: <br>• name sort: `(name.casefold(), family_id)`; <br>• category sort: `(first_category.casefold(), name.casefold(), family_id)`; <br>• categories: binary `category_id`; <br>• evidence: `(recorded_at, evidence_id)`. <br>Walk at `limit` 1, 30 and 100 for name × category sort, each query, and each category: the exact set and order; terminal `next_cursor` null. Cursor signatures bind catalog to (route, query, category, sort) — not limit; evidence to (route, family); categories to route. **Changing `limit` with a valid cursor → 200.** Changing a bound field → 400 `bad_cursor`. Same signature from another revision → 409 `stale_cursor`. | Any order, set, cursor or terminal deviation |
| A-04 | H-SWITCH GEN-A | **Revision coherence** on a stable generation: every successful API `catalog_revision` equals health. `expected_revision` is supported on categories, detail and evidence; on catalog and health it gives 400 `Unexpected parameter`. Precedence is as in V (P13 to P16). | Deviation |
| A-05 | per row | **Application error matrix:** every row of table V (§3.1.1) exact (status, code, message). Envelope keys exactly `{error:{code,message,request_id}}`; `request_id` matches `[0-9a-f]{16}`; all values distinct within the run (no universal claim). | Deviation, extra keys, traceback |
| A-06 | H-SWITCH FX-URI | **URI boundaries** (construction rule below the table) | Off-by-one, or 200 above a cap |
| A-07 | H-SWITCH FX-WORST, FX-BOUND | **JSON body cap and detail limits.** <br>• FX-WORST catalog `limit=100` → complete 413 `response_too_large`, envelope < 1 KiB, HEAD identical. <br>• `limit=30` → 200, body ≤ 262,144 B. <br>• FX-WORST evidence `limit=100` → 413. <br>• FX-BOUND: `pkg30` 200, `pkg31` 413 `detail_too_large` (package); `clm30` 200, `clm31` 413 (claim); `ev21` 200 with 20 inline and a continuation of 1. | Deviation, partial JSON |
| A-08 | all | **Read-only intervals.** A manifest of SHA-256, size and mtime of every generation file and `control.sqlite`, plus the store directory listing, is taken after setup and again at the end of each **read-only interval** (no publication, recovery or fault in it): identical. Publication, recovery and crash intervals are excluded and asserted by their own lifecycle checks (C-07, C-08). A hot control journal is allowed only between a crash and its recovery. | Change inside a read-only interval |
| A-09 | Registry and fixture modes | **Static allow-list:** every row of table S (§3.3.2) exact (status and permitted asset SHA-256). Empty `?` = no query → 200. Non-empty parsed parameters (`?v=1`, `?=`, `?&`) → 400. Once-decoded aliases → 200 with identical bytes. | Deviation |
| A-10 | H-SWITCH FX-UI | **Keep-alive framing:** one connection, 100 requests drawn only from bodyless GET and HEAD of 200 rows and the V rows marked ♻. Each response is parsed by Content-Length; connection close or EOF is recorded; the transcript order is exact. Rejected-body, unknown-method, `Expect: 100-continue` and duplicate Host or length are **not** in this transcript (A-10X, §6). | Framing desync, unexpected close or hang |
| A-11 | H-SWITCH FX-UI, Chromium | **Core journey** (steps listed below the table) | Any deviation |
| A-12 | H-SWITCH GEN-A→B | **Revision change and recovery** (steps listed below the table) | Any A identity after Reload; no 409; no recovery |
| A-13 | H-REAL (fresh); H-SWITCH FX-UI | **Error states.** <br>1. Fresh H-REAL: UI shows Registry unavailable (503) with no data. <br>2. After its first publication and an explicit Retry or Reload: a successful **empty** catalog. <br>3. H-SWITCH `fam-001`: the "exceeds the server display bound" detail state (exact text from `registry-app.js`); no fabricated package list; the list stays usable. | Data fabricated, or a dead UI |
| A-15 | — | **Compatibility:** the full gate at the implementation HEAD. Inventory v3 = all 283 v2 IDs (32 Windows-only, 77 original browser tests, 29 policy tests; semantics unchanged) + the approved C.4 fast IDs. Total = 283 + N; browser count = 77 + C.4 browser tests. JS 46/46, HTTP 24/24 and the fixtures gate also pass. | Any gate FAIL |

**A-06 frozen boundary recipe** (H-SWITCH FX-URI; analytic arithmetic, nothing executed)

*Source rules* (`read_api.py`):

- The incoming check rejects `len(self.path) > 2048` with "Request URI too long".
- After a page, `_next_catalog_target` keeps the incoming raw target. It replaces an existing `cursor` field in place, or appends `&cursor=<C>`. It then rejects `len(next_target) > 2048` or `len(next_query) > 2032` with **"Next page URI is too long"**.
- Parameters are decoded once by `parse_qs` and validated as usual: `query` ≤ 128 code points; `category` an ID; `sort` in {name, category}; `limit` ASCII decimal ≤ 9 digits, value 1…100. The cursor signature binds query, category and sort, **not limit**.
- Raw targets are sent over a raw socket so the client does not re-encode them.

*Frozen components:*

| Component | Exact bytes | Length |
| --- | --- | ---: |
| `P` | `/api/v1/catalog?` | 16 |
| `QF` | `%71%75%65%72%79=` + `%F0%9F%98%80`×128 (name `query` fully percent-encoded; value Q) | 15 + 1 + 1,536 = 1,552 |
| `CF` | `&category=` + every character of `CU` as `%XX` | 10 + 192 = 202 |
| `SF` | `&sort=%6E%61%6D%65` (`name`) | 18 |
| `L19` | `&limit=%30%30%30%30%300030` (`000000030`: 9 digits, the first 5 encoded) | 7 + 19 = 26 |
| `L18` | `&limit=%30%30%30%30%30030` (`00000030`: 8 digits, the first 5 encoded) | 7 + 18 = 25 |
| `L20` | `&limit=%30%30%30%30%30%3030` (`00000030`: 8 digits, the first 6 encoded) | 7 + 20 = 27 |
| `F(L)` | `P + QF + CF + SF + L` | 1,788 + len(L) |

So F(L19) = 1,814, F(L18) = 1,813, F(L20) = 1,815. Five fields (≤ 8). All decoded values are valid. The decoded `limit` is 30.

*Cursor source:*

- `C(i)` = base64url without padding of `json.dumps({"index":i,"revision":R,"signature":S}, sort_keys=True, separators=(",",":"))`. Here R is the FX-URI revision (64 hex) and S = SHA-256 hex of the catalog fields `{"route":"catalog","query":Q,"category":CU,"sort":"name"}`.
- *Computed:* the JSON is 169 bytes for a 2-digit index, giving **226 characters**; 170 bytes for a 3-digit index, giving **227 characters**.
- The test obtains C30 from the N1 response and C70 from a setup request with the same `query`, `category` and `sort` (any encoding), `cursor=C30` and `limit=40` (allowed: limit is not part of the signature). C120 comes from a walk at `limit=50` (0 → 50 → 100 → 120 via limit 20). Each is asserted byte-equal to the independent formula before use.

*Boundary oracle:*

| Subcase | Incoming target | Incoming length | Query length | Server page | Next target (computed) | Expected |
| --- | --- | ---: | ---: | --- | --- | --- |
| A06-N1 | F(L19) | 1,814 | 1,798 | items 0–29 of 130 | 1,814 + 8 + 226 = **2,048**; query 2,032 | **200**: exactly `fu-000…029`; `next_cursor` = C30 (226 characters) |
| A06-N2 | F(L20) | 1,815 | 1,799 | items 0–29 | 1,815 + 8 + 226 = **2,049**; query 2,033 | **414** `uri_too_long` "Next page URI is too long"; complete envelope; no partial page |
| A06-R1 | F(L18) + `&cursor=` + C70 | 1,813 + 8 + 226 = 2,047 | 2,031 | items 70–99 | C70 replaced by C100: 2,047 − 226 + 227 = **2,048**; query 2,032 | **200**: exactly `fu-070…099`; `next_cursor` = C100 (227); raw names, encodings and field order preserved |
| A06-R2 | F(L19) + `&cursor=` + C70 | 1,814 + 8 + 226 = **2,048** (the incoming check passes) | 2,032 | items 70–99 | 2,048 − 226 + 227 = **2,049** | **414** "Next page URI is too long" (the incoming target was accepted; the overflow is only in the continuation) |
| A06-T1 | F(L18) + `&cursor=` + C120 | 1,813 + 8 + 227 = **2,048** | 2,032 | items 120–129, terminal | none (`next_cursor` null) | **200**, no 414 at the maximum incoming length |
| A06-I1 | F(L20) + `&cursor=` + C70 | 1,815 + 8 + 226 = 2,049 | — | — | — | **414** "Request URI too long" (incoming check, before pin) |
| A06-Q1 | `/api/v1/categories?` + `limit=030&` + `x`×1,015 (query 1,025 B; target 1,044) | 1,044 | 1,025 | — | — | **414** "Query is too long" (cap checked before parsing) |

*Analytic, not tested:*

- The catalog "Query is too long" branch is unreachable: a 2,033-byte catalog query implies a target of at least 2,049, which is rejected first by the incoming check.
- A next-page 414 on categories or evidence is unreachable while the incoming query passes. The maximum valid parameter set is about 300 B plus 236 B, below 1,024.

**A-11 Chromium core journey.**

1. Wait until both the catalog and categories streams have settled on A.
2. Expect 30 cards, then **9 × Load next** → exactly 300 unique cards in oracle order.
3. Continuation is hidden or disabled at the end, with no extra request.
4. Search, category filter and sort each give the exact cards.
5. Select `fam-002` → detail 200 → evidence continuation (80) → Back; keyboard focus per V1.
6. Expected HTTP errors are listed per journey. Any other console error, page error or `securitypolicyviolation`, or any request outside the existing allow-list regular expression, fails.

**A-12 revision change and recovery.**

1. Both streams settle on A.
2. Select `fam-002` (retained in B) → 200.
3. `switch(B)` and acknowledgement.
4. Explicitly re-select → 409 `stale_revision` → "Registry changed".
5. Reload → every card and the detail equal B's oracle; no A identity remains.
6. Separate subcase: select `fam-295` (removed in B) after the switch → 404 recovery state.

#### 3.1.1 Table V: application vector manifest (70 rows; fixture FX-UI on H-SWITCH unless noted)

♻ = included in A-10's keep-alive transcript.

| # | Request | Expected |
| --- | --- | --- |
| **Precedence** | | |
| P1 | target 2,049 B and Host `evil` | 414 `uri_too_long` "Request URI too long" |
| P2 | bad Host and bad Origin | 403 `host_denied` |
| P3 | good Host, bad Origin, `Transfer-Encoding: chunked` | 403 `origin_denied` |
| P4 | `Transfer-Encoding: chunked` with `Content-Length: 5` | 400 `body_denied` "Request body is not allowed" |
| P5 | `Content-Length: abc` | 400 `body_denied` "Invalid body length" |
| P6 | `Content-Length: -1` | 400 `body_denied` "Invalid body length" |
| P7 | `Content-Length: 5` (no body sent) | 413 `body_denied` |
| P8 | `categories?` query 1,025 B including `limit=abc` | 414 "Query is too long" (the cap is checked before parsing) |
| P9 | `catalog?limit=abc&x=1` | 400 `bad_parameter` "Unexpected parameter" |
| P10 | `catalog?limit=1&limit=2` | 400 `bad_parameter` "Duplicate parameter" |
| P11 | H-REAL fresh: `catalog?limit=0` | 503 `catalog_unavailable` (pin precedes adapter validation) |
| P12 | H-REAL fresh: `catalog?x=1` | 400 "Unexpected parameter" (before pin) |
| P13 | evidence: stale cursor and stale `expected_revision` | 409 `stale_cursor` (cursor decoded first) |
| P14 | categories: invalid `expected_revision` and bad cursor | 400 `bad_parameter` "Invalid expected revision" |
| P15 | `tools/fam%21` with stale `expected_revision` | 404 `not_found` "Unknown tool" (ID check first) |
| P16 | `tools/fam-999` (well-formed, unknown) with stale `expected_revision` | 409 `stale_revision` |
| P17 | POST with bad Host | 403 `host_denied` |
| P18 | POST with `Content-Length: 5` | 413 `body_denied` |
| **400** | | |
| 19 ♻ | `catalog?limit=abc` | `bad_parameter` "Invalid limit" |
| 20 ♻ | `catalog?limit=1234567890` | `bad_parameter` "Invalid limit" |
| 21 ♻ | `catalog?limit=-1` | `bad_parameter` "Invalid limit" |
| 22 ♻ | `catalog?limit=%EF%BC%91` (fullwidth 1) | `bad_parameter` "Invalid limit" |
| 23 ♻ | `catalog?a&&b` | `bad_parameter` "Invalid query" |
| 24 ♻ | catalog with 9 fields | `bad_parameter` "Invalid query" |
| 25 ♻ | `health?x=1` | `bad_parameter` "Unexpected parameter" |
| 26 ♻ | `catalog?expected_revision=<rev>` | "Unexpected parameter" |
| 27 ♻ | `categories?expected_revision=XYZ` | `bad_parameter` "Invalid expected revision" |
| 28 ♻ | `tools/fam-000?expected_revision=<64 uppercase hex>` | `bad_parameter` "Invalid expected revision" |
| 29 ♻ | `catalog?limit=0` | `bad_limit` |
| 30 ♻ | `catalog?limit=101` | `bad_limit` |
| 31 ♻ | `categories?limit=101` | `bad_limit` |
| 32 ♻ | `tools/fam-002/evidence?limit=101` | `bad_limit` |
| 33 ♻ | `catalog?query=` + 129 × `q` | `bad_query` |
| 34 ♻ | `catalog?category=bad%21` | `bad_category` |
| 35 ♻ | `catalog?sort=price` | `bad_sort` |
| 36 ♻ | `catalog?cursor=bad%21` | `bad_cursor` |
| 37 ♻ | `catalog?cursor=<valid cursor>%3D` (non-canonical padding) | `bad_cursor` |
| 38 ♻ | categories with a catalog cursor | `bad_cursor` |
| 39 ♻ | catalog cursor reused with a changed query | `bad_cursor` |
| 40 ♻ | catalog with a canonical cursor, index 301 > total | `bad_cursor` |
| 41 ♻ | `tools/x/evidence?cursor=<cursor of fam-002>` | `bad_cursor` (signature binds the family) |
| **404** | | |
| 42 ♻ | `/api/v1/unknown` | `not_found` "Unknown resource" |
| 43 ♻ | `/nothing` | `not_found` "Unknown resource" |
| 44 ♻ | `/api/v1/tools/a/b/c` | `not_found` "Unknown resource" |
| 45 ♻ | `/api/v1/tools/fam-999` | "Unknown tool" |
| 46 ♻ | `/api/v1/tools/` + 65 × `a` | "Unknown tool" |
| 47 ♻ | `/api/v1/tools/fam-000/sources/s/preview` (Registry mode) | "Unknown resource" |
| **405** (zero body, valid headers) | | |
| 48 ♻ | POST `/api/v1/catalog` | `method_not_allowed` "Read-only service" |
| 49 ♻ | PUT `/api/v1/catalog` | `method_not_allowed` |
| 50 ♻ | PATCH `/api/v1/catalog` | `method_not_allowed` |
| 51 ♻ | DELETE `/api/v1/catalog` | `method_not_allowed` |
| 52 ♻ | OPTIONS `/api/v1/catalog` | `method_not_allowed` |
| 53 ♻ | POST on `/does-not-exist` | `method_not_allowed` |
| **409** | | |
| 54 ♻ | catalog with an A cursor under B | `stale_cursor` |
| 55 ♻ | categories with an A cursor under B | `stale_cursor` |
| 56 ♻ | evidence with an A cursor under B | `stale_cursor` |
| 57 ♻ | detail with `expected_revision` A under B | `stale_revision` |
| 58 ♻ | categories with `expected_revision` A under B | `stale_revision` |
| 59 ♻ | evidence with `expected_revision` A under B | `stale_revision` |
| **413** | | |
| 60 ♻ | `tools/fb-pkg31` | `detail_too_large` "Detail exceeds package limit" |
| 61 ♻ | `tools/fb-clm31` | `detail_too_large` "Detail exceeds claim limit" |
| 62 ♻ | FX-WORST `catalog?limit=100` | `response_too_large` |
| 63 ♻ | FX-WORST evidence `limit=100` | `response_too_large` |
| **414** | | |
| 64 | A06-I1 request (target 2,049 B) | "Request URI too long" |
| 65 ♻ | A06-Q1 request (categories query 1,025 B) | "Query is too long" |
| 66a | A06-N2 request (incoming 1,815 → next 2,049) | "Next page URI is too long" |
| 66b | A06-R2 request (incoming 2,048 with C70 → next 2,049) | "Next page URI is too long" |
| **503**, H-REAL | | |
| 67a ♻ | fresh H-REAL: `/api/v1/health` | `catalog_unavailable` |
| 67b ♻ | fresh H-REAL: `/api/v1/catalog` | `catalog_unavailable` |
| 67c ♻ | fresh H-REAL: `/api/v1/categories` | `catalog_unavailable` |
| 67d ♻ | fresh H-REAL: `/api/v1/tools/x` | `catalog_unavailable` |
| 67e ♻ | fresh H-REAL: `/api/v1/tools/x/evidence` | `catalog_unavailable` |
| 68 | corrupt active file (C-10) | `catalog_unavailable` |
| 69 | missing active file (C-09) | `catalog_unavailable` |
| **403** | | |
| 70 ♻ | Origin `http://evil.example` | `origin_denied`. The Host matrix is in D-06. |

**D-04 fixed message set** (from source), by code:

| Code | Messages |
| --- | --- |
| `uri_too_long` | Request URI too long · Query is too long · Next page URI is too long |
| `host_denied` | Host is not allowed |
| `origin_denied` | Origin is not allowed |
| `body_denied` | Request body is not allowed · Invalid body length |
| `bad_parameter` | Duplicate parameter · Invalid limit · Unexpected parameter · Invalid query · Invalid expected revision |
| `not_found` | Unknown resource · Unknown tool |
| `method_not_allowed` | Read-only service |
| `catalog_unavailable` | Published catalog is unavailable |
| `bad_query` | Query too long |
| `bad_category` | Invalid category |
| `bad_sort` | Invalid sort |
| `bad_limit` | Limit out of range |
| `bad_cursor` | Invalid cursor |
| `stale_cursor` | Catalog changed; restart pagination |
| `stale_revision` | Catalog changed; refresh selection |
| `detail_too_large` | Detail exceeds package limit · Detail exceeds claim limit |
| `response_too_large` | Response exceeds limit |

### 3.2 Area C: concurrent publish/read (fast, small fixtures)

All 200s on Registry routes pass through the §1.4 detector.

**Coordination rules (every case):**

- Waits have deadlines: 10 s; a whole schedule has 60 s.
- Release happens in `finally`; workers are joined with a 10 s deadline.
- The run ends by waiting until the ledger shows `open_pins == 0`.
- Each case owns a fresh store or harness and removes it at teardown.

| ID | Class | Schedule → oracle |
| --- | --- | --- |
| C-01a | H-SWITCH GEN-A/B | 1. Request R1 is paused in `_send` after A's pin is acquired (ledger). <br>2. `switch(B)` and acknowledgement. <br>3. Release R1. <br>4. Wait for R1's pin release in the ledger. <br>5. Send R2. <br>R1 = exact A oracle; R2 = exact B oracle. |
| C-01b | H-REAL | Same schedule with `ingest(B)`. R1: revision A, `items: []`, ledger epoch 1. R2: revision B, epoch 2. |
| C-02 | H-SWITCH GEN-A, B, A₂, B₂ | **Finite schedule:** 8 workers × 50 requests = **400** request records. <br>**Per-worker route cycle (10 entries):** health; catalog p1 (`limit=30`); catalog p2 via the worker's own last cursor; categories p1; detail `fam-002` with the worker's last-seen revision; evidence p1 `fam-002` with that revision; detail `fam-000`; catalog `query=Tool`; catalog `category=<cat>`; categories with the last-seen revision. <br>**Switches:** a coordinator with a counter and condition (not a size-25 barrier) switches after completions 25, 50, …, 375 — **15 switches** (the switch at 400 is omitted). Sequence B → A₂ → B₂ → A → B → …. In-flight reads are never blocked. <br>**Per-record oracle:** <br>(a) 200 → exact oracle of the response revision, which is in {A, B, A₂, B₂}; <br>(b) 409 `stale_cursor` or `stale_revision` only for revision-bound requests, and only when the ledger shows a different selection than the supplied revision; <br>(c) nothing else. <br>Assert exactly 400 records, 0 worker exceptions, 0 unknown revisions, `open_pins == 0`. |
| C-03 | H-SWITCH FX-UI A→B | Walk to page k = 3 (a next page exists). `switch(B)`; wait for acknowledgement. Page 4 with the A cursor and unchanged filters → 409 `stale_cursor`. Categories with `expected_revision` A → 409 `stale_revision`. Restart → exact B pages. |
| C-04 | H-SWITCH FX-UI | detail `fam-002` (A) → 20 inline items + evidence cursor. `switch(B)`. Evidence continuation with the A cursor → 409 `stale_cursor`. Detail with `expected_revision` A → 409 `stale_revision`. Setup assertion: detail is 200, not `detail_too_large`. |
| C-05a | H-SWITCH A→B→A₂ | Revision A₂ ≠ A; A₂ content = A oracle. An A cursor or A `expected_revision` under A₂ → 409. Chromium: both streams settled on A; switch to B then A₂; explicit re-selection → "Registry changed"; Reload → A₂ identities. |
| C-05b | H-REAL A→B→A₂ (`rollback`) | `content_sha256(A₂) == A`; different `generation_id` and revision; epoch 3. `expected_revision` A on categories → 409 under A₂. No catalog cursor or detail subcase exists (F1). |
| C-06 | H-SWITCH FX-UI, Chromium | Both streams settle on A with a next page available. `switch(B)` and acknowledgement. Load next → stale state; rows removed. Reload → page 1 with B identities only. |
| C-07 | H-REAL, one fresh store per phase (A at epoch 1; B with distinct content and a new operation) | `ingest(B, fault=f)`. `f` raises when the named phase is reached; 4 reader threads run during it. Phase table below. |
| C-08 | H-REAL, owned child killed at each phase (R5); readers in the test process | Phase table below. Also asserted: the child reached the named phase (READY) before the kill; its exit was observed; no surviving writer (the writer lock can be acquired); exactly one ACTIVE generation; ledger and epoch integrity after a fresh-process `recover()`. |
| C-09a | H-REAL, both OS, **quiescent deletion** | 1. A is active and `open_pins == 0`. <br>2. Delete the A file. <br>3. Every request whose pin is attempted after removal → 503 `catalog_unavailable`; no fallback. <br>4. `ingest(B)` raises `GenerationError`, because `_validate_active_for_write` verifies A first. <br>5. `recover()` raises. <br>The test makes **no claim of automatic recovery**. Teardown is bounded. |
| C-09b-L | H-REAL, Linux subcase | R1 is paused holding A's pin. Unlink succeeds. R1 completes **200 A** (an already acquired pin is permitted). Every later pin → 503. Then as C-09a, steps 4–5. |
| C-09b-W | H-REAL, Windows subcase | R1 is paused holding A's pin. `os.unlink` raises `PermissionError` (Win32 sharing violation; expected from the share modes of the open handle). R1 completes 200 A. After its pin is released, quiescent deletion succeeds and C-09a steps 3–5 follow. If unlink unexpectedly succeeds, it is FAIL with evidence for Friday; a successful deletion is never counted under this subcase. |
| C-10 | H-REAL, quiescent | `open_pins == 0`. Flip one byte at offset `size // 2`, opened `r+b` with identity preserved. Read back to confirm the byte changed; if the OS prevents it, the case is BLOCKED, not PASS. Then: next pins → 503 (digest mismatch); never a 200 or partial body; no fallback; `ingest(B)` → `GenerationError`. |
| C-11 | H-REAL, small fixture | **Coexistence.** A supervisor-owned connection holds `BEGIN IMMEDIATE` on `control.sqlite` for a 3 s window. Readers issue 10 requests in the window; all → 200, matching the A ledger. Reported separately per request: `pin()` duration (wrapper; contains any SQLite busy wait) and total HTTP time. The `EXCLUSIVE` lock case is diagnostic C-11X (§6). |

**C-07 / C-08 fault-phase table** (oracle for both cases):

| Phase | C-07 (raised exception) | C-08 (killed child, fresh-process recovery) | Reader, pointer and retry oracle |
| --- | --- | --- | --- |
| `after_build`, `before_seal` | `_seal` records B **ABORTED**; `recover()` does not need to list B. | B was STAGING; `recover()` → ABORTED, reported once in `aborted`. | Pointer stays A/1. Readers see A only. Exact retry → `GenerationError` (terminal). A **new operation ID** with parent A publishes the B content at epoch 2. |
| `after_seal` | B stays **SEALED**. | B stays SEALED; `recover()` lists it in `sealed_pending`. | A stays active. Exact retry publishes B once at epoch 2. |
| `before_pointer_commit` | The transaction rolls back; B stays SEALED; pointer A. | The hot journal rolls back on reopen; A active, B SEALED; `sealed_pending`. | A stays active. Exact retry publishes B once at epoch 2. Ledger and pointer consistent. |
| `after_pointer_commit` | Raised **after** B is committed ACTIVE (epoch 2). | B ACTIVE after restart; `recover()` does not roll it back. | Pins acquired before the commit (ledger `t_acquired`) complete entirely with A. Pins starting after the commit select B. Exact retry returns B's historical result: no second publication, no epoch increment. |

- Readers are classified by the ledger (`t_enter`, `t_acquired`, `t_released`, selected generation), not by response completion time.
- A C-07 injected exception is not a process-crash proof. Neither C-07 nor C-08 is a power-loss proof.

### 3.3 Area D: privacy and security (fast; FULL variant in the workload)

#### 3.3.1 Field map

| Class | Fields | Treatment |
| --- | --- | --- |
| **Hidden** (must never appear in public outputs) | `provenance.local_ref_id`; `evidence.local_ref_id`; `file_candidate.*` (`candidate_id`, `root_id`, `relative_path`, `size_bytes`, `mtime_ns`, `suffix`); `registry_meta.root_id`, `generation_id`, `built_at` | Legal ASCII canaries: `c4h-provref-*`, `c4h-evref`, `cand-*`, `c4h-root`, `lib/dNNN/c4h-path-NNNNN.py`, suffix `.c4hsfx` (7 characters ≤ 20), `generation_id` `c4h-gen-*`, `built_at` `c4h-built`. Each is verified as **stored** by a direct SQLite read before scanning. |
| **Hidden, H-REAL dynamic sentinels** | Store directory name, `gen-<uuid>.sqlite` name, `generation_id`, `store_id`, batch `source_id`, `root_id`, `operation_id`, observation IDs, provenance `local_ref_id` | Preselected legal values (`c4h-obs-*`) where the input allows them. UUID-derived names are registered after creation. Store naming and file names are **not** renamed. |
| **Public by design** (positive controls; never reported as a leak) | `family_id`, `display_name`, `description`, `category_ids`, `package_id`, `version_label`, `source_kind`, `license_status`; `provenance_id`, `origin_kind`, `observed_at`, `trust_level`; `evidence_id`, `claim`, `grade`, `recorded_at`, `limitations`; `claim_id`, `field`, `value`, `claim_class`; statuses; revision | Control token `c4p-public-name` in one `display_name` **must be found** in the output. |
| **Relation, not a canary target** | `package_candidate` (its `package_id` is public) | Never planted |
| **Invalid at build** (D-03) | Absolute paths in free text | Rejected by `_free_text` |
| **Harness-only** | Pin ledger, temp paths in evidence JSON, runtime traceback file paths | Excluded from the public-output scan; scanned under their own class (D-09) |

#### 3.3.2 Table S: static and route vectors (D-05 / A-09)

Status and permitted body SHA-256 are taken from the checkout.

| # | Mode | Target | Expected |
| --- | --- | --- | --- |
| 1 | R | `/registry.html` | 200 `registry.html` |
| 2 | R | `/%72egistry.html` | 200, same bytes |
| 3 | R | `//registry.html` | 200 (CPython collapses a leading `//`) |
| 4 | R | `/index.html` | 200 `registry.html` |
| 5 | R | `/registry%2Dapp.js` | 200 `registry-app.js` |
| 6 | R | `/browser/adapters/registry/%69ndex.js` | 200 `index.js` |
| 7 | R | `/browser%2Fadapters%2Fregistry%2Findex.js` | 200 `index.js` (once-decoded) |
| 8 | R | `/tokens.css` | 200 |
| 9 | R | `/registry.html?` | 200 |
| 10 | R | `/registry.html?v=1` | 400 |
| 11 | R | `/registry.html?=` | 400 |
| 12 | R | `/REGISTRY.HTML` | 404 |
| 13 | R | `/registry.html/` | 404 |
| 14 | R | `/registry.html.` | 404 |
| 15 | R | `/registry.html%00` | 404 |
| 16 | R | `/registry.html;x` | 404 |
| 17 | R | `/../toolvault/backend/read_api.py` | 404 |
| 18 | R | `/%2e%2e/backend/read_api.py` | 404 |
| 19 | R | `/browser/adapters/registry/../../../registry.html` | 404 (no normalization) |
| 20 | R | `/%252e%252e/x` | 404 |
| 21 | R | `/..%5cbackend%5cread_api.py` | 404 |
| 22 | R | `/%c0%ae%c0%ae/backend/read_api.py` | 404 |
| 23 | R | `/read_api.py` | 404 |
| 24 | R | `/app.js` (fixture-only asset) | 404 |
| 25 | R | `/fixtures/catalog-v0.1.json` | 404 |
| 26 | R | `/.git/config` | 404 |
| 27 | R | `/api/v1/catalog/` | 200 (trailing slash stripped by parts parsing) |
| 28 | R | `/api/v1/%63atalog` | 200 |
| 29 | R | `/api/v1//catalog` | 404 |
| 30 | R | `/api/v1/tools/..%2f..%2fregistry.html` | 404 |
| 31 | R | `/api/v1/tools/fam%2D000` | 200 detail `fam-000` |
| 32 | R | `/api/v1/tools/fam%00` | 404 "Unknown tool" |
| 33 | F | `/` | 200 `index.html` |
| 34 | F | `/%61pp.js` | 200 `app.js` |
| 35 | F | `/registry.html` | 404 |
| 36 | F | `/api/v1/tools/<id>/sources/..%2f..%2fx/preview` | 404 |

Bodies are compared to the exact allow-listed bytes, or to an error envelope. There is no "distinctive substring" heuristic.

#### 3.3.3 D tests

| ID | Class | Oracle |
| --- | --- | --- |
| D-01 | H-SWITCH FX-CAN (fast); FULL (workload) | Scan the decoded JSON bodies, raw bodies, headers and URL paths of A-01, A-03 and V traffic. Canaries are ASCII `[a-z0-9-]`, so escaping cannot hide them; JSON is decoded and URLs unquoted before matching. **Coverage record:** per hidden field, the count stored; per route, bodies and bytes scanned. Any zero coverage → FAIL. Positive control `c4p-public-name` found ≥ 1 time; an injected self-control hit is detected. Any hidden hit → FAIL. |
| D-02 | H-REAL with `c4h-obs-*` | catalog and categories `items: []`; `tools/<candidate-derived id>` → 404; Registry preview route → 404. Empty responses carry no `sources` key. `sources: []` is asserted on successful H-SWITCH family detail only. |
| D-03 | `build_registry` inputs, valid except for the vector | Each of `C:\x`, `c:/x`, `\\host\share`, `/abs/x`, `(/abs`, `=/abs`, `:/abs` placed in `display_name`, `description`, `claim`, a limitation, `version_label` and claim `value`, one at a time → `RegistryError`. Positive controls: `lib/tool.py` and `tools/rig.mel` are accepted and **intentionally public** (D9). Syntactic check only; no claim about all private path encodings or secrets. |
| D-04 | V traffic | Every application `message` belongs to the fixed set (§3.1.1); no exception text, SQL or path; no revision of another generation. Stdlib reflection of request text goes to DX-02 with a request-input sentinel, not counted as a hidden-field leak. |
| D-05 | Table S | Exact status and body hash per row |
| D-06 | Raw-socket HTTP | **Allowed:** Host `127.0.0.1:p`, `localhost:p`, `LOCALHOST:p` (case-insensitive); Origin absent, or equal to `http://<host>` in any case. <br>**Denied** → 403 `host_denied` on GET, HEAD, static and 405 paths: Host missing, empty, wrong port, no port, `0.0.0.0:p`, `[::1]:p`, `localhost.:p`, `evil:p`. <br>**Denied** → 403 `origin_denied`: Origin `null`, `https://127.0.0.1:p`, `http://127.0.0.1:p/`, other port. <br>**Precedence:** an overlong URI with a bad Host → 414. <br>Duplicate Host goes to DX-02. |
| D-07 | Raw socket | POST, PUT, PATCH, DELETE, OPTIONS with zero body → 405, also on unknown paths. Non-empty TE → 400; positive CL → 413; malformed or negative CL → 400. Each on a **fresh connection** (bodies are not drained). Read-only manifest (A-08) unchanged. Empty or duplicate TE/CL, `Expect: 100-continue` and unknown methods → DX-02. |
| D-08a | any | The listener's `getsockname()` is exactly `('127.0.0.1', p)` |
| D-09 | Server via `make_server`; readiness on a separate channel | Product stdout and stderr are **empty** during normal traffic. During induced client resets (B2-C2-02 pattern), only known stdlib read-loop traceback structures appear, with no canary or data path. Any application write failure, arbitrary exception or unexpected log line → FAIL. Harness ledgers are a separate class. |
| D-10 | Chromium, FX-CAN, all A-11 journeys executed | Scan the serialized DOM (text and attributes), console, network response bodies, headers and URLs: no hidden canary; positive control found; all requested origin, route and query combinations in the allow-list; scanner self-control detected. |

---


### 3.4 Executable subcase manifest (fast vector scenarios)

**ID rules:**

- One record per **executable request** and OS, under a stable ID.
- A logical row that expands to several requests gets lettered subcases.
- The aggregate validator (§7) requires **every subcase ID** on each required OS. One PASS for a grouped row never satisfies its siblings.

| Scenario | Subcase IDs | Logical entries | Executable subcases |
| --- | --- | ---: | ---: |
| A-05 (Table V) | `V-P1…V-P18`, `V-19…V-65`, `V-66a`, `V-66b`, `V-67a…V-67e`, `V-68…V-70` | 70 | **75** (row 66 → 2, row 67 → 5) |
| A-06 | `A06-N1`, `A06-N2`, `A06-R1`, `A06-R2`, `A06-T1`, `A06-I1`, `A06-Q1` | 7 | **7** (V-64, V-65, V-66a and V-66b repeat four of these requests under A-05 with their own records) |
| A-01 HEAD parity | `A01-OK-01…19`: 5 API routes (health, catalog, categories, detail `fam-000`, evidence `fam-002`) + 14 static 200 rows of Table S (S1–S9, S27, S28, S31, S33, S34). `A01-ERR-<V id>`: the HEAD twin of each **GET** subcase of Table V, i.e. all 75 except V-P17, V-P18 and V-48…V-53. | 19 + 67 | **86** pairs |
| A-07 | `A07-W100`, `A07-W30`, `A07-WEV100`, `A07-WEV30`, `A07-PKG30`, `A07-PKG31`, `A07-CLM30`, `A07-CLM31`, `A07-EV21` | 9 | **9** |
| A-09 / D-05 (Table S) | `S01…S36`: one record each, referenced by both A-09 and D-05 | 36 | **36** |
| D-03 | `D03-<field>-<vector>`: 6 fields (`display_name`, `description`, `claim`, `limitation`, `version_label`, claim `value`) × 7 vectors (`C:\x`, `c:/x`, `\\host\share`, `/abs/x`, `(/abs`, `=/abs`, `:/abs`) + `D03-POS-1` (`lib/tool.py`) + `D03-POS-2` (`tools/rig.mel`) | 44 | **44** |
| D-06 | `D06-H<h>-<p>`: 8 denied hosts (missing, empty, wrong port, no port, `0.0.0.0:p`, `[::1]:p`, `localhost.:p`, `evil:p`) × 4 paths (GET API, HEAD API, GET static, POST → 405 path). `D06-O<o>-<p>`: 4 denied origins × the same 4 paths. `D06-A<a>`: 3 allowed hosts × 3 Origin variants (absent, matching, matching upper-case). `D06-PREC`: overlong URI with a bad Host. | 32 + 16 + 9 + 1 | **58** |
| D-07 | `D07-M<method>-<known/unknown path>` (5 × 2), `D07-TE`, `D07-CL5`, `D07-CLX`, `D07-CLNEG` | 14 | **14** |

**Totals for these vector scenarios:** 324 logical entries, **329 executable subcases per OS** (the difference is Table V: 70 logical → 75 executable). The other A, C and D scenarios keep the subcase IDs named in their rows (for example C-09a / C-09b-L / C-09b-W, C-05a / C-05b, C-07 × 5 phases, C-08 × 5 phases).

### 3.5 D0.1b cross-check: unchanged

| Item | State |
| --- | --- |
| FULL A (200,003 rows), FULL B (198,489), LEAN (75,005), W-OBS-25K (25,000 observations → 24,753 rows) | Unchanged. FX-URI and FX-WORST are separate small fixtures. |
| H-SWITCH / H-REAL separation | Unchanged; A-06 is H-SWITCH |
| C-07 / C-08 phase table, C-09a/b-L/b-W, C-10, C-11 | Unchanged |
| Same-HEAD aggregate acceptance (§7) | Unchanged; now also enforces per-subcase completeness |
| Inventory v3 preservation (283 v2 IDs, 32 Windows-only, 77 original browser, 29 policy) | Unchanged |
| T1–T12, T3-F, T3-R, T10-RB: PROPOSED; STOP limits and budgets | Unchanged |
| B10 / W3.2-A1-01 | DEFERRED P3, open, unchanged |

## 4. Workload matrix: mandatory, FULL and W-OBS, both OSes, dispatch-only job

| ID | Class | Requirement / oracle | Metric |
| --- | --- | --- | --- |
| B-01 | H-SWITCH FULL | Two fresh builds from the frozen recipe on one runtime → identical revision and file SHA-256 (same Python and SQLite build; versions, compile options, page size and schema hash recorded). Per-table counts = §2.1; `registry_meta` singleton; `PRAGMA integrity_check` ok; references exact. The independent oracle (§2.1 facts) is checked against SQL reads. | — |
| B-02 | same builds | Both builds recorded | T1, T2 |
| B-03 | H-SWITCH FULL; H-REAL W-OBS | 3 warm-up + 30 timed acquisitions each (66). Instrumented immediately before verification, after the pin is acquired, and in `finally` after close. Acquisition and hold durations are reported separately. | T3-F, T3-R |
| B-04 | H-SWITCH FULL | 16 route cells (§5.2) × (3 warm-up + 30 timed) = **528** requests. Every sample must equal its exact expected 200 body. | T4, T5, T6 |
| B-05 | H-SWITCH FULL | One ordered walk: 250 × `limit=100`, monotonic progress, a stable revision, exactly 25,000 IDs in order, terminal cursor null. Maximum body bytes, cursor length and URI length recorded. Stops at the first failure with no partial PASS. | T7, T9 |
| B-06 = C-02F | H-SWITCH FULL A / B / A₂ / B₂ | The C-02 schedule (400 records) over FULL, in a fresh server process | T8 (scope S3) |
| B-07 | H-REAL W-OBS | Ingest A; ingest B (changed); `rollback` → A₂. Each: candidate count 24,750 and publication metadata (epoch, `content_sha256`); catalog `items: []`. Exactly 3 generations. Recorded: `batch_json` bytes, observation and event counts, main control-database bytes, journal high-water mark. | T10, T10-RB, T11, T3-R |
| B-08 + A-14 | H-SWITCH FULL, Chromium | **Functional (A-14):** with streams settled, first 30 cards, then 20 × Load next → 630 exact cards; then search, category filter, revision check and cleanup. **Timing (B-08):** 10 independent trials per metric on fresh pages; the setup policy is fixed (preload to 600 is setup, not timed); report every value; the T12 statistic is the maximum. | T12 |
| D-01F | FULL | D-01 over the B-04, B-05 and C-02F traffic | — |
| D-08b | any | A probe from the runner to its own non-loopback IPv4 address on port p does not connect. Refusal and timeout are recorded separately. No usable interface → BLOCKED. External addresses are never probed. | — |

Memory APIs: Linux `/proc/<pid>/status` `VmHWM`; Windows `GetProcessMemoryInfo().PeakWorkingSetSize` via `ctypes`. If an API is unavailable, the cell is BLOCKED.

---

## 5. Metric definitions (versioned with the thresholds)

### 5.1 T1–T12

All values are **PROPOSED**; status is in §12.

| ID | Exact definition | Linux | Windows |
| --- | --- | ---: | ---: |
| T1 | `build_registry()` wall time only (input generation and validation are reported separately), for **each** of B-01's two builds | ≤ 120 s | ≤ 180 s |
| T2 | Generation file bytes (= `page_count × page_size`, recorded), each build | ≤ 96 × 2²⁰ | same |
| T3-F | H-SWITCH acquisition (verified `InventoryRegistry` open), FULL, p95 of 30 | ≤ 1,500 ms | ≤ 2,500 ms |
| T3-R | H-REAL `pin()` acquisition (control, batch, double hash, Registry), W-OBS, p95 of 30 | ≤ 3,000 ms | ≤ 4,500 ms |
| T4 | Cells H1, C1, C2, G1: client send → full body read and validated, p95 of 30 | ≤ 2,000 ms | ≤ 3,000 ms |
| T5 | Cells C3–C10, same interval | ≤ 2,500 ms | ≤ 3,500 ms |
| T6 | Cells D1, D2, E1, E2 (successful data only; 413 cases excluded) | ≤ 2,000 ms | ≤ 3,000 ms |
| T7 | B-05 complete walk: first request sent → last body validated | ≤ 10 min | ≤ 15 min |
| T8 | Server-process resident high-water, measured separately in fresh scopes S1 (B-04), S2 (B-05) and S3 (C-02F) | ≤ 512 MiB | ≤ 512 MiB |
| T9 | **Existing product limit:** every JSON body ≤ 262,144 B (received bytes = Content-Length). This is not a calibration. | hard | hard |
| T10 | H-REAL `ingest` wall time, **per** ingest A and changed B (validation, control writes, build, seal, publish) | ≤ 180 s | ≤ 240 s |
| T10-RB | H-REAL `rollback` → A₂ wall time | ≤ 180 s | ≤ 240 s |
| T11 | `control.sqlite` bytes after A, B and A₂ are closed (journal high-water reported separately) | ≤ 64 × 2²⁰ | same |
| T12 | Chromium, maximum of 10 trials: (a) navigation → 30 exact cards rendered; (b) Load next click at 600 rows → 630 exact cards rendered | (a) ≤ 5 s, (b) ≤ 3 s | (a) ≤ 7 s, (b) ≤ 5 s |

### 5.2 Route cells (B-04)

| Cell | Request (FULL A) | Expected |
| --- | --- | --- |
| H1 | health | revision A |
| C1 | catalog `limit=30` | families 0–29 |
| C2 | catalog `limit=100` | families 0–99 |
| G1 | categories `limit=30` | `cat-000…029` |
| C3 | catalog, final 30-page, offset 24,970 (cursor precomputed outside the timed interval from revision A) | 30 items, terminal |
| C4 | catalog, final 100-page, offset 24,900 | 100 items, terminal |
| C5 | `query=synthetic&limit=30` | first 30 of 25,000 |
| C6 | `query=c4rare&limit=30` | 5 items |
| C7 | `query=zzc4nohit` | 0 items |
| C8 | `category=cat-000&limit=30` | first 30 of 250 |
| C9 | `category=cat-001&limit=30` | first 30 of 249 |
| C10 | `sort=category&limit=30` | first 30 by category sort |
| D1 | detail `family-00000` (30 packages) | 200 exact |
| D2 | detail `family-24999` (0 packages) | 200 exact |
| E1 | evidence `family-00002`, first continuation (offset 20, `limit=30`) | 30 items |
| E2 | evidence `family-00002`, last page (offset 80) | 20 items, terminal |

### 5.3 Sampling, statistics and scope

- **Sampling:** 3 warm-up + 30 timed sequential requests per cell, each on a new connection, including full body read and validation.
- **p95** = the 29th of the 30 ascending samples. All samples and timeouts are kept; no outlier deletion; the first sample is reported separately.
- **Cache:** the filesystem cache is warm. No cold-storage claim is made.
- **Hardware record:** CPU model and vCPU count, RAM and disk available, image name and version, Python patch, SQLite version and compile options, Node, Playwright and Chromium build, filesystem, concurrency.
- **Approval binding:** approval binds to the recorded runner class. Drift does not widen thresholds.

---

## 6. Diagnostics (separate dispatch job; never mandatory; NOT RUN until authorized)

### 6.1 B10 reliability: W3.2-A1-01, P3 DEFERRED, open

**Constraints:**

- B10 and its assertions are unchanged, with no retry or quarantine.
- Diagnostics live outside discovery (`tools/c4/diagnostics/`).
- Full revisions come from observed JSON and the server ledger. `#registry-status` is a shortened summary, not controller state.
- Correlation uses per-request sequence numbers. Clocks: monotonic within each domain; the browser `performance.now` and the server `perf_counter` are never subtracted from each other.

| ID | Schedule (R3; coordinator outside routed callbacks; every hold has a 10 s deadline and is released in `finally`) | Records |
| --- | --- | --- |
| E-01 | Instrumented replica of the B10 flow with the original readiness wait (catalog text not "Loading…"), then switch to `other`, then click "Tool 001". Target 200 iterations per OS. | Reached stage per iteration, success or failure, request / pin / response / render timeline |
| E-02 | Hold `/api/v1/categories?…` **before dispatch** (pattern matches the query-bearing URL). Catalog A completes and renders. `switch(other)` and acknowledgement. Release categories → it pins B. | Both observed revisions; catalog invalidated (`revision_mismatch`); rows removed; "Registry changed". If categories had already pinned A, the run is invalid for this mechanism. |
| E-03 | Hold catalog before dispatch. Categories A completes and renders; switch; release catalog → B rendered. The original `open()` wait is not used while the catalog is held. Click a B family → detail B/200; categories remain stale until recovery. | Signature of the alternative ordering |
| E-04 | **Readiness barrier:** both streams pinned A (ledger), completed, applied to the DOM; the target row attached; no startup request pending. Then switch, real click → 409 `stale_revision` → detail discarded → Reload. Target 200 iterations per OS. | Any failure after proven readiness = **product-defect candidate**. A documented harness or runner fault is excluded by its evidence, not by assumption. |
| E-05 | After E-02: remove routes; Reload; both B streams settle; exact B content. There is no selection obligation: E-02 removed the rows before any click. | Recovery result |

**Batch bounds:**

- 20 min per OS per batch.
- Stop after 3 captured failing traces or resource exhaustion.
- Compact records for every completed iteration.
- Unfinished targets are reported **incomplete**.

**Decision rule:**

| Evidence | Conclusion |
| --- | --- |
| E-02 plus a **causal** E-01 trace with the same request/pin ordering | Supports the readiness mechanism for that observed failure |
| E-01 never reproduces | "Mechanism demonstrated; historical cause (attempt 1, no timeline captured) unresolved." |
| 0 E-04 failures in N runs | More confidence for that sample only. It does not prove the absence of a product race and does not identify the old cause. |
| Any E-04 or E-05 failure | Product-defect candidate, goes to Friday |

B10 stays open until its separately authorized closure criteria are met.

### 6.2 Other diagnostics

| ID | Purpose | Bounds and records |
| --- | --- | --- |
| B-09 | UI growth curve | Load next up to 1,500 rows; time per step; 10 s step STOP; 10 min |
| B-10 | FULL vs LEAN profile | Verification and query phases instrumented separately. A FULL−LEAN difference is **not** an isolation of verification cost. 15 min. |
| C-11X | Reader busy rejection | Supervisor holds `BEGIN EXCLUSIVE` for 7 s → readers wait up to the 5 s busy timeout then return 503. Record lock wait (`pin()` duration) and total time. Proposed small-fixture target: total ≤ 6 s (unapproved); 10 s supervisor deadline. |
| C-12 | Ledger capacity probe | Fresh H-REAL; 128 distinct-content small publications (event budget 520: 3 + 127 × 4 = 511), then one rejected 129th attempt; no no-ops; readers unaffected. 129 attempts maximum. |
| A-10X | Protocol framing | On fresh connections: rejected body bytes (not drained) parsed as the next request; `Expect: 100-continue`; duplicate Host, CL or TE; empty TE |
| DX-01 | Connection and thread bound | Owned server child. Stages of 16, 64 and 256 idle sockets, each sending a partial request line; 30 s per stage; health probe deadline 5 s. Recorded: attempts, established sockets, server-accepted connections, thread count, RSS. 256 is an input cap, not a product maximum. 10 min. |
| DX-02 | Stdlib and protocol behaviour | Raw HTTP/1.1 with Host. Request line > 65,536; header boundary with **100 vs 101 physical lines, including Host and the blank terminator**; TRACE, CONNECT, PROPFIND; malformed line; absolute-form target with an allowed authority (expected to reach `_route` → 200 asset) and with a differing authority (no outbound request). Records status, headers, body type and request-sentinel reflection. 5 min. |
| DX-03 | Slow reader | 200 KiB read at 1 KiB/s (about 200 s). **Diagnostic deadline ≤ 240 s** (an exception to the 60 s STOP). Records write-enter, write-exit and pin-release separately. If socket buffers absorb the body, backpressure is reported as not reached. Pin lifetime proof remains C-01. |

---

## 7. Aggregate C.4 acceptance (single source of truth)

**Future files:**

| File | Role |
| --- | --- |
| `tools/ci/toolvault_c4_manifest.v1.json` | Mandatory manifest: exact scenario IDs, subcases, OS lists, sample counts, metric and threshold IDs |
| `tools/ci/toolvault_c4_thresholds.v1.json` | Thresholds with `approval: {status: PROPOSED or APPROVED, approver, date, version}` |
| `tools/ci/toolvault_c4_acceptance.py` | Validator |

**Inputs to the validator:**

1. Fast gate records: Linux and Windows suite, Windows-only, HTTP, fixtures and JS, from the W3.2 gate with inventory v3.
2. Workload records: Linux and Windows.
3. Recipe manifests: FULL, FULL-B, A₂, W-OBS, with their recipe SHA-256.
4. Threshold file and manifest versions.
5. Artifact provenance: run ID, attempt, job ID, artifact ID, ZIP digest.

**ACCEPT requires all of:**

- identical source SHA in every record;
- the expected recipe hashes, inventory v3 and manifest/threshold versions;
- every manifest scenario and **every executable subcase ID** (§3.4) present **exactly once** per required OS; a grouped logical row is never satisfied by fewer records than its subcases;
- the full sample count per cell (30, or 10 for T12);
- every M outcome PASS;
- every threshold `APPROVED` and met;
- no SKIP, XFAIL or XPASS beyond the inventory rules;
- no empty report, zero-coverage scan or truncated series.

**Anything else** results in NOT COMPLETE, BLOCKED or FAIL, never PASS. The cases are:

- a missing, duplicated, truncated or mismatched record;
- wrong HEAD, profile or OS;
- a PROPOSED threshold;
- a diagnostic counted as mandatory;
- a command exit 0 with failed assertions;
- an older run or an earlier attempt substituted.

A green fast workflow alone, including W3.2, never closes C.4.

**Validator negative controls** (fast suite, §10), one test each:

1. Missing workload record.
2. Duplicate scenario.
3. Wrong SHA.
4. Wrong recipe hash.
5. PROPOSED threshold.
6. 29 of 30 samples.
7. SKIP inside a mandatory test.
8. OS missing.
9. Empty scan coverage.
10. Partial B-05 walk.
11. Diagnostic used to fill a mandatory slot.

Plus one positive control.

---

## 8. Execution budgets and STOP conditions (PROPOSED; future jobs)

### 8.1 Jobs

| Job | Content | Internal deadline / outer timeout (Linux / Windows) |
| --- | --- | --- |
| 1. Fast | Existing W3.2 gates, C.4 fast tests (inventory v3), validator controls | 25 / 35 min; 30 / 40 min (current) |
| 2. Mandatory workload (`workflow_dispatch`, **same SHA**) | B-01 to B-08, A-14, C-02F, D-01F, D-08b | 70 / 85 min; 75 / 90 min |
| 3. Diagnostics (`workflow_dispatch`) | B-09, B-10, C-11X, C-12, A-10X, E, DX | ≤ 20 min per E batch per OS; other diagnostics by the §6 bounds |

The mandatory outer timeouts total **235 runner-minutes** (30 + 40 + 75 + 90). This is an allocation, not a forecast.

### 8.2 Per-scenario quotas in job 2 (minutes, Linux / Windows)

| Scenario | Linux | Windows |
| --- | ---: | ---: |
| Setup and installation | 5 | 7 |
| B-01 / B-02 (two builds) | 5 | 7 |
| B-03 | 4 | 5 |
| B-04 | 18 | 22 |
| B-05 | 10 | 15 |
| C-02F | 8 | 9 |
| B-07 | 10 | 12 |
| A-14 / B-08 | 8 | 6 |
| D-01F / D-08b | 2 | 2 |
| **Total** | **70** | **85** |

Exceeding a quota is a STOP. Whether it is FAIL or BLOCKED is classified per §1.1. Remaining scenarios are recorded NOT RUN, so the aggregate is NOT COMPLETE.

### 8.3 STOP limits

| Dimension | Limit |
| --- | --- |
| Wall time | 10 min per small functional scenario; 30 min per workload scenario. A supervisor process enforces a global monotonic deadline; socket timeouts alone are not total deadlines. |
| Requests and browser | 60 s total per ordinary response; 10 s per B-08 step; 10 s per small-fixture barrier or join; DX-03 exception ≤ 240 s. Timeouts are never counted as latency samples. |
| Memory | 1.5 GiB hard limit per builder or server process (T8 is separate); aggregate of owned processes, including Chromium, at most min(4 GiB, 70% of available RAM). The aggregate is a safety budget, not a comparison; it may double-count shared pages. |
| Disk and evidence | 2 GiB of test-owned temp plus artifacts, counting every H-REAL root, copy, journal and trace; 256 MiB per generation file; 512 MiB evidence sub-budget; at most 3 failure traces plus representative success and forced-order traces. Mandatory failure evidence is never dropped silently. |
| Concurrency | ≤ 16 reader workers; ≤ 64 connections; ≤ 2 browser pages. DX-01 alone allows ≤ 256 sockets. No new work is launched after a limit is exceeded. |
| Generations and events | ≤ 16 generations and ≤ 64 events per ordinary H-REAL schedule, each phase in a fresh store. Four H-SWITCH files plus 15 switches are not publications. C-12 has its own exception. |
| On STOP | Save progress, phase and resource counters; terminate owned children; clean up owned files. |

---

## 9. Risks

| ID | Risk | Handling |
| --- | --- | --- |
| R1 | H-REAL pin cost grows with size (F2) | T3-R measured; a failure is a product performance finding (D4) |
| R2 | Real store cannot publish families (F1) | Labelled H-SWITCH evidence; H-REAL candidate-only cases |
| R3 | A valid `limit=100` can return 413 | Separate FX-WORST; the FULL recipe is bounded at ≤ 57,344 B per page (computed) |
| R4 | Unbounded connection threads | DX-01; D6 |
| R5 | Every UI row is rebuilt on each render | B-08 (T12), B-09 |
| R6 | 2 vCPU runners and image drift | Hardware record; approval bound to the runner class |
| R7 | Windows file sharing semantics | C-09b-W and C-10 per-OS expectations; BLOCKED only if the mutation is impossible |
| R8 | B10 intermittency during C.4 runs | Area E; no retry policy; a red run is investigated |
| R9 | The budget may prove insufficient | Report and stop; no LEAN substitution, smaller samples or widened limits |

---

## 10. Future implementation write-set (PROPOSED; not authorized by this document)

| Path | Change |
| --- | --- |
| `tests/toolvault_c4_support.py` | Not a test module. Recipe builders (§2), expected-output oracle, H-SWITCH, H-REAL wrapper ledger, mixed-generation detector, canary scanner, manifest snapshots. |
| `tests/test_toolvault_c4_support_selfcheck.py` | Detector self-controls (§1.4); scanner positive and negative controls |
| `tests/test_toolvault_c4_http.py` | A-01 to A-10, D-01 to D-09 (fast) |
| `tests/test_toolvault_c4_browser.py` | A-11 to A-13, C-05a and C-06 UI parts, D-10 |
| `tests/test_toolvault_c4_concurrency.py` | C-01 to C-11 |
| `tests/test_toolvault_c4_acceptance_policy.py` | §7 validator negative and positive controls |
| `tools/c4/toolvault_c4_workload.py` | Job 2 runner (§4) with BLOCKED support and records |
| `tools/c4/diagnostics/*.py` | §6 |
| `tools/ci/toolvault_c4_manifest.v1.json`, `tools/ci/toolvault_c4_thresholds.v1.json`, `tools/ci/toolvault_c4_acceptance.py` | §7 |
| `tools/ci/toolvault_required_tests.v3.json` | v2's 283 IDs unchanged + approved C.4 fast IDs. Windows-only 19 + 13 unchanged. `browser_modules` += `test_toolvault_c4_browser`. `browser_count` = 77 + new browser tests. `previous` = the v2 SHA-256. |
| `tools/ci/toolvault_ci_gate.py` | **Narrow change:** `DEFAULT_INVENTORY` → v3. No policy logic change. |
| `tests/test_toolvault_ci_gate_policy.py` | **Narrow change:** version and count assertions only (v3, 283 + N, previous = v2 digest, v2 history preserved, v3 = v2 + C.4 IDs). All 29 policy test IDs and their behaviour preserved. |
| `.github/workflows/toolvault-ci.yml` | Branch trigger only |
| `.github/workflows/toolvault-c4-workload.yml`, `.github/workflows/toolvault-c4-diagnostics.yml` | `workflow_dispatch` only; `contents: read`; pinned actions; §8 timeouts; artifact upload |

**Out of the write-set:**

- all of `toolvault/` (product, UI, schema, fixtures);
- every other existing test, including B10;
- any product defect or performance finding, which goes back to Friday separately.

---

## 11. What C.4 can and cannot prove

**Can prove**, given complete same-HEAD evidence:

- HTTP and Chromium correctness and bounded JSON over the frozen synthetic family workloads, under labelled H-SWITCH schedules;
- candidate-only real-store publication and pinning, the tested fault and crash boundaries, ledger and retry semantics, and fail-closed reads on unavailable or corrupt generations, on the tested OSes;
- non-disclosure of the specified synthetic hidden sentinels on exercised surfaces;
- latency and resource samples on recorded runner classes against thresholds approved beforehand.

**Cannot prove:**

- family publication through the real store;
- real-library intake or privacy;
- Maya runtime behaviour;
- universal path or secret detection;
- suitability beyond the measured profiles;
- adversarial or same-account isolation;
- power-loss durability;
- a universal connection bound;
- HTTP security beyond the accepted and diagnostic boundary;
- B10 elimination from successful repetitions;
- an enforced merge check (branch protection is unavailable).

---

## 12. Friday decision ledger

**Status legend:**

- **ACCEPTED**: confirmed in the C4-D0-A1 preamble ("Friday's decisions are preserved"), or fixed by source.
- **PROPOSED**: a candidate in this document.
- **REQUIRES FRIDAY APPROVAL**: must be approved before the stated gate.

**Blocks column:**

- **Impl** = blocks implementation authorization.
- **Final** = blocks final C.4 ACCEPT.

| ID | Status | Rule or candidate | Evidence basis | Blocks |
| --- | --- | --- | --- | --- |
| D1 | ACCEPTED | H-SWITCH (labelled harness) for family content; H-REAL for candidate-only real-store cases; never merged | F1; A1 preamble | — |
| D2 | ACCEPTED | FULL (200,003 rows) is the primary mandatory workload; W-OBS-25K is mandatory; LEAN (75,005) is diagnostic | §2; A1 preamble | — |
| D3 | REQUIRES FRIDAY APPROVAL | T1–T12, T3-F, T3-R, T10-RB, §8 budgets and STOP limits | §5, §8; no measurements | Final (thresholds); Impl (budgets and minutes) |
| D4 | ACCEPTED | A performance failure is a product finding; no post-hoc relaxation | A1 preamble | — |
| D5 | ACCEPTED | A valid oversized page → complete 413 (FX-WORST); the FULL recipe is bounded below the cap | F5; §2.1 computed bound | — |
| D6 | ACCEPTED as diagnostic; product policy open | No connection/idle requirement in C.4; DX-01 only | F6 | — (a product decision is separate) |
| D7 | ACCEPTED as diagnostic; product policy open | Stdlib HTML responses are out of the application oracle (DX-02) | F6 | — |
| D8 | ACCEPTED as diagnostic; product policy open | Absolute-form target: record current behaviour (expected 200 asset with an allowed authority) | F6; `urlsplit` | — |
| D9 | ACCEPTED | Relative path-like free text is syntactically allowed and public; D-03 is a syntactic check only | `_free_text` | — |
| D10 | REQUIRES FRIDAY APPROVAL | Three jobs (§8.1) plus the same-HEAD aggregate validator (§7) | A1 §8 | Impl |
| D11 | ACCEPTED | Memory via `/proc` `VmHWM` and Windows `PeakWorkingSetSize` (`ctypes`); unavailable → BLOCKED | A1 preamble | — |
| D12 | ACCEPTED (bounded) | B10 diagnostics only; 200-iteration targets per OS in 20-min batches; B10 unchanged and open | A1 §7 | Impl (minutes) |
| D13 | ACCEPTED | Thresholds bind to the recorded runner class; drift does not widen them | A1 §6 | — |
| W-SET | REQUIRES FRIDAY APPROVAL | §10, including the narrow gate and policy-test changes for inventory v3 | A1-10 | Impl |
| T1 | PROPOSED | `build_registry` ≤ 120 / 180 s, each of two builds | Provisional, D0 | Final |
| T2 | PROPOSED | Generation file ≤ 96 MiB | Provisional, D0 | Final |
| T3-F | PROPOSED | H-SWITCH acquisition p95 ≤ 1,500 / 2,500 ms | D0 T3, renamed | Final |
| T3-R | PROPOSED, **new** | H-REAL pin p95 ≤ 3,000 / 4,500 ms (W-OBS) | F2 cost components; no measurement | Final |
| T4 | PROPOSED | H1, C1, C2, G1 p95 ≤ 2,000 / 3,000 ms | Provisional, D0 | Final |
| T5 | PROPOSED | C3–C10 p95 ≤ 2,500 / 3,500 ms | Provisional, D0 | Final |
| T6 | PROPOSED | D1, D2, E1, E2 p95 ≤ 2,000 / 3,000 ms | Provisional, D0 | Final |
| T7 | PROPOSED | Full walk ≤ 10 / 15 min | Provisional, D0 | Final |
| T8 | PROPOSED | Server RSS high-water ≤ 512 MiB per scope | Provisional, D0 | Final |
| T9 | ACCEPTED (existing product limit) | JSON body ≤ 262,144 B | `MAX_RESPONSE` | Final (functional) |
| T10 | PROPOSED | Ingest ≤ 180 / 240 s, per ingest | Provisional, D0 | Final |
| T10-RB | PROPOSED, **new** | Rollback ≤ 180 / 240 s | Mirrors T10; no measurement | Final |
| T11 | PROPOSED | `control.sqlite` ≤ 64 MiB after 3 generations | Provisional, D0 | Final |
| T12 | PROPOSED | Maximum of 10 trials: first page ≤ 5 / 7 s; Load next at 600 ≤ 3 / 5 s | Provisional, D0 | Final |

No PROPOSED value is a PASS condition until it is APPROVED in `toolvault_c4_thresholds.v1.json` **before** the measured run (§7).

**STOP FOR FRIDAY REVIEW.**
