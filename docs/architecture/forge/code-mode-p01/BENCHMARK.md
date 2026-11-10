# FORGE Code Mode P01 — benchmark report

2026-11-10. EXPERIMENTAL / PRODUCTION HOLD. verified=0; independent FRIDAY review PENDING.

## Методика и данные

Windows, CPython3.13.15 parent, Maya2026 mayapy (pinned SHA `26379ed42b138fd9d82d8f0176930a8f2c28db4b8bf8b5ee5f6dd0e57750ba0c`). Scene source — ранее созданная FORGE `f12jobs/0a4ad9e5224947c0962c79837cfe51da/inspection/e415bcd31a4746a389763d8f6f8068a5/material-scene/Scene.mb`, 33664 bytes. Выбран файл на диске, а не текущая рабочая сцена. Его копия открыта в отдельном процессе с новым профилем; script nodes отключены, references не загружены. 168 polygons, 1 evaluated mesh, UVMap:360 UV/96 shells; file node имеет пустую ссылку и корректно отмечен UNRESOLVED.

**A:** прямые read-only Python capability calls в этом mayapy. Это callable baseline, **не измерение установленного legacy Python Bridge RPC**: его отдельная схема/клиент не установлены в ходе spike. **B:** два MCP tools/call через реальные stdio pipes. **C:** один MCP forge_execute через те же pipes с двумя внутренними операциями. B/C используют один процесс/сцену/adapter; исполняются на main thread. Нового commandPort нет.

На каждую пару сценарий/режим30 повторов, всего270 samples. A выполнен в native фазе до wire-фазы, B/C чередуются; поэтому это microbenchmark, не рандомизированный causal trial. Wall-clock B/C включает parent JSON encode, pipe round trip, main-thread read, audit и decode. Initialization/file-open excluded. p95 — отсортированный элемент index=floor(0.95*n), zero based. GPU/render/network/LLM latency не измерялись.

## Измерения полного stdio round trip

| Сценарий | Режим | median ms | p95 ms | Внешних tool requests | Внутренних ops | input bytes | output bytes |
|---|---|---:|---:|---:|---:|---:|---:|
| scene | A | 0.1679 | 0.4049 | 2 | 2 | 77–77 | 570–570 |
| scene | B | 0.5346 | 0.5875 | 2 | 2 | 229–231 | 836–838 |
| scene | C | 0.4079 | 0.4386 | 1 | 2 | 226–227 | 886–887 |
| uv | A | 0.3714 | 0.4220 | 2 | 2 | 69–69 | 291–291 |
| uv | B | 0.7727 | 0.9795 | 2 | 2 | 224–225 | 504–505 |
| uv | C | 0.6290 | 0.7108 | 1 | 2 | 217–217 | 546–546 |
| material | A | 0.1785 | 0.1870 | 2 | 2 | 86–86 | 304–304 |
| material | B | 0.5680 | 0.7827 | 2 | 2 | 242–242 | 520–520 |
| material | C | 0.4419 | 0.7485 | 1 | 2 | 240–240 | 575–575 |

Число внешних **модельных API calls = 0 для всех режимов**. 2→1 относится к внешним tool requests, а не автоматически к числу модельных turns. Каждый запрос выполняет2 высокоуровневых capability operations; это не число отдельных OpenMaya/cmds API calls.

Cold overhead вне таблицы: initialize + tools/list однажды на session; search и describe двух операций =3 discovery calls на сценарий. До выполнения загружены те же operation schemas. MCP IDs растут, поэтому wire bytes указаны диапазоном. A byte counts — JSON representation callable args/results, а не сетевой трафик.

## Токены, промежуточные данные и контекст

Input/output tokens = **NOT_MEASURED**, значения null в raw samples. Model/API usage не запускался, target model/tokenizer не выбран; tiktoken/MCP SDK в ordinary CPython не установлены. Byte/4 или word-count не выдаются за token measurement. Даже полный tool payload token count не заменил бы реальные replayed context, reasoning, caching и итоговый model answer. Экономия модели/расходов и performance deployed Bridge не подтверждены.

B/A выдают наружу по одному operation result, C хранит их внутри executor и выдаёт объединённый final JSON. Raw operation arrays C не посылает отдельными промежуточными messages, но их значимые поля остаются в final JSON. **В данном небольшом fixture C отправляет больше output bytes, чем B** из-за envelope; сокращение context bytes не доказано. Wire latency C ниже B в данном запуске, а direct A быстрее обоих. Эти результаты нельзя переносить на большие сцены/модельный цикл.

Отдельный `benchmark.json` измеряет A/B/C с JSON-RPC serialization внутри одного процесса. Он полезен для отделения накладных расходов IPC: C там обычно медленнее B/A. `wire-benchmark.json` является источником таблицы выше. Первые пробные запуски сохранены отдельно; authoritative финальный набор — `qa-final/`.

## Точность и неизменность

270/270 результатов field-for-field равны для заявленного P01 контракта; result SHA совпадает внутри сценария. Модель не суммировала значения. Face ranges декодируются без потери face→shadingGroup mapping; UV sets/errors и UNRESOLVED не отбрасываются. Oversize response даёт ошибку всего запроса без усечения. Это доказательство сохранности **P01 полей**, а не полной диагностики произвольной сцены.

Дополнительно9 независимых Maya fixture assertions: вручную созданный plane2 faces, map1 shell1/UV6, пустой detail set и2 unmapped faces, split face assignments, missing local texture, UNC unresolved и два instance paths. Они выполнены в том же одноразовом процессе до открытия real copy; receipt хранит реальные значения. Overlap remains NOT_CHECKED.

Исходный файл и копия до/после: `b43af8e1b3a7b15b80a2d614b3c2475514b77052e6d703bddd83d06406bd8d56`. Supported scene-state fingerprint до/после как native, так и wire-phase: `1f78c3044de421d615a2a968e642e00b77156fe472c69c8e4eaf90102e7dc176`. Охват fingerprint: node identities by path, mesh points/topology/UV/face assignments/world matrix, P01 observations, time/selection/modified. Произвольные plug-in attrs не входят в это доказательство.

## Ошибки и восстановление

18 P01 tests включают invalid/unknown/duplicate/reference programs (до dispatch), request/intermediate/response bounds, audit failure, Bridge exception, main-thread refusal, cancellation и deadline. После simulated timeout/Bridge failure новый независимый read-only запрос успешен; автоматического повторного dispatch нет. Actual Windows tests подтверждают MemoryError под128MiB child-job, последующий успешный child, запрет запуска второго процесса, завершение собственного child по deadline без late file write. Общий inherited+P01 suite: **188/188 PASS**, 0 skipped, log `regression-final.log`.

Maya QA job:4GiB committed memory, process_limit1, global watchdog180s; boot GO только после containment. Worker exit0. Native logs фиксируют denied CER log write и blocked UPI helper; их не скрываем. Memory/timeout limits на working Maya не устанавливались. Per-operation deadline5s cooperative и не прерывает native call; hard stop обеспечивается только disposable process boundary.

## Незакрытые измерения

Deployed Python Bridge A, production auth/dispatch integration, Codex actual connection, SDK conformance, model token usage и модельное сохранение смысла — NOT_RUN. Для следующего benchmark нужны pin точного Bridge клиента/схемы, выбранный tokenizer/model harness и отдельная авторизация расходов, если требуются платные inference calls. Нет оснований объявлять production readiness или экономию контекста.
