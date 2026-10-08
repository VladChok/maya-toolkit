# Maya Toolkit — recovery + intake inventory

**Checkpoints:** RECOVERY_G (2026-10-08) and IMPORT_H initial intake (2026-10-08)

Authoritative machine-readable index: [maya_knowledge_index.json](../../contracts/maya_knowledge_index.json).

## Current state
- **22** candidate Maya tool families
- **4** tool families with nine recovered historical Python variants (no new source in IMPORT_H)
- **3** large technical knowledge JSON dossiers already recovered before IMPORT_H
- **7** new tool leads added from supplied archives
- **0** newly executed live Maya verification tests during these stages

## Families and evidence

| ID | Tool | Evidence | Status |
|---|---|---|---|
| MAYA-001 | UV Shell Picker | Four Python variants | SOURCE_RECOVERED |
| MAYA-002 | UV Padding Visualizer | Knowledge dossier + interop note | LEAD |
| MAYA-003 | UV Quick Tools | Knowledge dossier + L3 card | LEAD |
| MAYA-004 | Smart Hard Edge | Knowledge dossier + L3 card | LEAD |
| MAYA-005 | GN Import/Export | Two importer Python variants; package incomplete | SOURCE_RECOVERED + BLOCKED |
| MAYA-006 | Viewport Gradient Preview | Filename lead | LEAD |
| MAYA-007 | V-Ray HDRI Tools | Historical workflow | LEAD |
| MAYA-008 | Maya AI Bridge | Discussion only | LEAD |
| MAYA-009 | Modeling Pie Menu | Filename lead + L3 card | LEAD |
| MAYA-010 | Project Checklist | Python source | SOURCE_RECOVERED |
| MAYA-011 | Substance Shader Generator | History only; cross-DCC scope | LEAD |
| MAYA-012 | V-Ray Hair Cards | History only | LEAD |
| MAYA-013 | Maya Configuration | Historical UI/hotkeys/viewport L3 cards | LEAD |
| MAYA-014 | ID Map Picker / UV Shell Picker | Two Python variants | SOURCE_RECOVERED |
| MAYA-015 | RizomUV Bridge | Filename lead | LEAD |
| MAYA-016 | Custom UV Snapshot | L3 knowledge card | LEAD |
| MAYA-017 | One-click Maya Screenshots | L3 knowledge card | LEAD |
| MAYA-018 | Rig Ref Loader | L3 knowledge card | LEAD |
| MAYA-019 | Center Pivot | L3 knowledge card | LEAD |
| MAYA-020 | Final Uber Shader Tool | L3 card + material conventions | LEAD |
| MAYA-021 | Live Thickness | L3 knowledge card | LEAD |
| MAYA-022 | Clipping Checker | Knowledge JSON in uploaded ZIP | LEAD |

Status of newly added records is **LEAD**, regardless of source's own earlier claims of an active implementation. Neither source recovery nor runtime verification may be inferred from a summary.

## References
- [Final initial-archive audit](RECOVERY-G.md)
- [IMPORT_H intake report](IMPORT-H-REPORT.md)
- [Curated import manifest](../../contracts/import_h_manifest.json)
- [Maya viewport/selection methodology](../maya-api/viewport_selection_patterns.md)
- [Prior static audit](../../contracts/recovery_f_audit.json)

Keep source archives separate from reviewed production code and maintain provenance.
