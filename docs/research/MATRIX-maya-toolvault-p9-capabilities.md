# Maya ToolVault P9 — Capability / Donor Matrix

Status: PARTIAL; no new implementation.
| Capability | Source | Status | Reuse | Gap |
|---|---|---|---|---|
| Recursive inventory | maya-toolkit tools/recovery/collect_maya_sources.ps1 @ be58e1a7011865c00724a5bab3d1b8288b275058 | IMPLEMENTED | ADAPT | Different default root; P9 safety proof missing |
| SHA256 | collector + md_converter/hashing.py @ ccc96f63da32ed1de152aaa4df29c810ab0eb184 | IMPLEMENTED | DIRECT contract | Transactional validation not proven |
| Existing catalog | maya-toolkit contracts/maya_knowledge_index.json @ be58e1a7011865c00724a5bab3d1b8288b275058 | FOUND | DIRECT data | Installed-state P8 entries absent |
| Static syntax | recovery_f_audit.json + Recovery I report @ be58e1a7011865c00724a5bab3d1b8288b275058 | TESTED historically | REFERENCE | P8 audit executable not found |
| MEL analysis | no reusable parser verified | NOT PROVEN | UNKNOWN | syntax/dependencies |
| Binary plugin analysis | no safe parser verified | NOT PROVEN | UNKNOWN | version/ABI inspection |
| Dependencies | collector file extension/path screening | PARTIAL | ADAPT | import graph/module resolution |
| Conflict detection | SHA256 and source check | PARTIAL | ADAPT | install-target collisions |
| Installation plan | P8 artifacts not located | MISSING | UNKNOWN | plan contract |
| Dry run | P8 artifacts not located | MISSING | UNKNOWN | side-effect proof |
| Transactional installer | P8.9 not located | MISSING | UNKNOWN | atomic multi-file commit |
| Rollback/journal | P8 journal not located | MISSING | UNKNOWN | ownership-aware rollback |
| Maya runtime smoke | P8.12–P8.20 not located | MISSING | UNKNOWN | reproducible Maya proof |
| PySide2→PySide6 | user-reported P8 success | NOT PROVEN in checked repo | REFERENCE | patch + tests |
| Atomic metadata | knowledge_app/storage/atomic.py @ 86c1717f61584e1d845bfd0d78ff50996fec7997 | IMPLEMENTED | ADAPT | not installer transaction |
| Catalog search | knowledge_app/context/search.py @ 86c1717f61584e1d845bfd0d78ff50996fec7997 | IMPLEMENTED | ADAPT | FTS5, not code symbols |
| Provenance | md_converter + poisk-dvizhok @ ccc96f63da32ed1de152aaa4df29c810ab0eb184, 31448c9c82b6c2a96dcfed160488148f63da3dea | IMPLEMENTED | ADAPT | exact evidence bridge |
| Browser tree | Graph_UI/lib/display-tree.mjs @ 23bb4ba2b5ec069713f40da2de6d20fa4af34b3e | IMPLEMENTED | ADAPT | UI projection only |

## Collision and dependency map
- SHA256: use one canonical raw-byte digest semantics; collector, knowledge_app and md_converter overlap.
- Registry: maya-toolkit index is historical candidate inventory; proposed P9 registry is **donor capability metadata**, not replacement for installed-state SoT.
- Atomic write vs transaction: knowledge_app atomic replacement is not rollback-safe multi-file installation.
- Evidence vs provenance: poisk-dvizhok evidence pointers and md_converter source identity are complementary.
- Graph_UI view state must not mutate installation state.
- Windows PowerShell, Python 3/Maya API, PySide6 and Node are separate runtime boundaries.
- LICENSE/redistribution: NOT PROVEN for local purchased Maya assets and transitive donors.

## Grades
A: existing hash, source inventory metadata, atomic storage.
B: FTS5, Graph_UI, evidence pattern.
BLOCKED: unlocated P8 installer/dry-run/rollback code and unreviewed third-party tool source.
No component promoted to P9 runtime PROVEN in this sweep.
