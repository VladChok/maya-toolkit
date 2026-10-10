// P12 request-controller contract tests with a scripted synthetic HTTP transport.
// Level: UNIT TESTED. These tests do not prove live Registry or production UI behavior.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { STATUS, buildPath, createRegistryController } from "../../../toolvault/ui/browser/adapters/registry/index.js";
import {
  REV_A, REV_B, catalogPage, categoryPage, deferred, detailPayload, evidenceItem, evidenceItems, fail, familyItem,
  ok, packageVersion, scriptedTransport,
} from "./fixtures.mjs";

const CAT = "/api/v1/catalog?sort=name&limit=30";
const catMore = (cursor, extra = "") => `/api/v1/catalog?${extra}sort=name&cursor=${cursor}&limit=30`;
const CATS = "/api/v1/categories?limit=30";
const catsMore = (cursor, rev = REV_A) => `/api/v1/categories?cursor=${cursor}&limit=30&expected_revision=${rev}`;
const DETAIL = (id, rev = REV_A) => `/api/v1/tools/${id}?expected_revision=${rev}`;
const EVID = (id, cursor, rev = REV_A) => `/api/v1/tools/${id}/evidence?cursor=${cursor}&limit=30&expected_revision=${rev}`;
const ALLOWED = new Set(["query", "category", "sort", "cursor", "limit", "expected_revision"]);

function onlyDocumentedRequests(calls) {
  for (const path of calls) {
    assert.match(path, /^\/api\/v1\/(catalog|categories|tools\/[A-Za-z0-9_-]+(\/evidence)?)(\?|$)/, `unexpected path ${path}`);
    const query = path.includes("?") ? path.slice(path.indexOf("?") + 1) : "";
    for (const key of new URLSearchParams(query).keys()) assert.ok(ALLOWED.has(key), `unexpected parameter ${key}`);
  }
}

async function readyCatalog(routes = {}, items = [familyItem("fam")]) {
  const t = scriptedTransport({ [CAT]: ok(catalogPage(items)), ...routes });
  const c = createRegistryController({ transport: t.transport });
  await c.catalog.load();
  return { c, t };
}

// ---------------------------------------------------------------- Catalog
test("catalog: one family and multiple families", async () => {
  const one = await readyCatalog();
  assert.equal(one.c.getState().catalog.status, STATUS.READY);
  assert.deepEqual(one.c.getState().catalog.items.map((x) => x.familyId), ["fam"]);
  const many = await readyCatalog({}, [familyItem("a"), familyItem("b"), familyItem("c")]);
  assert.deepEqual(many.c.getState().catalog.items.map((x) => x.familyId), ["a", "b", "c"]);
  assert.equal(many.c.getState().catalog.revision, REV_A);
  assert.deepEqual(many.t.calls, [CAT]);
});

test("catalog: candidate-only Registry is EMPTY; a filtered empty result is NO_MATCH", async () => {
  const t = scriptedTransport({ [CAT]: ok(catalogPage([])), "/api/v1/catalog?query=uv&sort=name&limit=30": ok(catalogPage([])) });
  const c = createRegistryController({ transport: t.transport });
  assert.equal((await c.catalog.load()).status, STATUS.EMPTY);
  assert.equal((await c.catalog.load({ query: "uv" })).status, STATUS.NO_MATCH);
  assert.equal("total" in c.getState().catalog, false);
});

test("catalog: server-side search/category/sort parameters and cursor pagination", async () => {
  const first = "/api/v1/catalog?query=uv+tool&category=modeling&sort=category&limit=30";
  const second = "/api/v1/catalog?query=uv+tool&category=modeling&sort=category&cursor=c1&limit=30";
  const t = scriptedTransport({
    [first]: ok(catalogPage([familyItem("a")], { next: "c1" })),
    [second]: ok(catalogPage([familyItem("b")])),
  });
  const c = createRegistryController({ transport: t.transport });
  await c.catalog.load({ query: "uv tool", category: "modeling", sort: "category" });
  assert.equal(c.getState().catalog.hasMore, true);
  await c.catalog.loadMore();
  const s = c.getState().catalog;
  assert.deepEqual(s.items.map((x) => x.familyId), ["a", "b"]);
  assert.equal(s.hasMore, false);
  assert.equal(s.pagesLoaded, 2);
  assert.deepEqual(t.calls, [first, second]);
  await assert.rejects(c.catalog.loadMore(), (e) => e.code === "no_continuation");
});

