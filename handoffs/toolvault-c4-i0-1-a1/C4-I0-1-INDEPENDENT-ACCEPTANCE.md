# TOOLVAULT C.4-I0.1-A1 — Independent Hardening Acceptance

**Reviewer:** CODEX / independent backend review  
**Date:** 2026-10-12 (Asia/Krasnoyarsk)  
**Authority:** Friday task relayed by repository owner; REVIEW ONLY / TAKE=0  
**Baseline:** `8a04d2102183dbdf20da8e811ef142478658b551`  
**Reviewed implementation:** `a32695948a2064a62e28dd96bc8469191d636eff`  
**Review branch:** `review/toolvault-c4-i0-1-a1-independent`  
**Disposition:** **FAIL — remaining acceptance-foundation corrections required. STOP FOR FRIDAY REVIEW.**

I0.1 fixes most of the original defects, and its actual fast CI evidence is valid. It does **not** close all ten findings. C4-I0-A1-02 remains open: malformed or incomplete constituent evidence can still reach ACCEPT. C4-I0-A1-04 remains partially open: the H-REAL privacy inventory omits specified input identities. There is also a circular artifact-digest requirement that prevents an ordinary trusted collector from satisfying the current record-byte contract.

This review identifies **one P1 and three P2 findings**, below. These concern the acceptance foundation, not a demonstrated product regression. Recommend correction and independent closure before C.4-I1 authorization. Separately bounded B10 diagnostics may be authorized by Friday; they do not cure these defects.

| Review subject | Verdict | Meaning |
| --- | --- | --- |
| Validator and contract v2 | **FAIL** | Constituent bypasses, incomplete H-REAL census, circular artifact binding |
| Manifest counts / threshold numerical preservation | **ACCEPT** | 832 mandatory result slots; 416/OS; 329 vector identities/OS; all 15 limit pairs unchanged |
| Inventory v4 | **ACCEPT** | 331 unique IDs; all previous IDs retained; 17 additions required and passed |
| Actual CI at a326959 | **ACCEPT, fast foundation evidence only** | Attempt 1; both jobs successful; downloaded ZIPs and contained JSON bytes verified |
| Attestation trust boundary | **FAIL for operational readiness; external trust remains a required I1 boundary** | Current JSON is consistency evidence, not authenticated provenance; fix the circular binding before collector implementation |
| Overall I0.1 readiness for B10 → I1 | **FAIL** | Four corrections below; no C.4 acceptance or I1 execution authorization |
| B10 / W3.2-A1-01 | **OPEN / DEFERRED P3** | Latest first-attempt pass does not close either historical failure |

