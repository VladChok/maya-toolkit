# RizomUV Bridge v1.2.0

Стабильная сборка P02.2 для Windows, проверенная в Maya 2026.3 с RizomUV Real Space 2025.0.117 и Autodesk FBX 2020.3.9. Исходники в `scripts/RizomBridge` совпадают по SHA-256 с принятой установленной сборкой.

## Запуск и обмен

Откройте **CLEAR → UV → Rizom Bridge**. Существующая команда CLEAR:

```python
from RizomBridge import RizomUVBridge
RizomUVBridge.run()
```

Требуются Maya, её `mayapy`, плагин `fbxmaya` и установленный RizomUV с CRizomUVLink. SDK поставляется с RizomUV. Выберите меши, группу или компоненты и нажмите **Export**. Bridge экспортирует временные меши `RIZ_000001` и далее, привязанные к UUID оригиналов. После `SESSION READY` сохраните FBX в RizomUV в ту же сессию и нажмите **Import** в Maya. Для именованной сцены Bridge восстанавливает сопоставление из метаданных. **IMPORT FBX** позволяет явно сопоставить источник и цель.

## Topology Preflight и Select Errors

Перед запуском Link проверяются non-manifold edges и vertices, lamina faces, недействительные edges и vertices, а также диагонали тесселяции, совпадающие с существующими рёбрами. При дефекте Bridge показывает `EXPORT ERROR` и список компонентов. **Select Errors** повторно проверяет те же меши по UUID и выделяет актуальные компоненты в Maya. Исправьте компоненты в Maya и снова запустите экспорт. Preflight геометрию не меняет.

Отказ `ZomLoad` отображается с сообщением RizomUV. Он останавливает операцию до любого `ZomSave`, включая чтение топологии через `Save(Data=True)` и сохранение после **Export and Pack UVs**. Чистый preflight не гарантирует, что RizomUV примет каждый FBX. После принятого Load Bridge сверяет данные топологии перед завершением сессии.

## Проверка и откат

- [QA evidence](qa-evidence.json) и [история изменений](CHANGELOG.md).
- Тест рабочего процесса использует синтетические меши и отдельный экземпляр RizomUV. Перед запуском задайте `MAYA_APP_DIR` на пустую тестовую папку. Выполните из корня репозитория:
  - `python -B tests/rizom_bridge/test_link_worker.py`
  - `mayapy -B tests/rizom_bridge/run_preflight.py`
  - `mayapy -B tests/rizom_bridge/run_round_trip.py --rizom "<path-to-rizomuv.exe>"`
- [Откат на P02.1](../../../tools/rizom_bridge/rollback.ps1) восстанавливает только два файла, изменённых в P02.2. Путь к папке установленного пакета передаётся через `-Target`. Скрипт сверяет исходные и конечные SHA-256. Запускайте, когда Bridge не выполняет обмен. Чтобы новая версия кода загрузилась, откройте Bridge в свежем процессе Maya.
- ToolVault сохраняет одну семью **MAYA-015**. Запуск остаётся в CLEAR.
