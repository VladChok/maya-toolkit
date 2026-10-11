"""I0 evidence: run the real validator CLI on the synthetic passing set and on each section 7 negative control.
Reuses the committed test helper (synthetic_records); writes inputs and verdicts under argv[1]."""
import copy, json, subprocess, sys
from pathlib import Path
sys.path.insert(0, ".")
from tests import test_toolvault_c4_acceptance_policy as P
out = Path(sys.argv[1])
def mutate(name, fn):
    recs = P.synthetic_records(); thresholds = P.THRESHOLDS
    res = fn(recs)
    if res is not None: recs, thresholds = res
    d = out / name; d.mkdir(parents=True, exist_ok=True)
    paths = []
    for n, r in enumerate(recs):
        p = d / f"record-{n}-{r['suite']}-{r['os']}.json"; p.write_text(json.dumps(r, indent=1)); paths.append(str(p))
    tpath = d / "thresholds.json"; tpath.write_text(json.dumps(thresholds, indent=1))
    proc = subprocess.run([sys.executable, "-B", "tools/ci/toolvault_c4_acceptance.py", "--expected-sha", P.SHA,
                           "--thresholds", str(tpath), "--out", str(d / "verdict.json"), *paths], capture_output=True, text=True)
    v = json.loads((d / "verdict.json").read_text())
    for p in d.glob("record-*.json"): p.unlink()
    tpath.unlink()
    return {"control": name, "exit": proc.returncode, "verdict": v["verdict"], "problems": len(v["problems"]), "first": v["problems"][:2]}
def drop(suite, os_):
    return lambda r: (r.remove(P.find(r, suite, os_)), None)[1]
def setf(fn): return lambda r: (fn(r), None)[1]
rows = []
rows.append(mutate("00-positive", lambda r: None))
rows.append(mutate("01-fast-only", lambda r: ([x for x in r if x["suite"] == "fast"], P.THRESHOLDS)))
rows.append(mutate("02-missing-workload-windows", drop("workload", "windows")))
rows.append(mutate("03-missing-subcase", setf(lambda r: P.find(r, "fast", "linux").__setitem__("results", [x for x in P.find(r, "fast", "linux")["results"] if x["subcase"] != "V-67c"]))))
rows.append(mutate("04-duplicate-subcase", setf(lambda r: P.find(r, "fast", "windows")["results"].append(copy.deepcopy(P.result(P.find(r, "fast", "windows"), "A-06", "A06-R2"))))))
rows.append(mutate("05-wrong-sha", setf(lambda r: P.find(r, "workload", "windows").__setitem__("source_sha", "ff" * 20))))
rows.append(mutate("06-wrong-recipe-hash", setf(lambda r: P.find(r, "workload", "linux")["recipes"].__setitem__("FULL-A", "0" * 64))))
def unapproved(r):
    t = copy.deepcopy(P.THRESHOLDS); t["approval"]["status"] = "PROPOSED"
    return P.synthetic_records(thresholds=t), t
rows.append(mutate("07-unapproved-threshold", unapproved))
rows.append(mutate("08-incomplete-samples", setf(lambda r: P.result(P.find(r, "workload", "linux"), "B-04", "B04-C3").__setitem__("samples", list(range(29))))))
rows.append(mutate("09-unauthorized-skip", setf(lambda r: P.result(P.find(r, "fast", "linux"), "C-07", "C-07-after_seal").__setitem__("outcome", "SKIP"))))
rows.append(mutate("10-missing-os", lambda r: ([x for x in r if x["os"] == "linux"], P.THRESHOLDS)))
rows.append(mutate("11-zero-privacy-coverage", setf(lambda r: P.result(P.find(r, "workload", "linux"), "D-01F", "D01F-COVERAGE")["privacy"].__setitem__("surfaces", {}))))
rows.append(mutate("12-partial-walk", setf(lambda r: P.result(P.find(r, "workload", "windows"), "B-05", "B05-WALK")["walk"].update(pages=249, ids=24900, unique_ids=24900))))
rows.append(mutate("13-diagnostic-substituted", setf(lambda r: P.find(r, "fast", "linux")["results"].append({"scenario": "C-11X", "subcase": "C-11X", "outcome": "PASS", "evidence_class": "H-REAL"}))))
rows.append(mutate("14-hidden-failure-exit0", setf(lambda r: P.result(P.find(r, "fast", "windows"), "A-12", "A12-RETAINED").__setitem__("outcome", "FAIL"))))
(out / "controls-summary.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
for row in rows: print(f"{row['control']:30} exit={row['exit']} {row['verdict']:13} {row['first'][:1]}")