test("catalog: changing query/category/sort resets pagination (no cursor reuse)", async () => {
  const qa = "/api/v1/catalog?query=a&sort=name&limit=30";
  const qb = "/api/v1/catalog?query=b&sort=name&limit=30";
  const t = scriptedTransport({
    [qa]: ok(catalogPage([familyItem("a1")], { next: "ca" })),
    [catMore("ca", "query=a&")]: ok(catalogPage([familyItem("a2")], { next: "ca2" })),
    [qb]: ok(catalogPage([familyItem("b1")])),
  });
  const c = createRegistryController({ transport: t.transport });
  await c.catalog.load({ query: "a" });
  await c.catalog.loadMore();
  assert.equal(c.getState().catalog.items.length, 2);
  await c.catalog.load({ query: "b" });
  assert.deepEqual(c.getState().catalog.items.map((x) => x.familyId), ["b1"]);
  assert.equal(c.getState().catalog.pagesLoaded, 1);
  assert.equal(t.calls.at(-1), qb);
});

test("catalog: page with a different revision -> STALE, pages discarded, explicit restart only", async () => {
  let restartCalls = 0;
  const t = scriptedTransport({
    [CAT]: () => { restartCalls += 1; return restartCalls === 1 ? ok(catalogPage([familyItem("a")], { next: "c1" })) : ok(catalogPage([familyItem("z")], { revision: REV_B })); },
    [catMore("c1")]: ok(catalogPage([familyItem("b")], { revision: REV_B })),
  });
  const c = createRegistryController({ transport: t.transport });
  await c.catalog.load();
  await c.catalog.loadMore();
  const s = c.getState().catalog;
  assert.equal(s.status, STATUS.STALE);
  assert.deepEqual(s.items, []);
  assert.equal(s.error.code, "revision_mismatch");
  assert.equal(s.error.recoverable, true);
  assert.equal(t.calls.length, 2, "no automatic restart");
  await c.catalog.restart();
  assert.deepEqual(c.getState().catalog.items.map((x) => x.familyId), ["z"]);
  assert.equal(c.getState().catalog.revision, REV_B);
});

test("catalog: 409 stale_cursor discards pages and invalidates Inspector and evidence", async () => {
  const { c } = await readyCatalog({
    [CAT]: ok(catalogPage([familyItem("fam")], { next: "c1" })),
    [catMore("c1")]: fail(409, "stale_cursor"),
    [DETAIL("fam")]: ok(detailPayload("fam", { evidence: evidenceItems("fam", 1, 20), evidenceTotal: 25, evidenceNext: "e1" })),
  });
  await c.detail.select("fam");
  assert.equal(c.getState().detail.status, STATUS.READY);
  await c.catalog.loadMore();
  const s = c.getState();
  assert.equal(s.catalog.status, STATUS.STALE);
  assert.equal(s.catalog.error.code, "stale_cursor");
  assert.deepEqual(s.catalog.items, []);
  assert.equal(s.detail.status, STATUS.STALE);
  assert.equal(s.detail.model, null);
  assert.equal(s.evidence.status, STATUS.STALE);
  assert.deepEqual(s.evidence.items, []);
});

test("catalog: repeated cursor and repeated family across pages are rejected", async () => {
  const cycle = await readyCatalog({
    [CAT]: ok(catalogPage([familyItem("a")], { next: "c1" })),
    [catMore("c1")]: ok(catalogPage([familyItem("b")], { next: "c1" })),
  });
  await cycle.c.catalog.loadMore();
  assert.equal(cycle.c.getState().catalog.status, STATUS.ERROR);
  assert.equal(cycle.c.getState().catalog.error.code, "cursor_cycle");
  const dup = await readyCatalog({
    [CAT]: ok(catalogPage([familyItem("a")], { next: "c1" })),
    [catMore("c1")]: ok(catalogPage([familyItem("a")])),
  });
  await dup.c.catalog.loadMore();
  assert.equal(dup.c.getState().catalog.error.code, "duplicate_id");
});

