"""Generate tools/ci/toolvault_c4_manifest.v3.json (C.4-I0.2) from the frozen manifest v2. Deterministic; run from the
repository root after inventory v5 exists. v1/v2 manifests and thresholds are read only, never modified."""
import copy, hashlib, json, sys
from pathlib import Path
sys.path.insert(0, "tools/ci")
import toolvault_ci_gate as gate

CI = Path("tools/ci")


def sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


v2 = json.loads((CI / "toolvault_c4_manifest.v2.json").read_text(encoding="utf-8"))
v5 = json.loads((CI / "toolvault_required_tests.v5.json").read_text(encoding="utf-8"))
m = copy.deepcopy(v2)
m["version"] = 3
m["supersedes"] = {"file": "toolvault_c4_manifest.v2.json", "canonical_sha256": sha(v2),
                   "changes": ["C4-I0.1-A1-01 typed constituent schemas", "C4-I0.1-A1-02 exact fixture paths and the 24 "
                               "HTTP check identities", "C4-I0.1-A1-03 H-REAL input/runtime identity census (D02-ALL)",
                               "C4-I0.1-A1-04 producer payload v3 + collector envelope v1 (non-circular provenance)",
                               "mandatory subcase identities and counts unchanged (832; 416/OS; 329 vector/OS)"]}
INPUT = ["batch.source_id", "batch.root_id", "batch.operation_id", "observation.observation_id",
         "provenance.provenance_id", "provenance.local_ref_id"]
RUNTIME = ["store_root_name", "generation_file_name", "generation_id", "store_id"]
for s in m["scenarios"]:
    for c in s["subcases"]:
        p = c.get("privacy")
        if p is None:
            continue
        real = c["id"] == "D02-ALL"
        c["privacy"] = {"surfaces": p["surfaces"], "stored_fields": p["hidden_fields"],
                        "input_identities": INPUT if real else [],
                        "runtime_identities": RUNTIME if real else [],
                        "public_control": p["public_control"]}
        assert real == (s["id"] == "D-02") and (not real or p["dynamic_sentinels"] == RUNTIME)
# HTTP identities and observation kinds, frozen from cmd_http (tools/ci/toolvault_ci_gate.py) as emitted by CI
# run 38173786554 (both OS, identical order).
HTTP = ([(f"{l} alias {a} serves the same allow-listed bytes", "alias") for l, a in
         (("registry", "/%72egistry.html"), ("registry", "/browser/adapters/registry/%69ndex.js"), ("fixture", "/%61pp.js"))]
        + [(f"{l} {d} is not served", "status404") for l, d in
           (("registry", "/%61pp.js"), ("fixture", "/%72egistry.html"),
            ("registry", "/browser/adapters/registry/%2e%2e/index.js"), ("registry", "/%2e%2e/backend/read_api.py"),
            ("registry", "/browser/package.json"), ("fixture", "/fixtures/catalog-v0.1.json"))])
for l in ("registry", "fixture"):
    HTTP += [(f"{l} empty query marker equals no query", "empty_query"), (f"{l} non-empty static query rejected", "query")]
    HTTP += [(f"{l} {meth} is read-only 405", "status405") for meth in ("POST", "PUT", "PATCH", "DELETE", "OPTIONS")]
HTTP.append(("unavailable Registry is 503 without fixture fallback", "unavailable"))
assert len(HTTP) == 24 and len({h for h, _ in HTTP}) == 24
fc = m["fast_constituents"]
fc["inventory"] = {"version": v5["version"], "file": "toolvault_required_tests.v5.json",
                   "required_count": v5["required_count"], "required_sha256": v5["required_sha256"]}
