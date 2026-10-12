# NATIVE-EXP-01 — Local Security Contract

**Принцип:** любой сервис на `127.0.0.1` — **не доверенный**, пока launcher не доказал, что это его собственный дочерний ToolVault-процесс из pinned root. Без доказательства браузер не открывается.

-------------------

## 1. Модель угроз

| ID | Угроза | В рамках EXP-01 |
|---|---|---|
| T-1 | Посторонний процесс (другое приложение, старый ToolVault, dev-сервер) слушает «ожидаемый» порт и выдаёт себя за ToolVault | **Да** |
| T-2 | Подмена ответа health (тот же JSON `{"status":"ok","api_version":"0.1",…}`): у API **нет** идентификатора сервера | **Да** |
| T-3 | Co-bind на Windows: `HTTPServer.allow_reuse_address = 1` ставит `SO_REUSEADDR`, и второй сокет может занять тот же порт | **Да** |
| T-4 | DNS-rebinding / чужой origin обращается к серверу из браузера | Да (уже закрыто проверкой `Host`/`Origin` в `read_api.py:129-140`) |
| T-5 | Shelf-команда импортирует или исполняет содержимое пользовательской библиотеки | **Да** — запрещено конструктивно |
| T-6 | Утечка путей, ID, содержимого в сообщения Maya или журналы | Да |
| T-7 | Осиротевший сервер после падения Maya | Да |
| T-8 | Вредоносный код с правами того же пользователя Windows | **Вне scope**: такой код и так может читать store и подменять файлы. Отметка остаточного риска, не защита |
| T-9 | Сетевой доступ извне (LAN) | Вне scope по построению: bind только `127.0.0.1` (`read_api.py:337`) |

-------------------

## 2. Что считается «серверной идентичностью»

API не меняется, поэтому идентичность доказывается **владением процессом**, а не ответом сервера. Сервер признаётся «нашим», только если выполнены **все** условия:

1. **Происхождение процесса.** Launcher сам запустил child: известен handle, PID и Job. argv фиксированной формы указывает на `server_entry.py` внутри проверенного pinned root. Child не завершился (`poll() is None`).
2. **READY-рукопожатие.** Первая строка stdout child-а (приватный pipe):
   ```
   TOOLVAULT-NATIVE-READY {"v":1,"nonce":<32 hex>,"pid":<int>,"port":<int>,"api":"0.1"}
   ```
   - Требуется: `nonce` равен переданному через stdin; `pid == child.pid`; `1024 ≤ port ≤ 65535`; `api == "0.1"`.
   - JSON строгий: без дублей ключей и лишних полей, длина строки ≤ 512 байт, время ≤ 10 s.
3. **Владелец listener-сокета.** Таблица TCP ОС для `127.0.0.1:<port>` в состоянии LISTEN содержит **ровно одну** запись, и её PID = `child.pid`.
   - Windows: `GetExtendedTcpTable(TCP_TABLE_OWNER_PID_LISTENER)` через `ctypes`.
   - Linux (для CI): `/proc/net/tcp` + inode сокетов из `/proc/<pid>/fd`.
   - Любой другой PID на этом порту, на `0.0.0.0` или `::` с тем же портом → `FOREIGN_LISTENER`.
4. **Health-контракт.** Прямой `http.client.HTTPConnection("127.0.0.1", port, timeout=2)` без прокси, `GET /api/v1/health`.
   - Требуется: 200; тело — ровно ключи `status="ok"`, `api_version="0.1"`, `catalog_revision` (строка).
   - Заголовки: `Server` начинается с `ToolVault/0.1`; `Content-Security-Policy` побайтно равен константе launcher-а `EXPECTED_CSP`; тест T1 сверяет её с `read_api.CSP`, Maya-процесс `read_api` не импортирует; `X-Frame-Options: DENY`; `Cache-Control: no-store`; `X-Content-Type-Options: nosniff`.
   - 503 `catalog_unavailable` → `REGISTRY_UNAVAILABLE`, иное → `UNHEALTHY`.
5. **Static fingerprint.** `GET /` возвращает байты, SHA-256 которых равен SHA-256 `<root>/toolvault/ui/registry.html`, прочитанного launcher-ом с диска.

Условия 4–5 сами по себе не доказательство: их можно подделать. Это проверка согласованности поверх 1–3. Решающими являются 1–3.

-------------------

## 3. Порядок проверки и fail-closed

