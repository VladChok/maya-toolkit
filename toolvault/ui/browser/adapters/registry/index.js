// ToolVault P12 - public entry point of the read-only Registry UI adapter.
// Data flow: Registry -> C.1 Catalog Adapter -> C.2 HTTP API -> this adapter -> future UI components.
export {
  AdapterError,
  CLAIM_CLASSES, CLAIM_SUBJECTS, EVIDENCE_GRADES, INVENTORY_STATUSES, LICENSE_STATUSES, LIMITS,
  ORIGIN_KINDS, SORTS, SOURCE_KINDS, TRUST_LEVELS, UNKNOWN_CATEGORY_ICON, VALUE_STATE, VERIFICATION_STATUSES,
  categoryPresentation, normalizeTaxonomy, parseErrorEnvelope,
  toCatalogPage, toCategoryPage, toCategoryTile, toEvidencePage, toFamilyCard, toFamilyDetail,
} from "./view-models.js";
export { ROUTE_PARAMETERS, STATUS, buildPath, createRegistryController } from "./request-controller.js";
