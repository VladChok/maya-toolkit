# ToolVault — архитектурный обзор Maya Toolkit

**Статус:** архитектурный обзор feature-ветки; merge в `main` остаётся на HOLD.
**Срез кода:** `b943c0382755cf9e09505ac773ca9fece1b69e34` в ветке `codex/p10-3-fixture-readonly-manager`.
**Границы:** синтетические данные; live intake, C.3 production UI, merge в `main` и запуск Maya не разрешены текущим состоянием проекта.

## Назначение и роль

Maya Toolkit хранит знания и доказательства о Maya-инструментах. ToolVault добавляет read-only Manager: каталог семейств, Inspector и ограниченный просмотр исходного текста **только для синтетической fixture**. Реальные обнаруженные файлы сначала остаются кандидатами; они не становятся инструментами и не получают статус `VERIFIED` автоматически.

Архитектурная работа в проекте включает фиксацию контрактов, ограниченные этапы реализации, независимую проверку исходников и явное указание того, что доказано тестами, а что остаётся открытым. Этот обзор описывает систему и её границы; он не выдаёт помощника за владельца репозитория или независимого проверяющего.

## Карта компонентов

```mermaid
flowchart LR
    F[Синтетическая P10 fixture] --> API[Read-only HTTP API]
    O[Синтетические metadata observations] --> V[Typed intake и canonical hash]
    V --> G[Generation Store]
    G --> R[Immutable SQLite Registry v1]
    R --> P[Request-scoped pin]
    P --> A[Registry Catalog Adapter]
    A --> API
    API --> UI[Browser Manager]
    W[Windows handle walker: отдельное доказательство] -. live intake заблокирован .-> O
```

| Слой | Текущее назначение | Главная граница |
| --- | --- | --- |
| P10 fixture и `Catalog` | Поведение Manager по умолчанию; поиск, фильтр, cursor, Inspector и синтетический Code Preview | Fixture не является реальным инвентарём. |
| Windows handle walker | Metadata-only обход синтетического NTFS-дерева с проверками reparse и identity | Результат обхода не является атомарным снимком; доверенный bootstrap root остаётся открытым gate. |
| Typed intake | Строгая валидация наблюдений, provenance, относительных путей и версионированные хеши | Принимает только `SYNTHETIC_FIXTURE`; без вызова walker. |
| SQLite Registry v1 | Кандидаты, семьи, пакеты, claims, evidence и provenance в отдельных таблицах | Candidate не превращается в family без отдельной кураторской процедуры. |
| Generation Store | Создание и проверка неизменяемого Registry-файла, публикация через control DB, read-only pin | Долговечность при потере питания и защита от атакующего процесса той же учётной записи не доказаны. |
| Registry Catalog Adapter | Ограниченная проекция family в контракт Browser Manager | Источник — уже закреплённое поколение; адаптер сам не выбирает active pointer. |
| HTTP API | Явный выбор fixture/Registry при запуске, request-scoped pin, лимиты и fail-closed ошибки | Registry preview исходников отсутствует; API не сканирует source root. |
| Browser UI | Catalog → Inspector → Code Preview для fixture | UI2-B.1 существует как отдельный интерактивный Floot-прототип (по handoff: source review PASS WITH CONDITIONS, visual acceptance pending). UI2-B.2 согласует точный Registry API. C.3 production Registry UI остаётся HOLD. |

## Данные и доказательства

- `file_candidate` — метаданные файла, не самостоятельный инструмент.
- `tool_family` — идентичность инструмента для Catalog; семья может не иметь пакета.
- `tool_package` — версия или дистрибутив семьи; неизвестные версия, лицензия и зависимости остаются `UNKNOWN`.
- `provenance`, `claim`, `evidence` сохраняют различие между наблюдаемым фактом, выводом анализатора, сообщённым результатом и подтверждённым runtime-тестом.
- `VERIFIED` требует связанного `RUNTIME_RESULT` и `verified_runtime` evidence. Имя файла, членство в пакете и reported test не повышают статус.
- Исходные байты, абсолютные локальные пути и приватные `local_ref_id` не входят в ответы Registry API или в этот документ.

Контракт хранения описан в [P11.2 decision](DECISION-P11.2-inventory-registry.md). Этот документ был написан как design proposal; реализованные позже стадии следует проверять по коду и тестам, а не считать прежние формулировки автоматически актуальными.

## Публикация и чтение поколения

1. Синтетическая партия проходит полную типизированную валидацию до приёма.
2. Generation Store резервирует операцию и создаёт новый частный Registry v1 SQLite-файл. Он проверяет integrity, foreign keys, revision и digest до seal.
3. Короткая транзакция control DB сопоставляет ожидаемого parent с текущим active и атомарно заменяет указатель. История A → B → A₂ сохраняет три разных generation ID и revision.
4. HTTP-запрос в Registry mode вызывает `pin()` один раз, строит и сериализует ответ на одном поколении, затем закрывает pin. Следующий запрос может видеть другое поколение.
5. Отсутствующий, повреждённый или неподходящий active generation даёт 503 без перехода на fixture. Старый cursor даёт 409, неправильный или несовпадающий cursor — 400.

