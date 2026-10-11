// ToolVault P12 - read-only request controller for the C.2 Registry HTTP API.
// Transport is injected: transport(path, { signal }) -> Promise<{ status: number, body: any }>.
// Only documented GET routes and parameters are produced. No fixture fallback exists in this module.

import {
  AdapterError, ID_PATTERN, LIMITS, SORTS,
  normalizeTaxonomy, parseErrorEnvelope,
  toCatalogPage, toCategoryPage, toEvidencePage, toFamilyDetail,
} from "./view-models.js";

export const ROUTE_PARAMETERS = Object.freeze({
  catalog: Object.freeze(["query", "category", "sort", "cursor", "limit"]),
  categories: Object.freeze(["cursor", "limit", "expected_revision"]),
  detail: Object.freeze(["expected_revision"]),
  evidence: Object.freeze(["cursor", "limit", "expected_revision"]),
});

export const STATUS = Object.freeze({
  IDLE: "idle", LOADING: "loading", LOADING_MORE: "loading_more", READY: "ready",
  EMPTY: "empty", NO_MATCH: "no_match", STALE: "stale", ERROR: "error", UNAVAILABLE: "unavailable",
});

const CATALOG_INPUT_KEYS = Object.freeze(["query", "category", "sort"]);
const ABORTED = Symbol("aborted");

function invalid(code, message) {
  return new AdapterError("invalid_request", code, message);
}

function checkLimit(value, name) {
  if (!Number.isSafeInteger(value) || value < LIMITS.PAGE_MIN || value > LIMITS.PAGE_MAX) {
    throw invalid("bad_limit", `${name} must be an integer ${LIMITS.PAGE_MIN}-${LIMITS.PAGE_MAX}`);
  }
  return value;
}

export function buildPath(route, pathname, params = {}) {
  const allowed = ROUTE_PARAMETERS[route];
  if (!allowed) throw invalid("unknown_route", `unknown route ${route}`);
  const query = new URLSearchParams();
  for (const key of Object.keys(params)) {
    if (!allowed.includes(key)) throw invalid("unsupported_parameter", `${route} does not accept ${key}`);
  }
  for (const key of allowed) {           // fixed order -> stable encoding for cursor continuation
    const value = params[key];
    if (value === undefined || value === null || value === "") continue;
    query.append(key, String(value));
  }
  const text = query.toString();
  return text ? `${pathname}?${text}` : pathname;
}

function validateCatalogInput(input) {
  if (input === null || typeof input !== "object" || Array.isArray(input)) throw invalid("bad_parameters", "catalog parameters must be an object");
  for (const key of Object.keys(input)) {
    if (!CATALOG_INPUT_KEYS.includes(key)) throw invalid("unsupported_parameter", `catalog does not support ${key}`);
  }
  const query = input.query ?? "";
  const category = input.category ?? "";
  const sort = input.sort ?? "name";
  if (typeof query !== "string" || query.length > LIMITS.QUERY_MAX) throw invalid("bad_query", `query must be a string of at most ${LIMITS.QUERY_MAX} characters`);
  if (typeof category !== "string" || (category !== "" && !ID_PATTERN.test(category))) throw invalid("bad_category", "invalid category id");
  if (!SORTS.includes(sort)) throw invalid("bad_sort", `sort must be one of ${SORTS.join(", ")}`);
  return Object.freeze({ query, category, sort });
}

function validateFamilyId(familyId) {
  if (typeof familyId !== "string" || !ID_PATTERN.test(familyId)) throw invalid("bad_family_id", "invalid family id");
  return familyId;
}

function errorInfo(error) {
  return Object.freeze({
    kind: error.kind ?? "malformed",
    code: error.code ?? "unexpected",
    message: error.message,
    httpStatus: error.httpStatus ?? null,
    requestId: error.requestId ?? null,
    recoverable: error.kind === "stale" || error.kind === "unavailable" || error.kind === "transport",
  });
}

function statusFor(error) {
  if (error.kind === "stale") return STATUS.STALE;
  if (error.kind === "unavailable") return STATUS.UNAVAILABLE;
  return STATUS.ERROR;
}

