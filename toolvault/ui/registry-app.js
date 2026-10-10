// ToolVault P13 - Registry browser. Read-only view of P12 controller snapshots.
// DOM is built with createElement/textContent only. Same-origin GET requests to /api/v1/ only.
import { STATUS, createRegistryController } from "./browser/adapters/registry/index.js";

const $ = (id) => document.getElementById(id);

const INVENTORY_LABEL = Object.freeze({
  DISCOVERED: "Discovered", METADATA_RECORDED: "Metadata recorded", BLOCKED: "Blocked", UNKNOWN: "Unknown (not recorded)",
});
const VERIFICATION_LABEL = Object.freeze({
  REPORTED: "Reported", STATIC_CHECKED: "Static checked", VERIFIED: "Verified", UNKNOWN: "Unknown (not recorded)",
});
const GRADE_LABEL = Object.freeze({
  source_located: "Source located", reported_test: "Reported test", reproduced_test: "Reproduced test",
  observed_runtime: "Observed runtime", verified_runtime: "Verified runtime",
});
const UNAVAILABLE_FIELDS = Object.freeze([
  ["sources", "Sources"], ["sourcePreview", "Source preview"], ["compatibility", "Compatibility"],
  ["installedState", "Installed state"], ["license", "Family license"],
]);
const NARROW = "(max-width: 900px)";

// ---------------------------------------------------------------- transport (same origin, GET only)
async function transport(path, { signal } = {}) {
  if (typeof path !== "string" || !path.startsWith("/api/v1/")) throw new Error("Blocked a non-API request");
  const response = await fetch(path, {
    method: "GET", credentials: "omit", cache: "no-store", redirect: "error", signal,
    headers: { Accept: "application/json" },
  });
  let body = null;
  try { body = await response.json(); } catch { body = null; }
  return { status: response.status, body };
}

const controller = createRegistryController({ transport });
const ui = { query: "", category: "", sort: "name", selectedId: null, focusedRowId: null, focusAfterEvidence: false };
const rendered = { catalog: "", categories: "", inspector: "", status: "" };
let searchTimer;

// ---------------------------------------------------------------- DOM helpers
function el(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (text !== undefined && text !== null) item.textContent = String(text);
  return item;
}

function setText(target, text, kind = "") {
  target.textContent = text;
  target.classList.toggle("error", kind === "error");
  target.classList.toggle("warning", kind === "warning");
}

function errorText(error, subject) {
  if (!error) return `${subject} failed.`;
  const ref = error.httpStatus ? `HTTP ${error.httpStatus} · ${error.code}` : error.code;
  switch (error.kind) {
    case "stale": return `${subject} was discarded because the Registry changed (${ref}). Reload from the current Registry.`;
    case "unavailable": return `The Registry is unavailable (${ref}). No data is shown. Retry later.`;
    case "not_found": return `${subject}: not found in the current Registry revision (${ref}).`;
    case "too_large": return `${subject} exceeds the server display bound (${ref}). It is not expanded.`;
    case "uri_too_long": return `${subject}: the request is too long (${ref}). Shorten the search.`;
    case "invalid_request": return `${subject}: the request was rejected (${ref}).`;
    case "malformed": return `${subject}: the Registry response did not match the expected contract (${ref}). Nothing from it is shown.`;
    case "transport": return `${subject}: network error (${error.message}). Retry.`;
    default: return `${subject}: unexpected response (${ref}).`;
  }
}

function statusWord(map, code) {
  return `${map[code] ?? code} · ${code}`;
}

function short(revision) {
  return revision ? revision.slice(0, 12) : "none";
}

// ---------------------------------------------------------------- actions
function loadCatalog() {
  controller.catalog.load({ query: ui.query, category: ui.category, sort: ui.sort }).catch(showInputError);
}

function showInputError(error) {
  setText($("catalog-state"), errorText(error, "Catalog"), "error");
}

function selectFamily(familyId) {
  ui.selectedId = familyId;
  controller.detail.select(familyId).catch((error) => setInspectorMessage(errorText(error, "Inspector"), "error"));
  if (window.matchMedia(NARROW).matches) $("inspector-title").focus();
}

