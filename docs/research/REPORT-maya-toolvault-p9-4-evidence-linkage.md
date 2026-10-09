# ToolVault P9.4 — Evidence Linkage Report

**Status:** P9.4 RESEARCH ONLY / EVIDENCE LINKAGE / TAKE=0

## Scope and authoritative sources
- [P8 source PR #1](https://github.com/VladChok/maya-toolkit/pull/1) at `9c64efe6cc28da33f694effbcdebd72838070852`: **OPEN / NOT MERGED**, 10 Python scripts + README. Git blob SHA-1 values were independently retrieved via the pinned Git tree, and correspond to **redacted committed sources**.
- [P9.3 provenance review](https://github.com/VladChok/maya-toolkit/blob/ac5f8f04036f339821252c1413aee7789846d501/docs/research/REVIEW-maya-toolvault-p9-3-p8-source-admission.md).
- Task-provided P8 original hashes, test results, journal states and runtime observations are historical assertions. Source evidence available on GitHub does **not** include the original ten SHA256 values, so no missing hash was invented.

## Source → hash → archive linkage

**SOURCE VERIFIED:** 10/10 at pinned Git commit, with exact per-file Git blob SHA-1 recorded in [P8 Evidence Ledger](../contracts/P8-EVIDENCE-LEDGER-v0.1.json). **HASH VERIFIED:** 0/10 original-to-redacted pairs; original and redacted-export SHA256 values are not available in the inspected GitHub materials. The README reports eight substitutions with `<LOCAL_PATH>` and pre-export original SHA256 validation, but does not provide per-file SHA256 values or per-file redaction counts.

Git blob SHA-1 ≠ file SHA256. Archived content ≠ original raw bytes after replacement. Each ledger record therefore contains distinct nullable original_sha256, redacted_export_sha256 and git_blob_sha1 fields and explicit status.

## Historical test linkage

| Stage | Linked source | Reported historical decision | Current evidence grade |
|---|---|---|---|
| P8.7 | `maya_toolvault_p87_transaction_test.py` | `SANDBOX_TEST_PASSED_NOT_INSTALL_AUTHORIZED` | TEST_REPORTED / REPORT_NOT_IN_REPOSITORY |
| P8.8 | `maya_toolvault_p88_fault_tests.py` | `SANDBOX_NEGATIVE_TESTS_PASSED_NOT_INSTALL_AUTHORIZED` | TEST_REPORTED / REPORT_NOT_IN_REPOSITORY |
| P8.10 | `maya_toolvault_p810_validate.py` plus `maya_toolvault_p89_installer.py` | `P810_SANDBOX_PASSED_NOT_INSTALL_AUTHORIZED` | TEST_REPORTED / REPORT_NOT_IN_REPOSITORY |
| P8.11 | `maya_toolvault_p811_final_gate.py` plus P8.9 | `FINAL_PREFLIGHT_PASSED_INSTALL_NOT_AUTHORIZED` | TEST_REPORTED / REPORT_NOT_IN_REPOSITORY |

**Pinned P8.11 installer SHA256:** `1474ef0f67eb078e32a19967832b98ef5abdc89f3691588068fcf925366fdd7c` is **SOURCE-LITERAL VERIFIED** in P8.11 (constant `TESTED_SHA256`). It is **not independently established** as equal to the original P8.9 hash, the redacted PR copy hash or the historical P8.10 report hash. [P8.11 source](https://github.com/VladChok/maya-toolkit/blob/9c64efe6cc28da33f694effbcdebd72838070852/toolvault/recovery/p8/scripts/maya_toolvault_p811_final_gate.py).

No archived scripts were executed. **TEST REPRODUCED: 0**.

## Journal linkage (metadata only)

| Tool | Previously reported journal | Evidence grade | Maya functionality inference |
|---|---|---|---|
| PlugIt 3.2 | COMMITTED / 291 entries | USER_REPORTED_PREVIOUSLY_READ; JOURNAL_STATE_VERIFIED = NO | None |
| ziRail 0.97 | COMMITTED / 10 entries | USER_REPORTED_PREVIOUSLY_READ; JOURNAL_STATE_VERIFIED = NO | None |
| Quick Copy Paste | COMMITTED / 1 entry | USER_REPORTED_PREVIOUSLY_READ; JOURNAL_STATE_VERIFIED = NO | None |

Raw journals were not accessed or uploaded. `COMMITTED` reports installation transaction completion, **not** Maya UI correctness or full operation correctness.

## Maya 2026.3 observation matrix

| Tool | SOURCE | INSTALL JOURNAL | UI | BASIC FUNCTION | FULL FUNCTION | COMPATIBILITY |
|---|---|---|---|---|---|---|
| PlugIt 3.2 | P8 pipeline source only; vendor source not admitted | USER_REPORTED COMMITTED 291 | USER_OBSERVED PASS | NOT PROVEN | NOT PROVEN | UI only, USER_OBSERVED |
| ziRail 0.97 | P8 pipeline source only; vendor source not admitted | USER_REPORTED COMMITTED 10 | USER_OBSERVED | USER_OBSERVED basic guide | NOT PROVEN | Basic use, USER_OBSERVED |
| Quick Copy Paste | Adapted local PySide6 version ≠ archived original package | USER_REPORTED COMMITTED 1 | USER_OBSERVED PASS | USER_OBSERVED partial | NOT PROVEN | Adapted copy, USER_OBSERVED |

**RUNTIME VERIFIED (independent): 0.** P8 acceptance remains user-observed; any prior install journal state is not independent runtime evidence.

## Exact evidence gaps / next bounded request

1. Original SHA256 values for all ten files, source of each value and time of observation (metadata only).
2. Original→redacted-export SHA256 evidence and per-file redaction counts; no raw private paths.
3. Historical P8.7, P8.8, P8.10 and P8.11 report excerpts containing schema, source hashes, decision and test counts — sanitized before transfer.
4. P8.10 `tested_script_sha256`; P8.11 `observed_installer_sha256`, pin comparison and result for every checked package.
5. Journal schema, version, state, entries count, commit time and hash of sanitized metadata only — not destinations/files.
6. Separate provenance for locally adapted Quick Copy Paste source and its Maya 2026.3 run.
7. Reproducible bounded Maya smoke/functional tests only under a **new explicit implementation/test authorization**, not in P9.4.
8. License, ownership and third-party attribution clearance; clarify authoritative installed-state inventory.

## Registry ownership and invariant

P8 evidence ledger is a **research evidence projection**, not installed-state authority. Original archive PR remains unmerged. P9 library registry must link this ledger, not multiply donor source-set rows; original P9.3 archive classification remains ARCHIVE_ONLY. No step here approves import, execution, installation, rollback or merge.

**STOP: P9.4 RESEARCH ONLY / EVIDENCE LINKAGE / TAKE=0.**
