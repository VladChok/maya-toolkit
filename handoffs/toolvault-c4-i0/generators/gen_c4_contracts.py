"""Generate tools/ci/toolvault_c4_manifest.v1.json and toolvault_c4_thresholds.v1.json from the approved C.4 design
(docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md @ 12f364b, C.4-D0.1b). Deterministic; run from the repository root.
Evidence-only generator: the committed JSON files are the reviewed artifacts."""
import hashlib
import json
import sys
from pathlib import Path

DESIGN = {"commit": "12f364b71aa4e9b094722460a837a8d55c6bf3fe",
          "path": "docs/toolvault/C4-INTEGRATION-ACCEPTANCE-PLAN.md", "revision": "C.4-D0.1b"}
BASELINE = "705020b2f090e4579eaa608542538298a654b1e5"
BOTH = ["linux", "windows"]


def sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def subs(ids, os=BOTH, **extra):
    return [{"id": i, "os": list(os), **extra} for i in ids]


# ------------------------------------------------------------------------------------------------ vector subcases
V_IDS = ([f"V-P{n}" for n in range(1, 19)] + [f"V-{n}" for n in range(19, 66)] + ["V-66a", "V-66b"]
         + [f"V-67{c}" for c in "abcde"] + ["V-68", "V-69", "V-70"])
V_NON_GET = {"V-P17", "V-P18", "V-48", "V-49", "V-50", "V-51", "V-52", "V-53"}
A06 = ["A06-N1", "A06-N2", "A06-R1", "A06-R2", "A06-T1", "A06-I1", "A06-Q1"]
A01 = [f"A01-OK-{n:02d}" for n in range(1, 20)] + [f"A01-ERR-{v}" for v in V_IDS if v not in V_NON_GET]
A07 = ["A07-W100", "A07-W30", "A07-WEV100", "A07-WEV30", "A07-PKG30", "A07-PKG31", "A07-CLM30", "A07-CLM31",
       "A07-EV21"]
S_IDS = [f"S{n:02d}" for n in range(1, 37)]
D03_FIELDS = ["display_name", "description", "claim", "limitation", "version_label", "claim_value"]
D03 = [f"D03-{f}-{v}" for f in D03_FIELDS for v in range(1, 8)] + ["D03-POS-1", "D03-POS-2"]
D06_PATHS = ["GETAPI", "HEADAPI", "GETSTATIC", "POST405"]
D06 = ([f"D06-H{h}-{p}" for h in range(1, 9) for p in D06_PATHS] + [f"D06-O{o}-{p}" for o in range(1, 5) for p in D06_PATHS]
       + [f"D06-A{a}-{v}" for a in range(1, 4) for v in ("NOORIGIN", "MATCH", "MATCHUPPER")] + ["D06-PREC"])
D07 = ([f"D07-M{m}-{w}" for m in ("POST", "PUT", "PATCH", "DELETE", "OPTIONS") for w in ("KNOWN", "UNKNOWN")]
       + ["D07-TE", "D07-CL5", "D07-CLX", "D07-CLNEG"])
VECTOR = {"A-05": V_IDS, "A-06": A06, "A-01": A01, "A-07": A07, "A-09": S_IDS, "D-03": D03, "D-06": D06, "D-07": D07}
assert [len(VECTOR[k]) for k in ("A-05", "A-06", "A-01", "A-07", "A-09", "D-03", "D-06", "D-07")] == \
    [75, 7, 86, 9, 36, 44, 58, 14]
assert sum(map(len, VECTOR.values())) == 329

HS, HR = "H-SWITCH", "H-REAL"


def scenario(id_, title, suite, area, subcases, *, kind="mandatory", classes=(HS,), profiles=(), metrics=(), **extra):
    return {"id": id_, "title": title, "kind": kind, "suite": suite, "area": area, "evidence_classes": list(classes),
            "profiles": list(profiles), "metrics": list(metrics), "subcases": subcases, **extra}


FAST = "fast"
WORK = "workload"
DIAG = "diagnostic"
SAMPLES30 = {"warmup": 3, "timed": 30, "statistic": "p95"}
TRIALS10 = {"warmup": 0, "timed": 10, "statistic": "max"}

