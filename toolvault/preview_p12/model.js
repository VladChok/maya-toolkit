// P1.2 immutable public metadata projection. No OS/source execution or approval API.
// Validation/value-state separation adapts ToolVault Graphite view-models at W3.2
// 705020b2f090e4579eaa608542538298a654b1e5; P1.1 has its own distinct schema.
export const PINNED_SNAPSHOT = Object.freeze({
  commit: "aeac13c46a00188eb645f8f8ae7ff9aba079fc4c", date: "2026-11-08",
  catalog: "c900c0303843a002f25e36b6535be6394ac5b9117744780aedaf54cd83ac10ac",
  sources: "a7d47ae90a1f727352e03857273ff6d7dd5e09040e426b77a8c55d54d720f0eb",
  top10: "53456f3b0667df0d036328b81f15d7ad58053cd3df2511dce52578774c3cf43b",
});
export const CATEGORIES = Object.freeze(["all", "model", "sculpt", "uv", "rig", "anim", "export", "system"]);
export const COLLECTIONS = Object.freeze([
  ["all", "All tools"], ["top10", "Top 10 · source review"], ["own", "Our tools"],
  ["installed", "Installed evidence"], ["external", "External / integrations"],
  ["legacy", "Legacy"], ["review", "Needs review"], ["ancillary", "Ancillary records"],
]);
export class PreviewDataError extends Error {
  constructor(code, message) { super(message); this.name = "PreviewDataError"; this.code = code; }
}
const fail = (code, message) => { throw new PreviewDataError(code, message); };
const object = (v) => v !== null && typeof v === "object" && !Array.isArray(v);
const array = (v, label) => Array.isArray(v) ? v : fail("malformed", `${label} must be an array`);
const string = (v, label) => typeof v === "string" && v.length ? v : fail("malformed", `${label} must be text`);
function freeze(value) {
  if (value && typeof value === "object" && !Object.isFrozen(value)) {
    Object.values(value).forEach(freeze); Object.freeze(value);
  }
  return value;
}
function privacy(value) {
  const text = JSON.stringify(value);
  if (/(?:^|[^A-Za-z0-9])[A-Za-z]:[\\/]|file:\/\/|\\\\Users\\\\|\/Users\/|\/home\//i.test(text) ||
      /"(?:local_paths_private|local_path_private|owner_private_mapping|literal_command_private)"/.test(text)) {
    fail("privacy", "Private paths or source locators are not permitted in this preview");
  }
}
const CATEGORY_OVERRIDES = Object.freeze({
  "LOCAL-MGEAR": "rig", "LOCAL-NGSKINTOOLS": "rig", "LOCAL-ANIMBOT": "anim", "LOCAL-MGTOOLS": "anim",
  "LOCAL-STOCK-MASH": "anim", "LOCAL-HARDMESH": "model", "LOCAL-STOCK-SWEEP": "model",
  "LOCAL-STOCK-FBX": "export", "LOCAL-STOCK-ATF": "export", "LOCAL-MAYAUSD": "export",
  "MAYA-015": "uv", "MAYA-024": "uv", "MAYA-025": "uv", "MAYA-017": "export",
  "MESH-SCOUT": "export", "MESH-SCOUT-MAYA-BRIDGE": "export", "WEBGL-RIPPER-DONOR": "export",
  "SID-MATERIAL-PRODUCER": "export", "LOCAL-INSTALLED-SCRIPT-PIVOT-TO-GROUND": "model",
  "LOCAL-INSTALLED-SCRIPT-SNAPS": "model", "LOCAL-INSTALLED-SCRIPT-WP-FREEZEWITHGROUP": "model",
  "LOCAL-INSTALLED-SCRIPT-MZ-CTRLCREATOR": "rig", "LOCAL-INSTALLED-SCRIPT-MZ-JOINTCREATOR": "rig",
  "LOCAL-INSTALLED-SCRIPT-JH-GOODPARENTING": "rig", "LOCAL-INSTALLED-SCRIPT-MPARENT": "rig",
  "LOCAL-INSTALLED-SCRIPT-CONNECT2DEFORMER": "rig", "LOCAL-INSTALLED-SCRIPT-QUICKCONNECTATTR": "rig",
});
export function categoryFor(entry) {
  if (CATEGORY_OVERRIDES[entry.tool_id]) return CATEGORY_OVERRIDES[entry.tool_id];
  if (/\bUV\b/i.test(entry.category)) return "uv";
  if (/modeling/i.test(entry.category)) return "model";
  if (/rigging/i.test(entry.category)) return "rig";
  if (/animation|motion/i.test(entry.category)) return "anim";
  if (/import\/export|capture/i.test(entry.category)) return "export";
  return "system"; // UI-only shelving, never a compatibility or applicability assertion.
}
export function validateSnapshot(catalog, ledger, top10) {
  if (!object(catalog) || !object(ledger) || !object(top10)) fail("malformed", "Missing snapshot document");
  if (catalog.schema !== "toolvault-p11-candidate-catalog@1" || ledger.schema !== "toolvault-p11-source-ledger@1" ||
      top10.schema !== "toolvault-p11-top10@1") fail("malformed", "Unexpected snapshot schema");
  if (catalog.last_checked !== PINNED_SNAPSHOT.date) fail("stale", "Snapshot date differs from the pinned source");
  privacy([catalog, ledger, top10]);
  const entries = array(catalog.entries, "entries"), sources = array(ledger.sources, "sources");
  const sourceById = Object.create(null), byId = Object.create(null);
  for (const s of sources) {
    if (!object(s)) fail("malformed", "Source must be an object");
    const id = string(s.source_id, "source ID");
    if (sourceById[id]) fail("duplicate", "Duplicate source ID");
    sourceById[id] = s;
  }
  let familyCount = 0;
  for (const e of entries) {
    if (!object(e)) fail("malformed", "Entry must be an object");
    const id = string(e.tool_id, "tool ID");
    if (!/^[A-Za-z0-9_.-]{1,100}$/.test(id) || byId[id]) fail("duplicate", "Invalid or duplicate tool ID");
    string(e.title, "tool title"); string(e.category, "source category");
    if (!["OWN", "THIRD_PARTY", "STOCK", "UNKNOWN"].includes(e.origin) ||
        !["MAYA_NATIVE", "CROSS_DCC", "EXTERNAL_REFERENCE"].includes(e.applicability)) fail("malformed", "Invalid source axes");
    if (!["TOOL_FAMILY", "INTEGRATION_COMPONENT", "CONFIGURATION_RECORD", "WORKFLOW_INFRASTRUCTURE", "UNRESOLVED_CANDIDATE_GROUP"].includes(e.entry_kind) ||
        typeof e.count_as_unique_tool !== "boolean" || (e.count_as_unique_tool !== (e.entry_kind === "TOOL_FAMILY")))
      fail("counts", "Family and ancillary flags disagree");
    if (e.count_as_unique_tool) familyCount++;
    const refs = array(e.source_refs, "source references");
    if (!refs.length || new Set(refs).size !== refs.length || refs.some((ref) => !sourceById[ref])) fail("crossref", "Unresolved source reference");
    if (e.integrated_feature) {
      if (e.entry_kind !== "INTEGRATION_COMPONENT" || e.integrated_feature.type !== "INTEGRATED_SYSTEM_FEATURE" ||
          e.installation?.status !== "REPORTED_INSTALLED") fail("policy", "Invalid integrated feature record");
      if (!/^\d{4}-\d{2}-\d{2}$/.test(e.last_checked) || e.last_checked < PINNED_SNAPSHOT.date)
        fail("stale", "Integrated feature predates the baseline snapshot");
    } else if (e.last_checked !== PINNED_SNAPSHOT.date) fail("stale", "Entry is from a different snapshot");
    if (!object(e.approval) || e.approval.status !== "NOT_GRANTED" || e.approval.toolvault_approved !== false ||
        e.executable_policy !== "DENY_READ_ONLY_INVENTORY") fail("policy", "Preview may not grant execution authority");
    if (!object(e.tests) || e.tests.status !== "NOT_RUN" || e.tests.current_runtime !== "NOT_RUN" ||
        !object(e.compatibility) || e.compatibility.current_test !== "NOT_RUN") fail("policy", "Current runtime tests must remain NOT_RUN");
    if (!object(e.installation) || !["UNKNOWN", "FILES_PRESENT", "REPORTED_INSTALLED", "STATIC_INSTALL_CONFIRMED"].includes(e.installation.status) ||
        e.installation.current_loaded !== "NOT_QUERIED") fail("policy", "Unrecognized current installation or loaded state");
    if (!object(e.discovery) || typeof e.discovery.source_available !== "boolean" ||
        !object(e.independent_flags) || e.independent_flags.FOUND !== true || e.independent_flags.TESTED !== null ||
        e.independent_flags.APPROVED !== false || ![null, true].includes(e.independent_flags.INSTALLED)) fail("policy", "Independent evidence axes were changed");
    if (e.independent_flags.INSTALLED !== (e.tool_id === "EXT-STRUCTURA-COORDINATOR" ? true : null)) fail("policy", "File presence does not prove installation");
    array(e.versions, "versions"); array(e.observations, "observations"); array(e.tests.historical_reports, "historical reports");
    array(e.dependencies?.static_hints, "dependency hints"); array(e.related_entries, "related entries");
    if (!object(e.license) || !object(e.entrypoint)) fail("malformed", "Missing rights or entrypoint metadata");
    byId[id] = e;
  }
  if (catalog.summary?.catalog_entries !== entries.length || catalog.summary?.unique_tool_families !== familyCount ||
      catalog.summary?.non_counted_components_config_and_uncertain_groups !== entries.length - familyCount ||
      catalog.summary?.source_records !== sources.length)
    fail("counts", "Snapshot totals disagree");
  for (const [field, summaryKey] of [["origin", "families_by_origin"], ["applicability", "families_by_applicability"], ["installation", "families_by_installation_evidence"]]) {
    const counts = Object.create(null);
    for (const e of entries.filter((entry) => entry.count_as_unique_tool)) {
      const key = field === "installation" ? e.installation.status : e[field];
      counts[key] = (counts[key] || 0) + 1;
    }
    const claimed = catalog.summary[summaryKey];
    if (!object(claimed) || Object.keys(counts).length !== Object.keys(claimed).length ||
        Object.entries(counts).some(([key, total]) => claimed[key] !== total)) fail("counts", "Family evidence-axis counts disagree");
  }
  for (const e of entries) {
    if (e.related_entries.some((ref) => !object(ref) || !byId[ref.tool_id])) fail("crossref", "Unresolved related entry");
    if (e.integrated_feature) {
      const parent = byId[e.integrated_feature.parent_tool_id];
      if (!parent?.count_as_unique_tool || !e.related_entries.some((ref) => ref.tool_id === parent.tool_id && ref.relation === "PART_OF") ||
          !parent.related_entries.some((ref) => ref.tool_id === e.tool_id && ref.relation === "HAS_INTEGRATED_FEATURE"))
        fail("crossref", "Unresolved integrated feature parent");
    }
  }
  const priorities = array(top10.tools, "Top 10");
  if (priorities.length !== 10 || new Set(priorities.map((p) => p.tool_id)).size !== 10) fail("counts", "Expected ten unique priorities");
  priorities.forEach((p, index) => {
    const e = byId[p.tool_id];
    if (p.rank !== index + 1 || !e || !e.count_as_unique_tool || e.origin !== "OWN" || e.applicability !== "MAYA_NATIVE" ||
        !e.discovery.source_available || p.readiness !== "SOURCE_REVIEW_NEXT_NOT_EXECUTION_READY") fail("policy", "Top 10 are source review candidates only");
    if (array(p.source_refs, "Top 10 source refs").some((id) => !sourceById[id])) fail("crossref", "Unresolved priority source");
  });
  const rank = Object.fromEntries(priorities.map((p) => [p.tool_id, p.rank]));
  const categoryCounts = Object.fromEntries(CATEGORIES.map((id) => [id, id === "all" ? familyCount : entries.filter((e) => e.count_as_unique_tool && categoryFor(e) === id).length]));
  return freeze({ catalog, ledger, top10, entries, sources, byId, sourceById, rank, categoryCounts });
}
export async function decodeSnapshot(buffers) {
  const documents = {};
  for (const name of ["catalog", "sources", "top10"]) {
    const bytes = buffers[name];
    if (!(bytes instanceof ArrayBuffer) && !ArrayBuffer.isView(bytes)) fail("malformed", "Snapshot must arrive as pinned bytes");
    if (bytes.byteLength > 4 * 1024 * 1024) fail("size", "Snapshot exceeds the preview byte limit");
    const digest = [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))].map((v) => v.toString(16).padStart(2, "0")).join("");
    if (digest !== PINNED_SNAPSHOT[name]) fail("stale", `Pinned ${name} bytes do not match; no catalog was displayed`);
    try { documents[name] = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes)); }
    catch { fail("malformed", "Snapshot is not valid UTF-8 JSON"); }
  }
  return validateSnapshot(documents.catalog, documents.sources, documents.top10);
}
export async function loadSnapshot() {
  const documents = await Promise.all(["catalog", "sources", "top10"].map(async (name) => {
    const response = await fetch(new URL(`./data/${name === "top10" ? "top10" : name}.v1.json`, import.meta.url),
      { method: "GET", credentials: "omit", cache: "no-store", redirect: "error" });
    if (!response.ok) fail("transport", "The pinned local snapshot is unavailable");
    return [name, await response.arrayBuffer()];
  }));
  return decodeSnapshot(Object.fromEntries(documents));
}
export const defaultViewState = () => ({ query: "", category: "all", collection: "all", origin: "all", scope: "all",
  favoritesOnly: false, favorites: [], layout: "grid", sort: "priority", selectedId: "MAYA-019", inspectorTab: "overview" });
