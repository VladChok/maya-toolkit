# P06 · Передача QA

**Результат P05 — ACCEPT_WITH_LIMITS.** Avocado — PRESERVE_PASS. WaterBottle — HOLD. Lantern и KayKit — диагностика. Начальные ветки проверены по живым Draft PR Mesh Scout #8 (`1035e0a19de43ca21ce857bbea48f25839e4ef18`) и Maya Toolkit #14 (`dff99d9dc6dca0ce80e3c8e6ddcecc2af3f5b63d`). Релиз и установка не входили в пилот.

## Повтор Avocado

1. Используйте оба проверяемых checkout на QA-машине. Зафиксируйте SHA-256 исходного GLB, локального host manifest, mayapy, maya.exe и Blender. Локальный источник manifest и pins должен контролировать оператор.
2. Для каждого процесса подготовьте новый каталог с profile, workspace, local, temp, blender. Стартуйте из workspace. Задайте MAYA_APP_DIR, LOCALAPPDATA, TEMP/TMP, BLENDER_USER_RESOURCES и MESHSCOUT_MAYA_IMPORT_ROOT внутри этого каталога, MESHSCOUT_BLENDER_EXE — операторский Blender. Укажите MAYA_SKIP_USERSETUP_PY=1 и PYTHONNOUSERSITE=1. Сбросьте унаследованные настройки Maya/Python. В PYTHONPATH нужны scripts и tests Toolkit, p09/payload/maya Mesh Scout и доверенные QA-зависимости. Рабочая Maya и графический bridge для повторения не требуются.
3. Из свежего mayapy запустите QA-драйвер ниже. Сохраните выданный SHA-256 контракта отдельно. Скопируйте или перенесите весь пакет в новый каталог. Каждый последующий запуск использует собственный QA root, workspace и новый путь отчёта. Значения в угловых скобках подставляет оператор.

~~~text
mayapy tests/preserve_asset_pilot.py build --qa-root <QA1> --source <Avocado.glb> --source-sha256 <GLB-SHA> --blender-sha256 <BLENDER-SHA> --host-manifest <host.json> --host-sha256 <HOST-SHA> --package <new-package> --report <build.json>
mayapy tests/preserve_asset_pilot.py arnold --qa-root <QA2> --source-sha256 <GLB-SHA> --host-manifest <host.json> --host-sha256 <HOST-SHA> --package <moved-package> --contract-sha256 <SEAL-SHA> --report <arnold.json>
mayapy -m maya_toolkit.agent_inspector --model <moved-package>/Portable_Clean.mb --portable-contract-sha256 <SEAL-SHA> --qa-root <QA3> --visual-capture --output <new-visual-folder>
~~~

Для воспроизведения отказов замените фазу arnold на faults и используйте очередной свежий QA root. Хеш опубликованного ZIP и внешний seal указаны в AVOCADO_E2E_REPORT.md. Хеш нового запуска может отличаться из-за UUID сцены и задания. Reader всегда получает pin от своего producer. Открывайте MB через проверяющий загрузчик, который привяжет локальные PNG.

## Что проверено

| Проверка | Результат |
|---|---|
| Mesh Scout Python / Node | 65/65 и 26/26 |
| Maya Toolkit Python | 126/126 |
| Предыдущие safety probes | 19/19 |
| P09.6 Blender / Maya / rollback | 15/15, 16/16, 28/28 |
| P02 отказ при подмене файлов, связей/матриц и рабочего профиля | PASS в новых QA-процессах |
| Собственные отказы PRESERVE | 18/18, включая частичную публикацию, сохранность оригинала и запрещённый путь к рабочему профилю |
| Запрос General Repair на этом пакете | HOLD_PRESERVE_INSPECTION_ONLY |
| Контроль P04 | Duck прошёл независимое открытие. Avocado в CLEAN_STRICT вернул CLEAN_HOLD, rollback PASS |
| Арт-приёмка / production | NOT_VERIFIED / NOT_READY |

Доказательства P05 разделены на исходный GLB, сырой импорт, восстановленную сцену, прочитанную копию, граф Arnold и диагностические изображения. В локальной выдаче обозначение `acceptance` относится к указанному seal. Промежуточные эксперименты исключены из поставочного архива.

## Следующие действия

У WaterBottle желательно запросить авторский источник с согласованным tangent.w для всех углов либо получить отдельное решение по интерпретации 80 граней. После этого проверить AO на непрямом освещении, emissive с исходным фактором и перемещённую копию. Отдельный проверенный многоматериальный ассет позволит испытать per-face назначения с несколькими PBR-графами. Для Lantern сохранить ID всего примитива на каждом переходе. Для KayKit передать шесть групп автору для решения. На этих ассетах автоматическая сварка не разрешена.
