# Maya ToolVault P9 — Gaps / Proof Gates

Status: RESEARCH ONLY.

1. **P8 provenance critical:** P8.9 transactional installer, dry-run, sandbox/fault tests, P8.10–P8.20 validation, install journals and SHA staging artifacts not located in maya-toolkit main or recovery/local-intake. Request exact P8 source manifest + evidence pointers; do not recreate them from conversation claims.
2. **Local source access:** the permitted Maya collection is not accessible through the current GitHub connection. No filesystem sweep was performed. All other directories excluded.
3. **Collector scope:** existing collect_maya_sources.ps1 defaults to Maya user folders and stages/copies files. It must NOT be run in this research-only pass. It is not a safe P9 read-only scanner without review.
4. **Compatibility:** Python 3, Maya 2026.3 and PySide6 claims for P8 tools are user-reported; corresponding reproducible files/logs not present in inspected GitHub.
5. **Installation ownership:** install target mapping, collision ownership, stale journal detection, file provenance, rollback restrictions and recovery after crash need P8 source audit.
6. **Static intelligence:** reusable Python/MEL import graph, binary plugin metadata reader and archive safety not independently verified.
7. **Security:** path traversal, symlink/reparse handling, archive bombs, sensitive path scrubbing, rights review and third-party license gates.
8. **UI:** Graph_UI is a presentation donor, not a ready-made Maya package manager.
9. **Tests:** no tests executed in this pass; historical recovery reports are not P9 tests.
10. **Registry:** no automatic promotion FOUND→TESTED→PROVEN; evidence reference required for each transition.

## Architect STOP conditions
- No P9 implementation until P8 evidence location and permitted source handling are resolved.
- No auto-install, rollback, script execution or plugin load in research phase.
- No copy of purchased scripts or raw sensitive logs to GitHub.
- Keep documentation registry distinct from installed-tool state.
