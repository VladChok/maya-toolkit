# FORGE Code Mode P02 — архитектура и границы интеграции

Дата: 2026-11-10. P01: FRIDAY **ACCEPT_WITH_LIMITS** по поручению владельца. P02: **EXPERIMENTAL / PRODUCTION HOLD / REVIEW PENDING**, verified=0. Base P01 `b8242bc90d647c7a596ad1e1e75b437eb1361c33`; отдельная ветка `experiment/forge-code-mode-p02`.

## Решение

P02 добавляет конечную dataflow-программу version2. Разрешены только `read`, `filter`, `select`, `aggregate`, `compare`. Входы reducers ссылаются на предыдущие шаги; forward references, cycles, неиспользуемые шаги, неизвестные capabilities, произвольные поля программы, source code и пути отклоняются до первого dispatch. Программа копируется до admission, чтобы вызывающий код не мог подменить её во время выполнения.

Read capabilities P01 сохранены: scene.nodes/topology, uv.sets/metrics, material.assignments, texture.status. Большая `mesh.geometry` используется только native QA/benchmark fixture; production registration отсутствует. В gateway по умолчанию доступны mock/recorded данные. Никакой Python/JS sandbox в рабочей Maya не запускается.

* Filter: literal field, bounded eq/ne/ge/gt/le/lt/in/nonempty. Нет regex/eval/expression paths. `in` ограничен64 значениями.
* Select:1–16 literal fields, значения сохраняются полностью. Missing field даёт отказ, а не тихий null.
* Aggregate: точные count/sum/min/max для signed63-bit целых; сумма остаётся Python int. Floats для sum отклоняются `EXACT_INTEGER_REQUIRED`, их исходные значения доступны через details. Empty selection явная: count0/sum0/min=null/max=null.
* Compare: две таблицы по уникальному scalar key. Возвращаются точные counts и keys added/removed/changed, с canonical JSON equality. Duplicate keys дают `AMBIGUOUS_COMPARE_KEY`; UV rows нескольких sets сначала фильтруются по одному set либо нужен другой уникальный ключ. Большой diff не усекать: response-limit error и доступ к исходным detail snapshots.

До64 шагов,4096 rows на source, request32KiB, суммарные логические промежуточные данные64MiB, основной response16KiB, detail page до128 rows/64KiB, retained snapshots32MiB, TTL120s. Большие ответы не усекать. Для доверенного host бюджеты конфигурируемы в ограниченных диапазонах, но не через model program. В source read-only Maya QA дополнительно ограничены256 DAG объектов и200000 points/faces.

## Сводки и сохранность ошибок

До reducers каждый source row поступает в отдельный sticky Findings ledger. Ключ — tool + subject(path/node/id) + UV set + code. Повторные наблюдения не размножают одно finding; для count сохраняется максимум наблюдений, а не сумма повторных scans. Duplicate source identity внутри одного read отклоняется, чтобы коллизия не скрыла разные ошибки.

Ledger сохраняет code histogram, точные unmapped/nonfinite/unassigned counts, MISSING/ERROR/FAILED и отдельные UNRESOLVED/NOT_CHECKED/UNKNOWN/PARTIAL. Фильтрация и projection не очищают ledger. Поэтому summary выбранных исправных объектов всё равно сообщает ошибки исключённых объектов. Охват явно подписан: **все source rows до reducers**. Переполнение ledger — отказ всего запроса. Ledger покрывает контракт допущенных readers, не произвольные неизвестные поля.

`execution_complete=true` означает завершение программы. `checks_complete=false` и `status=PARTIAL` сохраняются при непроверенных domains, например UV overlap. `OK_WITH_FINDINGS` означает найденные ошибки при завершённых заявленных проверках, а не исправный asset. Сравнение equal=true не меняет UV/renderer/production acceptance.

Полные source и возвращённые значения остаются локально. Ответ содержит непрозрачные random detail refs. Fetch допускает bounded filter, offset/limit и fields, возвращает total/source row counts, next_offset, projection/selection и исходный ledger. Ref действует только в том экземпляре Engine и scene/session generation, где создан. TTL expiry, close или смена identity отзывают refs. Это не путь к файлу и не способ заново читать произвольный audit.