test("catalog: an older in-flight response never overwrites a newer request", async () => {
  const slow = deferred();
  const t = scriptedTransport({
    "/api/v1/catalog?query=old&sort=name&limit=30": () => slow.promise,
    "/api/v1/catalog?query=new&sort=name&limit=30": ok(catalogPage([familyItem("new")])),
  });
  const c = createRegistryController({ transport: t.transport });
  const older = c.catalog.load({ query: "old" });
  await c.catalog.load({ query: "new" });
  slow.resolve(ok(catalogPage([familyItem("old")])));
  await older;
  assert.deepEqual(c.getState().catalog.items.map((x) => x.familyId), ["new"]);
  assert.equal(c.getState().catalog.params.query, "new");
});

// ---------------------------------------------------------------- Categories
test("categories: loadAll follows pages with expected_revision; no total; taxonomy fallback", async () => {
  const t = scriptedTransport({
    [CATS]: ok(categoryPage([{ category_id: "modeling", family_count: 3 }], { next: "k1" })),
    [catsMore("k1")]: ok(categoryPage([{ category_id: "uv", family_count: 2 }], { next: "k2" })),
    [catsMore("k2")]: ok(categoryPage([{ category_id: "zz", family_count: 1 }])),
  });
  const c = createRegistryController({ transport: t.transport, taxonomy: { modeling: { label: "Modeling", icon: "cube" } } });
  await c.categories.loadAll();
  const s = c.getState().categories;
  assert.equal(s.status, STATUS.READY);
  assert.deepEqual(s.items.map((x) => [x.categoryId, x.familyCount, x.presentation.source]), [["modeling", 3, "taxonomy"], ["uv", 2, "fallback"], ["zz", 1, "fallback"]]);
  assert.equal("total" in s, false);
  assert.deepEqual(t.calls, [CATS, catsMore("k1"), catsMore("k2")]);
});

test("categories: repeated, self-referencing or duplicate pages stop the chain", async () => {
  for (const [name, routes, code] of [
    ["self", { [CATS]: ok(categoryPage([{ category_id: "a", family_count: 1 }], { next: "k1" })), [catsMore("k1")]: ok(categoryPage([{ category_id: "b", family_count: 1 }], { next: "k1" })) }, "cursor_cycle"],
    ["loop", { [CATS]: ok(categoryPage([{ category_id: "a", family_count: 1 }], { next: "k1" })), [catsMore("k1")]: ok(categoryPage([{ category_id: "b", family_count: 1 }], { next: "k2" })), [catsMore("k2")]: ok(categoryPage([{ category_id: "c", family_count: 1 }], { next: "k1" })) }, "cursor_cycle"],
    ["dup", { [CATS]: ok(categoryPage([{ category_id: "a", family_count: 1 }], { next: "k1" })), [catsMore("k1")]: ok(categoryPage([{ category_id: "a", family_count: 1 }])) }, "duplicate_id"],
  ]) {
    const t = scriptedTransport(routes);
    const c = createRegistryController({ transport: t.transport });
    await c.categories.loadAll();
    assert.equal(c.getState().categories.status, STATUS.ERROR, name);
    assert.equal(c.getState().categories.error.code, code, name);
    assert.deepEqual(c.getState().categories.items, [], name);
    assert.ok(t.calls.length <= 3, `${name}: bounded requests`);
  }
});

test("categories: page limit bounds an endless chain of fresh cursors", async () => {
  let n = 0;
  const transport = async () => { n += 1; return ok(categoryPage([{ category_id: `c${n}`, family_count: 1 }], { next: `k${n}` })); };
  const c = createRegistryController({ transport, maxPages: 5 });
  await c.categories.loadAll();
  assert.equal(c.getState().categories.error.code, "page_limit");
  assert.equal(n, 5);
});

