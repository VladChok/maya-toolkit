# Lineage, duplicates and unresolved facts

## Proven distinctions

- Historical main contains **23** MAYA-001–023 records although its recovery summary says **22**. All 28 MAYA IDs are covered here; MAYA-013 is configuration and excluded from the unique-tool count.
- UV Shell Picker retains v19/v21/v23/v27 source variants. A higher filename version is not a compatibility or quality decision. ID Map Picker base/padding, GN original/clean and Checklist variants retain exact source identity.
- Nine canonical Git/recovery copies differ in raw bytes and match after documented CRLF/text normalization. This is text-equivalence evidence, not byte-identical or runtime equivalence.
- 29 currently matched ordinary files have exact SHA matches in the complete historical CSV. The 163-file archive verification and 50 AST PASS/4 FAIL are retained historical audit testimony; this inventory did not import/extract the archive or rerun its tools.
- Four current byte-identical copy groups exist: **three non-empty file-copy groups and one empty package-init/support group**. Empty files are not duplicate tools. These relationships overlap other copy/lineage evidence and are not added to a tool total. No copy was deleted.
- Third-party **IDTools 2.0.1 (Ihor Dmytrenko, GPL metadata)** is distinct from the first-party **MAYA-014 ID Map Picker**. Similar names do not merge the families.
- Three local hard-edge candidates are only possibly related to MAYA-004. They stay in a non-counted UNKNOWN candidate group; ownership/same-family lineage is not proved.
- Mesh Scout is one counted parent family with five separately evidenced components. FORGE is a non-counted integration pipeline around the independently identified MAYA tools. SID/Roblox/LGS adapters are non-counted components, not newly copied implementations.

Machine relationships: [duplicates](../../../contracts/toolvault-p11/duplicates.v1.json) and each catalog record's `related_entries`. Known source variants are retained; no universal canonical-winner or auto-delete policy is introduced.

## Versions that must not be flattened

| Family | Actual evidence | Interpretation |
| --- | --- | --- |
| PlugIt | Product/static title 3.2; UI header 3.0.2 | Conflicting declarations, not proof of an upgrade/downgrade. |
| mGear | Script version 5.1.0, module 5.0, separately versioned 2026 solver binaries | Product, module and solver versions are different scopes. P4 solver 2.2.0 / weight driver 3.6.3 remain old testimony. |
| V-Ray | Module token 0.9; historical P4 product V-Ray 7 | Module token is not product version. Current loaded/product build unknown. |
| Phoenix | Module 5.24 versus historical P4 loaded 5.25.00 | Time/version conflict unresolved. Unverified fix binary is metadata-only, not a usable update. |
| GN Import/Export | Historical GN_Import.py has SyntaxError; current package source parses | Old-file defect is not a current-package runtime verdict. Dependencies, entrypoint and rights still unresolved. |
| Maya Asset Library | UI lane, EXP03/reference lanes, latest selected controls 52f956ae… | Public control activation is offline-only; native remains NO-GO. Selected offline PASS does not erase preserved legacy FAIL. |
| Mesh Scout | Current inspected tree 5116dad5… and distinct P04/P05/P06/P06C receipts | Prior installed host does not prove current owner Inspect or all later native features; PAUSED retained. |
| Sand3D | Audited 1.6.2 and later observed 1.6.3 source | 1.6.3 was not tested; 1.6.2 has failed export/upstream cases and integration HOLD. |
| VI Cursor | Local older P05 delivery; current inspected P06 source 9e1eca3c… | Source advance does not mean owner-host installation/update; limited guest evidence does not close all native/visual acceptance. |

“Latest” here means the selected observed source lane or current static declaration. No vendor upgrade query or executable --version was run, and branches are not forced into a false total order.

## Current static issues and evidence gaps

Four current Python parse failures were observed: colorizer, Match01 and ml_utilities contain legacy Python-2 print syntax; contextConnector Qt source has an indentation defect. AST parsing used ordinary CPython and is neither Maya runtime nor complete Python-version compatibility evidence. Import names can include both PySide2 and PySide6 fallback paths; a name alone does not prove incompatibility or installed dependencies.

animBot 2.9.3, MGTools Pro 3.9 and HardMesh 2.37 remain historical claims: current installs were not established in the surveyed roots. HardMesh's old Maya-2026 binary gap remains a historical blocker, not a new live compatibility result. The direct P4 runtime receipt was not found; Phoenix/V-Ray/mGear loaded facts are cited to issue #27 testimony, with date/scope preserved.

Some old Maya tools remain registry/knowledge leads only, with no executable source located. Author and license are unknown for 20 counted families; OWN is a source/project attribution, not license clearance. Dynamic Shelf/hotkey dispatch is unresolved; 60 literal custom bindings are metadata observations, not 60 new tools or reviewed actions. Packaged entrypoints and dependency closure need separate review.

No claim is made that the entire computer, all historical chats or every unavailable repository was exhaustively searched. Broad disk scans, protected/denied paths, live SQLite, license credentials and runtime state were outside scope. Exact surveyed roots and receipts are in the owner's separate private metadata.
