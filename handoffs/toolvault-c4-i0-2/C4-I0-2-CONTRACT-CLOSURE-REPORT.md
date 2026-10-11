# ToolVault C.4-I0.2 — Final Acceptance Contract Correction: report

**Status:** implemented on a separate branch; CI evidence is complete, including one preserved FAIL. **STOP FOR FRIDAY REVIEW.**

**No C.4 acceptance claim.** The validator **cannot** return ACCEPT in I0.2:
- A synthetic positive control gives CONTROL_PASS (exit 3).
- Any claimed real envelope gives NOT_COMPLETE (exit 1).

Nothing else was done:
- no workload (FULL, LEAN, W-OBS-25K) and no C.4-I1 tests;
- no live GitHub collector;
- no live intake, merge, PR change or deployment.

## 1. Identity

| Item | Value |
|---|---|
| Base (I0.1) | `a32695948a2064a62e28dd96bc8469191d636eff` |
| Independent FAIL addressed | `handoffs/toolvault-c4-i0-1-a1/C4-I0-1-INDEPENDENT-ACCEPTANCE.md` @ `8c859d4` (not merged) |
| Implementation branch | `codex/toolvault-c4-i0-2-contract-closure` |
| **Implementation SHA** | **`3c0b5825cb2180f529cd1c920a397e71fd83192c`** (one commit on top of I0.1) |
| `main` / PR #2 | untouched |

### Write set (`git diff a326959 3c0b582`; see `evidence/local/diff-stat.txt` and `narrow-edits.diff`)

| File | Change |
|---|---|
| `tools/ci/toolvault_c4_acceptance.py` | Typed constituents, fixture/HTTP identities, identity census, envelope + ZIP binding, ACCEPT removed |
| `tools/ci/toolvault_c4_manifest.v3.json` | **New** manifest version |
| `tools/ci/toolvault_required_tests.v5.json` | **New** inventory version |
| `tests/toolvault_c4_support.py` | H-REAL identity registry (`IDENTITY_KINDS`, `add_identity`, `real_input_identities`, `real_runtime_identities`) |
| `tests/test_toolvault_c4_support_selfcheck.py` | +3 tests |
| `tests/test_toolvault_c4_acceptance_policy.py` | All 29 I0.1 test IDs kept; +7 tests |
| `tools/ci/toolvault_ci_gate.py` | `DEFAULT_INVENTORY` → v5, plus its comment and docstring line |
| `tests/test_toolvault_ci_gate_policy.py` | Version/count/previous digest only (v5, 341, v4 digest) |
| `.github/workflows/toolvault-ci.yml` | One branch-trigger line |

Historical files are byte-identical to `a326959`: manifest v1/v2, thresholds v1/v2, inventories v1–v4. A test asserts the canonical hashes of v1 and v2. **Thresholds v2 is reused:** no threshold schema change was needed, and all 15 limit pairs are unchanged.

## 2. Reproduction of the four findings against I0.1 (unchanged `a326959`)

Script and output: `evidence/reproduce-i0-1/`. Each I0.1 row was run twice, with a synthetic and a claimed-external attestation.

| Finding | I0.1 input | I0.1 result |
|---|---|---|
| **01** (P1) | All constituents `null`; each of suite/fixtures/http/js/windows_only `null` on Windows | **CONTROL_PASS/3**, and **ACCEPT/0** with a claimed external attestation |
| **02** (P2) | Fixture files `unrelated-A/B` with digest `"x"`; 24 copies of `{"name":"same-one-check"}` | CONTROL_PASS/3 → **ACCEPT/0** |
| **03** (P2) | D02-ALL v2 spec | No source_id, operation_id or observation_id classes. A pure scanner over all 10 surfaces containing `fixture-source`, `op-a` and `obs-file` gives **PASS, 0 hits** |
| **04** (P2) | Embed the ZIP digest in the record it contains (3 rounds) | The digest never converges: each fix changes the bytes and so the ZIP digest (circular) |

## 3. Closure matrix

