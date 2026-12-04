"""Run Mesh Stamp exact tests followed by both documented FORGE report formats."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
TOOLS = HERE.parents[2]


def environment(profile):
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.upper().startswith(("MAYA", "PYTHON", "MTOA", "ARNOLD", "OCIO", "QT_"))
    }
    env.update(
        MAYA_APP_DIR=str(profile),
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
        json.dumps({"input_sha256": hashes, "forge": statuses}, indent=2), encoding="utf-8"
    )
    return int("FAIL" in statuses.values())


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
