# UV Quick Tools P02

Компактная панель PySide6 для Maya 2026.3. CLEAR открывает её в существующем плавающем workspace control. Автозапуск CLEAR и его конфигурация релиза не требуют изменений.

## Нативные команды Maya

| Кнопка | Обработчик UV Toolkit | Поведение |
| --- | --- | --- |
| Linear Align | `performLinearAlignUV` | В компонентном режиме вызывает `texLinearAlignUVs` или `texAlignShells linear` в режиме оболочек. |
| Orient Shells | `UVOrientShells` | Передаёт выделение в `texOrientShells`. |
| Stack and Orient | `uvTkDoStackAndOrient` | Выполняет `texStackShells {}` и `UVOrientShells` в одном Undo. Maya центрирует выбранные оболочки, включая несовместимые. |
| Orient to Edges | `texOrientEdge` | Использует выделенные рёбра. |

Обработчики сверены по живым контролам UV Toolkit и Echo All Commands в Maya 2026.3. Исходный инструмент восстановлен из файла, который открывает установленный CLEAR. Коммит `ab68fda3c4588681ab70750b1febe3aa98cb3d55` содержит историческое досье.

## Проверки

Запустите из PowerShell 7 с указанной Maya и каталогом для изолированных профилей и результатов.

```powershell
./qa/launch.ps1 -MayaExe $MayaExe -EvidenceDir $EvidenceDir -ClearRelease $ClearRelease -Scale 1
./qa/launch.ps1 -MayaExe $MayaExe -EvidenceDir $EvidenceDir -ClearRelease $ClearRelease -Scale 2
```

Ключ `-VerifyInstalledClearSource` сверяет байты источника CLEAR с кандидатом и загружает панель по пути, записанному в штатном CLEAR. Без ключа smoke-тест CLEAR направляет адаптер на тестовый файл только в памяти тестовой Maya. Для прогона без CLEAR опустите `-ClearRelease`. Скрипты создают синтетические меши с дополнительным UV Set и материалом и сохраняют журнал, PNG и скриншоты. Итоговая строка `DONE` означает успешный прогон. Диалоги выбора файла и цвета в тесте получают заданные ответы, экспорт PNG выполняет Maya.

## Установка и откат

Закройте плавающую панель и сохраняйте открытую сцену штатным способом перед следующим запуском Maya. В типовой установке путь берётся из `SOURCE` адаптера CLEAR. Укажите абсолютные пути назначения и резервной копии.

```powershell
& $MayaPy ./deploy.py install $InstalledUvQuickTools $Backup
& $MayaPy ./deploy.py rollback $InstalledUvQuickTools $Backup
```

Backup P02 имеет SHA-256 `d2b5f9cc2977651e56a8c391bcd13a63e8b464f1682de9fe6792bff27ad375d2`. Текущие байты и копия проверяются до записи. Замена выполняется через временный файл в том же каталоге. Откат возвращает исходные байты только поверх этой сборки P02. Для обновления загруженного модуля откройте новую сессию Maya.
