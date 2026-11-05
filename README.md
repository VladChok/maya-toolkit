# Maya Toolkit

Private knowledge base and recovery workspace for Autodesk Maya tooling, scripting, Viewport 2.0 and V-Ray workflows.

## Current phase
Historical recovery catalog plus **Mirror Texture Transfer, UV Conflict Inspector
and the Agent Inspector P01 (draft)**.
P01 has independent geometry tests and scoped Maya standalone evidence; it is
**not production ready**. Historical recovery records retain their own statuses.

## Implemented tools

- [MAYA-028 · Visual Inspector](docs/tools/MAYA-028-visual-inspector.md)
  captures six diagnostic views and a UV layout and matches visual hypotheses
  against technical evidence from the same imported asset.

- [MAYA-027 · General Repair Planner](docs/tools/MAYA-027-general-repair-planner.md)
  selects registered static mesh repairs from fresh findings, verifies a reopened
  scene copy, and reports the texture impact of local UV proposals.

- [MAYA-026 · Agent Inspector](docs/tools/MAYA-026-agent-inspector.md)
  runs model inspection, contract-based planning, copy-only actions and postchecks
  in a disposable Maya process. See the [agent architecture](docs/architecture/AGENT-INSPECTOR-P01.md).

- [MAYA-025 · UV Conflict Inspector](docs/tools/MAYA-025-uv-conflict-inspector.md)
  measures shared texels, bilinear sampling and protected writes. The Squid
  fixture includes a separate-copy repair and four reviewed Maya VP2 views.

- [MAYA-024 — Mirror Texture Transfer](docs/tools/MAYA-024-mirror-texture-transfer.md):
  geometry-based BaseColor transfer, different UV layouts, immutable snapshots,
  conservative diagnostics, preview and explicit publication to a new file.
- [Tool lifecycle](docs/architecture/TOOL-LIFECYCLE.md) and
  [P01 design/source audit](docs/architecture/MIRROR-TEXTURE-TRANSFER-P01.md).
- [Codex skill](skills/maya-mirror-texture-transfer/SKILL.md) and
  [validation record](tests/evidence/mirror_texture_transfer_p01.md).

Put `scripts/` on `PYTHONPATH` (Maya: on `sys.path`) or install this package.
Core requires Python 3.10+ and NumPy; PNG I/O/review needs Pillow.
Run `python -m unittest discover -s tests -p "test_*.py" -v` from repository root.
See the tool card for Maya launch and disposable standalone runtime checks.

## Structure
- `docs/architecture/` — technical designs and decisions
- `docs/recovery/` — discovery, inventories and source provenance
- `scripts/` — recovered and separately reviewed Maya Python/MEL implementations
- `experiments/` — prototypes and unverified ideas
- `research/` — technical research and reference notes
- `tests/` — verification procedures and Maya test fixtures
- `contracts/` — machine-readable registries and status schemas

## Rules
1. Never fabricate source code, tests, commits, version numbers, or chat references.
2. Preserve any discovered original code before rewriting or refactoring it.
3. Keep **evidence of existence**, **source recovered**, and **tested in Maya** as separate claims.
4. Do not label an implementation VERIFIED unless there is recorded Maya execution evidence.
5. Document Maya/Python version, platform, dependencies and V-Ray version when known; otherwise use `unknown`.
6. Review secrets, machine paths, account information and personal data before importing old logs or scripts.
7. Import only work relevant to Maya; coordinate reusable cross-DCC code with the separate dcc-control-layer project.

## Entry points
- [FORGE read-only inspection for LGS, SID and Sunshine 23](docs/architecture/forge/PROJECT_INSPECTION_P07.md)
- [FORGE internal RC01 – isolated Maya setup and commands](docs/architecture/forge/RC01_INSTALL.md)
- [Mesh Scout receipt to Maya Inspector (isolated P01 pilot)](docs/architecture/SHARED-ASSET-P01.md)
- [Verified static PBR package from Mesh Scout, QA setup and replay](docs/architecture/unified-p05/P06_HANDOFF.md)
- [Recovery plan](docs/recovery/RECOVERY-A.md)
- [Candidate inventory](docs/recovery/INVENTORY.md)
- [Registry](contracts/maya_knowledge_index.json)

The original recovery catalogue consists of historical leads and recovered source
with separate evidence states. New implementations are registered alongside it;
their tests do not promote unrelated recovered tools to VERIFIED.
