# P02 — запуск, детали и rollback

EXPERIMENTAL / PRODUCTION HOLD. P02 не устанавливает ничего в рабочую Maya и не меняет Codex config. Core и mock gateway используют stdlib; tiktoken нужен только ordinary-CPython benchmark.

## Mock MCP

Из проверенного source checkout:

```powershell
$env:PYTHONPATH = 'C:\ABSOLUTE\P02\scripts'
& 'C:\ABSOLUTE\python.exe' -B -m maya_toolkit.code_mode.p02.gateway --audit-root 'C:\ABSOLUTE\new-audit-root'
```

Audit root должен быть новым. `--snapshot` — только operator-selected recorded operations JSON, максимум8MiB; это не live Maya. Tools: forge_p02_schema, forge_p02_execute, forge_p02_details. `forge_p02_schema({"name":"search"})` перечисляет capabilities; `name=program` возвращает grammar, имя reader — конкретную схему. Схемы подгружаются по необходимости.

Пример compact UV summary:

```json
{"program":{"version":2,"steps":[{"id":"uv","op":"read","tool":"uv.metrics"},{"id":"problem","op":"filter","inputs":["uv"],"spec":{"field":"errors","predicate":"nonempty"}},{"id":"summary","op":"aggregate","inputs":["problem"],"spec":{"field":"unmapped_faces"}}],"returns":["summary"]}}
```

Ошибки всех source rows остаются в coverage. Для подробностей взять `details.uv.ref` из результата:

```json
{"ref":"OPAQUE_REF_FROM_RESPONSE","limit":8,"fields":["path","set","errors","unmapped_faces"],"where":{"field":"errors","predicate":"nonempty"}}
```

Читать next_offset до null, если нужны все matched rows. `page_complete` относится к выборке, не общей технической приёмке сцены. После истечения TTL или смены scene/session выполнить новую инспекцию. Ref нельзя перенести в другой MCP process. При response limit запросить меньшую page или более узкие fields; автоматической потери findings нет.

## Benchmark

В отдельном обычном Python environment, **не mayapy**:

```powershell
& 'C:\ABSOLUTE\ordinary-python.exe' -m venv work\p02-bench-env
& '.\work\p02-bench-env\Scripts\python.exe' -m pip install -r tools\requirements-code-mode-p02-benchmark.txt
$env:PYTHONPATH = 'C:\ABSOLUTE\P02\scripts'
$env:TIKTOKEN_CACHE_DIR = 'C:\ABSOLUTE\tokenizer-cache'
& '.\work\p02-bench-env\Scripts\python.exe' -B -m maya_toolkit.code_mode.p02.context_benchmark --output 'C:\ABSOLUTE\new-benchmark' --repeats 3
```

При первом get_encoding нужен download публичной o200k_base table; inference/API credentials не нужны. Для recorded native данных добавить `--snapshot ABSOLUTE_NATIVE_OPERATIONS_JSON --label RECORDED_NATIVE_STRESS_GEOMETRY`. Benchmark worker — отдельный stdio MCP fixture. Его p02_qa_step отсутствует в product gateway. Он нужен для сравнения granular outputs с composed result при одинаковой программе и reducer implementation.

Варианты B:20/50 отдельных step outputs; B_one_read:один raw MCP read и client-side reducers; C:одна локальная composed program. A не подменяется новым callable — в evidence A=NOT_RUN. Полные gzip transcripts позволяют пересчитать видимый text context. Не объявлять его фактическим скрытым контекстом Codex или billing usage.

## Native QA

Использовать ordinary Python launcher `tools/code_mode_p02_qa.py` с `--mayapy`, ожидаемым `--mayapy-sha256`, абсолютной `--scene` и новым `--output`. Он переиспользует P04 Tree, копирует файл, создаёт собственный профиль и запускает один mayapy под4GiB/180s. Script nodes отключены, references unloaded. Сначала20/50 reducers и compare на файловой копии, затем создание собственного stress fixture в этом же одноразовом процессе и повторные read-only проверки. Scene save/production commandPort не вызываются.

Изолированный RPC test: `tools/code_mode_p02_rpc_qa.py --p04-root ABSOLUTE_INSTALLED_P04_SOURCE --output NEW_OUTPUT`. Он сначала сверяет exact pins server/adapter, затем создаёт собственный ephemeral test Service с fake ledger/runner. Installed endpoint и token не используются. Не запускать эти fixture scripts из working Maya Script Editor.

## Rollback

1. Остановить только принадлежащий P02 stdio process; Engine.close отзывает все handles. При ручном добавлении Codex entry удалить только его. В этой работе entry не добавлен.
2. Disposable QA launcher завершает только созданный child; Job close убирает его. RPC fixture закрывает свой server/thread. Рабочая Maya12656 не является целью cleanup.
3. Сохранить audit/CAS/transcripts/receipts для review. Их удаление — отдельное ручное действие после проверки абсолютного пути, автоматического cleanup source/assets нет.
4. Для отката к P01 использовать frozen base b8242bc или отдельный P01 bundle. P02 branch не merge'илась; installed Bridge, pairing, Maya profile и сцена не требуют восстановления.

## Известные ограничения

Нет general Python/JS, arbitrary computed expressions, custom reducers, grouped SQL или float sum. Нет live geometry RPC в installed P04; prepared client не превращает status summary в raw scene. Missing ACK не разрешает retry. Смена generation отзывается trusted identity provider; caller обязан связать его с реальным host epoch до будущей live integration. В QA provider фиксирован в отдельном process, before/after readback проверяется отдельно.

Retained details живут в bounded memory доTTL/close и не переживают restart. Слишком большой compare diff даёт response-limit, а не усечённый список. Audit CAS не заявляется crash-durable transaction store. Main-thread native call не может быть безопасно принудительно прерван в working Maya. Shader fidelity, unloaded references, художественная приёмка и полноценный UV overlap остаются вне P02.

Фактические hidden context, tool truncation policy и API framing Codex не измерены; для них нужен отдельный контролируемый harness, выбранная модель и допустимый API/account path. Платные модельные вызовы не выполнялись. Production integration/merge остаются HOLD до следующего FRIDAY review.
