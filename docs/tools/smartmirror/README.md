# SmartMirror V1.0

**Stable accepted**. Production QA прошёл на реальной геометрии в рабочей Maya, результат подтвердил владелец инструмента. V1.0 фиксирует принятый P02.1 без изменений исходников. Среда проверки — Maya 2026.3, Python 3.11.9, PySide6 и Viewport 2.0 на Windows.

## Запуск в CLEAR

Команда `clear_smart_mirror_p08` открывает настройки и включает жёлтую плоскость. Выберите один полигональный меш.

```python
from SmartMirror.ui import show
show().visible.setChecked(True)
```

**Apply** выполняет обычное зеркалирование. **Align & Mirror** выравнивает найденный шов перед срезом. **Use Selected Seam** принимает выделенные вершины или рёбра, если автоопределение неоднозначно. **Preview Seam** показывает кандидатов без изменения сцены. Команда `quick_apply()` доступна для прямого применения сохранённых параметров.

## История

- **P01** — кнопка CLEAR открывает исходное окно и показывает плоскость.
- **P02** — Smart Seam определяет и выравнивает существующий центральный ряд. Добавлены предпросмотр, ручной режим, проверка геометрии и одна операция Undo для Align & Mirror.
- **P02.1** — исправлена перегрузка Maya API, из-за которой проверка могла принять нормаль вершины за нормаль полигона. Для грани стандартного куба это давало нулевое скалярное произведение при неизменной геометрии. Сравнение winding до и после проекции сохраняет проверку реальной инверсии, схлопывания и переворота треугольника в n-gon.
- **V1.0** — фиксация принятых байтов P02.1 и регистрация в ToolVault как пакета категории **Model**. Запуск в Maya остаётся через CLEAR.

## Установка и откат

Активный пакет — `clear-smart-mirror-p021-6175198c410c`. На машине, где он уже активен, достаточно существующего автозапуска CLEAR. Для восстановления подготовьте ZIP с теми же байтами. Сборщик проверяет хеш каждого файла по принятому манифесту и берёт `clear/` из совместимого релиза CLEAR. Подходит рабочий P02 с идентификатором `clear-smart-mirror-p02-a2e9de6903c3`.

Из корня репозитория:

```powershell
python tools/smartmirror/build_release.py E:/CLEAR/releases/clear-smart-mirror-p02-a2e9de6903c3 tools/smartmirror/SmartMirror-P02.1-release.zip
./tools/smartmirror/p021-connect-clear.ps1 -Action Stage
./tools/smartmirror/p021-connect-clear.ps1 -Action Activate
```

`Stage` распаковывает и проверяет отдельный релиз. `Activate` переключает ожидаемый указатель P02, сохраняя существующий каталог рабочего состояния. CLEAR загрузит релиз при следующем штатном запуске Maya. `Rollback` возвращает прежний указатель из сохранённой копии. Скрипт остановится, если текущий указатель отличается от ожидаемого.

```powershell
./tools/smartmirror/p021-connect-clear.ps1 -Action Rollback
```

## QA

- [Регрессия Maya](p021-regression.json) — 3 000 проверок кубов и дополнительные геометрические случаи.
- [GUI QA Maya](p021-p02-gui-qa.json) — повторный запуск, предпросмотр, режимы шва, Undo и очистка.
- [Ложный отказ P02](p021-reproduction.json) — исходные значения winding, площади и нормалей.
- [Проверка активации](p021-activation-verification.json) — манифест, указатель, откат и контрольные суммы 395 файлов.

Повторить регрессию из корня репозитория:

```powershell
& 'E:/apps/Maya_2026/Maya2026/bin/mayapy.exe' tests/smartmirror/run_regression.py smartmirror-regression.json
```

Для GUI QA распакуйте проверенный релиз во временный каталог. Создайте внутри него `sandbox/profile` с пустым файлом `.clear-isolated`. В отдельном процессе Maya задайте `MAYA_APP_DIR` и `CLEAR_PROFILE` равными этому профилю, `CLEAR_SMART_MIRROR_ISOLATED=1`, `MAYA_SKIP_USERSETUP_PY=1`, `CLEAR_AUTOSTART_DISABLED=1`, `CLEAR_PHASE=P03`, `SMART_P02_RELEASE` равным корню тестового релиза, `SMART_QA_TESTS` равным каталогу `tests/smartmirror` и `SMART_QA_ROOT` равным временному каталогу с копией layout под именем `p02-layout.json`. Запустите `run_gui.py` через Maya `-command`. Тест создаёт синтетические меши и завершает свой экземпляр Maya после записи отчёта.
