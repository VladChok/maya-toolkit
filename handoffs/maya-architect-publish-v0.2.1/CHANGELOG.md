# CHANGELOG — Maya Architect publish package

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