async function reloadAll() {
  const state = controller.getState();
  if (state.catalog.params) await controller.catalog.restart();
  else await controller.catalog.load({ query: ui.query, category: ui.category, sort: ui.sort });
  await controller.categories.loadAll();
  if (ui.selectedId) await controller.detail.select(ui.selectedId);
}

// ---------------------------------------------------------------- status bar (document state)
function renderStatus(state) {
  const resources = [state.catalog, state.categories, state.detail, state.evidence];
  const stale = resources.some((r) => r.status === STATUS.STALE);
  const unavailable = resources.some((r) => r.status === STATUS.UNAVAILABLE);
  const revision = state.catalog.revision || state.categories.revision || state.detail.revision;
  const key = [stale, unavailable, revision].join("|");
  if (key === rendered.status) return;
  rendered.status = key;
  const target = $("registry-status");
  if (stale) setText(target, "The Registry changed while you were browsing. Discarded lists and records are no longer shown.", "warning");
  else if (unavailable) setText(target, "The Registry is unavailable. No Registry data is shown.", "error");
  else if (revision) setText(target, `Registry revision ${short(revision)} · read-only`);
  else setText(target, "Connecting to the Registry…");
  $("reload").hidden = !(stale || unavailable);
}

// ---------------------------------------------------------------- categories
function renderCategories(state) {
  const c = state.categories;
  const key = [c.status, c.revision, c.items.map((t) => `${t.categoryId}:${t.familyCount}`).join(","), c.error?.code].join("|");
  if (key === rendered.categories) return;
  rendered.categories = key;
  const select = $("category");
  const chosen = ui.category;
  select.replaceChildren();
  const all = el("option", "", "All categories");
  all.value = "";
  select.append(all);
  let unreviewed = 0;
  for (const tile of c.items) {
    const label = tile.presentation.reviewed ? tile.presentation.label : `${tile.presentation.label} (unreviewed label)`;
    if (!tile.presentation.reviewed) unreviewed += 1;
    const option = el("option", "", `${label} · ${tile.familyCount} ${tile.familyCount === 1 ? "family" : "families"}`);
    option.value = tile.categoryId;
    select.append(option);
  }
  if (chosen && !c.items.some((tile) => tile.categoryId === chosen)) {
    const kept = el("option", "", `${chosen} (current filter)`);
    kept.value = chosen;
    select.append(kept);
  }
  select.value = chosen;
  const hint = $("category-state");
  if (c.status === STATUS.LOADING) setText(hint, "Loading categories…");
  else if (c.status === STATUS.READY) setText(hint, `${c.items.length} categories${unreviewed ? ` · ${unreviewed} shown by Registry id (no reviewed label yet)` : ""}. Counts are per category and are not summed.`);
  else if (c.status === STATUS.EMPTY) setText(hint, "No categories are published in this Registry revision.");
  else if (c.status === STATUS.IDLE) setText(hint, "");
  else setText(hint, errorText(c.error, "Categories"), c.status === STATUS.STALE ? "warning" : "error");
}

// ---------------------------------------------------------------- catalog
function catalogRow(card, selected, focusable) {
  const row = el("li", "catalog-item");
  const button = el("button", "");
  button.type = "button";
  button.setAttribute("role", "option");
  button.setAttribute("aria-selected", String(selected));
  button.dataset.familyId = card.familyId;
  button.tabIndex = focusable ? 0 : -1;
  button.append(el("strong", "", card.displayName));
  button.append(el("small", "", `Categories: ${card.categoryIds.join(" · ") || "none listed"}`));
  const statuses = el("span", "status-line");
  statuses.append(el("span", "status-chip", `Inventory: ${statusWord(INVENTORY_LABEL, card.inventoryStatus)}`));
  statuses.append(el("span", "status-chip", `Verification: ${statusWord(VERIFICATION_LABEL, card.verificationStatus)}`));
  button.append(statuses);
  const grades = card.evidenceGrades.map((g) => GRADE_LABEL[g] ?? g).join(", ") || "none recorded";
  button.append(el("small", "", `Registered package versions: ${card.versionCount} · Family evidence grades: ${grades}`));
  button.addEventListener("click", () => selectFamily(card.familyId));
  button.addEventListener("focus", () => { ui.focusedRowId = card.familyId; });
  row.append(button);
  return row;
}

