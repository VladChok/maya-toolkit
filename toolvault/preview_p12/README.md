# ToolVault P1.2 · local HUD catalog preview

Interactive browser prototype for [issue #29](https://github.com/VladChok/maya-toolkit/issues/29). This folder is standalone: ordinary CPython 3.11+ and a current browser; no npm build, network packages, Maya or plugins.

## Launch on Windows

Open PowerShell in this folder:

```powershell
.\RUN_PREVIEW.ps1
```

The launcher finds an ordinary per-user CPython 3.11–3.13 installation and opens the local URL in your browser. If Python is elsewhere, pass its full executable path with `-Python`. If PowerShell execution policy blocks the launcher, invoke ordinary Python directly without changing execution policy:

```text
python -I -B serve.py --port 0 --open-browser
```

Use the URL printed as `TOOLVAULT_P12_LOCAL_URL`; port 0 chooses an available port. A fixed port can be supplied with `--port 8765`. Opening index.html through file:// is unsupported: the snapshot uses same-origin fetch and SHA-256 validation. Stop the server with Ctrl+C and close its browser tab. The server has no child processes unless you explicitly request the browser; that browser remains user controlled. No installation or profile changes are needed. Rollback is simply stopping the server and removing your downloaded preview folder.

## Use

- Eight category buttons project the source categories into the reference layout. Their counts describe the complete family snapshot, independent of current filters. SCULPT has zero source-backed families; it displays an honest empty state.
- Search names, IDs and dependency metadata. Combine collection, origin and applicability filters. Reset clears filters.
- Stars are session-only favorites, held in memory and cleared on reload. They grant no review or execution permission.
- Choose a card to inspect overview, public source references, historical observations and requirements. Narrow screens switch to the Inspector; Back or Escape returns to the catalog.
- Ctrl+F focuses catalog search. Arrow keys/Home/End move among cards; Enter selects. Tab reaches favorite buttons and controls. Inspector tabs support arrow keys. Reduced-motion preference disables decorative motion.
- Grid and Compact change presentation only. Metadata remains literal DOM text.

## Evidence and limits

The baseline data files come from P1.1 commit `aeac13c46a00188eb645f8f8ae7ff9aba079fc4c` (PR #28): 83 counted families, 16 ancillary records, 418 sources. SHA-256 pins are in model.js. Missing, altered, malformed, private-path-bearing or permission-upgraded data fails closed. The catalog carries release annotations on the existing MAYA-014 (VI ID Painter V1.0) and MAYA-015 (RizomUV Bridge v1.2.0) rows. Clean Groups P04 is listed under Installed evidence and Ancillary records as one integrated feature of CLEAR Maya. The snapshot remains pinned and does not synchronize automatically.

`FILES_PRESENT`, `REPORTED_INSTALLED`, historical PASS claims, current runtime testing and approval are separate facts. Current tests remain `NOT_RUN`, loaded state `NOT_QUERIED`, approval `NOT_GRANTED`, execution `DENY`. Version evidence is source-scoped and does not assert a current installed version. No tool execution, approval, file picker, script upload, source-code execution or Maya connection exists. Private local evidence is represented by opaque IDs; its files and mapping are not shipped.

The illustrations are category symbols, explicitly labeled; they are not tool output. Fonts are system fonts. Assets, CSS, JavaScript and catalog requests stay on the loopback origin; no analytics, storage persistence, CDN, remote fonts or service worker. Public evidence links navigate only after a user click and may open an external site.

## Structure and reuse

`model.js` validates immutable metadata; `app.js` owns literal DOM components and session view state; `tokens.css` and `styles.css` own appearance. `assets/manifest.json` records original generated artwork and hashes. `theme-contract.json` describes semantic tokens, atlas and nine-slice geometry for a future PySide6 renderer; no Qt/Maya implementation is claimed. See `THIRD_PARTY_NOTICES.md` and the donor matrix in docs/ui/p12.

The supplied server binds only 127.0.0.1 and serves a fixed asset allowlist. It rejects mutation requests, arbitrary paths, foreign Host/Origin and directory listings. Do not replace it with an exposed broad repository server. No changes to PR #26 or its runtime gates are part of P1.2.
