"""Generate owned fixtures, then exercise the public mayapy CLI once per saved file."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def fixtures(room):
    import maya.standalone
    maya.standalone.initialize(name="python")
    try:
        import maya.cmds as cmds
        from maya.api import OpenMaya as om
        if Path(cmds.internalVar(userAppDir=True)).resolve() != room / "profile":
            raise RuntimeError("Unexpected profile")

        def save(name):
            cmds.file(rename=str(room / (name + ".ma")))
            cmds.file(save=True, type="mayaAscii")

        save("empty")
        cube = cmds.polyCube(name="Torso", constructionHistory=False)[0]
        cmds.instance(cube, name="TorsoInstance")
        save("clean")
        cmds.file(new=True, force=True)
        cube = cmds.polyCube(name="Unmapped", constructionHistory=False)[0]
        cmds.polyMapDel(cube + ".f[0]", constructionHistory=False)
        cmds.sets(cube + ".f[2]", remove="initialShadingGroup")
        parent = cmds.group(cube, name="Mirror")
        cmds.setAttr(parent + ".scaleX", -2)
        # Three triangles share the first edge; the third has zero area.
        mesh = om.MFnMesh()
        mesh.create([om.MPoint(*p) for p in [(0,0,0), (1,0,0), (0,1,0), (0,-1,0), (2,0,0)]],
                    [3,3,3], [0,1,2, 1,0,3, 0,1,4])
        cmds.polyCreateFacet(p=[(0,0,0),(2,0,0),(3,1,0),(1,3,0),(0,1,0)], name="FiveSided", ch=False)
        save("broken")
        cmds.file(new=True, force=True)
        parts = ["Head", "UpperTorso", "LowerTorso"]
        for side in ("Left", "Right"):
            parts.extend(side + suffix for suffix in ("UpperArm", "LowerArm", "Hand", "UpperLeg", "LowerLeg", "Foot"))
        for part in parts:
            cmds.polyCube(name=part + "_Geo", ch=False)
        cmds.polyPlane(name="Head_OuterCage", ch=False)
        save("r15-clean")
        cmds.delete("RightHand_Geo")
        cmds.delete("UpperTorso_Geo.f[0]")
        cmds.delete("Head_Geo")
        cmds.polyCube(name="Head_Geo", sx=20, sy=20, sz=20, ch=False)
        save("r15-broken")
    finally:
        maya.standalone.uninitialize()


def run(mayapy, room):
    room.mkdir(parents=True, exist_ok=False)
    profile = room / "profile"
    profile.mkdir()
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith(("MAYA", "PYTHON", "MTOA", "ARNOLD", "OCIO", "QT_"))}
    env.update(MAYA_APP_DIR=str(profile), MAYA_SKIP_USERSETUP_PY="1", PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1")
    subprocess.run([mayapy, "-B", __file__, "--generate", str(room)], cwd=room, env=env, check=True)
    entry = Path(__file__).resolve().parents[1] / "harness/roblox_character.py"
    results = {}
    for name, status in (("clean", "PASS"), ("broken", "FAIL"), ("empty", "FAIL"), ("r15-clean", "PASS"), ("r15-broken", "FAIL")):
        src = room / (name + ".ma")
        output = room / (name + ".json")
        digest = hashlib.sha256(src.read_bytes()).hexdigest()
        mode = [] if name.startswith("r15-") else ["--profile", "geometry"]
        proc = subprocess.run([mayapy, "-B", str(entry), str(src), "--report", str(output), *mode], env=env, cwd=room)
        data = json.loads(output.read_bytes())
        assert proc.returncode == int(status == "FAIL") and data["status"] == status
        assert hashlib.sha256(src.read_bytes()).hexdigest() == digest
        codes = {issue["code"] for issue in data["issues"]}
        codes.update(issue["code"] for mesh in data["meshes"] for issue in mesh["issues"])
        if name == "clean":
            assert data["mesh_instances"] == 2 and data["triangles"] == 24 and not codes
            assert all(m["materials"][0]["faces"] == 6 and m["uv_sets"]["map1"]["unmapped_faces"] == 0 for m in data["meshes"])
        elif name == "broken":
            assert {"MISSING_UV", "NONMANIFOLD_EDGE", "MISSING_MATERIAL", "INVALID_FACE",
                    "NGON", "MIRRORED_TRANSFORM", "NONUNIFORM_SCALE"} <= codes, codes
        elif name == "empty":
            assert codes == {"NO_MESHES"}
        elif name == "r15-clean":
            assert data["parts"] == 15 and data["triangles"] == 180 and not codes
            assert len(data["skipped_meshes"]) == 1 and data["body_budgets"]["LeftArm"] == dict(triangles=36, limit=1248)
        else:
            assert {"BODY_PART_COUNT", "BODY_TRIANGLE_BUDGET", "OPEN_BODY"} == codes
            assert data["body_budgets"]["Head"] == dict(triangles=4800, limit=4000)
            assert next(i["part"] for i in data["issues"] if i["code"] == "BODY_PART_COUNT") == "RightHand_Geo"
        results[name] = dict(result=status, meshes=data["mesh_instances"], triangles=data["triangles"],
                             input_sha256=digest, input_preserved=True, detected=sorted(codes))
    (room/"trial.json").write_text(json.dumps(results, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", type=Path)
    parser.add_argument("--mayapy", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.generate:
        fixtures(args.generate)
    else:
        run(args.mayapy, args.output.resolve())
