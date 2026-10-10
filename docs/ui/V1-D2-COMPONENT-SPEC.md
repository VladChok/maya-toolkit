# V1-D2 Component Specification
**PROPOSED CONTRACTS / DESIGN ONLY / TAKE=0.**
Baseline:b6487a1aa6076415e1a3eacdc4060f5ccd9499d2. Date:2026-10-11.

## Авторитет данных
Источник: [P12 view-models](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/toolvault/ui/browser/adapters/registry/view-models.js), [C.1 adapter](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/toolvault/core/registry_catalog_adapter.py), [P13 M1](https://github.com/VladChok/maya-toolkit/blob/b6487a1aa6076415e1a3eacdc4060f5ccd9499d2/toolvault/ui/registry-app.js).
Файлы прочитаны удалённо. Runtime/test execution этого этапа не проводились.

| Компонент | Реальные поля / проекция | Контракт поведения и состояний |
|---|---|---|
|ToolCard|items[].tool_id/display_name/summary/category_ids/version_count/inventory_status/verification_status/evidence_grades → FamilyCard|Полное имя/summary; zero/UNKNOWN; hover,selected,focus независимы; click выбирает family; Grid/Compact сохраняют ID/order|
|CategoryTile|category_id/family_count → categoryId/familyCount; label/icon/description — локальная UI taxonomy|Loading,current,zero,unknown taxonomy; один клик выбирает ID; нет глобального total; icon+label|
|CatalogToolbar|query/category/sort/cursor/limit; Grid/density — local view state|Query≤128, debounce150ms, sort name/category; без глобальных authority filters; стабильный input focus; wrapped labels|
|StatusIndicator|inventory_status / verification_status; evidence_grades отдельно|Inventory DISCOVERED/METADATA_RECORDED/BLOCKED/UNKNOWN; Verification REPORTED/STATIC_CHECKED/VERIFIED/UNKNOWN; ничего не выводится из counts/grades|
|InspectorHeader|FamilyDetail familyId/displayName/summary/categoryIds/statuses|Nonmodal; полный title; Back; loading/stale/error; heading focus на входе, корректный возврат|
|PackageVersionList|package_versions[].package_version_id/version_label/source_kind/license_status/provenance → packages[]|0/1/many; вертикальные записи; ≤30;413 не заменяется фальшивой package pagination; нет install/run|
|ClaimRecord|inventory.claims[].claim_id/subject_type/subject_id/field/value/claim_class/evidence_id/provenance|Scope family/package; класс FACT/ANALYZER_INFERENCE/REPORTED/RUNTIME_RESULT; никаких новых классификаторов достоверности|
|ProvenanceRecord|inventory.family_provenance и record provenance: provenance_id/origin_kind/observed_at/trust_level|origin filesystem_metadata/manual_record/manifest; trust FACT/REPORTED/UNKNOWN; дата и origin не runtime proof|
|EvidenceList|evidence_summary/evidence_total/evidence_next_cursor; next-page items/next_cursor/catalog_revision|Только family scope; initial20 + cursor; empty/loading-more/error/exhausted/stale; New evidence отдельно от focus|
|EvidenceRecord|evidence_id/subject_type/subject_id/claim/grade/origin_ref/recorded_at/limitations|grade source_located/reported_test/reproduced_test/observed_runtime/verified_runtime; claim/limitations wrap; не Verification|
|StatePanel|P12 error/status + scope/recovery callback|Loading,empty-library,no-match,zero-packages,no-evidence различны; ошибки не empty; один shared503|

Все новые названия компонентов — проектные границы, не существующие exports. Dependencies: vanilla HTML/CSS/JS, прежние P12 модели/controller неизменны. Дизайн-прототип не импортирует P12; fixture — частичная синтетическая presentation projection, не полный валидированный C.2 JSON. Массив evidence содержит27 записей для демонстрации continuation, production detail получает20. Пагинация demo12 не меняет API default30.

## Accessibility и M1 preservation
Native buttons; ≥44px controls; labels, aria-pressed, live-region announcements, skip link; полный текст/перенос, reduced-motion. Нельзя помещать вложенные controls в selection button.
Back хранит origin family/контекст/позиции; обычная видимая строка ±4px; частичная строка полностью видима при возможности, tall-row top align. Изменившиеся filter/revision/context требуют M1 fallback, не stale selection.
409 очищает stale detail/cursor;503 имеет единственную owner-action; recovery передаёт focus устойчивому successor. Escape следует Back. Evidence append дедуплицируется P12 и защищён revision; keyboard focus видим на первом новом record. Prototype демонстрирует намерение, не доказывает соответствие этих интеракций M1.

## API ограничения
Категории не содержат готовых artist labels/icons; taxonomy UI-owned. Home empty определяется unfiltered Catalog, не отсутствием categories.
Global total, status filters, compatibility, installed state, previews — не вводятся. Source Preview Registry unavailable, без P10 fixture подмены. Package license не family license.
413 ограничивает detail пакеты/claims; no package-evidence expansion. Existing cursor/revision,400/404/409/413/414/503 и malformed/transport handling сохраняются.