SQLite transaction atomicity и проверка после process restart подтверждались синтетическими тестами. Отдельный Registry-файл и control DB не образуют одну SQLite-транзакцию. Power-loss durability остаётся недоказанной.

## Публичный read-only контракт

| Маршрут | Fixture | Registry |
| --- | --- | --- |
| `GET/HEAD /api/v1/health` | Статус и revision fixture | Статус и revision закреплённого поколения; invalid active → 503 |
| `GET/HEAD /api/v1/catalog` | Пагинация fixture tools | Пагинация только tool families |
| `GET/HEAD /api/v1/categories` | Не предусмотрен P10 fixture | Пагинация категорий, счётчик distinct families |
| `GET/HEAD /api/v1/tools/{id}` | Fixture detail | Family detail, включая zero-package и явные unknown |
| `GET/HEAD /api/v1/tools/{id}/evidence` | Fixture evidence | Только family-scoped evidence с cursor |
| `GET/HEAD /api/v1/tools/{id}/sources/{source_id}/preview` | Синтетический текст как literal data | Недоступен |

Выбор provider не принимается из HTTP-параметров. Сохраняются loopback bind, Host/Origin checks, CSP, `no-store`, запрет mutation methods, лимит request target 2 048 символов и JSON-ответа 256 KiB. Перед выдачей `next_cursor` сервер проверяет continuation URL с исходным кодированием запроса. Структуры и лимиты Registry detail/evidence зафиксированы в локальном C.0.1 Contract Freeze; этот файл ещё не опубликован в репозитории и должен пройти отдельную проверку перед включением в GitHub.

## Проверенное состояние и пробелы

| Тема | Наблюдаемое доказательство | Остаток |
| --- | --- | --- |
| C.1 Registry Catalog Adapter | По handoff source review PASS WITH CONDITIONS; код и тесты входят в локальный HEAD | Условия source review и независимая acceptance ещё не закрыты. |
| C.2 HTTP integration | На срезе `b943c03`: 9/9 целевых HTTP-тестов и 158/158 полного Python suite; JS syntax и diff check — exit 0 | По handoff source review C.2: PASS WITH CONDITIONS; условия и независимая acceptance остаются открытыми. |
| Реальный GenerationStore в HTTP | Синтетический candidate-only Registry, отказ на повреждённом/отсутствующем active, публикация во время запроса | Семьи в HTTP проверялись синтетическими Registry-файлами и управляемым тестовым pin; intake сам семьи не создаёт. |
| Windows walker | Есть отдельные NTFS-тесты обхода, reparse и concurrent replacement | Trusted root bootstrap и атомарность наблюдений не доказаны; live intake заблокирован. |
| Generation Store | Синтетические process-kill/restart, transaction, read-only и fail-closed тесты | Нет power-cut proof, доказательства durability каталогов и защиты от same-account adversary. |
| Browser Manager | P10 fixture UI и тесты существуют | UI2-B.1 visual acceptance, UI2-B.2 contract reconciliation, C.3 production UI и независимая C.4 acceptance ещё впереди. |

## Следующие ограниченные этапы

1. **C.2 acceptance conditions:** зафиксировать условия принятого source review и провести независимую проверку HTTP/URI/revision контрактов.
2. **UI2-B.1 / UI2-B.2:** получить проверяемые артефакты Floot-прототипа, завершить visual acceptance и согласовать Registry API с фактическим UI.
3. **C.3 UI:** отдельное разрешение и write-set для paged Catalog, полных Categories, UNKNOWN/status/claim rendering и revision-aware Inspector. Не показывать реальный Code Preview.
4. **C.4 acceptance:** независимый HTTP/Chrome smoke, нагрузочные 25 000-row проверки, privacy/evidence audit и concurrent publication/read.
5. **Live intake:** отдельная архитектура и Windows proof для trusted root-handle bootstrap, race и файловой идентичности. До этого использовать только synthetic fixtures.
6. **GitHub publication:** сохранять согласованный состав feature-ветки и отдельно фиксировать результаты аудита. Merge в `main` требует отдельного решения.

## Источники для ревью

- [P11.2 Registry decision](DECISION-P11.2-inventory-registry.md)
- [Registry v1 schema](../../toolvault/core/inventory_schema_v1.sql) и [control schema](../../toolvault/core/generation_control_v1.sql)
- [Generation Store](../../toolvault/core/generation_store.py), [Registry adapter](../../toolvault/core/registry_catalog_adapter.py), [HTTP API](../../toolvault/backend/read_api.py)
- [C.2 HTTP tests](../../tests/test_toolvault_read_api.py) и [Generation Store tests](../../tests/test_toolvault_generation_store.py)

Локальные C.0/C.0.1 и B.0/B.3 дизайн-документы остаются отдельными review inputs вне этого Git-среза. UI2-B.1/Floot и UI2-B.2 упомянуты в handoff, но их файлы не обнаружены в данном checkout; их содержание здесь не реконструируется. Эти материалы нельзя считать опубликованными в GitHub только по ссылке из обзора.
