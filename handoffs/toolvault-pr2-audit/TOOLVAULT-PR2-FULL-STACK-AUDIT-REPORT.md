# TOOLVAULT — PR #2 Full-Stack Merge Scope Audit Report

**FROM:** Maya Architect  
**TO:** Friday  
**TYPE:** Repository integration audit / REVIEW ONLY / TAKE=0  
**TASK:** `handoffs/TOOLVAULT-PR2-FULL-STACK-AUDIT.md` @ `de82259`  
**VERDICT:** **ROUTE C — keep PR #2 DRAFT / DO NOT MERGE.** There is no P0. There are three P1 blockers. The route out is a narrower, evidence-free integration branch; see §6.

**Unchanged by this audit:** product code, tests, earlier evidence, branch history, PR #2 state and `main`. This report and its inventory are on a separate branch, `review/toolvault-pr2-full-stack-audit`.

## 1. Verified refs (2026-10-11)

| Item | Value | Source |
| --- | --- | --- |
| Base `main` | `ef08c952affb1ed90a236ccdf4fe995775ed54b1` | `git rev-parse origin/main`; PR API `base.sha` |
| PR head | `2d12d361726f7fb79c6255a7372b59eff2c59f01` (`codex/toolvault-v1-i1-2-inspector`) | PR API `head.sha` |
| Product commit | `ba09c7262227e3edc922094c78adb87579da3fe3` | `ba09c72..2d12d36` adds one handoff file only |
| Ahead / behind | 30 / 0; merge-base = base, so a fast-forward is possible | `git rev-list --count`, `git merge-base` |
| PR metadata | open, draft, 30 commits, 564 files, +42,975 / −0 | `GET /pulls/2` |
| Mergeability | `mergeable: true`, `mergeable_state: clean`, rebaseable (this refreshes the earlier `false` snapshot) | `GET /pulls/2` |
| File list completeness | Paginated PR API (6 pages: 100×5 + 64) = **564**, identical to `git diff --name-only base...head` | Byte-identical sorted lists |
| Reviews on PR | 0 | `GET /pulls/2/reviews` |

## 2. Inventory

The full per-path list is in [`pr2-paths.csv`](pr2-paths.csv) (path, class, bytes, introducing commit, slice). Per-commit data is in [`pr2-inventory.json`](pr2-inventory.json).

| Class | Paths | Size |
| --- | --- | --- |
| Product (`toolvault/`) | 23 | 0.33 MB |
| Tests (`tests/`) | 19 | 0.35 MB |
| Docs (`docs/`) | 18 | 0.15 MB |
| Evidence text (`handoffs/`: README, capture scripts, matrices, reports) | 17 | 1.05 MB |
| **Evidence binary (PNG 424, WebM 63)** | **487** | **97.05 MB** |
| **Total** | **564** | **98.9 MB** |

Code, tests and docs are 60 paths and about 0.8 MB. The other 504 paths (about 98 MB) are review evidence.

| # | Commits | Slice | Paths (size) |
| --- | --- | --- | --- |
| 1–4 | `091c952` `4e3b7be` `85fd528` `d63f12c` | P10.3 fixture read-only slice (fixture API + P10 UI) | 12 (0.12 MB) |
| 5 | `b98cacd` | P11.1 metadata-only inventory adapter prototype | 2 |
| 6 | `847c2d9` | P11.2 registry decision (doc) | 1 |
| 7–8 | `cde277a` `21f803a` | P11 SQLite Registry v1 foundation | 3 |
| 9–10 | `c78514e` `6b19b4a` | P11 Windows handle walker proof | 2 |
| 11–12 | `4af4e74` `169fc9d` | P11 typed synthetic intake | 2 |
| 13–16 | `14fbb37` `a86020f` `ff6ed7b` `878f00a` | P11 Generation Store | 3 |
| 17 | `33dc080` | C.1 Registry Catalog Adapter | 2 |
| 18 | `b943c03` | C.2 HTTP Registry integration | 2 |
| 19–21 | `afba5b6` `fe71082` `70cc285` | Docs: architecture/gates, Maya Architect profile v0.2, UI2-B contract/library specs | 9 |
| 22 | `6e78c57` | P12 Registry UI adapter | 8 |
| 23–24 | `d349088` `d647a5b` | P13 Registry browser | 6 |
| 25 | `b6487a1` | P13 M1 fix pass (UI2-B) | 145 (39.4 MB evidence) |
| 26 | `dc68319` | V1-I1.1 Graphite Library | 99 (14.1 MB) |
| 27 | `7b5d94d` | V1-I1.3 independent scroll | 81 (12.8 MB) |
| 28 | `d6ed192` | V1-I1.3.1 resize/keyboard hardening | 67 (11.6 MB) |
| 29 | `ba09c72` | V1-I1.2 Graphite Inspector | 121 (20.4 MB) |
| 30 | `2d12d36` | Handoff: I1.2 UI Architect request | 1 |

