# Floating Arena · P03.2 · передача для лобби

**REVIEW · 17 декабря 2026**. Зафиксирован фронтальный сектор и облегчённое основание. Рабочая Maya, установленный FORGE и лобби не изменены. Не назначать кандидата версией production без проверки в целевом клиенте и художественной приёмки.

[Исходная поставка](https://github.com/VladChok/maya-toolkit/tree/34734354e5066c155a925f15f194acc12c2c66a0/benchmarks/modeler_p032) · [Отчёт](https://github.com/VladChok/maya-toolkit/issues/58#issuecomment-7755765170) · [Проверка лучами](https://github.com/VladChok/maya-toolkit/issues/58#issuecomment-7755875003)

## Выбор файла

- Для просмотра открыть локально `benchmarks/modeler_p032/delivery/Arena.html` в Chrome с WebGL2. Нажать 2 для P03.2. Для сравнения нажать 1.
- Для браузерного лобби начать с `Arena.glb` в копии сцены. Проверить поддержку KHR_mesh_quantization и EXT_mesh_gpu_instancing, vertex color × Base Color, маску растений 0,44. Сетка и текстуры входят в GLB. Контроллеры видимости лежат отдельно. Логика игры в поставку не входит.
- Для редактирования открыть копию `ArenaFront.ma` в Maya 2026.3. Отдельные модули в `Modules.ma`, расстановка в `layout.json`, формы в `library.json`. В Maya показаны базовые материалы. Для обмена с редактором движка предусмотрены `ArenaFront.fbx`, `Stone.png` и `Plants.png`. FBX потребует настройки материалов и проверки единиц.
- Y вверх, вход на +Z. В Maya сантиметры, в glTF метры. Проверить диаметр площадки 30 м, чистый круг 18 м, два прохода, высоту спавна, коллизии, положение камеры и видимость персонажей. Камни и корни выступают за кромку.
- Сначала проверить модель со штатной видимостью. Подключать `adaptive.js` с обеими версиями `visibility.js` только для проверенных условий статичного непрозрачного основания в исходной системе координат с одной камерой. При смене основания, трансформаций или режима теней пересмотреть отсечение. Перед дополнительными проходами вызывать reset. Тесты Chrome и выборка лучей не гарантируют качество для произвольной камеры и GPU.
- Открыты работы по полному UV кольца, повторению художественной детализации, динамической траве, замерам на целевом устройстве и приёмке FRIDAY. Пакет не содержит рабочую установку Maya, лицензии, авторизацию, личные профили или подготовленный исполняемый стенд Maya.

## Восстановление

В GitHub использовать ветку `forge-floating-arena-p032-handoff-58`. На Drive скачать все файлы одной папки, проверить SHA-256 по manifest.json, распаковать три ZIP в один новый каталог с сохранением путей. Вложенные каталоги repo объединяются. Положить отдельный Arena.glb в repo/benchmarks/modeler_p032/delivery, а Arena-P03.2-Front.png в подпапку views этой же поставки. Оба файла вынесены для быстрого доступа. Работать с копией. В каталоге repo выполнить

```powershell
py -3.13 -I -B benchmarks/modeler_p032/verify.py benchmarks/modeler_p032/delivery
py -3.13 -I -B benchmarks/modeler_p032/layout.py benchmarks/modeler_p032/delivery ../restored-source.json
node benchmarks/modeler_p032/handoff/sample.mjs benchmarks/modeler_p032/delivery/Arena.glb benchmarks/modeler_p032/handoff/p032.json
node benchmarks/modeler_p032/handoff/sample.mjs benchmarks/modeler_p031/delivery/Arena.glb benchmarks/modeler_p032/handoff/p031.json
```

Для этих проверок нужны Python 3.13 с NumPy и Node 24.19. В ZIP инструментов включена минимальная библиотека Three r172 с лицензией для офлайн-проверки. Для отдельной копии из Git установить three@0.172.0 с отключёнными install scripts в изолированном окружении Node у корня repo. Выходной restored-source.json должен быть новым. Тесты не запускают Maya и не расходуют квоту модели.

Для полной пересборки см. README каждой стадии P03, P03.1 и P03.2. Файлы из modeler_p031/delivery копировать в отдельный modeler-lab-p031/delivery рядом с repo, ArenaKit.ma копировать как modeler-lab-p032/Base.ma. В качестве web указать папку repo/node_modules/three из ZIP. Отдельный защищённый стенд Maya и зависимости из lock-файла требуются для нативных и браузерных замеров. Нативные пробы вести по одной. Маршрут сравнения сектора P02 из старого опыта требует отдельного исторического стенда и не используется для восстановления P03.2.
