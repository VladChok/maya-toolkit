"""Offline verification of the published qualification package. Never opens Maya or Codex."""
import json
import os
import sys
import tarfile
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
os.environ.setdefault("LOCALAPPDATA",str(HERE))  # Path placeholder for the frozen Windows-only launcher import.
REVISION=HERE/"block-01-r2.json"
PLAN=HERE/"block-01.json"
from route import O,require,PIN


def verify():
    root=HERE/"evidence"
    for line in (root/"SHA256SUMS").read_text(encoding="utf8").splitlines():
        digest,name=line.split("  ",1)
        require(O.sha(root/name)==digest,"EVIDENCE "+name)
    plan=frozen_offline()
    mock=O.load(root/"mock-receipt.json")
    m=mock["metrics"]
    require(mock["status"]=="PASS" and mock["proof_matched"] is True and mock["exit"]==0
            and m["turns_sent"]==1 and [t["name"] for t in m["tools"]]==["forge_inspect"]
            and m["usage_updates"]>=1 and m["tokens"]["total"]==m["tokens"]["input"]+m["tokens"]["output"]
            and mock["client"]==PIN and mock["chatgpt"] and not mock["fixture"],"MOCK")
    q=O.load(root/"qualification.json")
    require(q["plan_sha256"]==O.sha(PLAN) and len(q["records"])==len(plan["rows"])==9,"PLAN")
    for row,actual in zip(plan["rows"],q["records"],strict=True):
        require(all(row[k]==actual[k] for k in ("ordinal","arm","case","model"))
                and actual["model_turns"]==actual["enabled_mcp_tools"]==actual["exit"]==actual["history"]==0
                and actual["dynamic_tools"]==row["tools"] and actual["catalog_sha256"]==row["dynamic_sha256"]
                and actual["chatgpt"] and actual["ephemeral"] and actual["sandbox"]=="readOnly"
                and actual["tier"]=="default" and actual["provider"]=="openai" and actual["effort"]=="high",
                "NO_TURN")
    print("Mock proof PASS, 1 turn. Empty-session qualification 9/9. Archived plan only. No block turns in package.")
    with tarfile.open(root/"observations.tar.xz","r:xz") as archive:
        raw={m.name:json.loads(archive.extractfile(m).read()) for m in archive if m.isfile()}
    for label in ("undo","plan","read"):
        def get(key):
            return raw[label+"/"+key+".json"]
        launch,ui=get("launch"),get("ui-result")
        require(launch["status"]==ui["status"]=="PASS" and ui["initial"]==ui["final"]
                and all(launch[k] is True for k in ("pins_preserved","peers_preserved",
                        "peer_listeners_preserved","child_gone")),"HOST")
        before,final,after=(get("bench-control/"+k) for k in ("ready","final","after-undo"))
        require(before["full"]==after["full"] and before["undo_depth"]==after["undo_depth"],"RESTORE")
        if label=="read":
            proof=O.load(root/"read.json")
            require(proof["status"]=="PASS" and proof["model_turns"]==0 and
                    proof["dispatches"]==ui["native_calls"]==["scene.inspect"] and before==final==after
                    and proof["state"]==O.digest(before),"READ")
            continue
        proof=O.load(root/(label+".json"))
        require(proof["status"]=="PASS" and proof["model_runs"]==0 and
                proof["runtime"]==plan["pins"]["B1"]["runtime"] and
                ui["native_calls"]==["model.preview","model.apply"],"PROBE")
        for name,sha in proof["sources"].items():
            require(O.sha(HERE/name)==sha,"SOURCE")
        trace=O.load(root/(label+"-trace.json"))
        preview,apply=[e["result"] for e in trace if e["event"]=="tool_result"]
        if label=="undo":
            pre,post,start,redone,end=[get("probe/"+s) for s in
                ("before","after-rollback","replay-before","replay-redone","replay-undone")]
            name="ForgeB1_"+apply["request_id"]
            require(apply["state"]=="FAILED" and apply["reason"]=="EDIT_REJECTED_ROLLED_BACK"
                    and pre["full"]==post["full"] and post==start==end
                    and all(pre["queue"][k]==post["queue"][k] for k in ("undo_name","undo_depth","undo_empty"))
                    and pre["queue"]["redo_empty"] and not post["queue"]["redo_empty"]
                    and post["queue"]["redo_name"]==redone["queue"]["undo_name"]==name,"ROLLBACK")
            added=sorted(n[0] for n in redone["full"]["nodes"] if n not in pre["full"]["nodes"])
            require(added==["|Forge_BenchCube","|Forge_BenchCube|Forge_BenchCubeShape"]
                    and proof["partial_operation_redoable"] is True,"REDO")
            print("Scene and Undo restored. Redo preservation FAILED. Partial cube replayed and undone.")
        else:
            asset=O.load(HERE.parent/"forge_b1/evidence/modeler-p03.json")
            require(preview["result"]["edit"]==asset["candidate_plan"] and apply["result"]["verified"]
                    and apply["result"]["plan_sha256"]==asset["plan_digest"] and apply["result"]["created"]==4
                    and final["undo_depth"]==before["undo_depth"]+1,"ASSEMBLY")
            for item in asset["candidate_plan"]["items"]:
                require(O.primitive(final["full"],item["name"],6) and
                        any(v["name"]==item["name"] and v["xyz"]==item["xyz"] for v in final["meshes"]),"CUBE")
            for row,saved,response in zip(get("probe/submits"),proof["envelopes"],(preview,apply),strict=True):
                require(row["request_id"]==response["request_id"] and
                        row["received_bytes"]==row["canonical_bytes"]==saved["rebuilt_bytes"]<=1024,"WIRE")
                print(row["operation"],row["received_bytes"],"bytes")
    print("Private read PASS. Pilot HOLD.")


def frozen_offline():
    # The local launcher additionally verifies the external D: observer before native use.
    from pilot import describe
    plan=O.load(PLAN)
    require(O.sha(PLAN)=="dd4c6088910388eb78fb47cd1487e931f2ce170bcda08b08cd9a48fcffefe837","OLD_PLAN_DRIFT")
    revision=O.load(REVISION)
    require(O.sha(REVISION)=="142a314805686a7a900e4d02093a9c772b599fd4b894983167d48209397020bf","R2_DRIFT")
    # Prior zero-turn receipts belong to the original driver only. Only the
    # source hashes and their derived driver fingerprint may differ here.
    import copy
    updated=copy.deepcopy(plan)
    updated["files"]=revision["files"]
    for key in ("A","B0","B1"):
        updated["pins"][key]["driver"]=revision["pins"][key]["driver"]
    for row in updated["rows"]:
        row["pins"]["driver"]=updated["pins"][row["arm"]]["driver"]
    require(updated==revision,"SCOPE_DRIFT")
    return plan


if __name__=="__main__":
    verify()
