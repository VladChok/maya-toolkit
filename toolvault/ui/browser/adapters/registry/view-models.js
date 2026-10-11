// ToolVault P12 - Registry read-only UI view models.
// Pure functions: validate a C.2 Registry-mode JSON payload and map it to explicit UI view models.
// No network, no SQLite, no Maya, no filesystem. Registry statuses are copied, never derived.

export const INVENTORY_STATUSES = Object.freeze(["DISCOVERED", "METADATA_RECORDED", "BLOCKED", "UNKNOWN"]);
export const VERIFICATION_STATUSES = Object.freeze(["REPORTED", "STATIC_CHECKED", "VERIFIED", "UNKNOWN"]);
export const EVIDENCE_GRADES = Object.freeze([
  "source_located", "reported_test", "reproduced_test", "observed_runtime", "verified_runtime",
]);
export const CLAIM_CLASSES = Object.freeze(["FACT", "ANALYZER_INFERENCE", "REPORTED", "RUNTIME_RESULT"]);
export const ORIGIN_KINDS = Object.freeze(["filesystem_metadata", "manual_record", "manifest"]);
export const TRUST_LEVELS = Object.freeze(["FACT", "REPORTED", "UNKNOWN"]);
export const SOURCE_KINDS = Object.freeze(["PURCHASED", "OWN", "EXTERNAL", "UNKNOWN"]);
export const LICENSE_STATUSES = Object.freeze(["cleared", "restricted", "unknown"]);
export const CLAIM_SUBJECTS = Object.freeze(["family", "package"]);
export const SORTS = Object.freeze(["name", "category"]);

// Value-state vocabulary. UNKNOWN is a Registry enum value and is kept verbatim in status fields.
export const VALUE_STATE = Object.freeze({
  EMPTY: "empty",                 // the API returned an empty value or list (e.g. zero packages)
  UNAVAILABLE: "unavailable",     // the Registry API does not provide this data in Registry mode
  NOT_APPLICABLE: "not_applicable", // the concept does not apply to this scope (e.g. package-scoped evidence)
});

export const LIMITS = Object.freeze({
  PAGE_MIN: 1, PAGE_MAX: 100, QUERY_MAX: 128,
  INLINE_EVIDENCE_MAX: 20, DETAIL_PACKAGES_MAX: 30, DETAIL_CLAIMS_MAX: 30, CURSOR_MAX: 512,
});

export const ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/;
export const REVISION_PATTERN = /^[0-9a-f]{64}$/;

export class AdapterError extends Error {
  // kind: malformed | invalid_request | stale | not_found | too_large | uri_too_long |
  //       unavailable | http_error | transport
  constructor(kind, code, message, details = {}) {
    super(message);
    this.name = "AdapterError";
    this.kind = kind;
    this.code = code;
    this.httpStatus = details.httpStatus ?? null;
    this.requestId = details.requestId ?? null;
  }
}

function malformed(code, message) {
  return new AdapterError("malformed", code, message);
}

