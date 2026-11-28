# P00 · источники и интеграция

| Источник | Результат |
| --- | --- |
| CLEAR | Использованы штатные Controller, Favorites, поиск, PanelHost и тема работающей сборки `clear-smart-mirror-p021-6175198c410c`. Установка добавляет одну команду в пользовательский макет. |
| ToolVault | Карточка **MAYA-014** уже описывает семейство ID Map Picker. VI ID Painter продолжает эту карточку. Проверяемая ветка отделена от регистрации версии и публикации в каталоге. |
| ID Map Picker v2 | Исторический инструмент хранит девять технических ID в `id_by_vlad_chok` и делает отдельную PNG по материалу. Сохранены принцип face-vertex RGBA, группировка по материалу и совместимость миграции по точным RGB. Команда **Copy IDs from ID Map Picker** переносит данные в `VI_ColorID`. |
| VI Color P01.2 | Использована схема восьмибитных HEX-слотов `palette-v1.json`. Fill строится через тот же нативный `SourceUniformColor` в sRGB. |
| BaseColor Atlas v1.5 | Унаследовано соглашение `map1`, выборка по центрам текселей и переворот V для PNG. Для категориальной карты используется назначение целого RGB-значения, проверка площади пересечений и padding по ближайшему покрытому текселю. |
| UV Quick Tools | Панель оставляет UV Editor и UV Quick Tools штатными. Режим UV Shell получает принадлежность UV к оболочкам из Maya API, Face Loop использует нативное кольцо рёбер. |
| Adobe Substance 3D for Maya 3.0.4 и Painter Send To | Изучены установленные Maya-скрипты и документация Adobe. Их точки интеграции охватывают работу с материалами Substance и обмен ресурсами. Для синхронизации Color Selection по проекту используется локальный структурированный запрос к Python-плагину Painter. |

## Проверка Painter

На Windows обнаружены Painter 11.1.1 в Adobe Program Files и 9.1.2 в дополнительной папке приложений. Версию 11.1.1 с API 0.3.5 подтвердил запущенный процесс. В нём использованы импорт проектного ресурса `Usage.TEXTURE`, назначение `MeshMapUsage.ID`, `insert_color_selection_effect`, параметры нативного эффекта и метаданные проекта. Сохранение UID групп и эффектов проверено через Save → Reopen.

- Контракт нативных редактируемых масок. [Adobe Color Selection effect](https://experienceleague.adobe.com/en/docs/substance-3d-dev/painter-python/api/substancepainter-package/layerstack-module/layers-and-effects/colorselection)
- Запуск Python-плагина через дополнительный путь. [Adobe Load external Python plugins](https://experienceleague.adobe.com/en/docs/substance-3d-dev/painter-python/tutorials/load-external-python-plugins)
- Версия, указанная в целевой конфигурации. [Adobe Substance Painter 12.1 Release Notes](https://experienceleague.adobe.com/en/docs/substance-3d-painter/using/release-notes/version-12-1)
- Поддерживаемые штатные направления обмена. [Adobe Painter Send to](https://experienceleague.adobe.com/en/docs/substance-3d-painter/using/features/send-to)
- P04.1 проверяет поверхность по нативному `export_mesh(..., MeshExportOption.BaseMesh)` без тесселяции. Проба на 11.1.1 показала, что OBJ сохраняет исходное имя материала при переименовании Texture Set. [Adobe Painter Python export](https://experienceleague.adobe.com/en/docs/substance-3d-dev/painter-python/api/substancepainter-package/export)
