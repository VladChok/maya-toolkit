// ToolVault P13 - Registry browser. Read-only view of P12 controller snapshots.
// DOM is built with createElement/textContent only. Same-origin GET requests to /api/v1/ only.
// M1 (UI2-B): view-only return context, focus lifecycle and messaging are layered over the unchanged P12 controller.
// V1-I1.1: Library Home, Category Browser and the Graphite card catalog (Grid / Compact list, Comfortable / Dense)
// are local presentation over the same P12 snapshots. D1 keeps the selected card visible after a reflow; D2 hands
// focus to the first newly appended card after an explicit Load next page.
// V1-I1.3: in the catalog view at >900 px with enough height, Catalog and Inspector are independent scroll owners;
// every scroll operation goes through owner(region). Narrow and low windows keep M1 document scrolling.
// V1-I1.2: Graphite Inspector - identity, then Inventory, Verification, Registered versions, Claims, Provenance and
// Family evidence as one vertical flow over the same P12 detail model. Registry fields are labelled as published
// records, never as confirmed installed / compatible / verified properties. Long version and claim lists show five
// records and a local Show all control (no request).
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
const LIST_PREVIEW = 5;   // I1.2: registered versions / claims shown before "Show all" (local presentation only)
const NARROW = "(max-width: 900px)";
const SPLIT = "(min-width: 901px) and (min-height: 650px)";   // must match the split block in registry.css
const INSET = 16;   // CSS px between the viewport top and a positioned heading or row
const REVEAL_MARGIN = 8;   // D1/D2: breathing room for the card and its focus outline inside the scroll owner
const VIEWS = Object.freeze(["home", "categories", "catalog"]);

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
const ui = {
  query: "", category: "", sort: "name", selectedId: null, focusedRowId: null, focusAfterEvidence: false,
  origin: null,          // view-only return record (R1.2): ids and offsets, never DOM nodes or Registry data
  recovery: null,        // active Retry/Reload intent (R1.4)
  newEvidence: null,     // first record of the latest evidence append (R2.2)
  evidenceRequest: null, // pending evidence continuation, used to place the boundary marker
  region: null,          // "catalog" | "inspector": where the user last interacted
  holdFocus: false,      // a recovery is placing focus itself
  view: "home",          // V1-I1.1 library view: home | categories | catalog (local, no request)
  layout: "grid",        // grid | compact (local presentation, no request)
  density: "comfortable",// comfortable | dense (local presentation, no request)
  append: null,          // D2: explicit Load next activation {from, ids, signature, revision}
  epoch: 0,              // D1: bumps on every navigation so stale post-layout reveals are ignored
  selectedVisible: false,// D1: whether the selected card was on screen at the last scroll/layout
  anchors: { catalog: null, inspector: null },   // I1.3: per-pane reading anchors (ids + offsets, never nodes)
  freezeAnchors: false,  // I1.3: keep the pre-resize anchors until they have been restored
  mode: "document",      // I1.3: current scroll mode, "split" or "document"
  expand: null,          // I1.2: {key, versions, claims} local show-all state for the selected record (no request)
};
const rendered = { catalog: "", categories: "", inspector: "", status: "", library: "" };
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

function visible(node) {
  return Boolean(node && node.isConnected && node.getClientRects().length > 0);
}

function narrow() {
  return window.matchMedia(NARROW).matches;
}

function announce(text) {
  const target = $("announcer");
  target.textContent = "";
  window.setTimeout(() => { target.textContent = text; }, 30);
}

// ---------------------------------------------------------------- I1.3 scroll owners
function splitMode() {
  return ui.view === "catalog" && window.matchMedia(SPLIT).matches;
}

// The element that scrolls a region, and its effective visible interval (below any sticky pane heading).
function owner(region = "catalog") {
  if (splitMode()) {
    const pane = document.querySelector(region === "inspector" ? ".inspector-pane" : ".catalog-pane");
    const r = pane.getBoundingClientRect();
    const sticky = pane.querySelector(region === "inspector" ? ".inspector-heading" : ".pane-heading");
    const paneTop = r.top + pane.clientTop;
    const top = Math.max(paneTop, sticky && visible(sticky) ? sticky.getBoundingClientRect().bottom : paneTop);
    return { pane, top: top + REVEAL_MARGIN, bottom: paneTop + pane.clientHeight - REVEAL_MARGIN,
      scrollBy(delta) { pane.scrollTop += delta; } };
  }
  const sticky = region === "inspector" && narrow() && visible($("inspector-heading")) ? $("inspector-heading").offsetHeight : 0;
  return { pane: null, top: sticky + REVEAL_MARGIN, bottom: window.innerHeight - REVEAL_MARGIN,
    scrollBy(delta) { window.scrollTo(0, window.scrollY + delta); } };
}

// Native focus scrolling (Tab, arrows, programmatic focus) must not park the focused element under a sticky pane
// heading: each split pane gets a scroll-padding equal to its measured sticky heading (plus the reveal margin).
function updateScrollPadding() {
  const split = splitMode();
  for (const [paneSel, headSel] of [[".catalog-pane", ".pane-heading"], [".inspector-pane", ".inspector-heading"]]) {
    const pane = document.querySelector(paneSel);
    const head = pane.querySelector(headSel);
    const value = split && visible(head) ? `${head.offsetHeight + REVEAL_MARGIN}px` : "";
    if (pane.style.scrollPaddingTop !== value) pane.style.scrollPaddingTop = value;
  }
}

function revealMinimal(node, region = "catalog") {
  if (!visible(node)) return 0;
  const box = owner(region);
  const r = node.getBoundingClientRect();
  let delta = 0;
  if (r.height > box.bottom - box.top) delta = r.top - box.top;            // taller than the pane: leading edge
  else if (r.top < box.top) delta = r.top - box.top;
  else if (r.bottom > box.bottom) delta = r.bottom - box.bottom;
  if (delta) box.scrollBy(delta);
  return Math.round(delta);
}

function cardOnScreen(familyId) {
  const node = rowButton(familyId);
  if (!visible(node)) return false;
  const box = owner("catalog");
  const r = node.getBoundingClientRect();
  return r.bottom > box.top && r.top < box.bottom;
}

// Anchors: the first visible element of a region and its offset from the region's top.
// I1.2: Inspector anchors are the blocks inside each section (headings, field lists, notes) and individual records,
// so a long section never becomes one coarse anchor. Records are keyed by their Registry id; other blocks by position.
function anchorCandidates(region) {
  if (region === "catalog") return [...$("catalog-list").querySelectorAll("button[role=option]")];
  const out = [];
  for (const top of $("inspector").children) {
    if (!top.matches("section, header")) { out.push(top); continue; }
    for (const child of top.children) {
      if (child.matches("ul.record-list")) out.push(...child.children); else out.push(child);
    }
  }
  return out;
}

