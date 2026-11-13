# Сложные сцены — проект независимой проверки

**NATIVE_COMPLEX_SCENES=NOT_RUN; USER_SCENES=NOT_AUTHORIZED.** Все начальные
fixtures manufactured или отдельно разрешённые копии, никогда открытая рабочая сцена.
Read-only API может вызвать DG evaluation, plugin callback или filesystem access;
отсутствие явной команды записи не доказывает сохранность.
Coverage определяется dependency/evaluation closure операции, а не только именем
reader: unknown plugin/deformer в цепочке geometry.inspect тоже требует доказанного
plugin profile. Неизвестная closure — deny/HOLD; PARTIAL остаётся исследовательским
результатом и не обходит production gate.

## Недостаточность прежнего oracle

Source `p032/ui_qa.py:HostQA.oracle` расширяет `p031/native_qa.py:snapshot`;
`p032b/ui.py:StableHost.settled` — три стабильных snapshot за ≥3s с конкретными
IK dirty/sorted flags. Это доказательство для прежнего manufactured fixture,
не универсальный settle-policy. В частности, покрытие anim tangent weights/locks,
infinity/layers, nested unloaded references и opaque plugin state не полное.
Нельзя маскировать drift, сбрасывать modified/time/undo или менять baseline oracle
ради зелёного результата. Известные IK/Arnold side effects остаются наблюдаемыми.

## Preservation profiles и fixtures

| Profile / синтетическая сцена | Что сравнивать до/после и с control-run |
| --- | --- |
| S0 static/control | UUID/DAG paths/instances, connectivity, points/normals/UV sets, unmapped faces, shading assignment, matrices/pivots, node types/count |
| S1 animation | stepped/linear/spline/weighted keys, full tangent weight/angle/type/lock, infinity, driven keys, animation layers/blends, constraints/IK, evaluation mode, current time/playback range; сама проверка не ходит по времени рабочей сцены |
| S2 references | nested references, namespace edits, loaded/unloaded/missing references, edit strings and unresolved edits, resolved path+file hash, reload/import transitions and scene epoch invalidation |
| S3 plugins | отдельные allowlisted versions (IK/Arnold и synthetic custom node), plugin binaries/version/load state, node/plugin data via reviewed bounded serializer; отсутствующий/opaque serializer=NOT_VERIFIED и запрет допуска этой области |
| S4 dependencies | относительные/absolute texture, missing files, UDIM, caches, reference files: scoped dependencies+hashes, никаких произвольных client paths и внешней сети |
| S5 lifecycle/races | selection/hilite/tool context, modified flag, undo/redo queues, eval mode, pending callbacks, open/new/reference/plugin events, save/reopen только fixture control; recovery evidence отдельно от preservation |
| S6 combined | animation+layers+referenced rig+approved plugin+missing texture; каждый reader, detail, cancel/timeout/revoke/crash boundary; сохранение PARTIAL findings |

Обязателен paired idle-only control на точно той же конфигурации. Preflight заранее
устанавливает стабильную область допуска, sample limits, observer effects и отдельно
oracle cost; не вычитает нежелательный drift постфактум. В serial/parallel evaluation
прогоны отдельные, version/runtime/plugin pins опубликованы. Если capture требует
изменить время, запускается отдельный sacrificial control fixture; возвращение
времени назад не считается доказательством read-only исходного состояния.

Профиль хранит exact source+Maya/API/plugin versions, registry digest, invariant
names и tolerances. Identity/connectivity/key times/connection/reference edits —
точное равенство; numeric tolerance только заранее заданная с absolute/relative
границей и максимальной найденной ошибкой, не hash округлённых данных вместо сравнения.

Для [MSceneMessage](https://help.autodesk.com/cloudhelp/2026/ENU/MAYA-API-REF/cpp_ref/class_m_scene_message.html)
есть scene/reference/plugin callbacks, но callbacks не являются полным oracle
opaque состояния. Они инвалидируют grant/epoch; native before/after и полноценный
dependency/plugin coverage всё равно обязательны. Ни отключение callback, ни
снятие plugin защиты для теста не разрешены.

## Решение по результатам

Каждая область получает PASS / FAIL / PARTIAL / NOT_VERIFIED с evidence paths.
Высший PASS безусловно запрещён, если обязательная область непроверяема. При drift:
result withheld, admission DISABLED, сохранены original journals/snapshots; сцена не
«чинится» автоматическим undo/save/reopen. Unknown plugin или превышенный budget:
операция denied до запроса либо PARTIAL без production admission этой области.

Независимый verifier читает raw before/after, native invocation counters и external
file hashes, а не доверяет одному `preservation='PASS'` из Executor. Screenshots
показывают UI, но не доказывают сохранность animation/reference/plugin bytes.
Физический hard-kill только owned disposable instance; working Maya не target.