SCENARIOS = [
    # ---------------------------------------------------------------- A (fast)
    scenario("A-01", "GET/HEAD parity", FAST, "A", subs(A01), classes=(HS, HR), profiles=("FX-UI", "FX-BOUND", "FX-WORST", "FX-URI")),
    scenario("A-02", "Security headers on application responses", FAST, "A", subs(["A02-ALL"]), classes=(HS, HR), profiles=("FX-UI",)),
    scenario("A-03", "Ordering and cursor binding", FAST, "A", subs(["A03-NAME", "A03-CATSORT", "A03-QUERY", "A03-CATEGORY",
             "A03-CATEGORIES", "A03-EVIDENCE", "A03-LIMITCHANGE", "A03-BOUNDFIELD", "A03-STALE"]), profiles=("FX-UI", "GEN-B")),
    scenario("A-04", "Revision coherence", FAST, "A", subs(["A04-ALL"]), profiles=("FX-UI",)),
    scenario("A-05", "Application error matrix (Table V)", FAST, "A", subs(V_IDS), classes=(HS, HR), profiles=("FX-UI", "FX-BOUND", "FX-WORST", "FX-URI")),
    scenario("A-06", "URI boundaries", FAST, "A", subs(A06), profiles=("FX-URI",)),
    scenario("A-07", "JSON body cap and detail limits", FAST, "A", subs(A07), profiles=("FX-WORST", "FX-BOUND")),
    scenario("A-08", "Read-only intervals", FAST, "A", subs(["A08-ALL"]), classes=(HS, HR)),
    scenario("A-09", "Static allow-list (Table S)", FAST, "A", subs(S_IDS), profiles=("FX-UI",)),
    scenario("A-10", "Keep-alive framing", FAST, "A", subs(["A10-TRANSCRIPT"]), profiles=("FX-UI",)),
    scenario("A-11", "Chromium core journey", FAST, "A", subs(["A11-JOURNEY"]), profiles=("FX-UI",)),
    scenario("A-12", "Chromium revision change and recovery", FAST, "A", subs(["A12-RETAINED", "A12-REMOVED"]), profiles=("FX-UI", "GEN-B")),
    scenario("A-13", "Chromium error states", FAST, "A", subs(["A13-503", "A13-EMPTY", "A13-413"]), classes=(HS, HR), profiles=("FX-UI",)),
    scenario("A-15", "Compatibility gate (inventory v3, JS, HTTP, fixtures)", FAST, "A", subs(["A15-GATE"]), classes=()),
    # ---------------------------------------------------------------- C (fast)
    scenario("C-01a", "Pinned reader survives switch", FAST, "C", subs(["C-01a"]), profiles=("FX-UI", "GEN-B")),
    scenario("C-01b", "Pinned reader survives publication", FAST, "C", subs(["C-01b"]), classes=(HR,)),
    scenario("C-02", "Simultaneous readers, 15 switches, 400 records", FAST, "C", subs(["C-02"]), profiles=("FX-UI", "GEN-B"), records=400),
    scenario("C-03", "Publication during pagination", FAST, "C", subs(["C-03"]), profiles=("FX-UI", "GEN-B")),
    scenario("C-04", "Publication during detail and evidence", FAST, "C", subs(["C-04"]), profiles=("FX-UI", "GEN-B")),
    scenario("C-05a", "A to B to A2 (H-SWITCH, UI)", FAST, "C", subs(["C-05a"]), profiles=("FX-UI", "GEN-B")),
    scenario("C-05b", "A to B to A2 (H-REAL rollback)", FAST, "C", subs(["C-05b"]), classes=(HR,)),
    scenario("C-06", "Stale cursor recovery in the UI", FAST, "C", subs(["C-06"]), profiles=("FX-UI", "GEN-B")),
    scenario("C-07", "Publication failure by raised exception", FAST, "C", subs([f"C-07-{p}" for p in (
        "after_build", "before_seal", "after_seal", "before_pointer_commit", "after_pointer_commit")]), classes=(HR,)),
    scenario("C-08", "Process crash at publication phase", FAST, "C", subs([f"C-08-{p}" for p in (
        "after_build", "before_seal", "after_seal", "before_pointer_commit", "after_pointer_commit")]), classes=(HR,)),
    scenario("C-09", "Active generation unavailable", FAST, "C",
             subs(["C-09a"]) + subs(["C-09b-L"], os=["linux"]) + subs(["C-09b-W"], os=["windows"]), classes=(HR,)),
    scenario("C-10", "Active generation corrupted (quiescent)", FAST, "C", subs(["C-10"]), classes=(HR,)),
    scenario("C-11", "Control database coexistence (BEGIN IMMEDIATE)", FAST, "C", subs(["C-11"]), classes=(HR,)),
    # ---------------------------------------------------------------- D (fast)
    scenario("D-01", "Hidden-field non-disclosure (small)", FAST, "D", subs(["D01-FXCAN"], privacy=True), profiles=("FX-CAN",)),
    scenario("D-02", "Candidate-only data never exposed", FAST, "D", subs(["D02-ALL"]), classes=(HR,)),
    scenario("D-03", "Free-text absolute-path rejection", FAST, "D", subs(D03), classes=()),
    scenario("D-04", "Fixed error message census", FAST, "D", subs(["D04-ALL"]), classes=(HS, HR)),
    scenario("D-05", "Encoded routes and traversal (Table S)", FAST, "D", [], satisfied_by="A-09"),
    scenario("D-06", "Host and Origin restriction", FAST, "D", subs(D06), profiles=("FX-UI",)),
    scenario("D-07", "Non-mutating behaviour", FAST, "D", subs(D07), classes=(HS, HR)),
    scenario("D-08a", "Loopback-only bind", FAST, "D", subs(["D08A-BIND"]), classes=()),
    scenario("D-09", "No request or content logging", FAST, "D", subs(["D09-ALL"]), profiles=("FX-CAN",)),
    scenario("D-10", "Browser exposure", FAST, "D", subs(["D10-ALL"], privacy=True), profiles=("FX-CAN",)),
    # ---------------------------------------------------------------- B and workload variants
    scenario("B-01", "FULL determinism and exact counts", WORK, "B", subs(["B01-DETERMINISM", "B01-COUNTS"]), profiles=("FULL-A",)),
    scenario("B-02", "FULL build cost and size", WORK, "B", subs(["B02-BUILD-1", "B02-BUILD-2"], values=["T1", "T2"]),
             profiles=("FULL-A",), metrics=("T1", "T2")),
    scenario("B-03", "Pin acquisition cost", WORK, "B",
             subs(["B03-F"], samples=SAMPLES30, metric="T3-F") + subs(["B03-R"], samples=SAMPLES30, metric="T3-R"),
             classes=(HS, HR), profiles=("FULL-A", "W-OBS-25K"), metrics=("T3-F", "T3-R")),
    scenario("B-04", "Route latency at scale (16 cells)", WORK, "B",
             subs([f"B04-{c}" for c in ("H1", "C1", "C2", "G1")], samples=SAMPLES30, metric="T4", json_bound=True)
             + subs([f"B04-C{n}" for n in range(3, 11)], samples=SAMPLES30, metric="T5", json_bound=True)
             + subs([f"B04-{c}" for c in ("D1", "D2", "E1", "E2")], samples=SAMPLES30, metric="T6", json_bound=True)
             + subs(["B04-MEM-S1"], values=["T8"]), profiles=("FULL-A",), metrics=("T4", "T5", "T6", "T8", "T9")),
    scenario("B-05", "Full ordered walk 250 x 100", WORK, "B", subs(["B05-WALK"], values=["T7"], walk=True, json_bound=True)
             + subs(["B05-MEM-S2"], values=["T8"]), profiles=("FULL-A",), metrics=("T7", "T8", "T9")),
    scenario("B-06", "C-02 schedule over FULL (C-02F)", WORK, "B", subs(["B06-SCHEDULE"], records=400, json_bound=True)
             + subs(["B06-MEM-S3"], values=["T8"]), profiles=("FULL-A", "FULL-B", "FULL-A2", "FULL-B2"), metrics=("T8", "T9")),
    scenario("B-07", "Real-store scale (W-OBS-25K)", WORK, "B",
             subs(["B07-INGEST-A", "B07-INGEST-B"], values=["T10"]) + subs(["B07-ROLLBACK-A2"], values=["T10-RB"])
             + subs(["B07-CONTROL-SIZE"], values=["T11"]), classes=(HR,), profiles=("W-OBS-25K", "W-OBS-B"),
             metrics=("T10", "T10-RB", "T11")),
    scenario("B-08", "Chromium scale timing", WORK, "B", subs(["B08-FIRST"], samples=TRIALS10, metric="T12a")
             + subs(["B08-LOADMORE-600"], samples=TRIALS10, metric="T12b"), profiles=("FULL-A",), metrics=("T12a", "T12b")),
    scenario("A-14", "Chromium functional journey at scale", WORK, "A", subs(["A14-JOURNEY"]), profiles=("FULL-A",)),
    scenario("D-01F", "Hidden-field non-disclosure over FULL traffic", WORK, "D", subs(["D01F-COVERAGE"], privacy=True), profiles=("FULL-A",)),
    scenario("D-08b", "Non-loopback probe", WORK, "D", subs(["D08B-PROBE"]), classes=()),
]
for id_, title in (("B-09", "UI growth curve"), ("B-10", "FULL vs LEAN profile"), ("C-11X", "Reader busy rejection (EXCLUSIVE)"),
                   ("C-12", "Ledger capacity probe"), ("A-10X", "Protocol framing"), ("E-01", "B10 instrumented replica"),
                   ("E-02", "Forced late categories"), ("E-03", "Forced late catalog"), ("E-04", "Readiness barrier"),
                   ("E-05", "Reload after E-02"), ("DX-01", "Connection and thread bound"),
                   ("DX-02", "Stdlib and protocol behaviour"), ("DX-03", "Slow reader")):
    SCENARIOS.append(scenario(id_, title, DIAG, id_.split("-")[0][0], subs([id_]), kind="diagnostic", classes=()))