| Finding | Pri | Closure | Real CLI / test proof |
|---|---|---|---|
| **C4-I0.1-A1-01** Present null constituents bypass the gate | P1 | **CLOSED** | `test_cli_i02_constituent_type_controls` (76 CLI runs); every case gives FAIL/exit 1 |
| **C4-I0.1-A1-02** Counts substitute for fixture/HTTP identities | P2 | **CLOSED** | `test_cli_i02_fixture_identity_controls` ×11, `test_cli_i02_http_identity_controls` ×10, contract-schema subtests |
| **C4-I0.1-A1-03** H-REAL privacy omits source/operation/observation | P2 | **CLOSED** (contract, validator, support scanner) | `test_cli_i02_hreal_identity_controls` ×24; self-checks `RealIdentityCensusTests` ×3 |
| **C4-I0.1-A1-04** Circular record/ZIP digest | P2 | **CLOSED at contract/validator level.** External trust stays an open boundary (§7) | `ArchiveProvenanceTests` ×3 (real ZIPs, 21 tamper/identity subcases), `test_cli_attestation_controls` ×6 (envelope) |

### 01 — required constituent types
- Each applicable constituent must be a non-empty object with the exact key set frozen in `manifest v3 fast_constituents.schemas`. This also applies to:
  - nested `environment` objects;
  - every raw result row;
  - every HTTP check.
- `null`, `{}`, `[]`, strings, numbers, booleans and malformed nested objects each give a constituent-specific **FAIL/exit 1**, never CONTROL_PASS.
- The whole `constituents` value being non-object is also a FAIL.
- Coverage: on both OS profiles, each constituent individually and all of them replaced together.
- `tests_run` and counts are recomputed from the rows.
- `github_run` must agree across the constituents and with the envelope job's run.

### 02 — fixture and HTTP identities
Fixtures:
- Exactly the two paths in `toolvault_ci_gate.FIXTURES`.
- Per-file keys exactly `{worktree_sha256, blob_sha256, eol, text_attr}`.
- Both digests are 64-hex and equal; `text_attr` is `unset`; `eol` contains `w/lf`.
- `catalog_fingerprint` is `{source-python: sample digest}`, `preview_status` is the integer 200, and `preview_source_revision` equals the sample digest.

HTTP:
- The 24 `cmd_http` check identities are frozen verbatim in manifest v3. They were taken from CI run 38173786554 and are identical on both OSes.
- Each check is exactly `{check, ok, observed}`.
- Duplicates, missing checks and replaced checks are rejected.
- Each check's `observed` must have its kind's shape and be consistent with `ok`:

  | Kind | Rule |
  |---|---|
  | alias | `ok` ⇔ status 200 and same bytes |
  | 404 / 405 | `ok` ⇔ that status |
  | empty-query | marked 200 |
  | `?x=1` | value as recorded |
  | 503 | status 503 |

- Counts are recomputed, and contradictions are rejected.

The W3 gate logic is unchanged. **Producer compatibility proof:**
- The I0.2 constituent checks run over the actual downloaded CI records of run 38178603774 at the final HEAD (inventory v5): 0 problems on Linux and on Windows (`evidence/after-i0-2/real-producer-final.json`).
- The same check over run 38173786554 at I0.1 HEAD with inventory v4 also gives 0 problems.
- A duplicated real HTTP check is rejected in both cases.

### 03 — H-REAL identity census
- D02-ALL (manifest v3) separates:
  - `stored_fields`: the 6 stored-field canaries, read back from SQLite;
  - `input_identities`: `batch.source_id`, `batch.root_id`, `batch.operation_id`, `observation.observation_id`, `provenance.provenance_id`, `provenance.local_ref_id`;
  - `runtime_identities`: `store_root_name`, `generation_file_name`, `generation_id`, `store_id`.
- The contract check requires every H-REAL privacy subcase to list all 10 identity classes, and rejects identity classes on H-SWITCH subcases.
- The validator requires a positive count for each class. An extra class fails, so `file_candidate.candidate_id` cannot substitute for observation IDs. The legacy `dynamic_sentinels` key fails.
- Support: `real_input_identities(batch)` takes tokens from the Batch itself. `real_runtime_identities(store, …)` takes them from the real store (root dir, `gen-*.sqlite`, generation ID, `store-…`). `add_identity` rejects a token already registered under another class.
- Self-checks run on a real candidate-only GenerationStore:
  1. With the complete registry, real public bodies (catalog, categories, an error text, routes) give PASS with 0 hits. Intentionally public text is not a leak.
  2. Each token of all 10 classes planted alone is detected as its own class.
  3. Omitting each class fails.