test("categories: revision change or 409 mid-chain -> STALE; empty Registry -> EMPTY", async () => {
  const mixed = scriptedTransport({ [CATS]: ok(categoryPage([{ category_id: "a", family_count: 1 }], { next: "k1" })), [catsMore("k1")]: ok(categoryPage([], { revision: REV_B })) });
  const c1 = createRegistryController({ transport: mixed.transport });
  await c1.categories.loadAll();
  assert.equal(c1.getState().categories.status, STATUS.STALE);
  const stale = scriptedTransport({ [CATS]: ok(categoryPage([{ category_id: "a", family_count: 1 }], { next: "k1" })), [catsMore("k1")]: fail(409, "stale_revision") });
  const c2 = createRegistryController({ transport: stale.transport });
  await c2.categories.loadAll();
  assert.equal(c2.getState().categories.status, STATUS.STALE);
  assert.equal(c2.getState().categories.error.code, "stale_revision");
  const empty = scriptedTransport({ [CATS]: ok(categoryPage([])) });
  const c3 = createRegistryController({ transport: empty.transport });
  await c3.categories.loadAll();
  assert.equal(c3.getState().categories.status, STATUS.EMPTY);
});

test("categories: an older loadAll chain is discarded when a new one starts", async () => {
  const slow = deferred();
  let first = true;
  const t = scriptedTransport({ [CATS]: () => { if (first) { first = false; return slow.promise; } return ok(categoryPage([{ category_id: "new", family_count: 1 }])); } });
  const c = createRegistryController({ transport: t.transport });
  const older = c.categories.loadAll();
  await c.categories.loadAll();
  slow.resolve(ok(categoryPage([{ category_id: "old", family_count: 9 }])));
  await older;
  assert.deepEqual(c.getState().categories.items.map((x) => x.categoryId), ["new"]);
});

test("revisions: a newer catalog revision marks older categories STALE (no mixed result)", async () => {
  const t = scriptedTransport({ [CATS]: ok(categoryPage([{ category_id: "a", family_count: 1 }])), [CAT]: ok(catalogPage([familyItem("a")], { revision: REV_B })) });
  const c = createRegistryController({ transport: t.transport });
  await c.categories.loadAll();
  await c.catalog.load();
  assert.equal(c.getState().categories.status, STATUS.STALE);
  assert.equal(c.getState().categories.error.code, "revision_mismatch");
  assert.equal(c.getState().catalog.status, STATUS.READY);
});

// ---------------------------------------------------------------- Detail + Evidence
test("detail: bound to the catalog revision; zero and multiple packages", async () => {
  const { c, t } = await readyCatalog({
    [DETAIL("fam")]: ok(detailPayload("fam")),
    [DETAIL("two")]: ok(detailPayload("two", { packages: [packageVersion("two", "p1"), packageVersion("two", "p2")] })),
  }, [familyItem("fam"), familyItem("two")]);
  await c.detail.select("fam");
  assert.equal(c.getState().detail.model.packagesState, "empty");
  await c.detail.select("two");
  assert.deepEqual(c.getState().detail.model.packages.map((p) => p.packageVersionId), ["p1", "p2"]);
  assert.deepEqual(t.calls.slice(1), [DETAIL("fam"), DETAIL("two")]);
});

test("detail: without a loaded catalog no expected_revision is sent", async () => {
  const t = scriptedTransport({ "/api/v1/tools/fam": ok(detailPayload("fam")) });
  const c = createRegistryController({ transport: t.transport });
  await c.detail.select("fam");
  assert.equal(c.getState().detail.status, STATUS.READY);
  assert.deepEqual(t.calls, ["/api/v1/tools/fam"]);
});

test("evidence: continuation 20 -> 21+ with deduplication by evidence_id", async () => {
  const page2 = [evidenceItem("fam", 20), ...evidenceItems("fam", 21, 23)];      // ev-020 repeats
  const { c, t } = await readyCatalog({
    [DETAIL("fam")]: ok(detailPayload("fam", { evidence: evidenceItems("fam", 1, 20), evidenceTotal: 23, evidenceNext: "e1" })),
    [EVID("fam", "e1")]: ok({ items: page2, next_cursor: null, catalog_revision: REV_A }),
  });
  await c.detail.select("fam");
  let e = c.getState().evidence;
  assert.equal(e.loaded, 20);
  assert.equal(e.total, 23);
  assert.equal(e.hasMore, true);
  assert.equal(e.scope, "family");
  await c.evidence.loadMore();
  e = c.getState().evidence;
  assert.equal(e.loaded, 23);
  assert.equal(e.duplicatesSkipped, 1);
  assert.equal(e.hasMore, false);
  assert.deepEqual(e.items.slice(18).map((x) => x.evidenceId), ["ev-fam-019", "ev-fam-020", "ev-fam-021", "ev-fam-022", "ev-fam-023"]);
  assert.equal(t.calls.at(-1), EVID("fam", "e1"));
});

