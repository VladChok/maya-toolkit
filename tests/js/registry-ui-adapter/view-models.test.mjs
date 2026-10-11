// P12 view-model contract tests. Level: UNIT TESTED with synthetic payloads. Not live Registry proof.
import test from "node:test";
import assert from "node:assert/strict";
import {
  AdapterError, EVIDENCE_GRADES, INVENTORY_STATUSES, VALUE_STATE, VERIFICATION_STATUSES,
  normalizeTaxonomy, toCatalogPage, toCategoryPage, toEvidencePage, toFamilyCard, toFamilyDetail,
} from "../../../toolvault/ui/browser/adapters/registry/index.js";
import {
  REV_A, catalogPage, categoryPage, claim, detailPayload, evidenceItem, evidenceItems, familyItem, packageVersion,
} from "./fixtures.mjs";

const malformed = (code) => (error) => error instanceof AdapterError && error.kind === "malformed" && (!code || error.code === code);

test("FamilyCard: familyId comes from tool_id and fields map exactly", () => {
  const card = toFamilyCard(familyItem("fam-a", { version_count: 3, evidence_grades: ["source_located", "verified_runtime"] }));
  assert.equal(card.familyId, "fam-a");
  assert.equal(card.displayName, "Tool fam-a");
  assert.deepEqual(card.categoryIds, ["modeling"]);
  assert.equal(card.versionCount, 3);
  assert.deepEqual(card.evidenceGrades, ["source_located", "verified_runtime"]);
  assert.equal(card.evidenceScope, "family");
  assert.ok(Object.isFrozen(card) && Object.isFrozen(card.categoryIds));
  assert.equal("toolId" in card || "packageId" in card || "candidateId" in card, false);
});

test("FamilyCard: every Inventory and Verification enum value maps verbatim", () => {
  for (const inventory of INVENTORY_STATUSES) {
    for (const verification of VERIFICATION_STATUSES) {
      const card = toFamilyCard(familyItem("fam", { inventory_status: inventory, verification_status: verification }));
      assert.equal(card.inventoryStatus, inventory);
      assert.equal(card.verificationStatus, verification);
    }
  }
});

test("FamilyCard: UNKNOWN is preserved, not replaced or upgraded", () => {
  const card = toFamilyCard(familyItem("fam", { inventory_status: "UNKNOWN", verification_status: "UNKNOWN", version_count: 7, evidence_grades: [...EVIDENCE_GRADES] }));
  assert.equal(card.inventoryStatus, "UNKNOWN");
  assert.equal(card.verificationStatus, "UNKNOWN");
});

test("FamilyCard: statuses are never derived from package count or evidence grades", () => {
  const zero = toFamilyCard(familyItem("z", { version_count: 0, inventory_status: "METADATA_RECORDED", verification_status: "VERIFIED" }));
  assert.equal(zero.inventoryStatus, "METADATA_RECORDED");
  assert.equal(zero.verificationStatus, "VERIFIED");
  const graded = toFamilyCard(familyItem("g", { version_count: 30, evidence_grades: ["verified_runtime"], inventory_status: "DISCOVERED", verification_status: "REPORTED" }));
  assert.equal(graded.inventoryStatus, "DISCOVERED");
  assert.equal(graded.verificationStatus, "REPORTED");
});

test("FamilyCard: grades are returned in canonical order and unknown grades are rejected", () => {
  const card = toFamilyCard(familyItem("g", { evidence_grades: ["verified_runtime", "source_located"] }));
  assert.deepEqual(card.evidenceGrades, ["source_located", "verified_runtime"]);
  assert.throws(() => toFamilyCard(familyItem("g", { evidence_grades: ["VERIFIED"] })), malformed("bad_enum"));
  assert.throws(() => toFamilyCard(familyItem("g", { evidence_grades: ["source_located", "source_located"] })), malformed("duplicate_value"));
});

test("FamilyCard: lowercase, unknown or missing statuses are malformed", () => {
  assert.throws(() => toFamilyCard(familyItem("x", { inventory_status: "unknown" })), malformed("bad_enum"));
  assert.throws(() => toFamilyCard(familyItem("x", { verification_status: "VERIFIED_RUNTIME" })), malformed("bad_enum"));
  const missing = familyItem("x"); delete missing.verification_status;
  assert.throws(() => toFamilyCard(missing), malformed("missing_field"));
});

test("FamilyCard: empty summary is EMPTY, not UNKNOWN; null summary is malformed", () => {
  assert.equal(toFamilyCard(familyItem("x", { summary: "" })).summaryState, VALUE_STATE.EMPTY);
  assert.equal(toFamilyCard(familyItem("x")).summaryState, "present");
  assert.throws(() => toFamilyCard(familyItem("x", { summary: null })), malformed("bad_type"));
});