function renderCatalog(state) {
  const c = state.catalog;
  const key = [c.status, c.revision, c.items.map((x) => x.familyId).join(","), ui.selectedId, c.hasMore, c.error?.code].join("|");
  if (key === rendered.catalog) return;
  rendered.catalog = key;
  const list = $("catalog-list");
  const hadFocus = list.contains(document.activeElement);
  const busy = c.status === STATUS.LOADING || c.status === STATUS.LOADING_MORE;
  if (busy) list.setAttribute("aria-busy", "true"); else list.removeAttribute("aria-busy");
  const stateLine = $("catalog-state");
  const more = $("catalog-more");
  const retry = $("catalog-retry");
  more.hidden = true; more.disabled = false; retry.hidden = true;

  if (c.status === STATUS.LOADING) {
    list.replaceChildren();
    setText(stateLine, "Loading catalog…");
  } else if (c.status === STATUS.EMPTY) {
    list.replaceChildren();
    setText(stateLine, "No tool families are published in this Registry revision.");
  } else if (c.status === STATUS.NO_MATCH) {
    list.replaceChildren();
    setText(stateLine, "No families match this search or category.");
  } else if (c.status === STATUS.READY || c.status === STATUS.LOADING_MORE) {
    const focusId = c.items.some((x) => x.familyId === ui.focusedRowId) ? ui.focusedRowId : c.items[0]?.familyId;
    ui.focusedRowId = focusId;
    list.replaceChildren(...c.items.map((card) => catalogRow(card, card.familyId === ui.selectedId, card.familyId === focusId)));
    setText(stateLine, `${c.items.length} ${c.items.length === 1 ? "family" : "families"} shown${c.hasMore ? " · more are available" : ""}.`);
    if (c.status === STATUS.LOADING_MORE) {
      more.hidden = false; more.disabled = true; more.textContent = "Loading more families…";
    } else if (c.hasMore) {
      more.hidden = false; more.textContent = "Load next page of families (adds to this list)";
    }
    if (hadFocus) list.querySelector(`button[data-family-id="${CSS.escape(focusId ?? "")}"]`)?.focus();
  } else {
    list.replaceChildren();
    setText(stateLine, errorText(c.error, "Catalog"), c.status === STATUS.STALE ? "warning" : "error");
    retry.hidden = c.status === STATUS.STALE;
  }
  const hidden = $("hidden-selection");
  const visible = c.items.some((x) => x.familyId === ui.selectedId);
  hidden.hidden = !ui.selectedId || visible || state.detail.status !== STATUS.READY;
  hidden.textContent = hidden.hidden ? "" : "The selected family is not in the current list. Its Inspector stays open.";
}

// ---------------------------------------------------------------- inspector
function setInspectorMessage(text, kind = "") {
  const p = el("p", "state", text);
  if (kind) p.classList.add(kind);
  $("inspector").replaceChildren(p);
}

function meta(list, name, value) {
  list.append(el("dt", "", name));
  list.append(el("dd", "", value));
}

function provenanceText(p) {
  return `${p.originKind} · trust ${p.trustLevel} · observed ${p.observedAt}`;
}

function section(target, title) {
  target.append(el("h3", "section-title", title));
}

