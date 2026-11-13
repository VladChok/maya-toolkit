# P02 — Context Reduction benchmark

2026-11-10. EXPERIMENTAL / PRODUCTION HOLD; independent FRIDAY review PENDING. P01 ACCEPT_WITH_LIMITS не означает приёмку P02.

## Что именно измерено

Реальный count текстовых tool outputs получен tokenizer `tiktoken0.12.0/o200k_base`, а не bytes/4. Полная tokenizer identity/cache SHA и test vector находятся в tokenizer-identity.json. Native geometry получена из собственного mayapy; затем одинаковые recorded bytes читаются B/C через настоящие stdio JSON-RPC pipes. Native reads/main-thread preservation проверены отдельно. Это **не** latency live Bridge или прямого доступа Codex к Maya.

Программа содержит20 либо50 зависимых операций:1 read, последовательно усиливающиеся filters, select и exact-integer aggregate. Каждый шаг использует предыдущий результат. Здесь это1 Bridge read и19/49 reducers, **не20/50 вызовов Maya RPC**. Thresholds известны заранее; общий результат можно оптимизировать в один filter. Benchmark испытывает finite dependency chain, а не утверждает оптимальность сгенерированного плана.

* **A Existing Bridge RPC: NOT_RUN.** Installed P04 имеет status/inspect/cancel и sealed diagnostic summary, не granular geometry RPC. Companion17557 не был запущен. Адаптер не открывает commandPort и не подменяет A новым callable.
* **B Standard granular MCP fixture:**20/50 отдельных step results,1 read; test-only p02_qa_step, одинаковые approved programs/reducers. Не installed server.
* **B_one_read:** более сильный baseline —1 raw MCP read и те же reducers локально на клиенте. В context возвращается большой исходный результат, промежуточные client values не передаются. У B_one_read и C одинаково1 внешний tool call.
* **C P02:**1 composed execute,1 read,19/49 локальных reducers, compact summary/coverage и opaque details. Отдельный optional details request измерен дополнительно, не спрятан в основном числе calls.

На каждую dataset/mode/chain-length3 samples, mode order чередуется. В сумме36 финальных comparisons; все результаты совпали с independently computed source integer oracle. Compare native snapshots и duplicate-key negative tests проверяются отдельно. Три repeats недостаточны для статистической general performance claim.

## Recorded native stress geometry

24 mesh instances,12244 polygons,13300 points. Все координаты присутствуют в исходном tool data, а не заменены mock counts. Source SHA: `e01b17f79f9baf3bd4737706069209336e6d6cb18a6c74e46d4285d41df8269b`.

| Mode | Steps | tool-output BPE tokens | replay text context tokens | median ms |
|---|---:|---:|---:|---:|
| B | 20 | 4672784 | 4675415 | 811.168 |
| B_one_read | 20 | 273478 | 274409 | 60.216 |
| C | 20 | 217–223 | 1850–1856 | 436.514 |
| B | 50 | 9215331 | 9220770 | 1639.505 |
| B_one_read | 50 | 273478 | 275459 | 56.655 |
| C | 50 | 220–223 | 3833–3836 | 803.114 |

Даже против B_one_read, где также1 внешний вызов, C возвращает217–223 BPE tokens вместо273478. Это подтверждает уменьшение **видимого текстового payload на данном fixture**, а не только числа calls. Narrow optional detail page требует до152 дополнительных tokens и сохраняет exact path/polygon/error values. Полный first-row geometry доступен и сравнивается побайтово/canonical-value в native detail checks.

C быстрее granular B в этом запуске, но медленнее B_one_read. Последний не сериализует/аудирует каждое промежуточное client value, тогда как Engine сохраняет isolation/audit/detail guarantees. Нет основания объявлять общее ускорение FORGE, модели или производства.

## Synthetic fixture

128 records с48 реальными coordinate triplets на record, controlled errors и thresholds. Синтетические координаты явно помечены, не выдаются за измерение production scene.

