# P03.6 · отдельный план установки и отката

**PLAN_ONLY / NOT_AUTHORIZED / NOT_EXECUTED.** Этот документ не снимает
WORKING_MAYA_INSTALL=HOLD. Нет готового install script и нет разрешения на merge.

## Перед будущим запросом владельцу

1. Зафиксировать owned Bridge source repository/path, reviewed commit, exact build
   и входные pins. Исторические 17 installed pins не заменяют свежий inventory.
   Если официальный source seam не найден, generic/string patch недопустим: HOLD.
2. Independent security review и новая exact-source qualification всех gates:
   registration disabled-default, auth/revoke/clock/dispatch/disclosure, Windows
   owner lock/fence, Maya+Bridge hard-crash и complex-scene preservation profiles.
3. Подготовить конечный file allowlist: absolute target, old/new hash, expected
   absent/create vs replace, ACL/owner/reparse checks, loaded-module attestation,
   callback/port list, state format compatibility и правила interrupted install.
   Нельзя сейчас выдумывать конкретные production пути из disposable staging.
4. Copy-only rehearsal forward/rollback на точной отдельной install tree и state
   copies. Existing transport endpoints/auth/limits regressions, pins остальных
   файлов и файловые права остаются прежними. Нет in-place vendor patch.
5. Владелец одобряет точный manifest/SHA/профиль/одно окно установки. Native
   user-scene read — отдельное конкретное согласие, не следствие install approval.

## Предлагаемое окно установки после отдельного разрешения

- Fresh private backup source/config/state/consent registry/journals с hash+restore
  rehearsal. Секреты/сцены/сертификаты не публикуются. Резервирование активного
  журнала только согласованным snapshot либо после штатного quiesce.
- Owner сохраняет/закрывает свои сцены сам; не делать auto-save, auto-reopen,
  file overwrite или kill. Неподтверждённое сохранение/активная работа — HOLD.
- Disable new read admission, revoke grants/dispatch fence, drain own queue;
  running UNKNOWN не превращать в CANCELLED. Подтвердить owner/instance и idle.
  Чужие listeners/processes и старая import/recovery очередь не останавливаются.
- Journaled install INTENT→FILES_VERIFIED→LOADED_VERIFIED→TRIAL_READY с fsync,
  exact manifest, CAS old hashes и failure receipts. Заменять только approved
  package cohort при inactive loader, не смешивать поколения модулей.
- Restart только штатным owned host lifecycle; новый host_instance/session/fence,
  старые grants не действуют. Feature по умолчанию DISABLED после update.
- Отдельный synthetic smoke: original endpoints, one listener, owned callbacks,
  new enrollment/scene consent, bounded reads, revoke, loss of ACK reconciliation,
  undo/selection/modified preservation, ordinary shutdown. Проверка loaded bytes,
  а не только дискового SHA. Не объявлять working production trial PASSED по fixture.
- Только новый independent FRIDAY verdict и конкретное owner решение разрешают
  ограниченный production scope. Нельзя запускать произвольное чтение сцен сразу
  после установки лишь потому, что порт отвечает.

## Rollback и восстановление

Сначала отключить admission/fence и ограничить disclosure; сохранить состояние
после сбоя. Если active native неизвестен — остановиться, не kill working Maya
и не стирать журнал. Source rollback допустим только при доказанном quiesce и
reviewed exact cohort: CAS against candidate hashes, вернуть исходный package,
сохранить новые journals/registry/revocations как evidence, старые grants не оживлять.

Downgraded host не читает новый state формат как старую dispatch queue. New state
остаётся в отдельном versioned namespace, old host запускается read feature disabled.
Не восстанавливать целиком старый backup поверх актуальных revocation/receipts:
это может вернуть украденные credentials и потерять исходы запросов. При будущем
восстановлении применяется monotonic revocation/fence floor и отдельный security
re-enrollment; не автоматический rollback authority.

После rollback — loaded source attestation, original transport regressions,
сохранность prefs/scenes/dependencies/17 исходных соседних files, отсутствие
лишних callbacks/listeners, state compatibility и independent receipt. Drift,
unknown owner, неверный backup, file lock, partially loaded cohort или failed
oracle → INSTALL_HOLD/ROLLBACK_HOLD с конкретной причиной и сохранённой evidence.
