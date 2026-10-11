# W1-B → Friday — independent backend review handoff

**Status:** REVIEW PUBLISHED FOR FRIDAY ACCEPTANCE; **TAKE=0 / NO MERGE**. This handoff proposes decisions; Friday alone closes W1-B.

## Immutable product references

| Scope | Commit |
| --- | --- |
| C.1 original | `33dc080474e3f95dd76b83337409bc02c0becf07` |
| C.2 original | `b943c0382755cf9e09505ac773ca9fece1b69e34` |
| P13 static delta | `d349088f7e6cee2d6578f92b2141e2afe4fcb01b` |
| Integrated reviewed product | `2d12d361726f7fb79c6255a7372b59eff2c59f01` |
| W1-A Friday acceptance | `review/toolvault-w1a-friday-acceptance` (accepted 32/32 Windows-only and 248/248 full Python; not rerun here) |

The W1-B review-only branch is `review/toolvault-w1b-independent-20261011`. Its published commit SHA is supplied in the delivery message; no product file is modified in that branch.

## Proposed gate

- **C.1: ACCEPT** for bounded synthetic read-only Registry projection.
- **C.2: CONDITIONAL ACCEPT** for bounded synthetic HTTP integration.
- **P13 static delta: FAIL** on the explicit alias/query fail-closed check; intended asset set and traversal denial pass.
- **Overall W1-B: source review completed with a P13 correction blocker**, not merge readiness and not W2 authorization.

The exact former reviewer verdicts for C.1/C.2 remain unavailable. These are replacement independent-review verdicts, not a claim that historic conditions were recovered.

## New findings and counts

1. **W1B-01, P2:** percent-encoded static aliases reach allowed Registry assets (`/%72egistry.html` and an encoded module path both 200), and an empty query marker is accepted. Unknown files/traversal were 404. This contradicts the documented raw exact-route rule; arbitrary file access was not reproduced.
2. **W1B-02, P2:** `core.autocrlf=true` changes the digest-protected fixture from 164 LF bytes to 167 CRLF bytes. One focused test error and one failure arose from 409 `stale_source`; 38 Registry/P13 tests passed when fixture preview tests were excluded. Proposed exact two-file `.gitattributes` rule is documented, not applied.
3. **W1B-03, P2 observability:** four W1-A socket tracebacks are consistent with client disconnects/aborts; no failed assertion. Do not claim an additional security guarantee from their absence or presence.
4. **W1B-04, P2 future-data gate:** relative path-like strings can be carried by free-text Registry fields. Real intake privacy needs a separate contract/proof.

**Executed here:** 52 focused tests → 50 pass + 1 FAIL + 1 ERROR (CRLF fixture), exit 1; narrower 38 Registry/static tests → 38 pass, exit 0; independent disposable real-HTTP alias probe, exit 0. **Not rerun:** W1-A 248/248 and 32/32, Chromium suite, full Python suite, Maya, live inventory.

## Report set

- [Independent review](C1-C2-INDEPENDENT-REVIEW.md)
- [P11/C.1/C.2/P12 contract matrix](C1-C2-CONTRACT-MATRIX.md)
- [CRLF recommendation](CRLF-FIX-RECOMMENDATION.md)

## Acceptance boundary / next decision

Friday can accept the C.1 synthetic scope and conditional C.2 scope, but P13 requires correction and re-review. A distinct W2 correction TASK can address canonical static paths and LF fixture checkout behavior for canonical static paths and LF fixture checkout behavior. Do not merge PR #2 or begin live intake from this review. C.4 HTTP/Chrome load/concurrency/privacy testing, trusted-root bootstrap, cross-account isolation, power-loss durability and real Maya runtime remain open.
