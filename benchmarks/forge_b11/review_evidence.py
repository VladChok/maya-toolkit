"""Review the recorded observations without Maya, network access or a model."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def check(ok, label):
    if not ok:
        raise ValueError(label)


def review():
    runs = json.loads((HERE / "evidence.json").read_bytes())
    check([(r["run"], r["status"]) for r in runs] == [
        ("native-01", "HOLD"), ("native-02", "HOLD"), ("native-03", "PASS")], "attempts")
    runtime = json.loads((HERE.parent / "forge_b1/evidence/pins.json").read_bytes())["arms"]["B1"]["runtime"]
    for r in runs:
        check(r["runtime"] == runtime and r["model_runs"] == 0 and r["grant_absent_after_exit"], "scope")
        check(all(r["launch"][k] for k in ("child_gone", "peers_preserved", "peer_listeners_preserved",
                                          "pins_preserved")), "closure")
        check(r["actions"] == ({} if r is runs[0] else {"grant-assembly": "DONE", "stop": "DONE"}), "owner")
    r = runs[-1]
    sources = r["sources_at_start"]
    check(set(sources) == {"__init__.py", "client.py", "forge_b11_plugin.py", "host.py", "native.py",
                           "native_check.py", "native_hook.py", "scenario.py", "transaction.py", "ui.py"}, "files")
    for name, sha in sources.items():
        check(hashlib.sha256((HERE / name).read_bytes()).hexdigest() == sha, name)
    ui = r["ui"]
    check(r["preservation_equal"] and ui["initial"] == ui["final"] and
          ui["preservation"] == ui["status"] == r["launch"]["status"] == "PASS", "preservation")
    check(len(r["checks"]) == 48 and all(v is True for v in r["checks"].values()), "checks")
    check([e["cause"] for e in r["write_exceptions"]] == ["QA_INJECT_SECOND", "ASSEMBLY_TRANSFORM"]
          and all(e["reason"] == "EDIT_REJECTED_ROLLED_BACK" for e in r["write_exceptions"]), "faults")
    rows = r["observations"]
    check([s["step"] for s in rows] == (
        "seed inject_second after_second replay_second inject_verify after_verify replay_verify bare "
        "redo_Y redo_Z undo_Z undo_Y success refusals undo_1 redo_1 undo_2 redo_2 release").split(), "steps")
    start, done = rows[0], rows[12]
    for s in rows[1:8] + [rows[11]]:
        check(all(s[k] == start[k] for k in ("scene_sha256", "history", "modified")), s["step"])
    check([s["sphere_xyz"] for s in rows[8:12]] == [[1,2,0], [1,2,3], [1,2,0], [1,0,0]], "prior redo")
    check([s["history"]["undo_depth"] for s in rows] == [4]*8 + [5,6,5,4,5,5,4,5,4,5,3], "undo")
    check([i for i,s in enumerate(rows) if s["history"]["redo_empty"]] == [9,12,13,15,17], "redo")
    check(len(done["forge_nodes"]) == 4 and len({n[2][0] for n in done["forge_nodes"] if len(n[2]) == 1}) == 4, "identities")
    for i, s in enumerate(rows):
        if i in (12,13,15,17):
            check(all(s[k] == done[k] for k in ("scene_sha256", "history", "forge_nodes")), s["step"])
        else:
            check(not s["forge_nodes"], s["step"])
    for i in (14,16):
        check(rows[i]["scene_sha256"] == start["scene_sha256"], "undo scene")
    print("PASS archived B1.1 evidence: 3 attempts, 10 source pins, 48 checks, 19 final observations")


if __name__ == "__main__":
    review()
