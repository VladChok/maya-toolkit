// ToolVault P10.3: view-only state. Untrusted source is assigned only via textContent.
const ICON_IDS = Object.freeze(["tool", "folder", "source", "evidence", "warning", "unknown", "search", "close", "chevron"]);
const $ = (id) => document.getElementById(id);
const state = {
  selectedToolId: null, selectedSourceId: null, query: "", category: "", sort: "name",
  focusedRowId: null, catalogRevision: null, items: [], detail: null, mobileTab: "catalog"
};
const knownCategories = new Set();
let catalogRequest = 0;
let detailRequest = 0;
let searchTimer;

function node(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (text !== undefined) item.textContent = String(text);
  return item;
}

function clear(element) {
  element.replaceChildren();
}

function message(target, text, error = false) {
  clear(target);
  const paragraph = node("p", error ? "state error" : "state", text);
  target.append(paragraph);
}

async function readJson(path) {
  const response = await fetch(path, { credentials: "omit", cache: "no-store" });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload?.error?.message || "Request failed");
  }
  return payload;
}

function updateCategoryOptions() {
  const select = $("category");
  const chosen = state.category;
  clear(select);
  const all = node("option", "", "All categories");
  all.value = "";
  select.append(all);
  [...knownCategories].sort().forEach((category) => {
    const option = node("option", "", category);
    option.value = category;
    select.append(option);
  });
  select.value = chosen;
}

