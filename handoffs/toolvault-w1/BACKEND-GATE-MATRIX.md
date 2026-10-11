# W1 Task B — Backend Gate Matrix (P10.3 · P11 · C.1 · C.2)

**Pinned code:** `2d12d361726f7fb79c6255a7372b59eff2c59f01`  
**Statuses:** ACCEPT / CONDITIONAL / FAIL / BLOCKED / UNKNOWN. An acceptance that is not recorded is not inferred from commit messages.

## 1. Where the records are

| Source | What exists | Immutable reference |
| --- | --- | --- |
| GitHub, every branch (30 refs, all history searched with `git log --all -S` and `git grep`) | Only secondary mentions: `docs/toolvault/P10.3-slice-verification.md` (author report), `ARCHITECTURE-OVERVIEW.md`, `MAYA-ARCHITECT-CURRENT-HANDOFF.md`, `MAYA-TOOLKIT-PROJECT-CONTEXT.md`. **No C.1/C.2 review verdict and no P11 acceptance on GitHub.** | Blob paths at `2d12d36` |
| Owner's local MAYA review folder (not on GitHub, found on the linked workstation) | Review packages and one independent verification report, listed in §3 | SHA-256 per file (§3). These are local drafts, not committed. |
| Owner's local `ToolVault_UI2-B2_C1-C2_Source_Handoff` (folder + zip) | The source set sent to the C.1/C.2 reviewer, without a verdict | Zip entries match git blobs, see §2 |

**Source handoff identity.** The four source files in the C.1/C.2 handoff zip are byte-identical (SHA-256) to the git blobs at `33dc080` (C.1) and `b943c03` (C.2). This proves *what* was sent for review. It does **not** prove the review outcome.

## 2. Gate matrix

"W1 evidence" means this audit's own run: [WINDOWS-TEST-REPORT.md](WINDOWS-TEST-REPORT.md) and the Linux runs in the PR #2 audit.

