# Maya Toolkit

Private knowledge base and recovery workspace for Autodesk Maya tooling, scripting, Viewport 2.0 and V-Ray workflows.

## Current phase
**ToolVault V1 review candidate plus recovered-source inventory.** This repository is not yet a collection of verified production tools. The trusted-local Python/MEL panel is implemented and offline-tested; actual Maya acceptance remains technically blocked.

## ToolVault V1 candidate

- [Current status, exact tested SHA and remaining runtime gate](docs/toolvault/V1-CURRENT-STATUS.md)
- [Isolated setup, metadata/bindings contract and rollback](docs/toolvault/V1-INSTALL-ROLLBACK.md)
- [Baseline source pins and G4 constraints](docs/toolvault/V1-BASELINE-AND-GATES.md)
- [Offline QA and limitations](docs/toolvault/V1-INDEPENDENT-QA.md)

The Graphite Registry remains read-only. The local Maya panel separates discovery, manual source review and digest-bound execution permission; it adds no HTTP execution route. Do not install it in a working profile or run the historical G4 runner without satisfying the documented runtime prerequisites.

## Structure
- `docs/architecture/` — technical designs and decisions
- `docs/recovery/` — discovery, inventories and source provenance
- `scripts/` — recovered and separately reviewed Maya Python/MEL implementations
- `experiments/` — prototypes and unverified ideas
- `research/` — technical research and reference notes
- `tests/` — verification procedures and Maya test fixtures
- `contracts/` — machine-readable registries and status schemas
- `toolvault/` — Registry/core, Graphite UI, trusted-local policy and Maya adapters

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

The historical recovery catalogue and recovered originals retain their provenance. Source existence, offline checks, user execution permission and observed Maya verification are separate claims.
