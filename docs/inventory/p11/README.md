# ToolVault P1.1 — read-only full tool inventory

## Installed integrated features

[Clean Groups P04](CATALOG.md#integration_component-14) (`clear.clean_groups`) is built into CLEAR Maya (`CLEAR-P02`). FRIDAY confirmed `PRODUCTION_INSTALLED` and `ACCEPT_WITH_LIMITS` for Maya 2026.3 on Windows. Updates and rollback are managed through CLEAR Maya. [Canonical P04 release](https://github.com/VladChok/clear-maya-ui/releases/tag/clear-clean-groups-p04-7d7865fbe40c) · [maya-toolkit integration record](https://github.com/VladChok/maya-toolkit/blob/main/docs/integrations/clear-clean-groups.md).

Issue [#27](https://github.com/VladChok/maya-toolkit/issues/27). Checked 2026-11-08.
Decision sought: **READ_ONLY_INVENTORY_READY**, not V1 release acceptance.

## Result and counting

The catalog contains **83 logical candidate tool families** and **17 separately listed integration components, configuration/infrastructure records and unresolved groups**. The catalog has 100 records. Version copies, shelves, entrypoint buttons, support modules and plugin binaries are not added as extra tools. Registry-only historical leads are known candidate families, not proof that executable source exists.

| Families | Count |
| --- | ---: |
| OWN — project attribution, rights may remain unresolved | 27 |
| THIRD_PARTY | 27 |
| STOCK / vendor-distributed Maya families | 9 |
| UNKNOWN provenance | 20 |
| Maya-targeted families, including unlocated legacy leads | 68 |
| Cross-DCC user-facing families: Mesh Scout, Maya Asset Library | 2 |
| External utility/reference families | 13 |

These are inventory classifications, not 83 working or approved tools. Current file presence is observed for 49 counted families; 10 have saved installation reports, and installation is unknown for 24. No Maya family is promoted to a complete current install or a loaded state merely because its files exist. The separately excluded Structura Coordinator infrastructure record has static manifest/launcher evidence, not a fresh RUNNING claim.

## Deliverables

- [Full human-readable catalog](CATALOG.md) — every family/component, observed version lane, provenance and source links.
- [Machine candidate catalog](../../../contracts/toolvault-p11/catalog.v1.json), [source ledger](../../../contracts/toolvault-p11/sources.v1.json), [schema](../../../contracts/toolvault-p11/catalog.schema.json).
- [Top 10 first-party Maya-native review candidates](TOP10.md), [machine shortlist](../../../contracts/toolvault-p11/top10.v1.json).
- [Lineage, duplicates, version conflicts and coverage gaps](LINEAGE-AND-GAPS.md).
- [Second-stage integration/reuse map](INTEGRATION-MAP.md).
- [Status/privacy/import policy](SCHEMA-AND-POLICY.md).
- [Static shelf observations](../../../contracts/toolvault-p11/shelf-observations.v1.json): 26 shelves and 60 custom literal bindings, never evaluated.
- Independent review and validation receipts are separate artifacts; no inventory status grants execution permission.

## Evidence scope

426 source records include pinned GitHub code/docs, explicit historical issue testimony and 334 source locators kept private in the owner-only delivery. Read scopes: Maya Toolkit main and named historical/development branches; historical recovery audit/CSV metadata; versioned/shared Maya scripts; named shelves/modules and their payload locations; ordinary plugin file metadata; current Structura permanent registry; explicit existing pilot receipts; FORGE, Mesh Scout, Maya Asset Library, SID, Roblox and LGS source lanes; CLEAR and VI Cursor sources. No broad disk scan, license-credential read, live database open or discovered-code import was performed.

The 138 current PY/MEL files are one input, not the denominator. The inventory also covers 89 stock/plugin metadata files, 26 shelves, historical 163-file archive testimony, newer repository tools, the Structura registry and external pilot records. Of the 138 scripts, 24 are startup/test/package support and four more are unassigned package support; even the remaining 110 action candidates need review and are not counted per file.

## What has worked according to retained evidence

- MAYA-024–028 have scoped repository test/Maya reports; FORGE RC02 has separate integration/package reports. The source snapshot and exact claim scope are retained, rather than awarding every component a package-wide compatibility result.
- Mesh Scout has later source-bound installation/owner reports beyond the initial browser prototype. P04 installation, owner Preview/Inspect, P05 regions, P06 guides and P06C quads are different scopes. The P06C owner PAUSED state remains in force.
- CLEAR P02 has saved 14-unit/24-Maya-GUI reports, with artist/FRIDAY acceptance pending and an unresolved concurrent-session Shelf write observation.
- External FFmpeg/Remotion/HyperFrames/faster-whisper, ManimGX and AnyMove have saved limited proof reports. Their proofs are not Maya integration tests. Sand3D retains failed upstream/export cases and FORGE HOLD; Image Extractor retains its protected-viewer acceptance FAIL.
- P4 loaded Phoenix/V-Ray/mGear claims are historical issue testimony only; the direct runtime receipt was not found. Current Maya was never queried.

All new runtime/test activity is **NOT_RUN** and all ToolVault run approvals remain **NOT_GRANTED / DENY**. The historical reports are read evidence, not re-executed or newly witnessed proof. Existing scope-limited adoptions of external tools are preserved and do not transfer to ToolVault.

## Boundaries

No Maya, mayapy, user tool, plugin loader, executable version command or installer was run. No scripts, shelves, modules, profile, live scene, third-party binaries or source tools were modified/copied into this PR. The unverified Phoenix fix is STAT_ONLY and was not hashed/read/distributed. No new implementation of an existing Maya tool was created.

PR #26 source/CI/G4 and its acceptance are separate. This branch starts at main `ef08c952affb1ed90a236ccdf4fe995775ed54b1` and adds only catalog/docs and a static data validator. Structura is a source registry here; this Maya task was not relabeled or dispatched as Structura, and Coordinator models/verification were not invoked.

Remaining blockers are per-family source/rights/entrypoint/dependency ambiguity, conflicting static version declarations, unobserved current installation completeness and separate runtime/owner approval. FRIDAY reviews classification and prioritization before any promotion.
