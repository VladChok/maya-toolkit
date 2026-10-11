# TOOLVAULT W1-B2 — Independent C.1–C.2 source gate

- Reviewer: Codex / Backend Reviewer.
- Authorization: Friday, W1-B2 / independent review only / TAKE=0.
- Integrated source: `2d12d361726f7fb79c6255a7372b59eff2c59f01`.
- Branch: `review/toolvault-w1-b2-c1-c2-independent-gate`.
- Scope: validated synthetic Registry data and loopback read-only serving.
- Basis: direct source and test inspection, commit diff inspection, and concrete synthetic reproductions. Passing tests support the verdict; they are not the verdict.
- No product, regression-test, API, attributes, PR or main changes are included.

## Separate source verdicts

| Component | Verdict | Reason |
|---|---|---|
| C.1 Registry Catalog Adapter | **ACCEPT** | The projection, authority of stored statuses, deterministic pagination, revision binding, evidence scope and explicit field privacy boundary meet the reviewed synthetic contract. No defect found in these source responsibilities. |
| C.2 Registry HTTP integration | **CONDITIONAL** | GET/HEAD, bounds, stale/error responses, one-generation pin and read-only provider separation are sound in the reviewed scope. Two P2 conditions remain: a timing-sensitive closure assertion and a repeated response attempt after socket failure. |
| P13 static serving | **CONDITIONAL** | Literal provider-specific file maps prevent unintended file exposure. “Exact route” semantics require explicit acceptance of percent-decoded aliases (P3); no traversal escape was found. |

These are new independent source verdicts. They do not reconstruct the missing original signed-off handoff or lift the project integration gate. C.4 remains a separate later gate.

## Source identity and evidence provenance

| Slice | Introducing commit | Files inspected |
|---|---|---|
| C.1 | `33dc080474e3f95dd76b83337409bc02c0becf07` | `toolvault/core/registry_catalog_adapter.py`; `tests/test_toolvault_registry_catalog_adapter.py` |
| C.2 | `b943c0382755cf9e09505ac773ca9fece1b69e34` | `toolvault/backend/read_api.py`; `tests/test_toolvault_read_api.py` |
| P13 | `d349088f7e6cee2d6578f92b2141e2afe4fcb01b` | Static dictionaries and dispatch in `read_api.py`; `tests/test_toolvault_registry_ui_static.py` |

The supplied P13 ref resolves to the full SHA above. C.1 product and test files are unchanged between their introducing commit and the integrated pin. The only subsequent change to the C.2 product file is P13's literal maps and static dispatch; no later source change exists through the pin.

