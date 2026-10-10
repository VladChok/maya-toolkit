# REPORT — MAYA ARCHITECT PUBLISH v0.2.1

**Status:** READY FOR FRIDAY REVIEW · **Class:** D (publication) · **Nothing was published.**

**Baseline:** `VladChok/maya-toolkit`, branch `codex/p10-3-fixture-readonly-manager`, remote HEAD `afba5b6970b6f6f3b365816a8e616b708944159d` (checked via `ls-remote` on 2026-10-10 ~18:50 +07). `main` was not touched.

## Test environment

PowerShell **7.4.6 on Linux**, git with a local bare repository as `origin` (`tests/run-tests.sh`). Every scenario starts from a fresh origin and clone. This is `SYNTHETIC_TESTED`; it is **not** `WINDOWS_TESTED` and **not** a run against GitHub.

Additionally: `-Mode Plan` against a sandbox clone of the real repository (GitHub remote, read-only + fetch) → exit 0, local = remote = `afba5b6`, 5 × NEW (`tests/evidence-real-repo-plan.txt`).

## Scenarios (TASK list + extras) — 17/17 PASS

| # | Scenario | Expected | Observed evidence |
| --- | --- | --- | --- |
| S1 | Clean checkout | Plan 0 with no changes; Stage 0 with 5 files staged; Publish 0, remote = local HEAD, parent = baseline | PASS ×3 (`tests/test-log.txt`) |
| S2 | Existing untracked Markdown (identical, in entirely new folders) | `SAME`, staged correctly, no false STOP | PASS |
| S3 | Differing local drafts | Plan 3; Stage 3 and file untouched; with `-AllowOverwriteDrafts` the original is in `backup\`, file = package | PASS ×3 |
| S4 | Expected content missing (package edited, LAUNCH back to v0.1) | STOP 2 "hash mismatch", repo untouched | PASS |
| S5 | Remote HEAD changed (a) before start, (b) between Stage and Publish | STOP 2; nothing committed | PASS ×2 |
| S6 | Git stderr on a successful operation | Exit 0; push stderr is logged, not treated as an error | PASS; `tests/evidence-S6-publish-verbose.txt`: `git push … -> exit 0`, stderr `To …  8b13175..a58c500` |
| S7 | Push failure (pre-receive hook rejects) | Exit 4; local commit kept; remote = baseline | PASS |
| S8 | Re-run after a successful publication | `ALREADY PUBLISHED`, exit 0, no action | PASS |
| X1 | Foreign untracked file | STOP 2, nothing created | PASS |
| X2 | Wrong branch | STOP 2 | PASS |
| X3 | Confirmation other than `PUBLISH` | Exit 6; files staged only; no commit | PASS |
| X4 | Package file edited after Stage | STOP 2 before commit | PASS |

During testing S1c/S8 initially failed: a Publish run after a Stage run treated already-staged files as foreign. Fixed (`??` or `A ` allowed only for the 5 package paths); X4 was added so that modified staged files are still stopped.

## NOT PROVEN

1. **Windows PowerShell 5.1** — not run. Compatibility is by design (ASCII source, .NET Framework APIs `ProcessStartInfo`, `ReadToEndAsync`, `Get-FileHash`, no `ArgumentList`), not by test.
2. **Windows/NTFS** behaviour: case-insensitive path comparison, `\` separators, `core.autocrlf=true` (the check uses `hash-object --path`, so line-ending filters should apply equally — not verified).
3. **Real push to GitHub**: credentials/Git Credential Manager prompt while stdout/stderr are redirected; network errors; branch protection. Only a local bare remote was tested.
4. **Execution policy:** an unsigned downloaded script may be blocked. Process-scoped bypass (`powershell -ExecutionPolicy Bypass -File …`) does not change global settings; not tested.
5. Concurrent change of the remote **between push and verification** — not simulated (would end with exit 5, as written in code).

## Remaining risks and conditions

- `PackageDir` and `BackupRoot` must be outside the repository (enforced, STOP 2).
- After a failed push the local commit stays (by design: nothing is deleted). A re-run will then STOP 2 (HEAD ≠ baseline); recovery is a manual decision.
- The baseline SHA is fixed in the script (`-ExpectedBase`). Any new commit on the branch → STOP until review.

## Recommended run order (for the user, after Friday review)

1. `powershell -ExecutionPolicy Bypass -File <package>\publish-maya-architect.ps1 -RepoPath <repo>` — Plan.
2. Same with `-Mode Stage`, then `git diff --cached`.
3. Same with `-Mode Publish` and typing `PUBLISH`.
