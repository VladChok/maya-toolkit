# MAYA TOOLKIT — PROJECT CONTEXT v0.1

**Роль документа:** стабильная карта системы для [Maya Architect](../roles/MAYA-ARCHITECT.md). Текущее состояние refs и следующую задачу хранить в [handoff](../roles/MAYA-ARCHITECT-CURRENT-HANDOFF.md). Детальная карта ToolVault — [ARCHITECTURE-OVERVIEW](../toolvault/ARCHITECTURE-OVERVIEW.md).

## Назначение и архитектура

Maya Toolkit собирает инструменты, происхождение сведений и доказательства работоспособности. ToolVault предоставляет read-only Browser Manager для навигации по семействам, пакетам, статусам и evidence. Текущая fixture-цепочка: `synthetic fixture → read-only HTTP API → Browser Manager`. Синтетическая Registry-цепочка: `typed observations → validation/hash → immutable SQLite Registry generation → request-scoped pin → Registry Catalog Adapter → HTTP API`.

Windows metadata walker отделён от intake и доказан только на синтетическом NTFS-дереве. Связь с реальным корнем, установка и запуск инструментов, Maya runtime и production Registry UI требуют отдельных решений и разрешений.

## Сущности и инварианты

| Сущность | Смысл | Не следует выводить |
| --- | --- | --- |
| `file_candidate` | Наблюдаемые метаданные файла | Что файл — самостоятельный инструмент. |
| `tool_family` | Идентичность инструмента для Catalog | Что у семьи обязательно есть package. |
| `tool_package` | Версия/дистрибутив семьи | Что пакет проверен или установлен. |
| provenance/claim/evidence | Происхождение, утверждение и свидетельство с разным уровнем доверия | Что reported test равен подтверждённому runtime result. |
| generation/revision | Опубликованный неизменяемый срез и его идентичность | Что равные данные означают одну историю публикаций. |

Для неизвестных данных использовать `UNKNOWN`. `VERIFIED` требует подтверждённого runtime evidence для конкретного утверждения, версии пакета/инструмента и среды; наличие evidence само по себе не подтверждает совместимость, безопасность или другие версии. Реальные source bytes, локальные абсолютные пути и приватные ссылки не входят в Registry HTTP ответы и Git-документы. Candidate-to-family promotion остаётся отдельным процессом.

## Контрактные границы

- [Registry v1 decision](../toolvault/DECISION-P11.2-inventory-registry.md) описывает модель; фактические поля сверять с [schema](../../toolvault/core/inventory_schema_v1.sql), [control schema](../../toolvault/core/generation_control_v1.sql) и кодом.
- [Generation Store](../../toolvault/core/generation_store.py) строит синтетические поколения; [adapter](../../toolvault/core/registry_catalog_adapter.py) читает уже pinned generation; [HTTP API](../../toolvault/backend/read_api.py) выбирает provider при запуске и удерживает pin на запрос.
- Fixture preview разрешён как literal synthetic text. Registry mode не предоставляет source preview. API остаётся read-only, loopback/Host/Origin/CSP/no-store и bounded request/response обязательны.
- Непроверенный active generation должен завершаться fail-closed; cursor привязан к revision, mismatch/invalid и stale различаются.
- UI, Registry, Windows intake и Maya runtime проектируются отдельными bounded stages с собственным write-set и proof.

## Сценарии и архитектурные границы

- **ToolVault discovery:** найти кандидата → прочитать provenance/evidence → вручную оценить → отдельным решением допустить к проверке. Каталог не запускает и не устанавливает инструменты.
- **Maya tool development:** определить рабочий сценарий художника → выделить Maya API/scene state/undo boundary → построить синтетические проверки, где применимо → отдельно проверить в Maya → отдельно принять UX.
- **Viewport/shading:** различать Maya viewport preview, рендер V-Ray и переносимые данные материалов. Совпадение внешнего вида не означает совпадение шейдерной модели.
- **Browser UI:** Registry contract является источником данных, но UI имеет собственные проверки keyboard/mouse, focus, loading/error/empty и visual acceptance.

Это **карта будущих процессов**, не заявление о реализации или разрешение на live-запуск.

## Доменная карта Maya

Будущие design review покрывают Maya 2026/Python 3/PySide6, `maya.cmds`/OpenMaya/MEL, Shelf/Hotkeys/Tool Contexts, viewport/UV/modeling, undo/selection/scene state, V-Ray, shading, geometry/topology/transforms и DCC-интеграции (например ZBrush/Substance). Совместимость каждого инструмента должна выводиться из конкретных тестов и evidence. Знакомство с доменом не даёт разрешения запускать Maya или приобретённый код.

## Открытые решения и gates

1. C.1/C.2 source review conditions и независимая acceptance.
2. UI2-B.1 visual acceptance, UI2-B.2 фактический Registry API, отдельное разрешение для C.3 production UI.
3. Trusted Windows root-handle bootstrap и live intake security proof.
4. Power-loss durability и same-account adversary модель Generation Store.
5. Отдельная кураторская процедура candidate → family, верификация на Maya runtime и права на сторонний код.
6. Merge `main` и publication decisions — только по отдельной авторизации.

Дизайн-документы C.0/C.0.1 и B.0/B.3, а также UI2-B.1/Floot и UI2-B.2 упоминаются в handoff/обзоре, но их файлы не обнаружены в опубликованном checkout. Не восстанавливать их содержание по памяти и не ссылаться на них как на GitHub-артефакты.