AuditStore — новый scoped sink поверх P01 Audit. Полные values находятся в content-addressed local objects; events содержат их SHA-256/bytes. Повторяющиеся intermediates сохраняются один раз. Root задаёт trusted launcher, программа не получает filesystem API. Квота объектов256MiB, event log64MiB. Audit failure не даёт успешный model response; snapshots публикуются только после commit event.

## Фактический installed Bridge

Исследованы installed `Documents/maya/2026/scripts/mesh_scout_maya.py`, `mesh_scout_receiver.py`, `mesh_scout_forge_p04.py`, а также `Local/MeshScout/forge-p04/p04/{adapter,server,operator_host/bootstrap}.py`. Хеши17 source files и наблюдение listener'ов сохранены в installed-research.json. Pair token не читался и не записывался в evidence.

| Контур | Фактический контракт | P02 |
|---|---|---|
| Mesh Scout17556 | Loopback HTTP import receiver, bearer + Origin + Host; upload/commit/jobs/cancel; main-thread MTimerMessage | Сохранён, не запускался/не останавливался. Даже health не вызывался: общий dispatch выполняет housekeeping. |
| FORGE P04 companion17557 | POST `/v1/forge/status`, `/inspect`, `/cancel`; строгие JSON/1024bytes; session/job/source/receipt binding | Подготовлен client поверх этого транспорта. Listener17557 во время исследования не обнаружен; не активирован. |
| P04 ledger/queue | Receipt-bound one-attempt inspect; единственный active; cancellation Event; revalidation before PASS | Использованы unchanged Service/Companion в отдельном тестовом server на ephemeral port с fake ledger/runner. |
| Host execution | FORGE inspect запускает pinned isolated mayapy через runner/P04 Tree; live UI guard проверяет main thread, receiver generation и socket ownership | Рабочий dispatcher не подключался. Native P02 QA работает своим main-thread standalone process. |
| Read API | P04 выдаёт bounded diagnostic summary, не raw geometry/nodes/UV RPC | `INSTALLED_RPC_READ_CAPABILITY_UNAVAILABLE`; нет commandPort/Python fallback. |

HttpTransport — только client, не второй сервер/commandPort. Host127.0.0.1 фиксирован; redirects не используются. Bearer/Origin передаются headers, не audit. Каждый ответ проверяется по всем четырём identity fields, включая receipt даже после status. После missing/late ACK request становится UNCERTAIN; повторный inspect запрещён. Cancel возможен только для собственного ACTIVE/UNCERTAIN request, затем нужен status terminal.

**Production dispatch заблокирован в двух слоях.** Client по умолчанию не допускает inspect. HTTP dispatch требует actual owned disposable Service object и запрещён для installed ports17556/17557/45000/50007 даже при ошибочно заданном client flag. Этот object не передаётся через MCP. Live activation/registration API не добавлен. Prepared adapter не является разрешением на запуск диагностики в рабочем профиле.

HTTP socket timeout до3s и post-call deadline не являются гарантией прерывания произвольного native call. Hard180s/4GiB/1process boundary применяется только к disposable QA. Production integration, receiver restart, работа с текущей сценой и merge требуют следующего FRIDAY review.

## Матрица результата

| Приоритет | Результат |
|---|---|
| P1: reducers, dependencies, summaries/details/audit | IMPLEMENTED; независимые числовые/field oracles, sticky-error и session-negative tests |
| P2: фактический RPC и prepared adapter | IMPLEMENTED/PREPARED; source/auth/session/queue/cancel изучены и fixture-tested; live integration NOT_RUN |
| P3: tool-output/context benchmark | Точный offline BPE text count и полный transcript replay, включая20/50 шагов и native geometry; model context/API framing NOT_MEASURED |
| A: existing live RPC geometry | NOT_RUN: отсутствует нужный read contract; installed activation запрещена этим review scope |
| Independent acceptance | PENDING FRIDAY; тесты с независимыми oracle не являются независимым review собственного кода |
