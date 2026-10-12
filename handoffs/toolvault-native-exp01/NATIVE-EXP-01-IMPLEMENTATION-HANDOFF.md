# NATIVE-EXP-01 — Implementation Handoff (proposal for Friday)

**Статус:** ПРЕДЛОЖЕНИЕ. Реализация **не разрешена**, пока Friday не выпустит отдельную задачу. Maya runtime (T3/G4) — ещё одно отдельное разрешение после реализации.

-------------------

## 1. CONTEXT

| | |
|---|---|
| Repo | `VladChok/maya-toolkit` |
| **Baseline** | **`705020b2f090e4579eaa608542538298a654b1e5`** (product tree `df09aca9…`) |
| Ветка | `codex/toolvault-native-exp01` (создать от baseline) |
| Отчёт | `review/toolvault-native-exp01-report` |
| Дизайн | `review/toolvault-native-exp01-design` → `handoffs/toolvault-native-exp01/` (5 документов) |
| Research | Searcher zip `sha256 3a181dcacacb1befb1231f0c2b0716371b539cb1c6add6441ecb71d5a326ec7b` (не в Git; TAKE=0) |

## 2. SCOPE — разрешённый write-set (только новые файлы)

| Путь | Содержание |
|---|---|
| `toolvault/maya_native/__init__.py` | Пустой; версия `EXP01_CONTRACT = 1` |
| `toolvault/maya_native/launcher.py` | `LauncherConfig`, `LaunchStatus`, `LaunchResult`, `NativeLauncherAdapter` (ARCHITECTURE §3–5). Только stdlib |
| `toolvault/maya_native/identity.py` | READY parser, `listener_owner(port)` (Windows `GetExtendedTcpTable`, Linux `/proc`), `probe_health`, `static_fingerprint`, `EXPECTED_CSP` |
| `toolvault/maya_native/jobguard.py` | Windows Job Object (`KILL_ON_JOB_CLOSE`); на других ОС — `unsupported` |
| `toolvault/maya_native/server_entry.py` | Child-обёртка: путь к root из `__file__`, D-3 hardening, `make_server(0, provider="registry", …)`, READY, watchdog по EOF stdin |
| `toolvault/maya_native/maya_shelf.py` | Тонкий Maya-слой: `open_catalog/focus_catalog/close_catalog`, сообщения, одна регистрация `quitApplication` |
| `maya_module/ToolVaultNative.mod` | `+ MAYA_VERSION:2026 PLATFORM:win64 ToolVaultNative 0.1 .` с относительными путями, `PYTHONPATH +:= ..`, `MAYA_SHELF_PATH +:= shelves`. Синтаксис и относительные пути — NOT PROVEN до G4 |
| `maya_module/shelves/shelf_ToolVault.mel` | Одна кнопка; команда-константа; иконка — стандартная Maya или текстовая метка (без сторонних ассетов) |
| `tests/test_toolvault_maya_native_launcher.py` | T1/T2 из TEST-MATRIX; без SKIP на любой ОС |
| `tools/maya_native/run_isolated_maya.ps1` | Запуск изолированного профиля для G4. **В реализации не исполнять** |
| `tools/maya_native/G4-RUNBOOK.md` | Пошаговый план T3, манифесты до/после, что записывать |

**Запрещено менять:**
- `toolvault/backend/*`, `toolvault/core/*`, `toolvault/ui/*`, `toolvault/fixtures/*`;
- `tools/ci/*`, `.github/workflows/*`, любые существующие `tests/*`, `contracts/*`, `docs/roles/*`, `README.md`;
- C.4-ветки, A0, B10, `main`, PR #2.

Донорский код (akScriptLauncher, Studio Library, plugget, spShelf и др.) не копировать и не импортировать. Из research допустимы только идеи (pattern-only).

## 3. NON-GOALS

- `workspaceControl`/PySide6-док (M2) и `QWebEngineView` (M3).
- Установка, активация, обновление, удаление инструментов. `.mod` пользователю не ставится.
- Запуск Python/MEL из каталога; новые HTTP-маршруты; изменение DTO.
- Fixture-режим и подключение к уже запущенному серверу.
- Включение новых тестов в required inventory: отдельная задача после сведения с C.4.
- Запуск Maya.

