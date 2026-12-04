"""Run Mesh Stamp exact tests followed by both documented FORGE report formats."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve()
TOOLS = HERE.parents[2]


def environment(profile):
    # Fresh Maya profiles otherwise enable both MEL and Python userSetup at first launch.
    prefs = profile / "2026" / "prefs"
    prefs.mkdir(parents=True)
    (prefs / "userPrefs.mel").write_text(
        '//Maya Preference 2026 (Release 1)\noptionVar -version 3;\n'
        'optionVar -category "Security" -iv "SafeModeExecUserSetupScript" 0;\n',
        encoding="ascii",
    )
    project = profile / "project"
    project.mkdir()
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.upper().startswith(("MAYA", "PYTHON", "MTOA", "ARNOLD", "OCIO", "QT_"))
    }
    env.update(
        MAYA_APP_DIR=str(profile),
        MAYA_PROJECT=str(project),
        MAYA_SKIP_USERSETUP_PY="1",
        PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1",
        MAYA_DISABLE_CIP="1",
        MAYA_DISABLE_CER="1",
    )
    return env


def worker(room):
    if (
        Path(sys.executable).stem.lower() != "mayapy"
        or Path(os.environ["MAYA_APP_DIR"]).resolve() != room / "profile"
    ):
        raise ValueError("Use the isolated trial launcher")
    import maya.standalone

    maya.standalone.initialize(name="python")
    try:
        sys.path.insert(0, str(TOOLS))
        from vi_mesh_stamp.qa.runtime import run

        run(room)
    finally:
        maya.standalone.uninitialize()


def trial(mayapy, room):
    mayapy = mayapy.resolve(strict=True)
    if mayapy.stem.lower() != "mayapy":
        raise ValueError("Expected mayapy")
    room.mkdir(parents=True, exist_ok=False)
    profile = room / "profile"
    profile.mkdir()
    env = environment(profile)
    scenes = HERE.parent / "scenes"
    inputs = sorted(scenes.glob("*.ma"))
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    subprocess.run([str(mayapy), "-I", "-B", str(HERE), "--worker", str(room)], cwd=room, env=env, check=True)
    # Run the supplied P01 smoke independently so a historical failure doesn't
    # suppress the current candidate's FORGE evidence.
    baseline = room / "p01"
    baseline.mkdir()
    archive = HERE.parent / "VI_Mesh_Stamp_P01.zip"
    if (
        hashlib.sha256(archive.read_bytes()).hexdigest()
        != "b5a7faeb612840fc8a3b067d692515ce9e1b8ec44ec7c7214cb16828a8a6469f"
    ):
        raise ValueError("Unexpected P01 archive")
    with zipfile.ZipFile(archive) as source:
        for name in ("vi_mesh_stamp.py", "smoke_maya.py"):
            source.extract(name, baseline)
    entry = (
        "import sys,runpy; sys.path.insert(0,sys.argv[1]); runpy.run_path(sys.argv[2],run_name='__main__')"
    )
    with (room / "p01-smoke.txt").open("wb") as log:
        smoke = subprocess.run(
            [str(mayapy), "-I", "-B", "-c", entry, str(baseline), str(baseline / "smoke_maya.py")],
            env=env,
            cwd=room,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=False,
        )
    validator = TOOLS / "harness" / "roblox_character.py"
    statuses = {}
    for scene in inputs:
        for phase, path in (("before", scene), ("after", room / (scene.stem + "-after.mb"))):
            stem = scene.stem + "-" + phase
            for ext in ("json", "html"):
                out = room / (stem + "." + ext)
                result = subprocess.run(
                    [
                        str(mayapy),
                        "-I",
                        "-B",
                        str(validator),
                        str(path),
                        "--profile",
                        "geometry",
                        "--report",
                        str(out),
                    ],
                    cwd=room,
                    env=env,
                    check=False,
                )
                if not out.is_file() or result.returncode not in (0, 1):
                    raise RuntimeError(f"Missing FORGE report for {stem}.{ext}")
                if ext == "json":
                    data = json.loads(out.read_bytes())
                    statuses[stem] = data["status"]
                    if data["maya_api"] != 20260300 or data["profile"] != "geometry":
                        raise RuntimeError(f"Unexpected validator build for {stem}")
                if result.returncode != int(statuses[stem] == "FAIL"):
                    raise RuntimeError(f"Report/exit mismatch for {stem}.{ext}")
    if hashes != {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}:
        raise RuntimeError("Input fixture changed")
    (room / "trial.json").write_text(
        json.dumps({"input_sha256": hashes, "forge": statuses, "p01_smoke_exit": smoke.returncode}, indent=2),
        encoding="utf-8",
    )
    return int("FAIL" in statuses.values() or smoke.returncode != 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mayapy", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(args.worker.resolve())
    elif args.mayapy and args.output:
        raise SystemExit(trial(args.mayapy, args.output.resolve()))
    else:
        parser.error("--mayapy and --output are required")
