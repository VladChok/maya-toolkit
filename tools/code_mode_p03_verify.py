"""Independent verifier of owned GUI receipts and journal, without Maya imports."""
import argparse
import hashlib
import json
from pathlib import Path


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(raw.encode("ascii")).hexdigest()


def load(folder, name):
    return json.loads((folder / name).read_text(encoding="utf8"))


def check(folder):
    launch = load(folder, "launch.json")
    ui = load(folder, "ui-result.json") if (folder / "ui-result.json").exists() else {}
    runtime = load(folder, "runtime.json") if (folder / "runtime.json").exists() else {}
    events_path = folder / "ui-events.jsonl"
    events = [json.loads(line) for line in events_path.read_text().splitlines()] if events_path.exists() else []
    pid = launch["owned_pid"]
    original_ticks = [e["ticks"] for e in events if e["event"] == "original_idle_verified" and e["main_thread"]]
    reads = [e for e in events if e["event"] in ("native_read", "wire_native_read")]
    journals = []
    if (folder / "request-audit.jsonl").exists():
        journals = [json.loads(line) for line in (folder / "request-audit.jsonl").read_bytes().splitlines()]
    previous, seen = "0"*64, {}
    valid_journal = bool(journals)
    transitions = {"ACCEPTED":{"QUEUED","UNKNOWN"},"QUEUED":{"RUNNING","UNKNOWN","CANCELLED","FAILED"},
                   "RUNNING":{"UNKNOWN","COMPLETED","FAILED"},"UNKNOWN":{"COMPLETED","FAILED"}}
    for index, entry in enumerate(journals, start=1):
        checksum = entry.pop("sha256")
        valid_journal &= entry["previous"] == previous and entry["sequence"] == index and digest(entry) == checksum
        row = entry["record"]
        req = row["request"]
        valid_journal &= row["payload_sha256"] == digest(req)
        history=seen.setdefault(req["request_id"],[])
        valid_journal &= (row["state"] in transitions.get(history[-1],set()) if history else row["state"]=="ACCEPTED")
        history.append(row["state"])
        previous = checksum
    if launch["mode"] == "queue":
        allowed = set()
    else:
        port = load(folder,"p04-port.json") if (folder/"p04-port.json").exists() else {}
        allowed = {f"127.0.0.1:{port['port']}"} if port.get("pid") == pid and port["port"] not in (
            17556,17557,45000,50007) else set()
    samples = load(folder,"listeners.json")
    observed = {line.split()[1] for sample in samples for line in sample["listeners"]}
    checks = dict(outer_exit=launch["status"]=="PASS" and launch["returncode"]==0 and launch["child_gone"],
                  peer_integrity=all(launch[k] for k in ("peers_preserved","peer_listeners_preserved","pins_preserved")),
                  gui_attested=runtime.get("pid")==pid and runtime.get("ports")==[] and
                    all(runtime.get(k) for k in ("profile_owned","command_port_module","site_guard")) and
                    runtime.get("default_port_option")==0 and runtime.get("production_bridge_imported") is False,
                  observed_listeners=bool(samples) and observed == allowed,
                  original_timer=bool(original_ticks and min(original_ticks)>=3) and any(
                      e["event"]=="original_timer_registered" and e["pid"]==pid and e["main_thread"] for e in events),
                  native_main_thread=bool(reads) and all(e["main_thread"] and e["pid"]==pid for e in reads),
                  journal=valid_journal and all(s.count("RUNNING")<=1 for s in seen.values()),
                  dispatch_matches_journal=len(reads)==sum(s.count("RUNNING") for s in seen.values()),
                  no_fallback=ui.get("manual_callback_calls")==0 and ui.get("recovery_dispatches")==0,
                  exit_hook=any(e["event"]=="maya_exiting" and e.get("timer_cleared") and
                                e.get("dispatch_disabled") for e in events),
                  child_result=ui.get("status")=="PASS")
    before = "reopen-before.json" if (folder/"reopen-before.json").is_file() else "preservation-before.json"
    checks["preservation"] = (folder/"preservation-after.json").is_file() and (
        load(folder,before)==load(folder,"preservation-after.json"))
    if launch["mode"]=="crash":
        fix = launch.get("crash_recovery",{})
        marker = load(folder,"dispatch-crash.json")
        observed_states = seen.get(marker["request_id"])
        checks.pop("outer_exit")
        checks.pop("exit_hook")
        checks.pop("child_result")
        checks["no_fallback"] = not any(e["event"]=="manual_callback" for e in events) and len(reads)==1
        checks["preservation"] = (load(folder,"preservation-before.json")==load(folder,"before-process-death.json")
            and fix.get("postdeath_in_memory_oracle")=="UNAVAILABLE" and all(
                hashlib.sha256((folder/name).read_bytes()).hexdigest()==pin for name,pin in marker["file_pins"].items()))
        checks["real_owned_process_death"] = (launch["status"]=="PASS_FAULT_RECOVERED" and launch["child_gone"]
            and launch["returncode"] not in (0,None) and not any(e["event"]=="maya_exiting" for e in events)
            and fix.get("original_native_reads")==1 and fix.get("successor_native_reads")==0
            and fix.get("orphan_detected") and fix.get("recovered_same_journal") and marker["pid"]==pid
            and observed_states==["ACCEPTED","QUEUED","RUNNING","UNKNOWN"])
    if ui.get("status")=="PASS" and launch["mode"]=="queue":
        checks["queue_cases"] = (ui.get("queued_cancel")=="CANCELLED" and ui.get("owner_conflict")=="DENIED"
            and ui.get("unsupported")=="DENIED" and ui.get("generation_invalidation")=="PASS"
            and ui.get("scene_revision_invalidation")=="PASS" and ui.get("restart_autonomous_ticks",0)>=2
            and any(states[-2:]==["UNKNOWN","COMPLETED"] for states in seen.values()))
    if ui.get("status")=="PASS" and launch["mode"]=="rpc":
        wire=load(folder,"wire-checks.json")
        epochs=wire.get("host_epochs",[])
        checks["wire_cases"]=(len(epochs)==2 and epochs[0]!=epochs[1] and
            wire.get("two_independent_tickets") is True and wire.get("cross_owner")=="DENIED" and
            wire.get("old_receipt_after_reopen")=="COMPLETED" and ui.get("preservation_intervals")==2 and
            load(folder,"before-reopen.json")==load(folder,"preservation-before.json"))
        if "wire_loss" in wire:
            loss=wire["wire_loss"]
            checks["wire_reset_no_replay"]=(loss["durable_before_reset"] and loss["admission_http_replies_read"]==0
                and loss["submit_count"]==1 and loss["reconciled_by"]=="status" and
                seen.get(loss["request_id"])==["ACCEPTED","QUEUED","RUNNING","COMPLETED"] and
                any(e["event"]=="connection_reset_before_ack" and e["request_id"]==loss["request_id"] for e in events))
    if ui.get("status")=="PASS" and launch["mode"]=="code":
        runs=load(folder,"wire-checks.json")["runs"]
        oracle=load(folder,"preservation-before.json")
        checks["code_results"]=(runs["scene"]["result"]["results"]["summary"]["sum"]==
            sum(len(m["topology"][0]) for m in oracle["meshes"].values()) and
            runs["uv"]["result"]["results"]["summary"]["sum"]==
            sum(uv["shells"][0] for m in oracle["meshes"].values() for uv in m["uv"].values()) and
            runs["uv"]["result"]["status"]=="PARTIAL" and
            runs["material"]["result"]["coverage"]["findings"]["STATUS_MISSING"]==
            sum(not t["exists"] for t in oracle["textures"].values()) and
            all(v["detail"]["rows"] for v in runs.values()))
    if ui.get("status")=="PASS" and launch["mode"]=="admit":
        wire = load(folder,"wire-checks.json")
        loss = wire["lost_ack"]
        checks["host_admission"] = (wire["scope"]=="HOLD_CAPABILITY" and wire["revoked"]=="HOLD_AUTH"
            and wire["foreign_receipt"]=="HOLD_REQUEST_OWNER_MISMATCH" and wire["unknown_op"]=="HOLD_CAPABILITY"
            and loss["admission_http_replies_read"]==0 and loss["resolved"]=="COMPLETED"
            and seen.get(loss["request_id"])==["ACCEPTED","QUEUED","RUNNING","COMPLETED"]
            and len(reads)==3 and any(e["event"]=="host_read_registered" and e["version"]=="forge-read/1"
                                      for e in events))
        if "pending_cancel" in wire:
            checks["queued_cancel"] = seen.get(wire["pending_cancel"]["request_id"])==["ACCEPTED","QUEUED","CANCELLED"]
    if ui.get("status")=="PASS" and launch["mode"]=="complex":
        import sys
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
        from maya_toolkit.code_mode.p038.verify import verify_fixture
        state = verify_fixture(load(folder,before),load(folder,"wire-checks.json"))
        checks["complex_scene"] = state==ui["fixture_counts"] and len(reads)==5
    if ui.get("status")=="PASS" and launch["mode"] in ("stdio","codex"):
        oracle=load(folder,"preservation-before.json")["meshes"]
        native=load(folder,"geometry-operations.json")["mesh.geometry"]
        valid=len(native)==len(oracle)
        for row in native:
            mesh=oracle[row["path"]]
            corners=mesh["topology"][0]
            unmapped=sum(sum(a!=b for a,b in zip(corners,uv["assigned"][0])) for uv in mesh["uv"].values())
            valid &= (row["points"]==[p[:3] for p in mesh["points"]] and row["polygons"]==len(corners)
                      and row["unmapped_faces"]==unmapped)
        samples=load(folder,"stdio-samples.json")["samples"]
        valid &= {(r["steps"],r["mode"]) for r in samples}=={(n,m) for n in (20,50) for m in ("A","B","C")}
        for row in samples:
            faces=[len(mesh["topology"][0]) for mesh in oracle.values()]
            faces=[n for n in faces if n >= (row["steps"]-3)*5]
            result=row["result"]
            valid &= (row["unmapped_faces"]==sum(s["unmapped_faces"] for s in native) and
                      (result["sum"],result["count"],result["min"],result["max"])==
                      (sum(faces),len(faces),min(faces,default=None),max(faces,default=None)))
        checks["independent_native_points_uv_and_results"]=bool(valid)
        if launch["mode"]=="codex":
            sample_set = load(folder,"stdio-samples.json")
            checks["codex_offline_client"] = (sample_set["codex_version"].startswith("codex-cli ")
                and sample_set["app_server_requests"] >= 75 and len(reads)==6
                and sample_set["model_usage"]=="NO_MODEL_TURN" and sample_set["remaining_model_context"] is None
                and not (folder/"codex-grant.private").exists())
    changes = [dict(phase=e["phase"],paths=e["paths"]) for e in events if e["event"]=="oracle_difference"]
    return dict(status="PASS" if all(checks.values()) else "HOLD", checks=checks,
                native_calls=len(reads),original_ticks=original_ticks[:1],journal_rows=len(journals),
                requests=len(seen),observed_listeners=sorted(observed),changes=changes,production="HOLD")


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    result=check(args.folder)
    (args.folder/"independent-check.json").write_text(json.dumps(result,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k!="changes"}))
    raise SystemExit(0 if result["status"]=="PASS" else 2)
