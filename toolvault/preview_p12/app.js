// Vanilla P1.2 preview over the immutable sanitized P1.1 snapshot.
// Literal DOM helper and selection/focus vocabulary adapt Graphite registry-app.js
// at 705020b2f090e4579eaa608542538298a654b1e5. No Registry API or execution adapter.
import { PINNED_SNAPSHOT, CATEGORIES, COLLECTIONS, loadSnapshot, defaultViewState, selectEntries,
  inspectorFor, categoryFor, toggleFavorite, displayValue } from "./model.js";

const $ = (id) => document.getElementById(id);
function el(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (text !== undefined) item.textContent = String(text);
  return item;
}
let model = null, state = defaultViewState(), visibleEntries = [], searchTimer;
const tabs = ["overview", "sources", "history", "requirements"];
const originNames = { OWN: "Our tool", THIRD_PARTY: "Third party", STOCK: "Maya stock", UNKNOWN: "Unclassified" };
const scopeNames = { MAYA_NATIVE: "Maya native", CROSS_DCC: "Cross-DCC", EXTERNAL_REFERENCE: "External reference" };
const installNames = { UNKNOWN: "Installation unknown", FILES_PRESENT: "Files present", REPORTED_INSTALLED: "Installation reported", STATIC_INSTALL_CONFIRMED: "Static manifest confirmed" };
function announce(text) { $("announcer").textContent = text; }
function summaryValue(entry) {
  const known = entry.versions.filter((v) => v.value !== "UNKNOWN" && v.value !== null &&
    !(typeof v.value === "object" && v.value?.value === null));
  if (known.length > 1) return "Multiple source labels · inspect lanes";
  const version = known[0];
  const label = version && /HISTORICAL/i.test(version.lane) ? "Historical source" :
    version && /CURRENT_STATIC/i.test(version.lane) ? "Static declaration" : "Source label";
  const text = version ? `${label}: ${displayValue(version.value)}` : "Unknown";
  return text.length > 110 ? text.slice(0, 107) + "…" : text;
}
function detailList(pairs) {
  const list = el("dl", "metadata-list");
  for (const [name, value] of pairs) list.append(el("dt", "", name), el("dd", "", displayValue(value)));
  return list;
}
function section(title, note) {
  const block = el("section", "detail-section");
  block.append(el("h3", "", title));
  if (note) block.append(el("p", "detail-note", note));
  return block;
}
function renderCategories() {
  const nodes = CATEGORIES.map((category) => {
    const button = el("button", "category-tile");
    button.type = "button"; button.dataset.category = category;
    button.setAttribute("aria-label", `${category.toUpperCase()} · ${model.categoryCounts[category]} families in the complete snapshot`);
    button.setAttribute("aria-pressed", String(state.category === category));
    const glyph = el("span", "category-glyph art-sprite"); glyph.dataset.art = category; glyph.setAttribute("aria-hidden", "true");
    button.append(glyph, el("span", "category-label", category.toUpperCase()), el("span", "category-count", model.categoryCounts[category]));
    button.addEventListener("click", () => { state.category = category; renderCatalog(); renderCategories(); renderInspector();
      $("category-rack").querySelector(`[data-category="${category}"]`)?.focus({ preventScroll: true }); });
    return button;
  });
  $("category-rack").replaceChildren(...nodes);
}
function selectTool(id, fromKeyboard = false) {
  state.selectedId = id;
  for (const card of $("tool-grid").querySelectorAll(".tool-card")) {
    const selected = card.dataset.toolId === id;
    card.dataset.selected = String(selected);
    card.querySelector(".card-select").setAttribute("aria-pressed", String(selected));
  }
  renderInspector();
  if (window.matchMedia("(max-width: 700px)").matches) {
    document.body.dataset.mobileView = "inspector";
    $("inspector-title").tabIndex = -1;
    $("inspector-title").focus({ preventScroll: true });
    $("inspector").scrollIntoView({ block: "start", behavior: "instant" });
  } else if (fromKeyboard) announce(`Selected ${model.byId[id].title}. Details are in the Inspector.`);
}
function renderCatalog() {
  if (!model) return;
  const focusedId = document.activeElement?.closest(".tool-card")?.dataset.toolId;
  const focusedFavorite = document.activeElement?.classList.contains("favorite-button");
  visibleEntries = selectEntries(model, state);
  const rovingId = [focusedId, state.selectedId, visibleEntries[0]?.tool_id].find((id) => visibleEntries.some((entry) => entry.tool_id === id));
  $("tool-grid").dataset.layout = state.layout;
  $("grid-view").setAttribute("aria-pressed", String(state.layout === "grid"));
  $("list-view").setAttribute("aria-pressed", String(state.layout === "list"));
  $("favorites-filter").setAttribute("aria-pressed", String(state.favoritesOnly));
  const ancillary = state.collection === "ancillary";
  const resultKind = ancillary ? "ancillary records" :
    visibleEntries.some((entry) => entry.integrated_feature) ? "records" : "families";
  $("result-count").textContent = `${visibleEntries.length} ${resultKind}`;
  $("catalog-status").textContent = visibleEntries.length
    ? (ancillary ? "Separate supporting records — excluded from the 83-family total." :
      state.collection === "top10" ? "Top 10 are source-review priorities. None is approved to run." : "All execution remains DENY. Select a card to inspect its evidence.")
    : "No metadata matches. Clear the search or reset filters. A zero count does not mean a tool is uninstalled.";
  const cards = visibleEntries.map((entry, index) => {
    const card = el("article", "tool-card"); card.dataset.toolId = entry.tool_id;
    card.dataset.selected = String(entry.tool_id === state.selectedId);
    const choose = el("button", "card-select"); choose.type = "button"; choose.dataset.toolId = entry.tool_id;
    choose.setAttribute("aria-pressed", String(entry.tool_id === state.selectedId));
    choose.setAttribute("aria-label", `Inspect ${entry.title}`); choose.tabIndex = entry.tool_id === rovingId ? 0 : -1;
    choose.append(el("span", "card-title", entry.title));
    const art = el("span", "tool-illustration art-sprite"); art.dataset.art = categoryFor(entry); art.setAttribute("aria-hidden", "true");
    choose.append(art, el("span", "card-id", entry.tool_id), el("span", "card-version", `Version evidence: ${summaryValue(entry)}`));
    const evidence = el("span", "card-evidence");
    evidence.append(el("span", "", `${originNames[entry.origin]} · ${scopeNames[entry.applicability]}`),
      el("span", "", `${entry.discovery.source_available ? "Source present" : "Reference only"} · ${installNames[entry.installation.status]}`),
      el("span", "", "Current test: NOT_RUN · Approval: NOT_GRANTED"));
    choose.append(evidence, el("span", "card-caption", "Category illustration"));
    choose.addEventListener("click", (event) => selectTool(entry.tool_id, event.detail === 0));
    const favorite = el("button", "favorite-button", state.favorites.includes(entry.tool_id) ? "★" : "☆");
    favorite.type = "button"; favorite.setAttribute("aria-label", `Session favorite: ${entry.title}`);
    favorite.setAttribute("aria-pressed", String(state.favorites.includes(entry.tool_id)));
    favorite.addEventListener("click", () => { state = toggleFavorite(model, state, entry.tool_id); renderCatalog(); renderInspector(); announce("Session favorite updated; execution permission is unchanged."); });
    card.append(choose, favorite); return card;
  });
  $("tool-grid").replaceChildren(...cards);
  if (focusedId) {
    const retained = $("tool-grid").querySelector(`[data-tool-id="${focusedId}"] ${focusedFavorite ? ".favorite-button" : ".card-select"}`);
    const fallback = state.favoritesOnly ? $("favorites-filter") : $("tool-grid").querySelector(".card-select") || $("search");
    (retained || fallback).focus({ preventScroll: true });
  }
}
function renderOverview(info) {
  const { entry: e, priority } = info;
  const block = section("Evidence, not execution permission");
  block.append(detailList([
    ["Origin", originNames[e.origin]], ["Applicability", scopeNames[e.applicability]], ["Source category", e.category],
    ["Record type", e.count_as_unique_tool ? "Counted tool family" : `Ancillary · ${e.entry_kind}`],
    ["Source", e.discovery.source_available ? "Source/reference metadata marked available" : "Executable source not established"],
    ["Installation evidence", installNames[e.installation.status]], ["Currently loaded", "NOT_QUERIED"],
    ["Current runtime test", "NOT_RUN"], ["ToolVault approval", "NOT_GRANTED"], ["Execution", "DENY"],
  ]));
  if (priority) block.append(el("p", "priority-note", `Source-review priority ${priority.rank}/10 · ${priority.rationale}`));
  if (!visibleEntries.some((item) => item.tool_id === e.tool_id)) block.append(el("p", "detail-note", "This selected record is outside the current search/filter results."));
  const versions = section("Version evidence", "Static declarations and source lanes; not a latest-release or loaded-version claim.");
  for (const version of e.versions) versions.append(detailList([["Lane", version.lane], ["Declared value", version.value],
    ["Source commit", version.source_commit], ["Git blob SHA-1", version.primary_git_blob_sha], ["SHA-256", version.sha256], ["Hash scope", version.hash_scope]]));
  const feature = e.integrated_feature;
  if (!feature) return [block, versions];
  const integrated = section("Integrated system feature", feature.description);
  integrated.append(detailList([
    ["Parent system", `${feature.parent_system} (${feature.parent_tool_id})`], ["Platform", feature.platform],
    ["Default", feature.default_state], ["Operations", feature.operations], ["Production status", feature.production_status],
    ["QA status", feature.qa_status], ["Lifecycle", feature.lifecycle], ["Active release", feature.active_release],
    ["Published commit", feature.published_commit], ["Update channel", feature.update_channel], ["Rollback release", feature.rollback.release],
  ]));
  return [integrated, block, versions];
}
function safePublicURLs(source) {
  const urls = new Set();
  for (const value of [source.public_url, source.source_ref, source.url, source.public_source_ref, source.owner_report_url]) {
    if (typeof value !== "string") continue;
    try { const url = new URL(value); if (url.protocol === "https:" && !url.username && !url.password) urls.add(url.href); }
    catch { /* A logical source reference need not be a URL. */ }
  }
  return [...urls];
}
function renderSources(info) {
  const block = section("Source provenance", "Public metadata only. Private evidence IDs are not resolved to owner paths or source code.");
  for (const source of info.sources) {
    const item = el("article", "source-record");
    item.append(el("h3", "mono", source.source_id), detailList([["Kind", source.kind], ["Logical reference", source.title || source.path || source.repository || source.source_id],
      ["Repository", source.repository], ["Source commit", source.commit || source.commit_sha],
      ["SHA-256", source.sha256], ["Git blob SHA-1", source.git_blob_sha],
      ["Hash scope", source.hash_scope || source.read_policy || "Not recorded"]]));
    // These hashes name different artifacts; they must not alias a source digest.
    const extra = [["Observed repository HEAD", source.observed_head], ["QA report Git blob SHA-1", source.qa_git_blob_sha],
      ["Launcher SHA-256", source.launcher_sha256], ["Report body SHA-256", source.body_sha256],
      ["Historical original digest prefix (16 chars)", source.historical_original_sha256_prefix16],
      ["Historical raw bytes identical", source.historical_raw_byte_identical],
      ["Source bytes", source.size_bytes ?? source.bytes], ["Static parse record", source.static_ast],
      ["Historical parse record", source.recorded_historical_ast]].filter(([, value]) => value !== undefined && value !== null);
    if (extra.length) item.append(detailList(extra));
    const urls = safePublicURLs(source);
    if (urls.length) {
      const links = el("p", "source-links");
      urls.forEach((url, index) => {
        if (index) links.append(document.createTextNode(" · "));
        const link = el("a", "source-link", index ? "Additional public evidence" : "Open public evidence");
        link.href = url; link.target = "_blank"; link.rel = "noopener noreferrer"; links.append(link);
      });
      item.append(links);
    } else item.append(el("p", "detail-note", source.private_evidence_id ?
      "Owner-private/local evidence. No source path or file is exposed in this preview." : "No public URL recorded in this snapshot. Source files are not loaded by this preview."));
    block.append(item);
  }
  return [block];
}
function renderHistory(info) {
  const block = section("Historical reports", "Source-scoped testimony retained from the catalog. Not current testing, loading or ToolVault approval.");
  const reports = info.entry.tests.historical_reports;
  if (!reports.length) block.append(el("p", "detail-note", "No historical reports recorded. Current runtime remains NOT_RUN."));
  for (const report of reports) block.append(el("article", "history-record", displayValue(report)));
  const lanes = section("Observation lanes", "Installation and runtime claims remain attached to the lane that reported them.");
  for (const observation of info.entry.observations) lanes.append(detailList([["Lane", observation.lane], ["Discovery", observation.discovery_status],
    ["Installation claim", observation.installation_status], ["Runtime claim", observation.runtime_status], ["Trust claim", observation.trust_status], ["Source refs", observation.source_refs]]));
  return [block, lanes];
}
function renderRequirements(info) {
  const e = info.entry, block = section("Before any future use", "This preview cannot perform these steps or change their status.");
  block.append(detailList([["Entrypoint", e.entrypoint], ["Dependencies", e.dependencies.status], ["Static import hints", e.dependencies.static_hints],
    ["Rights / license", e.license], ["Compatibility", e.compatibility.notes], ["Current compatibility test", "NOT_RUN"]]));
  const list = el("ul", "requirements-list");
  for (const text of info.priority?.required_next || ["Exact source and complete dependency review", "Rights/license clarification", "Hash-bound sidecar and explicit owner permission", "Separately accepted real Maya compatibility/runtime gate"]) list.append(el("li", "", text));
  block.append(list);
  const limitations = section("Recorded limitations");
  for (const note of e.limitations || []) limitations.append(el("p", "detail-note", displayValue(note)));
  if (e.related_entries.length) limitations.append(detailList([["Related metadata records", e.related_entries]]));
  return [block, limitations];
}
function renderInspector() {
  if (!model || !state.selectedId) return;
  const info = inspectorFor(model, state.selectedId), e = info.entry;
  $("inspector-title").textContent = e.title; $("inspector-id").textContent = e.tool_id;
  $("inspector-art").dataset.art = info.category;
  $("inspector-tabbar").replaceChildren(...tabs.map((tab) => {
    const button = el("button", "inspector-tab", tab[0].toUpperCase() + tab.slice(1));
    button.id = `tab-${tab}`; button.type = "button"; button.setAttribute("role", "tab");
    button.setAttribute("aria-selected", String(state.inspectorTab === tab)); button.setAttribute("aria-controls", "inspector-content");
    button.tabIndex = state.inspectorTab === tab ? 0 : -1;
    button.addEventListener("click", () => { state.inspectorTab = tab; renderInspector(); $(`tab-${tab}`).focus({ preventScroll: true }); });
    return button;
  }));
  $("inspector-content").setAttribute("aria-labelledby", `tab-${state.inspectorTab}`);
  const renderer = { overview: renderOverview, sources: renderSources, history: renderHistory, requirements: renderRequirements };
  $("inspector-content").replaceChildren(...renderer[state.inspectorTab](info));
  $("inspector-footer-text").textContent = `${e.source_refs.length} linked source records · checked ${e.last_checked} · P1.1 ${PINNED_SNAPSHOT.commit.slice(0, 12)}`;
}
function syncControls() {
  $("search").value = state.query; $("collection-filter").value = state.collection;
  $("origin-filter").value = state.origin; $("scope-filter").value = state.scope;
}
function wire() {
  $("collection-filter").replaceChildren(...COLLECTIONS.map(([value, label]) => { const option = el("option", "", label); option.value = value; return option; }));
  $("search").addEventListener("input", () => { clearTimeout(searchTimer); state.query = $("search").value; searchTimer = setTimeout(() => { renderCatalog(); renderInspector(); }, 100); });
  for (const [id, field] of [["collection-filter", "collection"], ["origin-filter", "origin"], ["scope-filter", "scope"]])
    $(id).addEventListener("change", () => { state[field] = $(id).value; renderCatalog(); renderInspector(); });
  $("favorites-filter").addEventListener("click", () => { state.favoritesOnly = !state.favoritesOnly; renderCatalog(); renderInspector(); });
  $("reset-filters").addEventListener("click", () => { state = { ...defaultViewState(), favorites: state.favorites, selectedId: state.selectedId, layout: state.layout }; syncControls(); renderCategories(); renderCatalog(); renderInspector(); });
  for (const [id, layout] of [["grid-view", "grid"], ["list-view", "list"]]) $(id).addEventListener("click", () => { state.layout = layout; renderCatalog(); });
  $("tool-grid").addEventListener("keydown", (event) => {
    if (!event.target.matches(".card-select")) return;
    const buttons = [...$("tool-grid").querySelectorAll(".card-select")], index = buttons.indexOf(event.target);
    const cols = state.layout === "list" ? 1 : getComputedStyle($("tool-grid")).gridTemplateColumns.split(" ").filter(Boolean).length || 1;
    let next = index;
    if (event.key === "ArrowRight") next++; else if (event.key === "ArrowLeft") next--;
    else if (event.key === "ArrowDown") next += cols; else if (event.key === "ArrowUp") next -= cols;
    else if (event.key === "Home") next = 0; else if (event.key === "End") next = buttons.length - 1; else return;
    event.preventDefault(); next = Math.max(0, Math.min(next, buttons.length - 1));
    buttons.forEach((button, i) => { button.tabIndex = i === next ? 0 : -1; });
    buttons[next]?.focus({ preventScroll: true }); buttons[next]?.scrollIntoView({ block: "nearest", inline: "nearest" });
  });
  $("inspector-tabbar").addEventListener("keydown", (event) => {
    let index = tabs.indexOf(state.inspectorTab);
    if (event.key === "ArrowRight") index = (index + 1) % tabs.length; else if (event.key === "ArrowLeft") index = (index + tabs.length - 1) % tabs.length;
    else if (event.key === "Home") index = 0; else if (event.key === "End") index = tabs.length - 1; else return;
    event.preventDefault(); state.inspectorTab = tabs[index]; renderInspector(); $(`tab-${state.inspectorTab}`).focus({ preventScroll: true });
  });
  $("back-to-catalog").addEventListener("click", () => { document.body.dataset.mobileView = "catalog"; $("search").focus({ preventScroll: true }); });
  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "f") {
      event.preventDefault(); document.body.dataset.mobileView = "catalog"; $("search").focus();
    }
    if (event.key === "Escape" && document.body.dataset.mobileView === "inspector") $("back-to-catalog").click();
  });
  let reflow;
  window.addEventListener("resize", () => {
    cancelAnimationFrame(reflow);
    reflow = requestAnimationFrame(() => {
      const active = document.activeElement;
      if (window.matchMedia("(max-width: 700px)").matches) {
        if (active?.closest(".browser-pane")) document.body.dataset.mobileView = "catalog";
        else if (active?.closest(".inspector-pane")) document.body.dataset.mobileView = "inspector";
      }
      if (active?.matches(".card-select, .favorite-button, .inspector-tab"))
        active.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "instant" });
    });
  });
}
async function start() {
  try {
    model = await loadSnapshot(); wire(); syncControls(); renderCategories(); renderCatalog(); renderInspector();
    const summary = model.catalog.summary;
    $("snapshot-counts").textContent = `${summary.unique_tool_families} families + ${summary.non_counted_components_config_and_uncertain_groups} ancillary · 0 execution approvals`;
    document.body.dataset.loaded = "true";
  } catch (error) {
    $("catalog-status").textContent = `Catalog unavailable: ${error.message}. No metadata or permissions were inferred.`;
    $("catalog-status").dataset.error = "true";
    $("snapshot-counts").textContent = "Snapshot validation failed";
    document.body.dataset.loaded = "error";
    for (const control of document.querySelectorAll("input, select, .toolbar button, .filter-strip button")) control.disabled = true;
  }
}
start();
