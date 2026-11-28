# VI ID Painter V1.0 для Python-агентов

Проверенная конфигурация — Maya 2026.3, Substance 3D Painter 11.1.1, Painter Python API 0.3.5. Добавьте `scripts` из комплекта в Python-путь приложения или используйте [штатную установку](README.md). Maya-операции выполняются на основном потоке Maya либо в инициализированном `maya.standalone` под `mayapy`. Painter-операции выполняются во встроенном Python при загруженном проекте. `protocol` можно использовать из обычного Python для отправки уже готового пакета.

## Проверенный путь без панели

Выделите в Maya все меши материала, включая скрытые меши с тем же назначением. `targets` сопоставляет полные пути mesh shapes со списками индексов граней. Для выбора из текущей сцены используется `maya_scene.selected_faces(mode)` с режимами `Face`, `UV Shell`, `Mesh Shell`, `Face Loop` или `Object`.

```python
from VIIDPainter import maya_scene as scene, bake, protocol

targets = scene.selected_faces("Object")
color = protocol.ColorID.new("Fabric", (54, 112, 186))
scene.save_color(color)
painted_faces = scene.paint(targets, color.id)

material = "VI_Synthetic"  # имя материала Maya
texture_set = "VI_Synthetic"  # точное имя Texture Set в Painter
targets = scene.complete_material_targets(material)
scene_id, colors, triangles, faces = scene.bake_input(targets)
bundle, manifest = bake.export(
    triangles, colors, faces=faces, scene_id=scene_id, material=material,
    texture_set=texture_set, uv_set=scene.UV_SET, resolution=512,
    padding=8, output=r"C:\QA\ID_Bakes",
)
```

Создавайте цвет один раз. При повторном запуске используйте ID из `scene.palette()`. `paint(targets, None)` очищает ID выбранных граней. `save_color` и `paint` меняют сцену, поддерживают отмену и не сохраняют файл. `export` возвращает каталог и JSON-совместимый манифест. Каталог содержит `VI_ColorID.png` (RGB8), `VI_ColorID.json` и `VI_Surface.jsonl.gz`. Поддерживаются 512, 1024, 2048, 4096 px и padding 4, 8, 16 px.

В Painter откройте нужный `.spp` и подключите установленный мост через **Edit → Connect VI ID Painter**. Программный эквивалент этой команды проверен внутри запущенного Painter через QAction `vi_id_bridge.receiver.actions[0].trigger()`. Python-отправка из другого процесса использует тот же `VI_ID_PAINTER_BRIDGE` в окружении либо стандартную локальную папку.

```python
from VIIDPainter import protocol

root = protocol.bridge_root()
target = protocol.connection(root)
# Сверьте target["project_path"], target["project_id"] и Texture Set.
request = protocol.submit(root, bundle, target)
reply_file = request / "reply.json"
```

Дождитесь `reply_file` с ограниченным таймаутом вне GUI-потока Painter, затем прочитайте `protocol.read_json(reply_file)`. `status="applied"` сопровождают `texture_set`, `created`, `updated_masks`, `unchanged`, `warnings`. `status="error"` содержит `message` и иногда `faces`. `submit` подтверждает постановку запроса, а сохранение проекта выполняется отдельно. Не повторяйте отправку вслепую при таймауте. Сначала проверьте исходный ответ, сеанс и открытый проект.

## Проверенные и неподтверждённые вызовы

| Точка входа | Статус и назначение |
| --- | --- |
| `maya_scene.selected_faces`, `save_color`, `paint`, `complete_material_targets`, `bake_input`, `bake.export` | `VERIFIED` в Maya QA и `mayapy` на синтетике и копии Clown |
| `protocol.connection`, `protocol.submit`, `protocol.read_json` | `VERIFIED` на настоящем мосте Painter 11.1.1 |
| `painter_sync.apply_bundle(directory)` | `VERIFIED` внутри Painter, включая инъекцию ошибки. Обычно вызывается мостом. Возвращает поля результата без `status` |
| `integration.install_clear()`, `show()`, `uninstall_clear()` | `VERIFIED` в Maya GUI с CLEAR. Используются для установки, открытия и снятия панели |
| Самостоятельный сетевой вызов, CLI, MCP, Forge `cap.exec`, headless Painter | `NOT_VERIFIED`. Поставка не объявляет такие точки входа |
| Painter 12.1.2 | `NOT_TESTED` |

## Восстановление и ограничения

- `protocol.Conflict` при Bake содержит `faces` и `add_to_selection`. В Maya можно выделить их через `scene.select_components(error.faces, keep_selection=error.add_to_selection)`. Исправьте выбор, UV или ID и заново соберите пакет. Сверьте `manifest["subpixel_components"]` и `protocol.subpixel_warning(manifest)` до отправки.
- При смене проекта или истёкшем heartbeat сначала подтвердите `.spp` и Texture Set, подключите мост заново и получите новый `connection`. При конфликте геометрии или UV загрузите соответствующий меш в Painter и повторите Bake. Пересечения UV разных ID блокируют Bake, совпадающие ID могут быть застаканы.
- При сбое применения мост восстанавливает карту, привязки и управляемые слои. Кандидат PNG может остаться неиспользуемым ресурсом. После устранения причины проверьте проект и повторите Send. Пользовательские материалы и маски проверяйте перед сохранением.
- Один обычный тайл `1001`, `map1`, один материал на запрос, локальные меши без instances и references. V1.0 не включает UDIM и Quick Paint. Первый полный экспорт Base Color после Reopen имеет известное ограничение Painter. Для пересчёта выключите и снова включите **Artist Mask Paint**. Точность ID Map проверяется отдельно. [Совместимость](COMPATIBILITY.md)
