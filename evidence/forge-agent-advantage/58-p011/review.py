"""Offline review only. No Maya, FORGE, shell, credential or provider required."""
import hashlib
import io
import json
from pathlib import Path, PureWindowsPath
import sys
import tarfile
import time
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent


def check(value, label):
    if not value:
        raise ValueError(label)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def verify():
    for line in (ROOT / "SHA256SUMS").read_text().splitlines():
        digest, path = line.split("  ", 1)
        check(sha((ROOT / path).read_bytes()) == digest, path)
    sys.path.insert(0, str(ROOT / "harness"))
    import oracle as O
    import agent

    # Never extract or load Maya files in a DCC. Recreate the recorded path
    # spelling so that O.closure and O.start_digest are portable across OSes.
    with tarfile.open(ROOT / "observations.tar.xz", "r:xz") as archive:
        files = {f.name: archive.extractfile(f).read() for f in archive if f.isfile()}

    class RecordedPath(PureWindowsPath):
        def read_bytes(self):
            return files[self.relative_to(origin).as_posix()]

    origin = RecordedPath("D:/Agents/codex/forge-agent-advantage-p011")
    saved = O.load(ROOT / "harness/scripted-verification.json")
    check(saved["status"] == "PASS" and saved["model_runs"] == 0, "report")
    pins = {}
    for phase in ("pilot", "continue"):
        a = O.load(ROOT / ("history/approval-" + phase + ".json"))
        pins = {n: O.sha(ROOT / "harness" / n) for n in a["harness_pins"]}
        check(pins == a["harness_pins"] and pins["protocol.json"] == a["protocol_sha256"], phase)
        check(O.sha(ROOT / "harness/scripted-verification.json") == a["scripted_verification_sha256"], phase)
    records = saved["verified"]
    check([(r["case"], r["arm"]) for r in records] ==
          [(c, a) for c in O.CASES for a in "AB"], "missing or duplicate arms")
    for a, b in zip(records[::2], records[1::2]):
        O.check_pair(a, b)
    for row in records:
        c, arm = row["case"], row["arm"]
        base = ROOT / PureWindowsPath(row["raw_result"]).as_posix()
        check(O.sha(base) == row["raw_result_sha256"], "raw bytes")
        raw = O.load(base)
        trace = [json.loads(s) for s in base.with_name("trace.jsonl").read_bytes().splitlines()]
        O.validate_record(row, trace)
        for key in ("case", "arm", "pair_id", "answer", "ack", "tokens", "tool_requests", "outcome"):
            check(row[key] == raw[key], key)
        check(row["mode"] == "scripted" and row["oracle_sha256"] == pins["oracle.py"], "mode/oracle")
        host = (origin / row["raw_result"]).parent / "maya"
        for name, pin in raw["file_pins"].items():
            check(O.sha(host / name) == pin, name)
        launch = O.load(host / "launch.json")
        ui = O.load(host / "ui-result.json")
        check(launch["status"] == ui["status"] == "PASS" and all(launch[k] for k in
              ("child_gone", "pins_preserved", "peers_preserved", "peer_listeners_preserved")), "host")
        obs = host / "bench-control"
        start, end, undo = [O.load(obs / (n + ".json")) for n in ("ready", "final", "after-undo")]
        check(O.digest(O.closure(host)) == row["fixture_digest"], "fixture")
        check(O.start_digest(start, host) == row["start_digest"], "start")
        actual = O.oracle(c, start, end, undo, raw["answer"], raw["ack"])
        check(actual == row["oracle"] and actual["verdict"] == "PASS", "oracle")
        check(actual["observed_undo"] == {"S01":0, "S03":1 if arm=="A" else 4, "S08":1}[c], "undo")
        gap = (c, arm) == ("S01", "B")
        check((row["outcome"], actual["semantic_gap"]) ==
              (("UNSUPPORTED", True) if gap else ("COMPLETED", False)), "coverage")
        if not gap:
            check(all(actual["quality"].values()), "task")
        calls = [t for t in trace if t["event"] == "tool_send"]
        check(len(calls) == row["tool_requests"], "tool count")
        if c == "S08":
            rid = raw["ack"]["id"]
            check([t["request_id"] for t in trace if t["layer"] == "fault"] == [rid], "loss")
            check(calls[-1]["tool"].endswith("_status") and calls[-1]["request_id"] == rid, "status")
            if arm == "A":
                commits = [p for p in files if p.startswith(obs.relative_to(origin).as_posix()+"/committed-")]
                check(len(commits) == 1 and json.loads(files[commits[0]])["result"]["request_id"] == rid, "commit")
            else:
                check(ui["native_calls"].count("model.apply") == 1, "mutation")
        if c == "S03" and arm == "B":
            tools = [t["tool"] for t in calls]
            check(tools == ["forge_preview", "forge_apply"] * 4, "S03 sequence")
        print(c, arm, actual["verdict"], row["outcome"], len(calls), actual["observed_undo"])

    # Test only the original driver loop with synthetic usage and empty schemas.
    # No real client, tool dispatch, key, network or timing measurement.
    sent = []
    stub = SimpleNamespace(PROMPTS=O.load(ROOT / "harness/prompts.json"), B_NAMES=(),
                           DEFINITIONS={})
    run = SimpleNamespace(case="S03", arm="B", started=time.monotonic(), times={},
                          event=lambda *a, **kw: None, call=lambda name, args: sent.append(name) or {})
    def mock(route, body, timeout):
        if route.endswith("/input_tokens"):
            return {"input_tokens": 1}
        return dict(model=agent.P["model"], usage=dict(input_tokens=1, output_tokens=1),
                    output=[dict(type="function_call", name=tools[len(sent)], arguments="{}",
                                 call_id=str(len(sent)))])
    with patch.dict(sys.modules, {"bench":stub}):
        try:
            agent.Responses(backend=mock)(run)
        except RuntimeError as exc:
            check(str(exc) == "MODEL_TURN_BUDGET" and sent == tools, "unexpected stop")
        else:
            raise ValueError("budget not enforced")
    print("S03 B0 mock: MODEL_TURN_BUDGET after 8 calls, no final answer. Inference runs: 0.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    verify()
