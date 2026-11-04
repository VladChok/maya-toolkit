# Reusable tool lifecycle

P01 extends the existing repository rather than introducing a plugin manager,
installer, transport, or a second registry. Historical recovery records keep
their current meaning; new tools use the same `contracts/maya_knowledge_index.json`.

| Concern | Location |
|---|---|
| Discovery and stable ID | Entry in the existing knowledge index |
| Problem, inputs, limits, Maya invocation, rollback | `docs/tools/MAYA-NNN-*.md` |
| Independently testable implementation | `scripts/maya_toolkit/<tool>/` |
| Host adapter | Lazy-imported `maya.py` inside that package |
| Agent routing and decisions | `skills/<skill-name>/SKILL.md` |
| Automated regressions | `tests/test_<tool>.py` |
| Real host fixture runner | `tests/maya_runtime_smoke.py` for the P01 module |
| Recorded evidence and its scope | `tests/evidence/` plus registry links |

A tool's registry entry links these files and records independent validation
dimensions. A successful unit suite cannot set `maya_runtime` or `visual_qa`.
For agent execution, the catalog links the packaged [operation contracts](../../scripts/maya_toolkit/agent_inspector/tool_registry.json).
The [P01 worker](AGENT-INSPECTOR-P01.md) executes only registered, compiled-in handlers.
Maya standalone evidence is explicitly scoped to its fixtures; it does not
prove GUI operation, a production renderer, all asset formats, or all Maya
versions. `production_ready` stays false until the tool's acceptance criteria
are met and reviewed. Historical recovery summary counters are not rewritten
to count new implementations as recovered historical code.

Prefer immutable snapshots and unassigned output candidates. Separate analysis,
review and explicit publication; diagnostic runs must not emit an apparently
finished asset. Keep rollback concrete: restore the original texture path or
discard a newly created output directory. Do not imply that a transport reply,
file write or generated screenshot verifies the intended host result.

Maya APIs stay on the host main thread. Geometry algorithms consume ordinary
arrays and report DTOs. A future DCC adapter can reuse the core without moving
code into or modifying `dcc-control-layer` during this task. Asset Library can
consume the JSON reports later; no service/registry dependency is added now.
