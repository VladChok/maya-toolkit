# TOOLVAULT NATIVE — G4 EXP-A / EXP-B FEASIBILITY SPECIFICATION

**Source:** Windows Architect message provided to FRIDAY in chat.  
**Status:** DESIGN ONLY / TAKE=0 / FOR INDEPENDENT REVIEW.  
**Provenance:** Transcribed from the full specification supplied in the conversation, not independently authenticated against an original local file. This specification does not authorize implementation or execution.

Основа — условно принятый [контракт G4-D1.2](https://github.com/VladChok/maya-toolkit/blob/a2dd10c2ec631950e213e8f42476abd62f12bf7b/handoffs/toolvault-native-g4-d1/G4-D1-SECURITY-CONTRACT.md). Эта спецификация не разрешает реализацию или запуск.

## Общие prerequisites

До отдельного execution grant закрепить Windows/CPython tuple, хэши fixtures, полный список случаев, реальные SID/logon/session и process-instance identities, права на handles, частные корни и абсолютные deadlines. Использовать disposable Windows VM без owner data, обычный CPython и фиксированные безвредные payloads. Учётные записи, VM и права должны быть заранее подготовлены по отдельному разрешению.

Предлагаемый feasibility-набор: **9 observer cases EXP-A и 35 transport cases EXP-B**, без повторов. Общая подготовка — максимум 120 секунд, включая старение stale specimens; каждый case — максимум 20 секунд. Потолок набора: **1 000 секунд — 16 минут 40 секунд**. Это отдельный feasibility-набор, который не заменяет остальные обязательные случаи D1.2.

## EXP-A — RWH oplock / kernel FileIo

Цель: проверить, может ли выбранный механизм доказать незавершённую синхронную image-open операцию внутри конкретного `CreateProcessW`.

Restricted guard удерживает RWH oplock только частной копии CPython. Отдельные observer и guardian управляют собственным NT Kernel Logger в привилегированном disposable-VM контексте; они независимы от faulted actor. Probe не получает tracing privileges. Коллизия trace session запрещает запуск.

Измеряемый witness:

- Зарегистрированные attempt, PID/birth/TID, target file identity, Jobs и handles.
- Аудированный единственный caller без промежуточного target read.
- Согласованные FileIo begin/TTID/IRP и oplock break с `ACK_REQUIRED`.
- Причинно установленный удерживаемый интервал, затем release, соответствующий `OpEnd`, native return либо доказанное cancellation/retirement.
- Event timestamps и калибровка часов, raw trace, loss counters, полное drainage и учёт всех owned targets.

API-enter marker, process-start event и отсутствие доставленного return не удостоверяют pending. Поздно доставленный `OpEnd`, показывающий завершение до STOP, опровергает такой witness.

| Milestone | Предлагаемый предел |
|---|---|
| Arming | `t0+2` |
| Witness и STOP | Не позднее `t0+4` |
| Barrier release | Немедленно при STOP |
| Retirement request | До `STOP+5` |
| Q либо INCOMPLETE | До `STOP+10` |
| Diagnostic cleanup / evidence | До `t0+20` |

Девять случаев: calibration; missed begin; actual event loss; wrong TTID; foreign target; observer death; unproved guard release; pre-entry pause; delayed result delivery. Последние два обязаны отклоняться как native-pending evidence. Реальная потеря ETW должна возникнуть в пределах утверждённой нагрузки; нулевая потеря не удовлетворяет этому negative case.

Guardian независимо освобождает guard, останавливает только собственную trace session и завершает attested owned actors. Запрос termination не означает exit. Retirement может выиграть гонку; непрозрачный результат сохраняет INCOMPLETE.

## EXP-B — local reverse Named Pipe

Цель: проверить настоящий путь аутентификации при **P = restricted probe/server**, **C = trusted collector/client**.

Endpoint — local-only, один instance, unpredictable bootstrap binding, first-instance collision refusal. Закрепить точный protected DACL из D1.2: P `0x0012019f`, C `0x00120083`; C не получает instance-creation, generic-write, token-duplication или owner-root права.

Для каждого полностью прочитанного сообщения P проверяет kernel client PID и зарегистрированный PID/birth/image/retained handle, затем identification token: SID C, AuthenticationId, Windows session и impersonation level. Связь «прочитанное сообщение → проверенный контекст» сериализована. Checked `RevertToSelf` обязателен до эффектов.

C до передачи проверяет реальный server instance, owner P и точный DACL. Клиентский вызов `GetNamedPipeServerProcessId`, доступность process/token queries и минимальные query/synchronize rights — обязательные capability probes. Отказ не разрешает расширять права.

После source authentication проверяются canonical frame, session/epoch/nonce/sequence, host/root/pins, freshness и BEFORE→Q→AFTER binding. Проверка BEFORE не кешируется для AFTER.

Набор: три positives/separation controls и 32 BEFORE/AFTER negatives D1.2, включая wrong SID/instance, endpoint squat, weak DACL, denied identification, forgery с пересчитанным digest, replay, stale и неверные bindings.

Оракулы:

- Rejected BEFORE: ноль protected-session writes и новых payload admissions.
- Rejected AFTER: ноль CLEAN_EXIT, final-AFTER success, удаления и следующего admission.
- Архивный JSON и SHA-256 отдельно не удостоверяют отправителя. Повторный импорт не восстанавливает authority. Durable provenance требует отдельно принятого контракта trusted evidence custody либо collector signatures.
- Host↔VM delivery этим локальным экспериментом не принимается.

## Решения FRIDAY

| Опция | Последствие |
|---|---|
| Принять 20-second outer budget для feasibility cases | STOP+5/+10 сохраняются; последние секунды используются для диагностики и evidence |
| Сохранить 10 секунд | Полный STOP envelope остаётся HOLD до пересмотра scope |
| Принять 85 минут как потолок будущего полного suite | Отдельный последующий execution grant; feasibility-набор остаётся ограничен 16:40 |
| Отложить 85-minute suite | Полная приёмочная кампания остаётся HOLD |
| Принять fixtures/privilege topology условно | Подготовка и выполнение требуют отдельных закреплённых разрешений |

**STOP conditions:** отсутствующий witness, trace collision/loss, неизвестный target, observer/guardian failure, непроверенное release/exit, identity-query denial, reversion failure, authentication/binding failure или превышение любого cap. Ожидаемый negative PASS требует правильного отказа **и независимой завершённой fixture cleanup**; сам недействительный artifact ничего не сертифицирует. Неожиданный результат останавливает кампанию.

**Переход к G4-I2:** только после независимой приёмки фактических EXP-A/EXP-B artifacts, подтверждения всех обязательных capabilities, отсутствия injected substitutions и отдельного FRIDAY grant на закреплённый implementation scope. Недоступный обязательный case сохраняет HOLD.

**Никаких изменений или запусков не выполнено. STOP FOR FRIDAY REVIEW.**