test("evidence: 409 stale_revision invalidates Inspector and evidence; restart is explicit", async () => {
  let detailCalls = 0;
  const { c, t } = await readyCatalog({
    [DETAIL("fam")]: () => { detailCalls += 1; return ok(detailPayload("fam", { evidence: evidenceItems("fam", 1, 20), evidenceTotal: 21, evidenceNext: "e1" })); },
    [EVID("fam", "e1")]: fail(409, "stale_revision"),
  });
  await c.detail.select("fam");
  await c.evidence.loadMore();
  const s = c.getState();
  assert.equal(s.detail.status, STATUS.STALE);
  assert.equal(s.detail.model, null);
  assert.equal(s.evidence.status, STATUS.STALE);
  assert.equal(s.evidence.error.code, "stale_revision");
  assert.equal(detailCalls, 1, "no automatic reload");
  await c.detail.restart();
  assert.equal(c.getState().detail.status, STATUS.READY);
  assert.equal(detailCalls, 2);
  assert.equal(t.calls.filter((p) => p === DETAIL("fam")).length, 2);
});

test("evidence: page from another revision or a repeated cursor is rejected", async () => {
  const mixed = await readyCatalog({
    [DETAIL("fam")]: ok(detailPayload("fam", { evidence: evidenceItems("fam", 1, 20), evidenceTotal: 30, evidenceNext: "e1" })),
    [EVID("fam", "e1")]: ok({ items: evidenceItems("fam", 21, 22), next_cursor: null, catalog_revision: REV_B }),
  });
  await mixed.c.detail.select("fam");
  await mixed.c.evidence.loadMore();
  assert.equal(mixed.c.getState().evidence.status, STATUS.STALE);
  assert.equal(mixed.c.getState().detail.status, STATUS.STALE);
  const cyc = await readyCatalog({
    [DETAIL("fam")]: ok(detailPayload("fam", { evidence: evidenceItems("fam", 1, 20), evidenceTotal: 30, evidenceNext: "e1" })),
    [EVID("fam", "e1")]: ok({ items: evidenceItems("fam", 21, 22), next_cursor: "e1", catalog_revision: REV_A }),
  });
  await cyc.c.detail.select("fam");
  await cyc.c.evidence.loadMore();
  assert.equal(cyc.c.getState().evidence.error.code, "cursor_cycle");
});

test("detail: an older selection response never replaces a newer selection", async () => {
  const slow = deferred();
  const { c } = await readyCatalog({ [DETAIL("a")]: () => slow.promise, [DETAIL("b")]: ok(detailPayload("b")) }, [familyItem("a"), familyItem("b")]);
  const older = c.detail.select("a");
  await c.detail.select("b");
  slow.resolve(ok(detailPayload("a")));
  await older;
  assert.equal(c.getState().detail.familyId, "b");
  assert.equal(c.getState().detail.model.familyId, "b");
});

test("evidence: a continuation for a previous selection is ignored", async () => {
  const slow = deferred();
  const { c } = await readyCatalog({
    [DETAIL("a")]: ok(detailPayload("a", { evidence: evidenceItems("a", 1, 20), evidenceTotal: 21, evidenceNext: "ea" })),
    [EVID("a", "ea")]: () => slow.promise,
    [DETAIL("b")]: ok(detailPayload("b")),
  }, [familyItem("a"), familyItem("b")]);
  await c.detail.select("a");
  const pending = c.evidence.loadMore();
  await c.detail.select("b");
  slow.resolve(ok({ items: [evidenceItem("a", 21)], next_cursor: null, catalog_revision: REV_A }));
  await pending;
  const e = c.getState().evidence;
  assert.equal(e.familyId, "b");
  assert.equal(e.items.some((x) => x.familyId === "a"), false);
});