- **No product leakage is claimed or observed.**

### 04 — non-circular provenance
- **Producer payload v3** (`toolvault-c4-evidence`):
  - contains suite, OS, source SHA, manifest/threshold identities, process, results, constituents (fast) and environment (workload);
  - has **no provenance key**; a v2-style `provenance` key is rejected;
  - is never rewritten after upload.
- **Collector envelope v1** (`toolvault-c4-collector-envelope`, collector-owned):
  - top level: synthetic flag, repository, head_sha, collector `{name, source_commit, schema_version, collected_at}`;
  - runs `{run_id, workflow, event, run_attempt, conclusion}`;
  - jobs `{job_id, run_id, run_attempt, name, suite, os, head_sha, conclusion}`;
  - artifacts `{artifact_id, name, job_id, suite, os, zip_sha256, zip_bytes, members[{path, sha256, bytes}]}`.
- **The validator:**
  - rehashes every supplied ZIP and matches it to exactly one artifact by digest and size;
  - opens the ZIP and rejects duplicate, extra, directory, absolute, `..`, `\` and `:` entries;
  - requires exactly one member at `c4-evidence-{suite}-{os}.json` in artifact `c4-evidence-{suite}-{os}`;
  - rehashes the **exact member bytes**, then parses them strictly;
  - binds the payload suite/OS to the artifact and job, payload and job SHA to the envelope HEAD, and the fast constituent run to the job's run;
  - accepts attempt 1 only, with successful runs and jobs.
- Loose payload files are never authenticated (NOT_COMPLETE).
- Local test with real ZIPs (`ArchiveProvenanceTests`):
  - the round trip validates;
  - payloads are byte-identical before and after packaging, and no payload contains its own ZIP digest;
  - these are rejected: one-byte ZIP tamper; one-byte payload tamper (with the ZIP rehashed by the "attacker", and with the old envelope); wrong envelope HEAD; wrong job HEAD; wrong OS; wrong or unknown job; wrong artifact name; wrong member path; attempt 2; failed job; shared ZIP digest; incomplete collector identity; non-boolean synthetic flag; duplicate entries; extra entry; parent-path entry; archive supplied twice; archive missing.

## 4. Trust boundary (as instructed)

- A self-declared `synthetic:false` or method/collector name is **not** proof of authentication.
- `evaluate()` adds INCOMPLETE "external collector authentication is not implemented or authorized … no ACCEPT is possible" to every non-synthetic envelope. It also fails closed if ACCEPT were ever computed.
- **ACCEPT is unreachable in I0.2.**
- The live collector design (the review's items 1–8) is recorded in manifest v3 `evidence_contract.collector_design`. It was not implemented.

## 5. CLI results (real `toolvault_c4_acceptance.py` subprocess)

After the fix, every I0.1 counterexample fails through the CLI; a stale ACCEPT output file was overwritten each time (`evidence/after-i0-2/after-i02.json`):

| Input | Synthetic envelope | Claimed-real envelope |
|---|---|---|
| Complete synthetic set | **CONTROL_PASS / 3** | **NOT_COMPLETE / 1** (trust boundary) |
| All constituents null | FAIL / 1 "constituent suite is not a non-empty object" | FAIL / 1 |
| Each constituent null (Windows) ×5 | FAIL / 1, constituent-specific | FAIL / 1 |
| Unrelated fixture files | FAIL / 1 "fixtures paths [...] are not exactly [...]" | FAIL / 1 |
| 24 copies of one HTTP check | FAIL / 1 "checks are not a list of {check, ok, observed}" | FAIL / 1 |
| D02 without source/operation/observation | FAIL / 1 "input identity batch.source_id not registered/covered" | FAIL / 1 |

All I0.1 controls are preserved: tasks A–F, numerics, strict JSON, schema, stale output. The policy suite has 36 tests (29 I0.1 IDs + 7 new) plus 22 self-checks.

## 6. Contract and inventory versions

| Artifact | Version | Identity |
|---|---|---|
| Manifest | **v3** | canonical `ac8091aba30d2594967a33903a2a9b56e742020d4331a57223a0c6cce18ca373`; supersedes v2 `4387f661…` |
| Thresholds | v2 (reused) | `c9a78e451150d608c3a30cc93566012a1352554cad5aeb41e32a784aa4205362` |
| Inventory | **v5 = 341** | `8c645145a02d1b8fa914b396d87aba384aa1bd486e7a92455be5decdf00af336` = all 331 v4 IDs + 3 self-check + 7 policy tests |

Mandatory subcases are unchanged from v2:
- **832 result slots**, 416 per OS (380 fast + 36 workload);
- **329 vector subcases per OS**;
- same `mandatory_records_sha256`.

**Change from 832: 0.** Only the per-subcase privacy and evidence requirements changed. The gate's XFAIL, raw-SKIP and required-ID policies are untouched.

## 7. CI evidence (final HEAD `3c0b582`)

| Run | Event | Attempt | Linux | Windows | Conclusion |
|---|---|---|---|---|---|
| **38177891009** | push | 1 (only) | PASS: 309 + 32 SKIP, HTTP 24/24, fixtures, JS 46/46 | **FAIL**: 340 PASS + **1 ERROR = B10** `test_b10_detail_from_old_revision_is_rejected` (Locator.click timeout, element not stable then detached). Fixtures, Windows-only 32/32 and HTTP 24/24 PASS; JS skipped after the failed step | **failure** |
| **38178603774** | workflow_dispatch (new complete run) | 1 (only) | PASS: 309 + 32 SKIP, HTTP 24/24, fixtures, JS 46/46 | PASS: 341/341, Windows-only 32/32, HTTP 24/24, fixtures, JS 46/46 | **success** |

- **The B10 failure is preserved, not hidden.**
  - Run 38177891009 was **not rerun**; its attempt-1 artifacts and the Windows job log are stored under `evidence/ci/run-38177891009/attempt-1/`.
  - Following the attempt-1-only rule, I dispatched a **new complete workflow run** rather than a rerun.
- No I0.2 code is involved in this failure: B10 source and product are unchanged, and the same signature appeared before.
- Running B10 tally on Windows: **3 of 10 failed** (W3.2 attempt 1, I0 attempt 1, I0.2 run 38177891009). Linux: 0 of 10.
- Artifacts:

  | Run | Artifact | ID | Digest |
  |---|---|---|---|
  | 38177891009 | gate-linux | 11716242519 | `sha256:cbae9aae…` |
  | 38177891009 | gate-windows | 11717001653 | `sha256:909df961…` |
  | 38178603774 | gate-linux | 11717047390 | `sha256:483f8622…` |
  | 38178603774 | gate-windows | 11717261965 | `sha256:f499ad99…` |

  These are API digests: the artifacts were downloaded with `gh` but the ZIPs were not re-hashed locally.

Local Linux run before the commit (container, not CI): suite 309 + 32 SKIP, fixtures PASS, HTTP 24/24, JS 46/46.

## 8. Remaining limitations

1. **External trust is open by design.** No collector exists, and ACCEPT is unreachable until a trusted GitHub collector and an independent verification boundary are separately authorized. The envelope proves byte consistency only.
2. Producers of C.4 payloads, including a structured JS record and request/pin/privacy ledgers, are I1 work. Payload v3 is exercised only by synthetic controls and by the real W3 gate records used as constituents.
3. The fixture checks freeze paths and consistency, not the blob hashes themselves. Pinning fixture content is a possible later contract choice.
4. Hashes inside payloads authenticate bytes, not the truth of the assertions they contain.
5. B10 / W3.2-A1-01 stays **OPEN / DEFERRED P3**, with 3/10 Windows failures. The E-01…E-05 diagnostic entry gate is recommended before I1 browser work and needs Friday's decision.

**STOP FOR FRIDAY REVIEW.**
