# NATIVE-EXP-01 — Test Matrix

## Три уровня доказательств (не смешивать)

| Уровень | Где | Maya | Разрешение | Ярлык evidence |
|---|---|---|---|---|
| **T1 — unit/integration без Maya** | `tests/test_toolvault_maya_native_launcher.py`. CI Linux + Windows через `workflow_dispatch` на ветке EXP-01 | Нет. Child запускается системным Python вместо `mayapy` | Входит в задачу реализации | SYNTHETIC_TESTED / WINDOWS_TESTED |
| **T2 — Windows process proof** | Тот же модуль на Windows CI: Job Object, `SO_EXCLUSIVEADDRUSE`, таблица TCP, Unicode-пути | Нет | Входит в задачу реализации | WINDOWS_TESTED |
| **T3 — Maya 2026 runtime (G4)** | `tools/maya_native/G4-RUNBOOK.md` + `run_isolated_maya.ps1` на ПК Влада, изолированный профиль | **Да** | **Отдельное разрешение Friday**. Не входит в реализацию | MAYA_RUNTIME_TESTED |

**Правила T1/T2 (совместимость с гейтом W3.2 на `705020b`)**
- Тесты **не пропускаются** ни на одной ОС. OS-зависимые проверки ветвятся внутри теста: на Linux проверяется, что `jobguard` честно сообщает `unsupported`, на Windows — реальный эффект. Оба случая — PASS.
- Без Maya, сети вне loopback и реальной библиотеки.
- Store только синтетический: `GenerationStore.create()` + `ingest(synthetic_batch())` во временной папке.
- Каждый тест убирает за собой child, порт, Job, временные файлы. Остатки считаются FAIL (`assert_no_live_threads`, проверка `poll()`, порт не слушается).
- Неудача в одном тесте не должна оставить процесс: регистрировать cleanup **до** spawn.

**Изолированный профиль T3**
- `MAYA_APP_DIR=<temp>\TV-EXP01-Профиль ünï`;
- `MAYA_MODULE_PATH=<repo>\maya_module`;
- `MAYA_SKIP_USERSETUP_PY=1` (наличие флага в 2026 — проверить);
- `TOOLVAULT_NATIVE_*` указывают на синтетический store, созданный runbook-ом;
- Maya запускается с `-noAutoloadPlugins`.

Перед T3 и после него снимается манифест (имя, размер, mtime, SHA-256) пользовательских каталогов `Documents\maya\2026\prefs\shelves`, `…\scripts\userSetup.py` и `MAYA_APP_DIR` по умолчанию. Требуется **равенство** манифестов. Это только чтение метаданных; разрешение даётся вместе с G4.

-------------------

## Матрица

Обозначения: ✅ ожидаемый результат; ⛔ запрещённый результат.

