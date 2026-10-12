# NATIVE-EXP-01 — Pinned Baseline

**Задача:** MAYA TOOLVAULT — NATIVE LAUNCH EXP-01 / ARCHITECT GATE.
**Статус:** DESIGN ONLY / TAKE=0. Ни одного изменения кода, ни одного запуска Maya.
**Метод:** `git fetch` всех ref-ов `VladChok/maya-toolkit` в 2026-10-12 ~10:00 (UTC+7). Затем сравнение предков (`merge-base --is-ancestor`) и Git tree/blob hash. Факты имеют уровень SOURCE_INSPECTED, если не указано иное.

-------------------

## 1. Решение

| | |
|---|---|
| **Baseline SHA** | **`705020b2f090e4579eaa608542538298a654b1e5`** (`codex/toolvault-w3-2-skip-policy`, W3.2, принят независимым ревью `ab14ad2`) |
| Product tree `toolvault/` | `df09aca9a449a79cb19d311f2770435fba3b4566` |
| `toolvault/ui/` (Graphite + P12/P13 adapter) | `4e73570f9243…` (идентичен PR #2 head `2d12d36`) |
| `toolvault/backend/read_api.py` | `72e84c35abf5…` (W2-исправления B2-C2-01/02, B2-P13-01) |
| `.github/workflows/toolvault-ci.yml` | `1997ec9fcc41…`: push-триггер только на ветки W3, **`workflow_dispatch` есть** |
| Required-test inventory | v2 (283) — версия W3.2 по умолчанию |
| Ветка реализации (предложение) | `codex/toolvault-native-exp01` **от `705020b`** |

**Почему `705020b`, а не другие кандидаты**

| Кандидат | Product tree | Против |
|---|---|---|
| `2d12d36` (PR #2 head, V1-I1.2 Graphite) | `4fa9d75e…` | Нет W2-исправлений `read_api.py`. PR #2 трогать запрещено. W2 и всё последующее его не содержат (`2d12d36 ⊄ be675a3`): это отдельная линия |
| `be675a3` (W2 clean integration) | `df09aca9…` | Тот же продукт, но без W3 CI-гейта: регрессия EXP-01 на нём не проверяется |
| **`705020b` (W3.2)** | **`df09aca9…`** | Тот же продукт + принятый CI-гейт + `workflow_dispatch`. Не зависит от C.4-контрактов, которые ещё меняются |
| `f006e63` (C.4-I0.2.3 HEAD) | `df09aca9…` | Тот же продукт, но ветка активна и на ревью. Её `tools/ci/*`, инвентари v3–v5, тестовые модули C.4 и триггеры workflow — чужая незакрытая работа |

Вывод: **продуктовый код одинаков у `be675a3`, `705020b`, `3c0b582` и `f006e63` (tree `df09aca9`)**. Различия в этой линии касаются только CI, тестов C.4 и инвентарей. Поэтому `705020b` даёт ту же функциональность ToolVault и не наследует незакрытую C.4-работу.

-------------------

## 2. Пересечения (ничего не считается объединённым)

| Линия | HEAD | Отношение к baseline | Пересечение с EXP-01 |
|---|---|---|---|
| `main` | `ef08c95` | Предок всего; продукта ToolVault в нём **нет** (нет `toolvault/backend`, `toolvault/ui/registry*`) | Не трогать. В `main` EXP-01 работать не может |
| PR #2 / V1-I1.2 Graphite | `2d12d36` | **Не предок** baseline. UI-файлы побайтно равны baseline (`ui` tree `4e73570f`); `read_api.py` старее | Нет: EXP-01 UI не меняет. PR #2 остаётся Draft |
| W2 / P12 / P13 Browser UI | `be675a3` (импорт из `2d12d36`) | Предок baseline | EXP-01 только использует read-only сервер и `registry.html`, ничего не меняет |
| W3 / W3.1 / W3.2 gate | `81bd68b → ae357f3 → 705020b` | `705020b` = baseline | EXP-01 **не меняет** `tools/ci/*`, inventory и workflow. Новые тесты для гейта будут «additions» (без FAIL), см. §4 |
| C.4 (I0 → I0.2.3) | `8a04d21 … 3c0b582 → 8fc6f6f → ba7646b → f006e63` | Потомки baseline; продукт тот же | Запрещено касаться: `tools/ci/toolvault_c4_*`, `tools/ci/toolvault_required_tests.v3+`, `tools/ci/toolvault_ci_gate.py`, `tests/*c4*`, `tests/toolvault_c4_*`, B10 |
| Graphite A0 (Archivist proposal) | `review/toolvault-vibe-web-cross-project-2026-10-12` @ `7cdf969` (только docs, от `main`) | Ветки реализации **нет** | Write-set A0 (`registry.css`, `registry-app.js`) и EXP-01 **не пересекаются**. На вопрос A0 №1 рекомендую тот же product tree `df09aca9` |
| Donor research (Searcher) | zip `3a181dca…` (вложение, не в Git) | — | Только как source-level research. TAKE=0, донорский код не импортируется |

Проверенные отношения предков (`⊂` = является предком):

```text
ef08c95 ⊂ 2d12d36        2d12d36 ⊄ be675a3      be675a3 ⊂ 81bd68b ⊂ 705020b
705020b ⊂ 3c0b582 ⊂ f006e63                     2d12d36 ⊄ f006e63
ef08c95 ⊂ 7cdf969 (A0 docs)                      7cdf969 ⊄ f006e63
```

-------------------

## 3. Доказательства для baseline (что уже проверено)

| Утверждение | Уровень | Источник |
|---|---|---|
| Продукт `df09aca9` проходит полный fast-набор на Linux и Windows с первой попытки | CI (GitHub Actions) | run `38178603774` (HEAD `3c0b582`, tree `df09aca9`), attempt 1: Linux 309+32 SKIP, Windows 341/341, HTTP 24/24, JS 46/46, Windows-only 32/32 |
| На самом `705020b` CI проходил | CI | run `38156277055`: attempt 1 — B10 FAIL (Windows), attempt 2 — success. Чистой первой попытки **нет**; B10 открыт (DEFERRED P3) |
| Backend совместим с CPython 3.11 (версия Python, ожидаемая в Maya 2026) | SYNTHETIC_TESTED, Linux, **не mayapy** | 2026-10-12 на `705020b`: `python3.11 -m unittest` для `read_api`, `registry_catalog_adapter`, `generation_store`, `inventory_registry`, `inventory_intake` — 125 тестов OK, 13 Windows-only SKIP; синтаксис всех `toolvault/**/*.py` проходит `ast.parse(feature_version=(3,11))` |
| Сервер слушает только `127.0.0.1`, проверяет `Host`/`Origin`, отклоняет мутации и тело запроса | SOURCE_INSPECTED | `read_api.py:129-147, 328-337` @ `705020b` |
| `/api/v1/health` = `{status, api_version:"0.1", catalog_revision}` — **без идентификатора сервера** | SOURCE_INSPECTED | `read_api.py:205-210` |
| `HTTPServer.allow_reuse_address = 1` (SO_REUSEADDR и на Windows) | SOURCE_INSPECTED (CPython 3.13 stdlib) | `http/server.py:136`, `socketserver.py:469` |
| `GenerationStore` открывается только из каталога `toolvault-private-*` во временной папке системы | SOURCE_INSPECTED | `generation_store.py:155-166` |
| Maya 2026, `mayapy`, shelf, `MAYA_SHELF_PATH`, `.mod` | **NOT PROVEN** | Только документация Autodesk, на которую ссылается research |

-------------------

## 4. Правила для ветки реализации

1. Ветвиться **от `705020b`**. Перед стартом проверить: `git rev-parse 705020b:toolvault` = `df09aca9…`.
2. Не rebase/merge на C.4, A0, PR #2 или `main`. Сводить ветки будет отдельная задача Friday.
3. Не менять inventory и гейт. Гейт W3.2 на `705020b` не падает от новых тестов: они попадают в `additions`; FAIL дают только отсутствующие required-ID, SKIP вне Windows-only и XFAIL/XPASS/ERROR. Отсюда требование: **новые тесты не должны пропускаться (SKIP) ни на одной ОС**.
4. CI запускать без изменения workflow, через dispatch: `gh workflow run toolvault-ci.yml --ref codex/toolvault-native-exp01`. Правило попыток: учитывается только attempt 1; провал (включая B10) сохраняется, затем запускается новый полный прогон.
5. Включение новых тест-ID в required inventory откладывается до сведения ветвей (отдельная задача, после C.4).

**STOP FOR FRIDAY REVIEW.**
