# ToolVault — архитектурный обзор Maya Toolkit

**Статус:** сводный gate/status документ интеграционной ветки W2 (`codex/toolvault-w2-clean-integration`); merge в `main` — только по отдельному решению Friday.
**Срез кода:** ветка W2 от `main@ef08c952affb1ed90a236ccdf4fe995775ed54b1`; код, тесты и документы перенесены из `2d12d361726f7fb79c6255a7372b59eff2c59f01` (PR #2, Draft), плюс исправления W2 (раздел «Gate-статус»).
**Границы:** только синтетические данные; live intake, install/run/scan, C.4, production и запуск Maya не разрешены. Этот документ заменяет статусы в прежних отчётах (`docs/ui/*`, `MAYA-ARCHITECT-CURRENT-HANDOFF.md`), если они расходятся.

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
| Browser UI | Fixture: Catalog → Inspector → синтетический Code Preview (P10). Registry: P12 adapter + P13/V1 Graphite Library и Inspector (`registry.html`) | Только синтетический Registry, Chromium; Code Preview в Registry режиме отсутствует. Статус приёмки — в разделе «Gate-статус». |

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

## Gate-статус (W2, 2026-10-11)

Статусы: ACCEPT / CONDITIONAL / HOLD / NOT RUN. «W1-A» — прогон на Windows 10 22H2 / Python 3.13.15 без прав администратора; «W1-B2» — независимое ревью исходников C.1/C.2/P13.

| Этап | Статус | Доказательство (неизменяемые ссылки) | Условия и остаток |
| --- | --- | --- | --- |
| P10.3 fixture slice | CONDITIONAL | P10.4 FAIL (F1 вёрстка, F2 Unicode cursor) исправлен коммитами `4e3b7be`, `85fd528`, `d63f12c`; перепроверка W1-B: [матрица](https://github.com/VladChok/maya-toolkit/blob/206aad91c7b069c6aaaad3774ce8d9012fba558c/handoffs/toolvault-w1/BACKEND-GATE-MATRIX.md) | CRLF: в W2 добавлен `.gitattributes` (`toolvault/fixtures/** -text`); снятие исторического `Merge: HOLD` — решение Friday |
| P11 Registry v1 / typed intake | CONDITIONAL | Тесты PASS на Linux и Windows; review-пакеты P11.3/P11.4-B.1 без вердикта | Только `SYNTHETIC_FIXTURE` |
| P11 Windows handle walker | CONDITIONAL | W1-A и W3 CI: 19/19 Windows-тестов PASS (6 ABI + 13 NTFS: ACL, symlink, junction) — [отчёт](https://github.com/VladChok/maya-toolkit/blob/206aad91c7b069c6aaaad3774ce8d9012fba558c/handoffs/toolvault-w1/WINDOWS-TEST-REPORT.md) | **Live intake HOLD:** trusted root-handle bootstrap и атомарность снимка не доказаны |
| P11 Generation Store | CONDITIONAL | W1-A и W3 CI: 13/13 NTFS process-proofs PASS (D01–D18). Ранее записанное разбиение 17 + 15 было ошибкой подсчёта; итог 32 верен | Process kill ≠ power loss: долговечность при отключении питания, cross-account ACL (D20) и same-account adversary (D21/D22) не доказаны |
| C.1 Registry Catalog Adapter | **ACCEPT** (synthetic) | W1-B2: [независимое ревью](https://github.com/VladChok/maya-toolkit/blob/2b14b6654ca3df949482dfcd3423d9428f2419b0/handoffs/toolvault-w1-b2/C1-C2-INDEPENDENT-SOURCE-REVIEW.md) | Доверенный синтетический Registry pipeline; истинность runtime-claims и произвольные внешние БД вне области |
| C.2 HTTP Registry integration | CONDITIONAL → условия W2 закрыты | W1-B2 CONDITIONAL (B2-C2-01, B2-C2-02); W2 исправления и тесты в `tests/test_toolvault_read_api.py` | B2-C2-01: проверка закрытия pin синхронизирована с освобождением pin сервером (без sleep). B2-C2-02: после начатого ответа или обрыва соединения второй ответ не отправляется, pin закрывается. Повторная оценка — Friday |
| P13 static serving | CONDITIONAL → контракт зафиксирован | W1-B2 B2-P13-01 | Путь декодируется один раз и должен точно совпасть с ключом allow-list: percent-encoded алиасы разрешённых файлов допустимы и отдают тот же файл; другие файлы, каталоги и пути вне `toolvault/ui` недоступны (комментарий в `read_api.py`, тест `test_static_routes_match_once_decoded_path_only`). Пустой маркер запроса `?` равен отсутствию параметров (тот же ответ, 200); любой непустой query у статического файла, включая `?=` и `?&`, даёт 400 (`test_empty_query_marker_means_no_parameters`). Историческая находка [W1-B](https://github.com/VladChok/maya-toolkit/blob/7ed056d3d8f54cd30630c3220b13b15c21171c48/handoffs/w1b-independent-review/C1-C2-INDEPENDENT-REVIEW.md) (алиасы и `?` нарушали прежнюю raw-path политику) сохранена; Friday затем утвердил once-decoded matching |
| P12 adapter, P13 browser, M1 | CONDITIONAL | M1: [независимая приёмка](https://github.com/VladChok/maya-toolkit/blob/3e5443f128e1ba157c0ebf8c5f6f6ccdbefc4758/docs/ui/P13-UI-M1-INDEPENDENT-VISUAL-ACCEPTANCE-REPORT.md) PASS WITH CONDITIONS | Ранние P13 visual FAIL заменены M1 |
| V1 Graphite: I1.1 / I1.3 / I1.3.1 | CONDITIONAL | [I1.1 A1](https://github.com/VladChok/maya-toolkit/blob/37b3e75dbba453b5f7eae99932ecfa61dc9161d7/docs/ui/V1-I1-1-A1-VISUAL-ACCEPTANCE-REPORT.md) FAIL (D1H) → исправлен в I1.3; [I1.3 A1](https://github.com/VladChok/maya-toolkit/blob/47bf36aad5755cc87e7ad7ce4b612a428647ae5e/docs/ui/V1-I1.3-A1-INDEPENDENT-VISUAL-ACCEPTANCE.md) → I1.3.1 | Конечное UI-состояние покрыто динамической приёмкой I1.2 |
| V1-I1.2 Graphite Inspector | **ACCEPT** (scoped) | [Friday gate](https://github.com/VladChok/maya-toolkit/tree/de82259cc79ffb1dad2e7ef40484abfaf234832f/handoffs): UI Architect CONDITIONAL ACCEPT, Friday DYNAMIC ACCEPT | P2-01/P2-02 отложены |
| C.4 acceptance | NOT RUN / HOLD | — | HTTP/Chromium smoke, 25 000 строк, privacy audit, concurrent publish/read |
| CI / branch protection (W3) | CI добавлен в W3 (`.github/workflows/toolvault-ci.yml`, gate `tools/ci/toolvault_ci_gate.py`); статус прогонов — в отчёте W3 | — | Branch protection недоступна на текущем плане репозитория; CI не является обязательной проверкой merge |

**Synthetic-only условия** (действуют для всей ветки): только синтетические Registry и fixture; без live intake, install/run/scan, upload и запуска Maya; walker изолирован; Generation Store проверен на прерывание процесса, не на отключение питания.

**Browser evidence** (PNG/WebM) в эту ветку не входит; оно хранится в review-ветках по неизменяемым SHA: [M1](https://github.com/VladChok/maya-toolkit/tree/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/handoffs/p13-ui-m1-fix-pass), [I1.1](https://github.com/VladChok/maya-toolkit/tree/dc68319c7fd54e673707da1851f204fb7552fee5/handoffs/v1-i1-1-library-evidence), [I1.3](https://github.com/VladChok/maya-toolkit/tree/7b5d94d73268c1f411605694866b853e41239b7a/handoffs/v1-i1-3-scroll-evidence), [I1.3.1](https://github.com/VladChok/maya-toolkit/tree/d6ed192dc3a66b9cef134716edee2fa7a1b79afb/handoffs/v1-i1-3-1-hardening-evidence), [I1.2](https://github.com/VladChok/maya-toolkit/tree/ba09c7262227e3edc922094c78adb87579da3fe3/handoffs/v1-i1-2-inspector-evidence). Относительные ссылки `handoffs/...` в `docs/ui/*` указывают на эти пакеты. Аудит состава: [PR #2 audit](https://github.com/VladChok/maya-toolkit/blob/e961f267f294798af25011244a207a89e070e9eb/handoffs/toolvault-pr2-audit/TOOLVAULT-PR2-FULL-STACK-AUDIT-REPORT.md).

## Оставшиеся HOLD

1. **C.4 acceptance** — отдельный этап после W2.
2. **W3:** минимальный CI и итоговая регрессия подготовлены; приёмка W3 — независимый Backend Reviewer и Friday. Branch protection недоступна на текущем плане.
3. **Live intake:** trusted root-handle bootstrap, race и файловая идентичность — отдельная архитектура и Windows proof.
4. **Durability:** power-loss и same-account/cross-account модели Generation Store.
5. **Merge в `main`** и снятие Draft с PR #2 — только по решению Friday.

## Источники для ревью

- [P11.2 Registry decision](DECISION-P11.2-inventory-registry.md)
- [Registry v1 schema](../../toolvault/core/inventory_schema_v1.sql) и [control schema](../../toolvault/core/generation_control_v1.sql)
- [Generation Store](../../toolvault/core/generation_store.py), [Registry adapter](../../toolvault/core/registry_catalog_adapter.py), [HTTP API](../../toolvault/backend/read_api.py)
- [C.2 HTTP tests](../../tests/test_toolvault_read_api.py) и [Generation Store tests](../../tests/test_toolvault_generation_store.py)

Локальные C.0/C.0.1 и B.0/B.3 дизайн-документы остаются отдельными review inputs вне этого Git-среза. UI2-B.1/Floot и UI2-B.2 упомянуты в handoff, но их файлы не обнаружены в данном checkout; их содержание здесь не реконструируется. Эти материалы нельзя считать опубликованными в GitHub только по ссылке из обзора.
