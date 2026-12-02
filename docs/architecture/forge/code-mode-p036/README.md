# P03.6 · Production Admission Design

13 ноября 2026. **DESIGN_CANDIDATE; PRODUCTION_ADMISSION=DENIED;
WORKING_MAYA_INSTALL=HOLD; PR36_MERGE=HOLD.** Это проект допуска и проверок,
не реализация production RPC/auth/recovery и не разрешение читать пользовательские сцены.

## Основание и границы

Официальный [FRIDAY handoff](https://github.com/VladChok/maya-toolkit/pull/36#issuecomment-6853532124)
на PR #36, source/evidence head `648de2d4cae297ae4ebd549b4619a28c8c1c1ab2`.
Ранний [review](https://github.com/VladChok/maya-toolkit/pull/36#issuecomment-6850534315)
и [F05 follow-up](https://github.com/VladChok/maya-toolkit/pull/36#issuecomment-6850676321)
сохраняются как отдельные решения. P03.4 принята только isolated; P03.5 — benchmark
with limits; F05 закрывает лишь abortive TCP close после durable QUEUED до ACK.
Ни одно из этих решений не подтверждает hard-crash recovery или production auth.

P03.6 отвечает на пять следующих задач: штатная read-only регистрация в существующем
Bridge; выдача/проверка/отзыв полномочий; crash reconciliation; сохранность сложных
сцен; отдельная установка/откат. Токены, новый DSL, платные model calls и очередной
benchmark эффективности не входят в этап. Local Planner не относится к этому проекту.
Установленные Maya/Bridge, пользовательские сцены, prefs и безопасность не меняются.

## Точные исходные seams

| Путь относительно source pin | Что существует | Чего это не доказывает |
| --- | --- | --- |
| `scripts/maya_toolkit/code_mode/p033/service.py:stage_service` | SHA-pinned staging с replace_once и четырьмя read routes в disposable P04 | Штатный extension API или разрешённая рабочая установка |
| тот же `ReadRoutes.issue_client/handle` | Два случайных in-memory ticket, ticket→Principal | Независимая enrollment, срок, отзыв, persistence или production scope |
| `p031/registry.py:Registry.validate` | Закрытые пять операций, default production DENY | Production allowlist нельзя включить удалением isolated guard |
| `p031/reconciliation.py:Journal` | fsync journal/hash chain, O_EXCL `.owner` | Освобождение orphan sidecar после hard-kill |
| тот же `Executor.submit/run_next/status` | Один immutable payload на ID, owned receipts, UNKNOWN, без queue replay | Новый epoch/auth, восстановление из crash и сохранность arbitrary plugins |
| `p032/hook.py:ReadQueueHook` | Исходный timer, main-thread check, close | Безопасность второго timer/commandPort или startup patch |

P04 inputs из `p033/service.py:P04_PINS`: server.py SHA256
`96d7cc8b6b34f1fbf5bb9d0266118cb91614815de5a2c82ccac4df1f87ceae37`, adapter.py
`da17ee7e8f873c4a6d552b866d9499d5abbf35a6cbf7114a19dcee767a3e9239`.
Это исторические source pins, **не свежая проверка installed файлов**.
Точный исходный repository/path владельца P04 host ещё должен быть зафиксирован
для реализации registration seam; нельзя выдавать disposable server copy за него.

## Пакет решений

- [Admission/auth contract](ADMISSION.md).
- [Crash reconciliation и программа доказательства](RECOVERY.md).
- [Матрица сложных сцен и независимый oracle](SCENE-QA.md).
- [Отдельный план установки и отката](INSTALL-ROLLBACK.md).
- [Машиночитаемые gates](gates.json): все native/production проверки явно NOT_RUN.

Новый test/proof не импортируется runtime и не открывает sockets/Maya. Он убивает
только созданные им disposable Python subprocesses и проверяет durable журнал.
PASS модели/lock primitive не означает production recovery PASS. Окончательный
design review и следующая реализация должны иметь свои точные SHA и результаты.

## Реализация после design review — раздельные срезы

1. P03.6-A: owner-approved source inventory Bridge + native versioned registration,
   default disabled, existing transport negative regression. Не устанавливать.
2. P03.6-B: stable client registry, host consent/scene grant, revocation fencing,
   checks admission/dispatch/disclosure; independent threat-model review.
3. P03.6-C: versioned journal/OS-lock/fence and actual isolated crash matrix,
   read-only reconciliation без replay, installation-independent fault harness.
4. P03.6-D: licensed disposable GUI complex-scene matrix + independent preservation
   receipts; unknown plugins/scenes остаются denied, oracle не ослабляется.
5. FRIDAY exact SHA review всех gates; только затем отдельный запрос владельцу на
   один ограниченный install trial по INSTALL-ROLLBACK, не автоматическая установка.