test("FamilyCard: malformed ids, counts and categories are rejected", () => {
  assert.throws(() => toFamilyCard(familyItem("../etc")), malformed("bad_id"));
  assert.throws(() => toFamilyCard(familyItem("x", { version_count: -1 })), malformed("bad_count"));
  assert.throws(() => toFamilyCard(familyItem("x", { version_count: "3" })), malformed("bad_count"));
  assert.throws(() => toFamilyCard(familyItem("x", { category_ids: ["a", "a"] })), malformed("duplicate_id"));
  assert.throws(() => toFamilyCard(familyItem("x", { display_name: "" })), malformed("bad_value"));
  assert.throws(() => toFamilyCard(null), malformed("malformed_payload"));
});

test("Catalog page: one and multiple families; candidate-only Registry is an empty items list", () => {
  assert.equal(toCatalogPage(catalogPage([familyItem("a")])).items.length, 1);
  const many = toCatalogPage(catalogPage([familyItem("a"), familyItem("b"), familyItem("c")], { next: "cur1" }));
  assert.deepEqual(many.items.map((c) => c.familyId), ["a", "b", "c"]);
  assert.equal(many.nextCursor, "cur1");
  const empty = toCatalogPage(catalogPage([]));
  assert.deepEqual(empty.items, []);
  assert.equal(empty.catalogRevision, REV_A);
  assert.equal("total" in empty || "familyTotal" in empty, false);
});

test("Catalog page: bad revision, cursor shape, duplicates and oversize pages are malformed", () => {
  assert.throws(() => toCatalogPage(catalogPage([], { revision: "abc" })), malformed("bad_revision"));
  assert.throws(() => toCatalogPage(catalogPage([], { next: "" })), malformed("bad_cursor"));
  assert.throws(() => toCatalogPage(catalogPage([], { next: 5 })), malformed("bad_cursor"));
  assert.throws(() => toCatalogPage(catalogPage([familyItem("a"), familyItem("a")])), malformed("duplicate_id"));
  const big = Array.from({ length: 101 }, (_, i) => familyItem(`f${i}`));
  assert.throws(() => toCatalogPage(catalogPage(big)), malformed("over_limit"));
  assert.throws(() => toCatalogPage({ items: [] }), malformed("missing_field"));
});

test("CategoryTile: explicit taxonomy, safe fallback, no global sum", () => {
  const taxonomy = normalizeTaxonomy({ modeling: { label: "Modeling", icon: "cube" } });
  const page = toCategoryPage(categoryPage([
    { category_id: "modeling", family_count: 4 },
    { category_id: "zz-new", family_count: 2 },
  ]), taxonomy);
  assert.deepEqual(page.items[0].presentation, { label: "Modeling", icon: "cube", description: null, reviewed: true, source: "taxonomy" });
  assert.deepEqual(page.items[1].presentation, { label: "zz-new", icon: "unknown", description: null, reviewed: false, source: "fallback" });
  assert.equal(page.items[0].familyCount, 4);
  assert.equal("total" in page || "familyTotal" in page, false);
});

test("CategoryTile: default taxonomy is empty -> every id falls back; taxonomy entries are validated", () => {
  const page = toCategoryPage(categoryPage([{ category_id: "modeling", family_count: 1 }]));
  assert.equal(page.items[0].presentation.source, "fallback");
  assert.throws(() => normalizeTaxonomy({ "bad id": { label: "x" } }), (e) => e.kind === "invalid_request");
  assert.throws(() => normalizeTaxonomy({ ok: { label: "" } }), (e) => e.kind === "invalid_request");
  assert.throws(() => normalizeTaxonomy({ ok: { label: "x", icon: 3 } }), (e) => e.kind === "invalid_request");
  assert.throws(() => normalizeTaxonomy([]), (e) => e.kind === "invalid_request");
  // prototype keys are never treated as taxonomy entries
  assert.equal(toCategoryPage(categoryPage([{ category_id: "constructor", family_count: 1 }])).items[0].presentation.source, "fallback");
});

test("FamilyDetail: zero packages is a valid EMPTY state, not 'not installed'", () => {
  const model = toFamilyDetail(detailPayload("fam"), "fam");
  assert.deepEqual(model.packages, []);
  assert.equal(model.packagesState, VALUE_STATE.EMPTY);
  assert.equal(model.unavailable.installedState, VALUE_STATE.UNAVAILABLE);
  assert.equal(model.inventoryStatus, "UNKNOWN");
  assert.equal(JSON.stringify(model).includes("not_installed"), false);
});

test("FamilyDetail: multiple packages, claims, provenance and revision", () => {
  const packages = [packageVersion("fam", "pkg-1"), packageVersion("fam", "pkg-2", { source_kind: "PURCHASED", license_status: "restricted" })];
  const claims = [claim("c1", "family", "fam", { claim_class: "FACT" }), claim("c2", "package", "pkg-2", { claim_class: "RUNTIME_RESULT", evidence_id: "ev-fam-001" })];
  const model = toFamilyDetail(detailPayload("fam", { packages, claims, inventory: "METADATA_RECORDED", verification: "STATIC_CHECKED" }), "fam");
  assert.deepEqual(model.packages.map((p) => p.packageVersionId), ["pkg-1", "pkg-2"]);
  assert.equal(model.packages[1].sourceKind, "PURCHASED");
  assert.equal(model.packages[1].licenseStatus, "restricted");
  assert.equal(model.packages[0].provenance.trustLevel, "FACT");
  assert.deepEqual(model.claims.map((c) => [c.scope, c.subjectId, c.claimClass]), [["family", "fam", "FACT"], ["package", "pkg-2", "RUNTIME_RESULT"]]);
  assert.equal(model.inventoryStatus, "METADATA_RECORDED");
  assert.equal(model.verificationStatus, "STATIC_CHECKED");
  assert.equal(model.catalogRevision, REV_A);
  assert.equal(model.familyProvenance.provenanceId, "prov-fam");
});

