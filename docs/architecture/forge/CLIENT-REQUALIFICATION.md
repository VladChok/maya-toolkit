# Квалификация клиентских сборок FORGE

Исходная точка — `ee06cf4f8ef3eb16e95ccae4cefc65bc097c2bb8`. Профиль `baseline` содержит пины предыдущей приёмки. Явный профиль `rq-20261203` предназначен для испытания новых сборок. Совпадение SHA разрешает переход к испытанию. Приёмка кандидата принадлежит FRIDAY.

Из корня checkout на Windows выполните:

```powershell
.\Start-FORGE-V1.cmd preflight --client-profile baseline
.\Start-FORGE-V1.cmd preflight --client-profile rq-20261203
```

Команда возвращает JSON с SHA-256 файлов, версиями найденных CLI, данными локальной Ollama и digest devstral. Код 0 означает совпадение пинов и доступность метаданных модели, 2 означает HOLD. Исторический профиль на обновлённой машине должен вернуть 2. Preflight не запускает Maya и не вызывает модель.

Для каждого native-испытания подготовьте отдельную сессию. В первом терминале укажите полный путь к проверенной приватной стадии и новый каталог сессии.

```powershell
.\Start-FORGE-V1.cmd start --stage $stage --root $qaRoot --session $session
```

Во втором терминале выполните одну команду для этой сессии. Для следующего испытания создайте новый каталог и новый host.

```powershell
.\Start-FORGE-V1.cmd accept --client-profile rq-20261203 --root $qaRoot --session $session
.\Start-FORGE-V1.cmd t3-test --client-profile rq-20261203 --scenario A --root $qaRoot --session $session
.\Start-FORGE-V1.cmd claude-check --client-profile rq-20261203 --root $qaRoot --session $session
```

Codex app-server работает без inference. Проверяются каталог, права, повторный ID, квитанция после нового процесса Codex и снимок после Undo. T3 CLI использует OpenCode и локальную devstral для выбранного сценария. Claude Code использует собственный каталог конфигурации, локальную Ollama и право `scene.inspect`. Второй процесс Claude запрашивает статус по исходному ID. Следы CLI и каталоги профилей остаются приватными.

Проверяйте одновременно результат клиента и `launch.json` хоста. Незарегистрированный listener завершает сессию с HOLD. Для UNKNOWN используйте первоначальную квитанцию. Для перехода к рабочей Maya или merge требуется отдельная приёмка FRIDAY.
