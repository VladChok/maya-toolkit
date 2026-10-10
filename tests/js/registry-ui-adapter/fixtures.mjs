// Synthetic HTTP fixtures for the P12 Registry UI adapter.
// Shapes follow toolvault/core/registry_catalog_adapter.py (C.1) and toolvault/backend/read_api.py (C.2)
// at baseline 70cc285. They are hand-built test data, not output of a live Registry.

export const REV_A = "a".repeat(64);
export const REV_B = "b".repeat(64);

export function provenance(id = "prov-1", overrides = {}) {
  return { provenance_id: id, origin_kind: "manual_record", observed_at: "2026-10-01T00:00:00Z", trust_level: "FACT", ...overrides };
}

export function familyItem(id, overrides = {}) {
  return {
    tool_id: id,
    display_name: `Tool ${id}`,
    category_ids: ["modeling"],
    kind: "unknown",
    version_count: 0,
    evidence_grades: [],
    compatibility_verdicts: [],
    installed_state: "unknown",
    summary: `Summary of ${id}`,
    inventory_status: "UNKNOWN",
    verification_status: "UNKNOWN",
    ...overrides,
  };
}

export function catalogPage(items, { next = null, revision = REV_A } = {}) {
  return { items, next_cursor: next, catalog_revision: revision };
}

export function categoryPage(items, { next = null, revision = REV_A } = {}) {
  return { items, next_cursor: next, catalog_revision: revision };
}

export function evidenceItem(familyId, n, overrides = {}) {
  const nn = String(n).padStart(3, "0");
  return {
    evidence_id: `ev-${familyId}-${nn}`,
    subject_type: "family",
    subject_id: familyId,
    claim: `claim ${nn}`,
    grade: "source_located",
    origin_ref: "prov-1",
    recorded_at: `2026-10-01T00:00:${nn}Z`,
    limitations: [],
    ...overrides,
  };
}

export function evidenceItems(familyId, from, to) {
  const list = [];
  for (let n = from; n <= to; n += 1) list.push(evidenceItem(familyId, n));
  return list;
}

export function packageVersion(familyId, id, overrides = {}) {
  return {
    package_version_id: id,
    tool_id: familyId,
    version_label: "1.0",
    source_ids: [],
    entrypoint_descriptors: [],
    declared_dependencies: [],
    declared_maya_versions: [],
    manifest_origin: "unknown",
    source_kind: "OWN",
    license_status: "unknown",
    provenance: provenance(`prov-${id}`),
    ...overrides,
  };
}

export function claim(id, subjectType, subjectId, overrides = {}) {
  return {
    claim_id: id, subject_type: subjectType, subject_id: subjectId, field: "note", value: "value",
    claim_class: "REPORTED", evidence_id: null, provenance: provenance(`prov-${id}`), ...overrides,
  };
}

export function detailPayload(familyId, { packages = [], claims = [], evidence = [], evidenceTotal = null, evidenceNext = null,
  revision = REV_A, inventory = "UNKNOWN", verification = "UNKNOWN", summary = `Summary of ${familyId}` } = {}) {
  const total = evidenceTotal ?? evidence.length;
  return {
    tool: {
      tool_id: familyId, display_name: `Tool ${familyId}`, category_ids: ["modeling"], summary, kind: "unknown",
      package_version_ids: packages.map((p) => p.package_version_id),
      evidence_ids: evidence.map((e) => e.evidence_id),
    },
    package_versions: packages,
    sources: [],
    compatibility: [],
    license: { status: "unknown", spdx_id: null, source_url: null, attribution: null, evidence_ids: [], package_version_id: null },
    installed_state: { state: "unknown", observation_method: "not_observed", observed_at: null, evidence_ids: [], installation_id: null, package_version_id: null },
    evidence_summary: evidence,
    evidence_total: total,
    evidence_next_cursor: evidenceNext,
    inventory: { inventory_status: inventory, verification_status: verification, family_provenance: provenance("prov-fam"), claims },
    catalog_revision: revision,
  };
}

export function errorBody(code, message = code) {
  return { error: { code, message, request_id: "0123456789abcdef" } };
}

export const ok = (body) => ({ status: 200, body });
export const fail = (status, code) => ({ status, body: errorBody(code) });

// Scripted transport: routes map exact request paths to a response, a function or a deferred.
export function scriptedTransport(routes = {}) {
  const calls = [];
  const transport = async (path, options = {}) => {
    calls.push(path);
    if (!Object.prototype.hasOwnProperty.call(routes, path)) {
      return fail(404, "not_found");
    }
    const entry = routes[path];
    const value = typeof entry === "function" ? entry(path, options) : entry;
    return await value;
  };
  return { transport, calls };
}

export function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
}
