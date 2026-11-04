"""Generate new FBXs, then exercise the real MAYA-026 CLI in separate standalone processes."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from maya_toolkit.mirror_texture_transfer.files import sha256


def check(condition,message):
    if not condition:
        raise AssertionError(message)


def run(mayapy,out,profile):
    out.mkdir(parents=True,exist_ok=False)
    models=out/"models"
    env=dict(os.environ,PYTHONPATH=str(ROOT/"scripts"),MAYA_APP_DIR=profile,
             MAYA_SKIP_USERSETUP_PY="1",MAYA_DISABLE_CIP="1",MAYA_DISABLE_CER="1")
    subprocess.run([mayapy,str(ROOT/"tests/general_repair_fixtures.py"),str(models)],env=env,check=True)
    summary={}
    def inspect(asset,tag,expected,*args):
        model=models/(asset+".fbx")
        before=sha256(model)
        dest=out/tag
        result=subprocess.run([mayapy,"-m","maya_toolkit.agent_inspector","--general-repair","--model",str(model),
                               "--output",str(dest),*args],env=env,capture_output=True,text=True,errors="replace")
        report=json.loads((dest/"Agent_Report.json").read_text(encoding="utf-8"))
        check(report["status"]==expected and result.returncode==(2 if expected in {"BLOCKED","CONFIRMATION_REQUIRED"} else 0),
              f"{tag}: {report['status']} {report.get('failure')} {report.get('plan',{}).get('refusals')}")
        check(before==sha256(model) and report["originals_unchanged"],"Original changed")
        if expected!="TECHNICALLY_VERIFIED":
            check(not report["verified_outputs"] and not (dest/"work_products").exists(),"Unexpected output")
        summary[tag]=dict(status=expected,tools=report["plan"]["steps"],original_sha256=before,
                          refusals=report["plan"]["refusals"],uv=report["plan"]["uv_plans"])
        print(tag,expected,flush=True)
        return report

    for name,strategy,expected in [
            ("offset_bracket","bounds-center",["MAYA-027-TRS","MAYA-027-PIVOT","MAYA-027-NAME"]),
            ("raised_cap","bounds-base",["MAYA-027-PIVOT"]),
            ("duplicate_retainers","keep",["MAYA-027-NAME"])]:
        flags=["--pivot-strategy",strategy]
        dry=inspect(name,name+"_dry","DRY_RUN",*flags)
        check(dry["plan"]["steps"]==expected,"Unexpected automatic selection")
        if name=="offset_bracket":
            check(dry["plan"]["operations"][-1]["value"]=="mesh_cube_47_02","Collision not avoided")
            inspect(name,"stale_approval","CONFIRMATION_REQUIRED",*flags,"--apply","--approve-plan","stale")
        result=inspect(name,name,"TECHNICALLY_VERIFIED",*flags,"--apply","--approve-plan",dry["plan"]["id"])
        check(result["plan"]["id"]==dry["plan"]["id"],"Plan changed across processes")
        check(not result["issues_after"],"Unresolved fixture defects")
        path=out/name/"work_products"/"Repaired.mb"
        check(sha256(path)==result["verified_outputs"][path.name],"Repaired file digest mismatch")
        for e in result["actions"]:
            check(e["verification"]=="VERIFIED_THIS_RUN" and all(e["checks"].values()),"Incomplete check")
            check(e["visual_qa"]=="NOT_VERIFIED" and e["before"]["links"]==e["after"]["links"],"Invalid evidence")
            changes=e["changed_components"]
            if e["tool"]=="MAYA-027-TRS":
                check(changes["local_vertices_changed"]>0 and "translate" in changes["attributes"],"Missing bake delta")
            elif e["tool"]=="MAYA-027-NAME":
                check(changes["renamed"] and not changes["local_vertices_changed"],"Invalid rename delta")
            else:
                check("rotatePivot" in changes["attributes"] and not changes["local_vertices_changed"],"Invalid pivot delta")
        summary[name]["actions"]=result["actions"]
        summary[name]["copy_sha256"]=sha256(path)
        summary[name]["max_reopened_world_component_error"]=result["max_reopened_world_component_error"]
    for name,reason in [("animated_plate","ANIMATION_OR_RIG_IN_SCENE"),("skinned_plate","ANIMATION_OR_RIG_IN_SCENE"),
                        ("nonuniform_block","simple_uniform_trs")]:
        blocked=inspect(name,name,"BLOCKED","--apply")
        check(any(reason in r["reasons"] for r in blocked["plan"]["refusals"]),"Unexpected refusal reason")
    for png,outcome,uv_status in [("flat","INSPECTION_ONLY","CANDIDATE_FOR_REVIEW"),("painted","BLOCKED","REFUSED")]:
        rep=inspect("inset_panel","uv_"+png,outcome,"--apply","--texture",str(models/(png+".png")))
        uv=rep["plan"]["uv_plans"][0]
        check(uv["status"]==uv_status and uv["executable"] is False and not rep["actions"],"Unexpected UV execution")
        if png=="painted":
            check(uv["reason"]=="PAINT_EQUIVALENCE_UNPROVEN","Color was not checked")
    evidence=dict(tool="MAYA-027",maya_api=result["maya_api"],fixture_count=7,
                  process="Generated FBXs first, then launched each dry-run/apply in a fresh mayapy process.",
                  runs=summary,visual_qa="NOT_VERIFIED",production="NOT_READY")
    (out/"Runtime_Evidence.json").write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mayapy",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="maya027-") as profile:
        run(str(args.mayapy.resolve()),args.output.resolve(),profile)