// ---------------------------------------------------------------- API failures
test("errors: 400/404/409/413/414/503 become explicit states, never empty results", async () => {
  const cases = [
    [400, "bad_cursor", STATUS.ERROR, "invalid_request"],
    [404, "not_found", STATUS.ERROR, "not_found"],
    [409, "unexpected_conflict", STATUS.ERROR, "http_error"],
    [413, "response_too_large", STATUS.ERROR, "too_large"],
    [414, "uri_too_long", STATUS.ERROR, "uri_too_long"],
    [503, "catalog_unavailable", STATUS.UNAVAILABLE, "unavailable"],
  ];
  for (const [status, code, expected, kind] of cases) {
    const t = scriptedTransport({ [CAT]: fail(status, code) });
    const c = createRegistryController({ transport: t.transport });
    await c.catalog.load();
    const s = c.getState().catalog;
    assert.equal(s.status, expected, `${status}`);
    assert.notEqual(s.status, STATUS.EMPTY);
    assert.equal(s.error.httpStatus, status);
    assert.equal(s.error.code, code);
    assert.equal(s.error.kind, kind);
    assert.equal(s.error.requestId, "0123456789abcdef");
    assert.deepEqual(s.items, []);
    onlyDocumentedRequests(t.calls);
  }
});

test("errors: 413 detail_too_large and 404 on detail are bounded detail errors", async () => {
  const { c } = await readyCatalog({ [DETAIL("big")]: fail(413, "detail_too_large"), [DETAIL("gone")]: fail(404, "not_found") }, [familyItem("big"), familyItem("gone")]);
  await c.detail.select("big");
  assert.equal(c.getState().detail.status, STATUS.ERROR);
  assert.equal(c.getState().detail.error.code, "detail_too_large");
  assert.equal(c.getState().detail.model, null);
  await c.detail.select("gone");
  assert.equal(c.getState().detail.error.kind, "not_found");
  assert.equal(c.getState().evidence.status, STATUS.IDLE);
});

test("errors: malformed 200 payloads, broken error envelopes and transport failures", async () => {
  const bad = scriptedTransport({ [CAT]: ok({ items: [familyItem("a", { inventory_status: "INSTALLED" })], next_cursor: null, catalog_revision: REV_A }) });
  const c1 = createRegistryController({ transport: bad.transport });
  await c1.catalog.load();
  assert.equal(c1.getState().catalog.status, STATUS.ERROR);
  assert.equal(c1.getState().catalog.error.kind, "malformed");
  const env = scriptedTransport({ [CAT]: { status: 503, body: "<html>" } });
  const c2 = createRegistryController({ transport: env.transport });
  await c2.catalog.load();
  assert.equal(c2.getState().catalog.status, STATUS.UNAVAILABLE);
  assert.equal(c2.getState().catalog.error.code, "malformed_error");
  const c3 = createRegistryController({ transport: async () => { throw new Error("socket closed"); } });
  await c3.catalog.load();
  assert.equal(c3.getState().catalog.error.kind, "transport");
  assert.equal(c3.getState().catalog.error.recoverable, true);
  const c4 = createRegistryController({ transport: async () => ({ body: {} }) });
  await c4.catalog.load();
  assert.equal(c4.getState().catalog.error.code, "bad_response");
});