function renderModel(model, evidence) {
  const target = $("inspector");
  const nodes = [];
  const holder = { append: (...items) => nodes.push(...items) };
  holder.append(el("h3", "family-title", model.displayName));
  holder.append(el("p", model.summaryState === "empty" ? "state" : "", model.summaryState === "empty" ? "No summary recorded." : model.summary));
  const dl = el("dl", "meta");
  meta(dl, "Family id", model.familyId);
  meta(dl, "Categories", model.categoryIds.join(" · ") || "none listed");
  meta(dl, "Inventory status", statusWord(INVENTORY_LABEL, model.inventoryStatus));
  meta(dl, "Verification status", statusWord(VERIFICATION_LABEL, model.verificationStatus));
  meta(dl, "Family provenance", provenanceText(model.familyProvenance));
  meta(dl, "Registry revision", short(model.catalogRevision));
  holder.append(dl);
  holder.append(el("p", "hint", "Inventory and verification are Registry fields as published. They are not derived from packages or evidence."));

  section(holder, `Registered package versions (${model.packages.length})`);
  if (model.packages.length === 0) {
    holder.append(el("p", "state", "No package versions are registered for this family. This does not mean the tool is missing or not installed."));
  } else {
    const list = el("ul", "evidence-list");
    for (const pkg of model.packages) {
      const li = el("li", "");
      li.append(el("strong", "", `Version label: ${pkg.versionLabel}`));
      li.append(el("p", "", `Package version id: ${pkg.packageVersionId} · Source kind: ${pkg.sourceKind} · License status: ${pkg.licenseStatus}`));
      li.append(el("small", "", `Provenance: ${provenanceText(pkg.provenance)}`));
      list.append(li);
    }
    holder.append(list);
  }

  section(holder, `Claims (${model.claims.length})`);
  if (model.claims.length === 0) {
    holder.append(el("p", "state", "No claims are recorded for this family or its packages."));
  } else {
    const list = el("ul", "evidence-list");
    for (const claim of model.claims) {
      const li = el("li", "");
      li.append(el("strong", "", `${claim.field}: ${claim.value}`));
      li.append(el("p", "", `Scope: ${claim.scope} ${claim.subjectId} · Class: ${claim.claimClass} · Evidence: ${claim.evidenceId ?? "none linked"}`));
      li.append(el("small", "", `Provenance: ${provenanceText(claim.provenance)}`));
      list.append(li);
    }
    holder.append(list);
  }

  section(holder, "Family-scoped evidence");
  holder.append(el("p", "hint", "Evidence recorded for this family only. Package-scoped evidence is not part of this view. Evidence grades do not set the verification status."));
  const evState = evidence.status;
  if (evState === STATUS.READY || evState === STATUS.LOADING_MORE) {
    if (evidence.items.length === 0) {
      holder.append(el("p", "state", "No family-scoped evidence is recorded."));
    } else {
      const list = el("ul", "evidence-list");
      list.id = "evidence-list";
      evidence.items.forEach((item, index) => {
        const li = el("li", "");
        li.tabIndex = -1;
        li.dataset.index = String(index);
        li.append(el("strong", "", `${GRADE_LABEL[item.grade] ?? item.grade} · ${item.grade}`));
        li.append(el("p", "", item.claim));
        li.append(el("small", "", `Recorded ${item.recordedAt} · Limitations: ${item.limitations.join("; ") || "none recorded"}`));
        list.append(li);
      });
      holder.append(list);
    }
    if (evidence.total > 0) holder.append(el("p", "hint", `${evidence.loaded} of ${evidence.total} family evidence records shown${evidence.duplicatesSkipped ? ` · ${evidence.duplicatesSkipped} duplicate skipped` : ""}.`));
    if (evidence.hasMore || evState === STATUS.LOADING_MORE) {
      const more = el("button", "action", evState === STATUS.LOADING_MORE ? "Loading more evidence…" : `Load more evidence (${evidence.loaded} of ${evidence.total} shown)`);
      more.type = "button";
      more.id = "evidence-more";
      more.disabled = evState === STATUS.LOADING_MORE;
      more.addEventListener("click", () => {
        ui.focusAfterEvidence = evidence.loaded;
        controller.evidence.loadMore().catch((error) => setInspectorMessage(errorText(error, "Evidence"), "error"));
      });
      holder.append(more);
    }
  } else if (evState === STATUS.ERROR || evState === STATUS.UNAVAILABLE) {
    holder.append(el("p", "state error", errorText(evidence.error, "Evidence")));
    const retry = el("button", "action", "Reload this record");
    retry.type = "button";
    retry.addEventListener("click", () => controller.detail.restart().catch(() => {}));
    holder.append(retry);
  }

  section(holder, "Not provided by the Registry");
  const missing = el("dl", "meta");
  for (const [key, label] of UNAVAILABLE_FIELDS) meta(missing, label, model.unavailable[key] === "unavailable" ? "Unavailable in Registry mode" : model.unavailable[key]);
  holder.append(missing);
  target.replaceChildren(...nodes);
}

