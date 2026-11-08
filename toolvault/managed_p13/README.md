# ToolVault P1.3 — local managed ZIP library

This is a working desktop application, not a browser-upload mock or a Maya installer. It reuses the accepted P1.2 HUD assets/styles without modifying them. The native PySide6 host chooses files and owns library writes; its loopback HTTP server serves only a fixed list of UI assets. HTTP has no write, filesystem-browse or execution API.

## Run

Use ordinary desktop CPython with PySide6, QtWebEngineWidgets and QtWebChannel already installed. Tested on Windows with CPython 3.13.15 / PySide6 6.11.2. Nothing installs these dependencies automatically; do not use Maya/mayapy.

From the repository root, choose an explicit new/empty local directory outside source checkouts, Maya profiles, Maya installations and system folders:

```powershell
python -B -m toolvault.managed_p13.desktop --library-root "$env:LOCALAPPDATA\ToolVaultP13\Library" --initialize
```

For every subsequent launch, omit `--initialize`:

```powershell
python -B -m toolvault.managed_p13.desktop --library-root "$env:LOCALAPPDATA\ToolVaultP13\Library"
```

An optional PowerShell launcher accepts `-LibraryRoot`, `-PythonExe` (the full path to ordinary CPython) and `-Initialize`. No file association, startup hook, Shelf, Maya module, PATH or working-profile change is made. Close the window to stop its static server; the off-the-record browser profile is discarded. The library and settings stay in the selected root. Opening the local URL in a separate browser cannot import or mutate anything: the native channel exists only in the desktop window.

## Working flow

1. **Add ZIP** opens the native file chooser. Preview lists every accepted member, byte size/hash, candidate PY/MEL entrypoints, documentation/license/source text, static dependency hints, suggested category and blocked reasons. Compatibility remains UNKNOWN. Select actual actions explicitly; support modules are not automatically buttons.
2. Confirm **Import managed copy**. The inspected bytes are snapshotted in memory, staged and verified, then an atomic state-file replacement makes the version active. A changed original ZIP cannot substitute new bytes after preview. Original archives are never modified.
3. Search/filter the real library, star favorites, edit title/description/tags/category, add custom categories or change the icon. Native PNG/JPEG selection is bounded, decoded and re-encoded as a managed PNG. Metadata and view/search settings survive reopening and a fresh Python process.
4. **Update ZIP** shows current/candidate hashes and added/removed/changed files before confirmation. Content-addressed revision IDs are actual SHA-256 identities, not invented vendor version numbers. Same content deduplicates; an explicit same-content update can change selected actions. Owner metadata survives updates and rollback.
5. Versions allow rollback. Disable hides an active registration unless Show disabled is selected. Uninstall removes the active registration, retaining immutable history and owner preferences. Re-importing the same retained content restores its stable package identity/preferences. This is logical uninstall, not secure erasure or disk reclamation.

Installed source/docs remain available through the native read-only viewer. Hashes, import confirmation, favorites and enabled state grant **no execution approval**. All packages remain `DENY / NOT_GRANTED`; there is no Run implementation in this application.

## Deliberate intake bounds

- ZIP only for this slice; folder/single-file intake and drag/drop are not implemented.
- 8 MiB source ZIP, 4 MiB per member, 32 MiB expanded total, 256 members, depth 8, ratio 100. Stored/deflated compression only; actual reads are bounded separately from declarations.
- UTF-8 PY/MEL/MD/TXT/JSON, strict PNG and inspect-only `.mod`. Other suffixes, native/plugin binaries, nested archives, encryption, links/reparse/hardlink metadata, unsafe Windows paths, duplicate/case/prefix collisions and unsupported extra fields are rejected. Standard timestamp extras are accepted; the policy intentionally does not claim arbitrary ZIP-format compatibility.
- `.mod` and startup/installer hooks stay HOLD; they cannot be installed by this flow. No hooks, imports, MEL eval, plugins, subprocess installers or network dependencies run during intake. Python static analysis is capped at 128 KiB / 12,000 tokens; larger source is retained for manual review without claiming syntax/dependency validation. Text viewers cap source previews at 128 KiB.
- Archived icons use noninterlaced 8-bit PNG within 2048×2048 / 2 MiB and a restricted chunk set. Native image selection supports bounded PNG/JPEG and strips image metadata. SVG/GIF/animated/paletted archive icons are not supported.

The root marker binds the local path and library identity: moving an initialized library is not a supported migration. OS writer locks prevent concurrent writers. Unexpected or changed managed content fails closed. Interrupted stages and transaction receipts are quarantined inside the owned root, not recursively deleted; verified orphan versions can remain after precommit failure but never become active. A postcommit receipt failure reports a maintenance warning while preserving the committed result. This provides atomic visibility, not a promise of power-loss durability on every filesystem. It is a personal same-account boundary, not a sandbox against another process that can replace trusted directory ancestors.

## Tests and rollback

From the repository root, using the same ordinary Python:

```powershell
python -I -B tools/qa/test_p13_library.py
python -I -B tools/qa/test_p13_independent.py
python -B -m unittest discover -s tests -p test_managed_p13_desktop_icons.py
python -I -B tools/qa/p13_fixtures.py --out ABSOLUTE_NEW_FIXTURE_DIRECTORY
python -I -B tools/qa/p13_desktop_e2e.py --fixtures ABSOLUTE_FIXTURE_DIRECTORY --out ABSOLUTE_QA_OUTPUT_DIRECTORY
```

Fixtures explicitly fail if executed; QA only reads/copies their bytes. The desktop driver scripts native file/confirmation choices but runs real Qt dialogs, WebChannel, filesystem transactions and the rendered HUD. It initializes only a temporary managed root and closes its owned windows/server. Windows headless QA may need the normal interactive user's renderer permissions; software/offscreen settings used by QA do not disable Chromium's sandbox or web security and are not product defaults.

To roll back the application, close it and return to the unchanged P1.2/V1 checkout. To roll back package content, use Versions. This application never installs into Maya, so there is no Maya profile rollback. Remove an isolated test root only after closing its owning process and checking its marker/path; there is no automatic broad cleanup or public installer.

See `docs/ui/p13` for donor attribution, validation and independent review. GT Tools' MIT `validate_declared_sizes` adaptation is attributed in THIRD_PARTY_NOTICES.md. V1 `LocalLibrary` remains the separate future execution gate at commit `3351cfb7abebbfbcc6c212c0b1b471a4bb89afb2`; this slice reuses its explicit-root/bounded-read/source-review contract, not its execution API. PR #26 CI/G4, Maya/PySide-in-Maya integration and production rollout remain separate and NOT_RUN here. Future approval must bind the complete managed package/dependency revision plus the selected action, not only a loose script hash.