## 3. Gate matrix: lineage and acceptance per slice

Statuses:

- **ACCEPTED** — an independent acceptance record exists for this slice.
- **CONDITIONAL** — accepted with open conditions or a scoped verdict.
- **BLOCKED** — the independent verdict is FAIL or BLOCKED.
- **UNKNOWN** — no acceptance record is reachable on GitHub.

"Superseded" means a later slice in this PR replaced the failing behaviour, and that later slice was reviewed in its own right.

| Slice | Status | Record (where) | Note |
| --- | --- | --- | --- |
| P10.3 fixture slice | **UNKNOWN** | Own report `docs/toolvault/P10.3-slice-verification.md` says `IMPLEMENTED / TESTED / REVIEW PENDING`, `Merge: HOLD` | No acceptance record found |
| P11.1 adapter prototype | **UNKNOWN** | none | Prototype; tests only |
| P11.2 decision | doc / **UNKNOWN** approval | `docs/toolvault/DECISION-P11.2-…` | Self-described design proposal |
| P11 Registry v1 · intake · Generation Store | **UNKNOWN** | Tests only; commit messages have no bodies | 15 NTFS process proofs never ran in this audit |
| P11 Windows handle walker | **UNKNOWN** | Tests only | 17 Windows tests (ABI parser + real NTFS) never ran in this audit. Live intake blocked by design. |
| C.1 Catalog Adapter | **CONDITIONAL** | `ARCHITECTURE-OVERVIEW.md` cites a source review "PASS WITH CONDITIONS" from a handoff | That review is not in the repo; conditions open |
| C.2 HTTP integration | **CONDITIONAL** | Same; 9/9 HTTP + 158/158 suite at `b943c03` (author-reported) | Same |
| P12 UI adapter | **CONDITIONAL** | Own doc: `SOURCE REVIEWED / UNIT TESTED / … PRODUCT UI INTEGRATION HOLD` | No independent acceptance record; 46/46 JS reproduced in this audit |
| P13 browser | **BLOCKED → superseded** | `P13-UI-VISUAL-VERDICT` FAIL, `P13-UI-VISUAL-ACCEPTANCE` BLOCKED, UI2-A interaction FAIL (review branches) | Remediated by M1 |
| P13 M1 | **CONDITIONAL** | `P13-UI-M1-INDEPENDENT-VISUAL-ACCEPTANCE-REPORT.md` @ `review/p13-ui-m1-independent-acceptance` | PASS WITH CONDITIONS, M1 scope |
| V1-I1.1 | **BLOCKED → superseded** | `V1-I1-1-A1-VISUAL-ACCEPTANCE-REPORT.md` @ `37b3e75` | FAIL on D1H; fixed in I1.3 |
| V1-I1.3 | **BLOCKED → corrected** | `V1-I1.3-A1-INDEPENDENT-VISUAL-ACCEPTANCE.md` @ `47bf36a` | BLOCKED for complete acceptance; A1.3-02 fixed in I1.3.1 |
| V1-I1.3.1 | **UNKNOWN (indirect)** | No dedicated independent record | Covered only indirectly: its regression scenarios ran in the I1.2 packs and in Friday's I1.2 recovery/scroll QA |
| V1-I1.2 | **ACCEPTED (scoped)** | `review/toolvault-v1-i1-2-friday-gate`: UI Architect CONDITIONAL ACCEPT; Friday DYNAMIC ACCEPT (synthetic Registry, Chromium) | P2-01/P2-02 deferred |
| Docs: architecture, profile v0.2, UI specs | n/a (records) | — | Several are stale for `main` (P2-1) |