fc["schemas"] = {
    "environment": ["platform", "python", "machine", "head", "worktree_clean", "core.autocrlf", "github_run", "runner"],
    "suite": ["gate", "tests_run", "counts", "inventory", "environment", "results", "problems", "verdict"],
    "result_row": ["id", "kind", "outcome", "detail", "seconds"],
    "fixtures": ["gate", "environment", "files", "catalog_fingerprint", "preview_status", "preview_source_revision",
                 "problems", "verdict"],
    "http": ["gate", "environment", "checks", "counts", "problems", "verdict"],
    "http_check": ["check", "ok", "observed"],
    "js": ["tests", "pass", "fail", "skipped", "todo", "cancelled", "head", "os", "github_run"],
    "windows_only": ["gate", "tests_run", "counts", "partition", "environment", "results", "problems", "verdict"]}
fc["fixtures"] = {"verdict": "PASS", "paths": list(gate.FIXTURES),
                  "file_fields": ["worktree_sha256", "blob_sha256", "eol", "text_attr"],
                  "text_attr": "unset", "eol_contains": "w/lf", "fingerprint_source": "source-python",
                  "fingerprint_path": gate.FIXTURES[1], "preview_status": 200}
fc["http"] = {"verdict": "PASS", "counts": {"PASS": 24, "FAIL": 0},
              "checks": [{"check": h, "observed": kind} for h, kind in HTTP],
              "observed_kinds": {"alias": "object {alias:int, canonical:int, same_bytes:bool}; ok == alias 200 and same_bytes",
                                 "status404": "int; ok == (404)", "status405": "int; ok == (405)",
                                 "empty_query": "object {plain:int, marked:int}; ok requires marked 200",
                                 "query": "string '?x=1' (status not recorded by the producer)",
                                 "unavailable": "object {status:int}; ok requires 503"}}
m["evidence_contract"] = {
    "payload": {"record": "toolvault-c4-evidence", "version": 3,
                "keys": ["record", "version", "suite", "os", "source_sha", "manifest_version", "manifest_sha256",
                         "thresholds_version", "thresholds_sha256", "process", "results", "constituents (fast)",
                         "environment (workload)"],
                "rule": "immutable producer bytes; never contain their own artifact ID, ZIP digest or any post-upload "
                        "provenance; never rewritten after upload"},
    "archive": {"artifact_name": "c4-evidence-{suite}-{os}", "member_path": "c4-evidence-{suite}-{os}.json",
                "rule": "exactly one member per artifact, no directories, duplicates, absolute or parent paths"},
    "envelope": {"envelope": "toolvault-c4-collector-envelope", "version": 1,
                 "owner": "collector (outside the payload)",
                 "fields": {"synthetic": "bool", "repository": "str", "head_sha": "40 hex",
                            "collector": "{name, source_commit, schema_version, collected_at}",
                            "runs": "[{run_id, workflow, event, run_attempt, conclusion}]",
                            "jobs": "[{job_id, run_id, run_attempt, name, suite, os, head_sha, conclusion}]",
                            "artifacts": "[{artifact_id, name, job_id, suite, os, zip_sha256, zip_bytes, "
                                         "members:[{path, sha256, bytes}]}]"},
                 "binding": "validator rehashes each supplied ZIP and its member bytes, then binds payload "
                            "suite/OS/source SHA/contracts to the envelope's job/artifact; attempt 1 only"},
    "trust_boundary": "A caller-supplied envelope (synthetic:false or any method string) is NOT proof of external "
                      "authentication. Until a trusted GitHub collector and its independent verification boundary "
                      "are implemented and authorized, the offline validator never returns ACCEPT: synthetic "
                      "envelopes give CONTROL_PASS (exit 3); claimed real envelopes give NOT_COMPLETE (exit 1).",
    "collector_design": "fixed by C4-I0.1-A1 review §'exact I1 collector contract' items 1-8; not implemented in I0.2",
    "workload_environment": "required (see threshold contract runner_environment_required)"}
keys = sorted(f"{s['id']}::{c['id']}::{o}" for s in m["scenarios"] if s["kind"] == "mandatory" for c in s["subcases"] for o in c["os"])
assert len(keys) == m["mandatory_record_count"] == 832 and hashlib.sha256("\n".join(keys).encode()).hexdigest() == m["mandatory_records_sha256"]
(CI / "toolvault_c4_manifest.v3.json").write_text(json.dumps(m, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print("manifest v3", sha(m), "records", len(keys))
