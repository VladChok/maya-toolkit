# Maya Toolkit

Private knowledge base and recovery workspace for Autodesk Maya tooling, scripting, Viewport 2.0 and V-Ray workflows.

## Current phase
**RECOVERY_A — source inventory and provenance.** This repository is not yet a collection of verified production tools.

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
- [Recovery plan](docs/recovery/RECOVERY-A.md)
- [Candidate inventory](docs/recovery/INVENTORY.md)
- [Registry](contracts/maya_knowledge_index.json)

This initial catalogue consists of **leads from project conversation context**. No implementation source files have yet been confirmed or imported.
