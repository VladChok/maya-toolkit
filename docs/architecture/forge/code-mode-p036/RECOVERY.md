# Crash reconciliation — проект и границы доказательства

**Production recovery NOT_IMPLEMENTED.** P03.3 F05 доказывает lost ACK после QUEUED,
не аварийное завершение Maya/Bridge и не возврат orphan-lock. Request ID не переисполняется.

## Стратегия owner lock и fencing

Текущий Journal использует O_EXCL `.owner`: hard-kill оставляет файл. Нельзя
восстанавливать доступ TTL-удалением, unlink по одному PID или игнорированием lock.
Для нового format v2 предлагается стабильный owner-only lock file с Windows
exclusive byte-range lock на открытом handle (не inherited). Metadata рядом:
process creation time/PID/host_instance и journal_generation — диагностика,
не само право владения. До любых journal writes нужен успешный kernel lock.
Lock file нельзя unlink/recreate: иначе два handle могут владеть разными file
objects по одному пути. Нужны no-share-delete и проверка reparse/file identity;
замена/недоступность пути — HOLD, не создание второго owner namespace.

[LockFileEx](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-lockfileex)
и [process creation time](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getprocesstimes)
дают нужные primitives, но их crash/release поведение, contention и fail modes
ещё требуют нативного Windows теста. PID переиспользуется; open handle и проверенный
process identity не заменяются сохранённым числом. Lock failure/access denied не
разрешают steal. Старый v1 `.owner` сохраняется как evidence: v1 journal только
offline read/review, без in-place миграции и автоматического удаления.

Новый journal_generation выделяется owner-ом при initialization, commit/fsync
предшествует admission/listener enable. Request ledger и worker completion
содержат generation+execution_nonce; late callback от предыдущего executor не
публикует результат в новом owner. Другой живой Maya process может продолжать
read после Bridge crash: новый host не начинает native work, пока handshake со
старым session/dispatch fence не подтвердит idle; невозможно доказать — HOLD.

## Состояния после перезапуска

| Последняя durable запись | Действие reconciliation | Native replay |
| --- | --- | --- |
| Нет записи / неизвестно, был ли ACCEPTED fsync | NOT_FOUND_UNKNOWN; пользователь видит неизвестность, исходный ID не отправляется снова | Запрещён |
| ACCEPTED / QUEUED | UNKNOWN_RESTART, queue не восстанавливается; old request status-only | Запрещён |
| RUNNING | UNKNOWN_EXECUTION; сохраняется result uncertainty и preservation NOT_VERIFIED | Запрещён |
| Terminal COMPLETED/FAILED/CANCELLED, полная chain | Возвращать только сохранённый receipt при отдельном recovery auth и disclosure check | Запрещён |
| Частичная строка/плохой chain/disk error/неподтверждённый owner | JOURNAL_HOLD; сохранять bytes и diagnostic digest; не truncate/prune/normalize | Запрещён |

Нельзя гарантировать exactly-once завершение по durable RUNNING: crash между
вызовом Maya API и commit результата оставляет неизвестность. Цель — at-most-once
dispatch для исходного ID и честный UNKNOWN, а не «успешное» автоматическое лечение.
Даже новый ID для той же операции после UNKNOWN требует явного решения владельца,
нового consent/baseline и доказанного отсутствия старой выполняющейся работы.

Завершение original in-flight worker после timeout допускает UNKNOWN→terminal
только в том же executor/generation с действующим execution_nonce. Новый процесс
не синтезирует original completion. Revoke/scene change удерживает disclosure,
даже если физический результат уже был вычислен.

## Crash matrix и required evidence

Отдельные disposable GUI Maya и Bridge child PIDs, новая синтетическая сцена.
Барьеры: до ACCEPTED, после fsync ACCEPTED, после QUEUED до ACK, перед RUNNING,
после RUNNING до handler, внутри handler, после вычисления до terminal fsync,
после fsync до ответа, cancel/revoke overlap, torn append, disk full, delayed
old callback и два конкурирующих owner. По каждому — Maya-only kill, Bridge-only
kill, оба, плюс ordinary close control. Ни одного kill working Maya.

Артефакты: exact source/runtime/SHA, process creation identity и owned kill receipt,
оригинальные journal bytes+chain, native invocation log отдельно от ledger, lock
ownership/fence history, recovery replies и absence of replay, независимый oracle
сцены и original scene/dependency hashes. Доказательство состоит из сопоставления
всех источников, а не одной строки UNKNOWN/exit0.

## Что проверяет P03.6 offline proof

`tests/proofs/p036_crash_probe.py` запускает реальный текущий Journal/Executor в
owned Python child, останавливает его только после durable QUEUED/RUNNING/COMPLETED
barrier, hard-kill через Popen handle, затем проверяет orphan lock refusal и
неизменные bytes. Считает actual marker invocation 0/1 и валидирует hash chain.
Это **reproduction существующего crash gap**, не реализация v2 и не Maya test.
Нативная complex-scene/crash матрица выше остаётся NOT_RUN.

Дополнительно выполняется отдельный Windows CRT `msvcrt.locking` primitive probe:
живой contender denied, после hard-kill owned child тот же стабильный file object
можно залочить без unlink. Это не тест предлагаемого LockFileEx wrapper, no-share-delete,
reparse/fencing/v2 migration или восстановления Maya. Все эти gates остаются NOT_RUN.
Proof сверяет LF-normalized runtime modules с baseline `648de2d4…`; `-O` и
PYTHONOPTIMIZE отклоняются, чтобы assertions нельзя было отключить и получить ложный PASS.
