# W1 — Recommendation to Friday

**W1 verdict: CONDITIONAL.**

- **Task A (Windows proofs): PASS.** All 32 Windows-only tests ran and passed on real NTFS without elevation. The full suite passes 248/248 on an LF checkout.
- **Task B (provenance): CONDITIONAL.** The C.1 and C.2 review verdicts could not be found, and no backend slice has a recorded independent ACCEPT.
- Route C stays in force until Friday rules on the points below.
- **Pinned code:** `2d12d361726f7fb79c6255a7372b59eff2c59f01`.
- **Reports:** [WINDOWS-TEST-REPORT.md](WINDOWS-TEST-REPORT.md) and [BACKEND-GATE-MATRIX.md](BACKEND-GATE-MATRIX.md).

## 1. PR #2 audit blockers

| Audit blocker | Status after W1 |
| --- | --- |
| P1-2 (part): 32 Windows-only proofs never run or recorded | **CLOSED.** 32/32 PASS with named tests, logs and SHA-256 (Windows 10 22H2, Python 3.13.15, non-admin). |
| P1-2 (part): no CI / no branch protection | **OPEN** for W3. Protection stays unavailable on the plan. |
| P1-1: backend acceptance gap | **PARTLY CLOSED.** Every backend slice now has test evidence at the pinned SHA on Windows and Linux. P10.4's FAIL is shown as fixed. Review packages were located and hashed. **Still open:** the C.1 and C.2 verdicts and conditions (UNKNOWN); no independent ACCEPT for any P11 slice. |
| P1-3: 97 MB of binaries | **RESOLVED BY DECISION** (Friday: keep them in the review branches). W2 must exclude them. |
| P2-1: stale status docs | **OPEN** for W2 (refresh in the integration branch). |
| **New P2: CRLF breaks the P10 fixture preview on a default Windows clone** | **OPEN.** Two tests fail with 409 stale_source when `core.autocrlf=true`, the Git for Windows default. Fix: a `.gitattributes` keeping `toolvault/fixtures/**` byte-exact. This needs a small authorized write. |

## 2. Conditions under which a synthetic-only backend can be accepted

Friday can record a **CONDITIONAL ACCEPT — synthetic-only backend** if Friday explicitly accepts these as scope limitations:

1. **Synthetic data only.** No live intake, no real collection scan; the walker stays isolated. The trusted root-handle bootstrap is unproven, so live intake stays **BLOCKED**.
2. **Generation Store** durability is proven against process kills only. Not proven:
   - power loss;
   - directory-entry persistence;
   - cross-account ACL isolation (D20);
   - a hostile process on the same account (D21/D22, partial).
3. **C.1 and C.2:**
   - Either the reviewer's original verdict and conditions are recovered, or Friday re-issues a short independent C.1/C.2 source review against `33dc080` and `b943c03`. The sources are proven identical to the handoff zip.
   - That review must also cover the 21-line P13 static allow-list change in `read_api.py` (`d349088`).
   - **C.4** (HTTP/Chrome smoke, 25 000-row load, privacy, concurrent publish/read) is deferred and named as a later gate.
4. **P10.3:** Friday lifts `Merge: HOLD` based on the fixed F1/F2 and the W1 re-check, and the CRLF fix lands in W2.
5. **Commit-email exposure** in history is accepted while the repo stays private (`main` already contains it).

## 3. May the code/tests/docs-only integration branch (W2) be built now?

**Not yet as a merge candidate. Yes as a preparation branch,** once Friday accepts the conditions in §2.

Recommended order:

1. **Friday decision** on §2. In particular, C.1/C.2: recover the verdict, or authorize a short re-review.
2. **W2 build** from `main` @ `ef08c95`:
   - only the 60 code/test/doc paths;
   - plus `.gitattributes` for the fixtures (`toolvault/fixtures/** -text`);
   - plus one refreshed gate/status document;
   - no `handoffs/` evidence.
   - Check: its tree equals `2d12d36` minus the evidence, plus the two additions. Rerun the W1 runner on a **default `autocrlf=true`** Windows clone; expected 248/248.
3. **W3:** minimal CI, plus a final full-stack regression and Friday approval.

The Inspector (I1.2) acceptance stands, and nothing in W1 needs UI rework.

**Unchanged:** product code, tests, API, `main`, PR #2 (still a draft).
