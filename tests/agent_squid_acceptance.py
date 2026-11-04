"""Explicit opt-in acceptance test for the reviewed Squid fixture. Launches fresh mayapy workers."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from maya_toolkit.agent_inspector.squid_recipe import FBX, PNG
from maya_toolkit.mirror_texture_transfer.files import sha256


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("mayapy","model","texture","history","output"):
        parser.add_argument("--"+arg,required=True,type=Path)
    args=parser.parse_args()
    require((sha256(args.model),sha256(args.texture))==(FBX,PNG),"Requires reviewed original fixture bytes")
    args.output.mkdir(parents=True,exist_ok=False)
    run_dir=args.output.resolve()
    common=[str(args.mayapy.resolve()),"-m","maya_toolkit.agent_inspector","--model",str(args.model.resolve()),
            "--texture",str(args.texture.resolve()),"--history",str(args.history.resolve()),
            "--source","squid_leg_r","--target","squid_leg_l"]
    with tempfile.TemporaryDirectory(prefix="agent-profile-") as profile:
        env=dict(os.environ,PYTHONPATH=str(ROOT/"scripts"),MAYA_APP_DIR=profile,MAYA_SKIP_USERSETUP_PY="1",
                 MAYA_DISABLE_CIP="1",MAYA_DISABLE_CER="1")
        def run(name, expected, *flags):
            out=run_dir/name
            rc=subprocess.run([*common,"--output",str(out),*flags],env=env,check=False).returncode
            report=json.loads((out/"Agent_Report.json").read_text(encoding="utf-8"))
            require(report["status"]==expected and rc==(2 if expected=="CONFIRMATION_REQUIRED" else 0),
                    f"{name}: {rc}, {report['status']}, {report.get('failure')}")
            require(report["originals_unchanged"],"Input changed")
            return report
        dry=run("Dry_Run","DRY_RUN","--dry-run")
        require(dry["plan"]["steps"]==["SQUID-UV-001","MAYA-024"] and dry["historical_comparison"]["agrees_with_live"],
                "Unexpected fixture plan or historical mismatch")
        refused=run("Stale_Plan","CONFIRMATION_REQUIRED","--apply","--approve-plan","stale")
        for name,rep in [("Dry_Run",dry),("Stale_Plan",refused)]:
            require(not rep["actions"] and not(rep["verified_outputs"]) and not (run_dir/name/"work_products").exists(),
                    "An unauthorized action produced an artifact")
        actual=run("Execution","TECHNICALLY_VERIFIED","--apply","--approve-plan",dry["plan"]["id"])
        require(actual["plan"]["id"]==dry["plan"]["id"],"Plan changed")
        require([a["tool"] for a in actual["actions"]]==dry["plan"]["steps"],"Plan order changed")
        require(all(a["verification"]=="VERIFIED_THIS_RUN" for a in actual["actions"]),"Incomplete validation")
        require(actual["visual_qa"]=="NOT_VERIFIED" and actual["production"]=="NOT_READY","Unexpected promotion")
        for name,digest in actual["verified_outputs"].items():
            require(sha256(run_dir/"Execution"/"work_products"/name)==digest,"Output checksum mismatch")
        result=subprocess.run([str(args.mayapy.resolve()),str(ROOT/"tests/maya_agent_domain_smoke.py")],
                              env=env,text=True,errors="replace",capture_output=True,check=True)
        synthetic=next(json.loads(line) for line in result.stdout.splitlines() if line.startswith('{"maya_api"'))
    evidence=dict(base_commit="e3871693bec2760ecb183427259d3acae69061fe",tool_id="MAYA-026",
                  maya_api=actual["maya_api"],synthetic=synthetic,dry_run=dry["status"],stale_plan=refused["status"],
                  fresh_execution=actual["status"],original_sha256={"fbx":FBX,"texture":PNG},
                  originals_unchanged=actual["originals_unchanged"],plan=dry["plan"],
                  historical_report_sha256=actual["inputs"]["history"],
                  historical_comparison="Matched on fresh import; supplied only as reference. No previous candidate or scene was input.",
                  mesh_count=actual["model_scan"]["meshes"],actions=actual["actions"],
                  verified_outputs=actual["verified_outputs"],visual_qa=actual["visual_qa"],production=actual["production"])
    (run_dir/"Runtime_Evidence.json").write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf-8")
    print("Fresh Squid execution and synthetic domain inspection verified.")


if __name__=="__main__":
    main()
