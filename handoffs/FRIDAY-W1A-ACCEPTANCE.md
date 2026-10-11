# FRIDAY — W1-A ACCEPTANCE DECISION

**Decision:** ACCEPTED WITH CONDITIONS (test execution gate only)  
**Pinned product commit:** `2d12d361726f7fb79c6255a7372b59eff2c59f01`  
**Codex evidence:** `review/toolvault-w1a-windows-qa-20261011` @ `cb7dbe9e67d2f9d5c71a2b549c454d500df26e25`  
**Architect evidence:** `review/toolvault-w1-backend-gate` @ `206aad91c7b069c6aaaad3774ce8d9012fba558c`

## Observed records
- Codex: Windows-only **32/32 PASS**, full Python suite **248/248 PASS**, zero FAIL/ERROR/SKIP on Windows 10 / NTFS / Python 3.13.15, `core.autocrlf=false`.
- Windows-only per-module count in Codex: **19 walker/ABI + 13 Generation Store = 32**; the Architect report grouped them as 17+15. Use exact test IDs when reconciling categories. This discrepancy does **not** change observed total.
- In a default `core.autocrlf=true` clone, **1 FAIL + 1 ERROR** occur because the digest-protected fixture's LF line endings are converted. This is a portability defect to fix in W2 using scoped `.gitattributes`.
- Four non-failing loopback socket tracebacks are recorded; no test assertion failed. Retain diagnostics, no current P1 escalation.

## Friday gate
- **W1-A independent Windows execution gate: CLOSED / ACCEPTED WITH CONDITIONS.**
- **W1-B backend source acceptance: OPEN**: C.1/C.2 original source-review verdicts absent; independent review required including P13 static allow-list delta.
- **W2 preparation only** may follow a separate authorization and must include LF fixture preservation plus default Windows checkout regression.
- `main` unchanged; PR #2 remains DRAFT / DO NOT MERGE; no product code or test modification is approved by this acceptance record.
