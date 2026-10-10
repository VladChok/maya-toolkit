# CHANGELOG — Maya Architect publish package

## v0.2.3 — 2026-10-10 · Release candidate: non-interactive confirmation (Friday TASK v0.2.3)

### Script `publish-maya-architect.ps1`
- **Confirmation contract:**
  - `-ConfirmPublish PUBLISH` → continue (non-interactive release run).
  - `-ConfirmPublish <anything else>` (incl. empty) → `CANCELLED`, exit **6**, no prompt. (v0.2.2 fell back to `Read-Host`.)
  - no `-ConfirmPublish`, interactive host → `Read-Host`; any answer other than `PUBLISH` (incl. EOF) → exit 6.
  - no `-ConfirmPublish`, host without interactive input (`-NonInteractive`) → exit 6 instead of an unhandled exception (exit 1).
- Only the Read-Host `PSInvalidOperationException` (`…ReadHostCommand`) maps to CANCELLED; every other error still propagates.
- On every cancel path staged files are kept; no commit, no push.
- FIX A (pre-commit integrity) and FIX B (already-published state) unchanged.

### Tests
- Linux: N1 `-NonInteractive` without confirmation, N2 wrong confirmation, N3 interactive host with stdin at EOF, N4 explicit `PUBLISH`; C1 publish from a `core.autocrlf=true` checkout (remote blobs = MANIFEST), C2 package checkout with `core.autocrlf=true`, C3 negative control (forced text conversion breaks the manifest — proves C2 is meaningful).
- Windows PowerShell 5.1 driver: W5a/W5b (both exit 6, staged kept, HEAD/remote unchanged), W9 package bytes = MANIFEST, W10 published blobs = MANIFEST under system `core.autocrlf=true`.

### Documents
- Five profile documents and `MANIFEST.sha256` unchanged.

## v0.2.2 — 2026-10-10 · Targeted fix after Friday review of v0.2.1 (PASS WITH CONDITIONS)

### Script `publish-maya-architect.ps1`
- **FIX A — pre-commit integrity.** New `Verify-StagedIntegrity` runs after staging and again **immediately before commit**: manifest re-check of the package, exactly the 5 authorized staged paths, status only `A ` for those paths, every index blob = package blob (`hash-object --path`), every working-tree file = package bytes. Any mismatch → STOP 2 before commit. Before push, every blob of the new commit tree is also compared to the package. Branch, local HEAD and fresh remote HEAD re-check retained.
- **FIX B — already-published state.** When the remote already holds the exact package and local HEAD = remote, the script now reads `git status --porcelain --untracked-files=all`: clean → `ALREADY PUBLISHED / CLEAN` (exit 0); otherwise → `ALREADY PUBLISHED / LOCAL CHANGES` with the list (exit **7**). Nothing is deleted, reset, stashed or overwritten.
- PowerShell empty-pipeline fix: results of `Get-Lines` are wrapped in `@()` (found by B1: `.Count` on `$null`).

### Package
- **New `.gitattributes` (`* -text`) in the package folder.** Windows PowerShell 5.1 validation showed that a clone with `core.autocrlf=true` rewrites package documents to CRLF; the manifest check stopped correctly (fail-closed). The attribute keeps the bytes exact for any checkout.

### Tests
- `tests/run-tests.sh` is portable: no machine paths; `mktemp` work folder removed on exit; `pwsh` from PATH or `PWSH=`; requirements documented in the header; exit code = number of failures.
- New: A1 staged doc replaced and re-staged during the confirmation pause; A2 working-tree edit; A3 index blob swapped while working tree matches; A4 package edited during the pause; B2 untracked / B3 modified tracked / B4 staged change after publication. All v0.2.1 scenarios retained.
- New `tests/run-ps51-validation.ps1` (ASCII, Windows PowerShell 5.1): Plan, Stage, staged-path/blob check, drafts + backups, cancel, publish to a LOCAL bare remote, both already-published states.
- Evidence: `test-log.txt` (Linux pwsh 7, 24/24), `evidence-ps51-windows.txt` (Windows PS 5.1, 9/9), `evidence-A1-v0.2.1-regression.txt` (old script commits and pushes the tampered document).

### Documents
- The five profile documents and `MANIFEST.sha256` are **unchanged** from v0.2.1 (byte-identical).

## v0.2.1 — 2026-10-10 · Publish hardening (TASK MAYA ARCHITECT PUBLISH HARDENING v0.2.1)

### Script `publish-maya-architect.ps1`
- **Modes:** `Plan` (default, read-only) → `Stage` (copy + `git add`, no commit) → `Publish` (confirmation + commit + push + remote verification). Exit codes: 0 / 2 stop / 3 draft conflict / 4 git failure / 5 remote not confirmed / 6 cancelled.
- **Fix 1 — untracked:** `git status --porcelain=v1 --untracked-files=all`; per-file parsing; only the 5 package paths are allowed as `??` (or `A ` after a previous Stage). Anything else → STOP.
- **Fix 2 — encoding:** script source is ASCII-only. There is no runtime text replacement anymore: `MAYA-ARCHITECT-LAUNCH.md` ships in final form. Files are copied as bytes (`File.Copy`), never re-encoded through `Get-Content`/`Set-Content`.
- **Fix 3 — git output:** git runs through `System.Diagnostics.Process` with separate stdout, stderr and exit code. Only the exit code decides success; stderr is logged under `-Verbose`.
- **Fix 4 — no silent overwrite:** each target is classified `NEW / SAME / DIFFERENT` by SHA-256. `DIFFERENT` → STOP (exit 3) unless `-AllowOverwriteDrafts`; then originals are backed up outside the repo to `backup\<timestamp>\` and the backup hash is verified before replacement. The plan is printed before any change.
- **Fix 5 — content check:** instead of checking a regex replacement, each package file is verified against `MANIFEST.sha256` before anything is touched; then after copy and again in the git index (`hash-object --path` vs `:path`).
- **Fix 7 — re-sync before commit/push:** branch, local HEAD, fresh remote HEAD, staged set and status are rechecked right before commit; the commit is checked to have the baseline as parent and only the 5 paths.
- **Fix 8 — remote verification:** after push, `ls-remote` must return the new commit and the fetched remote tree must contain blobs identical to the package. Otherwise exit 5 "publication NOT confirmed".
- **Re-run safety:** if the remote branch already contains these exact 5 documents and local HEAD equals remote → `ALREADY PUBLISHED`, exit 0, no action.
- No force push, no merge, no reset/stash, no deletion, no global PowerShell settings.

### Documents (fix 6)
- `MAYA-ARCHITECT-LAUNCH.md`: title **v0.1 → v0.2**; the "documents may not be in GitHub yet" paragraph replaced with the final startup rule (check presence and exact ref; report missing files, never restore from memory).
- `MAYA-ARCHITECT.md` (PROFILE): already v0.2 — unchanged.
- `MAYA-ARCHITECT-CURRENT-HANDOFF.md`: header now "profile v0.2 (publish package v0.2.1)"; the obsolete step "apply the four Markdown files to the checkout" and the "Friday source review v0.2" status removed; STOP section rewritten: publication is a separate docs commit after explicit user confirmation, its SHA is taken from `git log`, the next bounded stage is chosen by a separate TASK.
- `MAYA-ARCHITECT-LESSONS.md`, `MAYA-TOOLKIT-PROJECT-CONTEXT.md`: unchanged (CONTEXT title stays v0.1 — not in the scope of this TASK).

### Removed
- The nested `MAYA-ARCHITECT-Friday-v0.2.zip` and the runtime regex patch of LAUNCH: the package now contains plain final files plus a manifest.