function anchorKey(region, node) {
  if (region === "catalog") return { id: node.dataset.familyId };
  if (node.dataset.anchor) return { anchor: node.dataset.anchor };
  const root = $("inspector");
  if (node.parentElement === root) return { path: [[...root.children].indexOf(node)] };
  return { path: [[...root.children].indexOf(node.parentElement), [...node.parentElement.children].indexOf(node)] };
}

function anchorNode(region, key) {
  if (!key) return null;
  if (key.id) return rowButton(key.id);
  const root = $("inspector");
  if (key.anchor) return root.querySelector(`[data-anchor="${CSS.escape(key.anchor)}"]`);
  const top = root.children[key.path[0]];
  return (key.path.length > 1 ? top?.children[key.path[1]] : top) || null;
}

function captureAnchors() {
  if (ui.freezeAnchors || ui.view !== "catalog") return;
  for (const region of ["catalog", "inspector"]) {
    if (region === "inspector" && document.querySelector(".inspector-pane").hidden) { ui.anchors.inspector = null; continue; }
    const box = owner(region);
    const node = anchorCandidates(region).filter(visible).find((n) => n.getBoundingClientRect().bottom > box.top);
    if (!node) { ui.anchors[region] = null; continue; }
    const r = node.getBoundingClientRect();
    // I1.2: an Inspector block that starts above the visible top is anchored by the fraction already read, so a
    // reflow (resize) that changes its height keeps the same reading point at the top instead of hiding the block.
    const fraction = region === "inspector" && r.top < box.top && r.height > 0 ? (box.top - r.top) / r.height : 0;
    ui.anchors[region] = { key: anchorKey(region, node), offset: r.top - box.top, fraction,
      familyId: region === "inspector" ? ui.selectedId : null };
  }
}

function restoreAnchor(region, anchor) {
  if (!anchor || (region === "inspector" && anchor.familyId !== ui.selectedId)) return;
  const node = anchorNode(region, anchor.key);
  if (!visible(node)) return;
  const box = owner(region);
  const r = node.getBoundingClientRect();
  const delta = anchor.fraction ? r.top + anchor.fraction * r.height - box.top : r.top - box.top - anchor.offset;
  if (Math.abs(delta) > 0.5) box.scrollBy(delta);
}