**Lineage.** The UI files are cumulative. The product state at `ba09c72` is what I1.2's dynamic acceptance exercised, and that run included the I1.3.1 regression scenarios. So the **UI end state** has scoped acceptance. The UI runs on the C.2 Registry API, the P12 adapter and the P11 Registry and Generation Store. Those layers are CONDITIONAL or UNKNOWN. The UI acceptance does not extend down to them, which matches Friday's note that "the full stack does not inherit".

Every acceptance record sits on review branches (`review/*`). None of them are inside PR #2, so merging the PR would not carry the evidence of its own acceptance into `main`.

## 4. Repository gates

| Gate | Finding |
| --- | --- |
| Branch protection / rulesets | Endpoints return **HTTP 403 "Upgrade to GitHub Pro or make this repository public"** (private repo). No protection is enforced: anyone with write access can push or merge to `main`. |
| CI / check suites | No `.github/` in head or base. Check-runs `total_count = 0`; combined status `pending`, 0 statuses. **No CI exists**; "clean" means "no conflicts", not "tests passed". |
| Conflicts / drift | None. Base unchanged since PR creation; fast-forward possible. |
| Audit re-run (fresh clone, detached `2d12d36`, Linux, Chromium 141) | Python **248 run: 216 PASS / 0 FAIL / 32 SKIP**. P12 JS **46/46**. The 32 skips are all Windows-only: 17 handle-walker (including the ABI buffer parser) and 15 Generation Store NTFS process proofs. These were **NOT RUN** here, and no Windows run is recorded in the repo. |
| `git diff --check` | Only markdown hard-break trailing spaces in `UI-LIBRARY-FOUNDATION-v0.1.md`. Intentional; not a defect. |

## 5. Binaries, growth and leakage

**Growth.**

- The `main` tree is **0.75 MB** (44 files). PR #2 adds **98.9 MB**, of which 97 MB is 487 PNG/WebM files: about **130×** growth.
- There is no Git LFS and no `.gitattributes`.
- Once merged, the binaries live in `main` history permanently; removing them would need a history rewrite.

**Duplicates.** 51 groups of byte-identical evidence blobs: regression frames repeated across the I1.3, I1.3.1 and I1.2 packs, plus identical Enter/Space D2 frames in I1.1. Git stores each blob once, so this is path clutter, not extra storage.

**Largest files.** Four M1 full-page PNGs of 2.3–2.6 MB each, and one 1.2 MB WebM.

**Do the binaries belong in a merge?** No.

- They are review evidence for slices that have their own review branches, with hashes recorded in each pack's matrix/README.
- Product runtime and tests do not depend on them.
- Coupling to note: `capture_v1_i1_2.py` imports the I1.3.1 capture script, and the capture scripts import from `tests/`. Evidence packs are therefore not standalone if pruned piecemeal.

**Leak scan of the cumulative diff.**

