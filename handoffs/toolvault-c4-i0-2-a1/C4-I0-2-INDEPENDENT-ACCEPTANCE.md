# ToolVault C.4-I0.2-A1 — Independent Contract Closure Review

**Reviewer:** CODEX / independent backend reviewer  
**Review date:** 2026-10-12  
**Authorization:** REVIEW ONLY / TAKE=0  
**Overall verdict: FAIL for complete I0.2 contract closure; HOLD B10 diagnostic execution pending the two P2 corrections below.**  
**STOP FOR FRIDAY REVIEW.**

The four original counterexamples have been addressed. Independent CLI challenges nevertheless produce **CONTROL_PASS / exit 3 for malformed nested evidence and for a ZIP member whose raw name is not the declared path**. These violate this review's explicit contract. No remaining route to **ACCEPT / exit 0** was found: the new external-trust guard deliberately prevents it.

## 1. Baseline, scope and dispositions

- Implementation reviewed: [`3c0b5825cb2180f529cd1c920a397e71fd83192c`](https://github.com/VladChok/maya-toolkit/commit/3c0b5825cb2180f529cd1c920a397e71fd83192c), one commit above I0.1 `a32695948a2064a62e28dd96bc8469191d636eff`.
- Implementation report resolved and read at [`3c62ff600760a60d27f988d2a47c47331b6a4033`](https://github.com/VladChok/maya-toolkit/blob/3c62ff600760a60d27f988d2a47c47331b6a4033/handoffs/toolvault-c4-i0-2/C4-I0-2-CONTRACT-CLOSURE-REPORT.md).
- Original findings: [I0.1 independent FAIL at `8c859d4`](https://github.com/VladChok/maya-toolkit/blob/8c859d46af62ad0ebfce471b4dd463a88dd13593/handoffs/toolvault-c4-i0-1-a1/C4-I0-1-INDEPENDENT-ACCEPTANCE.md).
- This branch is based directly on the implementation and adds only this review report.

| Item | Independent disposition | Closure / remaining condition |
|---|---|---|
| C4-I0.1-A1-01, null fast constituents | **CONDITIONAL** | Original P1 null bypass is closed. The broader mandatory requirement to reject malformed nested constituents is not closed: new C4-I0.2-A1-01, P2. No P1 is carried forward. |
| C4-I0.1-A1-02, fixture / HTTP identities | **CONDITIONAL** | Exact path and HTTP-ID sets are enforced, and the old substitutions fail. SHA/EOL field validation still admits malformed or contradictory fixture evidence: C4-I0.2-A1-01. |
| C4-I0.1-A1-03, H-REAL census | **ACCEPT at contract/helper scope** | All six input and four runtime identity classes are present, independently detectable and mandatory. This is not an executed D-02 privacy proof. See the bounded I1 integration note below. |
| C4-I0.1-A1-04, circular record / ZIP digest | **CONDITIONAL** | Circularity is removed and ordinary ZIP tampering is rejected. Exact raw member-path binding is incomplete: C4-I0.2-A1-02, P2. |
| Inventory v5 / preserved contracts | **ACCEPT** | 341 unique required IDs; all 331 v4 IDs preserved; thresholds and historical versions unchanged. |
| Actual CI evidence | **ACCEPT as evidence for each recorded run** | Failed run retained; separate successful attempt-1 run corroborated, including independently rehashed ZIPs. This does not supersede source findings. |
| External-trust boundary | **ACCEPT for the fail-closed I0.2 boundary** | Claimed real evidence cannot yield ACCEPT. An authenticated collector remains unimplemented and unverified. |
| B10 / W3.2-A1-01 | **OPEN / DEFERRED P3** | Successful new run does not close any historical failure. |
| Next stage | **HOLD** | Friday's approval of bounded E-01…E-05 is preserved, but its prerequisite—independent I0.2 closure—is not yet satisfied. |

Review activities were pinned-source reads, GitHub read-only API/log/artifact retrieval, bounded policy CLI controls, byte/hash checks and pure scanner controls. No product, UI, test or workflow file was changed; no CI run, workload, browser diagnostic, live intake, merge or PR action was performed. Local controls ran on Python **3.12.14 / Windows**; hosted evidence uses Python **3.13.16**. These are separate evidence classes.

## 2. Authorized write set and versions

The [baseline comparison](https://github.com/VladChok/maya-toolkit/compare/a32695948a2064a62e28dd96bc8469191d636eff...3c0b5825cb2180f529cd1c920a397e71fd83192c) contains exactly the nine implementation-report files:

| File | Verified scope |
|---|---|
| `tools/ci/toolvault_c4_acceptance.py` | Constituent, census and envelope validation |
| `tools/ci/toolvault_c4_manifest.v3.json` | New version |
| `tools/ci/toolvault_required_tests.v5.json` | New version |
| `tests/toolvault_c4_support.py` | Identity helpers and scanner registration |
| `tests/test_toolvault_c4_support_selfcheck.py` | Three new required tests |
| `tests/test_toolvault_c4_acceptance_policy.py` | Seven new required tests; 29 prior IDs preserved |
| `tools/ci/toolvault_ci_gate.py` | Default inventory v5 and comments only |
| `tests/test_toolvault_ci_gate_policy.py` | Inventory version, count and preceding digest expectations |
| `.github/workflows/toolvault-ci.yml` | One branch-trigger line |

Git tree comparison confirms no product/UI/B10 changes. Manifest v1/v2, thresholds v1/v2 and inventories v1–v4 retain their exact Git blob identities. B10's containing file retains blob `0ede5de119d2d5571a19b736f83ff78cdf85e115`.

Independent enumeration gives **832 mandatory OS-specific result slots: 416 per OS, comprising 380 fast + 36 workload**. These are logical result slots, not 832 Python tests. Vector counts remain **329 per OS**: A-01 86, A-05 75, A-06 7, A-07 9, A-09 36, D-03 44, D-06 58, D-07 14.

| Contract | Independently checked identity |
|---|---|
| Manifest v3 canonical SHA-256 | `ac8091aba30d2594967a33903a2a9b56e742020d4331a57223a0c6cce18ca373` |
| Thresholds v2 canonical SHA-256 | `c9a78e451150d608c3a30cc93566012a1352554cad5aeb41e32a784aa4205362` |
| Inventory v5 required-ID SHA-256 | `8c645145a02d1b8fa914b396d87aba384aa1bd486e7a92455be5decdf00af336` |

Threshold v2's **15 numerical limit pairs** are unchanged, including the split T3-F/T3-R, T10/T10-RB and T12a/T12b. No measurements or threshold relaxation are inferred. Inventory v5 has 341 unique IDs, exactly v4's 331 plus ten, retaining the preceding inventory chain. The ten additions are seven acceptance-policy tests (three ArchiveProvenanceTests and four I0.2 ValidatorCliTests) and three RealIdentityCensusTests. The 32 Windows-only identities remain 19 handle-walker + 13 GenerationStore; the six browser modules still account for 77 required tests.

## 3. Remaining findings and concrete counterexamples

### C4-I0.2-A1-01 — P2 — Nested values are not fully typed; malformed constituents and attempt values yield CONTROL_PASS

**Sources:** [tools/ci/toolvault_c4_acceptance.py:741](https://github.com/VladChok/maya-toolkit/blob/3c0b5825cb2180f529cd1c920a397e71fd83192c/tools/ci/toolvault_c4_acceptance.py#L741-L746), [tools/ci/toolvault_c4_acceptance.py:813](https://github.com/VladChok/maya-toolkit/blob/3c0b5825cb2180f529cd1c920a397e71fd83192c/tools/ci/toolvault_c4_acceptance.py#L813-L854), [tools/ci/toolvault_c4_acceptance.py:898](https://github.com/VladChok/maya-toolkit/blob/3c0b5825cb2180f529cd1c920a397e71fd83192c/tools/ci/toolvault_c4_acceptance.py#L898-L905), [tools/ci/toolvault_c4_acceptance.py:633](https://github.com/VladChok/maya-toolkit/blob/3c0b5825cb2180f529cd1c920a397e71fd83192c/tools/ci/toolvault_c4_acceptance.py#L633-L643). The test named “malformed nested” only replaces the entire environment with null, or adds an unknown JS field: [tests/test_toolvault_c4_acceptance_policy.py:1005](https://github.com/VladChok/maya-toolkit/blob/3c0b5825cb2180f529cd1c920a397e71fd83192c/tests/test_toolvault_c4_acceptance_policy.py#L1005-L1040). It does not exercise the nested scalar domains below.

Each mutation was independently repackaged into real ZIPs with correct outer hashes, then submitted to the actual CLI with `--expected-sha 3c0b5825cb2180f529cd1c920a397e71fd83192c`. All other evidence was a complete synthetic positive control. Every row below returned **exit 3, JSON CONTROL_PASS, problems []**:

| Mutation | Why it is not valid typed evidence |
|---|---|
| Windows fixture entry `eol = ["w/lf"]` | Array passes because EOL is converted with `str()`. |
| Catalog fixture's `worktree_sha256 = blob_sha256 = int("1" * 64)` | A JSON integer passes the hex test after string coercion. SHA-256 fields must be strings. |
| Fixture EOL `"i/crlf w/crlf not-w/lf"` | Substring membership finds `w/lf` inside `not-w/lf`, despite the actual worktree token saying CRLF. |
| Nested gate environments `machine = []` | Exact key sets do not validate this field's type. `core.autocrlf` is similarly absent from the scalar checker. |
| One Linux suite row `seconds = -1` | Numeric type alone admits an impossible duration. |
| Windows-only `tests_run = 32.0` | Numeric equality accepts a float where an integer count is required. |
| Every envelope run and job `run_attempt = true` | Python membership/equality treats True as 1; the declared attempt-1 contract is not strictly typed. |

**Impact:** malformed evidence can be presented as a successful policy control. Fixture EOL and digest assertions are weaker than the report's typed-constituent claim. The envelope attempt rule also needs a type check. This is a **P2 contract-validation defect**, not a demonstrated product corruption or an external ACCEPT bypass: the global trust guard still blocks ACCEPT.

**Closure criteria:**

1. Require strings before full-string SHA checks; do not coerce arbitrary JSON values. Validate EOL as producer tokens, including exact worktree token `w/lf`, and reject contradictory worktree tokens.
2. Specify and enforce each nested environment field's type; allow legitimate producer values such as `core.autocrlf="(unset)"` and a boolean `worktree_clean=false`. This finding does not require a clean worktree after evidence files have been created.
3. Require nonnegative finite durations, actual integer count fields and actual integer attempt fields, excluding booleans and floats. Keep strict JSON's existing nonfinite-number rejection.
4. Add actual CLI controls for these mutations on each applicable OS profile, including stale output replacement. Every malformed case must produce JSON FAIL / exit 1 with a specific diagnostic; valid downloaded producer records and the synthetic baseline must continue to validate.
5. Reconcile affected manifest wording with the stricter contract without rewriting historical versions. The numerical acceptance limits need no change.

### C4-I0.2-A1-02 — P2 — ZIP member checks compare a sanitized filename, allowing a raw NUL-suffixed name

**Source:** [tools/ci/toolvault_c4_acceptance.py:697](https://github.com/VladChok/maya-toolkit/blob/3c0b5825cb2180f529cd1c920a397e71fd83192c/tools/ci/toolvault_c4_acceptance.py#L697-L712).

The validator compares `ZipInfo.filename` to the envelope. Python retains the raw name in `orig_filename`, but truncates `filename` at NUL. The same behavior is present in the hosted runtime's [CPython 3.13.16 implementation](https://github.com/python/cpython/blob/v3.13.16/Lib/zipfile/__init__.py#L343-L392).

**Executed counterexample:** create one member named `c4-evidence-fast-linux.jsonTAIL`, then replace that name in both ZIP headers with the same-length bytes `c4-evidence-fast-linux.json\0AIL`. Keep the envelope's declared member path `c4-evidence-fast-linux.json`, preserve member data/hash/size, and recompute the ZIP hash/size. The actual CLI returns **CONTROL_PASS / 3 / problems []**.

Inspection of the supplied ZIP yields:

```text
orig_filename = 'c4-evidence-fast-linux.json\x00AIL'
filename      = 'c4-evidence-fast-linux.json'
```

Thus the raw member path is different from the declared path even though the sanitized comparison passes. The local execution was on 3.12.14; 3.13.16 source corroborates the same normalization, rather than representing a second local execution.

**Impact:** incomplete exact-member/ambiguity enforcement in the new envelope contract. No extraction or arbitrary filesystem write occurs; this is not a path-traversal claim. The immutable byte hashes still match, and the external guard still prevents ACCEPT.

**Closure criteria:** validate the raw/original name before accepting any normalized name; reject NUL/control-bearing names and any normalization that changes the approved member path. Compare the original name to the exact declared ASCII path and preserve duplicate, extra-member, directory, traversal and header-consistency rejection. Add a real ZIP + actual CLI regression for this archive, assert FAIL / 1 with a path-specific diagnostic, and retain the valid byte-preserving round trip.

## 4. Required-constituent controls and exact HTTP / fixture identity

The original null bypass is fixed: presence is distinct from validity. Missing constituents produce INCOMPLETE/NOT_COMPLETE; present non-object or empty objects produce FAIL. The required name set is suite/fixtures/http/js on Linux and those four plus Windows-only on Windows; an inapplicable Linux Windows-only object also fails. Raw suite rows are re-evaluated against inventory v5 rather than trusting a reported PASS. JS requires 46/46 with no fail/skip/todo/cancel; Windows-only requires the exact 32 IDs. Sources: [tools/ci/toolvault_c4_acceptance.py:766](https://github.com/VladChok/maya-toolkit/blob/3c0b5825cb2180f529cd1c920a397e71fd83192c/tools/ci/toolvault_c4_acceptance.py#L766-L911).

I independently reran **ten existing focused policy test methods**, all passing: the four I0.2 CLI-control methods, CLI exit/attestation controls, constituent/provenance controls and the three ArchiveProvenanceTests. The I0.2 constituent method executes 76 CLI cases across both profiles; fixture/HTTP/census methods execute 11/10/24. The archive class exercises real ZIP bytes, including 21 tamper/identity subcases; it is not entirely CLI-based. The separate CLI attestation controls and the independent NUL-archive challenge exercise the subprocess boundary. Deliberately failing inputs inside these tests are expected controls.

Independent additional runs comprised a valid baseline, claimed-real envelope, explicit null constituent, the seven mutations in finding 01, the NUL archive, and two HTTP observation-limit probes: **13 distinct CLI cases**. Appendix A's seven-case reproduction was also replayed successfully. Baseline returned CONTROL_PASS/3; claimed real returned NOT_COMPLETE/1 with the authentication diagnostic; explicit null returned FAIL/1 naming `constituent suite`. No additional run returned ACCEPT. A stale `{"verdict":"ACCEPT"}` output was overwritten before each result was read.

### Fixture identity

The path set is exactly `toolvault_ci_gate.FIXTURES`:

- `toolvault/fixtures/catalog-v0.1.json`
- `toolvault/fixtures/sources/sample.py.txt`

Extra/substituted/missing paths, incomplete entries, unequal worktree/blob hashes, wrong text attributes, ordinary CRLF evidence, mismatched source fingerprint and non-200 or wrong-revision preview are rejected. The scalar/EOL exceptions are explicitly recorded as finding 01; they prevent unconditional closure.

The downloaded CI fixture records have matching worktree/blob hashes, LF worktree evidence, text attribute `unset`, and preview HTTP 200 at the source fingerprint on both OSes. Windows records explicitly state `core.autocrlf=true`.

**Later contract pin recommendation:** add an approved path-to-blob-SHA-256 map to the next authorized contract revision, retaining historical files. Independently hashing the pinned Git blob contents gives:

| Path | SHA-256 to review and pin |
|---|---|
| `toolvault/fixtures/catalog-v0.1.json` | `672c381519d4b57b0aa78cf15272be00d2790257bd01b8dea4d895f8703463c8` |
| `toolvault/fixtures/sources/sample.py.txt` | `3988bcd0aa5fca5b6718c0110ea9faa6d9512b66cc80faf02bd0f61143548cff` |

Require the producer's committed and worktree byte hashes to equal these approved values; the future trusted collector must independently bind them to the selected HEAD. Current equality authenticates no fixture content by itself. No fixture changes are requested in this review.

### Independent reconstruction of the 24 HTTP IDs

I reconstructed the IDs from the producer's loops and format strings, [tools/ci/toolvault_ci_gate.py:323](https://github.com/VladChok/maya-toolkit/blob/3c0b5825cb2180f529cd1c920a397e71fd83192c/tools/ci/toolvault_ci_gate.py#L323-L374), independently of the manifest list. The resulting ordered list and kind mapping exactly match manifest v3 and every downloaded HTTP record from both runs:

| Group | Exact construction | Count |
|---|---|---:|
| Aliases | `{label} alias {alias} serves the same allow-listed bytes`: registry `/%72egistry.html`; registry `/browser/adapters/registry/%69ndex.js`; fixture `/%61pp.js` | 3 |
| Denied static paths | `{label} {path} is not served`: registry `/%61pp.js`; fixture `/%72egistry.html`; registry `/browser/adapters/registry/%2e%2e/index.js`; registry `/%2e%2e/backend/read_api.py`; registry `/browser/package.json`; fixture `/fixtures/catalog-v0.1.json` | 6 |
| Empty query | `{label} empty query marker equals no query`, labels registry and fixture | 2 |
| Non-empty query | `{label} non-empty static query rejected`, same labels | 2 |
| Read-only methods | `{label} {method} is read-only 405`, both labels × POST/PUT/PATCH/DELETE/OPTIONS | 10 |
| Unavailable store | `unavailable Registry is 503 without fixture fallback` | 1 |

All 24 are unique. Duplicate, missing and substituted checks fail independently of the total PASS count.

**What observations prove:** 404/405 values and alias status/same-byte boolean can be checked against their recorded predicates. Alias `canonical` status is typed but not required to be 200 by the existing producer predicate. Empty-query observations store statuses but omit the producer's byte-equality result. The non-empty query stores only `"?x=1"`, not the returned 400. Unavailable-store observation stores 503, omitting the body predicates for `catalog_unavailable` and absence of fixture fallback.

Accordingly, the independent probes `alias canonical=500` and `empty-query plain=500` still produce CONTROL_PASS. These expose the **documented W3 observation boundary**, not a new count/identity bypass: this review does not silently strengthen the old producer's predicate. The source/log evidence and a trusted execution boundary are needed for omitted predicates. Before treating future payloads as independently replayable HTTP proof, record the relevant statuses and body-equality/error/fallback observations explicitly. Source: [tools/ci/toolvault_c4_acceptance.py:749](https://github.com/VladChok/maya-toolkit/blob/3c0b5825cb2180f529cd1c920a397e71fd83192c/tools/ci/toolvault_c4_acceptance.py#L749-L763).

## 5. H-REAL census closure and integration boundary

D02-ALL has exactly these classes in [tools/ci/toolvault_c4_manifest.v3.json:4192](https://github.com/VladChok/maya-toolkit/blob/3c0b5825cb2180f529cd1c920a397e71fd83192c/tools/ci/toolvault_c4_manifest.v3.json#L4192-L4243):

| Namespace | Required classes |
|---|---|
| Input, six | `batch.source_id`, `batch.root_id`, `batch.operation_id`, `observation.observation_id`, `provenance.provenance_id`, `provenance.local_ref_id` |
| Runtime, four | `store_root_name`, `generation_file_name`, `generation_id`, `store_id` |

These are separate from the six D-02 stored-field canaries. Contract validation requires the exact identity lists for H-REAL; H-SWITCH does not inherit them. Result validation requires each identity's positive coverage, rejects extra/substituted classes and rejects the legacy `dynamic_sentinels` substitute. The CLI omission/zero-coverage and planted-hit controls pass as negative controls.

`real_input_identities` reads the actual Batch, including observation IDs and generation provenance, rather than deriving observation IDs from candidates. `real_runtime_identities` reads the owned store directory, store ID and supplied generation IDs. Its file enumeration excludes control/lock/journal/WAL/SHM files, but does not itself enforce a `gen-*.sqlite` glob; I1 must record the owned store's actual generation-file set, including relevant previously published generations. Registration rejects unknown/empty classes, and matching records the owning identity class. Source: [tests/toolvault_c4_support.py:391](https://github.com/VladChok/maya-toolkit/blob/3c0b5825cb2180f529cd1c920a397e71fd83192c/tests/toolvault_c4_support.py#L391-L467).

I independently exercised the pure scanner with Batch-shaped input values and four runtime sentinel classes: **13 individual tokens across all ten classes were detected when planted one at a time; omitting each of the ten required classes failed**. These controls did not create a Registry or execute workload. The three new hosted self-checks additionally use a real candidate-only store; all three passed on all four jobs.

**Limits:** those self-checks use constant `STORED` counts, disable the designated public control for the identity-specific report, scan real adapter catalog/categories, and supply constructed detail/error text. They prove helper identity behavior, not direct SQLite read-back of all D-02 hidden canaries, all required privacy surfaces, actual HTTP detail/error traffic or full D-02 acceptance. Source: [tests/test_toolvault_c4_support_selfcheck.py:310](https://github.com/VladChok/maya-toolkit/blob/3c0b5825cb2180f529cd1c920a397e71fd83192c/tests/test_toolvault_c4_support_selfcheck.py#L310-L388). No planted-token result is evidence of actual product leakage.

**C4-I0.2-A1-03 — P3 / I1 integration prerequisite, not a B10 blocker:** `add_identity` rejects a token already registered as a stored canary. A legitimate H-REAL root can be both `file_candidate.root_id` and `batch.root_id`. Independently:

```python
scanner = CanaryScanner({"file_candidate.root_id": "fixture-root"}, PUBLIC_CONTROLS)
scanner.add_identity("input", "batch.root_id", {"fixture-root"})
# SupportError: identity token 'fixture-root' is already registered under another class
```

Before implementing D-02, explicitly design alias-aware registration/counting or a documented deduplicated scan registration with separately verified stored-field and identity coverage. Test this legitimate alias without allowing one missing identity class to substitute for another. Keep the actual stored-value read-back requirement. The current identity self-check uses different generic hidden tokens and therefore does not resolve this integration detail. This bounded note does not reopen the original missing-class finding or imply that B10 requires H-REAL privacy work.

## 6. Non-circular envelope and external trust

Payload v3 has no post-upload provenance field. The record is serialized before packaging; the envelope independently contains archive and member identity. The round-trip test verifies byte preservation; old payload `provenance` is rejected. Sources: [tests/test_toolvault_c4_acceptance_policy.py:146](https://github.com/VladChok/maya-toolkit/blob/3c0b5825cb2180f529cd1c920a397e71fd83192c/tests/test_toolvault_c4_acceptance_policy.py#L146-L211), [tests/test_toolvault_c4_acceptance_policy.py:545](https://github.com/VladChok/maya-toolkit/blob/3c0b5825cb2180f529cd1c920a397e71fd83192c/tests/test_toolvault_c4_acceptance_policy.py#L545-L645), [tools/ci/toolvault_c4_acceptance.py:450](https://github.com/VladChok/maya-toolkit/blob/3c0b5825cb2180f529cd1c920a397e71fd83192c/tools/ci/toolvault_c4_acceptance.py#L450-L455).

The validator rehashes supplied ZIP bytes, matches digest and length to one artifact, checks member bytes before strict JSON parsing, and binds suite/OS/HEAD through artifact/job/payload. Duplicate artifacts or suite/OS ownership, duplicate/foreign/missing ZIPs, changed member data, wrong names, wrong job/OS/HEAD and attempt 2 are rejected in the focused controls. This removes the circular digest requirement. Finding 02 and finding 01's attempt typing are the remaining qualifications.

Actual downloaded GitHub artifacts in this review are **W3 gate-* archives**, with three or four constituent JSON files each. They are not claimed to be completed C.4 payload-v3 artifacts. The envelope round-trip controls use real ZIP encoding of synthetic C.4 records. No C.4 workload producer or trusted collector has run.

**Trust verdict:** the actual CLI on complete, correctly hashed but fabricated `synthetic:false` evidence gives **NOT_COMPLETE / exit 1**, with:

> external collector authentication is not implemented or authorized

This is enforced for every claimed-real envelope, with an additional guard against any computed ACCEPT: [tools/ci/toolvault_c4_acceptance.py:559](https://github.com/VladChok/maya-toolkit/blob/3c0b5825cb2180f529cd1c920a397e71fd83192c/tools/ci/toolvault_c4_acceptance.py#L559-L574). A collector name such as `github-api-download-sha256` cannot change that result. Missing envelope/attestation is also insufficient. A valid synthetic envelope yields only CONTROL_PASS/3. The new findings concern incorrect CONTROL_PASS, not a successful external ACCEPT.

Keep the reviewed future collector boundary: read-only GitHub API access; independent ZIP downloads and SHA-256 recomputation; exact contained-record byte verification; expected repository/workflow/run/attempt/job/HEAD/OS binding; attempt **1 only**; a separate permanent record of failed runs and reruns; and authenticated provenance of the collector's output or an explicit trusted human verification boundary. Producer-supplied names and internally consistent hashes cannot authenticate their own origin. Do not remove the guard merely because a JSON envelope is internally consistent.

## 7. Actual CI, including the failed run

The API identifies both runs with exact HEAD `3c0b5825cb2180f529cd1c920a397e71fd83192c`, workflow ID **381332322**, path `.github/workflows/toolvault-ci.yml`. Each run's `run_attempt` is **1**; the all-attempt job listing contains its two attempt-1 jobs only.

| Run / event / UTC start | Linux | Windows |
|---|---|---|
| [38177891009](https://github.com/VladChok/maya-toolkit/actions/runs/38177891009), push, 2026-10-11 21:48:40 | [Job 114584053344](https://github.com/VladChok/maya-toolkit/actions/runs/38177891009/job/114584053344): **success**, 309 PASS / 32 SKIP; fixtures PASS, HTTP 24/24, JS 46/46 | [Job 114584053488](https://github.com/VladChok/maya-toolkit/actions/runs/38177891009/job/114584053488): **failure**, 340 PASS / 1 ERROR (B10), 0 SKIP; fixtures PASS, HTTP 24/24, Windows-only 32/32; **JS step skipped after suite failure** |
| [38178603774](https://github.com/VladChok/maya-toolkit/actions/runs/38178603774), separate workflow_dispatch, 2026-10-11 21:59:36 | [Job 114586186646](https://github.com/VladChok/maya-toolkit/actions/runs/38178603774/job/114586186646): **success**, 309 PASS / 32 SKIP; fixtures PASS, HTTP 24/24, JS 46/46 | [Job 114586186517](https://github.com/VladChok/maya-toolkit/actions/runs/38178603774/job/114586186517): **success**, 341 PASS / 0 SKIP; fixtures PASS, HTTP 24/24, JS 46/46, Windows-only 32/32 |

This is a **new complete workflow run**, not attempt 2 of the failed run, and complies with the current attempt-1-only rule. It establishes the result of that new run only.

Independent record enumeration confirms, for all four suite records: 341 unique required IDs, no missing/extra IDs, leaf test rows, all **ten new I0.2 tests PASS**. Each Linux skip set is exactly the approved 32 IDs; Windows has no skips. Chromium really executed: 77 browser PASS on each successful job, and 76 PASS / 1 ERROR on the failed Windows job. JS totals are corroborated by job logs and step status; they are not present as a separate JSON member in these gate archives.

Fixture records report clean worktrees before gate output creation; later gate records report `worktree_clean=false`. That is recorded evidence, not proof of a product modification. Windows fixture records show LF integrity despite autocrlf=true.

### Independent archive byte verification

I downloaded all four ZIPs through authenticated GitHub API access, hashed the downloaded binary bytes, opened each ZIP, and hashed each contained JSON member. **All four computed ZIP digests match the API-reported digests.** This extends the implementation report, which explicitly said it had not independently rehashed its downloaded ZIPs.

| Run | Artifact / ID | Downloaded bytes | Recomputed SHA-256 (also matches API) |
|---|---|---:|---|
| 38177891009 | gate-linux / 11716242519 | 9,956 | `cbae9aae134eb9e7f87f80e571e15afa6ba8fb1edb2e8c30aee03fca98e19e44` |
| 38177891009 | gate-windows / 11717001653 | 12,287 | `909df961520361f7cbd6376a573135ee44517bd27916c7ca31396f16a2a5214f` |
| 38178603774 | gate-linux / 11717047390 | 9,925 | `483f8622c64091be373f490d6fd3a5a0829c3d234bebf9eecb8529f2be0be533` |
| 38178603774 | gate-windows / 11717261965 | 11,304 | `f499ad99d064217601fd5f21b84f3691e1a0aa635e580451d9344477ac413453` |

API evidence: [failed-run metadata](https://api.github.com/repos/VladChok/maya-toolkit/actions/runs/38177891009), [failed-run artifacts](https://api.github.com/repos/VladChok/maya-toolkit/actions/runs/38177891009/artifacts), [successful-run metadata](https://api.github.com/repos/VladChok/maya-toolkit/actions/runs/38178603774), [successful-run artifacts](https://api.github.com/repos/VladChok/maya-toolkit/actions/runs/38178603774/artifacts). Artifact IDs, byte lengths and full digests above identify the actual downloads; member hashes are retained in Appendix B.

## 8. B10 and the approved next diagnostic gate

The failed Windows log and suite JSON preserve `test_b10_detail_from_old_revision_is_rejected`: Playwright `Locator.click` exceeded 30,000 ms after the target was unstable and then detached. Source selection occurs in the unchanged [B10 test](https://github.com/VladChok/maya-toolkit/blob/3c0b5825cb2180f529cd1c920a397e71fd83192c/tests/test_toolvault_registry_browser.py#L288-L297). This signature is compatible with readiness/render invalidation, but the historical trace lacks the request/pin/render timeline needed to establish cause. Unchanged product/test source does not establish that no product race exists.

Carry **W3.2-A1-01 / OPEN / DEFERRED P3**. Retain the W3.2 attempt-1 and I0 attempt-1 failures as well as this I0.2 failure. I0.2's successful new Windows run does not close them. No failure-rate estimate is independently established here from the implementation report's “3 of 10” tally.

I reviewed the approved [E-01…E-05 plan at `12f364b`](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md#L713-L748). Its causal distinctions and bounds remain appropriate. Implementation prerequisites for the separately approved diagnostic stage are:

1. Keep the instrumented replica outside test discovery; preserve B10's source/assertions and do not add retry/quarantine. Use the small H-SWITCH browser fixture; no FULL/W-OBS workload is needed.
2. Record full revisions from JSON and server pin ledgers, with request sequence IDs through response and DOM application. The existing Ledger counts pins but does not by itself correlate browser request, applied render and target attachment. Do not infer readiness from the shortened status string.
3. E-02 must hold the query-bearing categories request **before dispatch/pin**, then render catalog A, switch/ack B and release categories to pin B. A request already pinned to A cannot prove this mechanism. E-03 symmetrically holds catalog; do not use the normal catalog-ready wait while catalog is held.
4. E-04 must prove both streams pinned A, completed and applied, target attached, and no startup request pending before switching and performing a real click. E-05 must remove routes, reload both streams to B and assert exact B recovery; E-02's removed row has no selection obligation.
5. A coordinator outside routed callbacks releases every hold in `finally` within 10 seconds. Use a supervisor to enforce the 20-minute/OS batch deadline and resource limits. Existing Budget checks are cooperative; bounded_join reports surviving threads and does not kill them. Record and clean up owned browser/server/worker resources and outstanding pins on failure as well as success.
6. Retain compact records for every completed iteration, cap full traces at the approved failure/resource bounds, stop after three captured failing traces, and label unfinished 200-iteration targets **INCOMPLETE**. Respect the existing 2 GiB owned-disk / 512 MiB evidence budgets, at most two browser pages and ordinary connection bounds. Never subtract clocks across browser/server domains.

There is no required conflict between these E diagnostics and the current identity helper changes; the P3 alias note concerns future H-REAL D-02 construction. The two P2 validator corrections remain the reason for **HOLD**, because Friday made I0.2 independent closure the entry condition.

Decision after future diagnostics must stay evidence-based: a causal E-01 trace matching forced E-02 can support the readiness mechanism for that observed failure; a non-reproduction leaves the old cause unresolved; zero E-04 failures only describes that sample; an E-04/E-05 failure is a product-defect candidate unless a specific harness/runner fault is demonstrated. Such a result goes to Friday.

## 9. What this review establishes and what it does not

I0.2 establishes versioned contract continuity, exact inventory and HTTP identity sets, the missing H-REAL identity census, removal of the circular hash dependency, actual successful synthetic CI on a new attempt-1 run, and an explicit no-ACCEPT trust boundary. The two P2 findings prevent a claim of complete malformed-evidence rejection.

It does not establish a trusted collector, an executed C.4 acceptance payload, FULL/LEAN/W-OBS performance, D-02 privacy across the actual complete traffic surface, B10 root cause or closure, supported family-bearing GenerationStore publication, live-intake privacy, Maya behavior, adversarial isolation, power-loss durability or production readiness.

**Required next action:** close C4-I0.2-A1-01 and C4-I0.2-A1-02 with the specified bounded CLI regressions and independent follow-up review. Then the already approved bounded B10 diagnostic stage may proceed, retaining its P3 status and causal decision rules. No implementation or diagnostics are authorized by this report itself.

**STOP FOR FRIDAY REVIEW.**

## Appendix A. Minimal CLI reproductions

The following reproduction uses the pinned policy module only to construct a complete synthetic baseline. Mutations are made independently and evaluated by a **fresh CLI subprocess**, not by a mocked result. It creates only temporary JSON/ZIP evidence and performs no product/workload execution. This exact seven-case reproduction was also executed during this review, with the outcomes below.

```python
# Save outside the reviewed source tree; run with cwd at the pinned checkout.
import hashlib, importlib.util, json, pathlib, subprocess, sys, tempfile
root = pathlib.Path.cwd()
sha = "3c0b5825cb2180f529cd1c920a397e71fd83192c"
spec = importlib.util.spec_from_file_location(
    "review_policy", root / "tests/test_toolvault_c4_acceptance_policy.py")
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)

for case in ("baseline", "null", "eol-array", "numeric-sha", "attempt-bool", "nul", "real"):
    records = p.synthetic_records(sha=sha)
    fast = p.find(records, "fast", "windows")
    if case == "null":
        fast["constituents"]["suite"] = None
    if case == "eol-array":
        fast["constituents"]["fixtures"]["files"][p.gate.FIXTURES[0]]["eol"] = ["w/lf"]
    if case == "numeric-sha":
        f = fast["constituents"]["fixtures"]["files"][p.gate.FIXTURES[0]]
        f["blob_sha256"] = f["worktree_sha256"] = int("1" * 64)
    envelope, archives = p.package(records, sha=sha, synthetic=case != "real")
    if case == "attempt-bool":
        for item in envelope["runs"] + envelope["jobs"]:
            item["run_attempt"] = True
    if case == "nul":
        name = "c4-evidence-fast-linux.json"
        data = p.payload_bytes(records[0])
        blob = p.make_zip([(name + "TAIL", data)])
        blob = blob.replace((name + "TAIL").encode(), (name + "\0AIL").encode())
        archives[0] = (archives[0][0], blob)
        envelope["artifacts"][0].update(
            zip_sha256=hashlib.sha256(blob).hexdigest(), zip_bytes=len(blob))
    with tempfile.TemporaryDirectory(prefix="c4-i02-review-") as td:
        outdir = pathlib.Path(td)
        ep, op = outdir / "envelope.json", outdir / "verdict.json"
        ep.write_text(json.dumps(envelope), encoding="utf-8")
        op.write_text('{"verdict":"ACCEPT"}', encoding="utf-8")
        args = [sys.executable, "-B", str(root / "tools/ci/toolvault_c4_acceptance.py"),
                "--expected-sha", sha, "--envelope", str(ep), "--out", str(op)]
        for n, (_, blob) in enumerate(archives):
            ap = outdir / f"archive-{n}.zip"
            ap.write_bytes(blob)
            args += ["--archive", str(ap)]
        proc = subprocess.run(args, cwd=root, capture_output=True, text=True, timeout=30)
        verdict = json.loads(op.read_bytes())
        print(case, proc.returncode, verdict["verdict"], verdict["problems"][:2])
```

Observed outcomes at the reviewed implementation:

| Case | Exit | JSON verdict |
|---|---:|---|
| baseline | 3 | CONTROL_PASS |
| null | 1 | FAIL |
| eol-array | 3 | CONTROL_PASS — finding 01 |
| numeric-sha | 3 | CONTROL_PASS — finding 01 |
| attempt-bool | 3 | CONTROL_PASS — finding 01 |
| nul | 3 | CONTROL_PASS — finding 02 |
| real | 1 | NOT_COMPLETE — external trust guard |

## Appendix B. Independently computed member-byte digests

These are hashes of the exact bytes read from the downloaded ZIP members, before JSON interpretation; they are not canonicalized JSON hashes.

| Artifact ID | Member | Bytes | SHA-256 |
|---|---|---:|---|
| 11716242519 | `gate-linux-fixtures.json` | 1230 | `3bdeace1874198175d045e4380b1a682a1c28da85ecc1a33781a58bf5c2da601` |
| 11716242519 | `gate-linux-http.json` | 3158 | `eecc06820a91002cd044bb6925b53733ab565b6a9b246d40ad0291795be43bba` |
| 11716242519 | `gate-linux-suite.json` | 69572 | `f25a76692a31eb1dc67b98e08326dcc9fff720ac49eb1ef4405d9ef56c011cf5` |
| 11717001653 | `gate-windows-fixtures.json` | 1248 | `91d97569770807c6eea95bbf598d69785ee06a402177bc8151acbb783b3257fb` |
| 11717001653 | `gate-windows-http.json` | 3303 | `9947533a7634ca32264731a89a4ebd614dbbd1d5fa1916ef821f1a13e62b1a6e` |
| 11717001653 | `gate-windows-only.json` | 7422 | `5ac07354aba5424c893f3695ea96305b950116d937fd499ea6f6e0c86b593067` |
| 11717001653 | `gate-windows-suite.json` | 73712 | `7465cee4210bf3980d79643d5d693e626e976fdb0c40d305a0794ae330828e93` |
| 11717047390 | `gate-linux-fixtures.json` | 1230 | `9db7d214986f4f18fe3465f7378f8e040910ecc7234a2804aad97c613638ab8f` |
| 11717047390 | `gate-linux-http.json` | 3158 | `db89fc0321f5664c94ebfb43a2de582f0ef1fc2ba628fce5ecd6d2e8547f1a68` |
| 11717047390 | `gate-linux-suite.json` | 69578 | `90b74c11ff772b0340491c76741b1b04c58a95e7367216483677236596eccc34` |
| 11717261965 | `gate-windows-fixtures.json` | 1248 | `ab62e033c25ab1c2f8fb1b07c41657d375128e5de0e61ee307de13fdb55e7b9b` |
| 11717261965 | `gate-windows-http.json` | 3303 | `acfffcc57e08bc5c1b139aa4ddc72f338ea9933bb4579da9b3ef16206b92add4` |
| 11717261965 | `gate-windows-only.json` | 7418 | `11ead9fccd1fa0025013fdde8f827a4a7df0874996def678f23b50adae17102e` |
| 11717261965 | `gate-windows-suite.json` | 70986 | `23a1fb0ce2fd2a708410182cc89bb9c89e0a49a520f40f893de0c4291a430bec` |

**STOP FOR FRIDAY REVIEW.**
