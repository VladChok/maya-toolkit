# Maya Toolkit — current recovery inventory

**Checkpoint:** RECOVERY_G (2026-10-08)

The authoritative machine-readable catalogue is [maya_knowledge_index.json](../../contracts/maya_knowledge_index.json). This document is the human-oriented overview; the original A–F checkpoint documents remain intact.

## Inventory overview
- **15** candidate tool families
- **4** with historical Python source recovered (9 source variants)
- **3** with technical JSON dossiers but no executable source
- **8** with other leads or workflow notes
- **0** newly verified via live Maya runtime in this recovery program

| ID | Tool | Evidence | Current classification |
|---|---|---|---|
| MAYA-001 | UV Shell Picker | v19/v21/v23/v27 Python | SOURCE_RECOVERED |
| MAYA-002 | UV Padding Visualizer | knowledge JSON | LEAD + KNOWLEDGE |
| MAYA-003 | UV Quick Tools | knowledge JSON | LEAD + KNOWLEDGE |
| MAYA-004 | Smart Hard Edge | knowledge JSON | LEAD + KNOWLEDGE |
| MAYA-005 | GN Import/Export | GN Import original and clean Python variants, exporter/dependencies missing | SOURCE_RECOVERED + BLOCKED |
| MAYA-006 | Viewport Gradient Preview | filename lead | LEAD |
| MAYA-007 | V-Ray HDRI Tools | documented historical workflow | LEAD + WORKFLOW NOTE |
| MAYA-008 | Maya AI Bridge | past discussion only | LEAD |
| MAYA-009 | Modeling Pie Menu | custom shelf filename lead | LEAD |
| MAYA-010 | Project Checklist | Python source | SOURCE_RECOVERED |
| MAYA-011 | Substance Shader Generator | historic design | LEAD; review cross-DCC scope |
| MAYA-012 | V-Ray Hair Cards | historical design | LEAD |
| MAYA-013 | Maya Configuration | settings/history | LEAD |
| MAYA-014 | ID Map Picker + UV Shell Picker | two Python variants | SOURCE_RECOVERED |
| MAYA-015 | RizomUV Bridge | filename lead | LEAD |

**Distinction:** SOURCE_RECOVERED ≠ AST_PASS ≠ MAYA_VERIFIED ≠ production-ready.

## Next
- [Final audit](RECOVERY-G.md)
- [Additional MD intake protocol](IMPORT-H.md)
- [Static audit](../../contracts/recovery_f_audit.json)

No production scripts were promoted. Keep all archived originals intact.
