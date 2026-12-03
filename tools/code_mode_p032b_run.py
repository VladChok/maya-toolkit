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


def registered_listeners(observed, pid, allocation):
    if not observed:
        return True
    if not isinstance(allocation,dict) or allocation.get('pid')!=pid:
        return False
    port=allocation.get('port')
    if type(port) is not int or not 1024<=port<=65535 or port in (17556,17557,45000,50007):
        return False
    return all(line.split()==['TCP',f'127.0.0.1:{port}','0.0.0.0:0','LISTENING',str(pid)] for line in observed)


def owned_worker(stage, out):
    if sys.stdin.buffer.readline(32) != b"CONTAINED_GO\n":
        raise RuntimeError("JOB_REQUIRED")
    process = subprocess.Popen([str(stage / "bin/maya.exe"), "-noAutoloadPlugins",
                                "-proj", str(out / "workspace"), "-log", str(out / "maya.log"),
                                "-script", str(out / "bootstrap.mel")], cwd=out / "workspace",
                               env=private_environment(stage, out), creationflags=subprocess.CREATE_NO_WINDOW)
    save(out / "GO.json", dict(child_pid=process.pid))
    return process.wait()


def spawn_worker(stage, out, log):
    # A hidden console can add conhost.exe to the private job before GO.
    # This worker uses explicit stdin and log handles and needs no console.
    return subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()),
                             "--stage", str(stage), "--output", str(out), "--owned-worker"],
                            stdin=subprocess.PIPE, stdout=log, stderr=log,
                            creationflags=subprocess.DETACHED_PROCESS)


def run(stage, out, bridge_source, mode, p04_source=None, *, camera_study=None, qualification_viewport=False,
        supervision=None):
    from forge_process_witness import Witness, process_table
    out.mkdir(parents=True, exist_ok=False)
    peers=sorted(pid for pid,(_,name) in process_table().items() if name.casefold()=='maya.exe')
    witness=Witness(out,peers)
    try:
        if supervision:
            supervision.check_peers(witness.peers)
        if any(Path(p.image).name.casefold()!='maya.exe' for p in witness.peers):
            raise RuntimeError('PEER_IDENTITY_CHANGED_BEFORE_PREFLIGHT')
        peer_listeners=listeners(peers)
        return _run(stage,out,bridge_source,mode,p04_source,peers,witness,peer_listeners,camera_study,qualification_viewport,supervision)
    finally:
        witness.close()


