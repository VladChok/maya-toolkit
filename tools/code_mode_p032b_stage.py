"""Prepare a private, local-only Maya runtime with command-port creation denied.

Copy vendor files only onto the licensed operator's machine. No vendor file is
included in source/evidence packages. Never edit a file in the installation.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess


MAYA = Path("E:/apps/Maya_2026/Maya2026")
MODULE = Path("Python/Lib/site-packages/maya/app/general/CommandPort.py")
PREFS = Path("scripts/startup/createPreferencesOptVars.mel")
PINS = {
    "bin/maya.exe": "681191b037059d8c2dd824d8d94584aa3c60051ac6ab50311dd36b3c41989e95",
    "bin/mayapy.exe": "26379ed42b138fd9d82d8f0176930a8f2c28db4b8bf8b5ee5f6dd0e57750ba0c",
    "bin/SharedUI.dll": "8aceea89143d3f72d68f149c6e8cbc869ca04bd4acb85bd02a4ebf4b414d4bd9",
    MODULE.as_posix(): "a553b82beeef514099f73b79f876a15a96f29b3cd94bc8e7abcdcc7f0d480080",
    PREFS.as_posix(): "f13545c39f61d089b5a500b7832e0a78b36ba9131165c84bd1987ea620f40018",
    "Python/Lib/site-packages/maya/app/general/ServerRegistryMMap.py":
        "cc626d6bb0575d16edb97f42181b2141c9e95e5f35cc9f689a7df1f7ccff6f31",
}
RUNTIME_DIRS = ("assets", "bin", "brushImages", "brushShapes", "icons", "modules", "phoenixfd",
                "plug-ins", "plugins", "presets", "Python", "qml", "resources",
                "scripts", "support", "translations")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def port_module(raw):
    # Keep the original vendor query and close functions. Only opening fails.
    source = raw.decode("utf8").splitlines(keepends=True)
    node = next(n for n in ast.parse(raw).body if isinstance(n, ast.FunctionDef)
                and n.name == "openCommandPort")
    source[node.body[0].lineno - 1:node.end_lineno] = [
        '    return "FORGE_DISPOSABLE_COMMAND_PORT_DISABLED"\n']
    return "".join(source).encode("utf8")


def default_off(raw):
    enabled = b'-iv "commandportOpenByDefault" 1'
    if raw.count(enabled) != 1:
        raise RuntimeError("VENDOR_PREFERENCE_SHAPE_CHANGED")
    return raw.replace(enabled, b'-iv "commandportOpenByDefault" 0')


def private_defaults(raw):
    enabled = b'-iv "SafeModeExecUserSetupScript" 1'
    if raw.count(enabled) != 1 or raw.count(b'-iv "SafeModeUserSetupHashOption" 1') != 1:
        raise RuntimeError("VENDOR_STARTUP_SECURITY_SHAPE_CHANGED")
    return default_off(raw).replace(enabled, b'-iv "SafeModeExecUserSetupScript" 0')


def validate(stage):
    for label, expected in PINS.items():
        if sha(MAYA / label) != expected:
            raise RuntimeError("INSTALLED_SOURCE_CHANGED: " + label)
        relative = Path(label)
        target = stage / relative
        if target.resolve() != target or target.samefile(MAYA / label):
            raise RuntimeError("PRIVATE_COPY_REQUIRED")
        transform = {MODULE: port_module, PREFS: private_defaults}.get(relative)
        content = hashlib.sha256(transform((MAYA / label).read_bytes())).hexdigest() if transform else expected
        if sha(target) != content:
            raise RuntimeError("STAGE_INTEGRITY: " + label)
    # Disable competing bytecode and archives for this module at the import root.
    if list((stage / MODULE.parent).glob("CommandPort*.pyc")) or list(
            (stage / MODULE.parent / "__pycache__").glob("CommandPort.*.pyc")):
        raise RuntimeError("UNVERIFIED_COMMANDPORT_BYTECODE")
    guard = Path(__file__).with_name("code_mode_p032b_site.py").read_bytes().replace(b"\r\n", b"\n")
    if (stage / "Python/Lib/sitecustomize.py").read_bytes() not in (guard, guard.replace(b"\n", b"\r\n")):
        raise RuntimeError("PRIVATE_BIND_GUARD_REQUIRED")


def private_environment(stage, out):
    from code_mode_p032a_launch import environment
    env = environment(os.environ, out)
    env.update(MAYA_LOCATION=str(stage), PYTHONHOME=str(stage / "Python"),
               PYTHONPATH=str(stage / "Python/Lib/site-packages"),
               PYTHONNOUSERSITE="1", MAYA_SKIP_USERSETUP_PY="1",
               PATH=str(stage / "bin") + os.pathsep + env["PATH"])
    return env


def probe(stage, out):
    # Inspect specs and AST without opening a scene, initializing Maya, or
    # opening a socket. Test CPython's isolated path configuration before GUI.
    validate(stage)
    out.mkdir(parents=True, exist_ok=False)
    (out / "temp").mkdir()
    script = Path(__file__).with_name("code_mode_p032b_probe.py")
    shutil.copyfile(script, out / "probe.py")
    result = subprocess.run([str(stage / "bin/mayapy.exe"), str(out / "probe.py"), str(stage)],
                            env=private_environment(stage, out), cwd=out, capture_output=True,
                            timeout=30, creationflags=subprocess.CREATE_NO_WINDOW)
    (out / "probe.log").write_bytes(result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError("PRIVATE_INTERPRETER_PROBE_FAILED")
    record = json.loads(result.stdout)
    if record.get("status") != "PASS":
        raise RuntimeError("PRIVATE_INTERPRETER_PROBE_FAILED")
    return record


def prepare(stage):
    if stage.exists() or MAYA in stage.parents or stage in MAYA.parents:
        raise RuntimeError("FRESH_PRIVATE_RUNTIME_REQUIRED")
    stage.mkdir(parents=True, exist_ok=False)
    for name in RUNTIME_DIRS:
        shutil.copytree(MAYA / name, stage / name,
                        ignore=shutil.ignore_patterns("__pycache__"))
    for relative, transform in ((MODULE, port_module), (PREFS, private_defaults)):
        target = stage / relative
        if target.is_symlink() or target.samefile(MAYA / relative) or sha(target) != PINS[relative.as_posix()]:
            raise RuntimeError("PRIVATE_SOURCE_PIN")
        target.write_bytes(transform(target.read_bytes()))
    shutil.copyfile(Path(__file__).with_name("code_mode_p032b_site.py"), stage / "Python/Lib/sitecustomize.py")
    validate(stage)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--probe", required=True, type=Path)
    args = parser.parse_args()
    root = args.stage.resolve()
    if args.prepare:
        prepare(root)
    print(json.dumps(probe(root, args.probe.resolve()), sort_keys=True))
