# Maya ToolVault P9 — Internal Donor Inventory

Status: PARTIAL / READ-ONLY SOURCE HARVEST / P8 LOCAL EVIDENCE NOT AVAILABLE
Date: 2026-10-09
No DCC execution, no installations, no rollback, no source imports.
All links pin commits. FOUND means source exists; IMPLEMENTED means code is present; TESTED requires test evidence; PROVEN requires relevant runtime evidence.

## Primary Maya donors
1. [maya-toolkit collector](https://github.com/VladChok/maya-toolkit/blob/be58e1a7011865c00724a5bab3d1b8288b275058/tools/recovery/collect_maya_sources.ps1): **FOUND + IMPLEMENTED / NOT PROVEN for P9**. Recursive scan of configured Maya scripts/modules/shelves/icons, SHA256 via Get-FileHash, path/name/symlink/size checks, CSV, staged ZIP. PowerShell 5.1, Windows. Default scan roots are NOT the authorized P9 local source; do not execute as-is. No P8 transaction semantics.
2. [Maya knowledge index](https://github.com/VladChok/maya-toolkit/blob/be58e1a7011865c00724a5bab3d1b8288b275058/contracts/maya_knowledge_index.json): **FOUND / documentary**. Existing candidate registry, source/recovery/audit states. REUSE metadata model, not an installer.
3. [Recovery inventory](https://github.com/VladChok/maya-toolkit/blob/be58e1a7011865c00724a5bab3d1b8288b275058/docs/recovery/INVENTORY.md): **FOUND**. 22 historical candidate families at its checkpoint; not current P8 installed-state proof.
4. [Recovery I complete](https://github.com/VladChok/maya-toolkit/blob/be58e1a7011865c00724a5bab3d1b8288b275058/docs/recovery/SOURCE-RECOVERY-I-COMPLETE.md): **FOUND / historical TESTED report only**. Reports 163/163 SHA matches and Python syntax 50 PASS/4 FAIL. No live Maya execution in that audit; original local archive not independently inspected.
5. [Recovery intake branch](https://github.com/VladChok/maya-toolkit/tree/b700e4c924b797dd38ff80d7840ab63d90d2184e): checked; no P8-named installer/journal/runtime proof artifacts identified.

## Supporting donors
6. [knowledge_app atomic storage](https://github.com/VladChok/knowledge_app/blob/86c1717f61584e1d845bfd0d78ff50996fec7997/knowledge_app/storage/atomic.py): atomic_write_text, write_model, read_model; **FOUND + IMPLEMENTED**, REUSE/ADAPT for metadata only; not multi-file rollback.
7. [knowledge_app workspace](https://github.com/VladChok/knowledge_app/blob/86c1717f61584e1d845bfd0d78ff50996fec7997/knowledge_app/storage/workspace.py): file_sha256, Workspace.add_source/check_source; **FOUND + IMPLEMENTED**, ADAPT for source integrity.
8. [knowledge_app search](https://github.com/VladChok/knowledge_app/blob/86c1717f61584e1d845bfd0d78ff50996fec7997/knowledge_app/context/search.py): SQLite FTS5 SearchIndex; **FOUND + IMPLEMENTED**, ADAPT for catalog text, not AST.
9. [md_converter hashing](https://github.com/VladChok/md_converter/blob/ccc96f63da32ed1de152aaa4df29c810ab0eb184/knowledge_core/hashing.py): raw-byte SHA256 vs normalized-text identity; **FOUND + IMPLEMENTED**, DIRECT contract/ADAPT code.
10. [poisk-dvizhok evidence](https://github.com/VladChok/poisk-dvizhok/blob/31448c9c82b6c2a96dcfed160488148f63da3dea/tools/research-map.mjs): validateMap, validateEvidence, canonical, writeAtomic; **FOUND + IMPLEMENTED**, REFERENCE/ADAPT evidence model.
11. [Graph_UI display tree](https://github.com/VladChok/Graph_UI/blob/23bb4ba2b5ec069713f40da2de6d20fa4af34b3e/lib/display-tree.mjs): displayIndex, applyOperation, inverseOperation; **FOUND + IMPLEMENTED**, ADAPT browser catalog projection; not filesystem scan.
12. [Structura](https://github.com/VladChok/structura/tree/d3d17cf38f7cdb0fa25e0d4d23ab6118ff79ab78/handoffs): handoff/review conventions; **FOUND**, REFERENCE.

## P8 file-by-file discovery status
Inventory/mapping: **MISSING as P8 artifact in checked GitHub branches**; historical inventory present.
Syntax audit: **MISSING as P8 artifact**; historical recovery_f_audit.json and Recovery I report present.
Staging/dry-run: **MISSING**.
Sandbox/fault tests: **MISSING**.
P8.9 transactional installer: **MISSING**.
P8.10–P8.11 validation: **MISSING**.
P8.12–P8.20 Maya runtime checks: **MISSING**.
P8 journals and reports: **MISSING**.
These are repository-discovery statuses, NOT proof that local files do not exist.

## Compatibility and license
Collector: Windows PowerShell, no Maya runtime execution. Python donors: Python 3 but Maya 2026.3/PySide6 compatibility NOT PROVEN. Browser donors: Node/JS, not Maya.
Internal code rights and transitive dependencies NOT AUDITED. Purchased tool code is NOT cleared for redistribution. Do not publish absolute local paths, logs or private scripts.

## Source limitation
Authorized local Maya source collection was not accessible through this GitHub-only sweep. No neighboring local directories were accessed. P8 ACCEPTED and named installed tools are **USER-REPORTED HISTORICAL PROOF**, not independently reverified in this pass.