| Gate / claim | Status | Evidence (specific) | Outstanding conditions |
| --- | --- | --- | --- |
| **P10.3** fixture read-only slice (`091c952`) | **FAIL → fixed, re-verified by W1 → CONDITIONAL** | `P10.4-INDEPENDENT-VERIFICATION-REPORT.md` (local, sha256 `807b9796…dd4a`) reviewed `091c952`. Verdict **FAIL — FIX REQUIRED**: F1 overflow (`scrollWidth 1012` at 901–1000 px); F2 an over-long Unicode cursor is rejected. Fixed by `4e3b7be`, plus `85fd528`/`d63f12c` (URL bounds and cursor validation). W1 re-check at `2d12d36`: the fixture UI has `scrollWidth == clientWidth` at 390/899/900/901/920/1000/1180/1500 px; `test_long_unicode_cursor_round_trip_and_binding` and `test_unicode_pagination_http_boundaries_and_cursor_contract` PASS on Linux and Windows. | No P10.4 rerun by its original reviewer. **New: a default Windows CRLF checkout breaks the fixture preview** (409 stale_source); a `.gitattributes` fix is needed. The P10.3 doc still says `REVIEW PENDING / Merge: HOLD`; Friday must lift it. |
| **P11.1** inventory adapter prototype (`b98cacd`) | **UNKNOWN** | No review record found. Tests: 7/7 PASS (Windows), PASS (Linux). | Prototype status only. Not used by C.1/C.2/UI. |
| **P11.2** registry decision (doc, `847c2d9`) | **UNKNOWN** (approval) | The document says "design proposal". The implementation was later checked against code and tests, not against the doc. | Friday approval of the doc as a decision record, or a note that it is historical. |
| **P11.3 / 3.1** Registry v1 foundation (`cde277a`, `21f803a`) | **UNKNOWN → CONDITIONAL** | `P11.3_OFFLINE_SOURCE_REVIEW.md` (`c098042c…b64c`) and `P11.3.1_FINAL_DIFF_REVIEW.md` (`4bb598ca…4a94`). Both are author **review packages** (full diffs, commands); neither contains a verdict. W1: `test_toolvault_inventory_registry` 15/15 PASS on Windows and Linux. | No independent verdict. Synthetic-only. |
| **P11.4-A / A.1** Windows handle walker (`c78514e`, `6b19b4a`) | **CONDITIONAL** | `P11.4-A_FINAL_SOURCE_WINDOWS_PROOF.md` (`d0b67e73…340b`), status `FINAL REVIEW READY / LIVE INTAKE BLOCKED`. `P11.4-A.1_FINAL_SOURCE_REVIEW.md` (`cf0a3c2d…b228`), same status. **W1 independently ran all 17 Windows tests: 17/17 PASS**, real NTFS, non-admin, every reparse, ACL and junction case executed. | Trusted root-handle bootstrap not proven (A.1 §76). Not an atomic snapshot. **Live intake stays BLOCKED.** No acceptance verdict recorded. |
| **P11.4-B.1** typed synthetic intake (`4af4e74`, `169fc9d`) | **CONDITIONAL** | `P11.4-B.1_FINAL_SOURCE_REVIEW.md` (`90d8b8bb…d696`), status `FINAL REVIEW READY / LIVE INTAKE BLOCKED / MERGE HOLD`. W1: intake 19/19 PASS (Windows, Linux). | Accepts only `SYNTHETIC_FIXTURE`. No verdict recorded. |
| **P11.4-B.2 / B.3** Generation Store and crash recovery (`14fbb37`, `a86020f`, `ff6ed7b`, `878f00a`) | **CONDITIONAL** | `P11.4-B.2_FINAL_SOURCE_REVIEW.md` (`e78a85a8…8975`): `WINDOWS DURABILITY UNPROVEN / MERGE HOLD`. `P11.4-B.3_FINAL_SOURCE_REVIEW.md` (`6d432cca…ff60`): `B.3 ACCEPTANCE HOLD`; D-matrix D01–D09, D11–D16, D19 PASS; D10, D17, D18, D21, D22 INCONCLUSIVE; D20 NOT RUN. Commit `878f00a` added dedicated `d10`, `d17` and `d18` hot-journal tests. **W1: all 15 NTFS process proofs PASS on Windows** (including `d10`, `d17`, both `d18`); store module 46/46. | Process kill ≠ power loss: **power-loss durability unproven**. D20 cross-account ACL isolation NOT RUN. D21/D22 same-account adversary only partially covered. Control DB and Registry file are not one atomic transaction (documented). |
| **C.1** Registry Catalog Adapter (`33dc080`) | **UNKNOWN** (verdict) / tests PASS | "Source review PASS WITH CONDITIONS per handoff" appears only secondhand in `TOOLVAULT-ARCHITECTURE-STATUS.md` (`97290261…eb5f`), `TOOLVAULT-COMMIT-MANIFEST.md` (`29adc789…67b7`) and the GitHub docs above. The verdict document itself was **not found**; its conditions are not enumerated anywhere. The contract basis is `TOOLVAULT-P11.4-C.0.1-CONTRACT-FREEZE.md` (`4dfb3f8d…5e54`, `CONTRACT READY / C.1 IMPLEMENTATION HOLD`). Reviewed source = commit (§1). W1: catalog adapter 16/16 PASS. | Recover the reviewer's C.1 verdict and its conditions, or re-review. The C.0.1 freeze is not published on GitHub. |
| **C.2** HTTP Registry integration (`b943c03`) | **UNKNOWN** (verdict) / tests PASS | Same secondhand mentions; "158/158 tests, independent C.4 acceptance pending". Reviewed `read_api.py` = blob at `b943c03`. **Changed after review:** `d349088` (P13) added the static allow-lists `FIXTURE_STATIC`/`REGISTRY_STATIC` (+16/−5 lines; no API route change). W1: `test_toolvault_read_api` 23/23 PASS (LF). | Recover the verdict and its conditions. **C.4 (independent HTTP/Chrome smoke, 25 000-row load, privacy, concurrent publish/read) has not been done.** The P13 static-route delta needs a short review. |
| Publication audit (local, `TOOLVAULT-PUBLICATION-AUDIT.md`, `3a76420c…19f`) | **BLOCKED** (for public push) | Verdict `BLOCKED` for publication until the owner accepts commit-email exposure and the doc set is approved. Verified: 21 of the PR #2 commits carry the owner's personal email; `main` already carries it in 62 commits. | Matters only if the repo is made public. It is private now. Owner decision; history rewrite is not authorized. |