test("no Registry-to-fixture fallback: 503 stays unavailable and only Registry routes are called", async () => {
  const t = scriptedTransport({ [CAT]: fail(503, "catalog_unavailable"), [CATS]: fail(503, "catalog_unavailable") });
  const c = createRegistryController({ transport: t.transport });
  await c.catalog.load();
  await c.categories.loadAll();
  const s = c.getState();
  assert.equal(s.catalog.status, STATUS.UNAVAILABLE);
  assert.equal(s.categories.status, STATUS.UNAVAILABLE);
  assert.deepEqual(s.catalog.items, []);
  assert.deepEqual(t.calls, [CAT, CATS]);
  for (const file of ["request-controller.js", "view-models.js", "index.js"]) {
    const raw = readFileSync(new URL(`../../../toolvault/ui/browser/adapters/registry/${file}`, import.meta.url), "utf8");
    const source = raw.split("\n").filter((line) => !line.trim().startsWith("//")).map((line) => line.replace(/\s\/\/ .*$/, "")).join("\n");
    assert.equal(/catalog-v0\.1|fixtures\/|\/preview|sources\/|fetch\(|sqlite/i.test(source), false, file);
  }
});

// ---------------------------------------------------------------- Parameter discipline
test("no unsupported API parameters: inventory/verification filters and unknown keys are rejected before any request", async () => {
  const t = scriptedTransport({});
  const c = createRegistryController({ transport: t.transport });
  for (const bad of [{ inventory: "BLOCKED" }, { verification: "VERIFIED" }, { limit: 500 }, { cursor: "x" }, { expected_revision: REV_A }]) {
    await assert.rejects(c.catalog.load(bad), (e) => e.kind === "invalid_request" && e.code === "unsupported_parameter");
  }
  await assert.rejects(c.catalog.load({ query: "x".repeat(129) }), (e) => e.code === "bad_query");
  await assert.rejects(c.catalog.load({ sort: "status" }), (e) => e.code === "bad_sort");
  await assert.rejects(c.catalog.load({ category: "../x" }), (e) => e.code === "bad_category");
  await assert.rejects(c.detail.select("../../etc"), (e) => e.code === "bad_family_id");
  assert.deepEqual(t.calls, []);
  assert.throws(() => buildPath("catalog", "/api/v1/catalog", { verification: "VERIFIED" }), (e) => e.code === "unsupported_parameter");
  assert.throws(() => buildPath("detail", "/api/v1/tools/x", { cursor: "c" }), (e) => e.code === "unsupported_parameter");
  assert.throws(() => buildPath("preview", "/api/v1/tools/x/sources/s/preview", {}), (e) => e.code === "unknown_route");
});

test("every request across a full session uses only documented routes and parameters", async () => {
  const t = scriptedTransport({
    "/api/v1/catalog?query=a+b&category=uv&sort=category&limit=30": ok(catalogPage([familyItem("fam", { category_ids: ["uv"] })], { next: "c1" })),
    "/api/v1/catalog?query=a+b&category=uv&sort=category&cursor=c1&limit=30": ok(catalogPage([familyItem("f2")])),
    [CATS]: ok(categoryPage([{ category_id: "uv", family_count: 2 }], { next: "k1" })),
    [catsMore("k1")]: ok(categoryPage([])),
    [DETAIL("fam")]: ok(detailPayload("fam", { evidence: evidenceItems("fam", 1, 20), evidenceTotal: 21, evidenceNext: "e1" })),
    [EVID("fam", "e1")]: ok({ items: [evidenceItem("fam", 21)], next_cursor: null, catalog_revision: REV_A }),
  });
  const c = createRegistryController({ transport: t.transport });
  await c.catalog.load({ query: "a b", category: "uv", sort: "category" });
  await c.catalog.loadMore();
  await c.categories.loadAll();
  await c.detail.select("fam");
  await c.evidence.loadMore();
  assert.equal(t.calls.length, 6);
  onlyDocumentedRequests(t.calls);
  assert.equal(c.getState().evidence.loaded, 21);
});

test("controller options and subscriptions are validated", async () => {
  assert.throws(() => createRegistryController({}), (e) => e.code === "bad_transport");
  assert.throws(() => createRegistryController({ transport: async () => ({}), pageLimit: 101 }), (e) => e.code === "bad_limit");
  assert.throws(() => createRegistryController({ transport: async () => ({}), taxonomy: { x: {} } }), (e) => e.code === "bad_taxonomy");
  const { c } = await readyCatalog({ [CAT]: ok(catalogPage([familyItem("a")])) });
  const seen = [];
  const off = c.subscribe((s) => seen.push(s.catalog.status));
  await c.catalog.load();
  off();
  await c.catalog.load();
  assert.deepEqual(seen, [STATUS.LOADING, STATUS.READY]);
  assert.ok(Object.isFrozen(c.getState()) && Object.isFrozen(c.getState().catalog.items));
});