# ------------------------------------------------------------------------------------------------ workload profiles
PROFILES = {
    "FULL-A": {"mandatory": True, "suite": WORK, "unit": "tool_family rows", "units": 25000, "total_rows": 200003,
               "rows": {"tool_family": 25000, "family_category": 49999, "tool_package": 25000, "evidence": 25000,
                        "claim": 25000, "file_candidate": 25000, "package_candidate": 25000, "provenance": 3,
                        "registry_meta": 1},
               "recipe": {"plan_section": "2.1", "generation_id": "c4-full-a", "root_id": "c4h-root", "built_at": "c4h-built",
                          "family": "family-{i:05d}, i=0..24999", "display_name": "Tool {i:05d} {W} [gA]",
                          "description_length": "40 + (i*37 mod 121)", "categories": "cat-((i+j) mod 200), j=0..(i mod 3)",
                          "packages": "family-00000:30, family-00001:31, families 2..24940:1",
                          "evidence": "family-00002:100, family-00003:21, families 4..24882:1",
                          "claims": "clm-(i) REPORTED, evidence null", "candidates": "lib/d{k%250:03d}/c4h-path-{k:05d}.py",
                          "package_candidates": "(pkg-k, cand-k, MANUAL_REVIEW, null)"}},
    "FULL-B": {"mandatory": True, "suite": WORK, "unit": "tool_family rows", "units": 24750, "total_rows": 198489,
               "rows": {"tool_family": 24750, "family_category": 49500, "tool_package": 24809, "evidence": 24867,
                        "claim": 24750, "file_candidate": 25000, "package_candidate": 24809, "provenance": 3,
                        "registry_meta": 1},
               "recipe": {"plan_section": "2.2", "generation_id": "c4-full-b", "removes": "families 24750..24999 and dependents",
                          "renames": "i = 19k+3, k=0..1249", "tag": "[gB]"}},
    "FULL-A2": {"mandatory": True, "suite": WORK, "unit": "tool_family rows", "units": 25000, "total_rows": 200003,
                "recipe": {"plan_section": "2.5", "generation_id": "c4-full-a2", "content": "exact FULL-A records"}},
    "FULL-B2": {"mandatory": True, "suite": WORK, "unit": "tool_family rows", "units": 24750, "total_rows": 198489,
                "recipe": {"plan_section": "2.5", "generation_id": "c4-full-b2", "content": "exact FULL-B records"}},
    "W-OBS-25K": {"mandatory": True, "suite": WORK, "unit": "intake observations", "units": 25000, "total_rows": 24753,
                  "rows": {"file_candidate": 24750, "provenance": 2, "registry_meta": 1},
                  "recipe": {"plan_section": "2.4", "source_id": "c4h-obs-source", "root_id": "c4h-obs-root",
                             "operation_id": "c4h-obs-op-a", "directories": "d{j:03d}, j=0..249, ordinal 100j",
                             "files": "d{j:03d}/f{m:02d}.py, m=0..98, ordinal 100j+1+m, size 1000+ordinal",
                             "volume_serial": 196, "file_id": "{ordinal+1:032x}"}},
    "W-OBS-B": {"mandatory": True, "suite": WORK, "unit": "intake observations", "units": 25000,
                "recipe": {"plan_section": "2.4", "operation_id": "c4h-obs-op-b", "change": "files m==0: size+1 (250)",
                           "rollback": "c4h-obs-op-a2 -> A content, epoch 3"}},
    "LEAN": {"mandatory": False, "suite": DIAG, "unit": "tool_family rows", "units": 25000, "total_rows": 75005,
             "recipe": {"plan_section": "2.3"}},
}
for profile in PROFILES.values():
    profile["recipe_sha256"] = sha(profile["recipe"])
