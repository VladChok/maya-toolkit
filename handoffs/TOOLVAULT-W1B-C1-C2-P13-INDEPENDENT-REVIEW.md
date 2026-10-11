# ToolVault W1-B — Independent C.1/C.2 and P13 static allow-list review

- **Type:** Source review only; no product or test changes
- **Pinned product SHA:** 2d12d361726f7fb79c6255a7372b59eff2c59f01
- **Scope:** C.1 Registry Catalog Adapter, C.2 Registry HTTP integration, P13 static allow-list delta
- **Reviewer verdict:** PASS WITH CONDITIONS for this narrow scope. Friday retains the W1-B gate decision.

## Reviewed revisions and method

| Slice | Introducing SHA | Reviewed files |
|---|---|---|
| C.1 | 33dc080474e3f95dd76b83337409bc02c0becf07 | toolvault/core/registry_catalog_adapter.py; tests/test_toolvault_registry_catalog_adapter.py |
| C.2 | b943c0382755cf9e09505ac773ca9fece1b69e34 | toolvault/backend/read_api.py; tests/test_toolvault_read_api.py |
| P13 static delta | d349088f7e6cee2d6578f92b2141e2afe4fcb01b | toolvault/backend/read_api.py; tests/test_toolvault_registry_ui_static.py |

Neither reviewed product file changed after P13 through the pinned SHA. I read the source and tests, compared the P13 diff with C.2, checked Registry validation and the read-only connection, and ran only the three targeted Python modules. No third Windows-only run was made; W1-A already has two accepted Windows proofs.

Environment: Windows 10 Pro 19045, Python 3.13.15, SQLite 3.50.4, NTFS, LF-preserving checkout (core.autocrlf=false), synthetic temporary data.

Command: py -3.13 -B -m unittest tests.test_toolvault_registry_catalog_adapter tests.test_toolvault_read_api tests.test_toolvault_registry_ui_static -v

Observed: **52/52 PASS; 0 FAIL, 0 ERROR, 0 SKIP** in 10.541 s: C.1 16, read API 23, P13 static/page 13. See [targeted log](../review-evidence/c1-c2-p13-targeted.log).

## Claim-by-claim verdict

| Claim | Verdict | Direct evidence and limit |
|---|---|---|
| C.1 uses a supplied, query-only Registry | PASS | [Constructor](https://github.com/VladChok/maya-toolkit/blob/2d12d361726f7fb79c6255a7372b59eff2c59f01/toolvault/core/registry_catalog_adapter.py#L62) checks type and PRAGMA query_only; [InventoryRegistry](https://github.com/VladChok/maya-toolkit/blob/2d12d361726f7fb79c6255a7372b59eff2c59f01/toolvault/core/inventory_registry.py#L341) opens immutable/read-only. Adapter does not choose the active generation. |
| C.1 excludes candidate paths, local refs, source bytes | PASS for validated synthetic Registry data | Adapter projects explicit family/package/claim/evidence/category fields. [Privacy test](https://github.com/VladChok/maya-toolkit/blob/2d12d361726f7fb79c6255a7372b59eff2c59f01/tests/test_toolvault_registry_catalog_adapter.py#L290) checks private refs and relative paths; Registry validation rejects absolute paths in public text. This does not prove arbitrary unvalidated DB content safe. |
| C.1 pagination, revision and bounds | PASS | Cursor encoding, route/filter signature, generation revision and bounds are checked; detail/evidence/categories support expected revision. Tests cover malformed/stale cursors, A→B→A2, cross-route reuse, package/claim caps, and paged evidence. |
| C.2 explicit providers and request-scoped pin | PASS WITH CONDITION | Fixture/Registry providers are exclusive; [Registry route](https://github.com/VladChok/maya-toolkit/blob/2d12d361726f7fb79c6255a7372b59eff2c59f01/toolvault/backend/read_api.py#L143) projects, serializes, checks size and writes while pinned. Concurrent publication test checks revision. Condition C2-01 concerns the post-response timing assertion. |
| C.2 URI, response, fail-closed behavior | PASS WITH CONDITION | Route/parameter lists, length caps, 256 KiB JSON cap, HEAD, no-store/CSP, loopback bind, Host/Origin and mutation checks are present and tested. Registry source preview stays 404. Missing/corrupt active Registry gives 503 without a path in the response. Condition C2-02 concerns disconnect logging. |
| P13 provider-specific static allow-list | PASS | [Literal maps and dispatch](https://github.com/VladChok/maya-toolkit/blob/2d12d361726f7fb79c6255a7372b59eff2c59f01/toolvault/backend/read_api.py#L27) retain P10 fixture routes and serve named P13/P12 assets only in Registry mode. Traversal/unknown paths give 404; static parameters 400; mutations 405. Thirteen tests verify fixture bytes, MIME, headers, HEAD and module imports. |

## Conditions and observations

**C2-01 — timing-sensitive post-response pin assertion (P2, test evidence).** test_all_routes_zero_package_and_private_data checks store.open_pins == 0 immediately after the client reads a response. The server exits its pin context after socket write, while the client can complete its read before that exit. The [P13 record](https://github.com/VladChok/maya-toolkit/blob/d349088f7e6cee2d6578f92b2141e2afe4fcb01b/docs/ui/P13-REGISTRY-BROWSER-INTEGRATION.md) reports 2 failures in 92 baseline runs. Our targeted run passed. A separately authorized synchronization change would close this test evidence gap.

**C2-02 — aborted clients can cause a second write attempt and traceback (P2, diagnostics).** The [error handler](https://github.com/VladChok/maya-toolkit/blob/2d12d361726f7fb79c6255a7372b59eff2c59f01/toolvault/backend/read_api.py#L291) catches OSError from a socket write and calls the error sender even when the peer has disconnected or a response has begun. This is consistent with the four WinError 10053/10054 tracebacks in accepted W1-A evidence. It is not a failed assertion or demonstrated data leak. A separately authorized change should make disconnect handling quiet and avoid a second response.

**P13-01 — “exact” means after one URL decode (P3, contract wording).** The route unquotes the path before dictionary lookup. A synthetic probe found /%72egistry.html and /browser/adapters/registry/%69ndex.js return 200 only in Registry mode, serving the same public allow-listed files; encoded traversal returns 404. See [probe log](../review-evidence/static-path-probe.log). No extra file was exposed. If raw request-target spelling must be exact, the wording and implementation differ.

The older C.1/C.2 “PASS WITH CONDITIONS” handoff cited in the architecture overview is absent from the published audit record. This is a new independent verdict, not a reconstruction or closure of that missing handoff. Live collection, real Maya tools, power-cut durability and production rollout are outside scope.

## Recommendation to Friday

Accept this narrow source review with C2-01, C2-02 and P13-01 recorded. No new P1 source defect was found. W1-B remains open until Friday makes its remaining provenance and scope decisions. This report does not authorize W2, change PR #2 Draft, or change main.