function rowButton(familyId) {
  return familyId ? $("catalog-list").querySelector(`button[data-family-id="${CSS.escape(familyId)}"]`) : null;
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

function refOf(error) {
  return error ? (error.httpStatus ? `HTTP ${error.httpStatus} · ${error.code}` : error.code) : "";
}

function statusWord(map, code) {
  return `${map[code] ?? code} · ${code}`;
}

function short(revision) {
  return revision ? revision.slice(0, 12) : "none";
}

function signature(params) {
  return params ? JSON.stringify([params.query, params.category, params.sort]) : "";
}

const pending = (r) => r.status === STATUS.LOADING || r.status === STATUS.LOADING_MORE;

// R1.5: Catalog and Categories failing with the same Registry-unavailable error are one document problem.
function sharedUnavailable(state) {
  const c = state.catalog, g = state.categories;
  const u = (r) => r.status === STATUS.UNAVAILABLE;
  if (u(c) && u(g)) return c.error?.code === g.error?.code;
  return (u(c) && pending(g)) || (u(g) && pending(c));
}

// ---------------------------------------------------------------- actions
function loadCatalog() {
  if (ui.origin) ui.origin.rowTop = null;          // a parameter change invalidates the old position snapshot
  controller.catalog.load({ query: ui.query, category: ui.category, sort: ui.sort }).catch(showInputError);
}

function showInputError(error) {
  setText($("catalog-state"), errorText(error, "Catalog"), "error");
}

// Catalog-origin activation: record where the row was, then show the Inspector (R1.1 / R1.2).
function selectFamily(familyId, source) {
  const state = controller.getState();
  const row = rowButton(familyId);
  if (row) {
    ui.origin = {
      familyId, signature: signature(state.catalog.params), revision: state.catalog.revision,
      rowTop: row.getBoundingClientRect().top, width: window.innerWidth, input: source,
    };
  }
  ui.selectedId = familyId;
  ui.newEvidence = null;
  ui.epoch += 1;
  controller.detail.select(familyId).catch((error) => setInspectorMessage(errorText(error, "Inspector"), "error"));
  if (!narrow()) {
    // D1: the controller emit rendered the Inspector column synchronously; the grid has reflowed. Resolve the
    // selected card by family id in the new layout and reveal it minimally in its scroll owner (the Catalog pane
    // in split mode, the document otherwise). I1.3: the Inspector opens at its own start; the document never moves.
    if (splitMode()) document.querySelector(".inspector-pane").scrollTop = 0;
    revealMinimal(rowButton(familyId), "catalog");
    ui.selectedVisible = cardOnScreen(familyId);
  } else {
    // The loading shell is rendered synchronously by the controller emit; position it once, then focus without scrolling.
    const pane = document.querySelector(".inspector-pane");
    window.scrollTo(0, window.scrollY + pane.getBoundingClientRect().top - INSET);
    $("inspector-title").focus({ preventScroll: true });
  }
}

function originValid(state) {
  const o = ui.origin;
  const c = state.catalog;
  if (!o || !ui.selectedId || o.familyId !== ui.selectedId) return false;
  if (c.status !== STATUS.READY && c.status !== STATUS.LOADING_MORE) return false;
  return c.items.some((card) => card.familyId === o.familyId);
}

function focusRow(button, scroll = false) {
  for (const other of $("catalog-list").querySelectorAll("button[role=option]")) other.tabIndex = -1;
  button.tabIndex = 0;
  ui.focusedRowId = button.dataset.familyId;
  button.focus({ preventScroll: !scroll });
}

// Back is a view action: no reload, no page append, no selection change, no detail refetch.
function goBack() {
  const state = controller.getState();
  const o = ui.origin;
  const button = originValid(state) ? rowButton(o.familyId) : null;
  if (button) {
    const sameContext = o.revision === state.catalog.revision && o.signature === signature(state.catalog.params)
      && o.width === window.innerWidth && o.rowTop !== null;
    const rect = button.getBoundingClientRect();
    const room = window.innerHeight - INSET;
    let top = sameContext ? o.rowTop : INSET;
    if (rect.height > room) top = INSET;
    else top = Math.min(Math.max(top, INSET), window.innerHeight - rect.height);
    window.scrollTo(0, window.scrollY + rect.top - top);
    focusRow(button);
    return;
  }
  const target = $("catalog-state");
  window.scrollTo(0, window.scrollY + document.querySelector(".catalog-pane").getBoundingClientRect().top - INSET);
  target.focus({ preventScroll: true });
  if (ui.selectedId) announce("The previous family is not in the current list.");
}

// ---------------------------------------------------------------- V1-I1.1 library views (local, no request)
function setView(view, { focus = true } = {}) {
  if (!VIEWS.includes(view)) view = "home";
  ui.view = view;
  ui.epoch += 1;
  $("library-home").hidden = view !== "home";
  $("category-browser").hidden = view !== "categories";
  $("catalog-view").hidden = view !== "catalog";
  document.body.classList.toggle("view-catalog", view === "catalog");   // I1.3: split panes exist only in the catalog view
  ui.mode = splitMode() ? "split" : "document";
  updateScrollPadding();
  for (const button of document.querySelectorAll(".library-nav [data-view]")) {
    if (button.dataset.view === view) button.setAttribute("aria-current", "page"); else button.removeAttribute("aria-current");
  }
  try { history.replaceState(null, "", `#${view}`); } catch { /* view still works without the fragment */ }
  if (focus) {
    window.scrollTo(0, 0);
    $({ home: "home-title", categories: "categories-title", catalog: "catalog-title" }[view]).focus({ preventScroll: true });
  }
}

function openCategory(categoryId) {
  ui.category = categoryId;
  $("category").value = categoryId;
  renderCatalogHeading();
  setView("catalog");
  loadCatalog();
}

function renderCatalogHeading() {
  const label = ui.category ? `Category ${ui.category}` : "All Tools";
  $("catalog-title").textContent = label;
  $("catalog-crumb").textContent = ui.category ? `Library / Categories / ${ui.category}` : "Library / All Tools";
}

// Grid / Compact and Comfortable / Dense: presentation only. D1: if the selected card was visible, reveal it after layout.
function applyPresentation(change) {
  const wasVisible = ui.selectedId && cardOnScreen(ui.selectedId);
  change();
  const list = $("catalog-list");
  list.classList.toggle("layout-grid", ui.layout === "grid");
  list.classList.toggle("layout-compact", ui.layout === "compact");
  list.classList.toggle("density-dense", ui.density === "dense");
  $("inspector").classList.toggle("density-dense", ui.density === "dense");   // I1.2: the Inspector follows density
  $("layout-grid").setAttribute("aria-pressed", String(ui.layout === "grid"));
  $("layout-compact").setAttribute("aria-pressed", String(ui.layout === "compact"));
  $("density").value = ui.density;
  if (wasVisible) revealMinimal(rowButton(ui.selectedId));
  ui.selectedVisible = Boolean(ui.selectedId) && cardOnScreen(ui.selectedId);
}

async function reloadAll() {
  const state = controller.getState();
  const catalog = state.catalog.params ? controller.catalog.restart()
    : controller.catalog.load({ query: ui.query, category: ui.category, sort: ui.sort });
  await Promise.all([catalog, controller.categories.loadAll()]);   // both restart together: no partial-failure flash
  if (ui.selectedId) await controller.detail.select(ui.selectedId);
}

async function retryCatalog() {
  const jobs = [controller.catalog.load({ query: ui.query, category: ui.category, sort: ui.sort })];
  const categories = controller.getState().categories.status;
  if (categories !== STATUS.READY && categories !== STATUS.EMPTY && categories !== STATUS.LOADING) {
    jobs.push(controller.categories.loadAll());
  }
  await Promise.all(jobs);
}

// ---------------------------------------------------------------- recovery focus lifecycle (R1.4)
const RECOVERY_TARGETS = ["registry-status", "catalog-state", "catalog-title", "inspector-title", "inspector-message"];

function ownsFocus(action) {
  const active = document.activeElement;
  if (!active || active === document.body || !visible(active)) return true;
  if (active === action) return true;
  return RECOVERY_TARGETS.includes(active.id);
}

function recoveryDestination(state, origin) {
  const c = state.catalog, d = state.detail;
  if (sharedUnavailable(state) || c.status === STATUS.STALE || state.categories.status === STATUS.STALE) {
    return visible($("reload")) ? $("reload") : $("registry-status");
  }
  if (c.status === STATUS.ERROR || c.status === STATUS.UNAVAILABLE) {
    return visible($("catalog-retry")) ? $("catalog-retry") : $("catalog-state");
  }
  if (ui.selectedId && origin === "inspector") {
    if (d.status === STATUS.READY) return $("inspector-title");
    return $("inspector-message") || $("inspector-title");
  }
  if (ui.selectedId) {
    const row = rowButton(ui.selectedId);
    if (row) return row;
  }
  return $("catalog-state");
}

async function runRecovery(action, work, origin) {
  if (ui.recovery) return;                           // duplicate activation while busy
  ui.recovery = { action: action.id || null, origin: origin ?? ui.region };
  action.setAttribute("aria-disabled", "true");
  announce("Loading from the Registry…");
  try {
    await work();
  } catch {
    // errors are rendered from controller state
  }
  const state = controller.getState();
  const owned = ownsFocus(action);
  const from = ui.recovery.origin;
  ui.recovery = null;
  action.removeAttribute("aria-disabled");
  rendered.status = ""; rendered.catalog = "";
  ui.holdFocus = true;
  render(state);
  ui.holdFocus = false;
  const target = recoveryDestination(state, from);
  if (owned && visible(target)) {
    if (target.matches("#catalog-list button")) focusRow(target, true);
    else target.focus();
  } else if (owned) keepFocus(null, ui.region || "catalog");
  const failed = sharedUnavailable(state) || [state.catalog, state.categories].some((r) => r.status === STATUS.STALE
    || r.status === STATUS.UNAVAILABLE || r.status === STATUS.ERROR);
  announce(failed ? "The Registry could not be loaded." : "Registry data loaded.");
}

// Focus never stays on a node that was removed or hidden by a render: move it to the region's stable heading.
function regionOf(node) {
  if (!node || node === document.body) return null;
  if (node.closest?.(".catalog-pane")) return "catalog";
  if (node.closest?.(".inspector-pane")) return "inspector";
  if (node.closest?.(".status-bar")) return "status";
  if (node.closest?.("#library-home")) return "home";
  if (node.closest?.("#category-browser")) return "categories";
  return null;
}

function keepFocus(before, region) {
  if (!region || ui.recovery || ui.holdFocus) return;
  const now = document.activeElement;
  if (now && now !== document.body && visible(now)) return;
  let target;
  if (region === "catalog") target = $("catalog-state");
  else if (region === "home") target = $("home-state");
  else if (region === "categories") target = $("categories-view-state");
  else if (region === "inspector") target = $("inspector-message") || $("inspector-title");
  else target = visible($("reload")) ? $("reload") : $("registry-status");
  if (before !== target) target.focus();
}

// ---------------------------------------------------------------- status bar (document state)
function renderStatus(state) {
  const resources = [state.catalog, state.categories, state.detail, state.evidence];
  const stale = resources.some((r) => r.status === STATUS.STALE);
  const shared = sharedUnavailable(state);
  const unavailable = resources.some((r) => r.status === STATUS.UNAVAILABLE);
  const revision = state.catalog.revision || state.categories.revision || state.detail.revision;
  const busy = Boolean(ui.recovery && ui.recovery.action === "reload");
  const sharedError = state.catalog.status === STATUS.UNAVAILABLE ? state.catalog.error : state.categories.error;
  const key = [stale, shared, unavailable, revision, busy, refOf(sharedError)].join("|");
  if (key === rendered.status) return;
  rendered.status = key;
  const target = $("registry-status");
  const reload = $("reload");
  if (stale) {
    setText(target, "The Registry changed while you were browsing. Discarded lists and records are no longer shown.", "warning");
    reload.textContent = busy ? "Reloading from current Registry…" : "Reload from current Registry";
  } else if (shared) {
    target.replaceChildren(el("strong", "", `Registry unavailable — ${refOf(sharedError)}`),
      el("span", "", "No Registry data is shown. Retry when the Registry is available."));
    target.classList.add("error"); target.classList.remove("warning");
    reload.textContent = busy ? "Retrying Registry…" : "Retry Registry";
  } else if (unavailable) {
    setText(target, "Part of the Registry is unavailable. Details are shown where it applies.", "error");
  } else if (revision) setText(target, `Registry revision ${short(revision)} · read-only`);
  else setText(target, "Connecting to the Registry…");
  reload.hidden = !(stale || shared || busy);
}

// ---------------------------------------------------------------- categories
function renderCategories(state) {
  const c = state.categories;
  const shared = sharedUnavailable(state);
  const key = [c.status, c.revision, c.items.map((t) => `${t.categoryId}:${t.familyCount}`).join(","), c.error?.code, shared].join("|");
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
  if (shared && (c.status === STATUS.UNAVAILABLE || c.status === STATUS.LOADING)) setText(hint, "Categories unavailable.", "error");
  else if (c.status === STATUS.LOADING) setText(hint, "Loading categories…");
  else if (c.status === STATUS.READY) setText(hint, `${c.items.length} categories${unreviewed ? ` · ${unreviewed} shown by Registry id (no reviewed label yet)` : ""}. Counts are per category and are not summed.`);
  else if (c.status === STATUS.EMPTY) setText(hint, "No categories are published in this Registry revision.");
  else if (c.status === STATUS.IDLE) setText(hint, "");
  else setText(hint, errorText(c.error, "Categories"), c.status === STATUS.STALE ? "warning" : "error");
}

// V1-I1.1: category tiles use the Registry category id as a neutral label until a reviewed taxonomy exists.
function categoryTile(tile) {
  const li = el("li", "tile-item");
  const button = el("button", "category-tile");
  button.type = "button";
  button.dataset.category = tile.categoryId;
  button.append(el("span", "tile-mark", ""));
  button.firstChild.setAttribute("aria-hidden", "true");
  button.append(el("strong", "tile-label", tile.presentation.label));
  if (!tile.presentation.reviewed) button.append(el("small", "tile-note", "Registry id · no reviewed label yet"));
  button.append(el("span", "tile-count", `${tile.familyCount} ${tile.familyCount === 1 ? "family" : "families"} in this category`));
  button.addEventListener("click", () => openCategory(tile.categoryId));
  li.append(button);
  return li;
}

function renderLibrary(state) {
  const c = state.categories;
  const shared = sharedUnavailable(state);
  const key = [c.status, c.revision, c.items.map((t) => `${t.categoryId}:${t.familyCount}`).join(","), c.error?.code, shared].join("|");
  if (key === rendered.library) return;
  rendered.library = key;
  const home = $("home-tiles"), all = $("category-tiles");
  const homeState = $("home-state"), allState = $("categories-view-state");
  const retry = $("categories-retry");
  retry.hidden = true;
  if (c.status === STATUS.READY) {
    home.replaceChildren(...c.items.slice(0, 8).map(categoryTile));
    all.replaceChildren(...c.items.map(categoryTile));
    setText(homeState, c.items.length > 8 ? "Showing the first 8 categories. Browse all categories for the rest." : "Choose a category or browse all tools.");
    setText(allState, "Counts are per category and are not summed. Labels are Registry ids until a taxonomy is reviewed.");
  } else {
    home.replaceChildren();
    all.replaceChildren();
    let text, kind = "";
    if (c.status === STATUS.LOADING || c.status === STATUS.IDLE) text = "Loading categories…";
    else if (c.status === STATUS.EMPTY) text = "No categories are published in this Registry revision. All Tools lists every family.";
    else if (shared) { text = "Categories unavailable."; kind = "error"; }
    else { text = errorText(c.error, "Categories"); kind = c.status === STATUS.STALE ? "warning" : "error"; retry.hidden = c.status === STATUS.STALE; }
    setText(homeState, text, kind);
    setText(allState, text, kind);
  }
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
  button.className = "tool-card";
  button.append(el("strong", "card-name", card.displayName));
  button.append(el("small", "card-categories", `Categories: ${card.categoryIds.join(" · ") || "none listed"}`));
  button.append(el("span", card.summaryState === "empty" ? "card-summary empty" : "card-summary",
    card.summaryState === "empty" ? "No summary recorded." : card.summary));
  const statuses = el("span", "status-line");
  statuses.append(el("span", "status-chip", `Inventory: ${statusWord(INVENTORY_LABEL, card.inventoryStatus)}`));
  statuses.append(el("span", "status-chip", `Verification: ${statusWord(VERIFICATION_LABEL, card.verificationStatus)}`));
  button.append(statuses);
  const grades = card.evidenceGrades.map((g) => GRADE_LABEL[g] ?? g).join(", ") || "none recorded";
  button.append(el("small", "", `Registered package versions: ${card.versionCount} · Family evidence grades: ${grades}`));
  button.addEventListener("click", (event) => selectFamily(card.familyId, event.detail === 0 ? "keyboard" : "pointer"));
  button.addEventListener("focus", () => { ui.focusedRowId = card.familyId; });
  button.addEventListener("blur", () => button.classList.remove("focus-transfer"));
  row.append(button);
  return row;
}

function renderCatalog(state) {
  const c = state.catalog;
  const shared = sharedUnavailable(state);
  const retrying = Boolean(ui.recovery && ui.recovery.action === "catalog-retry");
  const key = [c.status, c.revision, c.items.map((x) => x.familyId).join(","), ui.selectedId, c.hasMore, c.error?.code, shared, retrying].join("|");
  if (key === rendered.catalog) return;
  rendered.catalog = key;
  const list = $("catalog-list");
  const more = $("catalog-more");
  const retry = $("catalog-retry");
  const hadFocus = list.contains(document.activeElement);
  const moreHadFocus = document.activeElement === more;
  const busy = c.status === STATUS.LOADING || c.status === STATUS.LOADING_MORE;
  if (busy) list.setAttribute("aria-busy", "true"); else list.removeAttribute("aria-busy");
  const stateLine = $("catalog-state");
  let moreShown = false;                 // the Load next control is hidden or shown once per render, never toggled
  retry.hidden = !retrying; retry.textContent = retrying ? "Retrying the catalog…" : "Retry loading the catalog";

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
      moreShown = true; more.setAttribute("aria-disabled", "true"); more.textContent = "Loading more families…";
    } else if (c.hasMore) {
      moreShown = true; more.removeAttribute("aria-disabled"); more.textContent = "Load next page of families (adds to this list)";
    }
    more.hidden = !moreShown;
    if (hadFocus) rowButton(focusId)?.focus({ preventScroll: true });
    if (c.status === STATUS.READY && ui.append) finishAppend(state, moreHadFocus);
  } else {
    list.replaceChildren();
    ui.append = null;                    // D2: a failed, stale or unavailable continuation never moves focus to old items
    if (shared) setText(stateLine, "No Registry data shown.", "error");
    else {
      setText(stateLine, errorText(c.error, "Catalog"), c.status === STATUS.STALE ? "warning" : "error");
      retry.hidden = c.status === STATUS.STALE;
    }
  }
  if (c.status !== STATUS.READY && c.status !== STATUS.LOADING_MORE) more.hidden = true;
  if (c.status === STATUS.LOADING || c.status === STATUS.EMPTY || c.status === STATUS.NO_MATCH) ui.append = null;
  const hidden = $("hidden-selection");
  const shown = c.items.some((x) => x.familyId === ui.selectedId);
  hidden.hidden = !ui.selectedId || shown || state.detail.status !== STATUS.READY;
  hidden.textContent = hidden.hidden ? "" : "The selected family is not in the current list. Its Inspector stays open.";
}

