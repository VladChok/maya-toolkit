# REPORT — MAYA ARCHITECT PUBLISH v0.2.3 · RELEASE CANDIDATE

**Status:** READY FOR FRIDAY RELEASE REVIEW · **Class:** D · **Publish: HOLD** — the script was never run in `Publish` mode against GitHub.
**Input:** Friday verdict on v0.2.2 (`3cd6295`): source review, FIX A, FIX B accepted; one remaining defect — non-interactive confirmation exited 1 instead of 6.
**Branch:** `review/maya-architect-publish-v0.2.1` (folder name kept; contents are v0.2.3).
**Untouched:** `codex/p10-3-fixture-readonly-manager` = `afba5b6`, `main` = `ef08c95`; nothing added to `docs/`; five profile documents and `MANIFEST.sha256` byte-identical since `640a9e7`.

## Commits after 3cd6295

| Commit | Content |
| --- | --- |
| `7e9aa71` | Confirmation fix in the script; tests N1–N4, C1–C3 (Linux) and W5a/W5b, W9/W10 (Windows driver) |
| this commit | Evidence, CHANGELOG, this report |

## Non-interactive confirmation — fix

| Situation | v0.2.2 | v0.2.3 |
| --- | --- | --- |
| `-ConfirmPublish PUBLISH` | publish | publish (N4, W6) |
| `-ConfirmPublish nope` | fell back to `Read-Host` | CANCELLED exit 6, no prompt (N2, W5a) |
| no parameter, `-NonInteractive` host | unhandled Read-Host exception, exit 1 | CANCELLED exit 6 (N1, W5b) |
| no parameter, interactive host, stdin EOF / other answer | exit 6 | exit 6 (N3, X3) |

Only the Read-Host `PSInvalidOperationException` (`InvalidOperation,…ReadHostCommand`) is mapped to CANCELLED; all other errors propagate (requirement 7). On every cancel path: 5 files stay staged, local HEAD = baseline, remote HEAD = baseline (asserted in N1–N3, W5a, W5b).

## Test results

- **Linux, PowerShell 7.4.6, git 2.43 (`SYNTHETIC_TESTED`): 31/31 PASS** (`tests/test-log.txt`) = v0.2.1 set (17) + FIX A A1–A4 + FIX B B2–B4 + N1–N4 + C1–C3.
- **Windows PowerShell 5.1.19041.4957, git 2.55.0.windows.4, system `core.autocrlf=true` (`WINDOWS_TESTED`, synthetic repo + local bare remote): 12/12 PASS** (`tests/evidence-ps51-windows.txt`): Plan, Stage, staged paths/blobs, drafts + backup, both cancel paths = 6, publish to local bare remote, ALREADY PUBLISHED / CLEAN and / LOCAL CHANGES, package and published bytes = MANIFEST.

## core.autocrlf byte integrity

- C1 (Linux) / W10 (Windows): documents published from a `core.autocrlf=true` checkout — each remote blob's SHA-256 equals MANIFEST.
- C2 (Linux) / W9 (Windows): the package itself, cloned with `core.autocrlf=true`, matches MANIFEST (protected by `.gitattributes` `* -text`).
- C3 negative control: forcing text conversion on the same checkout makes the manifest check fail — the guard is real, not vacuous.

## FIX A / FIX B preserved

No code change in `Verify-StagedIntegrity`, the commit-tree check, or the already-published branch; A1–A4 and B1–B4 pass on Linux, W7/W8 on Windows.

## GitHub diff vs 3cd6295

`git diff --stat 3cd6295..HEAD` — only files inside `handoffs/maya-architect-publish-v0.2.1/`: `publish-maya-architect.ps1`, `tests/run-tests.sh`, `tests/run-ps51-validation.ps1`, `tests/test-log.txt`, `tests/evidence-ps51-windows.txt`, `CHANGELOG.md`, `REPORT-publish-v0.2.3.md`.

## NOT PROVEN

1. Real push to GitHub (credentials, Git Credential Manager prompt, branch protection) — by instruction not run.
2. FIX A tampering scenarios (A1–A4) and B3/B4 on Windows — Linux only.
3. Publication into the real Windows checkout of `maya-toolkit` (its own config, hooks, antivirus/file locks).
4. Interactive console prompt on Windows typed by a person (only redirected / non-interactive paths were automated).

## Remaining risks

- After a failed push the local docs commit stays by design; a re-run stops (HEAD ≠ baseline) and recovery is manual.
- `-ExpectedBase` = `afba5b6`; any new commit on the feature branch blocks publication until reviewed.

## Release run (only after separate authorization)

From a copy of this folder outside the repository, Windows PowerShell 5.1:
1. `powershell -ExecutionPolicy Bypass -File publish-maya-architect.ps1 -RepoPath <repo>` (Plan)
2. `… -Mode Stage`, then `git diff --cached`
3. `… -Mode Publish` and type `PUBLISH` (or `-ConfirmPublish PUBLISH` for a scripted run)
