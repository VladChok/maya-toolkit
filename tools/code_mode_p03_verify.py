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
    for index, entry in enumerate(journals, start=1):
        checksum = entry.pop("sha256")
        valid_journal &= entry["previous"] == previous and entry["sequence"] == index and digest(entry) == checksum
        row = entry["record"]
        req = row["request"]
        valid_journal &= row["payload_sha256"] == digest(req)
        seen.setdefault(req["request_id"],[]).append(row["state"])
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
