"""Launch only the pinned, privately staged Maya UI in a pre-established job."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from code_mode_p032a_launch import Tree, maya_pids, listeners
from code_mode_p032b_stage import probe, private_environment, sha

ROOT = Path(__file__).resolve().parents[1]
BRIDGE_PINS = {
    "mesh_scout_maya.py": "e151c3a76b83e3fc14a85deded3e0912148639b0e1646d72dc2a9bf0b3ff240c",
    "mesh_scout_receiver.py": "9af1b72303ab24109cd1cf789b897e766aaca4eafe83ec4124fabee8a967e479",
    "mesh_scout_recovery.py": "14623a725cca01ecced315fd15b2cf2875f10b8a11c20a101457db1a904e61ca",
}


def save(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    temporary.replace(path)


def owned_worker(stage, out):
    if sys.stdin.buffer.readline(32) != b"CONTAINED_GO\n":
        raise RuntimeError("JOB_REQUIRED")
    process = subprocess.Popen([str(stage / "bin/maya.exe"), "-noAutoloadPlugins",
                                "-proj", str(out / "workspace"), "-log", str(out / "maya.log"),
                                "-script", str(out / "bootstrap.mel")], cwd=out / "workspace",
                               env=private_environment(stage, out), creationflags=subprocess.CREATE_NO_WINDOW)
    save(out / "GO.json", dict(child_pid=process.pid))
    return process.wait()


def run(stage, out, bridge_source, mode, p04_source=None):
    out.mkdir(parents=True, exist_ok=False)
    proof = probe(stage, out / "pre-gui")
    save(out / "pre-gui.json", proof)
    v1 = mode.startswith("v1")
    runtime = ROOT / "scripts"
    if v1:
        sys.path.insert(0,str(runtime))
        from maya_toolkit.code_mode.v1.install import initialize, install, rollback, READ_VERSION, VERSION
        if p04_source is None:
            raise RuntimeError("PINNED_P04_SOURCE_REQUIRED")
        profile = out / "profile"
        root = initialize(profile)
        legacy = install(profile,bridge_source,p04_source,READ_VERSION)
        candidate = install(profile,bridge_source,p04_source)
        restored = rollback(profile,candidate["history"])
        activated = install(profile,bridge_source,p04_source)
        if restored["active"] != legacy["active"] or activated["active"] != candidate["active"]:
            raise RuntimeError("INSTALLER_ROUND_TRIP")
        save(out/"installer.json",dict(legacy=legacy,upgrade=candidate,rollback=restored,reactivated=activated))
        release = root / "releases" / VERSION
        runtime = release / "scripts"
    for name in ("profile/2026/prefs", "temp", "workspace", "bridge-copy"):
        (out / name).mkdir(parents=True)
    (out / "profile/2026/prefs/userPrefs.mel").write_text(
        'optionVar -version 3;\noptionVar -cat "Applications" -iv "commandportOpenByDefault" 0;\n'
        'optionVar -cat "Security" -iv "SafeModeExecUserSetupScript" 0;\n')
    for name, pin in BRIDGE_PINS.items():
        if sha(bridge_source / name) != pin:
            raise RuntimeError("BRIDGE_PIN_CHANGED")
        shutil.copyfile(bridge_source / name, out / "bridge-copy" / name)
    cfg = dict(output=str(out), stage=str(stage), bridge_copy=str(out / "bridge-copy"))
    if v1:
        cfg.update(bridge_copy=str(release/"bridge-copy"),release=str(release),v1_mode=mode)
    elif mode != "queue":
        if p04_source is None:
            raise RuntimeError("PINNED_P04_SOURCE_REQUIRED")
        sys.path.insert(0, str(ROOT / "scripts"))
        if mode in ("admit", "complex", "codex", "crash"):
            from maya_toolkit.code_mode.p036.stage import prepare
            cfg["source_pins"] = prepare(p04_source, out)
        else:
            from maya_toolkit.code_mode.p033.service import stage_service
            stage_service(p04_source, out / "p04-copy")
    save(out / "request.json", cfg)
    module = {"queue": "p032b.ui", "rpc": "p033.ui", "code": "p034.ui", "bench": "p035.ui",
              "stdio": "p035.stdio_ui", "admit": "p036.ui", "complex": "p038.ui",
              "codex": "p039.ui", "crash": "p037.crash_ui", "v1": "v1.ui", "v1-crash":"v1.ui",
              "v1-session":"v1.ui"}[mode]
    code = ("import sys; sys.dont_write_bytecode=True; sys.path.insert(0," + repr(str(runtime)) +
            "); from maya_toolkit.code_mode." + module + " import start; start(" +
            repr(str(out / "request.json")) + ")")
    (out / "bootstrap.mel").write_text("python(" + json.dumps(code) + ");\n")
    peers = maya_pids()
    peer_listeners = listeners(peers)
    pid = tree = process = None
    samples, reason = [], None
    # The real Codex app-server owns additional helpers and one stdio MCP
    # process. Bound the whole tree while allowing the measured topology.
    process_limit = 14 if mode == "codex" or v1 else 8
    crash_fault = False
    result_seen = None
    try:
        with (out / "process.log").open("xb") as log:
            process = subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()),
                                        "--stage", str(stage), "--output", str(out), "--owned-worker"],
                                       stdin=subprocess.PIPE, stdout=log, stderr=log,
                                       creationflags=subprocess.CREATE_NO_WINDOW)
            tree = Tree(process, memory_limit=8 * 1024**3, process_limit=process_limit)
            process.stdin.write(b"CONTAINED_GO\n")
            process.stdin.close()
            end = time.monotonic() + 300
            while process.poll() is None:
                # A manual host stays available across grants. Startup and clean exit remain bounded.
                if time.monotonic() > end and not (mode == "v1-session" and (out/"p04-port.json").is_file()):
                    reason = "GUI_DEADLINE"
                    break
                if (out / "ui-result.json").is_file():
                    if result_seen is None:
                        result_seen = time.monotonic()
                    if time.monotonic() - result_seen > 35:
                        reason = "NATIVE_EXIT_UNCONFIRMED"
                        break
                if not pid and (out / "GO.json").exists():
                    pid = json.loads((out / "GO.json").read_text())["child_pid"]
                if pid:
                    observed = listeners([pid])
                    samples.append(dict(t=time.monotonic(), listeners=observed))
                    allowed = None
                    if mode != "queue" and (out / "p04-port.json").is_file():
                        allocation = json.loads((out / "p04-port.json").read_text())
                        if allocation["pid"] == pid and allocation["port"] not in (17556, 17557, 45000, 50007):
                            allowed = allocation["port"]
                    if any(line.split()[1] != f"127.0.0.1:{allowed}" for line in observed):
                        reason = "UNEXPECTED_OWNED_LISTENER"
                        break
                    if mode in ("crash","v1-crash") and (out / "dispatch-crash.json").is_file():
                        marker = json.loads((out / "dispatch-crash.json").read_text())
                        if marker["pid"] != pid or marker["state"] != "RUNNING":
                            raise RuntimeError("OWNED_CRASH_BARRIER_UNCONFIRMED")
                        crash_fault = True
                        # The containment job was established before launching
                        # this specific child. Never select a process by name.
                        break
                time.sleep(.12)
    finally:
        try:
            if tree:
                tree.close()
        finally:
            if process and process.poll() is None:
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)
        deadline = time.monotonic() + 6
        while pid and pid in maya_pids() and time.monotonic() < deadline:
            time.sleep(.1)
        result_path = out / "ui-result.json"
        child = json.loads(result_path.read_text()) if result_path.is_file() else {}
        after = maya_pids()
        after_listeners = listeners(peers)
        save(out / "peer-observations.json", dict(before=peer_listeners, after=after_listeners,
             initial_pids=peers, initial_pids_still_present=sorted(set(peers).intersection(after))))
        receipt = dict(mode=mode, child_status=child.get("status"), returncode=process.returncode if process else None,
                       reason=reason or child.get("error"), owned_pid=pid, child_gone=bool(pid and pid not in after),
                       peers_preserved=set(peers).issubset(after), peer_listeners_preserved=after_listeners == peer_listeners,
                       pins_preserved=all(sha(bridge_source / n) == pin for n,pin in BRIDGE_PINS.items()),
                       job_processes=process_limit, job_gib=8, samples=len(samples), production="HOLD")
        receipt["status"] = "PASS" if (not receipt["reason"] and child.get("status") == "PASS"
            and receipt["returncode"] == 0 and all(receipt[k] for k in ("child_gone", "peers_preserved",
            "peer_listeners_preserved", "pins_preserved")) and samples) else "HOLD"
        if crash_fault:
            if not all(receipt[k] for k in ("child_gone","peers_preserved","peer_listeners_preserved","pins_preserved")):
                receipt["reason"] = "OWNED_CRASH_CLEANUP_UNCONFIRMED"
            else:
                if mode == "v1-crash":
                    from maya_toolkit.code_mode.v1.recovery import recover
                    receipt["crash_recovery"] = recover(out)
                else:
                    from code_mode_p037_recovery import recover_native
                    receipt["crash_recovery"] = recover_native(out)
                receipt["status"] = "PASS_FAULT_RECOVERED"
        save(out / "launch.json", receipt)
        save(out / "listeners.json", samples)
    print(json.dumps(receipt))
    return 0 if receipt["status"] in ("PASS","PASS_FAULT_RECOVERED") else 2


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--bridge-source", type=Path)
    parser.add_argument("--p04-source", type=Path)
    parser.add_argument("--mode", choices=("queue", "rpc", "code", "bench", "stdio", "admit", "complex", "codex", "crash",
                                          "v1", "v1-session", "v1-crash"), default="queue")
    parser.add_argument("--owned-worker", action="store_true")
    args = parser.parse_args()
    private, output = args.stage.resolve(), args.output.resolve()
    if args.owned_worker:
        sys.exit(owned_worker(private, output))
    sys.exit(run(private, output, args.bridge_source.resolve(), args.mode, args.p04_source))
