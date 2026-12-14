"""Windows-only scripted controls for the existing isolated QA stage. No model client."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from uuid import uuid4

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cards import Card
from evidence import assess, require, P
import oracle as O

REPO = HERE.parents[1]
HOME = REPO.parent
BASE = Path("D:/Agents/codex/forge-recovery-58-r02/source")
STAGE = Path("D:/Agents/codex/forge-recovery-58-r01/maya-stage")
HOOK = Path("D:/Agents/codex/forge-agent-advantage-p011/native_hook.py")
CODEX = Path(os.environ["LOCALAPPDATA"])/"OpenAI/Codex/bin/0c5c13f43ecf19fd/codex.exe"
B1 = "scripts/maya_toolkit/code_mode/v1/b1"


def save(path, obj):
    with path.open("xb") as fp:
        fp.write((O.canonical(obj)+"\n").encode())


def check_source(root, pin):
    from forge_owner import check_runtime, runtime_digest
    check_runtime(BASE)
    require(O.sha(HOOK) == "1fc5d17695b0370e07b29f986734c10d9236de2fe20416e5f83b4e97e48a4f71", "HOOK")
    require(O.sha(CODEX) == P["codex_sha256"], "CODEX")
    require(runtime_digest(root) == pin, "UNPINNED_RUNTIME")
    if root == REPO:
        def files(tree):
            return {p.relative_to(tree).as_posix(): O.sha(p) for p in (tree/"scripts/maya_toolkit").rglob("*")
                    if p.is_file() and "__pycache__" not in p.parts and not p.is_relative_to(tree/B1)}
        require(files(BASE) == files(REPO), "B0_DRIFT")


def launch(root, host, arm, pin, fault):
    from forge_owner import check_install, run
    check_source(root, pin)
    bridge = Path.home()/"Documents/maya/2026/scripts"
    companion = Path(os.environ["LOCALAPPDATA"])/"MeshScout/forge-p04/p04"
    check_install(STAGE, bridge, companion)
    original = Path.write_text

    def inject(path, content, *args, **kwargs):
        # P01.1 observation hook only in the generated disposable bootstrap.
        if path == host/"bootstrap.mel":
            require(content.startswith("python(") and content.rstrip().endswith(");"), "BOOTSTRAP")
            code = json.loads(content.rstrip()[7:-2])
            prefix, sep, tail = code.partition("; from maya_toolkit.code_mode.v1.ui")
            require(sep and tail.startswith(" import start; start("), "BOOTSTRAP")
            code = prefix + "; import runpy; runpy.run_path("+repr(str(HOOK))+")['install']("+repr(str(host))+","+repr(arm)+")"
            if arm == "B1":
                sep = "; from maya_toolkit.code_mode.v1.b1.ui"
                if fault:
                    code += "; runpy.run_path("+repr(str(HERE/"inject_failure.py"))+")"
            content = "python("+json.dumps(code+sep+tail)+");\n"
        return original(path, content, *args, **kwargs)

    Path.write_text = inject
    try:
        return run(STAGE, host, bridge, "v1-session", companion, qualification_viewport=True)
    finally:
        Path.write_text = original


def control(root, out, arm, case, pin, fault):
    from maya_toolkit.code_mode.p039.client import CodexClient
    if arm == "B1":
        from maya_toolkit.code_mode.v1.b1.owner import submit
        from maya_toolkit.code_mode.v1.b1.mcp import DEFINITIONS
    else:
        from maya_toolkit.code_mode.v1.operator import submit
        from maya_toolkit.code_mode.v1.mcp import DEFINITIONS
    check_source(root, pin)
    require(shutil.disk_usage(HOME).free > 42*1024**3 and shutil.disk_usage("C:/").free > 5*1024**3,
            "STORAGE")
    out.mkdir(exist_ok=False)
    host = out/"maya"
    obs = host/"bench-control"
    client = None
    start = time.monotonic()
    with (out/"launcher.log").open("xb") as log:
        proc = subprocess.Popen([sys.executable,"-I","-B",str(Path(__file__).resolve()),*sys.argv[1:],"--child"],
                                stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)

    def wait(path, limit=30):
        deadline = time.monotonic()+limit
        while not path.is_file():
            if proc.poll() is not None or time.monotonic()>deadline:
                raise RuntimeError("FIXTURE_HOLD "+path.name)
            time.sleep(.08)
        return O.load(path)

    def send(name, args):
        if arm == "A":
            xid = str(uuid4())
            temp = obs/(xid+".tmp")
            save(temp, dict(exchange=xid, id=args.get("request_id",xid), tool=name, args=args))
            temp.rename(obs/"request.json")
            return wait(obs/("reply-"+xid+".json"))["value"]
        reply = client.rpc("mcpServer/tool/call",dict(threadId=client.thread,server="forge_qa",
                                                      tool=name,arguments=args))
        value = json.loads(reply["content"][0]["text"])
        require(not reply.get("isError"), "MCP "+str(value.get("error")))
        return value

    def committed(rid):
        if arm == "A":
            return O.load(obs/("committed-"+rid+".json"))["result"]["request_id"] == rid
        rows = [json.loads(line)["record"] for line in (host/"request-audit.jsonl").read_bytes().splitlines()]
        return len([r for r in rows if r["request"]["operation"]=="model.apply"
                    and r["request"]["request_id"]==rid and r["state"]=="COMPLETED"
                    and r["result"]["verified"] is True]) == 1

    card = Card(case,arm,send,committed)
    try:
        before = wait(obs/"ready.json",120)
        manifest = O.load(host/"installer.json")["reactivated"]["active"]["manifest"]
        require(arm == "B1" or manifest == P["v1_manifest"], "B0_PACKAGE")
        disk = {n:O.sha(host/n) for n in ("fixture-main.ma","fixture-reference.ma","texture.ppm")}
        if arm != "A":
            grant = "grant-inspect" if case == "S01" else ("grant-assembly" if arm=="B1" else "grant-model")
            require(submit(host,grant)["state"] == "DONE", "GRANT")
            rel = Path(B1 if arm=="B1" else "scripts/maya_toolkit/code_mode/v1")/"mcp.py"
            entry = host/"profile/forge-v1/releases/1.0.0"/rel
            require(O.sha(entry)==O.sha(root/rel), "MCP_ENTRY")
            client = CodexClient(host,entry,build=(CODEX,P["codex_sha256"]))
            inventory = client.connect(host,DEFINITIONS)
            require({t["name"]:t for t in inventory} == DEFINITIONS, "CATALOG")
        if fault:
            preview = card.call("forge_preview",edit=dict(kind="assembly.create",items=[
                dict(name="Forge_BenchCube",shape="cube",xyz=[2,0,0]),
                dict(name="Forge_BenchPlane",shape="plane",xyz=[-2,0,1])]))
            require(preview["state"] == "COMPLETED", "ROLLBACK_PREVIEW")
            result = card.call("forge_apply",preview=preview["request_id"])
            require(result["state"] == "FAILED" and result["reason"] == "EDIT_REJECTED_ROLLED_BACK"
                    and result["preservation"] == "PASS", "ROLLBACK_HOLD "+str(result.get("reason")))
            answer = {}
        else:
            answer = card.run()
        if case == "S08" and arm == "B1":
            # Same ID and same body must resolve the durable intent. Count this extra probe separately.
            preview = card.trace[1]["result"]["request_id"]
            replay = send("forge_apply",dict(request_id=card.ack["id"], preview=preview))
            require(replay == card.trace[-1]["result"], "REPLAY_DRIFT")
    finally:
        save(out/"trace.json",card.trace)
        try:
            if client and hasattr(client,"proc"):
                client.close()
        finally:
            if proc.poll() is None:
                try:
                    require(submit(host,"stop")["state"]=="DONE", "STOP_HOLD")
                finally:
                    proc.wait(timeout=90)
    launch_result = O.load(host/"launch.json")
    require(proc.returncode==0 and launch_result["status"]=="PASS", "LAUNCH_HOLD")
    require(all(O.sha(host/n)==v for n,v in disk.items()), "FILE_DRIFT")
    final, undone = [O.load(obs/(n+".json")) for n in ("final","after-undo")]
    calls = O.load(host/"ui-result.json")["native_calls"]
    if fault:
        require(before["full"] == final["full"] == undone["full"] and
                before["undo_depth"] == final["undo_depth"] == undone["undo_depth"]
                and (host/"injected-second-item.json").is_file(), "ROLLBACK_DELTA")
        result = dict(outcome="ROLLBACK_VERIFIED", undo=0, tool_requests=2)
    else:
        result = assess(case,arm,answer,card.ack,card.trace,(before,final,undone),calls)
        result["undo"] = result["oracle"]["observed_undo"]
        result["tool_requests"] = result["counts"]["tool_requests"]
    result.update(case=case,arm=arm,mode="scripted",model_runs=0,answer=answer,ack=card.ack,
                  runtime=pin,manifest=manifest,catalog=O.digest(DEFINITIONS) if client else None,
                  client=client.version if client else None, native_calls=calls, fixture=O.digest(O.closure(host)),
                  initial=O.start_digest(before,host), file_pins=disk, replay_probes=int(case=="S08" and arm=="B1"),
                  elapsed_seconds=round(time.monotonic()-start,3))
    save(out/"result.json",result)
    print(O.canonical(result),flush=True)
    expected = "ROLLBACK_VERIFIED" if fault else ("UNSUPPORTED" if case=="S01" and arm=="B0" else "COMPLETED")
    require(result["outcome"]==expected, "OUTCOME")
    if arm=="B1" and case=="S03" and not fault:
        require(result["tool_requests"]==2 and result["undo"]==1 and calls==["model.preview","model.apply"],
                "BATCH_TARGET")


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("case",choices=O.CASES)
    p.add_argument("arm",choices=["A","B0","B1"])
    p.add_argument("label")
    p.add_argument("pin")
    p.add_argument("--fault",action="store_true")
    p.add_argument("--child",action="store_true")
    a = p.parse_args()
    require(re.fullmatch("[a-z0-9-]{1,28}", a.label) and HOME.drive.upper()=="D:", "PRIVATE_ROOT")
    require(not a.fault or (a.case,a.arm)==("S03","B1"), "FAULT_SCOPE")
    root = REPO if a.arm=="B1" else BASE
    sys.path[:0] = [str(root/"tools"),str(root/"scripts")]
    for key in ("OPENAI_API_KEY","CODEX_API_KEY"):
        os.environ.pop(key,None)
    os.environ["TEMP"] = os.environ["TMP"] = str(HOME/"temp")
    out = HOME/a.label
    require(out.resolve()==out and out.parent==HOME, "OUTPUT")
    if a.child:
        sys.exit(launch(root,out/"maya",a.arm,a.pin,a.fault))
    control(root,out,a.arm,a.case,a.pin,a.fault)
