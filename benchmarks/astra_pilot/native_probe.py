"""Two scripted native controls on the disposable B1 Maya. No model turn.

undo  fail before the second item, then record Undo and Redo and replay the own partial chunk
plan  send the four-item modeler-p03 plan through the pinned app-server MCP and measure its envelopes
"""
import argparse
import json
import os
from pathlib import Path
import re
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"forge_b1"))
import private_control as pc
from evidence import measure, require
import oracle as O

PIN = O.load(pc.HERE/"evidence/pins.json")["arms"]["B1"]["runtime"]
SOURCE = O.load(pc.HERE/"evidence/modeler-p03.json")
PLAN = SOURCE["candidate_plan"]
EXPECTED = {i["name"]: (i["xyz"], 6, 8) for i in PLAN["items"]}
SCENARIOS = {"undo": ("S03", True), "plan": ("P03", False)}
O.CASES["P03"] = EXPECTED  # This process only. Card builds its edit from here.


def launch(host, fault):
    """Append the probe to the bootstrap that private_control has already extended with the stock hook."""
    original = Path.write_text

    def add_probe(path, content, *args, **kwargs):
        if path == host/"bootstrap.mel":
            code, sep = json.loads(content.rstrip()[7:-2]), "; from maya_toolkit.code_mode.v1.b1.ui"
            prefix, found, tail = code.partition(sep)
            require(found and repr(str(pc.HOOK)) in prefix, "STOCK_HOOK")
            prefix += "; runpy.run_path("+repr(str(HERE/"probe_hook.py"))+")['install']("+repr(str(host))+")"
            content = "python("+json.dumps(prefix+sep+tail)+");\n"
        return original(path, content, *args, **kwargs)

    with patch.object(Path, "write_text", add_probe):
        return pc.launch(pc.REPO, host, "B1", PIN, fault)


def assess(case, arm, answer, ack, trace, observations, calls):
    """The S03 oracle over the four planned cubes. Its answer check is fixed at two objects, so redo that part."""
    with patch.dict(O.CASES, S03=EXPECTED):
        verdict = O.oracle("S03", *observations, answer, ack)
    verdict["quality"]["objects"] = answer.get("objects") == [
        dict(name=i["name"], xyz=i["xyz"], faces=6) for i in PLAN["items"]]
    return dict(outcome=O.outcome("S03", arm, answer, verdict, {}), oracle=verdict, counts=measure(trace, calls))


def review_undo(probe, rid):
    before, after, replay = [probe(n) for n in ("before", "after-rollback", "replay")]
    chunk = "ForgeB1_"+rid
    undo = ("enabled", "undo_empty", "undo_name", "undo_depth")
    redoable = not after["queue"]["redo_empty"] and after["queue"]["redo_name"] == chunk
    checks = dict(scene_restored=before["full"] == after["full"],
                  undo_restored=all(before["queue"][k] == after["queue"][k] for k in undo),
                  replay_status=replay["status"] == ("REPLAYED" if redoable else "NOT_REDOABLE"))
    added = None
    if replay["status"] == "REPLAYED":
        start, redone, undone = [probe("replay-"+n) for n in ("before", "redone", "undone")]
        added = sorted(r[0] for r in redone["full"]["nodes"] if r not in start["full"]["nodes"])
        checks.update(partial_only=added == ["|Forge_BenchCube", "|Forge_BenchCube|Forge_BenchCubeShape"],
                      own_chunk=redone["queue"]["undo_name"] == chunk
                      and redone["queue"]["undo_depth"] == start["queue"]["undo_depth"]+1,
                      replay_restored=start == undone == after)
    return dict(checks=checks, chunk=chunk, partial_operation_redoable=redoable, replay=replay, replay_added=added,
                queue_before=before["queue"], queue_after=after["queue"],
                redo_changed=any(before["queue"][k] != after["queue"][k] for k in ("redo_empty", "redo_name")),
                full_before=O.digest(before["full"]), full_after=O.digest(after["full"]))


def review_plan(probe, host, trace, result):
    from maya_toolkit.code_mode.p031.reconciliation import canonical
    preview, applied = [e["result"] for e in trace if e["event"] == "tool_result"]
    rows = []
    for row in probe("submits"):
        intent, = (host/"client-intents").glob("*/"+row["request_id"])
        # Third measurement, from the durable intent and a dummy of the enforced ticket length.
        rebuilt = len(canonical(dict(ticket="x"*43, body=O.load(intent))))
        rows.append(dict(row, rebuilt_bytes=rebuilt, spare_bytes=1024-rebuilt))
    ready = O.load(host/"bench-control/ready.json")
    checks = dict(
        no_forge_objects_at_start=not any(m["name"].startswith("Forge_") for m in ready["meshes"]),
        exact_plan=preview["result"]["edit"] == PLAN and applied["result"]["created"] == 4
        and preview["result"]["plan_sha256"] == applied["result"]["plan_sha256"] == SOURCE["plan_digest"],
        requests=[(r["request_id"], r["operation"]) for r in rows] ==
        [(preview["request_id"], "model.preview"), (applied["request_id"], "model.apply")],
        sizes_agree=all(r["received_bytes"] == r["canonical_bytes"] == r["rebuilt_bytes"] for r in rows),
        within_limit=all(r["spare_bytes"] >= 0 for r in rows),
        one_undo=result["undo"] == 1 and result["tool_requests"] == 2
        and result["native_calls"] == ["model.preview", "model.apply"])
    return dict(checks=checks, limit=1024, envelopes=rows, plan_sha256=SOURCE["plan_digest"])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("scenario", choices=SCENARIOS)
    p.add_argument("label", help="new output folder next to the repository")
    p.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    a = p.parse_args()
    out = pc.HOME/a.label
    require(re.fullmatch("[a-z0-9-]{1,28}", a.label) and pc.HOME.drive.upper() == "D:"
            and out.resolve() == out and out.parent == pc.HOME, "OUTPUT")
    sys.path[:0] = [str(pc.REPO/"tools"), str(pc.REPO/"scripts")]
    for key in ("OPENAI_API_KEY", "CODEX_API_KEY"):
        os.environ.pop(key, None)
    os.environ["TEMP"] = os.environ["TMP"] = str(pc.HOME/"temp")
    case, fault = SCENARIOS[a.scenario]
    host = out/"maya"
    if a.child:
        return launch(host, fault)
    pc.__file__ = __file__  # control() starts its launcher child from this path with our arguments.
    if a.scenario == "plan":
        pc.assess = assess
    pc.control(pc.REPO, out, "B1", case, PIN, fault)
    trace, result = O.load(out/"trace.json"), O.load(out/"result.json")

    def probe(name):
        return O.load(host/"probe"/(name+".json"))

    if a.scenario == "undo":
        rid, = [e["request_id"] for e in trace if e["event"] == "tool_send" and e["tool"] == "forge_apply"]
        verdict = review_undo(probe, rid)
    else:
        verdict = review_plan(probe, host, trace, result)
    verdict.update(scenario=a.scenario, status="PASS" if all(verdict["checks"].values()) else "HOLD", model_runs=0,
                   runtime=PIN, client=result["client"], blocked_input=probe("input"),
                   sources={n: O.sha(HERE/n) for n in ("native_probe.py", "probe_hook.py")})
    pc.save(out/"probe.json", verdict)
    print(json.dumps(verdict, indent=2))
    return 0 if verdict["status"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
