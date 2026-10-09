# SOURCE_IMPORT_J4 — GN, Rizom and icons provenance / dependencies

Date: 2026-10-09  
Status: **J4 INVENTORY COMPLETE / THIRD-PARTY SOURCE IMPORT ON HOLD**  
Parent: SOURCE_IMPORT_J3 closed; current working branch `recovery/local-intake`.

## Local archive facts

`maya-complete-20261009-163616.zip` contains:
- **GN_ImportExport:** 19 files = 15 Python, 1 MEL, 3 PNG icons.
- **RizomBridge:** 4 files = 3 Python, 1 PNG icon.
- **Top-level icons:** 64 PNG files (`files/icons/`).
- **Total J4 scoped:** 87 files, including **18 Python files; 18/18 Python AST PASS**.
- A local machine-readable manifest `maya-source-J4-inventory.json` records the 87 relative paths, file SHA-256 hashes, sizes, AST results and SPDX license tags.
- 87 is the entire GN + Rizom + top-level icon scope. It is *not* an additional 87 files missing from the 163-file full archive.

## GN Import/Export (MAYA-005)

Directory structure:
```text
GN_ImportExport/
  GN_ImportExport.mel
  GN_icons/ [3 PNG]
  GN_scripts/ GN_Import.py, GN_Export.py, GN_ImportExportCleanup.py, __init__.py
  GN_source/ GN_CheckMeshIntegrity.py, GN_FixMeshIntegrity.py,
             GN_GetSelection.py, GN_Name.py, GN_Print.py, __init__.py
  GN_source/fbx_utils/ data_types.py, get_element.py, parse_fbx.py, __init__.py
  __init__.py
```

- `GN_Import.py` imports `GN_source.fbx_utils.get_element`, which imports `parse_fbx` and `data_types`.
- `data_types.py` and `parse_fbx.py` contain SPDX headers crediting the **assimp team** and **Blender Foundation**, with **GPL-2.0-or-later** license tags.
- `get_element.py` carries a comment referring to Blender's `io_scene_fbx` addon, but has no clear license header in this copy. Treat provenance and GPL compatibility as unresolved; do not separate it from its upstream attribution while adapting.
- Export and cleanup modules use `C:/temp` paths. These are generic defaults, but not a safe/configurable cross-machine cache contract.
- No explicit license grant for the complete GN package was found in the scanned local archive. Therefore **do not commit package source/icons into the private repo merely because the backup exists**.
- Recommended path: obtain author/license information, or implement an independently authored clean-room adapter using the known behavior while retaining only metadata and upstream references for the original.

## Rizom Bridge (MAYA-015)

- `RizomUVBridge.py` has fallback imports for PySide6/shiboken6 and PySide2/shiboken2.
- `scriptlist.py` references **four Lua scripts missing from this ZIP**: `box_algorithm.lua`, `mosaic_algorithm.lua`, `pelt_algorithm.lua`, `sharp_edge_algorithm.lua`.
- `RizomUVBridge.py` reads `lua_scripts/` paths and calls external RizomUV using `subprocess.Popen`; this cannot be certified complete or runnable without the Lua dependencies and installed RizomUV.
- The archived bridge does not contain a readable standalone license or attribution header identifying its author.
- Potential external reference: `https://github.com/adevra/RizomUV-2024-Maya-Bridge` is a *different contemporary implementation*, not proven source lineage for this archived file. Do not conflate them.
- **Status:** local original retained; GitHub import of code and PNG held pending provenance and dependency recovery.

## Icon inventory

- 64 icons in `files/icons/` plus 3 GN and 1 Rizom embedded icon = **68 PNG**.
- `mz_icons/ccButton01.png` through `ccButton45.png` form a 45-icon collection. Treat ownership as unknown pending associated plugin attribution.
- Do not assign licensing by filename alone.
- Existing J3 Modeling Pie UI may need separately created icons or source-specific licensed icons; no silent copying of these archives.

## Boundaries and next tasks

1. Preserve 163-file original ZIP and 87-file hash/provenance inventory locally.
2. Locate GN Import/Export author/release/license, including Blender/Assimp GPL attribution and redistributability.
3. Locate Rizom Bridge upstream or obtain permission and recover four missing Lua scripts.
4. Keep binary icons out of GitHub until their licenses are understood; recreate original icons when needed.
5. In parallel, start **MAYA_SMOKE_K**: staged J2/J3 tools tested in Maya 2026.3 using the branch, without merging to `main`.

**No GN package, Rizom Bridge or original PNG icons have been committed from J4. No Maya runtime test is claimed.**
