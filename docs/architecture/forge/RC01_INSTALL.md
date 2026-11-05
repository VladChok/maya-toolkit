# UNIFIED_3D_AGENT_RC01 · локальный запуск
Проверенное окружение — Windows, отдельная Maya 2026.3 / mayapy и MtoA, отдельно установленный Blender с Python и NumPy, управляющий Python 3 с Pillow и NumPy; для mayapy нужны модули NumPy и Pillow, совместимые с его ABI. Используйте проверенные локальные сборки. Требуется свободное место для независимых копий и 31 изображения на захват. Один долгий процесс ограничен 900 секундами. Внутренние имена Maya могут достигнуть лимита длины Windows-пути, поэтому используйте короткий локальный корень, например `C:/QA/jobs`.

1. Распакуйте RC в отдельный локальный каталог или поместите рядом checkout двух Draft PR. Структура архива содержит `maya-toolkit/scripts`, `maya-toolkit/tests`, `mesh-scout/p09/payload/maya`, примеры и отчёты. Сверьте файлы с манифестом RC и внешним SHA архива. Handoff и итоговый отчёт содержат привязки к PR.
2. Откройте **новый терминал**. Определите `$root` как абсолютный путь к распакованному RC и задайте `$env:PYTHONPATH = Join-Path $root 'maya-toolkit/scripts'`. Для команд `python` используйте управляющий Python. Каталог модулей mayapy задаётся отдельно.
3. Скопируйте `forge-host.example.json` в доверенный каталог за пределами jobs и входных ассетов. Укажите абсолютные пути к jobs, mayapy.exe, Blender, каталогу mesh-scout и одобренным зависимостям mayapy. Впишите подтверждённые SHA-256 файлов mayapy.exe, лежащего рядом maya.exe и blender.exe. Их можно сверить через `Get-FileHash -Algorithm SHA256`. Значения — нижний регистр. У хоста должен быть доступ к выделенному короткому каталогу на локальном диске NTFS. После первого запуска конфигурация привязана к заданию побайтно.
4. Перед запуском проверьте `python -m maya_toolkit.forge --help`. Следующие примеры предполагают `$config` — путь к вашей копии JSON. Загружайте только код двух закреплённых checkout. Установка в пользовательские shelves, scripts и prefs не требуется.

~~~powershell
python -m maya_toolkit.forge --config "$config" inspect "$root/examples/ForgeBrackets.glb"
python -m maya_toolkit.forge --config "$config" status "$jobId"
# После просмотра Artist_Report.md и согласия на его точный plan ID
python -m maya_toolkit.forge --config "$config" repair "$jobId" --approve-plan "$approvedDigest"
python -m maya_toolkit.forge --config "$config" export "$jobId"
python -m maya_toolkit.forge --config "$config" verify "$deliveryDir" --manifest-sha256 "$deliveryPin"
python -m maya_toolkit.forge --config "$config" open-copy "$deliveryDir" --manifest-sha256 "$deliveryPin"
~~~

Для локального Avocado GLB используйте `preserve "$asset"`. Для сцены старого Mesh Scout требуется весь запечатанный пакет и `--contract-sha256` на `Portable_Clean.mb`. Для локального захвата Bridge используйте `inspect-received "$trustedImportsRoot" "$receiverJobId" --receipt-sha256 "$receiptPin" --source-sha256 "$sourcePin"`; можно явно добавить `--preserve`. Доверенные SHA берутся из журнала оператора. Доставка FORGE возвращает job ID; pin манифеста лежит в `state.json → pins.delivery["Delivery.json"]`. Канонический архив и этот pin передаются отдельно. При получении архива распакуйте его в стабильный короткий каталог, вызовите verify/open-copy и открывайте выданную Review.mb. Файлы текстур должны оставаться на месте. После следующего переноса повторите обе команды.

**Восстановление.** `resume JOB` перепроверяет зафиксированные байты. `rollback JOB` отзывает локальную выдачу. Уберите ранее переданные копии из собственного производственного оборота отдельно. Для смены ассета, профиля или хоста начните новое задание. Контактный лист служит материалом для отдельного художественного просмотра.
