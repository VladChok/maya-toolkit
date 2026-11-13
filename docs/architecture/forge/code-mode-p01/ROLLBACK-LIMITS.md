# Rollback и известные ограничения P01

Статус: EXPERIMENTAL / PRODUCTION HOLD. verified=0, FRIDAY review PENDING, merge не выполнялся.

## Откат

1. Если MCP был подключён вручную по инструкции, остановить принадлежащую P01 stdio session и удалить только добавленную секцию `mcp_servers.forge_p01`. В этой работе пользовательский Codex config не менялся.
2. Закрыть только созданный QA launcher. Его Windows Job Object останавливает только новый mayapy и не принимает PID рабочей Maya. В нормальном запуске child завершён, Job закрыт.
3. Сохранить audit, benchmark, receipts и checksums для review. Папки QA можно удалить позднее после ручной проверки путей; автоматического cleanup сцен/профилей здесь нет.
4. Source branch можно оставить для FRIDAY или удалить после отдельного решения. В pinned FORGE, Mesh Scout, ToolVault и Maya startup hooks изменений нет; migration/restore production scene не требуется. На исходную ветку патч не накладывался.

## Известные проблемы и пределы

| Область | Что подтверждено | Что осталось |
|---|---|---|
| Code Mode | Конечные dataflow programs, 6 capabilities, 3 inspectors, несколько групп за вызов | Нет общего Python/JS, loops, пользовательских reducers или sandbox для произвольного кода. Это намеренный P01 scope. |
| Existing transport | Исходники Host.run/worker, receiver и main-thread timer найдены и сохранены | Live registration в installed Bridge не выполнена; deployed legacy RPC A/B/C benchmark остаётся NOT_RUN. |
| MCP | Минимальный stdio JSON-RPC, initialize, ping, tools/list, tools/call; native Maya QA round trip | OpenAI Codex actual attach и MCP SDK conformance NOT_RUN; SDK здесь не установлен. Нет async progress, resumption, concurrent requests, queued request cancellation. |
| Deadline/memory | Executor cooperative5s; отдельный Windows QA child4GiB/1process/180s; реальные negative tests | Нельзя жёстко прерывать native read внутри рабочего Maya без риска. Live integration запрещена до решения этого boundary. |
| Scene | Full DAG path/type, mesh polygons, instances отдельно | Нет unloaded reference contents; polygon totals по instances могут отличаться от unique geometry totals. Только evaluated nonintermediate mesh. |
| UV | Все sets, shell/UV counts, empty/missing assignment/nonfinite findings | Overlap/stacking, winding, degenerate area, UDIM semantics и полный MAYA-025 анализ NOT_CHECKED. Нет заявления «UV полностью исправны». |
| Materials | Shading group, surfaceShader, lossless face ranges и unassigned count по instance | Нет полного upstream shader graph, renderer-specific textures, процедурных maps и PBR fidelity. |
| Textures | Файл проверяется только по scene-declared path в фиксированном root через existing path policy | UDIM/sequence/env/path outside root/UNC/links => UNRESOLVED. Такие ссылки не считаются MISSING и не читаются. Отсутствие file nodes не доказывает texture completeness. |
| Логи | Полные запрошенные operation results и final/abort events, bounded local JSONL | Не запрашиваем raw UV coordinates для инспекторного ответа; debug log не является полным forensic snapshot произвольной сцены. Audit file должен быть новым на каждом запуске. |
| Benchmark | Mock, native callable, реальные MCP stdio B/C; raw samples и field equality | Model API calls0, input/output tokens NOT_MEASURED; не измерены LLM reasoning/context replay/cache и расходы. |
| Native startup | QA child завершён с кодом0 и сохранёнными receipts | В native logs есть denied Autodesk CER log write и blocked UPI helper (process cap1); это не сцено-ошибки, но совместимость со всеми native plugins не доказана. |
| Лицензии | MIT тексты трёх кандидатов сохранены; code reuse не осуществлялся | CodeMode-lite license unresolved. Полная dependency/SBOM legal review не выполнялась. |

## Следующий review gate

FRIDAY получает ADR, candidates, точный patch/source, mock/native/OS tests и измерения. Требуются решение о достаточности finite DSL для P02, подтверждение установленного Bridge RPC, auth/epoch/cancellation design, выбор реального tokenizer/model harness и отдельный end-to-end benchmark. Ни тесты, ни этот handoff не предоставляют права merge, установки сторонних компонентов, inference spend или deployment.