export function selectEntries(model, state = defaultViewState()) {
  const query = String(state.query || "").trim().toLocaleLowerCase();
  const favorites = new Set(state.favorites || []);
  const includesFeatures = state.collection === "installed" || (state.collection === "all" && query);
  const items = model.entries.filter((e) => {
    if (state.collection === "ancillary") {
      if (e.count_as_unique_tool) return false;
    } else if (!e.count_as_unique_tool && !(includesFeatures && e.integrated_feature)) return false;
    if (state.collection === "top10" && !model.rank[e.tool_id]) return false;
    if (state.collection === "own" && e.origin !== "OWN") return false;
    if (state.collection === "installed" && !["FILES_PRESENT", "REPORTED_INSTALLED"].includes(e.installation.status)) return false;
    if (state.collection === "external" && e.applicability === "MAYA_NATIVE") return false;
    if (state.collection === "legacy" && !/Legacy/i.test(e.category)) return false;
    if (state.category && state.category !== "all" && categoryFor(e) !== state.category) return false;
    if (state.origin && state.origin !== "all" && e.origin !== state.origin) return false;
    if (state.scope && state.scope !== "all" && e.applicability !== state.scope) return false;
    if (state.favoritesOnly && !favorites.has(e.tool_id)) return false;
    const searchable = [e.tool_id, e.title, e.category, ...(e.aliases || []), ...e.dependencies.static_hints].join(" ").toLocaleLowerCase();
    return !query || searchable.includes(query);
  });
  return items.sort((a, b) => (state.sort === "priority" ? (model.rank[a.tool_id] || 999) - (model.rank[b.tool_id] || 999) : 0)
    || a.title.localeCompare(b.title) || a.tool_id.localeCompare(b.tool_id));
}
export function inspectorFor(model, toolId) {
  const entry = model.byId[toolId];
  if (!entry) fail("not_found", "Selected metadata record is unavailable");
  return freeze({ entry, category: categoryFor(entry), sources: entry.source_refs.map((id) => model.sourceById[id]),
    priority: model.top10.tools.find((p) => p.tool_id === toolId) || null });
}
export function toggleFavorite(model, state, toolId) {
  if (!model.byId[toolId]) fail("not_found", "Cannot favorite an unknown metadata record");
  const ids = new Set(state.favorites); ids.has(toolId) ? ids.delete(toolId) : ids.add(toolId);
  return { ...state, favorites: [...ids] };
}
export function displayValue(value) {
  if (value === null || value === undefined || value === "UNKNOWN") return "Unknown";
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.length ? value.map(displayValue).join(" · ") : "None recorded";
  if (object(value)) return Object.entries(value).map(([key, v]) => `${key}: ${displayValue(v)}`).join(" · ");
  return String(value);
}
