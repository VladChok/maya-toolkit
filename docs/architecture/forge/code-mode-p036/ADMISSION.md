# Штатный read-only RPC и полномочия — предлагаемый контракт v1

**NOT_IMPLEMENTED / DEFAULT_DENY.** Имена новых API ниже — спецификация, не
действующие маршруты. Работающий Bridge не патчится, исходный listener остаётся один.

## Trust boundaries и регистрация

```mermaid
flowchart LR
  O[Owner consent] --> G[Host grant registry]
  C[Client credential] --> H[Existing Bridge transport]
  H --> A[Admission check]
  G --> A
  A --> J[Durable request and queue]
  J --> F[Dispatch fence in main thread]
  G --> F
  F --> R[Fixed read handler]
  R --> D[Disclosure and cache guard]
  G --> D
  D --> C
```

Transport bearer/Origin/Host подтверждают доступ к исходному host, но не согласие
владельца на чтение текущей сцены. Нельзя превращать общий paired bearer в право
самостоятельно выпускать credentials. Другой local процесс под тем же Windows user
и администратор не изолированы криптографически; это явный предел модели угроз.

Host-owned `register_read_extension(manifest, fixed_handlers)` вызывается только
при bootstrap из reviewed локального package. Manifest содержит protocol v1,
extension ID/source SHA/registry digest и закрытую таблицу route→fixed handler.
Дубликат/неизвестная версия/SHA drift/несовпадение schemas: extension DISABLED,
старые endpoints продолжают работу. Никакой model-supplied source/path/URL, eval,
string replacement, copied vendor startup или второго commandPort. Unregister
первым запрещает новые admission, отзывает dispatch fence и снимает только owned
callback после завершения/UNKNOWN текущей работы; не останавливает чужую очередь.

Предлагаемая route family `/v1/forge/read/`: context, submit, status, cancel.
Контракты bytes/schema/time/concurrency не расширяются молча относительно P04.
На HTTP-thread нет Maya API. Native readers идут через исходный host-owned timer
в main thread. По [Autodesk Python/threading](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Scripting/files/GUID-9B5AECBB-B212-4C92-959A-22599760E91A.htm)
Maya commands/API нельзя считать потокобезопасными. Предложение сохраняет исходный
dispatcher, а не использует arbitrary-code executeInMainThread как public RPC.

## Client identity, credential и scene grant

Stable `client_id` выпускает trusted owner action, а не поля submit. Enrollment
показывает запрашивающий client, точные операции, максимальные bytes и scope.
Owner подтверждает конкретную ограниченную сессию/сцену в host UI. Client label
не является доказанным process identity: нельзя обещать attestation по произвольному имени.

Durable registry: client_id, credential_id, secret verifier, scope_version,
revoked_at, allowed operation/schema versions, owner consent receipt. Секрет
случайный 256-bit, одноразовая локальная выдача по trusted каналу; не argv, URL,
лог, PR, clipboard по умолчанию или модельный контекст. Hash verifier допускает
constant-time comparison; raw secret на сервере не нужен. Хранение recovery/enrollment
секретов — owner-only local ACL и при необходимости user-scope DPAPI, **не**
machine-wide DPAPI. [Microsoft DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata)
не защищает от процессов с теми же полномочиями пользователя/администратора.

Ephemeral grant отдельно связывает `{client_id, credential_id, scope_version,
host_instance, bridge_generation, maya_session, scene_epoch, registry_digest,
operations, expires_at}`. Начальный предлагаемый TTL 10 минут — bounded trial
policy, не уже выбранная production настройка. Restart/открытие другой сцены/
reference/plugin structural change/revoke инвалидируют grant. Scene epoch —
не путь файла: A→untitled→A всегда новые значения. Grant продлевается только новым
явным owner consent; таймер, прежний bearer или reconnect этого не делают.

## Проверки и отзыв без TOCTOU-обещаний

1. Admission: exact schema/bytes, authenticated stable identity, active credential,
   grant expiry/scope_version/operation/session/scene/generation/registry и budget.
   Client binding из host registry, request поля только сверяются с ним.
2. Перед durable RUNNING в main thread: повторная проверка того же grant и
   monotonic dispatch fence под тем же authorization mutex, что revoke commit.
   Если revoke commit раньше dispatch linearization — native invocation=0.
   Если RUNNING раньше revoke — revoke не обещает отменить уже начатый native read.
   RUNNING — linearized dispatch reservation, а не доказательство физического
   начала API: handler может начаться после revoke ACK, если reservation уже
   выдан. После ACK гарантируется отсутствие новых reservations и новых disclosure,
   а не отсутствие всех будущих физических вызовов по старой reservation.
   Deadline/expiry проверяются непосредственно перед этой границей, не только в HTTP.
3. Перед disclosure/cache/detail/status-with-result: ещё одна auth/fence проверка.
   Revoke запрещает **новую** выдачу, очищает доступность cached detail, не может
   вернуть уже доставленные bytes. Неавторизованный статус не раскрывает scene IDs,
   payload digest, имена узлов или result existence. При необходимости owner recovery
   получает только локальную redacted metadata через отдельное подтверждённое право.
   Disclosure reservation тоже linearized с revoke: уже разрешённые/буферизованные
   bytes могут дойти после ACK, их невозможно отозвать. Новые chunks/detail fetch
   проходят fence заново; нельзя обещать отзыв уже отданного результата. Сетевой
   I/O не держит Maya main-thread auth mutex; резервирование имеет bounded scope.
4. Revoke атомарно сохраняет revoked/scope_version и повышает fence. Queued work
   удаляется до dispatch с terminal reason AUTH_REVOKED; running cancel остаётся
   requested/UNKNOWN при недоказанном исходе. Никакого kill рабочей Maya.

Status ACL: receipt owner — stable client_id плюс первоначальная request/session
binding. Новый grant не даёт всем клиентам читать старые receipts. Для собственного
старого receipt после restart нужен отдельный bounded reconciliation grant,
status-only с redacted/non-result default; он не разрешает новый submit или old-result
disclosure. У revoked client recovery API тоже denied; owner может расследовать локально.

P02 summary/detail cache тоже является disclosure: `p034/adapter.py:CodeSession.identity`
сейчас связывает client_id и digest baseline, а `p02/engine.py` проверяет identity/TTL.
Будущий identity включает grant_id/scope_version/revocation epoch, и authorizer
повторяется на detail/schema/execute даже без нового native read. Старый opaque
handle не обходит revoke. Context возвращает только пересечение разрешённых операций;
admin enrollment/revoke недоступны обычному paired/read credential. Revoke ACK
выдаётся только после durable commit; при отказе записи — HOLD, не ложное «отозвано».

Нельзя реализовать revoke только клиентским удалением ticket, проверкой TTL,
очисткой in-memory map или сменой scene_id в submit. Registry I/O failure, часы
сдвинулись, unknown epoch, невалидная подпись/verifier, невозможность fence — HOLD.
UTC expiry плюс monotonic upper-bound на срок текущего процесса; rollback часов
не продлевает доступ. После restart grants не оживают из диска.

## Обязательные negative tests

Unpaired/foreign origin/Host/CSRF где применимо; fabricated client_id; revoked,
expired, rotated credential; forged scene/epoch; read not in allowlist; payload
script/path; duplicate ID with another digest; foreign status/cancel/detail;
revoke-before-enqueue/before-RUNNING/while-running/before-disclosure; expiry while
queued; registry disk failure; restart; clock rollback. Каждый отказ проверяет
native invocation counter и отсутствие дополнительных read/listen endpoints.
