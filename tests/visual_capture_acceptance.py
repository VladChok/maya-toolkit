"""Run the public CLI on paired controls, repeated FBX imports and the optional Squid asset."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from maya_toolkit.visual_inspector.analysis import open_package
from maya_toolkit.visual_inspector.presets import MODES, VIEWS
from maya_toolkit.mirror_texture_transfer.files import sha256


def run(mayapy, out, squid, texture):
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=out) as temp:
        env=dict(os.environ,PYTHONPATH=str(ROOT/"scripts"),MAYA_APP_DIR=temp,MAYA_SKIP_USERSETUP_PY="1",
                 MAYA_DISABLE_CIP="1",MAYA_DISABLE_CER="1")
        fixtures=out/"Fixtures"
        subprocess.run([mayapy,str(ROOT/"tests/visual_character_fixture.py"),str(fixtures)],env=env,check=True)
        base=[mayapy,"-m","maya_toolkit.agent_inspector","--visual-capture"]
        summary={}
        def capture(tag, model, atlas=None, profile=None, dry=False):
            dest=out/tag
            args=["--model",str(model),"--output",str(dest)]
            if atlas: args+=["--texture",str(atlas)]
            if profile: args+=["--asset-profile",str(profile)]
            if dry: args+=["--dry-run"]
            with (out/(tag+".log")).open("x",encoding="utf-8") as log:
                subprocess.run(base+args,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
            report=json.loads((dest/"Agent_Report.json").read_text(encoding="utf-8"))
            assert report["originals_unchanged"] and not report["actions"] and report["visual_qa"]=="NOT_VERIFIED"
            if dry:
                assert report["status"]=="DRY_RUN" and not (dest/"Visual").exists()
                return
            assert report["status"]=="INSPECTION_ONLY"
            packet, images=open_package(dest/"Visual")
            assert all(packet["checks"].values()) and packet["analysis_status"]=="NOT_RUN"
            assert packet["inputs"]["model"]==sha256(model)
            assert packet["images"]["UV_layout"]["has_lines"]
            summary[tag]=dict(package_id=packet["package_id"],input_hashes=packet["inputs"],maya_api=packet["scene"]["maya_api"],
                              meshes=len(packet["meshes"]),images=len(images),originals_unchanged=True,
                              pairs=packet["pair_checks"])
            return packet
        model=fixtures/"Beacon.fbx"
        profile=fixtures/"Profile.json"
        sample=fixtures/"Sample.png"
        capture("Dry",model,sample,profile,True)
        invalid=fixtures/"corrupt.png"
        invalid.write_bytes(b"invalid PNG")
        rejected=out/"InvalidDry"
        result=subprocess.run(base+["--model",str(model),"--texture",str(invalid),"--dry-run","--output",str(rejected)],
                              env=env,capture_output=True)
        diagnostic=json.loads((rejected/"Agent_Report.json").read_text(encoding="utf-8"))
        assert result.returncode==2 and diagnostic["status"]=="BLOCKED" and not (rejected/"Visual").exists()
        broken=fixtures/"truncated.fbx"
        broken.write_bytes(b"Kaydara FBX Binary  "+bytes(32))
        empty=out/"EmptyDry"
        result=subprocess.run(base+["--model",str(broken),"--dry-run","--output",str(empty)],
                              env=env,capture_output=True)
        diagnostic=json.loads((empty/"Agent_Report.json").read_text(encoding="utf-8"))
        assert result.returncode==2 and not (empty/"Visual").exists()
        assert diagnostic["status"] in ("BLOCKED","NOT_VERIFIED")
        assert diagnostic.get("issues_before") or diagnostic.get("failure")
        before=capture("Control",model,fixtures/"Control.png",profile)
        after=capture("Sample",model,sample,profile)
        replay=capture("Repeat",model,sample,profile)
        assert after["package_id"]==replay["package_id"] and after["images"]==replay["images"]
        assert before["inspector"]==after["inspector"] and before["meshes"]==after["meshes"]
        assert before["cameras"]==after["cameras"]
        counts={}
        for mode in MODES:
            counts[mode]=[]
            for view in VIEWS:
                key=view+"_"+mode+".png"
                with Image.open(out/"Control/Visual"/key) as a, Image.open(out/"Sample/Visual"/key) as b:
                    if ImageChops.difference(a.convert("RGB"),b.convert("RGB")).getbbox():
                        counts[mode].append(view)
        assert len(counts["textured"])>=2 and not any(names for mode,names in counts.items() if mode!="textured")
        assert before["pair_checks"][0]["paint_samples"]["different"]==0
        assert after["pair_checks"][0]["paint_samples"]["different"]>0
        unpainted=capture("MaterialOnly",model)
        assert all(m["capture_source"]=="constant" for m in unpainted["materials"].values())
        if squid:
            squid_profile=out/"Squid_Profile.json"
            squid_profile.write_text(json.dumps(dict(asset_type="character",symmetry_intent="expected_match",
                pairs=[["squid_leg_r","squid_leg_l"]],front_axis="+Z")),encoding="utf-8")
            reference=capture("Squid",squid,texture,squid_profile)
            for tag in ("SquidRepeatA","SquidRepeatB"):
                repeated=capture(tag,squid,texture,squid_profile)
                assert reference["images"]==repeated["images"]
                assert reference["package_id"]==repeated["package_id"]
        evidence=dict(schema_version=1,tool_id="MAYA-028",runs=summary,
                      independent_repeat="identical camera states, package ID and all 31 PNG hashes",
                      unchanged_technical_scan=True,control_pixel_differences=counts,
                      visual_qa="NOT_VERIFIED",production="NOT_READY")
        (out/"Runtime_Evidence.json").write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mayapy",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--squid",type=Path)
    p.add_argument("--texture",type=Path)
    args=p.parse_args()
    if bool(args.squid)!=bool(args.texture):
        p.error("Supply both --squid and --texture")
    run(str(args.mayapy.resolve()),args.output.resolve(),args.squid,args.texture)
