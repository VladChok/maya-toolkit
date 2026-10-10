# V1-D2 Visual Design · Graphite Library Workspace
**DESIGN FOR REVIEW / TAKE=0 / V1-I1 HOLD**  
Дата:2026-10-11, Asia/Krasnoyarsk. Product baseline:b6487a1aa6076415e1a3eacdc4060f5ccd9499d2. Discovery:9b40482049bee1c98c3dcbb88002666a4b82d7ad.

## Визуальный результат
[Автономный HTML и материалы](../../handoffs/v1-d2-visual-prototype/README.md).
Это отдельный интерфейс с синтетическими значениями, открываемый без установки и сервера. SVG — самостоятельные векторные дизайн-макеты, не снимки браузера и не точные экспортированные кадры HTML. PNG отсутствуют: локальный процесс, CUA и создание нового Floot-проекта заблокированы. Визуальная приёмка не заявлена.

## Экраны
| Экран | Компоновка и содержание |
|---|---|
|Home|Заголовок “Find the right tool”, категории с назначением, All Tools; без featured, общего totals и превью|
|Categories|Крупные плитки: символ, имя, локальное описание taxonomy, доступный family_count; у реальной неизвестной taxonomy — нейтральный fallback и ID|
|Catalog|Название и назначение первыми; категории, зарегистрированные версии, отдельно Inventory/Verification; family evidence grades вторичны|
|Compact List|Тот же порядок и выбор; широкая строка с назначением и отдельной колонкой статусов, на узкой ширине всё вертикально|
|Inspector|Back, полное имя и назначение; статусы; версии; claims/provenance; evidence; unavailable/UNKNOWN|
|States|Loading с текстом и skeleton; пустая библиотека; no-results; request error;409; один503; bounded413; UNKNOWN|

Home не резервирует пустой Inspector. Выбор инструмента открывает подробности; ноль пакетов отображается как отсутствие зарегистрированных версий, не отсутствие установки. Синтетические counts подписаны; production использует только полученный category family_count без суммирования.

## Сетка и breakpoint
| Width × target height | Предложение | Browser evidence |
|---|---|---|
|1500×900|Catalog+Inspector410; auto-fit cards minimum260; независимая прокрутка|BLOCKED|
|1180×820|Inspector390; ожидается2 колонки с detail|BLOCKED|
|901×900|Inspector350,1 колонка Catalog|BLOCKED|
|900×900|Stacked Inspector после Catalog, до2 колонок|BLOCKED|
|899×900|Та же stacked модель|BLOCKED|
|390×844|1 колонка; controls/статусы переносятся|BLOCKED|

Количество колонок зависит от контейнера и содержимого. Нет fixed-height карточек, clamp названий/назначения, скрытых статусов. SVG узких экранов — длинный дизайн-canvas, не viewport capture.
Выше900 при height≥650 — flex shell по фактической высоте header, scrollable Catalog/Inspector; ниже — document scroll. Back остаётся nonmodal, без scrim/focus trap. R2.1 требует отдельной проверки wheel/Tab/scroll anchors, короткой высоты и zoom.

## Две плотности
Comfortable:padding20/gap16, purpose15px. Dense:padding14/gap10, purpose14px. Полный набор полей и статусов сохраняется. Compact List — альтернативный режим, не замена плотности.
[Сравнение](../../handoffs/v1-d2-visual-prototype/images/density-comparison.svg).

## Типографика и цвета — предложения
System-ui; page26–30, section21, card17, body15, metadata13, line-height1.5. Длинные слова wrap:anywhere. Кликабельные controls минимум44px; порядок DOM совпадает с чтением.
Background #14171b; surface #1b2026; raised #242b32; border #39424d; text #edf1f5; secondary #b2bdc8; selection/accent #83d9cb; focus #ffcc79.
Hover меняет поверхность/границу; selected добавляет постоянную метку и accent border; focus независимый outline. Цвет не заменяет статус. Light theme, contrast измерения и финальные tokens не утверждены.

## Вопросы Friday
1. Утвердить Graphite композицию и Comfortable default?
2. Кто утверждает локальную taxonomy/иконки и подписи?
3. Принять independent scroll выше900 и document fallback?
4. Сохранить полные summaries в обеих плотностях?
5. Утвердить язык интерфейса и необходимость light theme до V1-I1?
6. После запуска HTML принять изображения/контраст/Back/focus на всех ширинах?
**STOP:** дизайн передан; производство не разрешено.
