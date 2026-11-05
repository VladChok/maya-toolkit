# FORGE 3D для художника

Запускайте `tools/forge_artist/artist.py` интерпретатором Python контроллера с флагом `-I`. Установленная на QA-копию профиля команда добавляет утверждённые путь и SHA конфигурации автоматически. При прямом запуске укажите их перед действием. Параметры действий передаются обычному FORGE CLI. Команда без аргументов показывает список основных действий.

```powershell
& $python -I $artist --config $qaConfig --config-sha256 $configSHA diagnose $glb --source-sha256 $sourceSHA
& $python -I $artist --config $qaConfig --config-sha256 $configSHA inspect $scene --contract-sha256 $sceneContractSHA
& $python -I $artist --config $qaConfig --config-sha256 $configSHA preserve $avocado
& $python -I $artist --config $qaConfig --config-sha256 $configSHA repair $job --approve-plan $approvedDigest
& $python -I $artist --config $qaConfig --config-sha256 $configSHA export $job
```

Возьмите SHA из проверенной квитанции. В ответе появятся ID задания, замечания, предложенные операции, пути отчёта и листа ракурсов. Если нужен ремонт, сравните перечисленные объекты и значения с запросом. Запускайте `repair` только с digest плана, согласованного для этой копии. Статус `READY_TO_EXPORT` позволяет вызвать `export`. После переноса готовой поставки проверьте её через `verify DIRECTORY --manifest-sha256 SHA`. Для диагностического пакета с BaseColor используется `verify-diagnostic JOB DIRECTORY`. Откат выполняется командой `rollback JOB`. При HOLD причина печатается в терминале, код завершения — 2.
