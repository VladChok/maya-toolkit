# REPORT — MAYA ARCHITECT PUBLISH v0.2.2

**Status:** READY FOR FRIDAY REVIEW · **Class:** D · **Publish: HOLD** (the script was never run in `Publish` mode against GitHub).
**Input:** Friday source review of v0.2.1 at `640a9e7` — PASS WITH CONDITIONS (FIX A, FIX B).
**Branch:** `review/maya-architect-publish-v0.2.1` (folder name kept for a clean diff; contents are v0.2.2).
**Untouched:** `codex/p10-3-fixture-readonly-manager` = `afba5b6`, `main` = `ef08c95`; no files in `docs/` were added or changed.

## Commits on the review branch after 640a9e7

| Commit | Content |
| --- | --- |
| `16330d6` | FIX A, FIX B, portable harness, PS 5.1 driver |
| `7b765e6` | `.gitattributes` `* -text` (Windows autocrlf finding) |
| `f53339e` | PS 5.1 driver: child stderr not terminating |
| this commit | evidence, CHANGELOG, this report |

## FIX A — evidence

| Test | Result |
| --- | --- |
| A1 staged doc replaced **and re-staged** while the script waits at the confirmation prompt | v0.2.2: STOP 2 `[pre-commit] index blob … differs from package`, HEAD = base, remote = base (`test-log.txt`). Same scenario on the **old v0.2.1** script: tampered file **committed and pushed**, noticed only after push (exit 5) — `evidence-A1-v0.2.1-regression.txt`. |
| A2 working-tree edit only | STOP 2 `[pre-commit] unexpected repository change` |
| A3 index blob swapped, working tree still equal to package | STOP 2 `[pre-commit]` |
| A4 package file edited during the pause | STOP 2 `[pre-commit] package file hash mismatch` |

## FIX B — evidence

| Test | Result |
| --- | --- |
| B1 rerun, clean | `ALREADY PUBLISHED / CLEAN`, exit 0 (Linux S8/B1, Windows W7) |
| B2 untracked file | `ALREADY PUBLISHED / LOCAL CHANGES`, exit 7, file kept, no "CLEAN" text (Linux B2, Windows W8) |
| B3 modified tracked doc | exit 7, edit kept, nothing pushed |
| B4 staged change | exit 7, index kept |

## Regression

- **Linux, PowerShell 7.4.6, git 2.43 (`SYNTHETIC_TESTED`): 24/24 PASS** — all 17 v0.2.1 scenarios + A1–A4 + B2–B4 (`tests/test-log.txt`). Found and fixed during the run: `$null.Count` in the already-published branch.
- **Windows PowerShell 5.1.19041.4957, git 2.55.0.windows.4, system `core.autocrlf=true` (`WINDOWS_TESTED`, synthetic repo + local bare remote): 9/9 PASS** — Plan; Stage; staged paths = 5 and index blobs = package; differing draft STOP untouched; explicit overwrite with verified backup; no commit/push after Plan/Stage/cancel; publish to the local bare remote with push stderr handled; ALREADY PUBLISHED / CLEAN and / LOCAL CHANGES (`tests/evidence-ps51-windows.txt`).
- Windows finding fixed in this round: autocrlf checkout changed package bytes → `.gitattributes` `* -text`. Before the fix the script stopped correctly (fail-closed), it did not stage anything.

## NOT PROVEN

1. Real push to GitHub (credentials, branch protection) — by instruction not run.
2. FIX A tampering scenarios (A1–A4) and B3/B4 on Windows — run on Linux pwsh 7 only. Windows covered W1–W8.
3. Publication into the **real** Windows checkout of `maya-toolkit` (its own git config, hooks, antivirus/file locks).
4. `-NonInteractive` without `-ConfirmPublish PUBLISH`: Read-Host throws and the script ends with exit 1 (fail-closed, nothing committed — W5), not with the documented exit 6.

## Remaining risks

- A failed push leaves the local docs commit in place by design; re-run then stops (HEAD ≠ baseline). Recovery is a manual decision.
- `-ExpectedBase` is fixed to `afba5b6`; any new commit on the feature branch blocks publication until reviewed.
- The package folder name still says v0.2.1; rename only if Friday wants it (pure move, no content change).

## Recommended final run (after separate authorization)

From a copy of this folder outside the repository, in Windows PowerShell 5.1:
`powershell -ExecutionPolicy Bypass -File publish-maya-architect.ps1 -RepoPath <repo>` → `-Mode Stage` → `git diff --cached` → `-Mode Publish`, type `PUBLISH`.
