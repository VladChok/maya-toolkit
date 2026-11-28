# Изменения VI ID Painter

## V1.0 · 28 ноября 2026 года

- Назначение Color ID в CLEAR в режимах Face, UV Shell, Mesh Shell, Face Loop и Object. Палитра, Pick ID, Select by ID, Clear ID, Preview и Undo/Redo. Данные хранятся в отдельном Color Set `VI_ColorID`.
- Прямой Bake по UV в RGB8 PNG с манифестом и снимком поверхности. Проверки неполного Texture Set, UV, геометрии, непокрашенных граней и пересечений. **Select Errors** и предупреждения о subpixel faces.
- Send в активный Texture Set. Нативные Color Selection и Fill с Base Color, обновление карты и масок, сохранение пользовательских правок и откат при сбое синхронизации.
- Целевой QA-прогон закреплён на Painter 11.1.1 с Python API 0.3.5. Приёмка FRIDAY `V1.0_ACCEPTED_WITH_LIMITS`. Первый побитовый экспорт полного Base Color после Reopen имеет известное ограничение Painter.
- Версия относится к существующей карточке ToolVault **MAYA-014**. Установка и откат используют штатные точки входа CLEAR и Python-плагинов Painter.

[Матрица совместимости](COMPATIBILITY.md) · [Установка и откат](README.md)
