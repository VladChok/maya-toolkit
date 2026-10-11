"""After-fix evidence: (1) the I0.1 review counterexamples through the real I0.2 CLI; (2) schema compatibility of the
validator's constituent checks with the ACTUAL W3 gate producer records of CI run 38173786554 (I0.1 HEAD)."""
import copy, json, pathlib, runpy, subprocess, sys, tempfile
root = pathlib.Path.cwd()
p = runpy.run_path(str(root / "tests/test_toolvault_c4_acceptance_policy.py"))
acc, gate = p["acc"], p["gate"]
out = {"cli": [], "real_producer": {}}
def cli(records, synthetic):
    with tempfile.TemporaryDirectory() as tmp:
        d = pathlib.Path(tmp); env, archives = p["package"](records, synthetic=synthetic)
        (d / "env.json").write_text(json.dumps(env)); args = []
        for name, blob in archives:
            (d / name).write_bytes(blob); args += ["--archive", str(d / name)]
        (d / "o.json").write_text('{"verdict": "ACCEPT"}')                     # stale ACCEPT must be replaced
        proc = subprocess.run([sys.executable, "-B", str(root / "tools/ci/toolvault_c4_acceptance.py"), "--expected-sha", p["SHA"],
                               "--envelope", str(d / "env.json"), *args, "--out", str(d / "o.json")], capture_output=True, text=True)
        res = json.loads((d / "o.json").read_bytes()); return proc.returncode, res["verdict"], res["problems"][:2]
def mut(mode):
    rs = p["synthetic_records"]()
    fl, fw = p["find"](rs, "fast", "linux"), p["find"](rs, "fast", "windows")
    if mode == "all-null":
        for r in (fl, fw): r["constituents"] = {k: None for k in r["constituents"]}
    elif mode.startswith("win-null-"): fw["constituents"][mode[9:]] = None
    elif mode == "fixtures-unrelated":
        fw["constituents"]["fixtures"]["files"] = {k: {"worktree_sha256": "x", "blob_sha256": "x"} for k in ("unrelated-A", "unrelated-B")}
    elif mode == "http-24-copies": fl["constituents"]["http"]["checks"] = [{"name": "same-one-check", "ok": True}] * 24
    elif mode == "d02-without-source/operation/observation":
        for r in (fl, fw):
            ids = p["result"](r, "D-02", "D02-ALL")["privacy"]["input_identities"]
            for k in ("batch.source_id", "batch.operation_id", "observation.observation_id"): ids.pop(k)
    return rs
for mode in ("baseline", "all-null", "win-null-suite", "win-null-fixtures", "win-null-http", "win-null-js", "win-null-windows_only",
             "fixtures-unrelated", "http-24-copies", "d02-without-source/operation/observation"):
    for synthetic in (True, False):
        code, verdict, probs = cli(mut(mode), synthetic)
        out["cli"].append({"mode": mode, "envelope": "synthetic" if synthetic else "claimed-real", "exit": code, "verdict": verdict, "first_problems": probs})
# real producer records (downloaded CI artifacts of run 38173786554, HEAD a326959), JS from the job logs
ci = pathlib.Path("/mnt/user-data/uploads/publish/i01-ci"); head = "a32695948a2064a62e28dd96bc8469191d636eff"
inv4 = gate.load_inventory(root / "tools/ci/toolvault_required_tests.v4.json")
manifest = copy.deepcopy(p["MANIFEST"])
manifest["fast_constituents"]["inventory"].update(version=4)   # those records were produced against inventory v4
for os_name, files in (("linux", {"suite": "gate-linux/gate-linux-suite.json", "fixtures": "gate-linux/gate-linux-fixtures.json", "http": "gate-linux/gate-linux-http.json"}),
                       ("windows", {"suite": "gate-windows/gate-windows-suite.json", "fixtures": "gate-windows/gate-windows-fixtures.json",
                                    "http": "gate-windows/gate-windows-http.json", "windows_only": "gate-windows/gate-windows-only.json"})):
    cons = {k: acc.strict_load(ci / v) for k, v in files.items()}
    cons["js"] = {"tests": 46, "pass": 46, "fail": 0, "skipped": 0, "todo": 0, "cancelled": 0, "head": head, "os": os_name, "github_run": "38173786554"}
    ev = acc.Evaluation()
    acc._check_constituents(ev, f"real {os_name}", {"os": os_name, "constituents": cons}, manifest, inv4, gate, head, 38173786554)
    bad = copy.deepcopy(cons); bad["http"]["checks"][0] = copy.deepcopy(bad["http"]["checks"][1])
    ev2 = acc.Evaluation()
    acc._check_constituents(ev2, f"real {os_name} (one HTTP check duplicated)", {"os": os_name, "constituents": bad}, manifest, inv4, gate, head, 38173786554)
    out["real_producer"][os_name] = {"problems": ev.problems, "negative_control": ev2.problems}
json.dump(out, open(sys.argv[1], "w"), indent=1)
for r in out["cli"]: print(r["mode"], r["envelope"], r["exit"], r["verdict"], r["first_problems"][:1])
print(json.dumps(out["real_producer"], indent=1)[:1500])
