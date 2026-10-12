# NATIVE-EXP-01 — Architecture

**Класс:** D (новое исполнение: Maya запускает локальный процесс) + E (совместимость с Maya 2026 не доказана).
**Статус:** DESIGN ONLY / TAKE=0.
**Baseline:** `705020b` (см. PINNED-BASELINE).
**Входы:** research-пакет Сёрчера (zip `3a181dca…`; отчёты 03, 05, 06), исходники ToolVault @ `705020b`. Донорский код не импортируется и не копируется.

-------------------

## 1. Цель и границы

**Цель.** Обычная shelf-кнопка Maya 2026 открывает **существующий** ToolVault Graphite Registry Browser (`registry.html`, read-only API C.2) во **внешнем системном браузере**. Он обслуживается локальным read-only сервером, которым владеет и управляет сам launcher.

| Режим | EXP-01 | Условие |
|---|---|---|
| **M1 — Shelf → external browser** | **ВЫБРАН** | Этот документ |
| M2 — нативный PySide6 `workspaceControl` | НЕТ | Отдельный runtime proof (restore/close/GC/objectName) и разрешение |
| M3 — встроенный `QWebEngineView` | НЕТ | Сначала доказать наличие и загрузку QtWebEngine в Maya 2026, затем политика безопасности встроенного движка и разрешение |

**Не цели:**
- установка/обновление/удаление инструментов;
- выполнение Python/MEL из каталога;
- новые endpoints;
- изменение Registry DTO/API, Graphite UI, C.4, B10, `main`, PR #2;
- изменение пользовательской установки Maya, `userSetup.py`, глобальных shelf/prefs;
- донорский код.

-------------------

## 2. Компоненты

```text
 Maya 2026 GUI process (maya.exe)                         │  child process (mayapy.exe -I -B -X utf8)
 ─────────────────────────────────                        │  ─────────────────────────────────────────
 shelf_ToolVault.mel  (fixed command, no user content)    │
   └─ python("import toolvault.maya_native.maya_shelf as s; s.open_catalog()")
 toolvault.maya_native.maya_shelf   ← единственный модуль, импортирующий maya.cmds
   └─ NativeLauncherAdapter (stdlib only, Maya-agnostic, testable)
        ├─ LauncherConfig   (pinned root, interpreter, store root/id; validated)
        ├─ ChildProcess     ── spawn(argv list, no shell) ───────▶ toolvault.maya_native.server_entry
        │                    ◀── stdout: TOOLVAULT-NATIVE-READY {json} ── (wraps read_api.make_server)
        │                    ── stdin kept open (EOF ⇒ child shuts down)
        ├─ ServerIdentity   (READY nonce/pid/port + listener-owner check + health/static fingerprint)
        ├─ JobGuard (Windows Job Object, KILL_ON_JOB_CLOSE)
        └─ BrowserOpener    (webbrowser.open("http://127.0.0.1:<port>/"))
 external system browser ──── GET only ────▶ 127.0.0.1:<port>  (existing read_api, unchanged)
```

| Компонент | Путь (новый) | Импорты | Ответственность |
|---|---|---|---|
| `maya_shelf` | `toolvault/maya_native/maya_shelf.py` | `maya.cmds` + adapter | Тонкий слой: синглтон adapter-а, сообщения в Maya (`inViewMessage`/`warning`), одна регистрация `scriptJob(event=["quitApplication", …])` |
| `NativeLauncherAdapter` | `toolvault/maya_native/launcher.py` | stdlib | Состояния, `open/focus/close`, владение процессом, решения об ошибках |
| `server_entry` | `toolvault/maya_native/server_entry.py` | stdlib + `toolvault.backend.read_api.make_server` | Обёртка дочернего процесса: эксклюзивный bind на порт 0, строка READY, watchdog по EOF stdin. Продуктовый код не меняется |
| `identity` | `toolvault/maya_native/identity.py` | stdlib, `ctypes` (Windows), `/proc` (Linux, для CI) | Разбор READY, проверка владельца listener-сокета, health/static fingerprint |
| `jobguard` | `toolvault/maya_native/jobguard.py` | `ctypes` (Windows) | Job Object; на других ОС явное `unsupported` (без падения) |
| Maya module | `maya_module/ToolVaultNative.mod`, `maya_module/shelves/shelf_ToolVault.mel` | — | Подключается **только** через `MAYA_MODULE_PATH` изолированного профиля |

Adapter не импортирует `toolvault.backend`, `toolvault.core`, PySide6 или содержимое библиотеки. Код ToolVault выполняется только в дочернем процессе и только из pinned root.

-------------------

## 3. Контракт `NativeLauncherAdapter`

