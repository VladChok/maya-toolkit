# MAYA TOOLKIT ARCHITECT — CURRENT HANDOFF

**Срез:** 2026-10-10 · профиль v0.2 (пакет публикации v0.2.1). Проверять Git refs заново при каждом возобновлении работы. SHA, указанные ниже, — checkpoint на момент подготовки профиля, не текущее состояние.

## Git и источники

- Репозиторий: `maya-toolkit`; feature branch `codex/p10-3-fixture-readonly-manager`.
- Local HEAD и опубликованный remote feature HEAD на момент проверки: `afba5b6970b6f6f3b365816a8e616b708944159d`; рабочее дерево до этой документации было clean.
- `origin/main`: `ef08c952affb1ed90a236ccdf4fe995775ed54b1`; merge остаётся HOLD.
- Главная карта: [ToolVault architecture overview](../toolvault/ARCHITECTURE-OVERVIEW.md). Она отмечает более ранний code slice `b943c0382755cf9e09505ac773ca9fece1b69e34`, поэтому перед решениями проверять изменения после него.
- Методическая база Structura: remote `main` `806d590a70176a52a4cca0389ea274a1eaf2ee1a`; её текущий handoff не переносился.

## Состояние продукта

- P10 fixture Browser Manager и read-only HTTP API реализованы; fixture остаётся default provider.
- Synthetic typed intake, Registry v1, Generation Store, Registry Catalog Adapter и Registry HTTP integration присутствуют в feature branch. C.1/C.2 имеют source review `PASS WITH CONDITIONS` по переданному handoff; это не независимая финальная acceptance и не доказательство работы с реальной коллекцией.
- Windows handle walker исследован на синтетическом NTFS-дереве. Trusted root-handle bootstrap, атомарность filesystem snapshot, power-loss durability и защита от same-account adversary не доказаны.
- UI2-B.1/Floot — отдельный прототип с pending visual acceptance; UI2-B.2 сверяет точный Registry API; C.3 production Registry UI — HOLD. Их локальные review-артефакты не следует считать частью опубликованной ветки без проверки файлов.
- P8 PR #1 открыт отдельно и не включён в merge `main`.

## Текущий STOP и следующий шаг

Профиль Architect v0.2 (этот файл, `MAYA-ARCHITECT.md`, `MAYA-ARCHITECT-LESSONS.md`, `MAYA-ARCHITECT-LAUNCH.md`, `MAYA-TOOLKIT-PROJECT-CONTEXT.md`) публикуется отдельным docs-коммитом поверх `afba5b6` через `publish-maya-architect.ps1` v0.2.1 и только после явного подтверждения пользователя. Факт публикации и её SHA определять по `git log` ветки, а не по этому файлу. Если документы есть в ветке, профиль считается опубликованным, но не принятым как основание для нового этапа без решения пользователя или Friday.

Действующие ограничения: нет разрешения менять продуктовый код, Registry/HTTP API, запускать Maya, выполнять live intake, импортировать сторонние скрипты, выполнять merge в `main` или force push.

Следующий шаг: отдельным TASK пользователя или Friday определить первый bounded архитектурный этап. Не выводить его автоматически из этого handoff. Кандидаты из [обзора](../toolvault/ARCHITECTURE-OVERVIEW.md) (например, условия C.2 acceptance) — только варианты, не принятое решение.

**Возобновление:** открыть `MAYA-ARCHITECT.md` → выполнить sync → проверить изменившиеся refs → открыть Project Context → выбрать ровно один NEXT/STOP. Исторический HEAD выше — checkpoint, не команда откатить репозиторий.