SMALL = {name: {"plan_section": "2.6", "suite": FAST} for name in ("FX-UI", "GEN-B", "FX-BOUND", "FX-WORST", "FX-URI", "FX-CAN")}

mandatory_ids = sorted(f"{s['id']}::{c['id']}::{o}" for s in SCENARIOS if s["kind"] == "mandatory"
                       for c in s["subcases"] for o in c["os"])
manifest = {
    "manifest": "toolvault-c4-acceptance", "version": 1, "design": DESIGN, "baseline": BASELINE, "os": BOTH,
    "evidence_classes": {HS: "test-only selection over genuine build_registry files (family content)",
                         HR: "real GenerationStore, candidate-only generations"},
    "suites": {FAST: {"mandatory": True, "workflow": "toolvault-ci.yml", "inventory_version": 3},
               WORK: {"mandatory": True, "workflow": "toolvault-c4-workload.yml (future, dispatch only)"},
               DIAG: {"mandatory": False, "workflow": "toolvault-c4-diagnostics.yml (future, dispatch only)"}},
    "vector_subcases": {"per_os": 329, "note": "subcase IDs, not HTTP requests",
                        "by_scenario": {k: len(v) for k, v in VECTOR.items()}},
    "hidden_canary_fields": ["provenance.local_ref_id", "evidence.local_ref_id", "file_candidate.relative_path",
                             "file_candidate.suffix", "file_candidate.root_id", "registry_meta.built_at",
                             "registry_meta.generation_id"],
    "walk": {"B05-WALK": {"pages": 250, "ids": 25000, "limit": 100}},
    "profiles": PROFILES, "small_fixtures": SMALL, "scenarios": SCENARIOS,
    "mandatory_record_count": len(mandatory_ids),
    "mandatory_records_sha256": hashlib.sha256("\n".join(mandatory_ids).encode()).hexdigest(),
}

