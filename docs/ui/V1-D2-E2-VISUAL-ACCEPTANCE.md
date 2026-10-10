# V1-D2.E2 — Independent Visual Acceptance
**REVIEW COMPLETE / VERDICT: FAIL (D1) / DESIGN CORRECTIONS READY / TAKE=0 / V1-I1 HOLD.**

Дата независимого просмотра:2026-10-11, Asia/Krasnoyarsk. Reviewer:UI Architect.
Source prototype:`d437ea71ff50130defd9de23f0d6cdfe21f19850`.
Evidence HEAD:`3f500ca9f7f7db075bbe0690ac2962a381e8d5b2`.
[Evidence pack](https://github.com/VladChok/maya-toolkit/tree/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/), [E1 report](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/visual-report.md), [E1 matrix](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/visual-matrix.json).
Production baseline:b6487a1aa6076415e1a3eacdc4060f5ccd9499d2.

## 1. Метод и границы независимости
Непосредственно открыты и визуально просмотрены **51 PNG** через GitHub connector (base64→image renderer, original detail), перечисленные ниже. **Просмотрено0 WebM.** Браузерный просмотр видео не запустился: `failed to write kernel assets: The system cannot find the path specified. (os error 3)`. Видео не скачивались для обхода ограничений. Новый browser run и собственные DOM/geometric/focus измерения не выполнялись.

E1 сообщает Chromium141.0.7390.37 headless / Playwright1.56.0 / device scale1 / file:// / dark / synthetic fixture; captured2026-10-10T18:47:46Z. Это происхождение чужих кадров, не собственное runtime-окружение E2.
E1 сообщает147 PASS/4 FAIL/2 BLOCKED/3 NOT RUN. Числа не переименованы в независимые результаты. Данные matrix, включая focus=body и scroll offsets, явно атрибутированы исполнителю.
Source-reviewed app.js указан отдельно; SVG-макеты D2 не использованы как browser evidence.

Роль E2 независима от исполнителя E1. Однако данный UI Architect ранее подготовил D2 design source: это отдельная проверка evidence, не third-party usability study и не безусловно независимая авторская оценка.

## 2. Независимый итог
**FAIL для текущего prototype snapshot:** D1 виден непосредственно на PNG широких экранов. Визуальное направление Graphite и большинство просмотренных статических состояний пригодны как основа следующего slice; это не отменяет FAIL навигационного контекста.
D2 имеет **FAIL source-level** и corroboration от E1; собственное воспроизведение focus loss — **BLOCKED**. Один PNG не доказывает, что activeElement=body.
Ни prototype, ни production не исправлялись; предложенные corrections ещё не реализованы. Friday может отдельно разрешить исправления в V1-I1.1; E2 не выдаёт это разрешение.

## 3. Viewport matrix — scope каждого результата
PASS означает только оценку реально просмотренного статического кадра. Dynamic column отдельно.
|Viewport|Static composition/readability|Selection visibility|Dynamic acceptance|
|---|---|---|---|
|1500×900|PASS: Home/Categories, Comfortable/Dense, Compact, Inspector statuses, evidence focus cue,409/503/413|**FAIL D1:** Motion Offset частично ниже Catalog viewport; I11 before/after|BLOCKED: нет WebM/runtime; D2 source FAIL|
|1180×820|PASS: Home, Comfortable/Dense, long-name Inspector; full visible status labels|**FAIL D1:** выбранный Motion Offset отсутствует в видимой части Catalog после открытия|BLOCKED: scroll/focus не воспроизведены|
|901×900|PASS: три колонки без detail; одна рядом с Inspector, full heading/status wrap|**FAIL D1:** Motion Offset исчезает из видимой части Catalog|BLOCKED: reflow timing/resize/focus|
|900×900|PASS: Comfortable/Dense Grid и полноширинный Inspector; читаемые отдельные статусы|BLOCKED для динамического origin/Back; wide D1 не применяется|BLOCKED: стек подтверждён source+кадрами, переход не проигран|
|899×900|PASS: Grid и полноширинный Inspector как на900, без видимого горизонтального обрезания в просмотренных кадрах|BLOCKED для динамического Back; wide D1 не применяется|BLOCKED|
|390×844|PASS: Home/Category верх, long-name Inspector, UNKNOWN/zero, evidence cue и409/503/413; Comfortable selected card читается в after-Back PNG|PASS только статическая видимость карточки после Back; не proof восстановления фокуса/координат|BLOCKED: полная Dense/Compact mobile карточка в верхних кадрах не показана; touch/Back/Tab не воспроизведены|

899/900/901: форма breakpoint подтверждается просмотренными кадрами и исходниками. **Непрерывное изменение ширины** не проверено; кадры отдельно снятых размеров не доказывают сохранение якорей при resize.
Отсутствие очевидного горизонтального обрезания на этих PNG не заменяет собственный scrollWidth/hit-test аудит всех163 PNG.

## 4. Findings и решения

### D1 — P1, FAIL, визуально подтверждено
UI expectation: выбранная family остаётся узнаваемой/доступной в Catalog после появления Inspector.
[I11-1500x900-1-before-select.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I11-1500x900-1-before-select.png) → [I11-1500x900-2-after-select.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I11-1500x900-2-after-select.png): до выбора карточка Motion Offset целиком видна, после — видны верх и часть purpose, низ вне viewport.
[I11-1180x820-1-before-select.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I11-1180x820-1-before-select.png) → [I11-1180x820-2-after-select.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I11-1180x820-2-after-select.png) и аналогичная пара901: видимая Catalog область после выбора показывает другие families, выбранной нет.

**Только измерения E1 I11:**1500 visible175/371px,1180 visible0px,901 visible0px. Их E2 не измерял. E1 criterion “at least half” не является достаточным будущим UX-критерием: карточка целиком, когда помещается; высокая карточка — видимая верхняя часть и имя без ложного полного containment.
Source: [app.js#L43](https://github.com/VladChok/maya-toolkit/blob/d437ea71ff50130defd9de23f0d6cdfe21f19850/handoffs/v1-d2-visual-prototype/app.js#L43) re-renders collection/detail и фокусирует heading, но не восстанавливает Catalog anchor после изменения ширины.
Решение: stable family ID → after-layout reveal within Catalog only; сохранить исходный Back snapshot. Подробные критерии в Corrections D1.

### D2 — P1, FAIL source contract; runtime BLOCKED
[I05-1500x900-end-of-catalog.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I05-1500x900-end-of-catalog.png) показывает добавленный каталог, но не DOM focus owner. E1 I05b сообщает `focus after each load=['body','body']` (input в matrix:mouse; не отдельный keyboard replay).
Source: [app.js#L46](https://github.com/VladChok/maya-toolkit/blob/d437ea71ff50130defd9de23f0d6cdfe21f19850/handoffs/v1-d2-visual-prototype/app.js#L46) вызывает renderResults, который заменяет innerHTML (#L27); явного successor-focus нет. Это подтверждает отсутствующий focus-transfer contract, не собственное измерение body.
Решение: первому действительно добавленному card передаётся фокус без изменения selected family; при пустой/ошибочной странице — устойчивый continuation/retry control. Никакого body fallback.

### P2 наблюдения — не дополнительные блокеры D1/D2
- **Mobile chrome/density:** S03/S04/S05-390 дают почти весь первый экран навигации/toolbar; виден только верх первой карточки. Демо Review state занимает значимое место и не должен автоматически переноситься в production. Даже после его удаления toolbar требует проверки; это не доказанный дефект overflow.
- **Compact density:** S05-1500 строки высокие и широко разнесены. Читаются, но преимущество плотности над Grid пока не доказано. Предложение уменьшать chrome без скрытия purpose/status, не утверждение необходимого redesign.
- **Empty styling:** S08b-1500 использует тёплую рамку как409/503. Текст различает отсутствие и ошибку; рекомендована нейтральная рамка empty в будущем presentation slice. Не P0 и не изменение Registry semantics.
- **Long tokens:** S07-1180/901/390 показывают переносы в середине длинного слова, без видимого отсечения Inspector heading. Это допустимое сохранение полного имени; не менять на ellipsis/clamp.
- **Low-height blank Catalog:** I10-1180×600 в конце длинного Inspector оставляет слева пустую область. Fallback document flow виден; оптимизация композиции отдельная, не блокер двух corrections.
- **Scope focus ring:** S09a/b показывает длинную рамку Catalog region. Видимый cue есть, смысл можно сделать яснее фокусом стабильного heading/status target, сохраняя M1 recovery. Dynamic outcome не проверен.

## 5. Семантика и визуальные состояния
|Проверка|Независимый результат|Evidence / ограничение|
|---|---|---|
|Home/Categories hierarchy|PASS на просмотренных кадрах|S01-1500/1180/900/390,S02-1500/390; icons+labels, All Tools, без fake thumbnail/global total|
|Comfortable/Dense readability|PASS1500/1180/900, partial390|S03/S04; visible values не скрываются. Mobile Dense полный body карточки BLOCKED|
|Inventory≠Verification≠grade|PASS в показанных карточках/Inspector|S03, I08, S10-390; package versions не называют installed|
|UNKNOWN/zero packages|PASS визуально|S10-390-2, I08-3: оба UNKNOWN, zero wording нормальное|
|Hover/selected/focus|PASS appearance|I08-1 и I08-3: grey hover, teal selected+label, amber independent focus. I08-2 selected offscreen проявляет D1; полная последовательность BLOCKED|
|Evidence New evidence/focus cue|PASS appearance|I06 keyboard, S07-390-2: label+outline21 видны; настоящий append/dedup/фокус BLOCKED|
|409/503/413 copy/readability|PASS appearance1500/390|S09a/b/c;503 один content message,413 unavailable, no invented package continuation|
|Loading/empty/no-match|PASS appearance в просмотренных частях|S08a1500/390,S08b1500,S08c390; recovery action в no-match ниже viewport не просмотрен|
|Back destination|PASS appearance / BLOCKED interaction|I01-390-5 selected card целиком видна; I11 pairs defect; ±4px/partial/tall/changed context не измерены|
|No global overflow|BLOCKED exhaustive/runtime|В просмотренных кадрах нет очевидного горизонтального отсечения; E1G1 остаётся executor evidence|

Синтетические поля — partial presentation fixture, не integration proof. Installed state:UNKNOWN в “Unavailable/Unknown” не означает проверку установки. В production рекомендовано capability copy “Not provided by Registry” для несуществующих свойств; P12 unavailable values не заменять выдуманным API field.
Source preview unavailable не подменён кодом. API/Registry/Maya не использованы.

## 6. Видео и другие непройденные проверки
Pack содержит7 WebM:
- I01-flow-1500x900.webm
- I01-flow-900x900.webm
- I01-flow-390x844.webm
- I02-I08-1500x900.webm
- I09-pane-scroll-1500x900.webm
- I09-pane-scroll-1180x820.webm
- I09-pane-scroll-901x900.webm

Эти имена получены из manifest/tree, **ни одно видео не воспроизведено**. BLOCKED: dynamic wheel/overscroll isolation, M1 Back/focus/recovery, Load Next focus, continuous resize, real swipe, screen reader,200% zoom, actual browsers/OS variants. Light theme отсутствует. Contrast ratios и click-target размеры не измерены независимо.
S07X in-memory harness-injected supplementary images **не открывались**; не объявлены независимым PASS. Непросмотренные112 из163 PNG не считаются проверенными.
Рекомендуемый будущий способ: browser-capable reviewer открывает WebM или replay в synthetic-only environment без Registry/Maya, выполняет D1/D2 acceptance и сохраняет focus/geometry measurements с собственным provenance.

## 7. Полный список реально просмотренных PNG
Все ссылки pinned к Evidence HEAD; files открыты через image renderer. Порядок соответствует просмотру.

1. [I11-1500x900-2-after-select.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I11-1500x900-2-after-select.png)
2. [I11-1500x900-1-before-select.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I11-1500x900-1-before-select.png)
3. [I11-1180x820-1-before-select.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I11-1180x820-1-before-select.png)
4. [I11-1180x820-2-after-select.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I11-1180x820-2-after-select.png)
5. [I11-901x900-1-before-select.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I11-901x900-1-before-select.png)
6. [I11-901x900-2-after-select.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I11-901x900-2-after-select.png)
7. [S01-1500x900.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S01-1500x900.png)
8. [S01-1180x820.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S01-1180x820.png)
9. [S01-900x900.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S01-900x900.png)
10. [S01-390x844.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S01-390x844.png)
11. [S02-1500x900.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S02-1500x900.png)
12. [S02-390x844.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S02-390x844.png)
13. [S03-1500x900.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S03-1500x900.png)
14. [S04-1500x900.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S04-1500x900.png)
15. [S03-1180x820.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S03-1180x820.png)
16. [S04-1180x820.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S04-1180x820.png)
17. [S03-390x844.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S03-390x844.png)
18. [S04-390x844.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S04-390x844.png)
19. [S03-901x900.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S03-901x900.png)
20. [S03-900x900.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S03-900x900.png)
21. [S03-899x900.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S03-899x900.png)
22. [S06-900x900.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S06-900x900.png)
23. [S06-899x900.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S06-899x900.png)
24. [I01-390x844-5-after-back.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I01-390x844-5-after-back.png)
25. [S07-390x844-1-long-name.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S07-390x844-1-long-name.png)
26. [S05-1500x900.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S05-1500x900.png)
27. [S05-390x844.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S05-390x844.png)
28. [I08-1500x900-1-hover.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I08-1500x900-1-hover.png)
29. [I08-1500x900-2-selected-and-hover.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I08-1500x900-2-selected-and-hover.png)
30. [I08-1500x900-3-keyboard-focus.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I08-1500x900-3-keyboard-focus.png)
31. [I06-1500x900-keyboard-after-load-more-evidence.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I06-1500x900-keyboard-after-load-more-evidence.png)
32. [S07-390x844-2-after-load-more-evidence.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S07-390x844-2-after-load-more-evidence.png)
33. [S07-390x844-3-inspector-end.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S07-390x844-3-inspector-end.png)
34. [S08a-1500x900.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S08a-1500x900.png)
35. [S08a-390x844.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S08a-390x844.png)
36. [S08b-1500x900.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S08b-1500x900.png)
37. [S08c-390x844.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S08c-390x844.png)
38. [S09a-1500x900.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S09a-1500x900.png)
39. [S09b-1500x900.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S09b-1500x900.png)
40. [S09c-1500x900.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S09c-1500x900.png)
41. [S09a-390x844.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S09a-390x844.png)
42. [S09b-390x844.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S09b-390x844.png)
43. [S09c-390x844.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S09c-390x844.png)
44. [S07-1180x820-1-long-name.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S07-1180x820-1-long-name.png)
45. [S07-901x900-1-long-name.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S07-901x900-1-long-name.png)
46. [I05-1500x900-end-of-catalog.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I05-1500x900-end-of-catalog.png)
47. [S10-390x844-2-inspector.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S10-390x844-2-inspector.png)
48. [I02-1500x900-1-compact-with-selection.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I02-1500x900-1-compact-with-selection.png)
49. [I02-1500x900-2-grid-with-selection.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I02-1500x900-2-grid-with-selection.png)
50. [S04-900x900.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/S04-900x900.png)
51. [I10-1180x600-document-end.png](https://github.com/VladChok/maya-toolkit/blob/3f500ca9f7f7db075bbe0690ac2962a381e8d5b2/handoffs/v1-d2-e1-browser-evidence/screenshots/I10-1180x600-document-end.png)

## 8. Передача и STOP
Corrections: [V1-D2-E2-UX-CORRECTIONS.md](V1-D2-E2-UX-CORRECTIONS.md).
**Graphite static direction suitable for review; current navigation acceptance FAIL.** Friday решает принятие visual direction и разрешение V1-I1.1 с обязательными D1/D2 tests. Никаких изменений prototype/P13/P12/API/main или начала V1-I1. Опубликованы только два review-документа.