| ID | Сценарий (требование Friday) | T1 | T2 | T3 | Ожидаемо |
|---|---|---|---|---|---|
| N-1 | **Normal launch** | Fake opener получает `http://127.0.0.1:<port>/`; health 200; `/` = байты `registry.html` | + Job назначен, владелец сокета = child | Клик по shelf → системный браузер показывает Graphite Library на синтетическом store; скриншот + журнал | ✅ READY; ⛔ `localhost`, фиксированный порт |
| N-2 | **Server unavailable**: (a) store не настроен, (b) store повреждён/отсутствует → 503, (c) child падает до READY, (d) нет READY за 10 s | (a) NOT_CONFIGURED без spawn; (b) REGISTRY_UNAVAILABLE; (c) START_FAILED; (d) READY_TIMEOUT через fake child | (c)/(d) с реальным процессом, child убит | (a)/(b) в Maya: текстовое сообщение | ✅ понятное сообщение, браузер **не** открыт, процессов не осталось; ⛔ fake success, fallback на fixture |
| N-3 | **Port collision / foreign listener**: (a) чужой listener на 8765; (b) fake child печатает READY с портом чужого HTTP-сервера, отвечающего идентичным health JSON; (c) неверный nonce/pid; (d) второй listener на том же порту (co-bind) | (a) не мешает (порт 0); (b) FOREIGN_LISTENER/IDENTITY_MISMATCH; (c) IDENTITY_MISMATCH | (d) на Windows с D-3: второй bind отклонён ОС; без D-3: обнаружен владельцем → FOREIGN_LISTENER | (a) запустить посторонний сервер на 8765, клик → ToolVault открывается на своём порту | ✅ браузер открывается только на проверенный child; ⛔ открытие чужого сервиса |
| N-4 | **Repeated shelf click** (10 кликов подряд; клики во время STARTING) | Один spawn; `BUSY` во время запуска; `FOCUSED` после; 1 scriptJob | Число процессов `mayapy` = 1 | 10 кликов: 1 child, число scriptJob не растёт (`cmds.scriptJob(listJobs=True)` до/после) | ⛔ второй сервер, накопление callback-ов |
| N-5 | **Browser already opened** | После READY `focus_catalog()` → тот же URL, debounce 1,5 s | — | Вкладка открыта; повторный клик открывает тот же URL (новая вкладка допустима, фиксируется) | ✅ тот же сервер/порт |
| N-6 | **Maya close / restart**: (a) нормальное закрытие; (b) аварийное (kill maya.exe); (c) повторный запуск | (a) `close_catalog()` → child завершён, порт свободен; (b) EOF stdin у fake-родителя → child выходит ≤ 5 s | (b) убить родителя → Job убивает child | (a) Quit → нет `mayapy` с server_entry; (b) Task Manager kill → child исчез; (c) новый клик работает, другой порт | ⛔ осиротевший сервер |
| N-7 | **Unicode Windows paths**: root, store, `MAYA_APP_DIR`, TEMP с кириллицей, пробелами, апострофом | Spawn с Unicode argv, READY, health | Реальные Windows-пути | Профиль `TV-EXP01-Профиль ünï` | ✅ без искажений; ⛔ ошибки кодировки |
| N-8 | **Offline operation** | Сокеты к не-loopback адресам запрещены (`socket.create_connection` патчится и падает); launcher ни разу их не вызывает; child не делает DNS-запросов | — | Без сети (только если пользователь сам согласится отключить адаптер; иначе NOT RUN) | ✅ всё работает; ⛔ внешние запросы |
| N-9 | **No `userSetup.py` modification** | Статически: нет записи файлов вне temp; adapter не открывает файлы на запись | — | Манифесты пользовательских каталогов до/после равны; модуль подключён только через `MAYA_MODULE_PATH` | ⛔ любые изменения prefs/shelves/userSetup пользователя |
| N-10 | **No arbitrary script execution** | S-1 (AST): запрещённые вызовы отсутствуют; shelf-команда — константа; adapter не импортирует backend/core | — | В store синтетическое «вредное» имя (`"; import os; os.system('calc')`, `<script>`) — отображается как текст, ничего не исполняется | ⛔ eval/exec/runpy, shell=True, mel.eval |
| S-2 | Мутации и новые endpoints | POST/PUT/PATCH/DELETE/OPTIONS → 405 (существующие тесты не меняются, проверка повторяется на child-е) | — | — | ✅ 405 |
| S-3 | Утечка путей в сообщения | Тексты `LaunchResult.message` не содержат путей root/store, store-id, revision | — | Скрин сообщений | ✅ |
| S-4 | Окружение child-а | `PYTHONPATH`/`PYTHONSTARTUP`/`MAYA_*` в окружении родителя не влияют на child (`-I`, минимальный env) | — | — | ✅ |
| S-5 | Константы | `EXPECTED_CSP == read_api.CSP`; маркер READY стабилен; `registry.html` из pinned root | — | — | ✅ |
| C-1 | Cleanup при ошибке теста | Принудительный FAIL в середине теста → child всё равно убит | — | — | ✅ |
| R-1 | Регрессия существующего | Полный fast-набор W3.2 (`suite`, `fixtures`, `http`, JS) на Linux и Windows: прежние тесты **не изменены** и PASS; новые тесты в `additions` | ✅ | — | Attempt 1 учитывается; B10 FAIL сохраняется и **не** перезапускается |

-------------------

## Критерии приёмки EXP-01

**Реализация (T1 + T2):**
- все строки T1/T2 PASS на Linux и Windows в одном прогоне attempt 1;
- прежние тесты не изменены;
- write-set соблюдён.

**Runtime-приёмка (T3, после разрешения G4):** N-1…N-10 с видео/скриншотами, журналом и версиями (Maya build, `mayapy --version`, браузер), плюс равенство манифестов пользовательских каталогов.

**Без T3 нельзя заявлять:** «работает в Maya 2026», MAYA_RUNTIME_TESTED, совместимость с `mayapy`.

**STOP FOR FRIDAY REVIEW.**
