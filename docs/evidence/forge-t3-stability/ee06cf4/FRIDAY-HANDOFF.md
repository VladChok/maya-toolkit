# FRIDAY — FORGE V1 + T3, проверка стабильности

**Запрашивается независимое решение по FORGE_V1_T3_STABILITY_ACCEPTANCE. Production HOLD.** Пять итоговых сценариев выполнены через установленный T3 Code 0.1.8 CLI, OpenCode 2.2.7, локальную Ollama 0.40.16 и лицензированную Maya 2026.3 UI. У каждой сцены отдельный профиль, grant и журнал. Кандидат `ee06cf4f8ef3eb16e95ccae4cefc65bc097c2bb8`, проверенная база `685b3e1a0d729bb143e2f4a021144859eced0667`. Изменения затрагивают 21 файл эксперимента. [Draft PR #39](https://github.com/VladChok/maya-toolkit/pull/39) · [Diff от базы](https://github.com/VladChok/maya-toolkit/compare/685b3e1a0d729bb143e2f4a021144859eced0667...ee06cf4f8ef3eb16e95ccae4cefc65bc097c2bb8)

| Сцена | Установленный факт | Время T3, с | MCP / native / apply |
| --- | --- | ---: | ---: |
| A | Куб в [2, 0, 0]. | 64,160 | 10 / 6 / 2 |
| B | Куб и плоскость переименованы, расположены в [3, 0, 0] и [-2, 0, 1]. | 188,003 | 17 / 15 / 6 |
| C | P032_SG назначена на 6 из 6 граней куба. | 51,023 | 8 / 6 / 2 |
| D | 4 UV плоскости map1 сдвинуты на [0.25, -0.125], одна оболочка. | 69,556 | 10 / 6 / 2 |
| E | Куб перемещён и получил материал, UV второй плоскости изменились. Прочитаны оба объекта. | 122,627 | 15 / 13 / 5 |

Каждое из 46 native-выполнений сопоставлено по request ID и операции с квитанцией хоста и оригинальным main-thread dispatcher. 17 применённых записей точно соответствуют заданиям. В каждой сцене Undo восстановил полный исходный снимок, а байты основной сцены, reference и текстуры сохранились. Квалифицирующая серия прошла с четырьмя исправленными моделью отказами до native admission. Перезапрашивать действия у модели в этих пяти диалогах не потребовалось. Точные токены, пики контекста, время Ollama, размеры ответов и промежуточные ошибки доступны по каждому запросу. Изменены системный текст и размещение модели CPU/GPU при прежних digest и окне 16 384. Базовые 159,853 с относятся к другому заданию. [QA](https://github.com/VladChok/maya-toolkit/blob/ee06cf4f8ef3eb16e95ccae4cefc65bc097c2bb8/docs/architecture/forge/code-mode-v1/stability/QA-REPORT.md) · [Performance](https://github.com/VladChok/maya-toolkit/blob/ee06cf4f8ef3eb16e95ccae4cefc65bc097c2bb8/docs/architecture/forge/code-mode-v1/stability/PERFORMANCE.md)

Отдельные native-контроли подтвердили потерю TCP ACK с одним apply, отказ записи по отозванному grant, reconnect с подтверждённым request ID, отказ чужой квитанции и остановку собственного T3 до первой операции. После аварии собственного Maya Job Object между записью и терминальным ACK восстановлена квитанция UNKNOWN, число повторов — 0. При прежнем 0xC0000409 адрес завершения находился в NVIDIA OpenGL после двух сбросов драйвера. Конкретный триггер зависания GPU остаётся неизвестным. Во время этой серии в 22 окнах Maya — 0 новых зарегистрированных падений и 0 событий восстановления драйвера. [Расследование](https://github.com/VladChok/maya-toolkit/blob/ee06cf4f8ef3eb16e95ccae4cefc65bc097c2bb8/docs/architecture/forge/code-mode-v1/stability/CRASH-INVESTIGATION.md)

Полная регрессия Windows прошла локально (147/147, 6,341 с) и в GitHub Actions (147/147, 7,390 с). Проверены 44 импортированных файла, 42 защищённых файла и 23 исходные записи реестра. GitHub Actions сообщает предупреждение о переходе upload-artifact с Node 20 на Node 24. Загрузка лога завершилась успешно. [CI](https://github.com/VladChok/maya-toolkit/actions/runs/43476247544) · [Лог CI](ci/integration-tests.log) · [Метаданные](windows-ci.json)

## Архивы и воспроизведение

- [Исходники Git-коммита](source.zip) — SHA-256 `9c31ec876cf70705d534c59269762da014f83ac9255903cc8bc4351ad0b0ee16`.
- [Native evidence](evidence.zip) — SHA-256 `a4d37acf4e654a94b63b387af4cfe4fcebff7773a2b5713bfd45e39faffa3555`. В архиве 283 файла, включая снимки сцен, квитанции, наблюдения Windows, реальные ответы модели и журнал MCP. Секреты, базы сессий и образ памяти хранятся только на машине владельца.
- [Сводка верификатора](verified.json) — привязки к пяти сессиям, числовые результаты и хеши сохранённых файлов и снимков.

На проверенной машине откройте PowerShell в каталоге распакованных исходников. Для одного теста запустите `.\Start-FORGE-V1.cmd`. Во втором терминале в том же каталоге запустите `.\Start-FORGE-V1.cmd t3-test --scenario B`. Для всей серии используйте новый каталог назначения.

```powershell
.\tools\forge_t3_suite.ps1 -OutputDirectory "$env:USERPROFILE\Documents\Codex\forge-v1-review-01"
```

Для ручной остановки используйте `.\Start-FORGE-V1.cmd revoke --session "папка сессии"`, затем `.\Start-FORGE-V1.cmd stop --session "папка сессии"`. Штатный клиент выполняет остановку автоматически. После аварии собственного процесса используйте `recover --session` и исходный request ID. В QA проверены отпечатки программ, возврат снимка после Undo и отсутствие изменений других процессов и listener. [Инструкция владельцу](https://github.com/VladChok/maya-toolkit/blob/ee06cf4f8ef3eb16e95ccae4cefc65bc097c2bb8/docs/architecture/forge/code-mode-v1/stability/OWNER.md) · [Rollback](https://github.com/VladChok/maya-toolkit/blob/ee06cf4f8ef3eb16e95ccae4cefc65bc097c2bb8/docs/architecture/forge/code-mode-v1/stability/ROLLBACK.md)

Рекомендация ORCHESTRATOR — принять серию как основание для дальнейшего теста владельца в одноразовых сценах. Вне покрытия остаются Electron UI, другие модели, долгий непрерывный прогон, UV overlap и самопересечения. Слияние, рабочая установка и пользовательские сцены остаются за границами этого review.
