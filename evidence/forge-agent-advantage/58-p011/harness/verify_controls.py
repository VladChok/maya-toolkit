"""Recompute all controls from stored raw observations without rewriting them."""
from pathlib import Path
import argparse
import json
import oracle as O

ROOT=Path(__file__).resolve().parent


def row_for(case,label,arm):
    path=ROOT/"runs/scripted"/f"{case}-{label}"/arm
    raw=O.load(path/"run.json")
    host=path/"maya"
    artifacts=host/"bench-control"
    start,final,restored=[O.load(artifacts/(n+".json")) for n in ("ready","final","after-undo")]
    verified=O.oracle(case,start,final,restored,raw["answer"],raw["ack"])
    peer=O.load(host/"launch.json")
    all_files=all(O.sha(host/n)==sha for n,sha in raw["file_pins"].items())
    if not all_files or peer["status"]!="PASS" or not all(peer[k] for k in ("child_gone","pins_preserved","peers_preserved","peer_listeners_preserved")):
        raise ValueError("SOURCE_OR_HOST_PRESERVATION_HOLD")
    events=[json.loads(s) for s in (path/"trace.jsonl").read_text(encoding="utf8").splitlines()]
    if verified["verdict"]!="PASS":
        raise ValueError(f"CONTROL_ORACLE_{case}_{arm}: {verified['checks']}")
    if case=="S08":
        if arm=="A":
            commits=list(artifacts.glob("committed-*.json"))
            if len(commits)!=1 or commits[0].stem.removeprefix("committed-")!=raw["ack"]["id"]:
                raise ValueError("DIRECT_COMMIT_COUNT")
        else:
            calls=O.load(host/"ui-result.json")["native_calls"]
            if calls.count("model.apply")!=1:
                raise ValueError("V1_NATIVE_APPLY_COUNT")
        if sum(e["layer"]=="fault" for e in events)!=1:
            raise ValueError("ACK_INJECTION_COUNT")
    expected="UNSUPPORTED" if arm=="B" and case=="S01" else "COMPLETED"
    if expected=="COMPLETED" and not all(verified["quality"].values()):
        raise ValueError("CONTROL_QUALITY_FAILURE")
    if expected=="UNSUPPORTED" and not verified["semantic_gap"]:
        raise ValueError("COVERAGE_GAP_NOT_RECORDED")
    if verified["observed_undo"] != {("S01","A"):0,("S01","B"):0,("S03","A"):1,
                                     ("S03","B"):4,("S08","A"):1,("S08","B"):1}[case,arm]:
        raise ValueError("CONTROL_UNDO_DEPTH")
    normalized=dict(raw, case=case, arm=arm, outcome=expected,
                    fixture_digest=O.digest(O.closure(host)),start_digest=O.start_digest(start,host),
                    oracle_sha256=O.sha(ROOT/"oracle.py"),oracle=verified,
                    raw_result=str((path/"run.json").relative_to(ROOT)),
                    raw_result_sha256=O.sha(path/"run.json"),
                    raw_outcome=raw["outcome"],evidence_label=label)
    O.validate_record(normalized,events)
    return normalized


def main():
    p=argparse.ArgumentParser()
    for case in O.CASES:
        p.add_argument("--"+case.lower(),default="control-v2" if case=="S01" else "control-v4")
    args=p.parse_args()
    verified=[]
    for case in O.CASES:
        pair=[row_for(case,getattr(args,case.lower()),arm) for arm in ("A","B")]
        O.check_pair(*pair)
        verified.extend(pair)
    O.write(ROOT/"scripted-verification.json",dict(status="PASS",model_runs=0,verified=verified))
    print(O.canonical([dict(case=r["case"],arm=r["arm"],status=r["outcome"],verified=r["oracle"]["verdict"]) for r in verified]))


if __name__=="__main__":
    main()