## 3. Local records (owner workstation, MAYA review folder)

| File | SHA-256 | Nature |
| --- | --- | --- |
| P10.2-TOOLVAULT-ARCHITECTURE-v0.1.md | (design) | Architecture decision context |
| P10.4-INDEPENDENT-VERIFICATION-REPORT.md | `807b9796327b0ed77c448a9c0f505fe46a6f33d82b3fc31f6b97cda047b0dd4a` | **Verdict FAIL** at `091c952` (F1, F2) |
| P11.3_OFFLINE_SOURCE_REVIEW.md | `c098042c03f3274d4290be890cfcd2c1420e3b645f9c44721556bc89d28cb64c` | Review package, no verdict |
| P11.3.1_FINAL_DIFF_REVIEW.md | `4bb598caef4031b1d5adf619c1f41e4fa4237124ca4ca67f7471c86577614a94` | Review package, no verdict |
| P11.4-A_FINAL_SOURCE_WINDOWS_PROOF.md | `d0b67e73847398e86f80ff92ee96492acc11245132cef6daa08894ad633e340b` | Review package + Windows proof |
| P11.4-A.1_FINAL_SOURCE_REVIEW.md | `cf0a3c2d41fc30b33cfae1edb78504b9bf5cfafb27e5e1e77796b49d21b7b228` | Review package |
| P11.4-B.1_FINAL_SOURCE_REVIEW.md | `90d8b8bb50b2ec5f9b8d9b1560d11ea657429df36e163e1c1a66e540b2a0d696` | Review package |
| P11.4-B.2_FINAL_SOURCE_REVIEW.md | `e78a85a8dfd0277439424856847989c83c1b04509df7affcca02d77a892f8975` | Review package |
| P11.4-B.3_FINAL_SOURCE_REVIEW.md | `6d432ccaa3bce204b1482416b08d94d15cc583fe9f78db2de9254666e1c9ff60` | Review package, D-matrix |
| TOOLVAULT-P11.4-C.0.1-CONTRACT-FREEZE.md | `4dfb3f8db562012c857d029abfdb8ffb15d7557ae127ac3a21a0b038d7bf5e54` | Contract freeze (unpublished) |
| TOOLVAULT-ARCHITECTURE-STATUS.md | `9729026124084443b11a84324c4598411d9400a7aca3b737a43ebe844bedeb5f` | Status note citing C.1/C.2 "per handoff" |
| TOOLVAULT-PUBLICATION-AUDIT.md | `3a76420cec30bb3d1fa20882cf5bf3f9f77bf12fbcfca917441399e5cc00819f` | Publication verdict BLOCKED (email) |
| TOOLVAULT-COMMIT-MANIFEST.md | `29adc789e0b3891def24767d9e76fa3c972c844df455f9f8c58dad5d624867b7` | 14-commit manifest |
| UI2-B2-SOURCE-MAPPING.md (C1-C2 source handoff) | `d55378745f8e58669998aabcaf961e1fc80db14237be007b35df69143f474646` | Source handoff; zip sources = git blobs |

These files were read in place and are **not** copied into the repo: they are the owner's drafts and some contain full diffs. Friday or the owner decides whether to publish them. Each one is identified by its SHA-256 above.

## 4. Conclusion for the matrix

- **ACCEPT:** none. No backend slice has a recorded independent acceptance verdict.
- **CONDITIONAL:**
  - P10.3: FAIL fixed and re-checked; still needs the CRLF fix and Friday's lifting of HOLD.
  - P11.3: Registry v1.
  - P11.4-A/A.1: walker; live intake blocked.
  - P11.4-B.1: intake.
  - P11.4-B.2/B.3: Generation Store; power loss and cross-account access unproven.
- **UNKNOWN:**
  - P11.1 and the P11.2 decision.
  - **The C.1 and C.2 verdicts.** Their PASS WITH CONDITIONS is cited only secondhand and the conditions are not on record.
- **BLOCKED:** public publication only (email exposure). This does not block a private integration.
- **FAIL:** none open. The single historical FAIL (P10.4 at `091c952`) is resolved in code, re-checked by W1.