def _run(stage,out,bridge_source,mode,p04_source,peers,witness,peer_listeners,camera_study=None,qualification_viewport=False,
         supervision=None):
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
    if camera_study is not None:
        cfg["camera_study"] = camera_study
    if supervision:
        if mode!='v1-session' or camera_study or qualification_viewport:
            raise RuntimeError('P02_OPERATOR_MODE_REQUIRED')
        cfg['p02_controller']=supervision.controller
    if qualification_viewport:
        cfg["qualification_viewport"] = True
    save(out / "request.json", cfg)
    module = {"queue": "p032b.ui", "rpc": "p033.ui", "code": "p034.ui", "bench": "p035.ui",
              "stdio": "p035.stdio_ui", "admit": "p036.ui", "complex": "p038.ui",
              "codex": "p039.ui", "crash": "p037.crash_ui", "v1": "v1.ui", "v1-crash":"v1.ui",
              "v1-session":"v1.ui"}[mode]
    code = ("import sys; sys.dont_write_bytecode=True; sys.path.insert(0," + repr(str(runtime)) +
            "); from maya_toolkit.code_mode." + module + " import start; start(" +
            repr(str(out / "request.json")) + ")")
    if camera_study is not None:
        code = ("import sys; sys.dont_write_bytecode=True; sys.path[:0]=" +
                repr([str(runtime),str(ROOT / 'tools/qa')]) +
                "; from forge_camera_fixture import start; start(" + repr(str(out / "request.json")) + ")")
    if supervision:
        code = ("import sys; sys.dont_write_bytecode=True; sys.path[:0]=" + repr([str(runtime),str(ROOT/'tools')]) +
                "; from forge_p02_native import start; start(" + repr(str(out/'request.json')) + ")")
    (out / "bootstrap.mel").write_text("python(" + json.dumps(code) + ");\n")
    pid = tree = process = None
    samples, reason = [], None
    # The real Codex app-server owns additional helpers and one stdio MCP
    # process. Bound the whole tree while allowing the measured topology.
    process_limit = 14 if mode == "codex" or v1 else 8
    crash_fault = False
    result_seen = None
    try:
        if not witness.sample() or set(peers)!=set(maya_pids()):
            raise RuntimeError("MAYA_PROCESS_SET_CHANGED_BEFORE_LAUNCH")
        with (out / "process.log").open("xb") as log:
            process = spawn_worker(stage, out, log)
            make_tree = supervision.make_tree if supervision else Tree
            tree = make_tree(process, memory_limit=8 * 1024**3, process_limit=process_limit)
            witness.begin(tree)
            if supervision:
                supervision.before_go(tree,witness)
            if not witness.sample():
                raise RuntimeError("PEER_EXIT_BEFORE_GO")
            process.stdin.write(b"CONTAINED_GO\n")
            process.stdin.close()
            end = time.monotonic() + 300
            while process.poll() is None:
                if not witness.sample(tree.handle):
                    reason = "PEER_EXIT_DURING_SESSION"
                    break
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
                    reported_pid = json.loads((out / "GO.json").read_text())["child_pid"]
                    witness.identify_host(tree,reported_pid,stage/"bin/maya.exe")
                    pid = reported_pid
                    if supervision:
                        save(out/'host-identity.json',witness.host.identity())
                if pid:
                    observed = listeners([pid])
                    samples.append(dict(t=time.monotonic(), listeners=observed))
                    allocation = None
                    if mode != "queue" and (out / "p04-port.json").is_file():
                        allocation = json.loads((out / "p04-port.json").read_text())
                    if observed and (len(samples)==1 or samples[-2]['listeners']!=observed or allocation is None):
                        witness.record('listener_observation',host=witness.host.identity(),registration=allocation,
                                       listeners=observed,poll_monotonic=samples[-1]['t'])
                    if not registered_listeners(observed,pid,allocation):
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
    except (OSError,RuntimeError,ValueError,KeyError) as exc:
        reason = str(exc)
    finally:
        if reason:
            # The job may need to remain open while its members are identified.
            # Ask only this disposable host to stop while the ownership check runs.
            try:
                save(out/'launcher-hold.json', dict(reason=reason,owned_pid=pid))
            except OSError as exc:
                witness.record('hold_marker_failed',error=str(exc))
        try:
            if process and process.stdin and not process.stdin.closed:
                process.stdin.close()
            if tree:
                if reason and supervision:
                    witness.record('cleanup_held',reason=reason)
                    supervision.hold(tree,witness,reason)
                else:
                    witness.cleanup(tree, on_hold=supervision.hold if supervision else None)
        except (OSError, RuntimeError) as exc:
            reason = reason or str(exc)
        finally:
            if process and process.poll() is None:
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    if supervision:
                        reason = reason or 'OPERATOR_SUPERVISION_REQUIRED'
                    else:
                        process.kill()
                        process.wait(timeout=10)
        deadline = time.monotonic() + 6
        while pid and pid in maya_pids() and time.monotonic() < deadline:
            time.sleep(.1)
        result_path = out / "ui-result.json"
        child = json.loads(result_path.read_text()) if result_path.is_file() else {}
        after = maya_pids()
        after_listeners = listeners(peers)
        try:
            peers_alive = witness.sample()
        except (RuntimeError,OSError) as exc:
            peers_alive=False
            reason=reason or str(exc)
        host_gone = bool(witness.host and not witness.host.alive())
        save(out / "peer-observations.json", dict(before=peer_listeners, after=after_listeners,
             initial_pids=peers, initial_pids_still_present=sorted(set(peers).intersection(after))))
        receipt = dict(mode=mode, child_status=child.get("status"), returncode=process.returncode if process else None,
                       reason=reason or child.get("error"), owned_pid=pid, child_gone=host_gone and pid not in after,
                       peers_preserved=peers_alive and set(peers).issubset(after), peer_listeners_preserved=after_listeners == peer_listeners,
                       pins_preserved=all(sha(bridge_source / n) == pin for n,pin in BRIDGE_PINS.items()),
                       job_processes=process_limit, job_gib=8, samples=len(samples), production="HOLD")
        receipt["status"] = "PASS" if (not receipt["reason"] and child.get("status") == "PASS"
            and receipt["returncode"] == 0 and all(receipt[k] for k in ("child_gone", "peers_preserved",
            "peer_listeners_preserved", "pins_preserved")) and samples) else "HOLD"
        if crash_fault:
            if reason or not all(receipt[k] for k in ("child_gone","peers_preserved","peer_listeners_preserved","pins_preserved")):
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
