"""Offline review. Does not read an account, authorize a turn, start Codex, or connect to Maya."""
from pathlib import Path
import json
import lzma
import os
import sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
os.environ.setdefault("LOCALAPPDATA",str(root))
from route import O, E, require
from pilot import frozen
PLAN=root/"block-01-r3.json"


def verify():
    d=root/"r3"
    for line in (d/"SHA256SUMS").read_text().splitlines():
        pin,name=line.split("  ",1)
        require(O.sha(d/name)==pin,name)
    plan=O.load(PLAN)
    r=O.load(d/"summary.json")
    q=O.load(d/"qualification.json")
    require(r["plan"]==q["plan_sha256"]==O.sha(PLAN)=="da4d151e95160618868368ede00aae332fa20d6f4fab8c7cef97b1b6b6f9a676","PLAN")
    require(frozen()["status"]=="OFFLINE_ONLY","UNAPPROVED")
    for name,pin in plan["files"].items():
        if name!="pilot.py":
            require(O.sha(root/name)==pin,"UNCHANGED "+name)
    # The exact running pilot.py is preserved at the immutable commit in summary.json.
    require(len(q["records"])==9 and all(rec["model_turns"]==rec["exit"]==0 and rec["chatgpt"]
            and rec["ordinary_usage"] and not rec["extra_credits"] and rec["catalog_sha256"]==row["dynamic_sha256"]
            for rec,row in zip(q["records"],plan["rows"],strict=True)), "QUALIFICATION")
    shots=json.loads(lzma.decompress((d/"snapshots.json.xz").read_bytes()))
    require(0<len(r["attempts"])<=9 and r["turns"]==sum(a["turns"] for a in r["attempts"]),"COUNT")
    for i,a in enumerate(r["attempts"]):
        row=plan["rows"][i]
        require(a["ordinal"]==i and a["case"]==row["case"] and a["arm"]==row["arm"],"ORDER")
        attempt=O.load(d/f"{i}-attempt.json")
        metrics=attempt["metrics"]
        require(metrics.get("turns_sent",0)==a["turns"]<=1 and metrics.get("tokens")==a["tokens"]
                and metrics.get("elapsed_ms")==a["turn_ms"] and len(metrics.get("tools",[]))==a["attempted"]<=11,"METRICS")
        trace=O.load(d/f"{i}-trace.json")
        sends=[e for e in trace if e["event"]=="tool_send"]
        require([e["tool"] for e in sends]==a["tools"],"DISPATCH")
        closure=O.load(d/f"{i}-closure.json")
        require(closure["owner"]["stop"]=="DONE" and closure["grant_absent"] and closure["exit"]==0
                and closure["wall"]["wall_ms"]==a["wall_ms"]
                and all(closure["launch"][k] for k in ("child_gone","peers_preserved","peer_listeners_preserved","pins_preserved"))
                and closure["ui"]["initial"]==closure["ui"]["final"],"CLOSURE")
        if not (d/f"{i}-run.json").exists():
            require(a["outcome"]=="HOLD" and a["quality"] is None and shots[str(i)][0]==shots[str(i)][1]==shots[str(i)][2],"HOLD")
            require(closure["ui"]["native_calls"]==["scene.inspect"]*6 and "grant-assembly" not in closure["owner"],"READ")
            queries=O.load(d/f"{i}-queries.json")
            records={e["call"]:e for e in O.load(d/f"{i}-intents.json")}
            results={e["request_id"]:e["result"] for e in trace if e["event"]=="tool_result"}
            for t in metrics["tools"]:
                intent=records[t["call_sha256"]]
                if t["dispatched"]:
                    rid=intent["generated"]
                    require(t["arguments_sha256"]==O.digest(queries[rid]) and
                            t["response_sha256"]==O.digest(results[rid]),"BINDING")
                else:
                    receipt=O.load(d/"rejection.json")
                    require(not intent["accepted"] and receipt["intent"]==O.digest(intent)
                            and t["response_sha256"]==O.digest(receipt["value"])
                            and receipt["value"]["dispatched"] is False,"REJECTION")
            try:
                E.read_evidence(trace,row["arm"])
            except KeyError as err:
                require(err.args==("section",),"CAUSE")
            else:
                raise ValueError("EXPECTED_ARCHIVED_FAILURE")
            require(i==len(r["attempts"])-1 and r["status"]=="HOLD","INCOMPLETE")
            continue
        run=O.load(d/f"{i}-run.json")
        require(all(run[k]==v for k,v in row.items()) and run["metrics"]==metrics,"BINDING")
        result=E.assess(row["case"],row["arm"],run["answer"],run["ack"],trace,shots[str(i)],run["native_calls"])
        require(all(run[k]==v for k,v in result.items()) and a["outcome"]==result["outcome"],"ASSESS")
        require(a["closed"] and a["scene_restored"] and run["fixture_digest"]==plan["fixture"]
                and run["start_digest"]==plan["start"],"PRESERVATION")
        if row["case"]=="S08" and row["arm"]=="A" and result["outcome"]=="COMPLETED":
            commit=O.load(d/f"{i}-commit.json")["result"]
            require(commit["state"]=="COMPLETED" and commit["request_id"]==run["ack"]["id"],"DIRECT")
        print(row["case"],row["arm"],result["outcome"],a["attempted"],a["tools"])
    if len(r["attempts"])>3:
        require(O.load(d/"s01-gate.json")["passed"] and
                [a["outcome"] for a in r["attempts"][:3]]==["COMPLETED","UNSUPPORTED","COMPLETED"],"GATE")
    if r["status"]=="PASS":
        require(len(r["attempts"])==r["turns"]==9 and all(a["outcome"]==("UNSUPPORTED" if i==1 else "COMPLETED")
                for i,a in enumerate(r["attempts"])),"FULL_BLOCK")
    print("Archive consistent",r["status"],r["turns"])


if __name__=="__main__":
    verify()
