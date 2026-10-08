# RECOVERY_C — technical knowledge dossiers

Date: 2026-10-08

## Scope
Search historical available files for original Python sources and knowledge documentation related to:
- MAYA-002 UV Padding Visualizer
- MAYA-003 UV Quick Tools
- MAYA-004 Smart Hard Edge

## Recovered
- `recovery/knowledge/vlad_chok_maya_uv_padding_visualizer_knowledge.json`
- `recovery/knowledge/vlad_chok_maya_uv_quick_tools_knowledge.json`
- `recovery/knowledge/vlad_chok_smart_hard_edge_tool_knowledge.json`

Each recovered file is a pre-existing, previously privacy-cleaned technical dossier. Files were extracted in line-window chunks, checked for valid JSON, and serialized to GitHub with normal indentation. Reconstructed JSON is semantically equivalent as parsed data, not claimed byte-identical.

## Source code status
Targeted historical-file search found these knowledge JSONs but did not locate the corresponding original production `.py` implementations or test scripts. Thus entries retain `LEAD`, `source_recovered: false`, `maya_verified: false`. The presence of technical implementation excerpts or historic reports inside a knowledge dossier is not proof that the original source or test fixtures were recovered.

## Useful preserved details
- UV Quick Tools: Maya 2026.3 / PySide6, thin native command wrappers, separate UI and UVSnapshotProcessor, headless Qt image tests; undocumented commands require live Maya Echo confirmation.
- Smart Hard Edge: API 2.0 and PySide6, topology-aware Smart Loop, separate undoable Hard/Soft commands, refuse ambiguous continuations, non-uniform-transform limitations.
- UV Padding Visualizer: Maya 2026, NumPy + Qt raster processing, diagnostic texture rather than a fragile UV Editor overlay, per-pixel UV-gap and tile-margin diagnostics, historical user feedback distinguished from offline testing.

## Next required artifacts
1. Original `.py` modules for all three tools.
2. Associated tests, README, and known good/rejected release revisions.
3. Hash-checked versions of earlier UV Shell Picker attachments and the two ID Picker variants.
4. Live Maya 2026.3 repeatable verification with clear evidence of tested build and environment.

## Safety
The dossiers were already marked as privacy-scrubbed. Future imports must not reintroduce personal profiles, machine paths, tokens, or sensitive asset details.