The [existing W1 matrix](https://github.com/VladChok/maya-toolkit/blob/206aad91c7b069c6aaaad3774ce8d9012fba558c/handoffs/toolvault-w1/BACKEND-GATE-MATRIX.md) records the original verdicts as missing. It was read as context. W1-A execution and W1-B evidence inventory were not repeated.

The prior independent targeted run at the same product pin is retained as supporting evidence: **52 PASS / 0 FAIL / 0 ERROR / 0 SKIP**, 10.541 s (16 C.1, 23 read API, 13 P13 static/page tests). [Copied log](evidence/prior-targeted-52.log); [original immutable publication](https://github.com/VladChok/maya-toolkit/blob/926fc4c869a7d9d58fdf00931b56fe6f213078f4/review-evidence/c1-c2-p13-targeted.log). This run is not claimed as new W1-B2 execution.

W1-B2 adds two deterministic C.2 probes, on Windows 10 Pro 19045 / Python 3.13.15 / SQLite 3.50.4 / NTFS. They use one disposable synthetic SQLite fixture. [Reproduction source](evidence/reproduce-c2.txt), [observed output](evidence/c2-deterministic-probes.log). No real collection, live intake, tool execution or Maya access is involved.

## Required source checks

References below use one-based lines in the pinned integrated files.

| Check | Source reasoning and test inspection |
|---|---|
| C.1 Registry mapping | Adapter lines 127–192 and 208–308 project families as tools and packages as versions. Candidates never become cards. Unsupported source/kind/installation/compatibility fields remain empty or unknown; package license fields do not claim family clearance. Tests cover candidate-only, zero-package and multiple-package families. |
| Status authority | Adapter lines 175–187 and 298–302 copy inventory/verification status from the stored family; neither package count nor evidence grade promotes it. The trusted synthetic builder validates VERIFIED evidence. The Registry reader verifies integrity/revision; it does not independently prove the truth of a runtime claim or arbitrary externally authored database. |
| Revision binding and cursors | Adapter lines 72–113 enforce canonical base64, exact payload shape, nonnegative integer offset, route/filter signature and lowercase revision. Valid stale revisions return 409; malformed or mismatched cursors return 400. Tests inspect A→B→A2 and cross-route/family binding. Page limit is intentionally not part of the signature, allowing a different valid continuation page size. |
| Categories, filtering, pagination | Adapter lines 115–172 and 339–365 use parameterized category/query values, stable ID tie breaks and bounded LIMIT/OFFSET. Categories count distinct families, not packages; category counts are not additive across categories. Tests cover duplicate display names, 105-family paging, exact filtering and category paging. The bounded SQL-count test is not a 25,000-row performance proof. |
| Evidence and claims scope | Adapter lines 220–253 and 310–337 include family claims plus claims of that family's packages; candidate claims are excluded. Returned evidence and grades are direct family evidence only. Detail has first 20 rows and explicit total/continuation; tests cover 0/20/21 and package/candidate exclusion. |
| Privacy boundary | Explicit response objects omit candidate paths, local_ref_id, package membership links and source bytes. _provenance exposes selected public fields; origin_ref is an opaque provenance ID. Privacy tests use negative sentinels. This accepts validated synthetic input, not hostile same-account DB rewriting or a live collection privacy audit. |
| C.2 GET/HEAD and JSON limits | read_api.py lines 100–121 and 143–217 serialize complete JSON before headers and enforce the 256 KiB cap. HEAD uses the same size/status but no body. Tests cover actual oversized evidence response, 413 envelope and HEAD parity. |
| HTTP query bounds and continuation | Lines 40–76 and 219–228 validate scalar parameters, URI/query caps, strict query parsing and at most eight fields. Continuation feasibility uses original encoding/order and replacement of an existing cursor. Adapter validates decoded query/page/cursor bounds. Tests cover long Unicode, reordered/encoded parameter names, 400/414 and cursor replacement. |
| 409/413/503 and read-only constraints | Lines 143–217 select one explicit provider/pin; Registry never enables source preview. Stale guards/cursors produce 409, detail/response caps 413, unavailable Registry 503 with a generic envelope and no fixture fallback. Mutation methods return 405. No SQL mutation, source scan or executable action is introduced. |
| Host/Origin and failure handling | Lines 123–141 accept only the loopback host/port and matching optional Origin, deny bodies/Transfer-Encoding. The server binds 127.0.0.1. Tests assert rejection of hostile Host/Origin. Lines 291–301 close the pin during exception unwinding but attempt another response after socket errors: condition B2-C2-02. |
| P13 routes and files | Lines 27–36 and 231–241 use literal values rooted at the trusted UI directory. User input never supplies a filesystem filename. Fixture has four original routes; Registry has nine route keys and excludes app.js. Directories, unknown files, package.json, case variants and traversal do not match a map. |
| P13 encoded paths and MIME | Path decoding occurs once at line 222; lookup then requires an exact dictionary key. Encoded traversal is rejected; encoded spellings of an allowed key are accepted (B2-P13-01). MIME derives only from the suffix of a literal .html/.js/.css filename. Existing static tests inspect body bytes, MIME, no-store/nosniff/CSP, HEAD and allowed module imports. |

[C.1 source](https://github.com/VladChok/maya-toolkit/blob/2d12d361726f7fb79c6255a7372b59eff2c59f01/toolvault/core/registry_catalog_adapter.py), [C.1 tests](https://github.com/VladChok/maya-toolkit/blob/2d12d361726f7fb79c6255a7372b59eff2c59f01/tests/test_toolvault_registry_catalog_adapter.py), [C.2 source](https://github.com/VladChok/maya-toolkit/blob/2d12d361726f7fb79c6255a7372b59eff2c59f01/toolvault/backend/read_api.py), [C.2 tests](https://github.com/VladChok/maya-toolkit/blob/2d12d361726f7fb79c6255a7372b59eff2c59f01/tests/test_toolvault_read_api.py), [P13 tests](https://github.com/VladChok/maya-toolkit/blob/2d12d361726f7fb79c6255a7372b59eff2c59f01/tests/test_toolvault_registry_ui_static.py).

## Findings and all open source conditions

No P0/P1 defect was established in the reviewed source scope.

| ID | Severity / type | Evidence | Closure criteria |
|---|---|---|---|
| **B2-C2-01** | **P2 — test synchronization defect** | tests/test_toolvault_read_api.py:505, 559, 577 assert open_pins == 0 immediately after a client response. The server retains the pin through its write at read_api.py:200–217. The deterministic probe delays only the cleanup tail and observes HTTP 200, one item and open_pins=1 after client read; releasing the tail closes it to 0. This is a valid scheduling window, not a product pin leak. | In a separately authorized test change, synchronize with completion of server cleanup before asserting closure, while retaining an assertion that the pin is alive through serialization/write. Alternatively Friday may accept this known flaky assertion explicitly as a deferred evidence condition. No assertion was edited here. |
| **B2-C2-02** | **P2 — product disconnect/error handling defect** | read_api.py:291–301 catches OSError from a response write and invokes _error. A disconnected sink probe records attempts [200,503], then an uncaught BrokenPipeError; the pin is nevertheless closed. This gives a concrete explanation compatible with the earlier socket traces. The probe injects writer failure; it is not a claim that every OS disconnect has identical timing. | In a separately authorized change, distinguish client disconnect/response-started failures from pre-response catalog failure. A disconnected client must cause no second status/response and no unhandled traceback; the pin must still close. Verify synthetic aborts plus 503 for a genuine unavailable store. Friday may defer this diagnostic defect explicitly. |
| **B2-P13-01** | **P3 — route contract ambiguity** | read_api.py:222 unquotes before static lookup. Prior probe: /%72egistry.html and /browser/adapters/registry/%69ndex.js yield Registry 200 / fixture 404; encoded traversal yields 404. These expose only already allowed files, not new filesystem resources. | Friday must explicitly accept exact matching of the once-decoded path and document that percent-encoded aliases are allowed, or authorize a separate raw-target policy change with tests. No routing change is made here. |

Synthetic reproduction from the repository root:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$probeSource = Get-Content handoffs/toolvault-w1-b2/evidence/reproduce-c2.txt -Raw
py -3.13 -B -c $probeSource
```

Use an empty disposable TEMP/TMP directory on NTFS when reproducing. The script constructs and cleans its own synthetic fixture; its cleanup delay and failing sink are test instrumentation, not a source edit. [Static alias/traversal output](evidence/prior-static-path-probe.log).

## Scope limits and Friday decision

C.1 acceptance requires the existing trusted, validated synthetic Registry pipeline and borrowed immutable connection. Truth of runtime claims, arbitrary external DB admission, live intake, real source preview and same-account adversarial replacement are outside it.

C.4 remains separately open: independent HTTP/Chromium smoke, 25,000-row load, privacy audit and concurrent publish/read acceptance. Existing unit scenarios, including a concurrent publication test, do not close C.4.

The CRLF portability condition already accepted in W1-A remains recorded for its separately authorized fix; this task does not edit attributes or repeat that regression. This report supplies the missing new C.1/C.2 source verdicts and explicit P13 review. Friday must decide whether to accept or defer the listed conditions. **STOP FOR FRIDAY REVIEW.**