| Mode | Steps | tool-output BPE tokens | replay text context tokens | median ms |
|---|---:|---:|---:|---:|
| B | 20 | 1489152 | 1497461 | 277.238 |
| B_one_read | 20 | 85527 | 86770 | 22.556 |
| C | 20 | 212–216 | 1845–1849 | 147.899 |
| B | 50 | 3504147 | 3523541 | 663.190 |
| B_one_read | 50 | 85527 | 87820 | 23.697 |
| C | 50 | 211–214 | 3824–3827 | 341.977 |

## Контекст модели: измеренное и неизвестное

`tool_output_tokens` — сумма exact o200k_base encodings возвращённых TextContent. `replay_context_text_tokens` — точная BPE длина сохранённого canonical JSON transcript, включающего system/user goal, requested plan, фактические advertised tool definitions, assistant tool arguments и tool outputs. Все transcript JSON.gz сохранены; токенизация исключена из latency timer. Это детерминированный **offline text replay**, не API input_tokens и не фактический hidden context Codex.

По [OpenAI Docs](https://developers.openai.com/api/docs/guides/token-counting), API count учитывает request framing; локальный plain-text tokenizer не измеряет его автоматически. Actual Codex context/API framing, caching, reasoning tokens и client tool-output truncation policy здесь **NOT_MEASURED**. Model API calls=0; credentials/inference не использовались. Цифры B, достигающие миллионов токенов, не означают, что Codex реально получил такой context: payload мог бы превысить доступное окно/подвергнуться client truncation. Размеры actual Codex window не предполагаются.

В отличие от P01 теперь измерено сокращение text-token payload, включая случай одинакового числа внешних calls. Но полное требование real A/B/C **model-context** benchmark остаётся незакрытым до появления допустимого read RPC и контролируемого model harness. В raw samples actual_codex_context_tokens=null, A=NOT_RUN; эти поля не заменены оценками.

## Ошибки, точность и полнота

На native fixture plane0 имеет100 unmapped faces. Оба threshold chains исключают этот mesh из selected rows; coverage всё равно содержит UNMAPPED_FACES100. NOT_CHECKED overlap остаётся видимым: status=PARTIAL, checks_complete=false. Repeated reads/compare не удваивают100. Synthetic source также сохраняет3 unmapped faces после исключения проблемного record. Details не очищают общий ledger.

Summary count/sum/min/max совпадают с независимым фильтрованием исходных integer values во всех36 финальных samples. Основной response не содержит geometry arrays; исходные значения доступны в session-bound details и полном audit CAS. При лимите response/retained/ledger — error whole request, не обрезанный PASS. Exact-integer policy отдельно проверена выше2**53.

Native readback fingerprint включает points, connectivity, normals, UV coordinates/assignments всех sets, world matrices/UUID, assignments/file-node observations, node names, selection/time/modified. Before/after совпали на real-copy и stress-fixture; source/copy файла также неизменны. SHA исходной сцены: `b43af8e1b3a7b15b80a2d614b3c2475514b77052e6d703bddd83d06406bd8d56`. Это не proof всех plug-in attrs или художественной пригодности.

## Authoritative evidence

* `synthetic-final/benchmark.json` +18 gzip transcripts +audit CAS.
* `native-benchmark-final/benchmark.json` +18 gzip transcripts +audit CAS.
* `native-final-with-compare/native-receipt.json`, host-receipt.json и source snapshots; native snapshot SHA совпадает с benchmark input.
* `rpc-final/receipt.json`: 10 проверок unchanged P04 Service/Companion на isolated port; fake ledger/runner; production endpoint NOT_CONTACTED.
* `regression-final.log`: inherited/P01/P02 suite; отдельные OS containment и source archive checks входят в delivery receipts.
* `installed-research.json`, tokenizer-identity.json, source-receipt.json и checksums.json.

Полные local logs сохранены вне model context. В package не включены scene copy, Maya profile/temp или pairing credentials. Предварительные exploratory runs сохранены локально отдельно от final evidence. Основные ограничения и rollback описаны в CONNECT-ROLLBACK.md.