```text
config valid ─▶ spawn(child, Job) ─▶ nonce→stdin ─▶ READY (≤10 s) ─▶ owner(port)==child.pid (единственный)
            ─▶ health OK ─▶ static fingerprint OK ─▶ webbrowser.open(url)
любая ошибка ─▶ stop child (terminate→5 s→kill) ─▶ статус ошибки ─▶ браузер НЕ открывается
```

При `focus_catalog()` перед повторным открытием URL повторяются шаги «child жив» → owner → health.

-------------------

## 4. Origin, порт, URL

| Параметр | Правило |
|---|---|
| Хост | Только литерал `127.0.0.1`. Никогда `localhost` (резолвинг/IPv6/hosts) |
| Порт | Только тот, что child сообщил в READY и что подтвердила таблица TCP. Порт 0 при bind; фиксированный порт не используется |
| URL | `f"http://127.0.0.1:{port}/"`, где `port` — проверенный `int`. Пути, query, fragment из данных не берутся |
| Origin в браузере | `http://127.0.0.1:<port>`; сервер уже требует `Host ∈ {127.0.0.1:port, localhost:port}` и такой же `Origin` |
| Подключение к уже запущенному серверу | **Запрещено** в EXP-01, даже если он «похож» на ToolVault |

-------------------

## 5. Hardening bind (решение D-3)

`server_entry.py` в **дочернем** процессе, до `make_server`:
- `http.server.ThreadingHTTPServer.allow_reuse_address = False`;
- на Windows — `server_bind` с `SO_EXCLUSIVEADDRUSE` перед `bind`.

Это закрывает T-3 превентивно, без изменения `read_api.py`. Проверка владельца в §2.3 закрывает T-3 детективно. Если Friday не разрешает D-3, остаётся только детективная защита, и это фиксируется как остаточный риск.

-------------------

## 6. Запрет исполнения содержимого

- Shelf-команда — константа в `shelf_ToolVault.mel`: `python("import toolvault.maya_native.maya_shelf as s; s.open_catalog()")`. Пользовательский ввод и данные каталога в неё не подставляются.
- Модули `toolvault.maya_native.*` **не используют**:
  - `eval`, `exec`, `compile`, `runpy`, `importlib.import_module` с вычисляемым именем, `__import__`;
  - `os.system`, `subprocess(..., shell=True)`, `os.startfile` (кроме пути через `webbrowser`);
  - `maya.mel.eval`;
  - `pickle`, `marshal`.

  Проверяется статическим тестом по AST (TEST-MATRIX S-1).
- Maya-процесс не импортирует `toolvault.backend` / `toolvault.core`. Child исполняет только `server_entry.py` и код ToolVault из pinned root.
- Сервер работает в registry-режиме: исходники кандидатов не читаются (`read_api.py:203`). Мутаций и тела запроса нет (`read_api.py:142-147, 328-335`). **Новых endpoints нет.**
- Пользовательская библиотека: launcher её не сканирует и не открывает. Store — только синтетический, в изолированном профиле.

-------------------

## 7. Окружение child-а и утечки

- `-I -B -X utf8`: игнорируются `PYTHON*`, user site и запись байткода; кодировка UTF-8 задана явно.
- Окружение минимальное: `SystemRoot`, `TEMP`/`TMP` (те же, что у Maya, иначе `GenerationStore` отклонит store), `PATH`, `COMSPEC` по необходимости. `MAYA_*`, `PYTHON*`, токены и прокси не передаются.
- Сообщения в Maya — фиксированные строки из ARCHITECTURE §5. Пути, store-id, revision, stderr child-а в UI не выводятся.
- Журнал launcher-а (Script Editor) содержит статус, PID и порт, без путей. Stderr child-а — в ограниченный буфер, выводится только по явному debug-флагу и с заменой путей на `<root>`/`<store>`.

-------------------

## 8. Остаточные риски (принимаются явно)

| ID | Риск | Почему допустимо в EXP-01 |
|---|---|---|
| R-1 | Same-user вредоносный код (T-8) | Вне модели угроз; защита потребовала бы изоляции на уровне ОС |
| R-2 | Внешний браузер — чужой процесс: расширения браузера видят страницу | Страница только read-only; секретов в ней нет |
| R-3 | Окно между проверкой владельца и открытием браузера | Child держит эксклюзивный сокет (D-3); listener не меняется, пока child жив |
| R-4 | Без D-3 на Windows возможен co-bind (T-3) | Детектируется §2.3 только в момент проверки |

**STOP FOR FRIDAY REVIEW.**
