# FORGE — проверенные и запланированные испытания

Базовая серия получена на `ee06cf4f8ef3eb16e95ccae4cefc65bc097c2bb8`. Время — wall-clock T3. Native-выполнения сопоставлены по request ID и операции с квитанциями Host и оригинальным main-thread dispatcher. [Машинные результаты](https://github.com/VladChok/maya-toolkit/blob/75f12cc4f682aa1978737f994f7fb45339ea8fd8/docs/evidence/forge-t3-stability/ee06cf4/verified.json) · [Методика и токены](code-mode-v1/stability/PERFORMANCE.md)

| Сценарий | Подтверждённый результат | MCP / native / apply | Время, с |
| --- | --- | ---: | ---: |
| A | Куб в [2,0,0], исходный материал | 10 / 6 / 2 | 64,160 |
| B | Куб и плоскость переименованы и размещены в [3,0,0] и [-2,0,1] | 17 / 15 / 6 | 188,003 |
| C | P032_SG на 6 из 6 граней куба | 8 / 6 / 2 | 51,023 |
| D | 4 UV в map1 сдвинуты на [0.25,-0.125], одна оболочка | 10 / 6 / 2 | 69,556 |
| E | Позиция и материал куба, UV плоскости, повторное чтение двух объектов | 15 / 13 / 5 | 122,627 |

Пять из пяти полных snapshots совпали после Undo. Проверены исходные 85 узлов и три файла каждой сцены. Четыре ошибочных обращения модели отклонены до native admission и исправлены самой моделью. История неуспешных попыток входит в evidence. Базовые 159,853 с относятся к другой задаче и иному профилю Ollama.

| Проверка | Статус и свидетельство |
| --- | --- |
| Аутентификация, отзыв, reconnect, конфликт ID и владельца | PASS в отдельных соединительных контролях, отказ unsupported capability. |
| Потеря TCP ACK / остановка во время записи | PASS. Один submit/apply после потери ответа. После смерти процесса сохранён UNKNOWN исходного ID, recovery dispatches = 0. |
| Потеря T3, worker Job, shutdown | PASS на частных процессах. Maya сохранила health после обрыва T3. 22 окна без зарегистрированных новых application faults и Display 4101. |
| Сцена и Undo | PASS в области снимка, включающей геометрию, материалы, UV, references и animation тестовых сцен. |
| CI и локальный regression baseline | PASS 147/147 в Windows GitHub Actions и локально. На закрытии повторены 147/147 за 4,502 с и проверка 44 импортированных файлов, 42 защищённых файлов и 23 исходных записей registry. [Windows CI](https://github.com/VladChok/maya-toolkit/actions/runs/43476247544) |
| ZIP и установленный ABI | PASS для source/evidence после чтения с Drive. Maya/Receiver/P04 совпали на диске. Обновлённые клиентские бинарники отражены в [статусе](FORGE-STATUS.md). |
| Приватная установка/откат фикстуры | PASS для upgrade/rollback/reactivation изданий. Миграция рабочей раскладки в частной копии и production gate ожидают отдельного испытания. |
| Electron, Claude Code, прочие MCP-клиенты, новые версии T3/OpenCode/Ollama/Codex | PLANNED. Проверить discovery, реальные вызовы, reconnect, отказ неподдерживаемым операциям и закрытие процесса. |
| Soak, GPU, пользовательские активы, расширенная геометрия | PLANNED. Задать длительность, область oracle и критерии остановки до запуска. |

Подробные квитанции, схема измерений и откат в [отчёте native QA](code-mode-v1/stability/QA-REPORT.md), [расследовании сбоя](code-mode-v1/stability/CRASH-INVESTIGATION.md) и [инструкции отката](code-mode-v1/stability/ROLLBACK.md).