```python
class LaunchStatus(enum.Enum):
    READY = "ready"                      # браузер открыт на проверенный сервер
    FOCUSED = "focused"                  # сервер уже READY; URL открыт повторно
    BUSY = "busy"                        # идёт запуск; повторный клик проигнорирован
    CLOSED = "closed"
    NOT_CONFIGURED = "not_configured"    # нет store root/id
    CONFIG_INVALID = "config_invalid"    # путь/ID/интерпретатор/pinned root не прошли проверку
    START_FAILED = "start_failed"        # child завершился до READY
    READY_TIMEOUT = "ready_timeout"      # нет READY за 10 s
    IDENTITY_MISMATCH = "identity_mismatch"  # nonce/pid/порт/fingerprint не совпали
    FOREIGN_LISTENER = "foreign_listener"    # на порту есть listener другого PID
    REGISTRY_UNAVAILABLE = "registry_unavailable"  # health 503 catalog_unavailable
    UNHEALTHY = "unhealthy"              # иной ответ health
    BROWSER_FAILED = "browser_failed"    # webbrowser.open() вернул False / исключение

@dataclass(frozen=True)
class LaunchResult:
    status: LaunchStatus
    url: str | None          # только http://127.0.0.1:<port>/ проверенного child
    message: str             # короткий текст без путей, ID и содержимого библиотеки
    pid: int | None

class NativeLauncherAdapter:
    def __init__(self, config: LauncherConfig, *, spawn=..., opener=..., clock=..., probe=...): ...
    def open_catalog(self) -> LaunchResult
    def focus_catalog(self) -> LaunchResult
    def close_catalog(self) -> LaunchResult
    @property
    def state(self) -> State          # IDLE | STARTING | READY | STOPPING | FAILED
```

**Семантика**

| Вызов | IDLE / FAILED / child мёртв | STARTING | READY | STOPPING |
|---|---|---|---|---|
| `open_catalog()` | Запустить child → проверить идентичность → открыть URL → READY. При ошибке: остановить child, FAILED с конкретным статусом | `BUSY` (без второго процесса) | = `focus_catalog()` | `BUSY` |
| `focus_catalog()` | `open_catalog()` (не «успех» без сервера) | `BUSY` | Повторно проверить health/живость, затем `opener(url)` → `FOCUSED`. Если child умер → FAILED и подсказка «нажмите ещё раз» | `BUSY` |
| `close_catalog()` | `CLOSED` (идемпотентно) | Отменить запуск, остановить child | `terminate()` → ждать 5 s → `kill()`; закрыть pipe-ы и Job → `CLOSED` | `BUSY` |

- Все вызовы идут из главного потока Maya (shelf callback). Блокировка не дольше лимита (READY ≤ 10 s, health ≤ 2 s). Адаптер не создаёт фоновых потоков, кроме ограниченного чтения stderr child-а (кольцевой буфер ≤ 64 KiB), который завершается вместе с pipe.
- Debounce: повторный `open/focus` в пределах 1,5 s после успешного открытия только возвращает `FOCUSED`, без нового `opener()`.
- Внешний браузер **не** принадлежит launcher-у. Закрыть или сфокусировать вкладку нельзя. `focus_catalog()` повторно открывает тот же URL (браузер может создать новую вкладку; это задокументированное ограничение M1).

-------------------

## 4. Жизненный цикл сервера и владение процессом

1. **Конфигурация.** `LauncherConfig.from_env()` читает только:
   - `TOOLVAULT_NATIVE_ROOT` — pinned checkout ToolVault;
   - `TOOLVAULT_NATIVE_STORE_ROOT` и `TOOLVAULT_NATIVE_STORE_ID`.

   В EXP-01 их задаёт изолированный профиль (Maya module env / тестовый лаунчер). Проверки:
   - root содержит ожидаемые файлы, а `registry.html` совпадает с pinned blob;
   - store root — существующий каталог `toolvault-private-*` во временной папке системы (правило `GenerationStore`);
   - store id соответствует `^store-[0-9a-f]{32}$`;
   - интерпретатор = `Path(sys.executable).with_name("mayapy.exe")` и он существует.

   Ничего не ищется на диске само по себе. Fixture-режим в EXP-01 не используется: при отсутствии store результат `NOT_CONFIGURED`, без подмены данными.
2. **Spawn.**
   - Команда: `[mayapy, "-I", "-B", "-X", "utf8", "<root>/toolvault/maya_native/server_entry.py", "--store-root", R, "--store-id", I]`, `shell=False`, `cwd=<root>`.
   - Окружение: минимальное (`SystemRoot`, `TEMP`/`TMP`, `PATH` = системный); `PYTHON*` и `MAYA_*` не передаются.
   - stdin/stdout/stderr = pipe. Windows: `CREATE_NO_WINDOW`; child сразу добавляется в Job Object с `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`.
   - Nonce: 32 hex из `secrets`, передаётся первой строкой stdin (не через argv).
