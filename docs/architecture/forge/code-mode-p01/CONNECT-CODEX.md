# Подключение P01 к Codex

Статус: EXPERIMENTAL / PRODUCTION HOLD. Эта инструкция включает mock/recorded-data MCP; **не** подключает рабочую Maya. Для инструкции использованы OpenAI Docs: [локальный MCP и config.toml](https://learn.chatgpt.com/docs/extend/mcp?surface=cli). Stdio framing сверено с [MCP transport specification](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports), tool calls — с [MCP tools](https://modelcontextprotocol.io/specification/2025-06-18/server/tools).

## Локальный smoke

Нужен обычный CPython3.10+; core/mock/stdio используют только stdlib. Maya dependencies в CPython не импортируются. Сначала распакуйте source ZIP в отдельный каталог либо примените patch к указанной базе. `scripts` должен быть в PYTHONPATH.

```powershell
$env:PYTHONPATH = 'C:\ABSOLUTE\P01\scripts'
& 'C:\ABSOLUTE\python.exe' -B -m maya_toolkit.code_mode.mcp_server --audit 'C:\ABSOLUTE\new-audit.jsonl'
```

Audit файл должен быть новым; сервер не перезаписывает существующий журнал. При перезапуске укажите новое имя. В stdout идут только JSON-RPC строки; технический журнал находится отдельно. Никакие пакеты в Maya устанавливать не нужно.

Пример записи для локального Codex `config.toml` (подставить реальные абсолютные пути):

```toml
[mcp_servers.forge_p01]
command = 'C:\ABSOLUTE\python.exe'
args = ['-B', '-m', 'maya_toolkit.code_mode.mcp_server', '--audit', 'C:\ABSOLUTE\new-audit.jsonl']
tool_timeout_sec = 30

[mcp_servers.forge_p01.env]
PYTHONPATH = 'C:\ABSOLUTE\P01\scripts'
```

Конфигурация не внесена в пользовательский профиль автоматически. Restart требует нового audit path. Это ограничение P01; audit rotation/retention относится к будущей эксплуатации.

## Последовательность вызовов

1. `forge_search({"query":"uv"})`.
2. `forge_describe({"name":"uv.metrics"})` и при необходимости `uv.sets`.
3. `forge_execute` с программой ниже.

```json
{"program":{"version":1,"steps":[{"id":"sets","op":"uv.sets"},{"id":"metrics","op":"uv.metrics"}],"returns":{"uv":["sets","metrics"]}}}
```

Scene использует `scene.nodes`, `scene.topology` и return key `scene`. Material использует `material.assignments`, `texture.status` и key `material`. Имена шагов произвольны в рамках ASCII identifier; порядок двух ссылок в returns соответствует контракту. В одном запросе допустимы все три группы. Нельзя передавать код, путь к сцене, PY/MEL ToolVault entrypoint или имя Maya command.

Для воспроизведения результатов Maya через stdio добавить operator CLI argument `--snapshot C:\ABSOLUTE\operations.json`. Это recorded-data replay; текущая сцена не читается. Snapshot выбирается оператором при запуске и не может быть изменён MCP-запросом. Mock mode по умолчанию также не является live Maya.

## Реальная сцена, отдельный QA-процесс

Только из source checkout, ordinary Python; output должен быть новым. Launcher сверяет mayapy SHA, копирует выбранную сцену, создаёт пустые profile/local/temp/workspace и запускает один mayapy под P04 Tree. Поддерживаются локальные MA/MB. Script nodes отключены, references не загружаются. Инспекция native plugins и sealed portable artifact acceptance не заменяется этим QA.

```powershell
& 'C:\ABSOLUTE\python.exe' -B tools\code_mode_qa.py `
  --mayapy 'E:\apps\Maya_2026\Maya2026\bin\mayapy.exe' `
  --mayapy-sha256 26379ed42b138fd9d82d8f0176930a8f2c28db4b8bf8b5ee5f6dd0e57750ba0c `
  --scene 'C:\ABSOLUTE\explicit-reviewed-scene.mb' `
  --output 'C:\ABSOLUTE\new-qa-directory' --repeats 30 --fixture-tests --wire-benchmark
```

`--fixture-tests` сначала создаёт собственный plane/material/texture/instance fixture внутри этого одноразового процесса, проверяет независимые ожидаемые значения, затем открывает файловую копию выбранной сцены. Сохранение изменений сцены не выполняется.

`--wire-benchmark` дополнительно измеряет B/C через реальные stdin/stdout pipes этого отдельного mayapy; stdout Maya перенаправлен в native-process.log. Все Maya reads выполняются главным потоком standalone. Это QA transport, не установленный live Bridge и не автоматически зарегистрированный Codex endpoint.

## Подключение existing Bridge после review

`Executor(existing_readonly_bridge_callable, audit)` и `Gateway(executor)` — точки injection. Callable допускает только шесть op IDs и пустые аргументы. Maya host должен вызвать `MayaBridge(trusted_asset_root)` **через свой существующий dispatcher основного потока**, сохраняя authentication, state generation, job/receipt и queue ownership. Предложение: зарегистрированный read-only phase в FORGE `Host.run/worker.execute`; MCP gateway остаётся внешним фасадом, не новым DCC transport.

P01 не содержит автоматически включаемой live registration, socket proxy или bridge discovery по произвольным портам. Codex↔live-Maya end-to-end здесь NOT_RUN. Production rollout требует review конкретного установленного Bridge API, per-request cancellation/epoch rules и безопасного hard timeout вне рабочего Maya процесса.