test("FamilyDetail: evidence is family-scoped; package-scoped evidence is NOT_APPLICABLE", () => {
  const evidence = evidenceItems("fam", 1, 20);
  const model = toFamilyDetail(detailPayload("fam", { evidence, evidenceTotal: 23, evidenceNext: "ecur1" }), "fam");
  assert.equal(model.evidence.scope, "family");
  assert.equal(model.evidence.items.length, 20);
  assert.equal(model.evidence.total, 23);
  assert.equal(model.evidence.nextCursor, "ecur1");
  assert.equal(model.evidence.packageScoped, VALUE_STATE.NOT_APPLICABLE);
  const pkgEvidence = [evidenceItem("fam", 1, { subject_type: "package", subject_id: "pkg-1" })];
  assert.throws(() => toFamilyDetail(detailPayload("fam", { evidence: pkgEvidence }), "fam"), malformed("bad_scope"));
});

test("FamilyDetail: unavailable Registry fields are UNAVAILABLE and never filled", () => {
  const model = toFamilyDetail(detailPayload("fam"), "fam");
  assert.deepEqual(model.unavailable, {
    sources: "unavailable", sourcePreview: "unavailable", compatibility: "unavailable", installedState: "unavailable", license: "unavailable",
  });
});

test("FamilyDetail: inconsistent or out-of-scope payloads are malformed", () => {
  const p = detailPayload("fam", { packages: [packageVersion("fam", "pkg-1")] });
  p.tool.package_version_ids = ["pkg-9"];
  assert.throws(() => toFamilyDetail(p, "fam"), malformed("inconsistent"));
  assert.throws(() => toFamilyDetail(detailPayload("fam", { packages: [packageVersion("other", "pkg-1")] }), "fam"), malformed("bad_scope"));
  assert.throws(() => toFamilyDetail(detailPayload("fam"), "other"), malformed("bad_scope"));
  assert.throws(() => toFamilyDetail(detailPayload("fam", { claims: [claim("c1", "package", "pkg-x")] }), "fam"), malformed("bad_scope"));
  assert.throws(() => toFamilyDetail(detailPayload("fam", { claims: [claim("c1", "candidate", "cand-1")] }), "fam"), malformed("bad_enum"));
  assert.throws(() => toFamilyDetail(detailPayload("fam", { evidence: evidenceItems("fam", 1, 2), evidenceTotal: 5, evidenceNext: null }), "fam"), malformed("inconsistent"));
  assert.throws(() => toFamilyDetail(detailPayload("fam", { evidence: evidenceItems("fam", 1, 2), evidenceTotal: 2, evidenceNext: "x" }), "fam"), malformed("inconsistent"));
  assert.throws(() => toFamilyDetail(detailPayload("fam", { evidence: evidenceItems("fam", 1, 21), evidenceTotal: 21 }), "fam"), malformed("over_limit"));
  const tooMany = Array.from({ length: 31 }, (_, i) => packageVersion("fam", `p${i}`));
  assert.throws(() => toFamilyDetail(detailPayload("fam", { packages: tooMany }), "fam"), malformed("over_limit"));
  const badProv = detailPayload("fam");
  badProv.inventory.family_provenance.trust_level = "VERIFIED";
  assert.throws(() => toFamilyDetail(badProv, "fam"), malformed("bad_enum"));
});

test("EvidencePage: family scope, revision, cursor and duplicate detection inside a page", () => {
  const page = toEvidencePage({ items: evidenceItems("fam", 21, 23), next_cursor: null, catalog_revision: REV_A }, "fam");
  assert.equal(page.scope, "family");
  assert.equal(page.items.length, 3);
  assert.equal(page.nextCursor, null);
  const dup = [evidenceItem("fam", 21), evidenceItem("fam", 21)];
  assert.throws(() => toEvidencePage({ items: dup, next_cursor: null, catalog_revision: REV_A }, "fam"), malformed("duplicate_id"));
  assert.throws(() => toEvidencePage({ items: [evidenceItem("other", 1)], next_cursor: null, catalog_revision: REV_A }, "fam"), malformed("bad_scope"));
  assert.throws(() => toEvidencePage({ items: [evidenceItem("fam", 1, { grade: "VERIFIED" })], next_cursor: null, catalog_revision: REV_A }, "fam"), malformed("bad_enum"));
  assert.throws(() => toEvidencePage({ items: [evidenceItem("fam", 1, { limitations: "none" })], next_cursor: null, catalog_revision: REV_A }, "fam"), malformed("bad_type"));
});