# ------------------------------------------------------------------------------------------------ thresholds
MiB = 1024 * 1024
def m(defn, unit, linux, windows, applies, kind="performance_target", statistic="value"):
    return {"definition": defn, "unit": unit, "limit": {"linux": linux, "windows": windows}, "applies_to": applies,
            "kind": kind, "statistic": statistic, "comparison": "<="}
thresholds = {
    "thresholds": "toolvault-c4-thresholds", "version": 1, "design": DESIGN,
    "approval": {"status": "APPROVED", "approved_by": "FRIDAY", "authority": "C.4-I0", "version": 1,
                 "nature": "prospective targets, not measured results and not a claim that the product meets them",
                 "change_rule": "numbers may not change after any measurement; a new version needs a new approval"},
    "runner_class": {"linux": "GitHub-hosted ubuntu-24.04, standard private-repository runner (2 vCPU, 8 GB RAM, 14 GB SSD per GitHub documentation)",
                     "windows": "GitHub-hosted windows-2022, standard private-repository runner (2 vCPU, 8 GB RAM, 14 GB SSD per GitHub documentation)",
                     "binding": "approval binds to the recorded runner class; drift never widens a limit",
                     "record": ["cpu_model", "vcpu", "ram", "disk", "image", "python", "sqlite", "node", "playwright", "chromium", "filesystem", "concurrency"]},
    "statistics": {"p95": "29th of 30 ascending timed samples (index 28); 3 warm-ups excluded; no outlier deletion",
                   "max": "maximum of 10 independent trials", "value": "single measured value per subcase"},
    "metrics": {
        "T1": m("build_registry() wall time only, each of the two B-01/B-02 builds", "s", 120, 180, ["B02-BUILD-1", "B02-BUILD-2"]),
        "T2": m("generation file bytes (page_count x page_size), each build", "bytes", 96 * MiB, 96 * MiB, ["B02-BUILD-1", "B02-BUILD-2"]),
        "T3-F": m("H-SWITCH acquisition (verified InventoryRegistry open), FULL-A", "ms", 1500, 2500, ["B03-F"], statistic="p95"),
        "T3-R": m("H-REAL pin() acquisition (control, batch, double hash, Registry), W-OBS-25K", "ms", 3000, 4500, ["B03-R"], statistic="p95"),
        "T4": m("client send to full body read and validated; cells H1, C1, C2, G1", "ms", 2000, 3000, ["B04-H1", "B04-C1", "B04-C2", "B04-G1"], statistic="p95"),
        "T5": m("same interval; cells C3..C10", "ms", 2500, 3500, [f"B04-C{n}" for n in range(3, 11)], statistic="p95"),
        "T6": m("same interval; cells D1, D2, E1, E2 (successful data only)", "ms", 2000, 3000, ["B04-D1", "B04-D2", "B04-E1", "B04-E2"], statistic="p95"),
        "T7": m("complete ordered 250 x 100 walk: first request sent to last body validated", "s", 600, 900, ["B05-WALK"]),
        "T8": m("server-process resident high-water (Linux VmHWM, Windows PeakWorkingSetSize) per fresh scope", "bytes", 512 * MiB, 512 * MiB, ["B04-MEM-S1", "B05-MEM-S2", "B06-MEM-S3"]),
        "T9": m("existing product limit MAX_RESPONSE: every JSON body", "bytes", 262144, 262144, "every subcase with json_bound=true (B-04 cells, B05-WALK, B06-SCHEDULE); functionally also asserted by A-07", kind="product_bound", statistic="max_json_body_bytes"),
        "T10": m("H-REAL ingest wall time, per ingest (validation, control writes, build, seal, publish)", "s", 180, 240, ["B07-INGEST-A", "B07-INGEST-B"]),
        "T10-RB": m("H-REAL rollback to A2 wall time", "s", 180, 240, ["B07-ROLLBACK-A2"]),
        "T11": m("control.sqlite bytes after A, B and A2 are closed", "bytes", 64 * MiB, 64 * MiB, ["B07-CONTROL-SIZE"]),
        "T12a": m("Chromium: navigation to 30 exact cards rendered", "ms", 5000, 7000, ["B08-FIRST"], statistic="max"),
        "T12b": m("Chromium: Load next click at 600 rows to 630 exact cards rendered", "ms", 3000, 5000, ["B08-LOADMORE-600"], statistic="max"),
    },
    "stop_limits": {
        "wall_time": {"small_functional_scenario_s": 600, "workload_scenario_s": 1800},
        "request": {"ordinary_response_s": 60, "browser_step_s": 10, "small_barrier_or_join_s": 10, "dx03_exception_s": 240},
        "memory": {"per_builder_or_server_process_bytes": 1536 * MiB, "aggregate_owned_processes": "min(4 GiB, 70% of available RAM)"},
        "disk": {"test_owned_temp_and_artifacts_bytes": 2048 * MiB, "per_generation_file_bytes": 256 * MiB, "evidence_sub_budget_bytes": 512 * MiB, "failure_traces_max": 3},
        "concurrency": {"reader_workers": 16, "connections": 64, "browser_pages": 2, "dx01_sockets": 256},
        "generations_events": {"generations_per_schedule": 16, "events_per_schedule": 64, "c12_exception": {"publications": 128, "attempts": 129, "events": 520}},
    },
    "budgets_minutes": {"fast": {"linux": {"internal": 25, "outer": 30}, "windows": {"internal": 35, "outer": 40}},
                        "workload": {"linux": {"internal": 70, "outer": 75}, "windows": {"internal": 85, "outer": 90}},
                        "workload_quotas": {"linux": {"setup": 5, "B-01/B-02": 5, "B-03": 4, "B-04": 18, "B-05": 10, "C-02F": 8, "B-07": 10, "A-14/B-08": 8, "D-01F/D-08b": 2},
                                            "windows": {"setup": 7, "B-01/B-02": 7, "B-03": 5, "B-04": 22, "B-05": 15, "C-02F": 9, "B-07": 12, "A-14/B-08": 6, "D-01F/D-08b": 2}},
                        "diagnostics": {"e_batch_per_os": 20}},
}
for os_ in ("linux", "windows"):
    assert sum(thresholds["budgets_minutes"]["workload_quotas"][os_].values()) == thresholds["budgets_minutes"]["workload"][os_]["internal"]
referenced = {m_ for s in SCENARIOS for m_ in s["metrics"]}
assert referenced <= set(thresholds["metrics"]), referenced - set(thresholds["metrics"])

out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("tools/ci")
(out / "toolvault_c4_manifest.v1.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
(out / "toolvault_c4_thresholds.v1.json").write_text(json.dumps(thresholds, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print("mandatory records", len(mandatory_ids), "vector per os", sum(map(len, VECTOR.values())),
      "scenarios", len(SCENARIOS), "manifest sha", sha(manifest), "thresholds sha", sha(thresholds))
