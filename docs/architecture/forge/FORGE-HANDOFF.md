# FORGE — передача следующему ORCHESTRATOR

Состояние на 3 декабря 2026 года. FRIDAY приняла пять сценариев моделирования на одноразовых сценах Maya 2026.3 с ограничениями. Рабочая Maya и merge требуют отдельного integration gate. Решение о стабильности относится к исходникам `ee06cf4f8ef3eb16e95ccae4cefc65bc097c2bb8`. Ветка этой документации — `docs/forge-closeout-20261203`. [Решение FRIDAY](https://github.com/VladChok/maya-toolkit/pull/39#issuecomment-7355682816) · [Мандат на передачу](https://github.com/VladChok/maya-toolkit/pull/39#issuecomment-7356090785)

## Первые действия

1. Получите точные исходники из GitHub. В отдельном checkout выполните команды ниже. Для чтения этих пяти документов выберите ветку документации. Для воспроизведения исходного релиза выберите SHA baseline.
2. Прочитайте [архитектуру и точки подключения](FORGE-ARCHITECTURE.md), затем [текущее состояние установленных компонентов](FORGE-STATUS.md). Перед запуском квалифицируйте изменившиеся клиентские сборки в новом тестовом профиле. Хеши установленных Maya и Bridge уже сверены на дату закрытия.
3. Сверьте [матрицу тестирования](FORGE-TEST-MATRIX.md) и [порядок дальнейших работ](FORGE-ROADMAP.md). Первое задание нового цикла — восстановить воспроизводимый клиентский preflight. Каждый следующий кандидат получает собственные SHA, журнал и решение FRIDAY.

```powershell
git clone https://github.com/VladChok/maya-toolkit.git forge-review
Set-Location forge-review
git switch --detach ee06cf4f8ef3eb16e95ccae4cefc65bc097c2bb8
git rev-parse HEAD
$python = Join-Path $env:LOCALAPPDATA 'Programs/Python/Python313/python.exe'
& $python -B tools/qa/verify_code_mode_import.py
& $python -B -m unittest discover -s tests -p 'test_*.py' -v
```

## Один тестовый сеанс на квалифицированных версиях

Из корня checkout выполните `.\Start-FORGE-V1.cmd`. Это точка подготовки отдельной лицензированной Maya и тестового профиля. Лаунчер использует `%LOCALAPPDATA%\Programs\Python\Python313\python.exe` и печатает полный путь сессии. По умолчанию результаты находятся в `%USERPROFILE%\Documents\Codex\forge-v1-owner`. Приватная стадия выбирается через `--stage`, затем `FORGE_MAYA_STAGE`, ранее подготовленную стадию или новую локальную копию. Рабочие профили и сцены не нужны для установки.

- Для автоматической проверки Codex во втором терминале выполните `.\Start-FORGE-V1.cmd accept --session "<путь сессии>"`. Проверка использует реальный app-server и stdio MCP с отключённым inference.
- Для ручного Codex на свежей сессии выполните `grant-model --session "<путь сессии>"` через тот же CMD. Лаунчер напечатает приватные CODEX_HOME и executable. В новом терминале задайте выведенный CODEX_HOME и попросите Codex выполнить `forge_health`, затем `forge_inspect`. [Формат MCP-конфига и выдача read-only grant](code-mode-v1/OWNER-GUIDE.md)
- Для T3 используйте свежую сессию и `.\Start-FORGE-V1.cmd t3-test --scenario B --session "<путь сессии>"`. CLI получает собственный проект, stdio MCP и ограниченный grant. Для всей серии используйте [проверенный сценарий PowerShell](code-mode-v1/stability/OWNER.md).
- Для ручной остановки выполните `revoke --session "<путь сессии>"`, затем `stop --session "<путь сессии>"` через CMD. Сверьте `launch.json`, статус PASS, сохранность процессов и полные snapshots. После смерти собственного процесса используйте `recover --session "<прежний путь>"`. Запрос UNKNOWN сверяется с первоначальным request ID. Откат издания внутри приватного профиля выполняется по ID текущей активации. [Порядок отката](code-mode-v1/OWNER-GUIDE.md)

## Ревизии и ветки

| Слой | Ветка GitHub | SHA на дату закрытия |
| --- | --- | --- |
| Основная ветка | main | `7c790d53a744dde17c027bee9675cd3bbc948681` |
| [Read-only, Draft #36](https://github.com/VladChok/maya-toolkit/pull/36) | experiment/forge-code-mode-p035 | `20a0ef115365233223b1ee29924783693d59dad1` |
| [Моделирование V1, Draft #38](https://github.com/VladChok/maya-toolkit/pull/38) | experiment/forge-code-mode-v1 | `b44a13ac5ddd3cbc76957c32d4ed05612385c357` |
| [T3, Draft #39](https://github.com/VladChok/maya-toolkit/pull/39) | experiment/forge-v1-t3-owner | `ee06cf4f8ef3eb16e95ccae4cefc65bc097c2bb8` |
| Проверенные архивы и журналы CI | evidence/forge-t3-stability-ee06cf4 | `75f12cc4f682aa1978737f994f7fb45339ea8fd8` |
| Исторические P01 и P02 до переноса в main | archive/forge-code-mode-p01-20261203 и archive/forge-code-mode-p02-20261203 | `b8242bc90d647c7a596ad1e1e75b437eb1361c33` и `e444771d8fd52b9fd466a0de4765c69954f957a9` |
| Семь локальных черновиков P03.6 с синтетическим crash probe | archive/forge-p036-local-design-20261203 | `ac36ce1419e293a4eafdc9d100cfe3be5faf6425` |
| Опубликованный design review P03.6 | design/forge-p036-design-review | `e6c522480392a41d219e66a345cef50819f12ffa` |

Цепочка баз PR — #39 → #38 → #36 → main. Ранние прототипы регистрации и инъекции в копии исходников, условия отказа и история измерений сохранены для исследования. При подготовке release candidate используйте scope и ограничения версионированного ABI. [История read-only trial](code-mode-trial/README.md) · [Исторические инструкции оператора](code-mode-v1/OWNER-GUIDE.md)

## Хранилища и проверка байтов

GitHub хранит исходники и ревизии. В папке Drive находятся архивные копии и исходный мандат. SHA-256 ниже вычислены по байтам, повторно полученным из Drive после загрузки, и совпали с хешами GitHub evidence. Для локальной проверки выполните `Get-FileHash -Algorithm SHA256 -LiteralPath 'путь к ZIP'`. [Папка Drive](https://drive.google.com/drive/folders/1Hsc8lRY85b_59ZNoyb9ocjUCmMhg85PR) · [Исходный Release Index](https://drive.google.com/open?id=1dwGzZmgWGTBhlvLlETsYouiRJnraJ31_)

| Файл | Байт | SHA-256 |
| --- | ---: | --- |
| [Source ZIP](https://drive.google.com/file/d/1Sdx5PFM_HU-IfRTpGq6YGoaItMXcX1oU/view?usp=drivesdk) | 4 831 051 | `9c31ec876cf70705d534c59269762da014f83ac9255903cc8bc4351ad0b0ee16` |
| [Native Evidence ZIP](https://drive.google.com/file/d/1LN_Byb5K_-3bSWoYRXoU2irnHx7Fyl84/view?usp=drivesdk) | 1 075 885 | `a4d37acf4e654a94b63b387af4cfe4fcebff7773a2b5713bfd45e39faffa3555` |

[Оригинальные архивы и квитанции на GitHub](https://github.com/VladChok/maya-toolkit/blob/75f12cc4f682aa1978737f994f7fb45339ea8fd8/docs/evidence/forge-t3-stability/ee06cf4/FRIDAY-HANDOFF.md) · [Windows CI ZIP в Drive](https://drive.google.com/open?id=176UU9ohIxUlFxbKkFnnLSAs9SAjczIlp)

## Локальное восстановление

Папка прежнего чата — `%USERPROFILE%\Documents\Codex\2026-11-10\forge-code-mode-p01-architecture-integration`. В `outputs\closeout-20261203` находятся проверенный `forge-local-heads.bundle` со всеми локальными ветками и тегами на момент снятия копии, `local-working-sources.zip` с 37 файлами и хешами, `inventory.json` с 56 архивами этапов, `related-checkouts.json` и свежий `regression.log`. В эту опись рабочих копий вошли 19 checkout репозитория в просмотренных каталогах Codex. В сторонней рабочей копии donor-pack есть собственные изменения. Они принадлежат другой задаче. В checkout эксперимента семь незакоммиченных файлов сохранены также отдельной архивной веткой. Приватные профили, журнал полномочий, сырые логи процессов и копии vendor runtime оставлены на машине владельца.

Для восстановления Git используйте `git clone -b experiment/forge-v1-t3-owner <путь-к-bundle> <новая-папка>`. Проверяйте SHA перед воспроизведением. У старой рабочей копии remote `origin` указывает на локальный `Documents\Codex\f12docs`. Для новой копии используйте GitHub URL из команды выше. Откат локального QA и разбор UNKNOWN описаны в [руководстве по откату](code-mode-v1/stability/ROLLBACK.md).