function setMobileTab(tab, focus = false) {
  if (!["catalog", "inspector", "preview"].includes(tab)) return;
  state.mobileTab = tab;
  $("workspace").dataset.mobileTab = tab;
  document.querySelectorAll(".mobile-nav button").forEach((button) => {
    if (button.dataset.tab === tab) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
  if (focus) {
    const target = tab === "catalog" ? ($("catalog-list").querySelector('[aria-selected="true"]') || $("search"))
      : $(tab === "inspector" ? "inspector-title" : "preview-title");
    target.setAttribute("tabindex", "-1");
    target.focus();
  }
}

function renderCatalog() {
  const list = $("catalog-list");
  clear(list);
  const visible = state.items.some((item) => item.tool_id === state.selectedToolId);
  const hidden = $("hidden-selection");
  hidden.hidden = !state.selectedToolId || visible;
  hidden.textContent = hidden.hidden ? "" : "Selected tool is hidden by the current filters. Its Inspector remains available.";
  if (!state.items.length) {
    $("catalog-state").textContent = "No tools match these filters. Try another search or category.";
    return;
  }
  $("catalog-state").textContent = state.items.length + " tools shown.";
  const focusId = state.items.some((item) => item.tool_id === state.focusedRowId)
    ? state.focusedRowId : state.items[0].tool_id;
  state.focusedRowId = focusId;
  state.items.forEach((item) => {
    const row = node("li", "catalog-item");
    const button = node("button", "");
    button.type = "button";
    button.setAttribute("role", "option");
    button.setAttribute("aria-selected", String(item.tool_id === state.selectedToolId));
    button.dataset.toolId = item.tool_id;
    button.tabIndex = item.tool_id === focusId ? 0 : -1;
    button.append(node("strong", "", item.display_name));
    button.append(node("small", "", item.category_ids.join(" · ") + " · " + item.kind));
    button.append(node("small", "", "Evidence: " + (item.evidence_grades.join(", ") || "none") +
      " · Installed: " + item.installed_state));
    button.addEventListener("click", () => selectTool(item.tool_id));
    button.addEventListener("focus", () => { state.focusedRowId = item.tool_id; });
    row.append(button);
    list.append(row);
  });
}

function moveRow(current, key) {
  const buttons = [...$("catalog-list").querySelectorAll("button[role=option]")];
  const index = buttons.indexOf(current);
  if (index < 0) return;
  let next = index;
  if (key === "ArrowDown") next = Math.min(index + 1, buttons.length - 1);
  if (key === "ArrowUp") next = Math.max(index - 1, 0);
  if (key === "Home") next = 0;
  if (key === "End") next = buttons.length - 1;
  buttons.forEach((button) => { button.tabIndex = -1; });
  buttons[next].tabIndex = 0;
  buttons[next].focus();
}

async function loadCatalog() {
  const request = ++catalogRequest;
  $("catalog-list").setAttribute("aria-busy", "true");
  $("catalog-state").textContent = "Loading catalog…";
  const params = new URLSearchParams({ query: state.query, category: state.category,
    sort: state.sort, limit: "100" });
  try {
    const result = await readJson("/api/v1/catalog?" + params.toString());
    if (request !== catalogRequest) return;
    state.items = result.items;
    state.catalogRevision = result.catalog_revision;
    result.items.forEach((item) => item.category_ids.forEach((category) => knownCategories.add(category)));
    updateCategoryOptions();
    renderCatalog();
  } catch (error) {
    if (request !== catalogRequest) return;
    state.items = [];
    clear($("catalog-list"));
    $("catalog-state").textContent = "Catalog unavailable: " + error.message + ". Retry with the search field.";
    $("catalog-state").classList.add("error");
  } finally {
    if (request === catalogRequest) $("catalog-list").removeAttribute("aria-busy");
  }
}

function field(list, name, value) {
  list.append(node("dt", "", name));
  list.append(node("dd", "", value === null || value === undefined || value === "" ? "Unknown" : value));
}

function renderInspector(detail) {
  const target = $("inspector");
  clear(target);
  const tool = detail.tool;
  target.append(node("h3", "", tool.display_name));
  target.append(node("p", "", tool.summary));
  const meta = node("dl", "meta");
  field(meta, "Kind", tool.kind);
  field(meta, "Category", tool.category_ids.join(", "));
  field(meta, "Version", detail.package_versions.map((item) => item.version_label).join(", "));
  field(meta, "Installed state", detail.installed_state.state + " (" + detail.installed_state.observation_method + ")");
  field(meta, "License", detail.license.status);
  target.append(meta);
  target.append(node("h3", "section-title", "Compatibility"));
  if (!detail.compatibility.length) {
    target.append(node("p", "state", "No compatibility assessment."));
  } else {
    detail.compatibility.forEach((assessment) => {
      const targetLabel = assessment.target.maya || "unknown Maya";
      target.append(node("p", "", targetLabel + ": " + assessment.verdict + " (" + assessment.basis + " basis)"));
    });
  }
  target.append(node("h3", "section-title", "Evidence"));
  if (!detail.evidence_summary.length) {
    target.append(node("p", "state", "No evidence recorded. Verification unknown."));
  } else {
    const list = node("ul", "evidence-list");
    detail.evidence_summary.forEach((item) => {
      const row = node("li", "");
      row.append(node("strong", "", item.grade));
      row.append(node("p", "", item.claim));
      row.append(node("small", "", "Limits: " + item.limitations.join("; ")));
      list.append(row);
    });
    target.append(list);
  }
}

async function loadPreview(detail, request) {
  const target = $("preview");
  clear(target);
  const source = detail.sources[0];
  if (!source) {
    message(target, "Source unavailable for this synthetic tool.");
    state.selectedSourceId = null;
    return;
  }
  state.selectedSourceId = source.source_id;
  message(target, "Loading bounded source preview…");
  try {
    const path = "/api/v1/tools/" + encodeURIComponent(detail.tool.tool_id) +
      "/sources/" + encodeURIComponent(source.source_id) + "/preview?offset_line=1&limit=80";
    const result = await readJson(path);
    if (request !== detailRequest) return;
    clear(target);
    target.append(node("p", "state", "Text only · SHA256 revision " + result.source_revision.slice(0, 12)));
    const frame = node("div", "preview-frame");
    frame.setAttribute("role", "region");
    frame.setAttribute("aria-label", "Read-only source lines");
    result.lines.forEach((line) => {
      const row = node("div", "code-line");
      row.append(node("span", "line-number", line.number));
      row.append(node("span", "line-text", line.text));
      frame.append(row);
    });
    target.append(frame);
    if (result.truncated) target.append(node("p", "state", "Preview truncated at the response limit."));
    if (!result.lines.length) target.append(node("p", "state", "This excerpt has no lines."));
  } catch (error) {
    if (request !== detailRequest) return;
    message(target, "Source unavailable: " + error.message, true);
  }
}

async function selectTool(toolId) {
  state.selectedToolId = toolId;
  const request = ++detailRequest;
  renderCatalog();
  message($("inspector"), "Loading tool metadata…");
  message($("preview"), "Waiting for source metadata…");
  if (window.matchMedia("(max-width: 900px)").matches) setMobileTab("inspector", true);
  try {
    const detail = await readJson("/api/v1/tools/" + encodeURIComponent(toolId));
    if (request !== detailRequest) return;
    state.detail = detail;
    renderInspector(detail);
    await loadPreview(detail, request);
  } catch (error) {
    if (request !== detailRequest) return;
    message($("inspector"), "Inspector unavailable: " + error.message, true);
    message($("preview"), "Source unavailable.", true);
  }
}

$("search").addEventListener("input", (event) => {
  state.query = event.target.value;
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadCatalog, 150);
});
$("category").addEventListener("change", (event) => { state.category = event.target.value; loadCatalog(); });
$("sort").addEventListener("change", (event) => { state.sort = event.target.value; loadCatalog(); });
$("catalog-list").addEventListener("keydown", (event) => {
  if (!event.target.matches("button[role=option]")) return;
  if (["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) {
    event.preventDefault();
    moveRow(event.target, event.key);
  } else if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    selectTool(event.target.dataset.toolId);
  }
});
$("back").addEventListener("click", () => setMobileTab("catalog", true));
document.querySelectorAll(".mobile-nav button").forEach((button) => {
  button.addEventListener("click", () => setMobileTab(button.dataset.tab, true));
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && window.matchMedia("(max-width: 900px)").matches &&
      !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName) &&
      state.mobileTab !== "catalog") {
    setMobileTab("catalog", true);
  }
});
loadCatalog();