function renderInspector(state) {
  const d = state.detail;
  const e = state.evidence;
  const key = [d.status, d.familyId, d.revision, d.error?.code, e.status, e.loaded, e.hasMore, e.error?.code].join("|");
  if (key === rendered.inspector) return;
  rendered.inspector = key;
  const target = $("inspector");
  if (d.status === STATUS.LOADING) target.setAttribute("aria-busy", "true"); else target.removeAttribute("aria-busy");
  if (d.status === STATUS.IDLE) setInspectorMessage("Select a family to inspect its Registry record.");
  else if (d.status === STATUS.LOADING) setInspectorMessage("Loading the Registry record…");
  else if (d.status === STATUS.READY && d.model) {
    const hadFocus = target.contains(document.activeElement);
    renderModel(d.model, e);
    if (ui.focusAfterEvidence !== false && e.status === STATUS.READY) {
      const firstNew = target.querySelector(`#evidence-list li[data-index="${ui.focusAfterEvidence}"]`);
      (firstNew || $("evidence-more") || $("inspector-title")).focus();
      ui.focusAfterEvidence = false;
    } else if (hadFocus) {
      ($("evidence-more") || $("inspector-title")).focus();
    }
  } else {
    setInspectorMessage(errorText(d.error, "Inspector"), d.status === STATUS.STALE ? "warning" : "error");
    if (d.status !== STATUS.STALE && d.familyId) {
      const retry = el("button", "action", "Retry loading this record");
      retry.type = "button";
      retry.addEventListener("click", () => controller.detail.restart().catch(() => {}));
      target.append(retry);
    }
  }
}

// ---------------------------------------------------------------- wiring
function render(state) {
  renderStatus(state);
  renderCategories(state);
  renderCatalog(state);
  renderInspector(state);
}

controller.subscribe(render);

$("search").addEventListener("input", (event) => {
  ui.query = event.target.value;
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadCatalog, 150);
});
$("category").addEventListener("change", (event) => { ui.category = event.target.value; loadCatalog(); });
$("sort").addEventListener("change", (event) => { ui.sort = event.target.value; loadCatalog(); });
$("catalog-more").addEventListener("click", () => controller.catalog.loadMore().catch(showInputError));
$("catalog-retry").addEventListener("click", () => {
  loadCatalog();
  const categories = controller.getState().categories.status;
  if (categories !== STATUS.READY && categories !== STATUS.EMPTY && categories !== STATUS.LOADING) {
    controller.categories.loadAll().catch(() => {});
  }
});
$("reload").addEventListener("click", () => { reloadAll().catch(showInputError); });
$("catalog-list").addEventListener("keydown", (event) => {
  if (!event.target.matches("button[role=option]")) return;
  const buttons = [...$("catalog-list").querySelectorAll("button[role=option]")];
  const index = buttons.indexOf(event.target);
  let next = index;
  if (event.key === "ArrowDown") next = Math.min(index + 1, buttons.length - 1);
  else if (event.key === "ArrowUp") next = Math.max(index - 1, 0);
  else if (event.key === "Home") next = 0;
  else if (event.key === "End") next = buttons.length - 1;
  else if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    selectFamily(event.target.dataset.familyId);
    return;
  } else return;
  event.preventDefault();
  buttons.forEach((button) => { button.tabIndex = -1; });
  buttons[next].tabIndex = 0;
  buttons[next].focus();
});

render(controller.getState());
loadCatalog();
controller.categories.loadAll().catch(() => {});
