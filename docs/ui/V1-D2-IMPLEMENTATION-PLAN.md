# V1-D2 Implementation Plan
**PLAN ONLY / V1-I1 REQUIRES EXPLICIT FRIDAY AUTHORIZATION / TAKE=0.**
Date:2026-10-11. Baseline:b6487a1aa6076415e1a3eacdc4060f5ccd9499d2.

## Gates / bounded slices
| Этап | Объём | Приёмка |
|---|---|---|
|D2 review|Открыть standalone; выбрать композицию/density/taxonomy; получить browser PNG|1500/1180/901/900/899/390; длинные имена/summary/статусы; реальные captions; без visual PASS до проверки|
|I1.1 после разрешения|Home/category navigation, Grid/Compact и toolbar поверх существующих P12|Те же query/sort/cursor/revision semantics; no totals/filter inference; zero/UNKNOWN корректны|
|I1.2 после разрешения|Inspector presentation и bounded versions/claims/provenance/evidence; Back/focus/recovery|M1 focus/context/partial-row/tall-row сохранены;409/503 recovery; один503;413 честен;New evidence/focus|
|I1.3 после разрешения|R2.1 независимый scroll и low-height fallback; visual tokens|Breakpoints899/900/901; keyboard/wheel без traps; header/control wrapping; text not cropped|
|A1 независимая|Browser/visual/a11y acceptance, regression review|PNG + интеракции, не DOM-only visual proof; screen reader/zoom/swipe отдельно|

## Будущий write-set: предложение для утверждения, не текущее разрешение
Первый slice должен работать в уже обслуживаемых static paths:
- toolvault/ui/registry.html
- toolvault/ui/registry-app.js
- toolvault/ui/registry.css
- tests/test_toolvault_registry_browser_m1.py
- tests/test_toolvault_registry_browser.py
- tests/test_toolvault_registry_ui_static.py
- docs/ui/V1-I1-IMPLEMENTATION-REPORT.md (new)
- handoffs/v1-i1-evidence/ (new, synthetic evidence only)

tokens.css общий для P10 — **исключён из первого write-set**; Graphite roles scoped в registry.css. Отдельные component modules пока не добавлять: C.2 exact static allow-list требует отдельного решения для serving новых файлов. Named function boundaries внутри существующего renderer допустимы только после I1 разрешения.
Тесты добавлять под конкретный regression/behavior gate, не ради зеркалирования кода.

## Всегда вне write-set
P12 adapters и contracts; Registry core/backend/API; existing P10 app/index; Maya-native/runtime; intake/SQLite/scan; main; install/run/download/source upload. Нет API routes, dependencies, donor imports, merge или rollout.
Разрешение на этот дизайн-пакет не разрешает будущие product edits.

## Required preservation tests
- 1500×900,1180×820,901/900/899×900,390×844: full long names/categories/Inventory/Verification, no horizontal overflow.
- Comfortable/Dense + Grid/Compact: same families/order/selection; no hidden field to gain density.
- Back: valid same-context ±4px; partial origin fully exposed; tall origin top; changed context uses M1 fallback. Проверять обе pane/document scroll.
- Hover vs selected vs focus, Escape, Tab exit, recovery successor focus; input focus при search debounce.
- Empty/no-match/loading, Unknown/zero/multi packages;400/404/409/413/414/503/malformed/transport.
- Revision/cursor/stale response и family evidence dedup/continuation,20 boundary/New evidence; one shared503.
- Real browser200% zoom, reduced-motion, screen reader, short height и large library — отдельные результаты, не выводить из PNG.

## Delivery boundaries / STOP
Текущий пакет содержит3 requested docs, статический открываемый HTML/CSS/JS и original SVG design drawings. PNG/исполнение BLOCKED: локальная среда setup refresh errors; CUA kernel assets OS error3; Floot fresh creation daily build limit. Никаких screenshot PASS или production readiness.
После публикации stop для Friday. Утвердить направление, density, taxonomy ownership, language/light scope, R2.1 и bounded write-set; затем отдельное разрешение V1-I1.