// D2: after an explicit Load next, focus the first newly appended card (focus is not selection).
function finishAppend(state, moreHadFocus) {
  const request = ui.append;
  ui.append = null;
  const c = state.catalog;
  if (request.revision !== c.revision || request.signature !== signature(c.params)) return;   // context changed
  const added = c.items.filter((card) => !request.ids.has(card.familyId));
  const active = document.activeElement;
  const userMoved = !moreHadFocus && active && active !== document.body && visible(active) && active !== $("catalog-more");
  if (added.length) {
    announce(`${added.length} additional ${added.length === 1 ? "tool" : "tools"} loaded.`);
    if (userMoved) return;                                    // never steal focus the user placed elsewhere
    const first = rowButton(added[0].familyId);
    focusRow(first);
    if (!first.matches(":focus-visible")) first.classList.add("focus-transfer");   // pointer activation: visible cue
    revealMinimal(first);
    ui.selectedVisible = Boolean(ui.selectedId) && cardOnScreen(ui.selectedId);
    return;
  }
  if (userMoved) return;
  if (visible($("catalog-more"))) {
    $("catalog-more").focus({ preventScroll: true });
    announce("No additional tools on this page.");
  } else {
    $("catalog-state").focus({ preventScroll: true });
    revealMinimal($("catalog-state"));
    announce("End of the catalog. No additional tools were returned.");
  }
}