3. **Bind (в child).**
   - `server_entry` до вызова `make_server` выключает `allow_reuse_address` и на Windows ставит `SO_EXCLUSIVEADDRUSE` (монопатч класса сервера только в этом процессе).
   - Затем вызывает `read_api.make_server(0, provider="registry", registry_store=GenerationStore.open(R, I))`. Порт 0 — эфемерный, назначает ОС; фиксированный 8765 не используется, поэтому коллизий с ним нет.
   - Печатает ровно одну строку `TOOLVAULT-NATIVE-READY {"v":1,"nonce":…,"pid":…,"port":…,"api":"0.1"}` и запускает `serve_forever` в отдельном потоке.
   - Главный поток child-а блокируется на чтении stdin; при EOF вызывает `shutdown()` + `server_close()` и завершается с кодом 0.
4. **Readiness и идентичность.** Пять проверок в порядке из SECURITY-CONTRACT §3. Любая неудача — немедленная остановка child-а и соответствующий статус. Браузер в этом случае **не** открывается.
5. **Открытие.** `webbrowser.open("http://127.0.0.1:<port>/", new=2)`. URL собирается только из проверенного целого порта. Не используются `localhost`, query и fragment.
6. **Работа.** Сервер обслуживает только существующие read-only маршруты. Launcher не опрашивает его в фоне.
7. **Остановка.** Явно через `close_catalog()`, по событию Maya `quitApplication` (scriptJob регистрируется один раз и удаляется в `close`), по EOF stdin при любой смерти Maya, по закрытию Job Object при аварии Maya.
8. **Перезапуск Maya.** Новый процесс Maya ничего не наследует: прежний child уже мёртв (EOF/Job), порт другой. Вкладка от прошлой сессии получает сетевую ошибку, которую уже обрабатывает UI. Следующий клик открывает новый сервер.

**Инварианты владения**
- Не больше одного child на процесс Maya.
- Launcher знает PID, pipe и Job своего child-а.
- После `close` порт не слушается, процесс завершён, у adapter-а нет живых потоков и callback-ов.
- Число scriptJob-ов не растёт от числа кликов.

-------------------

## 5. Ошибочные состояния и сообщения пользователю

| Статус | Что видит пользователь в Maya | Действие launcher-а |
|---|---|---|
| NOT_CONFIGURED | «ToolVault: Registry не настроен для этого профиля» | Child не запускается |
| CONFIG_INVALID | «ToolVault: конфигурация отклонена (<поле>)» — без значения | Child не запускается |
| START_FAILED / READY_TIMEOUT | «ToolVault: сервер не запустился» | Kill child; stderr только в журнал launcher-а (без путей в UI) |
| IDENTITY_MISMATCH / FOREIGN_LISTENER | «ToolVault: обнаружен посторонний локальный сервис — открытие отменено» | Kill своего child-а; браузер не открывается |
| REGISTRY_UNAVAILABLE | «ToolVault: Registry недоступен» | Kill child; браузер не открывается (не изображаем успех) |
| BROWSER_FAILED | «ToolVault: не удалось открыть браузер», URL выводится в Script Editor | Сервер остаётся READY |
| BUSY | Без сообщения или «уже запускается» | — |

-------------------

## 6. Что не меняется (non-interference)

Без изменений остаются:
- `toolvault/backend/*`, `toolvault/core/*`, `toolvault/ui/*`, `toolvault/fixtures/*`;
- `tools/ci/*`, `.github/workflows/*`, все существующие `tests/*`;
- `contracts/*`, `docs/roles/*`;
- `main`, PR #2, C.4, A0, B10.

EXP-01 только **добавляет** новые файлы (см. IMPLEMENTATION-HANDOFF §2).

-------------------

## 7. Решения, нужные от Friday

| # | Решение | Рекомендация |
|---|---|---|
| D-1 | Режим EXP-01 | M1 (external browser). M2/M3 — отдельные gate-ы |
| D-2 | Владение сервером | Launcher-owned child на порту 0. Подключение к уже запущенному «чужому» ToolVault-серверу **запрещено** |
| D-3 | Hardening bind в child через монопатч `allow_reuse_address=False` + `SO_EXCLUSIVEADDRUSE` (без правки `read_api.py`) | Разрешить. Альтернатива — отдельная задача на изменение продукта |
| D-4 | Стабильный порт (закладки) | Нет в EXP-01. Порт 0 надёжнее; стабильный порт потребует доказуемой идентичности сервера, а её API сейчас не даёт |
| D-5 | Provider | Только `registry` над синтетическим store изолированного профиля. Fixture-режим не используется |
| D-6 | Подключение к Maya | `.mod` + `MAYA_SHELF_PATH` в изолированном профиле. Без `userSetup.py` и записи в пользовательские shelf-ы |

**STOP FOR FRIDAY REVIEW.**
