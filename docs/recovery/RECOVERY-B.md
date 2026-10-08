# RECOVERY_B — source recovery checkpoint (2026-10-08)

## Imported into GitHub
| Candidate | Recovery path | Evidence level |
|---|---|---|
| MAYA-001 UV Shell Picker | `recovery/originals/uv_shell_picker_v27_lines_truth_no_pulse.py` | SOURCE_RECOVERED |
| MAYA-014 ID Map Picker (merged) | `recovery/originals/id_map_picker_with_uv_shell_picker.py` | SOURCE_RECOVERED |

Historical attachments were obtained through available project file search and extracted as *text*, reassembled by source line ranges, then written to GitHub. **Exact byte-for-byte identity has not been demonstrated**; preserve the source attachments and compare hashes before claiming lossless migration. Do not modify either recovered copy. No live Maya test was performed.

## Strong leads for the next recovery pass
- UV Shell Picker v19 `uv_shell_picker_v19_overlay_fill.py`, v21 `uv_shell_picker_v21_stable_overlay.py`, v23 `uv_shell_picker_v23_good_lines.py`, v26 rejected pulse, v27 lines truth.
- `id_map_picker_with_uv_shell_picker_padding.py` — padding/export variant.
- `uv_quick_tools.py` — UV command/UI implementation, PySide6 Maya 2026.3 references.
- Smart Hard Edge — fragment ordering, classification, topology-aware selection and mock tests; historical 25 scenarios / 61 checks mentioned, proofs not imported.
- UV Padding Visualizer — UV QA measured in final output pixels, target 512x512, no repacking.
- Viewport Gradient Preview — VALUE/grayscale + ID mask + 3–4 gradient colors for Maya viewport only.
- Strip detector / Long Shell Checker — additional discovery leads beyond initial index; needs inventory entry upon file recovery.

## Source behavior clues (not independently reproduced)
- UV Shell Picker: legacy `maya.OpenMaya.MGlobal.selectFromScreen`, yellow outline curves for viewport feedback.
- ID Picker: color set `id_by_vlad_chok`, nine B1–R3 palette slots and face-based ID assignment.

## Verification still needed
1. Compare historical attachment SHA-256 with reconstructed GitHub files.
2. Test AST/compile checks of recovered code (does not replace a Maya runtime test).
3. In Maya, validate picker selection, undo/redo, viewport outline cleanup, stable ID assignment and export.
4. Locate omitted versions, offline test sources and Maya environment logs.
5. Keep `SOURCE_RECOVERED` distinct from `IMPLEMENTED` and `VERIFIED`.

## Boundary
No rewriting, modernization or refactor in this stage. No claims about production readiness.

## Additional source-text recoveries (same checkpoint)

| Historical attachment | Recovered GitHub path |
|---|---|
| UV Shell Picker v19 | `recovery/originals/uv_shell_picker_v19_overlay_fill.py` |
| UV Shell Picker v21 | `recovery/originals/uv_shell_picker_v21_stable_overlay.py` |
| UV Shell Picker v23 | `recovery/originals/uv_shell_picker_v23_good_lines.py` |
| ID Map Picker + padding | `recovery/originals/id_map_picker_with_uv_shell_picker_padding.py` |

**Total: six extracted source-text files** (four picker revisions and two integrated ID Picker variants). This is a version archive, not six independent production-ready tools. The recovered copies were assembled from line-window extracts; verify against raw attachment SHA-256 before treating the archive as byte-identical. v26 remains a historical lead, not recovered.
