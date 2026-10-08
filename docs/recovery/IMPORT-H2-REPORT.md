# IMPORT_H2 — Source Consolidation report

Date: 2026-10-08  
Repository: private Maya Toolkit  
**Verdict: CURATED CONSOLIDATION ACCEPTED / RAW-ARCHIVE INGEST PARTIAL**

## Scope
Two previously supplied archives: `MAYA.zip` (72 ZIP records) and `Maya(1).zip` (6 ZIP records). The 78 records include folders and Windows `desktop.ini` metadata, not 78 useful documents. No archive was committed.

## Duplicate review
| Source dossier from Maya(1).zip | Existing repo dossier | Result | Disposition |
|---|---|---|---|
| UV Quick Tools knowledge | `recovery/knowledge/vlad_chok_maya_uv_quick_tools_knowledge.json` | **MATCHED** after canonical JSON normalization | Reference existing, no duplicate |
| UV Padding Visualizer knowledge | `recovery/knowledge/vlad_chok_maya_uv_padding_visualizer_knowledge.json` | **NOT IDENTICAL** under same normalization | Field-level diff needed; retain both contexts |
| Smart Hard Edge knowledge | `recovery/knowledge/vlad_chok_smart_hard_edge_tool_knowledge.json` | **NOT IDENTICAL** under same normalization | Field-level diff needed; retain both contexts |

Method: parse user-supplied JSON, serialize using 2-space indentation and terminal newline, calculate Git blob SHA-1, compare to repository object SHA. This establishes canonical equality for the first item but not raw byte identity. The two mismatches **are not proof of changed semantics**; they require field-level review.

## Saved into GitHub this stage
1. `docs/recovery/IMPORT-H2-TOOL-CARDS.md`: technical consolidation of 15 L3 tool/research cards, grouped and linked to known MAYA IDs. No original paths or sensitive profiles.
2. `docs/tools/MAYA-022-clipping-checker.md`: Clipping Checker v0.7 architecture, root/scalp exclusion, path-stable results, known limitations and proposed Maya acceptance tests.
3. `contracts/import_h_manifest.json`: duplicate dispositions and derived-document references.
4. `contracts/maya_knowledge_index.json`: 22-candidate index updated with H2 links and evidence caveats.
5. This report.

Previously created `docs/maya-api/viewport_selection_patterns.md` remains the curated method from `maya_tool_dev_knowledge.md`.

## Not imported verbatim
- User-provided original ZIP bytes, raw memory snapshots, historical chat transcripts and filesystem dumps.
- Full L3 source JSON cards (some contain local paths or contextual project references); technical substance consolidated instead.
- `maya_tool_dev_knowledge.md` full-length source, pending a final provenance/privacy review.
- `vlad_chok_maya_clipping_checker_tool_knowledge.json` full original, for the same reason.
- Two nonmatching large dossiers, pending precise field reconciliation.
- Two large `LIBRARY_STANDARD_v1_1.json` editions; these belong to the broader library methodology project rather than this Maya-specific source archive.

## Verification
- Original archived Python tools unchanged: still 9 historical files across four families.
- Maya tool index remains at 22 tool families; H2 adds no unsupported new tool count.
- 0 newly recovered executable scripts.
- 0 live Maya tests in this pass.
- Existing `RECOVERY_F` syntax and normalized text-fidelity evidence remains unchanged.

## Release gate
Before release packaging, recover GN dependencies and targeted local Maya scripts, compare held dossier variants, then perform live Maya 2026.3 smoke tests with logged evidence. The safe summaries are useful as design references but must not be mistaken for tested implementations.

**H2 outcome:** review complete at the inventory/curated-knowledge level; full source consolidation remains partial by design. No old originals overwritten.
