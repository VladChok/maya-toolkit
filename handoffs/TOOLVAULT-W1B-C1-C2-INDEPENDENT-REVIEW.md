# TOOLVAULT — W1-B / C.1 + C.2 INDEPENDENT BACKEND REVIEW

**FROM:** Friday / Maya ToolVault  
**TO:** Codex / Independent Backend Reviewer  
**TYPE:** Source/contract/security review + evidence  
**STATUS:** ISSUED / REVIEW ONLY / TAKE=0  
**PRIORITY:** P1  
**NO PRODUCT WRITES / NO MERGE**

## 1. Context and accepted evidence

**W1-A is closed:** Windows-only 32/32 PASS and full Python 248/248 PASS at pinned `2d12d361726f7fb79c6255a7372b59eff2c59f01`, using `core.autocrlf=false`. Two independent sets of evidence exist:

- Friday acceptance: `review/toolvault-w1a-friday-acceptance` / `handoffs/FRIDAY-W1A-ACCEPTANCE.md`.
- Codex results: `review/toolvault-w1a-windows-qa-20261011` @ `cb7dbe9e67d2f9d5c71a2b549c454d500df26e25`.
- Maya Architect results / matrix: `review/toolvault-w1-backend-gate` @ `206aad91c7b069c6aaaad3774ce8d9012fba558c`.

**Do not repeat W1-A** without a particular discrepancy requiring retest. Do not misclassify full-suite PASS as source-review acceptance.

PR #2 (`https://github.com/VladChok/maya-toolkit/pull/2`) remains DRAFT / DO NOT MERGE. Friday is preparing a reduced code/test/docs integration route, **not** a 97 MB evidence merge.

## 2. Exact source baselines

Repo: `VladChok/maya-toolkit`.

1. **C.1 Registry Catalog Adapter**: `33dc080` (original implementation, inspect full SHA).
2. **C.2 HTTP Registry integration**: `b943c03` (original implementation, inspect full SHA).
3. **P13 static route allow-list delta**: `d349088` (compare parent vs commit; focus `toolvault/backend/read_api.py`).
4. **Integrated product state:** `2d12d361726f7fb79c6255a7372b59eff2c59f01`.

The C.1/C.2 source-handoff ZIP was independently reported byte-identical to the implementation blobs. **The original review verdicts and their exact conditions were not found** after branch and local evidence search. Do not claim the alleged “PASS WITH CONDITIONS” as confirmed. Conduct a **new independent review**.

Read the source and code paths, not only commit messages or prior summaries.

## 3. Review requirements

### C.1 / Catalog Adapter
- Registry `family`/package/evidence/claims schema -> catalog/detail projection.
- Exact metadata/provenance, unknown/empty status semantics, no invented Installed/Compatible/Verified attributes.
- IDs, ordering, pagination, filtering, bounds, duplicate handling and read-only behavior.
- Trust boundary: synthetic fixture vs live filesystem/inventory.

### C.2 / HTTP
- Routes and methods, validation of query parameters, cursor/limit/ID bounds, request budgets, error envelope.
- HTTP 409 stale revision, 413 detail-too-large, 503 unavailable; no misleading empty-data fallbacks.
- Safe handling of absent/large/invalid inputs, default binding/loopback, response encoding and leakage risk.
- Preview path confinement and content digest verification; file service must be strictly allow-listed.
- Concurrency/read consistency with Registry generations, especially stale revisions.

### P13 allow-list modification
- Compare `read_api.py` before/after `d349088`, enumerate static asset routes for fixture vs registry UI.
- Test that path traversal, aliases, URL decoding, query strings, unknown file paths and unwanted file types fail closed.
- Check intended assets stay accessible without exposing other repo/private files.
- Note changes relative to C.2 review baseline.

### W1 findings to take into account
- On Windows default `core.autocrlf=true`, a digest-protected fixture converts LF -> CRLF, producing 409. The intended W2 remedy is **scoped `.gitattributes`** for `toolvault/fixtures/**`; recommend safest syntax but **do not implement**.
- Four non-failing socket tracebacks appeared during Chromium suite; classify as noise vs actionable after inspecting causes, avoid unsupported claims.
- C.4 (independent HTTP/Chrome load and concurrency/privacy testing), live intake, trusted-root bootstrap, cross-account isolation and power-loss durability are **out of this acceptance scope**; record explicit unresolved limitations, not hidden PASS.

## 4. Execution / evidence

- Work from clean checkout at pinned integrated SHA; use historical diffs for C.1/C.2/P13.
- Static review first; **focused tests may run on synthetic fixtures**, no live user-library scan.
- Capture exact commands, platform, scope, file/line evidence, PASS/FAIL/BLOCKED/NOT RUN.
- Identify findings as P0/P1/P2 with reproduction and risk; distinguish implementation defects from untested conditions.
- Never upgrade UNKNOWN to ACCEPT on the strength of W1-A tests alone.

## 5. Deliverables

Create a separate **review-only branch** and publish:

1. `C1-C2-INDEPENDENT-REVIEW.md` with gate verdict **ACCEPT / CONDITIONAL ACCEPT / FAIL / BLOCKED** for each C.1, C.2 and P13 delta, tested scope, findings and evidence.
2. `C1-C2-CONTRACT-MATRIX.md` matching C.1 projection, C.2 HTTP, P11 generation semantics and P12 UI assumptions.
3. `CRLF-FIX-RECOMMENDATION.md` with exact proposed `.gitattributes` rule, potential side effects and Windows regression gate. No code changes.
4. `W1-B-FRIDAY-HANDOFF.md` with concise decision proposal, residual risks and exact immutable references.

**STOP** after publishing: return review branch, SHA, links, counts, blockers and proposed acceptance scope to Friday.

## 6. Prohibitions

**TAKE=0 / REVIEW ONLY.**
- Do not change product, backend, frontend, tests, fixture bytes, API/schema or previously captured evidence.
- Do not add `.gitattributes` or CI yet.
- Do not open live intake or inspect real Maya-tool folders.
- Do not change PR #2 status, merge, update `main`, or start W2 integration.
- Don't invent the missing historic C.1/C.2 reviewer verdict; this review is a new replacement evidence gate.

## Exit

W1-B passes only when the **independent** reviewer establishes a documented verdict on C.1/C.2/P13 in the synthetic-only scope, with each open limitation explicit. Friday alone decides acceptance and W2 authorization.