| Check | Result |
| --- | --- |
| Local paths in text files | None outside negative tests that assert rejection (`C:\Users\private.txt`, `/tmp/private`, `C:\local`). |
| Credentials | No token, key, password or private-key patterns. |
| Emails | None (the only `@` hits are `@unittest` decorators). |
| Personally identifying material | `VladChok` appears only as the repo owner in GitHub URLs. `Asia/Krasnoyarsk` appears in 3 doc date lines (a low-sensitivity location hint). |
| PNG metadata | All 424 PNGs contain only IHDR/IDAT/IEND chunks. 3 byte-pattern hits were inside compressed IDAT data (false positives). |
| WebM metadata | Only the `Lavf/Lavc` encoder tag and duration. |
| Screenshot content | Synthetic Registry data only, by construction. |
| Proprietary or archived code | None added. Product and test code use only the stdlib (plus Playwright for tests). There are no Maya imports. The fixture is synthetic text and is never executed. The `recovery/originals/*.py` archive is already in `main` and is not part of this diff. |
| Licensing | No third-party code is vendored; `package.json` is `{"type":"module"}`. The repo has no LICENSE file (it is private); this is a pre-existing state, not introduced by the PR. |

## 6. Blockers and recommendation

### P0

None. There are no leaks, conflicts or failing tests.

### P1

1. **Backend acceptance gap.**
   - P10.3 is "REVIEW PENDING / Merge HOLD".
   - P11 Registry, intake, Generation Store and the Windows walker have no acceptance record.
   - C.1 and C.2 are "PASS WITH CONDITIONS" per a handoff that is not in the repo, and their conditions are open.
   - The accepted UI depends on all of these layers.
2. **No enforced gates.** There is no branch protection (plan limitation), no CI, and 32 Windows-only proofs (walker ABI parser, NTFS crash recovery) have not run here and are not recorded in the repo.
3. **Irreversible repository growth.** Merging carries 97 MB of review binaries (130× the current `main`) into permanent history. This is a one-way decision that needs explicit owner approval, or the evidence should be kept out of `main`.

### P2

1. **Stale status docs would land in `main` as current.**
   - `ARCHITECTURE-OVERVIEW.md`: "C.3 production Registry UI HOLD", code slice `b943c03`.
   - P12/P13 docs: HOLD / not proven.
   - `MAYA-ARCHITECT-CURRENT-HANDOFF.md`.
   - Architect profile v0.2, while v0.2.1–v0.2.3 exist on `review/maya-architect-publish-v0.2.1`.
2. **Acceptance records are scattered.** They sit on more than 12 review branches, none in the PR. V1-I1.3.1 has no dedicated independent record.
3. **Evidence capture scripts depend on each other** across packs and on `tests/`.
4. **Location hint:** "Asia/Krasnoyarsk" in 3 doc date lines (optional to strip).

### Route

**C now:** PR #2 stays draft and is not merged. Do **not** use route A, because there is no per-slice acceptance evidence for the backend slices.

**Path to B** (Friday decides each step):

1. **Close P1-1.** Publish the C.1/C.2 source-review conditions and their closure into the repo. Run and record the 32 Windows proofs on Windows at a pinned commit. Give P10.3 and P11 an explicit Friday gate: ACCEPT, or ACCEPT as "synthetic-only / live intake blocked".
2. **Build a new integration branch from `main`.** It carries code, tests and docs only: 60 paths, about 0.8 MB, in the original commit order or squashed per slice. Its tree must equal `2d12d36` minus `handoffs/` evidence.
   - Add one refreshed status doc: a gate matrix with links to the review branches at their SHAs.
   - Replace the stale status lines.
   - Keep evidence packs on their review branches; optionally tag them or attach them as release assets.
3. **Add a minimal CI workflow** (Linux Python + Node), or record a manual pinned test run as the gate. Protection cannot be enforced on this plan.
4. Friday then approves that branch on the per-slice matrix (route A applied to the reduced stack). PR #2 is closed as superseded.

If the owner explicitly wants evidence in `main`, the alternative is Git LFS for `*.png`/`*.webm`, decided **before** the first merge.

## 7. Method

`git` at the full refs above (unshallowed fetch), PR REST API with explicit pagination, `ls-tree -l` sizes, blob-hash duplicate detection, PNG chunk parsing, text greps over the cumulative `base...head` diff, and a fresh-clone test run. The product was not changed. The I1.2 Inspector UI was not re-tested beyond the existing suites; no full-stack regression pointed to a defect.