export function createRegistryController(options = {}) {
  const { transport, taxonomy = {}, pageLimit = 30, evidenceLimit = 30, maxPages = 1000 } = options;
  if (typeof transport !== "function") throw invalid("bad_transport", "transport(path, { signal }) is required");
  checkLimit(pageLimit, "pageLimit");
  checkLimit(evidenceLimit, "evidenceLimit");
  if (!Number.isSafeInteger(maxPages) || maxPages < 1) throw invalid("bad_max_pages", "maxPages must be a positive integer");
  const categoryTaxonomy = normalizeTaxonomy(taxonomy);
  const listeners = new Set();

  const fresh = (extra) => ({ status: STATUS.IDLE, revision: null, error: null, seq: 0, abort: null, ...extra });
  const res = {
    catalog: fresh({ params: null, items: [], nextCursor: null, pages: 0, cursors: new Set(), ids: new Set() }),
    categories: fresh({ items: [] }),
    detail: fresh({ familyId: null, model: null }),
    evidence: fresh({ familyId: null, items: [], total: null, nextCursor: null, pages: 0, cursors: new Set(), ids: new Set(), duplicatesSkipped: 0 }),
  };

  function emit() {
    const snapshot = getState();
    for (const listener of listeners) listener(snapshot);
  }

  function begin(name) {
    const r = res[name];
    r.seq += 1;
    if (r.abort) r.abort.abort();
    r.abort = typeof AbortController === "function" ? new AbortController() : null;
    return { seq: r.seq, signal: r.abort ? r.abort.signal : undefined };
  }

  const current = (name, ticket) => res[name].seq === ticket.seq;

  async function call(path, signal) {
    let response;
    try {
      response = await transport(path, { signal });
    } catch (cause) {
      if (signal && signal.aborted) throw ABORTED;
      throw new AdapterError("transport", "transport_error", cause && cause.message ? String(cause.message) : "Transport failed");
    }
    if (signal && signal.aborted) throw ABORTED;
    if (response === null || typeof response !== "object" || !Number.isInteger(response.status)) {
      throw new AdapterError("malformed", "bad_response", "transport returned no HTTP status");
    }
    if (response.status === 200) return response.body;
    const envelope = parseErrorEnvelope(response.body);
    const details = { httpStatus: response.status, requestId: envelope.requestId };
    const byStatus = { 400: "invalid_request", 404: "not_found", 413: "too_large", 414: "uri_too_long", 503: "unavailable" };
    let kind = byStatus[response.status] ?? "http_error";
    if (response.status === 409) kind = (envelope.code === "stale_revision" || envelope.code === "stale_cursor") ? "stale" : "http_error";
    throw new AdapterError(kind, envelope.code, envelope.message, details);
  }

  function resetCatalogData(r) {
    r.items = []; r.nextCursor = null; r.revision = null; r.pages = 0; r.cursors = new Set(); r.ids = new Set();
  }

  function resetEvidence(keepStatus = STATUS.IDLE) {
    const e = res.evidence;
    e.seq += 1; if (e.abort) e.abort.abort(); e.abort = null;
    Object.assign(e, { status: keepStatus, familyId: null, items: [], total: null, nextCursor: null, revision: null,
      pages: 0, cursors: new Set(), ids: new Set(), duplicatesSkipped: 0, error: null });
  }

  // Selection (Inspector + evidence) is invalidated: data is dropped, a recoverable stale state remains.
  function invalidateSelection(error) {
    const d = res.detail;
    if (d.status === STATUS.IDLE) return;
    d.seq += 1; if (d.abort) d.abort.abort(); d.abort = null;
    const info = errorInfo(error);
    Object.assign(d, { status: STATUS.STALE, model: null, revision: null, error: info });
    resetEvidence(STATUS.STALE);
    res.evidence.error = info;
  }

  function markStale(name, error) {
    const r = res[name];
    r.seq += 1; if (r.abort) r.abort.abort(); r.abort = null;
    if (name === "catalog") resetCatalogData(r);
    if (name === "categories") { r.items = []; r.revision = null; }
    r.status = STATUS.STALE;
    r.error = errorInfo(error);
  }

  // Never present data from different Registry revisions as one consistent result.
  function reconcile(revision, origin) {
    const mismatch = new AdapterError("stale", "revision_mismatch", "Another view shows a different catalog revision");
    if (origin !== "catalog" && res.catalog.revision && res.catalog.revision !== revision) markStale("catalog", mismatch);
    if (origin !== "categories" && res.categories.revision && res.categories.revision !== revision) markStale("categories", mismatch);
    if (origin !== "detail" && origin !== "evidence" && res.detail.revision && res.detail.revision !== revision) invalidateSelection(mismatch);
  }

  function fail(name, error) {
    const r = res[name];
    r.status = statusFor(error);
    r.error = errorInfo(error);
    if (name === "catalog") resetCatalogData(r);
    if (name === "categories") { r.items = []; r.revision = null; }
    if (error.kind === "stale") {
      if (name === "catalog" || name === "categories") invalidateSelection(error);
      if (name === "evidence" || name === "detail") invalidateSelection(error);
    }
  }

  // ------------------------------------------------------------ Catalog
  async function catalogLoad(input = {}) {
    const params = validateCatalogInput(input);
    const r = res.catalog;
    const ticket = begin("catalog");
    resetCatalogData(r);                     // any parameter change restarts pagination
    r.params = params; r.status = STATUS.LOADING; r.error = null;
    emit();
    try {
      const body = await call(buildPath("catalog", "/api/v1/catalog", { ...params, limit: pageLimit }), ticket.signal);
      if (!current("catalog", ticket)) return getState().catalog;
      const page = toCatalogPage(body);
      r.revision = page.catalogRevision;
      r.items = [...page.items];
      page.items.forEach((card) => r.ids.add(card.familyId));
      r.pages = 1;
      r.nextCursor = page.nextCursor;
      if (page.nextCursor) r.cursors.add(page.nextCursor);
      const filtered = params.query.trim() !== "" || params.category !== "";
      r.status = page.items.length > 0 ? STATUS.READY : (filtered ? STATUS.NO_MATCH : STATUS.EMPTY);
      reconcile(r.revision, "catalog");
    } catch (error) {
      if (error === ABORTED || !current("catalog", ticket)) return getState().catalog;
      fail("catalog", error);
    }
    emit();
    return getState().catalog;
  }

  async function catalogLoadMore() {
    const r = res.catalog;
    if (r.status !== STATUS.READY || !r.nextCursor) throw invalid("no_continuation", "catalog has no further page to load");
    const cursor = r.nextCursor;
    const chainRevision = r.revision;
    const ticket = begin("catalog");
    r.status = STATUS.LOADING_MORE;
    emit();
    try {
      const body = await call(buildPath("catalog", "/api/v1/catalog", { ...r.params, cursor, limit: pageLimit }), ticket.signal);
      if (!current("catalog", ticket)) return getState().catalog;
      const page = toCatalogPage(body);
      if (page.catalogRevision !== chainRevision) {
        throw new AdapterError("stale", "revision_mismatch", "Catalog page belongs to a different revision");
      }
      if (r.pages + 1 > maxPages) throw new AdapterError("malformed", "page_limit", "Pagination exceeded the page limit");
      if (page.nextCursor && (page.nextCursor === cursor || r.cursors.has(page.nextCursor))) {
        throw new AdapterError("malformed", "cursor_cycle", "Pagination returned a repeated cursor");
      }
      for (const card of page.items) {
        if (r.ids.has(card.familyId)) throw new AdapterError("malformed", "duplicate_id", `Family ${card.familyId} repeated across pages`);
      }
      page.items.forEach((card) => { r.ids.add(card.familyId); r.items.push(card); });
      r.pages += 1;
      r.nextCursor = page.nextCursor;
      if (page.nextCursor) r.cursors.add(page.nextCursor);
      r.status = STATUS.READY;
    } catch (error) {
      if (error === ABORTED || !current("catalog", ticket)) return getState().catalog;
      fail("catalog", error);
    }
    emit();
    return getState().catalog;
  }

  function catalogRestart() {
    if (!res.catalog.params) throw invalid("nothing_to_restart", "catalog was never loaded");
    return catalogLoad({ ...res.catalog.params });
  }

  // ------------------------------------------------------------ Categories
  async function categoriesLoadAll() {
    const r = res.categories;
    const ticket = begin("categories");
    r.items = []; r.revision = null; r.status = STATUS.LOADING; r.error = null;
    emit();
    const items = [];
    const seenIds = new Set();
    const seenCursors = new Set();
    let revision = null;
    let cursor = null;
    let pages = 0;
    try {
      do {
        if (pages + 1 > maxPages) throw new AdapterError("malformed", "page_limit", "Category pagination exceeded the page limit");
        const params = { limit: pageLimit };
        if (cursor) { params.cursor = cursor; params.expected_revision = revision; }
        const body = await call(buildPath("categories", "/api/v1/categories", params), ticket.signal);
        if (!current("categories", ticket)) return getState().categories;
        const page = toCategoryPage(body, categoryTaxonomy);
        if (revision === null) revision = page.catalogRevision;
        else if (page.catalogRevision !== revision) throw new AdapterError("stale", "revision_mismatch", "Category page belongs to a different revision");
        for (const tile of page.items) {
          if (seenIds.has(tile.categoryId)) throw new AdapterError("malformed", "duplicate_id", `Category ${tile.categoryId} repeated across pages`);
          seenIds.add(tile.categoryId);
          items.push(tile);
        }
        pages += 1;
        if (page.nextCursor && (page.nextCursor === cursor || seenCursors.has(page.nextCursor))) {
          throw new AdapterError("malformed", "cursor_cycle", "Category pagination returned a repeated cursor");
        }
        if (page.nextCursor) seenCursors.add(page.nextCursor);
        cursor = page.nextCursor;
      } while (cursor);
      r.items = items;
      r.revision = revision;
      r.status = items.length > 0 ? STATUS.READY : STATUS.EMPTY;
      reconcile(revision, "categories");
    } catch (error) {
      if (error === ABORTED || !current("categories", ticket)) return getState().categories;
      fail("categories", error);
    }
    emit();
    return getState().categories;
  }

  // ------------------------------------------------------------ Detail + Evidence
  async function detailSelect(familyId) {
    validateFamilyId(familyId);
    const d = res.detail;
    const ticket = begin("detail");
    resetEvidence(STATUS.IDLE);
    const expected = res.catalog.revision;    // bind the Inspector to the list the user is looking at
    Object.assign(d, { familyId, model: null, revision: null, status: STATUS.LOADING, error: null });
    emit();
    try {
      const params = expected ? { expected_revision: expected } : {};
      const body = await call(buildPath("detail", `/api/v1/tools/${encodeURIComponent(familyId)}`, params), ticket.signal);
      if (!current("detail", ticket)) return getState().detail;
      const model = toFamilyDetail(body, familyId);
      if (expected && model.catalogRevision !== expected) {
        throw new AdapterError("stale", "revision_mismatch", "Detail belongs to a different revision than the catalog");
      }
      Object.assign(d, { model, revision: model.catalogRevision, status: STATUS.READY });
      const e = res.evidence;
      Object.assign(e, {
        status: STATUS.READY, familyId, revision: model.catalogRevision, error: null,
        items: [...model.evidence.items], total: model.evidence.total, nextCursor: model.evidence.nextCursor,
        pages: 1, cursors: new Set(model.evidence.nextCursor ? [model.evidence.nextCursor] : []),
        ids: new Set(model.evidence.items.map((item) => item.evidenceId)), duplicatesSkipped: 0,
      });
      reconcile(model.catalogRevision, "detail");
    } catch (error) {
      if (error === ABORTED || !current("detail", ticket)) return getState().detail;
      d.model = null; d.revision = null;
      d.status = statusFor(error);
      d.error = errorInfo(error);
      if (error.kind === "stale") {
        resetEvidence(STATUS.STALE);
        res.evidence.error = d.error;
      } else {
        resetEvidence(STATUS.IDLE);
      }
    }
    emit();
    return getState().detail;
  }

  function detailClear() {
    const d = res.detail;
    d.seq += 1; if (d.abort) d.abort.abort(); d.abort = null;
    Object.assign(d, { status: STATUS.IDLE, familyId: null, model: null, revision: null, error: null });
    resetEvidence(STATUS.IDLE);
    emit();
  }

  function detailRestart() {
    if (!res.detail.familyId) throw invalid("nothing_to_restart", "no family was selected");
    return detailSelect(res.detail.familyId);
  }

  async function evidenceLoadMore() {
    const e = res.evidence;
    if (e.status !== STATUS.READY || !e.nextCursor) throw invalid("no_continuation", "evidence has no further page to load");
    const familyId = e.familyId;
    const chainRevision = e.revision;
    const cursor = e.nextCursor;
    const ticket = begin("evidence");
    e.status = STATUS.LOADING_MORE;
    emit();
    try {
      const path = buildPath("evidence", `/api/v1/tools/${encodeURIComponent(familyId)}/evidence`,
        { cursor, limit: evidenceLimit, expected_revision: chainRevision });
      const body = await call(path, ticket.signal);
      if (!current("evidence", ticket) || res.detail.familyId !== familyId || res.detail.revision !== chainRevision) {
        return getState().evidence;
      }
      const page = toEvidencePage(body, familyId);
      if (page.catalogRevision !== chainRevision) throw new AdapterError("stale", "revision_mismatch", "Evidence page belongs to a different revision");
      if (e.pages + 1 > maxPages) throw new AdapterError("malformed", "page_limit", "Evidence pagination exceeded the page limit");
      if (page.nextCursor && (page.nextCursor === cursor || e.cursors.has(page.nextCursor))) {
        throw new AdapterError("malformed", "cursor_cycle", "Evidence pagination returned a repeated cursor");
      }
      for (const item of page.items) {
        if (e.ids.has(item.evidenceId)) { e.duplicatesSkipped += 1; continue; }   // dedupe by evidence_id
        e.ids.add(item.evidenceId);
        e.items.push(item);
      }
      if (e.items.length > e.total) throw new AdapterError("malformed", "inconsistent", "More evidence than evidence_total");
      e.pages += 1;
      e.nextCursor = page.nextCursor;
      if (page.nextCursor) e.cursors.add(page.nextCursor);
      e.status = STATUS.READY;
    } catch (error) {
      if (error === ABORTED || !current("evidence", ticket)) return getState().evidence;
      if (error.kind === "stale") {
        invalidateSelection(error);
      } else {
        e.status = statusFor(error);
        e.error = errorInfo(error);
      }
    }
    emit();
    return getState().evidence;
  }

  // ------------------------------------------------------------ snapshots
  function getState() {
    const c = res.catalog, g = res.categories, d = res.detail, e = res.evidence;
    return Object.freeze({
      catalog: Object.freeze({
        status: c.status, params: c.params, items: Object.freeze([...c.items]), revision: c.revision,
        hasMore: c.status === STATUS.READY && c.nextCursor !== null, pagesLoaded: c.pages, error: c.error,
      }),
      categories: Object.freeze({
        status: g.status, items: Object.freeze([...g.items]), revision: g.revision, error: g.error,
      }),
      detail: Object.freeze({
        status: d.status, familyId: d.familyId, model: d.model, revision: d.revision, error: d.error,
      }),
      evidence: Object.freeze({
        status: e.status, familyId: e.familyId, scope: "family", items: Object.freeze([...e.items]),
        total: e.total, loaded: e.items.length, hasMore: e.status === STATUS.READY && e.nextCursor !== null,
        revision: e.revision, duplicatesSkipped: e.duplicatesSkipped, error: e.error,
      }),
    });
  }

  function subscribe(listener) {
    if (typeof listener !== "function") throw invalid("bad_listener", "listener must be a function");
    listeners.add(listener);
    return () => listeners.delete(listener);
  }

  return Object.freeze({
    catalog: Object.freeze({ load: catalogLoad, loadMore: catalogLoadMore, restart: catalogRestart }),
    categories: Object.freeze({ loadAll: categoriesLoadAll }),
    detail: Object.freeze({ select: detailSelect, clear: detailClear, restart: detailRestart }),
    evidence: Object.freeze({ loadMore: evidenceLoadMore }),
    getState,
    subscribe,
  });
}
