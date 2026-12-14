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

PLAN=HERE/"block-01-r2.json"
ITEMS=list(E.schedule(1))
LEASE=WORK/"approved-block-01-r2.lease"


def describe():
    previous=O.load(FROZEN/"evidence/summary.json")["runs"]["s03-b1-final"]
    files={n:O.sha(HERE/n) for n in ("pilot.py","route.py","fixture.py","turn.py","probe_hook.py")}
    for n,v in SOURCE["files"].items():
        require(O.sha(PC.REPO/n)==v,"B1_DRIFT")
    settings=dict(model=C.MODEL,effort=C.EFFORT,provider="openai",auth="chatgpt",tier="default",
                  ephemeral=True,fallback=False,tool_limit=LIMIT,model_turns_per_run=1,
                  turn_seconds=WALL,policy=POLICY)
    pins={}
    rows=[]
    for arm in E.ARMS:
        catalogs={case:O.digest(C.dynamic_catalog(card(arm,case))) for case in O.CASES}
        pins[arm]=dict(client=PIN,driver=O.digest(files),oracle=O.sha(FROZEN/"oracle.py"),
                       runtime=SOURCE["arms"][arm]["runtime"],catalog=O.digest(catalogs),settings=O.digest(settings))
    for ordinal,(pair,case,arm) in enumerate(ITEMS):
        tools=C.dynamic_catalog(card(arm,case))
        rows.append(dict(ordinal=ordinal,pair_id=pair,arm=arm,case=case,
            run_id=f"{ROUTE}/{pair}/{arm}",route=ROUTE,mode="agent",model=C.MODEL,
            pins=pins[arm],protocol_sha256=O.sha(FROZEN/"protocol.json"),prompt_sha256=O.digest(E.PROMPTS[case]),
            tools=[t["name"] for t in tools],dynamic_sha256=O.digest(tools)))
    return dict(status="HOLD_PENDING_OWNER",scope="one disposable block only",candidate="dde26cd84dc31a535a82727d2ce2c66d29330e1d",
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
    require(0<=index<9 and O.load(LEASE)==dict(plan=O.sha(PLAN),scope="disposable-nine"),"NO_APPROVAL")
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
            answer=run_turn(server,params,set(row["tools"]),fixture.dispatch,attempt["metrics"])
        finally:
            calls=fixture.close()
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


def run_block(plan,approval):
    require(approval==O.sha(PLAN) and not RESULTS.exists(),"APPROVAL_OR_REPEAT")
    q=O.load(WORK/("qualification-"+O.sha(PLAN)[:12]+".json"))
    require(q["plan_sha256"]==approval and len(q["records"])==9 and
            all(r["exit"]==0 and r["catalog_sha256"]==row["dynamic_sha256"] and r["model_turns"]==0
                for r,row in zip(q["records"],plan["rows"])),"NO_QUALIFICATION")
    require(O.load(WORK/"mock-receipt.json")["status"]=="PASS","MOCK")
    for name in ("probe-undo-01","probe-plan-01"):
        probe=O.load(WORK/name/"probe.json")
        require(probe["status"]=="PASS" and all(probe["checks"].values())
                and probe["runtime"]==plan["pins"]["B1"]["runtime"],"PROBE")
    require(shutil.disk_usage(WORK).free>43*1024**3,"STORAGE")
    PC.save(LEASE,dict(plan=approval,scope="disposable-nine"))
    manifest={}
    for index,row in enumerate(plan["rows"]):
        subprocess.run([sys.executable,"-I","-B",str(Path(__file__).resolve()),"--one",str(index)],check=True)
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
