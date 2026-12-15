"""Prepare and verify the first block. Execution is a separate explicit owner action."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from route import C,E,O,PC,PIN,HERE,WORK,FROZEN,Server,card,require,LIMIT,WALL,POLICY
from fixture import Fixture, RESULTS, ROUTE, SOURCE, folder, setup, launch_private
from turn import run_turn
from scoring_r3 import keep_answer, prepare
from agent_r3 import Interface,catalog,INSTRUCTIONS
import time,json

PLAN=HERE/"poststop-offline.json"
ITEMS=list(E.schedule(1))
LEASE=WORK/"approved-block-01-r3.lease"


def describe():
    previous=O.load(FROZEN/"evidence/summary.json")["runs"]["s03-b1-final"]
    files={n:O.sha(HERE/n) for n in ("pilot.py","route.py","fixture.py","turn.py","probe_hook.py","agent_r3.py","protocol-r3.json","scoring_r3.py")}
    for n,v in SOURCE["files"].items():
        require(O.sha(PC.REPO/n)==v,"B1_DRIFT")
    settings=dict(model=C.MODEL,effort=C.EFFORT,provider="openai",auth="chatgpt",tier="default",
                  ephemeral=True,fallback=False,tool_limit=LIMIT,model_turns_per_run=1,
                  turn_seconds=WALL,policy=POLICY,protocol=O.sha(HERE/'protocol-r3.json'),instructions=O.digest(INSTRUCTIONS))
    pins={}
    rows=[]
    for arm in E.ARMS:
        catalogs={case:O.digest(catalog(C.dynamic_catalog(card(arm,case)))) for case in O.CASES}
        pins[arm]=dict(client=PIN,driver=O.digest(files),oracle=O.sha(FROZEN/"oracle.py"),
                       runtime=SOURCE["arms"][arm]["runtime"],catalog=O.digest(catalogs),settings=O.digest(settings))
    for ordinal,(pair,case,arm) in enumerate(ITEMS):
        tools=catalog(C.dynamic_catalog(card(arm,case)))
        rows.append(dict(ordinal=ordinal,pair_id=pair,arm=arm,case=case,
            run_id=f"{ROUTE}/{pair}/{arm}",route=ROUTE,mode="agent",model=C.MODEL,
            pins=pins[arm],protocol_sha256=O.sha(FROZEN/"protocol.json"),prompt_sha256=O.digest(E.PROMPTS[case]),
            tools=[t["name"] for t in tools],dynamic_sha256=O.digest(tools)))
    return dict(status="OFFLINE_ONLY",version="agent-interface-r3-poststop",scope="one disposable block only",candidate="dde26cd84dc31a535a82727d2ce2c66d29330e1d",
                settings=settings,pins=pins,files=files,observer=SOURCE["original_hook"],source_pins=O.sha(FROZEN/"evidence/pins.json"),
                fixture=previous["fixture"],start=previous["initial"],rows=rows)


def frozen():
    plan=O.load(PLAN)
    require(plan==describe() and O.sha(PC.HOOK)==plan["observer"],"BLOCK_DRIFT")
    return plan


def qualify(plan):
    records=[]
    for index,row in enumerate(plan["rows"]):
        # No tools invoked. Includes grant-independent inspection of both source closures.
        subprocess.run([sys.executable,"-I","-B","-c",
            "import sys; sys.path.insert(0,sys.argv[1]); import pilot; pilot.setup(sys.argv[2])",
            str(HERE),row["arm"]],check=True,timeout=30)
        info=dict(ordinal=index,arm=row["arm"],case=row["case"],model_turns=0)
        server=Server()
        try:
            params=server.start(card(row["arm"],row["case"]),info,row["dynamic_sha256"])
            require(info["dynamic_tools"]==row["tools"],"TOOLS")
            server.rpc("thread/unsubscribe",dict(threadId=params["threadId"]))
        finally:
            info["exit"]=server.close()
        require(info["exit"]==0,"SHUTDOWN")
        records.append(info)
        print(index,row["case"],row["arm"],"NO_TURN_PASS",len(row["tools"]),flush=True)
    PC.save(WORK/("qualification-"+O.sha(PLAN)[:12]+".json"),dict(plan_sha256=O.sha(PLAN),records=records))


def require_lease(index):
    require(O.load(PLAN)["status"]!="OFFLINE_ONLY","OFFLINE_ONLY")
    require(0<=index<9 and O.load(LEASE)==dict(plan=O.sha(PLAN),scope="disposable-nine"),"NO_APPROVAL")
    require(index<3 or O.load(WORK/"s01-gate.json")==dict(plan=O.sha(PLAN),passed=True,hashes=O.load(WORK/"hashes-through-2.json")),"S01_GATE")
    return folder(index)


def run_one(index,plan):
    host=require_lease(index)
    row=plan["rows"][index]
    log=host.parent/(row["arm"]+"-attempt.json")
    host.parent.mkdir(parents=True,exist_ok=True)
    require(not log.exists() and not host.exists(),"NO_RETRY")
    attempt=dict(ordinal=index,status="HOLD",metrics={},session={})
    fixture=Fixture(index,plan)
    server=Server()
    try:
        params=server.start(fixture,attempt["session"],row["dynamic_sha256"])
        require(attempt["session"]["dynamic_tools"]==row["tools"],"TOOLS")
        try:
            fixture.open()
            tools=catalog(C.dynamic_catalog(fixture))
            require(O.digest(tools)==row["dynamic_sha256"],"INTERFACE_DRIFT")
            def adapt(thread,turn):
                return Interface(host,thread,turn,tools,fixture)
            answer=run_turn(server,params,set(row["tools"]),fixture.dispatch,attempt["metrics"],adapter=adapt)
            keep_answer(host,answer)
        finally:
            calls=fixture.close()
        fixture.trace=prepare(host,fixture.trace,attempt["metrics"])
        obs=[O.load(host/n) for n in E.FILES[2:5]]
        result=E.assess(row["case"],row["arm"],answer,fixture.ack,fixture.trace,obs,calls)
        fixture.event("oracle","run_final",outcome=result["outcome"])
        record=dict(row,answer=answer,ack=fixture.ack,tokens=attempt["metrics"]["tokens"],
                    fixture_digest=O.digest(O.closure(host)),start_digest=O.start_digest(obs[0],host),
                    metrics=attempt["metrics"],native_calls=calls,**result)
        PC.save(host/"run.json",record)
        attempt["status"]=result["outcome"]
        expected="UNSUPPORTED" if (fixture.case,fixture.arm)==("S01","B0") else "COMPLETED"
        require(result["outcome"]==expected,"PILOT_HOLD")
    except Exception as exc:
        attempt["error"]=str(exc)[:80] if type(exc) is ValueError else type(exc).__name__
        raise
    finally:
        attempt["exit"]=server.close()
        PC.save(log,attempt)
        if host.is_dir():
            with (host/"trace.jsonl").open("xb") as fp:
                for event in fixture.trace:
                    fp.write((O.canonical(event)+"\n").encode())
    require(attempt["exit"]==0,"CLIENT_EXIT")


def check_run(plan,index):
    host=folder(index)
    expected=plan["rows"][index]
    run=O.load(host/"run.json")
    attempt=O.load(host.parent/(expected["arm"]+"-attempt.json"))
    ui=O.load(host/"ui-result.json")
    launch=O.load(host/"launch.json")
    trace=[json.loads(x) for x in (host/"trace.jsonl").read_bytes().splitlines()]
    metrics=attempt["metrics"]
    session=attempt["session"]
    require(all(run[k]==v for k,v in expected.items()) and
            attempt["exit"]==0 and session["ordinary_usage"] and session["chatgpt"] and
            not session["extra_credits"] and session["catalog_sha256"]==expected["dynamic_sha256"]
            and metrics==run["metrics"] and metrics["turns_sent"]==1
            and 0<len(metrics["tools"])<=LIMIT and metrics["elapsed_ms"]<=WALL*1000
            and metrics["tokens"]["total"]==metrics["tokens"]["input"]+metrics["tokens"]["output"],"METHOD")
    require(launch["status"]==ui["status"]=="PASS" and ui["initial"]==ui["final"] and
            all(launch[k] for k in ("child_gone","peers_preserved","peer_listeners_preserved","pins_preserved"))
            and not (host/"codex-grant.private").exists() and any(O.load(f)["action"]=="stop" and
            O.load(f.with_suffix(".json"))["state"]=="DONE" for f in host.glob("owner-*.claimed")),"CLOSURE")
    obs=[O.load(host/n) for n in E.FILES[2:5]]
    require(plan["fixture"]==O.digest(O.closure(host)) and plan["start"]==O.start_digest(obs[0],host)
            and SOURCE["arms"][expected["arm"]]["manifest"]==O.load(host/"installer.json")["reactivated"]["active"]["manifest"],"PAIR")
    calls=[e["tool"] for e in trace if e["event"]=="tool_send"]
    require(calls==[x["name"] for x in metrics["tools"] if x["dispatched"]],"TRACE_DISPATCH")
    for x in metrics["tools"]:
        path=host/"r3-intents"/x["call_sha256"]
        entry=O.load(path.with_suffix(".json"))
        receipt=O.load(path.with_suffix(".receipt"))
        require(entry["call"]==x["call_sha256"] and entry["tool"]==x["name"] and
                O.digest(entry)==receipt["intent"] and O.digest(receipt["value"])==x["response_sha256"],"BOUND_CALL")
    result=E.assess(expected["case"],expected["arm"],run["answer"],run["ack"],trace,obs,ui["native_calls"])
    target="UNSUPPORTED" if index==1 else "COMPLETED"
    require(result["outcome"]==attempt["status"]==run["outcome"]==target and result["oracle"]==run["oracle"],"QUALITY")
    if index<3:
        require(obs[0]==obs[1]==obs[2] and all(n=="scene.inspect" for n in ui["native_calls"]),"READ_ONLY")


def run_block(plan,approval):
    require(approval==O.sha(PLAN) and not RESULTS.exists(),"APPROVAL_OR_REPEAT")
    require(plan["status"]!="OFFLINE_ONLY","OFFLINE_ONLY")
    q=O.load(WORK/("qualification-"+O.sha(PLAN)[:12]+".json"))
    require(q["plan_sha256"]==approval and len(q["records"])==9 and
            all(r["exit"]==0 and r["catalog_sha256"]==row["dynamic_sha256"] and r["model_turns"]==0
                for r,row in zip(q["records"],plan["rows"])),"NO_QUALIFICATION")
    require(O.load(WORK/"mock-receipt.json")["status"]=="PASS","MOCK")
    for name in ("probe-undo-01","probe-plan-01"):
        probe=O.load(WORK/name/"probe.json")
        require(probe["status"]=="PASS" and all(probe["checks"].values())
                and probe["runtime"]==plan["pins"]["B1"]["runtime"],"PROBE")
    require(O.load(WORK/"independent-review.json")==dict(plan=approval,decision="PASS"),"REVIEW")
    require(shutil.disk_usage(WORK).free>43*1024**3,"STORAGE")
    PC.save(LEASE,dict(plan=approval,scope="disposable-nine"))
    manifest={}
    for index,row in enumerate(plan["rows"]):
        if index==3:
            for n in range(3):
                check_run(plan,n)
            PC.save(WORK/"s01-gate.json",dict(plan=approval,passed=True,hashes=manifest))
        print(index,row["case"],row["arm"],"START",flush=True)
        start=time.monotonic()
        rc=subprocess.run([sys.executable,"-I","-B",str(Path(__file__).resolve()),"--one",str(index)]).returncode
        PC.save(WORK/f"elapsed-{index}.json",dict(ordinal=index,exit=rc,wall_ms=round(1000*(time.monotonic()-start))))
        require(rc==0,"RUN_HOLD")
        check_run(plan,index)
        print(index,"CHECKED",flush=True)
        for name in E.FILES+(("commit.json",) if (row["case"],row["arm"])==("S08","A") else ()):
            manifest[f"{row['pair_id']}/{row['arm']}/{name}"]=O.sha(folder(index)/name)
        PC.save(WORK/f"hashes-through-{index}.json",manifest)
    results=E.block(RESULTS,ROUTE,plan["pins"],manifest)
    PC.save(WORK/"block-01-result.json",dict(plan=approval,observations=results,review="HOLD"))


if __name__=="__main__":
    for key in ("OPENAI_API_KEY","CODEX_API_KEY"):
        os.environ.pop(key,None)
    os.environ["TEMP"]=os.environ["TMP"]=str(WORK/"temp")
    parser=argparse.ArgumentParser()
    action=parser.add_mutually_exclusive_group()
    action.add_argument("--qualify",action="store_true")
    action.add_argument("--approved-disposable-nine",metavar="OWNER_APPROVED_PLAN_SHA256")
    action.add_argument("--one",type=int,help=argparse.SUPPRESS)
    action.add_argument("--host",type=int,help=argparse.SUPPRESS)
    args=parser.parse_args()
    plan=frozen()
    require(not any([args.qualify,args.host is not None,args.one is not None,args.approved_disposable_nine]),"OFFLINE_ONLY")
    if args.qualify:
        qualify(plan)
    elif args.host is not None:
        host=require_lease(args.host)
        arm=ITEMS[args.host][2]
        require(not host.exists(),"REPEAT")
        sys.exit(launch_private(host,arm,plan["pins"][arm]["runtime"]))
    elif args.one is not None:
        run_one(args.one,plan)
    elif args.approved_disposable_nine:
        run_block(plan,args.approved_disposable_nine)
    else:
        print("HOLD",O.sha(PLAN),len(plan["rows"]),"scheduled, no turns submitted")
