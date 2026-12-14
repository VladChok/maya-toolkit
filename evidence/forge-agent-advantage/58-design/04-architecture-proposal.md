# FORGE · архитектурное предложение

**Рекомендация** — развивать FORGE как способ выполнить и проверить задачу целиком. Первая гипотеза проверяется на одном маршруте: определить нужные объекты, выполнить разрешённую сборку, сверить дельту и восстановиться после потери ответа.

```mermaid
flowchart LR
    A[AI-агент] --> M[Существующий FORGE MCP]
    M --> P[Code Mode plan и details]
    M --> G[Реестр V1 и привязанный грант]
    P --> I[Сводка, findings и ссылки на артефакты]
    G --> N[Очередь Maya и нативный readback]
    G --> T[Узкие адаптеры принятых инструментов]
    N --> Y[Maya cmds и Python API 2.0]
    T --> D[Modeler Lab, Mesh Scout, Practical Harness]
    N --> R[Intent, квитанция, status и recovery]
    D --> I
    R --> I
    V[ToolVault: каталог и provenance] --> T
```

ToolVault передаёт метаданные о проверенной версии. Решение о доступности вызова принадлежит host registry и действующему гранту. CLEAR продолжает владеть Maya UI и хоткеями.

| Область | Опора в текущем коде | Следующее изменение и проверяемый эффект |
| --- | --- | --- |
| Intelligence | `v1/native.py::section`, ScenePlans и `p02/engine.py`. | Собрать компактные отношения transform/shape, instances, references, единицы, материал и роль из рецепта или метаданных. Возвращать происхождение и покрытие. Для одноимённых сущностей показывать path/UUID и instance path; после reopen сопоставлять logical ID + признаки. Проверить S01 по точности объектов, токенам и необходимости уточнений. |
| Vision | Modeler Lab gray/preview и существующие камеры. | Связать уже создаваемые виды с scene revision, ракурсом, видимыми путями, настройками, размером и SHA. Отдавать пиксели только по запросу. Проверить S02 при равном наборе кадров, затем отдельно померить вклад выбора кадров. |
| Actions | `contract.Registry` и `model.preview → apply`, main-thread host, Undo/readback. | Если S03 покажет перегрузку мелкими вызовами, ввести один именованный рецепт размещения допустимых деталей. Preview фиксирует сущности, бюджеты, предусловия и дельту. Apply повторно сверяет ревизию и права. Для нативной атомарной операции один принадлежащий ей Undo-блок. Внешние шаги используют явный протокол адаптера с собственной квитанцией. |
| Tool Registry | Хостовый V1 registry и ToolVault P1.1/P1.4. | Декларация `tool_id, semver, source/manifest digest, input schema, allowed effect, grant, runtime, receipt schema, verifier`. Допуск относится к принятому адаптеру. Смена пакета или trust revision инвалидирует привязку. Начать с read-only импорта отчёта Harness или сравнения Mesh Scout. |
| QA | V1 validate для owned fixture, Practical Harness и специализированные проверки владельцев. | Один агентский формат поверх их результата. Сохранять source, severity, code, object/instance и ограничения. Отличать выполненный запрос от полного покрытия проверки. Исправить #56 в Harness и измерить ложные срабатывания и время до полезного finding в S05. |
| Optimization | Plan/Details, локальные reducers и bounded paging. | Сначала измерить нативные чтения, time-to-first actionable finding, сериализацию и модельные токены. Уменьшать повторные чтения. Кэшировать по scene revision + scope + extractor version с инвалидированием после изменения/отзыва; измерять warm и cold отдельно. |
| Recovery | Intent, durable receipt, status по исходному ID, revoke и host snapshot. | В S08 доказать один dispatch после потери ACK. Для внешнего worker протокол стадий, атомарная публикация или HOLD. После потери полномочий прекращать новые действия и сверять уже существующую квитанцию. |

## Проекция результата для агента

```json
{
  "schema": "forge.agent_result/1-proposal",
  "request_id": "uuid",
  "target": {"scene_id": "...", "revision": "..."},
  "state": "COMPLETED",
  "coverage": {"geometry": "CHECKED", "uv_overlap": "NOT_CHECKED"},
  "findings": [{"source": "practical-harness", "code": "...", "severity": "warning", "object": "..."}],
  "artifacts": [{"kind": "qa_json", "ref": "session-local-id", "sha256": "..."}],
  "verification": {"receipt_ref": "...", "result_revision": "..."}
}
```

Существующие квитанции остаются источником истины. `COMPLETED` относится к исполнению запроса, `coverage` — к полноте проверки. Густые массивы и кадры открываются ограниченными страницами и артефактами. Снимок, визуальный finding и грант на запись имеют отдельные контракты.

## Границы реализации

- Maya остаётся на Python API 2.0/`maya.cmds`, существующий Python-хост держит очередь и гранты. C++ SDK рассматривать при необходимости в нативной команде или точном Undo-контракте.
- Rust только для нового чистого вычислительного компонента после профиля, например diff по большим уже выгруженным массивам. Тест сравнивает p95 всего затронутого пути, включая копирование и сериализацию, и эквивалентность oracle. До этого использовать существующий Python, Maya API и вычислительные библиотеки.
- Save As — отдельная приёмка с грантом, точным новым путём, запретом перезаписи, квитанцией и независимым reopen. Bevel — после подтверждения сценария. Primary Maya Live, Live Write, production и merge остаются HOLD.

[Архитектура FORGE](https://github.com/VladChok/maya-toolkit/blob/c69ec9c6c5ded9e1ae276a5fc9de07b979421f96/docs/architecture/forge/FORGE-ARCHITECTURE.md) · [Нативное V1 apply](https://github.com/VladChok/maya-toolkit/blob/c69ec9c6c5ded9e1ae276a5fc9de07b979421f96/scripts/maya_toolkit/code_mode/v1/native.py) · [Проект Save As и Bevel в R03](https://github.com/VladChok/maya-toolkit/tree/66f3556b953655c512f7eafbb1f60dfa658ffecd/evidence/forge-recovery/58-r03)