**Scope and evidence method.** Reviewed the exact GitHub commit diff, pinned source/contracts/tests, the [implementation report](https://github.com/VladChok/maya-toolkit/blob/c7999cc0081ac17bb0ac9019fb251a620cf3517d/handoffs/toolvault-c4-i0-1/C4-I0-1-HARDENING-REPORT.md), and the [original independent FAIL](https://github.com/VladChok/maya-toolkit/blob/f95ad9f777b3b2b08e88835015a3379768672f6c/handoffs/toolvault-c4-i0-a1/C4-I0-INDEPENDENT-ACCEPTANCE.md). Read live run/job APIs and both job logs; independently downloaded both artifact ZIPs through authenticated read-only GitHub access, hashed them and their seven JSON members, and compared the member bytes with the report's saved evidence.

Locally executed only validator CLI controls and pure string-scanner controls in an isolated review directory, using unmodified pinned source. No Registry/SQLite fixture builder, product server, browser, workload, FULL/LEAN/W-OBS generation, or CI execution was performed. No product/test/workflow changes, merge, PR edit or messages to other people. Local review Python was **3.12.14**; hosted CI was **3.13.16**. The eight existing CLI-control methods also passed locally; their subprocess tests check real exit codes, parsed output verdicts and diagnostic substrings. This local exercise is supplemental, not a replacement for the two CI environments.

**Exact implementation boundary.** The [base-to-implementation comparison](https://github.com/VladChok/maya-toolkit/compare/8a04d2102183dbdf20da8e811ef142478658b551...a32695948a2064a62e28dd96bc8469191d636eff) is one commit ahead, zero behind, and contains exactly these ten authorized files:

| Path | Change | Diff |
| --- | --- | --- |
| `.github/workflows/toolvault-ci.yml` | modified | +1/−0 |
| `tests/test_toolvault_c4_acceptance_policy.py` | modified | +629/−95 |
| `tests/test_toolvault_c4_support_selfcheck.py` | modified | +176/−30 |
| `tests/test_toolvault_ci_gate_policy.py` | modified | +6/−5 |
| `tests/toolvault_c4_support.py` | modified | +199/−75 |
| `tools/ci/toolvault_c4_acceptance.py` | modified | +817/−183 |
| `tools/ci/toolvault_c4_manifest.v2.json` | added | +6451/−0 |
| `tools/ci/toolvault_c4_thresholds.v2.json` | added | +470/−0 |
| `tools/ci/toolvault_ci_gate.py` | modified | +3/−2 |
| `tools/ci/toolvault_required_tests.v4.json` | added | +403/−0 |

The workflow change adds only the implementation branch to push triggers. The existing contents:read permission, pinned actions, synthetic environment, job limits and absence of deployment remain intact. The gate change selects inventory v4 plus explanatory comments; the gate-policy test change advances its inventory expectations. No runtime/product source changed. This review does not repeat the earlier workflow or W1–W3.2 implementation reviews.

**Disposition of the original findings.** “Closed” below means the reviewed foundation contract/helper obligation is satisfied; it does not claim that future C.4 scenarios have executed.

| Original finding | Independent disposition | Evidence and remaining boundary |
| --- | --- | --- |
| C4-I0-A1-01, P1 | **ACCEPT / CLOSED at contract level** | Exact per-subcase class/profile checks; mandatory workload recipe and distinct dataset hash identity; same-profile/OS consistency. B03-R cannot claim H-SWITCH or FULL. A02/A08/D04 mixed cases are split. [tools/ci/toolvault_c4_acceptance.py:695–716](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_acceptance.py#L695-L716); [tests/test_toolvault_c4_acceptance_policy.py:600–622](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/test_toolvault_c4_acceptance_policy.py#L600-L622). A producer can still lie about measured data; authenticated collection and reviewed emitters are separate obligations. |
| C4-I0-A1-02, P1 | **FAIL / OPEN** | Valid dictionaries are rechecked against the real suite gate, inventory, counts, nested SHA/OS/run and runner consistency. Missing keys reject. Present non-dictionaries bypass all checks; fixture and HTTP membership are not validated. New findings 01/02; provenance feasibility finding 04. |
| C4-I0-A1-03, P2 | **ACCEPT / CLOSED at foundation level** | C-02 and B06-SCHEDULE require 400 records, 8×50 per-worker counts, the 15 completion-triggered switches, distinct A/B/A2/B2 revisions, permitted status census, zero exceptions and released pins. Grouped scenarios enumerate required assertion IDs, including all nine Load-next steps. [tools/ci/toolvault_c4_acceptance.py:718–776](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_acceptance.py#L718-L776); [tests/test_toolvault_c4_acceptance_policy.py:278–297](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/test_toolvault_c4_acceptance_policy.py#L278-L297); [tests/test_toolvault_c4_acceptance_policy.py:687–713](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/test_toolvault_c4_acceptance_policy.py#L687-L713). I1 must derive these summaries from the actual per-request ledger and enforce the route cycle, 200 oracle and permitted 409 conditions; declarations alone do not prove those events. |
| C4-I0-A1-04, P2 | **FAIL / PARTIALLY CLOSED** | Exact surface sets, positive item/byte counts, stored-field counts, designated public-control identity, scanner self-control and hidden hits are checked. H-SWITCH string/numeric canaries and display-name placement are corrected. H-REAL's required sentinel list remains incomplete; new finding 03. [tools/ci/toolvault_c4_acceptance.py:779–813](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_acceptance.py#L779-L813); [tests/toolvault_c4_support.py:69–125](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/toolvault_c4_support.py#L69-L125); [tests/test_toolvault_c4_support_selfcheck.py:200–271](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/test_toolvault_c4_support_selfcheck.py#L200-L271). |
| C4-I0-A1-05, P2 | **ACCEPT / CLOSED** | Strict finite/nonnegative numerics exclude bool; bytes/count domains are integral; every timed sample is checked against hard STOP before p95/max. A 61,000 ms outlier fails even with a good p95. NaN, Infinity and 1e999 reject at decode. [tools/ci/toolvault_c4_acceptance.py:70–134](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_acceptance.py#L70-L134); [tools/ci/toolvault_c4_acceptance.py:816–882](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_acceptance.py#L816-L882); [tests/test_toolvault_c4_acceptance_policy.py:735–763](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/test_toolvault_c4_acceptance_policy.py#L735-L763). No limit was weakened. |
| C4-I0-A1-06, P2 | **ACCEPT / CLOSED for raw result/CLI obligations** | Raw results are checked before required-slot selection; inapplicable OS/suite, unknown identity/key/outcome, SKIP/XFAIL/XPASS reject; FAIL/ERROR and hidden assertion failures reject. Duplicate keys and malformed input replace a stale output with fresh non-ACCEPT JSON. [tools/ci/toolvault_c4_acceptance.py:393–496](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_acceptance.py#L393-L496); [tools/ci/toolvault_c4_acceptance.py:890–922](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_acceptance.py#L890-L922); [tests/test_toolvault_c4_acceptance_policy.py:765–806](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/test_toolvault_c4_acceptance_policy.py#L765-L806). Output creation itself still requires a writable valid path; consumers must always require exit 0 and fresh output. Constituent typing is the distinct residual under finding 01. |
| C4-I0-A1-07, P2 | **ACCEPT / CLOSED** | Canonical approved contract pins are enforced by the CLI; aliases must resolve to an eligible mandatory target, cannot self-cycle/chain/hide own subcases; metric mappings, units, OS membership and STOP relationships are checked. D-05 legitimately aliases A-09. [tools/ci/toolvault_c4_acceptance.py:160–361](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_acceptance.py#L160-L361); [tests/test_toolvault_c4_acceptance_policy.py:299–337](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/test_toolvault_c4_acceptance_policy.py#L299-L337). |
| C4-I0-A1-08, P2 | **ACCEPT / CLOSED at helper level** | Whole detail document comparison includes fixed statuses, sources, provenance, package/claim references, evidence and exact continuation cursor. ABA control proves content alone cannot distinguish A/A2; an explicit captured request pin rejects the relabelled response. [tests/toolvault_c4_support.py:303–384](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/toolvault_c4_support.py#L303-L384); [tests/test_toolvault_c4_support_selfcheck.py:138–186](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/test_toolvault_c4_support_selfcheck.py#L138-L186). I1 callers must supply that pin for isolation proofs. |
| C4-I0-A1-09, P3 | **ACCEPT / CLOSED at foundation level** | Cleanup registered before fallible class setup; failure cleanup and thread/pin leak visibility tested. [tests/test_toolvault_c4_support_selfcheck.py:24–41](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/test_toolvault_c4_support_selfcheck.py#L24-L41); [tests/test_toolvault_c4_support_selfcheck.py:337–382](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/test_toolvault_c4_support_selfcheck.py#L337-L382); [tests/toolvault_c4_support.py:518–521](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/toolvault_c4_support.py#L518-L521); [tests/toolvault_c4_support.py:605–662](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/toolvault_c4_support.py#L605-L662). Budget/join remain explicitly cooperative; a hard external supervisor is still required for future workloads. |
| C4-I0-A1-10, P3 | **ACCEPT / CLOSED for metadata validation** | Approval date/reference/evidence form added honestly as owner-relayed Friday task text, not a signed approval. Workload runner class, software/image/CPU/storage strings, positive hardware/concurrency counts and HEAD required. [tools/ci/toolvault_c4_thresholds.v2.json:105–147](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_thresholds.v2.json#L105-L147); [tools/ci/toolvault_c4_acceptance.py:677–692](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_acceptance.py#L677-L692). These are checked declarations, not authenticated hardware measurements. |

**C4-I0.1-A1-01 — P1 — Present null constituents bypass the complete fast gate.**

Location: [tools/ci/toolvault_c4_acceptance.py:595–674](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_acceptance.py#L595-L674), especially the presence-only check at 603–607 and the separate `if isinstance(..., dict)` guards at 619, 639, 647, 656 and 664. A required key can exist without containing a dictionary; there is no rejecting else branch.

Concrete independently executed CLI control: start with the pinned policy module's complete synthetic record set. Replace each fast record's constituents with the same required keys, all set to `null`. Linux has suite/fixtures/http/js; Windows additionally has windows_only. Keep every mandatory scenario, including A15-GATE, PASS. Recompute the synthetic attestation's record-file hashes. The real CLI returns **CONTROL_PASS / exit 3 / problems []**. Set the attestation to the claimed external form (`synthetic:false`, method `github-api-download-sha256`) and it returns **ACCEPT / exit 0 / problems []**, including with `--expected-sha a32695948a2064a62e28dd96bc8469191d636eff`.

Each of suite, fixtures, http, js and windows_only was also nulled individually on Windows: each gave CONTROL_PASS with no problem. Deleting the js key, in contrast, correctly gave NOT_COMPLETE/exit 1 and “constituent js missing”. The existing Task B tests cover absent keys and wrong dictionary contents, not present invalid types: [tests/test_toolvault_c4_acceptance_policy.py:624–661](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/test_toolvault_c4_acceptance_policy.py#L624-L661).

Impact: Python/inventory coverage, fixture integrity, HTTP, JS and Windows-only evidence can all be absent while the aggregate reports success. The failure exists independently of producer authentication: a trusted collector could faithfully attest a malformed producer record.

Closure: require each applicable constituent to be a nonempty schema-valid object before dispatching its validation; reject null, arrays, strings, numbers and booleans explicitly. Add real CLI controls for each constituent/type and both OSes, singly and together. They must return fresh JSON FAIL/exit 1 with a constituent-specific diagnostic; a positive synthetic set must remain CONTROL_PASS/3.

**C4-I0.1-A1-02 — P2 — Counts can substitute for actual fixture/HTTP check identities.**

Location: [tools/ci/toolvault_c4_acceptance.py:638–654](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_acceptance.py#L638-L654). The fixture branch requires only two entries with equal nonempty digest values. It does not require the two authorized paths or SHA-256 syntax. The HTTP branch requires 24 objects with `ok:true`, not the actual 24 distinct checks or their observations.

Executed controls, each otherwise complete and with freshly matched record hashes:

- Replace Windows fixture files by `{"unrelated-A":{"worktree_sha256":"x","blob_sha256":"x"},"unrelated-B":{"worktree_sha256":"x","blob_sha256":"x"}}`: **ACCEPT / 0 / problems []**.
- Replace Linux HTTP checks by 24 copies of `{"name":"same-one-check","ok":true}`: **ACCEPT / 0 / problems []**. There is not even a real producer's `check` field.

These are independent of the null bypass. The true fixture paths are fixed at [tools/ci/toolvault_ci_gate.py:158](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_ci_gate.py#L158); the real HTTP producer emits named check/ok/observed records at [tools/ci/toolvault_ci_gate.py:322–373](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_ci_gate.py#L322-L373). The current positive policy helper itself invents generic HTTP names, explaining why the identity omission is not detected ([tests/test_toolvault_c4_acceptance_policy.py:63–89](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/test_toolvault_c4_acceptance_policy.py#L63-L89)).

Closure: freeze and require the exact fixture path set with valid matching SHA-256 values and relevant fixture/preview integrity fields. Require the exact 24 distinct HTTP identities, their schema and consistent observations/counts; no duplicate or substituted checks. Prefer stable reviewed IDs if textual labels are unsuitable. Add replacement, duplicate, missing and malformed-check CLI controls. Do not loosen the real producer's checks. The actual downloaded CI records contain the correct fixtures and 24 distinct passing HTTP checks; this finding does not invalidate that run.

**C4-I0.1-A1-03 — P2 — H-REAL privacy inventory omits required source/operation/observation sentinels.**

Location: [tools/ci/toolvault_c4_manifest.v2.json:3953–4004](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_manifest.v2.json#L3953-L4004); [tools/ci/toolvault_c4_acceptance.py:791–806](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_acceptance.py#L791-L806); approved plan [docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md:533–542](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md#L533-L542).

D02-ALL requires six stored field classes and only four dynamic sentinels: store_root_name, generation_file_name, generation_id, store_id. The approved H-REAL field map also explicitly requires batch **source_id**, **operation_id** and **observation IDs** (plus root/provenance identities). There is no corresponding required registration or coverage entry for these three identity classes anywhere else in the manifest's privacy records. Candidate IDs do not establish observation-ID coverage: they are derived from root/path, not the observation ID. The OBS-SMALL source actually has distinct `fixture-source`, `op-a`, `obs-dir`, `obs-file`: [tests/test_toolvault_generation_store.py:25–41](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/test_toolvault_generation_store.py#L25-L41).

Concrete evidence: the complete pinned synthetic D02-ALL control contains none of these sentinel classes, yet the CLI reaches CONTROL_PASS and, with claimed external attestation, ACCEPT. A separate pure-scanner control registered every hidden/dynamic class required by the current D02 spec, scanned all ten required surfaces, and included `{"source_id":"fixture-source","operation_id":"op-a","observation_id":"obs-file"}` in the scanned text. Result: **PASS, hits 0, problems []**. No actual product leakage is alleged; this demonstrates what the present coverage contract can miss.

Closure: version/review the H-REAL sentinel registry against the full approved field map, including all batch and observation identities, actual runtime UUID-derived names and stored/input provenance. Require their registration and positive coverage before privacy PASS. Plant each omitted token separately in a public-surface control and require detection; deletion of each coverage entry must fail through the CLI. Keep intentionally public relative path-like text, harness-only ledgers and stdlib request-input reflection in their approved separate classes. Preserve historical contract files.

**C4-I0.1-A1-04 — P2 — Record/ZIP digest binding is circular for a real collector.**

Location: [tools/ci/toolvault_c4_acceptance.py:53–60](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_acceptance.py#L53-L60), [tools/ci/toolvault_c4_acceptance.py:565–583](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_acceptance.py#L565-L583), [tools/ci/toolvault_c4_acceptance.py:903–912](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_acceptance.py#L903-L912); [tools/ci/toolvault_c4_manifest.v2.json:80–93](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tools/ci/toolvault_c4_manifest.v2.json#L80-L93).

The raw record includes `provenance.artifact_digest`. Its provenance must exactly match an attested artifact, including that digest. The SHA-256 of those same raw record bytes must then appear among the **files of that artifact**. Under the required independently downloaded ZIP contract, this means:

`record.provenance.artifact_digest = SHA256(ZIP containing record bytes)`.

Changing the embedded digest changes the record bytes and therefore the containing ZIP digest again. The ordinary emit → upload → download/hash sequence cannot fill in this field without invalidating the very bytes being attested. Decorating a downloaded record after collection also fails the contained-record-byte check. Producing a SHA-256 fixed point is not a viable acceptance workflow.

The synthetic helper conceals the dependency by inventing its artifact digest from a label, then hashing records separately; no ZIP is constructed ([tests/test_toolvault_c4_acceptance_policy.py:129–171](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/test_toolvault_c4_acceptance_policy.py#L129-L171)). Current fast ZIPs contain W3 gate JSON, not a genuine C.4 v2 workload evidence set, so successful fast CI has not exercised this path.

Closure before implementing the I1 collector: separate immutable **producer payload bytes** from a **collector-owned provenance envelope**. Hash each raw ZIP member exactly as downloaded; put artifact ID/name/ZIP digest and the member path/hash mapping outside those bytes. The validator must bind the payload's suite/OS/HEAD and approved contracts to the external envelope, without demanding that a payload contain its own container's digest. Version the record/attestation schema and add a finite local ZIP round-trip control that constructs a real archive, recomputes both hashes, validates, then rejects one-byte payload/ZIP tampering. Collector authentication remains a separate obligation.

**Contract and inventory audit.**

Recomputed canonical JSON digests match the approved pins:

| Item | Independent result |
| --- | --- |
| Manifest v2 | `4387f66118b4f4edc31b707f4abb47ec286c515d30bd2a7da190297eb756e85e` |
| Thresholds v2 | `c9a78e451150d608c3a30cc93566012a1352554cad5aeb41e32a784aa4205362` |
| Inventory v4 required-ID digest | `c9d9e376d0c0646428a02330424371b76b0a357dc85cc0162040030c6a9bcb60` (UTF-8 newline-joined sorted IDs, **no trailing newline**) |

Manifest expansion gives 832 mandatory **result slots**, not 832 file envelopes: four suite×OS envelopes cover 416 result slots per OS (380 fast + 36 workload). Vector expansion independently totals 329 per OS: A-05 75, A-06 7, A-01 86, A-07 9, A-09 36, D-03 44, D-06 58, D-07 14. A02-ALL/A08-ALL/D04-ALL become separate H-SWITCH and H-REAL subcases, explaining the six-slot increase over v1. Counts are correct; they do not cure the semantic omissions above.

All 15 numerical Linux/Windows limit pairs are unchanged from v1:

| Metric | Linux | Windows | Unit |
| --- | ---: | ---: | --- |
| T1 | 120 | 180 | s |
| T2 | 100663296 | 100663296 | bytes |
| T3-F | 1500 | 2500 | ms |
| T3-R | 3000 | 4500 | ms |
| T4 | 2000 | 3000 | ms |
| T5 | 2500 | 3500 | ms |
| T6 | 2000 | 3000 | ms |
| T7 | 600 | 900 | s |
| T8 | 536870912 | 536870912 | bytes |
| T9 | 262144 | 262144 | bytes |
| T10 | 180 | 240 | s |
| T10-RB | 180 | 240 | s |
| T11 | 67108864 | 67108864 | bytes |
| T12a | 5000 | 7000 | ms |
| T12b | 3000 | 5000 | ms |

These are prospective targets, not measurements. T9 remains the product bound. Threshold approval records the relayed Friday task and lack of a separate signed document; no independent signed approval was inferred.

Inventory v4 has 331 unique sorted normalized IDs; set subtraction finds **zero missing** from v1 (254), v2 (283) and v3 (314). Additions are exactly six support self-checks and eleven acceptance-policy tests. The 32 Windows-only IDs retain the 19 walker/13 Generation Store partition; the 77 Chromium IDs remain unchanged. All 17 additions are required, not merely discovered extras, and each has one PASS record on each OS. Removal/replacement therefore fails the underlying required-ID coverage gate; the aggregate rechecks that gate when given a dictionary suite constituent. Finding 01 bypasses the call, not inventory membership itself.

Historical files have identical Git blobs across the diff:

| Historical path | Unchanged Git blob |
| --- | --- |
| `tools/ci/toolvault_c4_manifest.v1.json` | `7c75b6faf21fd3017cf9b8226f7e212bc4d6d967` |
| `tools/ci/toolvault_c4_thresholds.v1.json` | `ef8f59c8492813a9a0c7d4a34b2768feb54c2d9c` |
| `tools/ci/toolvault_required_tests.v1.json` | `4d237391e297d88475a3e09d021052d1df94a608` |
| `tools/ci/toolvault_required_tests.v2.json` | `7844e8b78aee43735b24e8cd9692922fce35f0f1` |
| `tools/ci/toolvault_required_tests.v3.json` | `1733860685e43aafb369c2130ce357e32f2115e0` |

**CLI controls and trust boundary.**

The implementation's saved [74-row control table](https://github.com/VladChok/maya-toolkit/blob/c7999cc0081ac17bb0ac9019fb251a620cf3517d/handoffs/toolvault-c4-i0-1/evidence/local/cli-outcomes.json) was inspected alongside source, rather than treated as an independent execution log. The eight real CLI test methods passed both hosted suites and the local review run. They use subprocess.run, read the resulting JSON, assert actual return code and verdict, and require a specific diagnostic. Controls include class/profile/recipe mismatch; omitted fast components; wrong nested SHA/OS/run; attempt 2; incomplete schedules/assertions; privacy omissions; negative/bool/fractional numerics; over-STOP outliers; duplicate keys; malformed JSON; alias corruption and stale-output replacement. These tests are meaningful, but their input matrix misses the findings above.

| Independently executed input | CLI result |
| --- | --- |
| Complete synthetic records + synthetic attestation | CONTROL_PASS / 3 / no problems |
| Same records, no attestation | NOT_COMPLETE / 1 / “artifacts not externally authenticated” |
| Same records + fabricated claimed-external attestation | ACCEPT / 0 / no problems |
| All required constituent keys present as null, synthetic attestation | CONTROL_PASS / 3 / no problems |
| Each constituent individually null on Windows | CONTROL_PASS / 3 / no problems |
| All constituents null, claimed external, exact reviewed HEAD | ACCEPT / 0 / no problems |
| Wrong fixture identities/digest syntax, claimed external | ACCEPT / 0 / no problems |
| 24 copies of one unrelated HTTP check, claimed external | ACCEPT / 0 / no problems |
| Deleted js key | NOT_COMPLETE / 1 / constituent-specific missing diagnostic |

**Can an attacker or mistaken operator set synthetic:false and produce false ACCEPT? Yes.** Merely changing the boolean is insufficient if the method is still synthetic-control; changing it to the accepted string and supplying mutually consistent fabricated hashes/metadata suffices. This was executed through the CLI with the real expected HEAD, not only through evaluate(). The policy test already demonstrates the same reachability in-process ([tests/test_toolvault_c4_acceptance_policy.py:345–356](https://github.com/VladChok/maya-toolkit/blob/a32695948a2064a62e28dd96bc8469191d636eff/tests/test_toolvault_c4_acceptance_policy.py#L345-L356)). No actual workload ran for these ACCEPT outputs.

The current validator checks record-file SHA membership in a caller-supplied mapping; exact agreement of declared repository/workflow/run/attempt/job/artifact metadata; successful declared job conclusion; outer source SHA; and attempt 1. It does **not** download ZIPs, call GitHub, authenticate the JSON producer, verify that file maps came from an archive, or verify job identity against GitHub. OS is checked inside records and nested gate environment declarations, not independently tied to an API-verified artifact/job. Per-artifact OS/HEAD are absent from the required attestation schema: adding contradictory `os:"macos", head_sha:"000…"` to every attested artifact still produced ACCEPT. Extra attestation metadata is ignored.

Therefore the report's [“no real attestation exists, so no ACCEPT is possible today”](https://github.com/VladChok/maya-toolkit/blob/c7999cc0081ac17bb0ac9019fb251a620cf3517d/handoffs/toolvault-c4-i0-1/C4-I0-1-HARDENING-REPORT.md#L242) is incorrect as a statement about CLI behavior. The accurate statement is: **no legitimate C.4 acceptance has been established; ACCEPT is reachable with unauthenticated declarations.** External producer trust is an explicit architectural boundary, not something a stricter JSON parser can establish. The circular byte binding is an additional schema defect, not just this expected trust limitation.

The exact I1 collector contract should be approved before implementation:

1. **Read-only GitHub authority.** Read the named repository's Actions/workflow/job/artifact APIs using minimum read permissions. Pin repository identity, workflow ID and workflow path/content at the reviewed HEAD. No dispatch, rerun, status edits or writes.
2. **Complete run selection.** Bind expected 40-character HEAD, workflow, run ID, event, attempt, suite, OS and job ID. Verify completed/success for every required job and the complete workflow run; preserve a separate failed-run/failed-attempt ledger. Do not silently choose successful fragments.
3. **Friday's attempt rule is fixed:** acceptance permits **attempt 1 only**. A failed run requires a **new complete workflow run**. Reruns remain historical/diagnostic evidence; an attempt-2 success must never replace an attempt-1 failure. Preserve both historical B10 failures.
4. **Download and rehash.** Download each selected artifact ZIP independently from its API identity; record byte length and recomputed SHA-256, compare with API digest, and bind the artifact to the selected run/attempt/job/OS through upload-step evidence and reviewed names/matrix. Artifact metadata alone does not provide every job/OS relationship.
5. **Verify immutable members.** Reject duplicate/ambiguous paths and malformed or duplicate-key JSON. Compute SHA-256 over the exact unmodified member bytes; require an explicit entry-path → payload hash → suite/OS/HEAD mapping. Resolve finding 04 by keeping post-upload provenance outside the hashed payload.
6. **Validate producer evidence.** Check mandatory contract/inventory versions and exact membership; retain raw Python rows, fixture records, all HTTP check identities and genuine JS summary evidence. Keep request/pin/switch/cleanup/privacy ledgers and hardware/measurement metadata sufficient to audit scenario summaries. A hash authenticates bytes, not the truth of assertions inside them.
7. **Authenticate collector output or declare a trusted-review boundary.** Record collector source commit, tool/schema version and collection time. Either authenticate its output under a separately trusted signing/workflow identity with verified issuer/subject, or have an explicitly identified independent reviewer run the collector and approve the immutable bundle hash. Never treat the self-declared method string or synthetic flag as that authentication.
8. **Fail closed on contradictions.** Missing, reused, wrong-OS, wrong-HEAD, wrong-attempt or mismatched artifact/member evidence must reject. A fixture control may prove serialization/validation only and must remain clearly separated from real acceptance evidence.

No collector was implemented in this review.

**Actual CI and byte provenance.**

Live [run 38173786554](https://github.com/VladChok/maya-toolkit/actions/runs/38173786554) reports exact HEAD `a32695948a2064a62e28dd96bc8469191d636eff`, branch `codex/toolvault-c4-i0-1-hardening`, workflow `.github/workflows/toolvault-ci.yml` (ID 381332322), push event, conclusion success, **run_attempt 1**, previous_attempt_url null. The all-attempt jobs API has exactly two jobs, both attempt 1/success. A final read during this review still showed attempt 1.

| Evidence | Linux | Windows |
| --- | --- | --- |
| Job | [114571747992](https://github.com/VladChok/maya-toolkit/actions/runs/38173786554/job/114571747992) | [114571748229](https://github.com/VladChok/maya-toolkit/actions/runs/38173786554/job/114571748229) |
| Runner | ubuntu-24.04; GitHub Actions 1000000140 | windows-2022; GitHub Actions 1000000141 |
| Job interval (UTC, 2026-10-11) | 20:49:04–20:52:09 | 20:49:05–20:54:23 |
| Python gate | **299 PASS / 32 SKIP** | **331 PASS / 0 SKIP** |
| Inventory | 331/331, no additions or omissions | 331/331, no additions or omissions |
| New I0.1 IDs | 17/17 PASS | 17/17 PASS |
| Chromium identities | 77/77 PASS | 77/77 PASS |
| HTTP | 24/24, distinct identities, all ok | 24/24, distinct identities, all ok |
| JavaScript | 46/46; fail/skip/cancel/todo 0 | 46/46; fail/skip/cancel/todo 0 |
| Fixtures | both blob/worktree hashes match; preview 200 | same, with core.autocrlf=true and LF preserved |
| Windows-only standalone gate | not applicable; exact 32 approved leaf skips in full suite | 32/32 PASS: 19 walker + 13 store |

The logs install Playwright 1.56.0 and Chromium 141.0.7390.37/build 1194; the 77 browser tests have actual PASS records, not SKIPs. Python suite durations were 144.513 s and 251.917 s. JS is verified from successful job steps and TAP totals in the logs; there is **no separate JS JSON member in these ZIPs**. The deliberate “TOOLVAULT GATE unit: FAIL” line occurs inside a passing negative test and is not a failed CI job.

Two Windows ConnectionResetError tracebacks at 20:52:09 and 20:53:38 terminate in stdlib `http.server.handle_one_request → rfile.readline → socket.recv_into`. Neither contains an application response-write frame. They are read-loop diagnostics, not evidence of a remaining application write failure or a B10 timeout.

The following are **downloaded ZIP SHA-256 results**, independently recomputed, not merely copied API digest claims. Both equal the respective API digest and log upload identity:

| Artifact | Bytes | Recomputed ZIP SHA-256 |
| --- | ---: | --- |
| gate-linux / [11714479238](https://github.com/VladChok/maya-toolkit/actions/runs/38173786554/artifacts/11714479238) | 9758 | `c79cd1d5548beca4a985f6cdbf9cd593b0fdcd771c6917b12909bb3132d93c1b` |
| gate-windows / [11715381554](https://github.com/VladChok/maya-toolkit/actions/runs/38173786554/artifacts/11715381554) | 11147 | `e251c9217d80ffac11269ee2b4635b99bfabf6744d6a05ee39664d7ba4d9f47c` |

Every extracted JSON member was separately hashed. Each matches the bytes of the implementation report's saved copy linked below; parsed HEAD/run/OS and gate counts agree with live jobs/logs:

| Contained record / saved copy | Recomputed member SHA-256 |
| --- | --- |
| [gate-linux-fixtures.json](https://github.com/VladChok/maya-toolkit/blob/c7999cc0081ac17bb0ac9019fb251a620cf3517d/handoffs/toolvault-c4-i0-1/evidence/ci/run-38173786554/attempt-1/gate-linux/gate-linux-fixtures.json) | `f890ebdc7a154ebe1fa7ec7862acb3340a11a6d4dd3f8055e2f384eb59c9c07a` |
| [gate-linux-http.json](https://github.com/VladChok/maya-toolkit/blob/c7999cc0081ac17bb0ac9019fb251a620cf3517d/handoffs/toolvault-c4-i0-1/evidence/ci/run-38173786554/attempt-1/gate-linux/gate-linux-http.json) | `283475560163e8ded40a8703cd3c04140211e6c66f0d310f72ffdc005007e848` |
| [gate-linux-suite.json](https://github.com/VladChok/maya-toolkit/blob/c7999cc0081ac17bb0ac9019fb251a620cf3517d/handoffs/toolvault-c4-i0-1/evidence/ci/run-38173786554/attempt-1/gate-linux/gate-linux-suite.json) | `f871f8619cca2e9c35eeb0b174a1ba751ba4658cc391fd30e37c6444be3248a3` |
| [gate-windows-fixtures.json](https://github.com/VladChok/maya-toolkit/blob/c7999cc0081ac17bb0ac9019fb251a620cf3517d/handoffs/toolvault-c4-i0-1/evidence/ci/run-38173786554/attempt-1/gate-windows/gate-windows-fixtures.json) | `79ab5735e6d38d12753ac1741f8969c2805f9b08eb9a9cbe815e732890cbcec7` |
| [gate-windows-http.json](https://github.com/VladChok/maya-toolkit/blob/c7999cc0081ac17bb0ac9019fb251a620cf3517d/handoffs/toolvault-c4-i0-1/evidence/ci/run-38173786554/attempt-1/gate-windows/gate-windows-http.json) | `17b0c81895aa3884c17d20eaa815b52247f470d91fac8efab3b287b0bef94266` |
| [gate-windows-only.json](https://github.com/VladChok/maya-toolkit/blob/c7999cc0081ac17bb0ac9019fb251a620cf3517d/handoffs/toolvault-c4-i0-1/evidence/ci/run-38173786554/attempt-1/gate-windows/gate-windows-only.json) | `bfdb687d752c89a15f885b05f8e3dc470f3a66aa91f046711d4a9d9888ee610d` |
| [gate-windows-suite.json](https://github.com/VladChok/maya-toolkit/blob/c7999cc0081ac17bb0ac9019fb251a620cf3517d/handoffs/toolvault-c4-i0-1/evidence/ci/run-38173786554/attempt-1/gate-windows/gate-windows-suite.json) | `741df6f32f7c48c905b5ab7e75bea09fbf79c2a4caf70e9ed104c4e535b581f7` |

This is a manual independent verification of the **existing fast CI artifacts**. It is not a C.4 workload attestation, and it does not solve the v2 record/ZIP circularity.

**B10 disposition and diagnostic entry gate.**

Carry **W3.2-A1-01 OPEN / DEFERRED P3** unchanged. The two historical Windows failures remain [W3.2 attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38156277055/attempts/1) and [I0 attempt 1](https://github.com/VladChok/maya-toolkit/actions/runs/38168464063/attempts/1). Both failed the real Tool 001 click with a detached-element/timeout symptom; neither had the causal request/pin/render timeline needed to establish the cause. The unchanged B10 source blob is `0ede5de119d2d5571a19b736f83ff78cdf85e115`. The new Windows first-attempt pass is valid evidence for this sample, not a flake fix.

The readiness explanation remains plausible: initial catalog and category streams can settle across a generation switch, allowing reconciliation to remove the row being clicked. A product race is not excluded. P3 deferral permits bounded diagnosis; recurrent failures reduce CI reliability and cannot be hidden by reruns under Friday's rule.

Before I1 browser implementation, obtain Friday review of the existing [docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md:719–748](https://github.com/VladChok/maya-toolkit/blob/12f364b71aa4e9b094722460a837a8d55c6bf3fe/docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md#L719-L748) E-01…E-05 diagnostic entry gate:

- E-01: instrument the original readiness flow; record stage and causal timeline, target 200 iterations/OS.
- E-02: hold query-bearing categories **before dispatch**, render catalog A, switch/acknowledge B, release so categories pins B; verify invalidation/removal. If categories already pinned A, that is not valid evidence for this mechanism.
- E-03: exercise the inverse ordering with catalog held; prove B detail/200 and the specified stale-category state.
- E-04: prove both startup streams pinned/applied A, target attached, no startup request pending; then switch and use a real click, require 409/discard/reload. Target 200/OS.
- E-05: remove routes, reload, require exact settled B content; no click obligation after E-02 removed rows.

Keep 10 s holds released in finally, coordinator outside routed callbacks, per-request correlation, separate clock domains, 20 min/OS/batch and stop after three captured failing traces or resource exhaustion. Retain compact records for every iteration; unfinished targets are INCOMPLETE. E-02 alone proves a mechanism, not the old cause. Any E-04/E-05 failure is a product-defect candidate unless a documented harness/runner fault explains it; escalate to Friday. No B10 changes or diagnostics were executed here.

**Minimal correction and acceptance boundary.**

1. Close new findings 01 and 02 with mandatory typed constituent validation and exact fixture/HTTP identities.
2. Close finding 03 with the full approved H-REAL input/runtime sentinel registry.
3. Resolve finding 04 with a non-circular payload/provenance schema before the I1 collector is written; keep the explicit external trust boundary.
4. Add real CLI/scanner/archive controls for these cases, promote new test IDs into a new inventory without changing historical inventories, and preserve all 15 numerical limits. Version changed contracts rather than replacing frozen v2 silently.
5. Present a **new complete first-attempt CI run** at the corrected HEAD for independent closure. This review authorizes no run or implementation. Then Friday can decide on bounded B10 diagnostics and subsequent I1 authorization.

Even after these corrections, foundation acceptance would prove reviewed validator behavior, contract membership, small synthetic helper self-checks and the observed fast CI run. It would not prove FULL/LEAN/W-OBS workload performance, real family-bearing GenerationStore publication, all C.4 HTTP/browser/concurrency/privacy scenarios, live-intake privacy, Maya runtime, power-loss durability, adversarial isolation or production readiness. H-SWITCH and H-REAL remain separate evidence classes. Synthetic counts, file hashes and asserted environment fields cannot substitute for observed execution.

**Reproduction of the main CLI counterexamples (review-only; no workload).**

Run from an unchanged checkout of the reviewed commit. This uses only the policy module's fabricated JSON helper and the actual CLI; it does not invoke unittest discovery or any product/fixture builder. All outputs in this example are deliberately synthetic and must never be represented as real C.4 acceptance.

```python
import json, pathlib, runpy, subprocess, sys, tempfile
root = pathlib.Path.cwd()
p = runpy.run_path(str(root / "tests/test_toolvault_c4_acceptance_policy.py"))
sha = "a32695948a2064a62e28dd96bc8469191d636eff"
for mode in ("normal", "null", "fixtures", "http"):
    records = p["synthetic_records"](sha=sha)
    if mode == "null":
        for r in records:
            if r["suite"] == "fast":
                r["constituents"] = {k: None for k in r["constituents"]}
    if mode == "fixtures":
        p["find"](records, "fast", "windows")["constituents"]["fixtures"]["files"] = {
            k: {"worktree_sha256": "x", "blob_sha256": "x"}
            for k in ("unrelated-A", "unrelated-B")
        }
    if mode == "http":
        p["find"](records, "fast", "linux")["constituents"]["http"]["checks"] = [
            {"name": "same-one-check", "ok": True}
        ] * 24
    for synthetic in (True, False):
        with tempfile.TemporaryDirectory(prefix="c4-review-only-") as tmp:
            d = pathlib.Path(tmp)
            paths = []
            for n, record in enumerate(records):
                path = d / f"record-{n}.json"
                path.write_bytes(p["record_bytes"](record))
                paths.append(str(path))
            (d / "att.json").write_text(json.dumps(
                p["attestation"](records, synthetic=synthetic, sha=sha)
            ), encoding="utf-8")
            proc = subprocess.run([
                sys.executable, "-B", str(root / "tools/ci/toolvault_c4_acceptance.py"),
                "--expected-sha", sha, "--attestation", str(d / "att.json"),
                "--out", str(d / "out.json"), *paths
            ], cwd=root, capture_output=True, text=True, timeout=30)
            result = json.loads((d / "out.json").read_bytes())
            print(mode, synthetic, proc.returncode,
                  result["verdict"], result["problems"])
```

At the reviewed source the defective branches produce no problems; synthetic controls remain 3/CONTROL_PASS and the claimed-external forms return 0/ACCEPT. A corrected implementation must reject the mutated modes even when their containing payload hashes are consistent.

**STOP FOR FRIDAY REVIEW.**
