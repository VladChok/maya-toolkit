"""Reproduce C4-I0.1-A1-01..04 against the unchanged I0.1 source (a326959). Synthetic only."""
import hashlib, io, json, pathlib, runpy, subprocess, sys, tempfile, zipfile
root = pathlib.Path.cwd()
p = runpy.run_path(str(root / "tests/test_toolvault_c4_acceptance_policy.py"))
sha = "a32695948a2064a62e28dd96bc8469191d636eff"
out = []
def run(records, synthetic):
    with tempfile.TemporaryDirectory() as tmp:
        d = pathlib.Path(tmp); paths = []
        for n, r in enumerate(records):
            f = d / f"r{n}.json"; f.write_bytes(p["record_bytes"](r)); paths.append(str(f))
        (d / "att.json").write_text(json.dumps(p["attestation"](records, synthetic=synthetic, sha=sha)))
        proc = subprocess.run([sys.executable, "-B", str(root / "tools/ci/toolvault_c4_acceptance.py"), "--expected-sha", sha,
                               "--attestation", str(d / "att.json"), "--out", str(d / "o.json"), *paths], capture_output=True, text=True)
        res = json.loads((d / "o.json").read_bytes())
        return proc.returncode, res["verdict"], res["problems"][:3]
def mut(mode):
    rs = p["synthetic_records"](sha=sha)
    if mode == "all-null":
        for r in rs:
            if r["suite"] == "fast": r["constituents"] = {k: None for k in r["constituents"]}
    elif mode.startswith("win-null-"):
        p["find"](rs, "fast", "windows")["constituents"][mode[9:]] = None
    elif mode == "fixtures-unrelated":
        p["find"](rs, "fast", "windows")["constituents"]["fixtures"]["files"] = {k: {"worktree_sha256": "x", "blob_sha256": "x"} for k in ("unrelated-A", "unrelated-B")}
    elif mode == "http-24-copies":
        p["find"](rs, "fast", "linux")["constituents"]["http"]["checks"] = [{"name": "same-one-check", "ok": True}] * 24
    elif mode == "d02-no-input-identities":
        pass   # the pinned v2 D02 contract has no source/operation/observation classes at all
    return rs
for mode in ("baseline", "all-null", "win-null-suite", "win-null-fixtures", "win-null-http", "win-null-js", "win-null-windows_only",
             "fixtures-unrelated", "http-24-copies", "d02-no-input-identities"):
    for synthetic in (True, False):
        code, verdict, probs = run(mut(mode), synthetic)
        out.append({"finding": {"all-null": "01", "fixtures-unrelated": "02", "http-24-copies": "02",
                                "d02-no-input-identities": "03"}.get(mode, "01" if mode.startswith("win-null") else "-"),
                    "mode": mode, "attestation": "synthetic" if synthetic else "claimed-external", "exit": code, "verdict": verdict, "problems": probs})
m = json.loads((root / "tools/ci/toolvault_c4_manifest.v2.json").read_text())
d02 = next(c for s in m["scenarios"] for c in s["subcases"] if c["id"] == "D02-ALL")["privacy"]
out.append({"finding": "03", "mode": "D02-ALL v2 privacy spec", "dynamic_sentinels": d02["dynamic_sentinels"], "hidden_fields": d02["hidden_fields"],
            "missing_classes": [c for c in ("source_id", "operation_id", "observation_id") if not any(c in x for x in d02["dynamic_sentinels"] + d02["hidden_fields"])]})
sys.path.insert(0, "tests")
import toolvault_c4_support as S
sc = S.CanaryScanner(dict(S.HIDDEN_CANARIES), dict(S.PUBLIC_CONTROLS))
for n in d02["dynamic_sentinels"]: sc.add_dynamic(n, f"c4r-{n}")
sc.self_control()
for surf in d02["surfaces"]:
    sc.scan(surf, json.dumps({"source_id": "fixture-source", "operation_id": "op-a", "observation_id": "obs-file", "x": "c4p-public-name"}))
rep = sc.report({k: 1 for k in S.HIDDEN_CANARIES} | {k: 1 for k in S.NUMERIC_FIELDS}, d02["surfaces"])
out.append({"finding": "03", "mode": "pure scanner: batch source/operation/observation IDs on all 10 D02 surfaces", "verdict": rep["verdict"], "hits": rep["hits"], "problems": rep["problems"]})
# 04: circular digest
rec = p["synthetic_records"](sha=sha)[0]
tries = []
for i in range(3):
    raw = p["record_bytes"](rec)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z: z.writestr("c4-evidence.json", raw)
    zsha = hashlib.sha256(buf.getvalue()).hexdigest()
    tries.append({"embedded": rec["provenance"]["artifact_digest"], "zip_sha256": "sha256:" + zsha, "equal": rec["provenance"]["artifact_digest"] == "sha256:" + zsha})
    rec["provenance"]["artifact_digest"] = "sha256:" + zsha     # 'fix' it: changes the bytes, so the ZIP digest moves again
out.append({"finding": "04", "mode": "embed ZIP digest into the record it contains (3 rounds)", "rounds": tries})
json.dump(out, open(sys.argv[1], "w"), indent=1)
for o in out: print(json.dumps(o)[:260])
