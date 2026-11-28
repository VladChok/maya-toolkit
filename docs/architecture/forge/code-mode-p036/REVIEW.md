# Независимый design review FRIDAY в Codex

**APPROVED_WITH_LIMITS_DESIGN_ONLY.** Точный delivery SHA привязывается в итоговом
handoff/PR после commit и дополнительной проверки immutable Git scope. Production,
working install и merge PR36 остаются DENIED/HOLD, не trial-ready.

Reviewer прочитал admission/auth, crash reconciliation, complex-scene coverage,
install/rollback, gates и standalone proof. Источники проекта — pinned648 PR36
и официальный FRIDAY handoff; чужие concurrent implementation patches исключены.

По независимым замечаниям внесены:

- Revocation проверяется не только в admission, но на main-thread dispatch fence
  и disclosure/cache access, включая P02 detail handles; admin отдельно от read.
- Durable RUNNING означает dispatch reservation: handler может физически начаться
  после revoke ACK, если reservation выдана раньше. Нет обещания прервать native read.
- Disclosure не отзывает уже буферизованные bytes, новые fetch/chunks снова fenced.
- Unknown plugin/deformer в dependency/evaluation closure не скрывается названием
  reader и не получает admission через PARTIAL.
- Stable lock file нельзя unlink/recreate; для production нужны identity/reparse/
  share-delete guards, отдельная проверка kernel primitive не подменяет их.
- Proof отклоняет -O/PYTHONOPTIMIZE, сохраняет original orphan evidence и не
  использует forensic copy как разрешение исполнить прежний запрос повторно.

Reviewer независимо прочитал raw локальные synthetic artifacts, пересчитал
**20/20 journal chain rows и immutable payload digests**: original 2+3+4,
forensic 3+4+4. Все цепи валидны; три original SHA совпали с published summary;
orphan markers сохранены; malformed copies соответствуют неизменённым ожидаемым
bytes. Исходный runtime delta к648 пуст, чужих patches в clone нет.

Reviewer **не перезапускал** author-run probe, Windows CRT primitive и 115 unit
suite; их выполнение отражено отдельно в QA.md. Нативная Maya/Bridge crash matrix,
новый production recovery, auth implementation и complex scenes не проверялись.
Published CRASH-GAP-SUMMARY.json содержит безопасные результаты/хеши; raw artifacts
остаются локально, публичный summary сам по себе не позволяет повторить chain check.

Приёмка разрешает использовать проект как основу независимых implementation
срезов, но не снимать G1–G5, включать RPC, читать user scenes, устанавливать
изменения, запускать paid inference или выполнять merge.