// ---------------------------------------------------------------- inspector
function setInspectorMessage(text, kind = "") {
  const p = el("p", "state", text);
  p.id = "inspector-message";
  p.tabIndex = -1;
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

function familyLabel(state, familyId) {
  const card = state.catalog.items.find((x) => x.familyId === familyId);
  return card ? `${card.displayName} (${familyId})` : familyId;
}

function chip(text, className = "") {
  return el("span", `status-chip${className ? ` ${className}` : ""}`, text);
}

function mono(text) {
  return el("code", "registry-id", text);
}

// I1.2: one Inspector section = <section> with a heading, an optional count and a one-line scope note.
function inspectorSection(name, title, note, count = null) {
  const block = el("section", "insp-section");
  block.dataset.section = name;
  const heading = el("h3", "section-title");
  heading.id = `insp-${name}`;
  const label = el("span", "section-name", title);   // one inline run: the text reads "Claims (30)"
  if (count !== null) label.append(el("span", "section-count", ` (${count})`));
  heading.append(label);
  block.setAttribute("aria-labelledby", heading.id);
  block.append(heading);
  if (note) block.append(el("p", "hint section-note", note));
  return block;
}

function recordList(id) {
  const list = el("ul", "record-list");
  list.id = id;
  return list;
}

function record(anchor) {
  const li = el("li", "record");
  li.tabIndex = -1;
  li.dataset.anchor = anchor;
  return li;
}

function expandState(model) {
  const key = `${model.familyId}|${model.catalogRevision}`;
  if (!ui.expand || ui.expand.key !== key) ui.expand = { key, versions: false, claims: false };
  return ui.expand;
}

// Long version / claim lists show their first records and a local "Show all" control. No request, no pagination:
// every record is already in the detail payload (bounded by the API). Expanding focuses the first newly shown record.
function boundedList(block, list, kind, total, noun) {
  block.append(list);
  if (total <= LIST_PREVIEW) return;
  const flags = ui.expand;
  const toggle = el("button", "action list-toggle");
  toggle.type = "button";
  toggle.id = `${kind}-toggle`;
  toggle.setAttribute("aria-controls", list.id);
  const apply = () => {
    const open = flags[kind];
    [...list.children].forEach((li, index) => { li.hidden = !open && index >= LIST_PREVIEW; });
    toggle.setAttribute("aria-expanded", String(open));
    toggle.textContent = open ? `Show first ${LIST_PREVIEW} ${noun} only` : `Show all ${total} ${noun} (${LIST_PREVIEW} shown)`;
  };
  apply();
  toggle.addEventListener("click", () => {
    flags[kind] = !flags[kind];
    apply();
    ui.region = "inspector";
    if (flags[kind]) {
      const first = list.children[LIST_PREVIEW];
      first.focus({ preventScroll: true });
      revealMinimal(first, "inspector");
      announce(`${total - LIST_PREVIEW} more ${noun} shown; ${total} of ${total}.`);
    } else {
      toggle.focus({ preventScroll: true });
      revealMinimal(toggle, "inspector");
      announce(`Showing the first ${LIST_PREVIEW} of ${total} ${noun}.`);
    }
  });
  block.append(toggle);
}

const CLAIM_CLASS_NOTE = Object.freeze({
  FACT: "Fact recorded in the Registry", ANALYZER_INFERENCE: "Inference by an analyzer, not a check",
  REPORTED: "Reported, not reproduced", RUNTIME_RESULT: "Runtime result as recorded",
});

function renderModel(model, evidence) {
  const target = $("inspector");
  const nodes = [];
  expandState(model);

  // Identity: what this record is. The sticky heading repeats name and id while the body scrolls.
  const identity = el("header", "insp-identity");
  identity.append(el("h3", "family-title", model.displayName));
  const idLine = el("p", "insp-idline");
  idLine.append(el("span", "field-label", "Family ID"), mono(model.familyId));
  identity.append(idLine);
  identity.append(el("p", model.summaryState === "empty" ? "state insp-summary" : "insp-summary",
    model.summaryState === "empty" ? "No summary recorded." : model.summary));
  const cats = el("p", "insp-categories");
  cats.append(el("span", "field-label", "Categories"));
  if (model.categoryIds.length === 0) cats.append(el("span", "state-inline", "none listed"));
  else model.categoryIds.forEach((categoryId) => cats.append(chip(categoryId, "category-chip")));
  identity.append(cats);
  const counts = el("p", "insp-counts");
  counts.append(chip(`${model.packages.length} registered ${model.packages.length === 1 ? "version" : "versions"}`),
    chip(`${model.claims.length} ${model.claims.length === 1 ? "claim" : "claims"}`),
    chip(`${evidence.total ?? model.evidence.total} family evidence ${(evidence.total ?? model.evidence.total) === 1 ? "record" : "records"}`));
  identity.append(counts);
  identity.append(el("p", "insp-scope",
    `Registry record · revision ${short(model.catalogRevision)} · read-only. This record does not confirm that the tool is installed, compatible or verified on this machine.`));
  nodes.push(identity);

  // Inventory and Verification: Registry fields, copied verbatim (UNKNOWN stays UNKNOWN).
  const inv = inspectorSection("inventory", "Inventory", "Registry field as published. Not derived from packages or evidence.");
  const invList = el("dl", "meta status-meta");
  meta(invList, "Inventory status", statusWord(INVENTORY_LABEL, model.inventoryStatus));
  inv.append(invList);
  nodes.push(inv);

  const ver = inspectorSection("verification", "Verification",
    "Registry field as published. Evidence grades below do not set it, and this page does not re-check it.");
  const verList = el("dl", "meta status-meta");
  meta(verList, "Verification status", statusWord(VERIFICATION_LABEL, model.verificationStatus));
  ver.append(verList);
  nodes.push(ver);

  // Registered versions: Registry entries, not installed copies.
  const pkgs = inspectorSection("versions", "Registered package versions", "Versions registered for this family. Not installed copies; the package license is not the family license.", model.packages.length);
  if (model.packages.length === 0) {
    pkgs.append(el("p", "state", "No package versions are registered for this family. This does not mean the tool is missing or not installed."));
  } else {
    const list = recordList("package-list");
    for (const pkg of model.packages) {
      const li = record(`pkg:${pkg.packageVersionId}`);
      li.append(el("strong", "record-title", `Version label: ${pkg.versionLabel}`));
      const line = el("p", "record-chips");
      line.append(chip(`Source kind: ${pkg.sourceKind}`), chip(`Package license: ${pkg.licenseStatus}`));
      li.append(line);
      li.append(el("p", "record-id", `Package version id: ${pkg.packageVersionId}`));
      li.append(el("small", "", `Provenance: ${provenanceText(pkg.provenance)}`));
      list.append(li);
    }
    boundedList(pkgs, list, "versions", model.packages.length, "versions");
  }
  nodes.push(pkgs);

  // Claims: Registry statements with their own class and evidence link. A claim is not a confirmed property.
  const claims = inspectorSection("claims", "Claims", "Statements recorded in the Registry, each with its class and provenance. A claim is not a confirmed tool property.", model.claims.length);
  if (model.claims.length === 0) {
    claims.append(el("p", "state", "No claims are recorded for this family or its packages."));
  } else {
    const list = recordList("claim-list");
    for (const claim of model.claims) {
      const li = record(`claim:${claim.claimId}`);
      const head = el("p", "record-title claim-line");
      head.append(el("strong", "", claim.field), document.createTextNode(": "), el("span", "claim-value", claim.value));
      li.append(head);
      const line = el("p", "record-chips");
      line.append(chip(`Scope: ${claim.scope} ${claim.subjectId}`), chip(`Class: ${claim.claimClass}`, "class-chip"),
        chip(`Evidence: ${claim.evidenceId ?? "none linked"}`));
      li.append(line);
      li.append(el("p", "hint record-note", CLAIM_CLASS_NOTE[claim.claimClass] ?? claim.claimClass));
      li.append(el("small", "", `Provenance: ${provenanceText(claim.provenance)}`));
      list.append(li);
    }
    boundedList(claims, list, "claims", model.claims.length, "claims");
  }
  nodes.push(claims);

  // Provenance of the family record itself.
  const prov = inspectorSection("provenance", "Provenance", "Where the family record came from. Origin and observation date are not runtime proof.");
  const p = model.familyProvenance;
  const provList = el("dl", "meta");
  meta(provList, "Family provenance", provenanceText(p));
  meta(provList, "Origin kind", p.originKind);
  meta(provList, "Trust level", p.trustLevel);
  meta(provList, "Observed at", p.observedAt);
  meta(provList, "Provenance id", p.provenanceId);
  meta(provList, "Registry revision", short(model.catalogRevision));
  prov.append(provList);
  nodes.push(prov);

  // Family-scoped evidence with continuation (P12 cursor) and the R2.2 New evidence boundary.
  const ev = inspectorSection("evidence", "Family-scoped evidence", "Evidence recorded for this family only. Package-scoped evidence is not part of this view. Evidence grades do not set the verification status.");
  const evState = evidence.status;
  const boundary = ui.newEvidence && ui.newEvidence.familyId === evidence.familyId && ui.newEvidence.revision === evidence.revision
    ? ui.newEvidence.index : null;
  if (evState === STATUS.READY || evState === STATUS.LOADING_MORE) {
    if (evidence.items.length === 0) {
      ev.append(el("p", "state", "No family-scoped evidence is recorded."));
    } else {
      const list = el("ul", "evidence-list record-list");
      list.id = "evidence-list";
      evidence.items.forEach((item, index) => {
        const li = el("li", "record");
        li.tabIndex = -1;
        li.dataset.index = String(index);
        li.dataset.anchor = `ev:${index}`;
        if (index === boundary) {
          li.classList.add("new-evidence-start");
          li.append(el("span", "new-evidence-label", "New evidence"));
        }
        li.append(el("strong", "record-title", `${GRADE_LABEL[item.grade] ?? item.grade} · ${item.grade}`));
        li.append(el("p", "evidence-claim", item.claim));
        const limits = el("div", "evidence-limits");
        limits.append(el("span", "field-label", "Limitations"));
        if (item.limitations.length === 0) limits.append(el("span", "state-inline", "none recorded"));
        else item.limitations.forEach((text) => limits.append(el("p", "limit-item", text)));   // no nested list items
        li.append(limits);
        li.append(el("small", "", `Recorded ${item.recordedAt} · Evidence id ${item.evidenceId} · Provenance ref ${item.originRef}`));
        list.append(li);
      });
      ev.append(list);
    }
    if (evidence.total > 0) ev.append(el("p", "hint", `${evidence.loaded} of ${evidence.total} family evidence records shown${evidence.duplicatesSkipped ? ` · ${evidence.duplicatesSkipped} duplicate skipped` : ""}.`));
    if (evidence.hasMore || evState === STATUS.LOADING_MORE) {
      const more = el("button", "action", evState === STATUS.LOADING_MORE ? "Loading more evidence…" : `Load more evidence (${evidence.loaded} of ${evidence.total} shown)`);
      more.type = "button";
      more.id = "evidence-more";
      if (evState === STATUS.LOADING_MORE) more.setAttribute("aria-disabled", "true");
      more.addEventListener("click", () => {
        if (more.getAttribute("aria-disabled") === "true") return;
        ui.focusAfterEvidence = evidence.loaded;
        ui.evidenceRequest = { familyId: evidence.familyId, revision: evidence.revision, from: evidence.loaded };
        controller.evidence.loadMore().catch((error) => setInspectorMessage(errorText(error, "Evidence"), "error"));
      });
      ev.append(more);
    } else if (evidence.total > 0) {
      ev.append(el("p", "hint", "All family evidence records are shown."));
    }
  } else if (evState === STATUS.ERROR || evState === STATUS.UNAVAILABLE) {
    ev.append(el("p", "state error", errorText(evidence.error, "Evidence")));
    const retry = el("button", "action", "Reload this record");
    retry.type = "button";
    retry.id = "inspector-retry";
    retry.addEventListener("click", () => recoverDetail(retry));
    ev.append(retry);
  }
  nodes.push(ev);

  const missing = inspectorSection("unavailable", "Not provided by the Registry", "These states are never inferred from packages, claims or evidence.");
  const list = el("dl", "meta");
  for (const [key, label] of UNAVAILABLE_FIELDS) meta(list, label, model.unavailable[key] === "unavailable" ? "Unavailable in Registry mode" : model.unavailable[key]);
  missing.append(list);
  nodes.push(missing);
  target.replaceChildren(...nodes);
}

function recoverDetail(action) {
  $("inspector-title").focus({ preventScroll: true });   // successor chosen before the action is replaced
  runRecovery(action, () => controller.detail.restart(), "inspector");
}

// Bring the first new evidence record into readable view below the (sticky) Inspector heading.
function revealRecord(node) {
  const box = owner("inspector");
  const inset = splitMode() ? box.top : INSET + (narrow() ? $("inspector-heading").offsetHeight : 0);
  const rect = node.getBoundingClientRect();
  const fits = rect.height <= box.bottom - inset;
  if (rect.top < inset || !fits || rect.bottom > box.bottom) box.scrollBy(rect.top - inset);
}

function renderInspector(state) {
  const d = state.detail;
  const e = state.evidence;
  const key = [d.status, d.familyId, d.revision, d.error?.code, e.status, e.loaded, e.hasMore, e.error?.code,
    ui.newEvidence?.index, ui.recovery?.origin].join("|");
  if (key === rendered.inspector) return;
  rendered.inspector = key;
  const target = $("inspector");
  if (d.status !== STATUS.READY || (e.status !== STATUS.READY && e.status !== STATUS.LOADING_MORE)) {
    ui.evidenceRequest = null;          // a discarded or failed continuation never moves focus or marks records later
    ui.focusAfterEvidence = false;
  }
  if (d.status !== STATUS.READY || (ui.newEvidence && ui.newEvidence.familyId !== d.familyId)) ui.newEvidence = null;
  if (d.status === STATUS.LOADING) target.setAttribute("aria-busy", "true"); else target.removeAttribute("aria-busy");
  if (d.status === STATUS.IDLE) setInspectorMessage("Select a family to inspect its Registry record.");
  else if (d.status === STATUS.LOADING) setInspectorMessage(`Loading the Registry record for ${familyLabel(state, d.familyId)}…`);
  else if (d.status === STATUS.READY && d.model) {
    const hadFocus = target.contains(document.activeElement);
    const request = ui.evidenceRequest;
    if (request && e.status === STATUS.READY && request.familyId === e.familyId && request.revision === e.revision && e.loaded > request.from) {
      ui.newEvidence = { familyId: e.familyId, revision: e.revision, index: request.from };
      const added = e.loaded - request.from;
      announce(`${added} new evidence ${added === 1 ? "record" : "records"} loaded; ${e.loaded} of ${e.total} shown.`);
    }
    if (e.status !== STATUS.LOADING_MORE) ui.evidenceRequest = null;
    renderModel(d.model, e);
    if (ui.focusAfterEvidence !== false && e.status === STATUS.READY) {
      const firstNew = target.querySelector(`#evidence-list li[data-index="${ui.focusAfterEvidence}"]`);
      const next = firstNew || $("evidence-more") || $("inspector-title");
      next.focus({ preventScroll: true });
      if (firstNew) revealRecord(firstNew);
      ui.focusAfterEvidence = false;
    } else if (hadFocus) {
      ($("evidence-more") || $("inspector-title")).focus({ preventScroll: Boolean($("evidence-more")) && e.status === STATUS.LOADING_MORE });
    }
  } else {
    const subject = d.familyId ? `Inspector (${familyLabel(state, d.familyId)})` : "Inspector";
    setInspectorMessage(errorText(d.error, subject), d.status === STATUS.STALE ? "warning" : "error");
    if (d.error?.kind === "too_large") {
      // I1.2 / D2: a bounded record is unavailable, not empty. No partial package or claim list is invented.
      target.append(el("p", "hint", "Its registered versions, claims and evidence are not shown here. They are unavailable, not empty; nothing is listed in their place."));
    }
    if (d.status !== STATUS.STALE && d.familyId) {
      const retry = el("button", "action", "Retry loading this record");
      retry.type = "button";
      retry.id = "inspector-retry";
      retry.addEventListener("click", () => recoverDetail(retry));
      target.append(retry);
    }
  }
}

// I1.3: the sticky Inspector heading names the selected tool, so identity stays visible while reading.
function renderIdentity(state) {
  const target = $("inspector-identity");
  const id = ui.selectedId || state.detail.familyId;
  if (!id) { target.hidden = true; target.textContent = ""; return; }
  const name = state.detail.model && state.detail.model.familyId === id ? state.detail.model.displayName
    : (state.catalog.items.find((card) => card.familyId === id) || {}).displayName;
  const text = name ? `${name} · ${id}` : id;
  if (target.textContent !== text) target.textContent = text;
  target.hidden = false;
}

function renderBack(state) {
  $("inspector-back").textContent = originValid(state) ? "Back to selected family" : "Back to Catalog";
}

// ---------------------------------------------------------------- wiring
// V1-I1.1: the Inspector column exists only while a family is selected or its detail state is active.
function renderWorkspace(state) {
  const open = Boolean(ui.selectedId) || state.detail.status !== STATUS.IDLE;
  const pane = document.querySelector(".inspector-pane");
  if (pane.hidden === open) pane.hidden = !open;
  $("catalog-view").classList.toggle("with-detail", open);
}

let anchorFrame = 0;
function scheduleAnchorCapture() {
  if (anchorFrame) return;
  anchorFrame = requestAnimationFrame(() => { anchorFrame = 0; captureAnchors(); });
}

function render(state) {
  const before = document.activeElement;
  const region = regionOf(before);
  renderStatus(state);
  renderCategories(state);
  renderLibrary(state);
  renderWorkspace(state);
  renderCatalog(state);
  renderInspector(state);
  renderIdentity(state);
  renderBack(state);
  updateScrollPadding();
  scheduleAnchorCapture();
  keepFocus(before, region);
}

controller.subscribe(render);

let pointerFocus = false;
document.addEventListener("pointerdown", () => { pointerFocus = true; }, true);
document.addEventListener("keydown", () => { pointerFocus = false; }, true);
document.addEventListener("focusin", (event) => {
  const region = regionOf(event.target);
  if (region === "catalog" || region === "inspector") ui.region = region;
  // I1.3: a focused element must not sit under a sticky pane heading (Tab into a tall card, recovery focus).
  // Pointer focus is excluded: the user just clicked a visible element, and a following reveal must win.
  const fromPointer = pointerFocus;
  pointerFocus = false;                     // one focus per pointer press; later programmatic focus is checked
  // I1.3.1: applies in document mode too (a tall card focused by Shift+Tab could keep its leading edge above the
  // viewport); elements inside a sticky heading are always visible and are skipped.
  if ((region === "catalog" || region === "inspector") && !fromPointer && ui.view === "catalog") {
    const target = event.target;
    requestAnimationFrame(() => {
      if (document.activeElement !== target || !visible(target) || target.matches(".pane")
          || target.closest(".pane-heading, .inspector-heading")) return;
      const box = owner(region), r = target.getBoundingClientRect();
      if (r.top < box.top - REVEAL_MARGIN + 1 || r.top >= box.bottom) revealMinimal(target, region);
    });
  }
});
let resizeFrame = 0;
let resizeSnapshot = null;
window.addEventListener("resize", () => {
  if (ui.origin && ui.origin.width !== window.innerWidth) ui.origin.rowTop = null;   // re-anchor in the new layout
  // I1.3: keep the anchors and focus context from before the resize; restore them in the new scroll owners once.
  if (!resizeSnapshot) {
    resizeSnapshot = { anchors: { ...ui.anchors }, wasVisible: ui.selectedVisible, epoch: ui.epoch, region: ui.region, mode: ui.mode };
    ui.freezeAnchors = true;
  }
  cancelAnimationFrame(resizeFrame);
  resizeFrame = requestAnimationFrame(() => {
    const snap = resizeSnapshot;
    resizeSnapshot = null;
    ui.mode = splitMode() ? "split" : "document";
    updateScrollPadding();
    if (ui.view === "catalog" && snap.epoch === ui.epoch) {
      if (ui.mode === "split") {
        restoreAnchor("catalog", snap.anchors.catalog);
        restoreAnchor("inspector", snap.anchors.inspector);
      } else if (snap.region === "inspector" && ui.selectedId) {
        restoreAnchor("inspector", snap.anchors.inspector);          // one document: keep the active reading region
      } else {
        restoreAnchor("catalog", snap.anchors.catalog);
      }
      // D1 / I1.3.1 (A1.3-02): a selected card that was visible before the resize is revealed again in the new layout:
      // fully if it fits, else its leading edge. In split mode the Catalog pane owns it; in document mode only while the
      // Catalog is the active region (an active Inspector keeps its reading anchor instead of jumping to the card).
      const catalogActive = !(snap.region === "inspector" && ui.selectedId);
      if (snap.wasVisible && ui.selectedId && (ui.mode === "split" || catalogActive)) revealMinimal(rowButton(ui.selectedId), "catalog");
      // The focused element stays the focus owner; its leading edge must be visible in its own scroll owner.
      // Elements inside a sticky heading are always visible and are not scrolled to.
      const active = document.activeElement;
      const region = regionOf(active);
      if ((region === "catalog" || region === "inspector") && visible(active) && !active.matches("#catalog-list, .pane")
          && !active.closest(".pane-heading, .inspector-heading")) {
        const box = owner(region), r = active.getBoundingClientRect();
        if (r.top < box.top - REVEAL_MARGIN || r.top >= box.bottom) revealMinimal(active, region);
      }
    }
    ui.freezeAnchors = false;
    captureAnchors();
    ui.selectedVisible = Boolean(ui.selectedId) && cardOnScreen(ui.selectedId);
  });
});

$("search").addEventListener("input", (event) => {
  ui.query = event.target.value;
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadCatalog, 150);
});
$("category").addEventListener("change", (event) => { ui.category = event.target.value; renderCatalogHeading(); loadCatalog(); });
$("sort").addEventListener("change", (event) => { ui.sort = event.target.value; loadCatalog(); });
$("catalog-more").addEventListener("click", () => {
  if ($("catalog-more").getAttribute("aria-disabled") === "true") return;
  const c = controller.getState().catalog;
  ui.append = { ids: new Set(c.items.map((card) => card.familyId)), revision: c.revision, signature: signature(c.params) };
  controller.catalog.loadMore().catch((error) => { ui.append = null; showInputError(error); });
});
for (const button of document.querySelectorAll("[data-view]")) {
  button.addEventListener("click", () => {
    if (button.dataset.view === "catalog" && button.closest(".library-nav, .home-actions") && ui.category) {
      ui.category = "";                                     // All Tools clears the category filter
      $("category").value = "";
      renderCatalogHeading();
      loadCatalog();
    }
    setView(button.dataset.view);
  });
}
$("categories-retry").addEventListener("click", () => runRecovery($("categories-retry"), () => controller.categories.loadAll()));
$("layout-grid").addEventListener("click", () => applyPresentation(() => { ui.layout = "grid"; }));
$("layout-compact").addEventListener("click", () => applyPresentation(() => { ui.layout = "compact"; }));
$("density").addEventListener("change", (event) => applyPresentation(() => { ui.density = event.target.value; }));
let layoutFrame = 0;
// I1.3: the document and both panes scroll; scroll events do not bubble, so listen in the capture phase.
document.addEventListener("scroll", () => {
  if (layoutFrame) return;
  layoutFrame = requestAnimationFrame(() => {
    layoutFrame = 0;
    if (ui.freezeAnchors) return;
    ui.selectedVisible = Boolean(ui.selectedId) && cardOnScreen(ui.selectedId);
    captureAnchors();
  });
}, { passive: true, capture: true });
$("catalog-retry").addEventListener("click", () => runRecovery($("catalog-retry"), retryCatalog, "catalog"));
$("reload").addEventListener("click", () => runRecovery($("reload"), reloadAll));
$("inspector-back").addEventListener("click", goBack);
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
    selectFamily(event.target.dataset.familyId, "keyboard");
    return;
  } else return;
  event.preventDefault();
  buttons.forEach((button) => { button.tabIndex = -1; });
  buttons[next].tabIndex = 0;
  buttons[next].focus({ preventScroll: true });
  revealMinimal(buttons[next], "catalog");      // I1.3: same placement rule as D1 in the actual scroll owner
});

const initialView = location.hash.replace("#", "");
setView(VIEWS.includes(initialView) ? initialView : "home", { focus: false });
render(controller.getState());
loadCatalog();
controller.categories.loadAll().catch(() => {});
