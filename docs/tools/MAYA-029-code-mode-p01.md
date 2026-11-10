# MAYA-029 · FORGE Code Mode P01

EXPERIMENTAL / PRODUCTION HOLD. Ограниченный read-only dataflow executor над существующим Bridge callable contract; production registry/transport не изменён.

Документация: [ADR](../architecture/forge/code-mode-p01/ADR-001.md), [кандидаты](../architecture/forge/code-mode-p01/CANDIDATES.md), [Codex/QA запуск](../architecture/forge/code-mode-p01/CONNECT-CODEX.md), [benchmark](../architecture/forge/code-mode-p01/BENCHMARK.md), [rollback/limits](../architecture/forge/code-mode-p01/ROLLBACK-LIMITS.md).

Implementation: `scripts/maya_toolkit/code_mode/`. Offline tests: `tests/test_code_mode.py`, `tests/test_code_mode_containment.py`. Maya fixture oracle: `code_mode/fixture_qa.py`. Trusted launcher: `tools/code_mode_qa.py`. Existing `asset_paths.local_file_path` и P04 `process_tree.Tree` переиспользованы.

Scene Inspector объединяет paths/types и polygon counts. UV Inspector объединяет sets и shell/error metrics. Material Inspector объединяет per-face assignments и bounded texture status. В одном program допускаются все группы. Arbitrary Maya Python, filesystem paths и ToolVault execution запрещены формой программы.

Maya адаптер вызывается только в основном потоке. CLI QA создаёт собственный mayapy и файловую копию; нельзя запускать fixture runner в рабочей Maya. Mock/recorded stdio не являются live Maya. `complete=true` относится к P01 контракту, а не полной технической или художественной приёмке.

Codex guidance: существующий `skills/maya-agent-inspector/SKILL.md` направляет к этому card; отдельный installer/skill runtime не добавлен. Независимая приёмка FRIDAY остаётся обязательной.

## P02 experimental continuation

P01 получил FRIDAY ACCEPT_WITH_LIMITS. Для bounded reducers/dependencies, compact summaries, session-bound selective details и нового benchmark см. [P02 architecture](../architecture/forge/code-mode-p02/ARCHITECTURE.md), [запуск/rollback](../architecture/forge/code-mode-p02/CONNECT-ROLLBACK.md) и [измерения](../architecture/forge/code-mode-p02/BENCHMARK.md). Implementation: `code_mode/p02`; tests: `tests/test_code_mode_p02.py`. P02 остаётся PRODUCTION HOLD и не активирует installed Bridge.