function isObject(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function req(obj, key, where) {
  if (!isObject(obj)) throw malformed("malformed_payload", `${where}: expected an object`);
  if (!Object.prototype.hasOwnProperty.call(obj, key)) {
    throw malformed("missing_field", `${where}.${key}: missing`);
  }
  return obj[key];
}

function str(value, where, { allowEmpty = true } = {}) {
  if (typeof value !== "string") throw malformed("bad_type", `${where}: expected string`);
  if (!allowEmpty && value.length === 0) throw malformed("bad_value", `${where}: must not be empty`);
  return value;
}

function id(value, where) {
  if (typeof value !== "string" || !ID_PATTERN.test(value)) throw malformed("bad_id", `${where}: invalid id`);
  return value;
}

function revision(value, where) {
  if (typeof value !== "string" || !REVISION_PATTERN.test(value)) {
    throw malformed("bad_revision", `${where}: invalid catalog_revision`);
  }
  return value;
}

function count(value, where) {
  if (!Number.isSafeInteger(value) || value < 0) throw malformed("bad_count", `${where}: expected non-negative integer`);
  return value;
}

function oneOf(value, allowed, where) {
  if (typeof value !== "string" || !allowed.includes(value)) {
    throw malformed("bad_enum", `${where}: unexpected value`);
  }
  return value;
}

function arr(value, where, max = Infinity) {
  if (!Array.isArray(value)) throw malformed("bad_type", `${where}: expected array`);
  if (value.length > max) throw malformed("over_limit", `${where}: more than ${max} entries`);
  return value;
}

function uniqueIds(list, where) {
  const seen = new Set();
  return list.map((value, index) => {
    const checked = id(value, `${where}[${index}]`);
    if (seen.has(checked)) throw malformed("duplicate_id", `${where}: duplicate ${checked}`);
    seen.add(checked);
    return checked;
  });
}

function cursorOrNull(value, where) {
  if (value === null) return null;
  if (typeof value !== "string" || value.length < 1 || value.length > LIMITS.CURSOR_MAX) {
    throw malformed("bad_cursor", `${where}: expected opaque cursor string or null`);
  }
  return value;
}

function deepFreeze(value) {
  if (value && typeof value === "object" && !Object.isFrozen(value)) {
    Object.freeze(value);
    Object.values(value).forEach(deepFreeze);
  }
  return value;
}

function provenance(raw, where) {
  return {
    provenanceId: id(req(raw, "provenance_id", where), `${where}.provenance_id`),
    originKind: oneOf(req(raw, "origin_kind", where), ORIGIN_KINDS, `${where}.origin_kind`),
    observedAt: str(req(raw, "observed_at", where), `${where}.observed_at`, { allowEmpty: false }),
    trustLevel: oneOf(req(raw, "trust_level", where), TRUST_LEVELS, `${where}.trust_level`),
  };
}

function evidenceItem(raw, familyId, where) {
  // Family-scoped stream only: a package/candidate subject here would be a contract violation.
  const subjectType = req(raw, "subject_type", where);
  if (subjectType !== "family") throw malformed("bad_scope", `${where}.subject_type: expected family scope`);
  const subjectId = id(req(raw, "subject_id", where), `${where}.subject_id`);
  if (subjectId !== familyId) throw malformed("bad_scope", `${where}.subject_id: belongs to another family`);
  const limitations = arr(req(raw, "limitations", where), `${where}.limitations`)
    .map((entry, index) => str(entry, `${where}.limitations[${index}]`));
  return {
    evidenceId: id(req(raw, "evidence_id", where), `${where}.evidence_id`),
    scope: "family",
    familyId: subjectId,
    claim: str(req(raw, "claim", where), `${where}.claim`),
    grade: oneOf(req(raw, "grade", where), EVIDENCE_GRADES, `${where}.grade`),
    originRef: id(req(raw, "origin_ref", where), `${where}.origin_ref`),
    recordedAt: str(req(raw, "recorded_at", where), `${where}.recorded_at`, { allowEmpty: false }),
    limitations,
  };
}

function evidenceList(rawList, familyId, where, max = Infinity) {
  const seen = new Set();
  return arr(rawList, where, max).map((raw, index) => {
    const item = evidenceItem(raw, familyId, `${where}[${index}]`);
    if (seen.has(item.evidenceId)) throw malformed("duplicate_id", `${where}: duplicate evidence ${item.evidenceId}`);
    seen.add(item.evidenceId);
    return item;
  });
}

// ---------------------------------------------------------------- FamilyCard
export function toFamilyCard(raw, where = "item") {
  const grades = arr(req(raw, "evidence_grades", where), `${where}.evidence_grades`);
  const gradeSet = new Set();
  grades.forEach((grade, index) => {
    oneOf(grade, EVIDENCE_GRADES, `${where}.evidence_grades[${index}]`);
    if (gradeSet.has(grade)) throw malformed("duplicate_value", `${where}.evidence_grades: duplicate ${grade}`);
    gradeSet.add(grade);
  });
  const summary = str(req(raw, "summary", where), `${where}.summary`);
  return deepFreeze({
    familyId: id(req(raw, "tool_id", where), `${where}.tool_id`),
    displayName: str(req(raw, "display_name", where), `${where}.display_name`, { allowEmpty: false }),
    summary,
    summaryState: summary.length === 0 ? VALUE_STATE.EMPTY : "present",
    categoryIds: uniqueIds(arr(req(raw, "category_ids", where), `${where}.category_ids`), `${where}.category_ids`),
    // Number of registered package versions. Not an installation or inventory signal.
    versionCount: count(req(raw, "version_count", where), `${where}.version_count`),
    inventoryStatus: oneOf(req(raw, "inventory_status", where), INVENTORY_STATUSES, `${where}.inventory_status`),
    verificationStatus: oneOf(req(raw, "verification_status", where), VERIFICATION_STATUSES, `${where}.verification_status`),
    // Family-scoped evidence grades in canonical order. Independent of verificationStatus.
    evidenceGrades: EVIDENCE_GRADES.filter((grade) => gradeSet.has(grade)),
    evidenceScope: "family",
  });
}

export function toCatalogPage(payload) {
  const where = "catalog";
  const items = arr(req(payload, "items", where), `${where}.items`, LIMITS.PAGE_MAX)
    .map((raw, index) => toFamilyCard(raw, `${where}.items[${index}]`));
  const seen = new Set();
  items.forEach((card) => {
    if (seen.has(card.familyId)) throw malformed("duplicate_id", `${where}.items: duplicate family ${card.familyId}`);
    seen.add(card.familyId);
  });
  return deepFreeze({
    items,
    nextCursor: cursorOrNull(req(payload, "next_cursor", where), `${where}.next_cursor`),
    catalogRevision: revision(req(payload, "catalog_revision", where), `${where}.catalog_revision`),
  });
}

// ---------------------------------------------------------------- CategoryTile
export const UNKNOWN_CATEGORY_ICON = "unknown";

export function normalizeTaxonomy(taxonomy = {}) {
  // Explicit, injected UI taxonomy: { [categoryId]: { label, icon?, description? } }.
  if (!isObject(taxonomy)) throw new AdapterError("invalid_request", "bad_taxonomy", "taxonomy must be an object");
  const result = {};
  for (const [categoryId, entry] of Object.entries(taxonomy)) {
    if (!ID_PATTERN.test(categoryId)) throw new AdapterError("invalid_request", "bad_taxonomy", `taxonomy key ${categoryId} is not a category id`);
    if (!isObject(entry) || typeof entry.label !== "string" || entry.label.length === 0) {
      throw new AdapterError("invalid_request", "bad_taxonomy", `taxonomy ${categoryId}: label required`);
    }
    for (const key of ["icon", "description"]) {
      if (entry[key] !== undefined && typeof entry[key] !== "string") {
        throw new AdapterError("invalid_request", "bad_taxonomy", `taxonomy ${categoryId}: ${key} must be a string`);
      }
    }
    result[categoryId] = Object.freeze({
      label: entry.label, icon: entry.icon ?? UNKNOWN_CATEGORY_ICON, description: entry.description ?? null,
    });
  }
  return Object.freeze(result);
}

export function categoryPresentation(categoryId, taxonomy) {
  const entry = Object.prototype.hasOwnProperty.call(taxonomy, categoryId) ? taxonomy[categoryId] : null;
  if (entry) return { label: entry.label, icon: entry.icon, description: entry.description, reviewed: true, source: "taxonomy" };
  // Safe fallback: the raw id as text, neutral icon, explicitly marked as not reviewed.
  return { label: categoryId, icon: UNKNOWN_CATEGORY_ICON, description: null, reviewed: false, source: "fallback" };
}

export function toCategoryTile(raw, taxonomy = {}, where = "item") {
  const categoryId = id(req(raw, "category_id", where), `${where}.category_id`);
  return deepFreeze({
    categoryId,
    // Distinct families in this category. Never summed into a global total.
    familyCount: count(req(raw, "family_count", where), `${where}.family_count`),
    presentation: categoryPresentation(categoryId, taxonomy),
  });
}

export function toCategoryPage(payload, taxonomy = {}) {
  const where = "categories";
  const items = arr(req(payload, "items", where), `${where}.items`, LIMITS.PAGE_MAX)
    .map((raw, index) => toCategoryTile(raw, taxonomy, `${where}.items[${index}]`));
  return deepFreeze({
    items,
    nextCursor: cursorOrNull(req(payload, "next_cursor", where), `${where}.next_cursor`),
    catalogRevision: revision(req(payload, "catalog_revision", where), `${where}.catalog_revision`),
  });
}

// ---------------------------------------------------------------- FamilyDetail
export function toFamilyDetail(payload, requestedFamilyId = null) {
  const where = "detail";
  const tool = req(payload, "tool", where);
  const familyId = id(req(tool, "tool_id", `${where}.tool`), `${where}.tool.tool_id`);
  if (requestedFamilyId !== null && familyId !== requestedFamilyId) {
    throw malformed("bad_scope", `${where}.tool.tool_id: does not match the requested family`);
  }
  const catalogRevision = revision(req(payload, "catalog_revision", where), `${where}.catalog_revision`);

  const packageIds = uniqueIds(arr(req(tool, "package_version_ids", `${where}.tool`), `${where}.tool.package_version_ids`, LIMITS.DETAIL_PACKAGES_MAX), `${where}.tool.package_version_ids`);
  const packages = arr(req(payload, "package_versions", where), `${where}.package_versions`, LIMITS.DETAIL_PACKAGES_MAX)
    .map((raw, index) => {
      const at = `${where}.package_versions[${index}]`;
      if (id(req(raw, "tool_id", at), `${at}.tool_id`) !== familyId) throw malformed("bad_scope", `${at}.tool_id: belongs to another family`);
      return {
        packageVersionId: id(req(raw, "package_version_id", at), `${at}.package_version_id`),
        versionLabel: str(req(raw, "version_label", at), `${at}.version_label`),
        sourceKind: oneOf(req(raw, "source_kind", at), SOURCE_KINDS, `${at}.source_kind`),
        licenseStatus: oneOf(req(raw, "license_status", at), LICENSE_STATUSES, `${at}.license_status`),
        provenance: provenance(req(raw, "provenance", at), `${at}.provenance`),
      };
    });
  const listedIds = packages.map((pkg) => pkg.packageVersionId);
  if (listedIds.length !== packageIds.length || listedIds.some((value, index) => value !== packageIds[index])) {
    throw malformed("inconsistent", `${where}: tool.package_version_ids does not match package_versions`);
  }

  const inventory = req(payload, "inventory", where);
  const claims = arr(req(inventory, "claims", `${where}.inventory`), `${where}.inventory.claims`, LIMITS.DETAIL_CLAIMS_MAX)
    .map((raw, index) => {
      const at = `${where}.inventory.claims[${index}]`;
      const subjectType = oneOf(req(raw, "subject_type", at), CLAIM_SUBJECTS, `${at}.subject_type`);
      const subjectId = id(req(raw, "subject_id", at), `${at}.subject_id`);
      if (subjectType === "family" && subjectId !== familyId) throw malformed("bad_scope", `${at}: family claim for another family`);
      if (subjectType === "package" && !packageIds.includes(subjectId)) throw malformed("bad_scope", `${at}: package claim for an unlisted package`);
      const evidenceId = req(raw, "evidence_id", at);
      return {
        claimId: id(req(raw, "claim_id", at), `${at}.claim_id`),
        scope: subjectType,
        subjectId,
        field: str(req(raw, "field", at), `${at}.field`, { allowEmpty: false }),
        value: str(req(raw, "value", at), `${at}.value`),
        claimClass: oneOf(req(raw, "claim_class", at), CLAIM_CLASSES, `${at}.claim_class`),
        evidenceId: evidenceId === null ? null : id(evidenceId, `${at}.evidence_id`),
        provenance: provenance(req(raw, "provenance", at), `${at}.provenance`),
      };
    });

  const summaryItems = evidenceList(req(payload, "evidence_summary", where), familyId, `${where}.evidence_summary`, LIMITS.INLINE_EVIDENCE_MAX);
  const evidenceIds = uniqueIds(arr(req(tool, "evidence_ids", `${where}.tool`), `${where}.tool.evidence_ids`), `${where}.tool.evidence_ids`);
  if (evidenceIds.length !== summaryItems.length || evidenceIds.some((value, index) => value !== summaryItems[index].evidenceId)) {
    throw malformed("inconsistent", `${where}: tool.evidence_ids does not match evidence_summary`);
  }
  const evidenceTotal = count(req(payload, "evidence_total", where), `${where}.evidence_total`);
  const evidenceNext = cursorOrNull(req(payload, "evidence_next_cursor", where), `${where}.evidence_next_cursor`);
  if (evidenceTotal < summaryItems.length) throw malformed("inconsistent", `${where}.evidence_total: smaller than evidence_summary`);
  if ((evidenceTotal > summaryItems.length) !== (evidenceNext !== null)) {
    throw malformed("inconsistent", `${where}.evidence_next_cursor: does not match evidence_total`);
  }

  const summary = str(req(tool, "summary", `${where}.tool`), `${where}.tool.summary`);
  return deepFreeze({
    familyId,
    displayName: str(req(tool, "display_name", `${where}.tool`), `${where}.tool.display_name`, { allowEmpty: false }),
    summary,
    summaryState: summary.length === 0 ? VALUE_STATE.EMPTY : "present",
    categoryIds: uniqueIds(arr(req(tool, "category_ids", `${where}.tool`), `${where}.tool.category_ids`), `${where}.tool.category_ids`),
    catalogRevision,
    packages,
    // Zero registered packages is valid; it is not evidence of a missing installation.
    packagesState: packages.length === 0 ? VALUE_STATE.EMPTY : "present",
    inventoryStatus: oneOf(req(inventory, "inventory_status", `${where}.inventory`), INVENTORY_STATUSES, `${where}.inventory.inventory_status`),
    verificationStatus: oneOf(req(inventory, "verification_status", `${where}.inventory`), VERIFICATION_STATUSES, `${where}.inventory.verification_status`),
    familyProvenance: provenance(req(inventory, "family_provenance", `${where}.inventory`), `${where}.inventory.family_provenance`),
    claims,
    claimsState: claims.length === 0 ? VALUE_STATE.EMPTY : "present",
    evidence: {
      scope: "family",
      items: summaryItems,
      total: evidenceTotal,
      nextCursor: evidenceNext,
      packageScoped: VALUE_STATE.NOT_APPLICABLE,
    },
    // Fields the Registry API does not provide in Registry mode. Never inferred, never filled from fixtures.
    unavailable: {
      sources: VALUE_STATE.UNAVAILABLE,
      sourcePreview: VALUE_STATE.UNAVAILABLE,
      compatibility: VALUE_STATE.UNAVAILABLE,
      installedState: VALUE_STATE.UNAVAILABLE,
      license: VALUE_STATE.UNAVAILABLE,
    },
  });
}

// ---------------------------------------------------------------- EvidencePage
export function toEvidencePage(payload, familyId) {
  const where = "evidence";
  id(familyId, `${where}.familyId`);
  return deepFreeze({
    familyId,
    scope: "family",
    items: evidenceList(req(payload, "items", where), familyId, `${where}.items`, LIMITS.PAGE_MAX),
    nextCursor: cursorOrNull(req(payload, "next_cursor", where), `${where}.next_cursor`),
    catalogRevision: revision(req(payload, "catalog_revision", where), `${where}.catalog_revision`),
  });
}

// ---------------------------------------------------------------- error envelope
export function parseErrorEnvelope(body) {
  const error = isObject(body) ? body.error : undefined;
  if (!isObject(error) || typeof error.code !== "string" || typeof error.message !== "string") {
    return { code: "malformed_error", message: "Error response without a valid envelope", requestId: null };
  }
  return {
    code: error.code,
    message: error.message,
    requestId: typeof error.request_id === "string" ? error.request_id : null,
  };
}
