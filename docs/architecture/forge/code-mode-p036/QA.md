# P03.6 design · выполненные проверки и открытые gates

Design baseline: PR #36 head `648de2d4cae297ae4ebd549b4619a28c8c1c1ab2`.
Python 3.13 / Windows. Runtime исходники не менялись, production host не читался
и не запускался. Специализированный probe и документы — весь scope этой ветки.

## Выполнено

- **115/115 существующих unit-тестов PASS, 0 skips** из отдельного clone с
  неизменёнными source modules baseline. Это mock/protocol/source-suite, не новый
  licensed GUI Maya прогон. Локальный лог `outputs/maya-p036/regression.log`.
- Самостоятельный crash probe: три owned Python subprocess с реальным hard-kill
  на durable QUEUED/RUNNING/COMPLETED. Invocations до kill соответственно 0/1/1;
  hash chains valid, original journal bytes не изменились; live second owner denied.
  После crash оригинальный Journal ожидаемо отказывает из-за orphan `.owner`.
  Статус **EXISTING_CRASH_GAP_REPRODUCED**, не RECOVERY_PASS.
- Копии для forensic inspection имеют отдельное владение/пути, не заменяют original
  файлы. QUEUED/RUNNING становятся UNKNOWN, COMPLETED сохраняется; native replay=0.
  Incomplete/corrupt копии отказали без truncate. Исходные orphan locks не удалялись.
- Windows CRT byte-lock primitive: живой contender denied, после hard-kill
  именно owned child удалось получить lock на том же file object без unlink.
  **PRIMITIVE_PASS**, не tested LockFileEx wrapper/v2 protocol/Maya recovery.
- `python -O`/PYTHONOPTIMIZE отклоняются до запуска child: fail closed вместо
  выключения assert и ложного PASS.
- Proof проверяет LF-normalized `p031/reconciliation.py` и `p031/registry.py`
  побайтно против Git pin и включает SHA256 в summary. Случайные IDs — только
  synthetic, никаких user data/token/scene payloads в публикации.

Повторить из корня этой ветки:

```powershell
& '<Python 3.12+ вне Maya>' -m unittest discover -s tests -v
& '<Python 3.12+ вне Maya>' tests/proofs/p036_crash_probe.py --out '<новая локальная evidence папка>'
```

У `--out` нет client authority: это локальный доверенный CLI test path, не RPC.
Сырые journals/sidecars/results держать вне source Git. `summary.json` допускает
публикацию после проверки, но hash chain summary не подменяет raw evidence.
Результат замера не зависит от assertions при -O: такой режим полностью запрещён.

## Не выполнено и не разрешено

G1 — фактическая штатная регистрация в исходном owned P04 host: **NOT_IMPLEMENTED**.
G2 — production enrollment/revocation/fencing/cache authorization: **NOT_IMPLEMENTED**.
G3 — реальный Maya/Bridge hard-crash, no-share-delete/reparse/late-worker fencing,
v2 migration и recovery: **NOT_RUN / NOT_IMPLEMENTED**.
G4 — complex animation/reference/plugin native preservation profiles: **NOT_RUN**.
G5 — свежий installed inventory/private backup/restore/copy-only install rehearsal:
**NOT_RUN**. Рабочая установка не разрешалась.

Проверка официальной документации Autodesk/Microsoft подтверждает основания для
проекта, а не готовую реализацию. User scenes, paid inference, mutating RPC,
новые transports, merge PR36 и working install не входят в этот design этап.

## Изоляция параллельной разработки

После начала проверки обнаружен второй активный Codex chat с реализацией P03.6–P04
в исходном checkout. Managed worktree tool не подтвердил этот checkout, поэтому
создан отдельный local clone на pin648, куда скопированы только наши design/proof
файлы. Другие runtime patches и изменения не импортированы, не удалены и не
коммитятся этой веткой. Первоначальные design-копии в общем checkout не очищались,
чтобы не затронуть параллельное владение. Итог относится только к отдельной ветке
`design/forge-p036-design-review`; реализация в другом чате требует своего review.