## 4. Ключевые требования к реализации

1. **Только stdlib** в Maya-процессе. Без PySide6, сторонних пакетов, `psutil`.
2. Порядок проверок — строго SECURITY-CONTRACT §3, fail-closed. Браузер открывается только после всех пяти условий.
3. **`-I` в child:** `server_entry.py` сам добавляет pinned root в `sys.path[0]`, потому что при `-I` каталог скрипта в путь не попадает. TEMP/TMP child-а совпадают с родительскими.
4. Cleanup регистрируется **до** spawn. Stderr child-а читает ограниченный поток (≤ 64 KiB), который закрывается вместе с pipe.
5. Тексты сообщений фиксированы (ARCHITECTURE §5), без путей и ID.
6. Внедрение зависимостей для тестов: `spawn`, `opener`, `clock`, `probe` подменяются fake-ами. Child в T1 запускается через `sys.executable` (переопределение интерпретатора разрешено **только** в тестовом конструкторе, не через env).
7. Внешний браузер в тестах **не** запускается: `opener` — fake, фиксирующий URL.

## 5. OUTPUT (отчёт исполнителя)

- SHA реализации, diff stat; подтверждение, что изменены только файлы из §2.
- Результаты T1/T2 по строкам матрицы.
- CI attempt 1 на Linux и Windows (через `gh workflow run toolvault-ci.yml --ref codex/toolvault-native-exp01`): полный fast-набор W3.2 PASS, новые тесты в `additions`.
- Любой провал B10 сохраняется; затем новый полный прогон, rerun не используется.
- Список NOT PROVEN: всё, что относится к Maya 2026 и `mayapy`.

## 6. TEST (команды)

```text
python -B -m unittest tests.test_toolvault_maya_native_launcher -v        # Linux и Windows; 0 SKIP
python -B tools/ci/toolvault_ci_gate.py suite --platform <os> --out ...   # прежняя W3.2-политика PASS
python -B tools/ci/toolvault_ci_gate.py fixtures/http --out ...           # без изменений
node --test tests/js/registry-ui-adapter/*.test.mjs                      # 46/46
```

## 7. STOP-условия для исполнителя

STOP и вопрос Friday, если:
- нужна правка любого файла вне §2;
- нужна правка `read_api.py`, если D-3 не одобрен;
- нужен новый endpoint;
- нужен запуск Maya или `mayapy`;
- тест на какой-то ОС можно сделать только через SKIP;
- `GetExtendedTcpTable` или Job Object недоступны на GitHub Windows runner;
- появляется желание подключиться к уже работающему серверу или выбрать фиксированный порт.

## 8. Последовательность gate-ов

| Gate | Что | Кто | Разрешение |
|---|---|---|---|
| G2 (этот документ) | Дизайн, baseline, write-set | Architect | Friday review — **сейчас** |
| I-1 | Реализация §2, T1/T2, CI | Worker/Architect | Отдельная задача Friday |
| A-1 | Независимое ревью реализации | CODEX | После I-1 |
| G4 / T3 | Maya 2026 в изолированном профиле, N-1…N-10 | Verifier на ПК Влада | Отдельное разрешение (Maya runtime) |
| M2/M3 | Док / встроенный web | — | Отдельные research и gate-ы |

-------------------

## 9. Ответ Friday (кратко)

`BASELINE` `705020b` (product `df09aca9`) | `GOAL` shelf → внешний браузер → launcher-owned read-only сервер | `CLASS` D + E | `PROVEN` один и тот же product tree в W2/W3/C.4; backend проходит тесты на CPython 3.11 (Linux, синтетика); bind и проверки Host/Origin — по исходникам | `NOT PROVEN` Maya 2026, `mayapy`, `.mod`/`MAYA_SHELF_PATH`, внешний браузер из Maya, Job Object/TCP-owner на runner-е | `DECISION` D-1…D-6 | `NEXT` разрешение на I-1 | **STOP**.
