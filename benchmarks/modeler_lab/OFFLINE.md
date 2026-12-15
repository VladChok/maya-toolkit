# Modeler Lab P01 · воспроизведение подготовки

Исторический протокол [офлайн-версии](https://github.com/VladChok/maya-toolkit/tree/639279bd36c95923181dd24bd5ec36ab21fe0fa7/benchmarks/modeler_lab). Для состоявшегося испытания см. [нативный отчёт и актуальные пины](../modeler_native/README.md).

Рабочая версия на момент подготовки **pair-03**. [План](ab-plan.json) фиксирует сцену, условия сравнения, контроллер и исполняемые файлы FORGE. SHA-256 файла плана `98750c918265f51d3bc090307b7ec91efe8aa90092c61e9b75dcdeded90fee52`. Версии 01 и 02 сохранены как черновики. Ни одна версия не запускалась в Maya.

SHA-256 оригинала и каждой из двух физических копий `b7acdd197d3cc9c776e68214f2690c847411a48ef0b76d04d8d10755967f01b6`. Локальный каталог D:/Agents/codex/forge-b11-58/modeler-lab-p01/pair-03 содержит A/Tron.ma, B/Tron.ma, 12 PNG в refs и plan.json. Трон и изображения не входят в Git. Для воспроизведения требуются локальные исходники и виды Modeler Lab P03, закреплённые файлы Practical Assembly и маршрут R4. Прежние результаты с R4 не объединяются.

## Проверка без запуска Maya или модели

Python 3.13.15, NumPy 2.5.2 и Pillow 12.3.0 на стенде D:. Из корня репозитория в PowerShell выполнить команды ниже. Для восстановления отсутствующей пары один раз передать --prepare вместе с --version 3. Существующие данные не перезаписываются.

```powershell
$py = "$env:LOCALAPPDATA/Programs/Python/Python313/python.exe"
$env:TEMP = $env:TMP = "D:/Agents/codex/forge-b11-58/modeler-lab-p01/temp"
foreach ($file in 'modeler_lab/test_lab','modeler_lab/test_protocol','modeler_lab/test_rig',
    'modeler_lab/test_direct','modeler_lab/calibrate','modeler_mesh/test_modeler_mesh',
    'first_assembly/test_geometry','first_assembly/test_bridge','first_assembly_hold/test_hold',
    'practical_assembly/test_practical','practical_assembly/check_throne') {
    & $py -I -B "benchmarks/$file.py"
    if ($LASTEXITCODE) { throw $file }
}
& $py -I -B benchmarks/modeler_lab/prepare_pair.py --version 3
if ($LASTEXITCODE) { throw 'plan drift' }
if ((Get-FileHash ../modeler-lab-p01/pair-03/plan.json).Hash -ne
    (Get-FileHash benchmarks/modeler_lab/ab-plan.json).Hash) { throw 'pin drift' }
```

## Что прошло

| Набор | Результат |
|---|---|
| Контроллер и сравнение A/B, включая одну правку по синтетическим кадрам | 20/20 |
| Имитация ответов Codex, запрет API и расхода вне подписки | 3/3 |
| Виды, допуск, загрузка копии и связка preview → MPxCommand → Undo/Redo | 10/10 |
| Запись Maya Python на имитации | 4/4 |
| Геометрия FORGE, транзакция и внедрённые сбои | 21/21 |
| Регрессия Practical Assembly, включая локальный транспорт P04 | 57/57 |
| Чтение исходного пакета | 15 файлов, 77 проб поверхности |

Пересечение масок, делённое на объединение, составило 99,89% спереди, 99,84% сбоку, 99,89% сзади и 99,82% в три четверти. Это сравнение статической проекции исходного трона с архивом. Для новой геометрии таких данных пока нет.

## Что остаётся проверить после GO

- Изолированный запуск и закрытие каждой Maya через внешний контроллер. Отдельная ручная загрузка плагина без доверия к каталогу. Встроенного автозапуска нет.
- Реальная работа API, назначение материала, обратное чтение UV и нормалей, сохранность истории и отсутствие лишних записей при playblast.
- Передача кадров Astra в реальной подписочной сессии, самостоятельное исправление формы и фактические затраты. Исключить одновременные запуски. Не давать второму потоку доступ к первому результату.
- Сохранить отдельный результат после проверки, а исходные сцены оставить неизменными. Если исход неизвестен, прекратить запись и закрыть одноразовый профиль. Приёмка внешнего вида требует слепого просмотра.

Подготовка выполнена в существующем каталоге на D: напрямую, без Storage Router. Установка FORGE, B0 и рабочая сцена вне области испытания.
