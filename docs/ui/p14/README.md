# FRIDAY · ToolVault P1.4 functional assembly

**P1.4_OFFLINE_BRIDGE_READY_FOR_REVIEW / REAL_MAYA_HOLD.** Рабочий read-only Bridge собран и прошёл независимое ревью. Реальная Maya не запускалась; этот статус не означает runtime/release acceptance.

## Реализованный результат

Настоящие ZIP-фикстуры установлены существующим P1.3 в новую временную библиотеку. Нативная Qt-панель через Bridge показывает **четыре пакета / пять явно зарегистрированных действий**, категории и избранное, точный исходник, зависимости/декларации совместимости, отдельные source/sidecar/version/closure identities и полный manifest. Helper-файлы не становятся кнопками. Поиск и фильтры работают без сохранения предпочтений или изменения библиотеки.

P1.3 остаётся единственным редактором. Bridge не вызывает его writable constructor, recovery или writer API: открывает блокировку read-only, переиспользует строгие валидаторы и проверяет стабильность снимка. `EMPTY / LOCKED / UNAVAILABLE / STALE / CORRUPT` не допускают старые карточки. Pending staging не очищается. Выбор библиотеки явный, без автоматического поиска; текущая пользовательская библиотека в этой работе не открывалась.

Переиспользован **точный V1 LocalLibrary**, а не новый движок. В отдельном in-memory офлайн-моделе проверяется inspect → review → separate allow → confirm → **record, not execute**. Он принимает только встроенный recorder, без произвольного executor. Изменение версии, rollback на прежние байты, support/sidecar/entrypoint/lifecycle/generation аннулируют допуск. Неподдерживаемые функции без вызова, импорты и многофайловые зависимости получают HOLD. В настоящей панели **review/allow/run всегда отключены**, production `DENY / NOT_GRANTED`.

Нативный host адаптирует проверку GUI thread/version/parent из V1, UUID ownership/cleanup из Mesh Scout и цветовые роли P1.2. WebEngine, HTTP, новые менеджер архивов/исполнитель, receiver, scene operations, Shelf и глобальные Qt-пакеты в Maya не добавлялись. Показ/закрытие/reload и устаревшие результаты reader-потока проверены офлайн.

## Запуск и следующий гейт

[Полная инструкция](../../../toolvault/bridge_p14/README.md). Из корня checkout обычным Python с установленным PySide6:

```powershell
python -B -m toolvault.bridge_p14.offline_preview
```

Нажать **Choose library…**, явно выбрать существующий P1.3 root. Это внешний **OFFLINE** просмотр, без импорта Maya и без записи в библиотеку. Можно передать `--library-root ABSOLUTE_EXISTING_ROOT`. Закрытие окна прекращает запросы и завершает только собственные readers; никаких серверов/дочерних приложений Bridge не создаёт. Откат — закрыть preview и вернуться к неизменённому P1.3/V1.

Maya-entrypoint `panel.show()` уже написан, но в реальной Maya не вызывался. [Подготовленный пакет изолированного гейта](ISOLATED-MAYA-GATE.md) отделяет read-only показ от будущего исполнения. До него нужны закрытые CI failures PR #26, принятая G4 containment/supervisor/collector-среда и отдельное разрешение владельца на конкретный прогон. Одного MAYA_APP_DIR или прежнего общего разрешения недостаточно. Production dispatcher намеренно не подключён; закрытие гейтов само не включает кнопки.

## Проверки

| Проверка | Статус |
| --- | --- |
| Bridge core + native Qt/fake-Maya lifecycle | **PASS 18/18** (8 core +10 widget), 5.951 с; [receipt](evidence/final-units.json). Fake Maya — не настоящий runtime. |
| Независимая projection/binding QA | **PASS 21/21 +12 подслучаев**, 9.941 с; [receipt](evidence/independent-core-qa.json), [ревью](INDEPENDENT-REVIEW.md). В отдельном core-прогоне не импортированы Maya/Qt. |
| Настоящий native Qt E2E | **PASS 25 проверок**; [receipt](evidence/native-e2e.json). P1.3 install → read-only panel → source/filter/lock → close/reopen, неизменные все байты и file/directory mtimes. Хеши продукта до/после одинаковы. |
| Identity/trust/error cases | PASS: source/support/sidecar/object corruption, update/rollback/disable/remove, wrong version/thread, explicit confirmations, arbitrary-executor denial, complex AST/deep JSON, snapshot budgets и pending stages без recovery. |
| Exact V1 reuse | PASS: оригинальные Git-байты и SHA-256 `eea444221e046d6e4b93f6a088621ef5d47e78019e81de320071d448267a1d78`. |
| P1.3/P1.2/P1.1 source preservation | PASS: Git diff против baseline пуст для исходных путей. Working CRLF и canonical Git hashes записаны отдельно в [receipt ревью](evidence/review-receipt.json). |
| Реальная Maya / исполнение / scene-profile receipts / docking / Shelf | **NOT_RUN / REAL_MAYA_HOLD**. Настоящих Maya screenshots нет. |
| Hosted CI / production / merge / owner acceptance | **NOT_RUN / NOT_DEPLOYED / NOT_MERGED / PENDING** в этой сборке. Известный failed CI V1 не выдан за PASS. |

## Исходные версии и ограничения

База P1.3/PR #32: `5a002ff1e2b0db38f4ae9b08ba0f412045de56eb`; V1/PR #26: `3351cfb7abebbfbcc6c212c0b1b471a4bb89afb2`; P1.2/PR #30: `e11155f59659b096a9ea63ab96cdb3b8d6b86f4e`. Новый core: `981b4f782ec1b08f8a7f04c719632ce4cccc5286`; native panel: `5b6a15df9930c41302833179839b9b6bf09206ee`; проверенная сборка: `aef0547d9da9effb3c239f35b00631e7dc263c04`. [Reuse и отдельные CI/G4-гейты](REUSE-AND-GATES.md).

Офлайн-блокеров нет. Ожидаются приёмка владельцем, исправления CI в отдельной V1-линии, доказанная изоляция и разрешение на реальную Maya. Первый моделируемый invocation — только standalone literal print с объявленным sidecar/совместимостью; произвольные пакеты пока HOLD. Границы чтения консервативные; большой root может дать STALE вместо частичного каталога. Проверки времени кооперативные; закрытый panel может кратко дренировать уже начатый read-only OS I/O. Одновременная враждебная подмена доверенных ancestors другим процессом того же пользователя не считается sandbox-защитой.

[Настоящая OFFLINE Qt-панель](screenshots/offline-native-overview.png) · [Исходник в native Inspector](screenshots/offline-native-source.png). Обе картинки — обычный CPython/Qt с тестовыми архивами, **не Maya 2026.3**.
