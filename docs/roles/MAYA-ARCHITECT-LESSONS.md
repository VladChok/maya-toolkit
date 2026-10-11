# MAYA TOOLKIT ARCHITECT — LESSONS

Постоянные инженерные выводы; добавлять только урок с источником и границей применимости. **Перед добавлением:** проверить первичный источник, убедиться, что правило переносимо на будущие задачи, объединить с существующим аналогом; устаревший урок пометить `SUPERSEDED BY L-XX` вместо бесконечного дублирования. Неподтверждённые гипотезы держать в handoff/backlog, а не выдавать за урок. Текущие SHA/задачи живут в [handoff](MAYA-ARCHITECT-CURRENT-HANDOFF.md), архитектурные решения — в отдельных decision docs.

| Урок | Источник и уровень доказательства | Применение |
| --- | --- | --- |
| Обнаруженный файл — кандидат, не `tool_family` и не `VERIFIED`. | [Архитектурный обзор](../toolvault/ARCHITECTURE-OVERVIEW.md), Registry v1 контракт; code/schema inspection. | Сохранять отдельную кураторскую стадию и не повышать статус из имени, пакета или reported test. |
| `UNKNOWN` — самостоятельное значение, отсутствие evidence нельзя заменять догадкой. | Обзор и Registry adapter; source inspection. | Проектировать UI и API с явными unknown/empty состояниями. |
| Fixture/синтетический HTTP подтверждают контракт, но не Maya runtime и не реальный инвентарь. | P10/P11 тесты и обзор; synthetic test evidence. | Разделять тестовую среду в PROVEN/NOT PROVEN и не объявлять production readiness. |
| Cursor должен быть пригоден для следующего запроса с реальным кодированием исходного request target. | P10.5.x история дефекта и [HTTP API](../../toolvault/backend/read_api.py); source/test inspection. | Проверять лимит URI до выдачи `next_cursor`, включая Unicode, порядок и percent encoding. |
| Семантический hash, receipt, generation ID и revision отвечают на разные вопросы. | Typed intake/Generation Store и их тесты; synthetic integration. | Не считать A → B → A₂ одной публикацией даже при равном содержимом A и A₂. |
| Windows walker выдаёт ограниченные наблюдения, а не атомарный снимок. | [Обзор](../toolvault/ARCHITECTURE-OVERVIEW.md) и walker tests; синтетические NTFS проверки. | Держать live intake заблокированным до отдельного trusted-root и race proof. |
| Process-kill/restart и SQLite atomicity не доказывают power-loss durability. | Generation Store тесты и обзор; process-crash evidence. | Формулировать отдельные Windows durability gate и остаточный риск. |
| Закреплённое поколение нужно удерживать через построение и сериализацию ответа. | Registry adapter/HTTP integration; source и synthetic tests. | Не перечитывать active pointer внутри запроса; ошибки active должны быть fail-closed. |
| Смена write-set или доменного смысла требует отдельного решения. | Метод Structura Architect и история bounded stages Maya Toolkit. | Останавливать Worker при изменении схемы/API или необходимости читать реальный источник. |

## Friday · правила повторного применения (v0.2)

- **L-F01 · Граница доказательства привязана к claim.** `SOURCE_INSPECTED`/synthetic/Windows/Maya runtime/user acceptance описывают разные проверки; статус инструмента не наследуется от семьи или соседней версии. Источник: контракт ToolVault и Friday review v0.2. Граница: методическое правило, не новое поле Registry.
- **L-F02 · Меньше документации, больше адресности.** Повторно читать только изменённые refs и зависимые контракты; handoff хранит актуальное, lessons переносимые выводы, decision нормативное. Источник: адаптация Structura Architect v0.2. Граница: не отменяет обязательный repo sync и source-first review.
- **L-F03 · UI proof и API proof независимы.** Рабочий API не подтверждает удобство мышью, keyboard focus, viewport/scene safety или визуальное принятие. Источник: UI2-B.1 review и метод Structura. Граница: до отдельного live UX прохода статус visual acceptance остаётся pending.
