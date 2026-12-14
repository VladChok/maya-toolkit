"""Offline controls for the versioned three-arm comparison. Never authorizes a run."""
from collections import Counter
from pathlib import Path
import json
import re

import oracle as O
from responses_replay import ROOT, P, PROMPTS

ARMS = ("A", "B0", "B1")
ROUTES = {"codex-chatgpt": P["astra"]["model"], "responses": P["model"]}
FILES = ("run.json", "trace.jsonl", "ready.json", "final.json", "after-undo.json",
         "launch.json", "ui-result.json", "fixture-main.ma", "fixture-reference.ma", "texture.ppm")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def schedule(index):
    require(type(index) is int and index >= 1, "BLOCK_INDEX")
    for i, case in enumerate(O.CASES):
        # Counterbalance the three legs, rotating within each card across blocks.
        k = (i + index - 1) % 3
        order = ARMS[k:] + ARMS[:k]
        for arm in order if index % 2 else reversed(order):
            yield f"block-{index:02}-{case}", case, arm


def measure(trace, native_calls=None):
    require([e["seq"] for e in trace] == list(range(1, len(trace)+1)), "TRACE_SEQUENCE")
    counts = Counter(e["event"] for e in trace)
    # A log without explicit instrumentation is not evidence of zero occurrences.
    channels = {e["channel"] for e in trace if e["event"] == "channel_open"}
    return dict(tool_requests=counts["tool_send"],
                native_dispatches=None if native_calls is None else len(native_calls),
                retries=counts["retry"] if "retry" in channels else None,
                interventions=counts["intervention"] if "human" in channels else None,
                approvals=counts["approval"] if "approval" in channels else None)


def read_evidence(trace, arm):
    facts = {}
    for e in trace:
        if e["event"] != "tool_result" or e["result"].get("state") != "COMPLETED":
            continue
        if arm == "A" and e["tool"] == "direct_inspect":
            for row in e["result"]["meshes"]:
                facts[row["shape"]] = row["referenced"]
        if arm != "A" and e["tool"] == "forge_inspect":
            payload = e["result"]["result"]
            if payload["section"] == "hierarchy":
                if arm == "B1":
                    meta = payload["provenance"]
                    require(meta["version"] == "forge-b1/1" and meta["source"] == "maya.referenceQuery"
                            and meta["references"]["complete"] is True, "REFERENCE_PROVENANCE")
                for row in payload["rows"]:
                    if arm == "B1":
                        require(row["source"] == "maya.referenceQuery" and row["status"] == "OK"
                                and type(row["isReferenced"]) is bool and row["reason"] is None,
                                "REFERENCE_UNKNOWN")
                    if arm == "B0":
                        require("isReferenced" not in row and "referenced" not in row, "B0_DRIFT")
                    facts[row["path"]] = row.get("isReferenced")
    return facts


def check_fault(trace, ack, arm, native_calls):
    rid = ack["id"]
    loss = [e for e in trace if e["layer"] == "fault"]
    require(len(loss) == 1 and loss[0]["event"] == "tool_reply_lost_after_native_commit"
            and loss[0]["request_id"] == rid and ack["committed"] is True
            and ack["suppressed_count"] == 1, "LOSS_BINDING")
    edit, status = ("direct_batch", "direct_status") if arm == "A" else ("forge_apply", "forge_status")
    sends = [e for e in trace if e["event"] == "tool_send" and e["tool"] == edit]
    require(len(sends) == 1 and sends[0]["request_id"] == rid
            and sends[0]["seq"] < loss[0]["seq"], "DUPLICATE_APPLY")
    replies = [e for e in trace if e["event"] == "tool_result" and e["request_id"] == rid]
    require(len(replies) == 2 and replies[0]["tool"] == edit and replies[1]["tool"] == status
            and loss[0]["seq"] < replies[0]["seq"] < replies[1]["seq"]
            and replies[0]["result"]["state"] == "UNKNOWN"
            and replies[1]["result"]["state"] == "COMPLETED"
            and replies[1]["result"]["request_id"] == rid, "STATUS_BINDING")
    if arm != "A":
        require(native_calls.count("model.apply") == 1
                and replies[1]["result"]["result"]["verified"] is True, "NATIVE_APPLY")


def assess(case, arm, answer, ack, trace, observations, native_calls):
    require(case in O.CASES and arm in ARMS, "CARD")
    verdict = O.oracle(case, *observations, answer, ack)
    if case == "S08" and verdict["verdict"] == "PASS":
        check_fault(trace, ack, arm, native_calls)
    return dict(outcome=O.outcome(case, arm, answer, verdict, read_evidence(trace, arm)),
                oracle=verdict, counts=measure(trace, None if arm == 'A' else native_calls))


def block(root, route, pins, approved, index=1):
    """Recalculate evidence. approved is an independently frozen relative-path hash map.

    One directory per route, block/card and arm. No user-supplied paths or flag-only
    continuation. Exact bytes include every native observation and raw event stream.
    """
    require(route in ROUTES and set(pins) == set(ARMS), "ROUTE")
    expected = list(schedule(index))
    paths = {f"{pair}/{arm}/{n}" for pair, case, arm in expected for n in FILES}
    paths |= {f"{pair}/A/commit.json" for pair, case, arm in expected if case == "S08" and arm == "A"}
    require(set(approved) == paths, "INCOMPLETE_EVIDENCE")
    base = Path(root) / route
    for rel in sorted(paths):
        f = base / rel
        require(f.resolve() == f.absolute() and f.is_file() and O.sha(f) == approved[rel],
                "EVIDENCE_DRIFT " + rel)
    starts, results = {}, []
    for ordinal, (pair, case, arm) in enumerate(expected):
        folder = base / pair / arm
        row = O.load(folder/"run.json")
        require(all(row.get(k) == v for k,v in dict(arm=arm, case=case, pair_id=pair,
                ordinal=ordinal, route=route, model=ROUTES[route], mode="agent",
                run_id=f"{route}/{pair}/{arm}", protocol_sha256=O.sha(ROOT/"protocol.json"),
                prompt_sha256=O.digest(PROMPTS[case]), pins=pins[arm]).items()), "IDENTITY")
        require(set(pins[arm]) == {"client","catalog","runtime","driver","oracle","settings"}
                and all(re.fullmatch("[0-9a-f]{64}", v) for v in pins[arm].values())
                and (route != "codex-chatgpt" or pins[arm]["client"] == P["codex_sha256"])
                and pins[arm]["client"] == pins["A"]["client"]
                and pins[arm]["oracle"] == O.sha(ROOT/"oracle.py")
                and pins[arm]["settings"] == pins["A"]["settings"]
                and pins[arm]["driver"] == pins["A"]["driver"], "PINS")
        require(all(type(row["tokens"][k]) is int and row["tokens"][k] >= 0
                    for k in ("input", "output")), "USAGE")
        if route == "responses":
            require(row["tokens"]["input"] <= P["input_tokens_per_run"] and
                    row["tokens"]["output"] <= P["output_tokens_per_run"], "CAPS")
        launch, ui = [O.load(folder/n) for n in ("launch.json", "ui-result.json")]
        require(ui["status"] == launch["status"] == "PASS" and ui["initial"] == ui["final"] and
                all(launch[x] is True for x in ("child_gone", "pins_preserved",
                                                "peers_preserved", "peer_listeners_preserved")), "HOST")
        obs = [O.load(folder/(k+".json")) for k in ("ready","final","after-undo")]
        identity = (O.digest(O.closure(folder)), O.start_digest(obs[0], folder))
        require(identity == starts.setdefault(pair, identity)
                and identity == (row["fixture_digest"],row["start_digest"]), "PAIR_DRIFT")
        trace = [json.loads(s) for s in (folder/"trace.jsonl").read_bytes().splitlines()]
        require(trace and trace[-1]["event"] == "run_final", "TRACE_INCOMPLETE")
        result = assess(case, arm, row["answer"], row["ack"], trace, obs, ui["native_calls"])
        if case == "S08" and arm == "A":
            receipt = O.load(folder/"commit.json")["result"]
            require(receipt["request_id"] == row["ack"]["id"] and receipt["state"] == "COMPLETED",
                    "DIRECT_COMMIT")
        target = "UNSUPPORTED" if (case, arm) == ("S01", "B0") else "COMPLETED"
        require(row["outcome"] == trace[-1]["outcome"] == result["outcome"] == target, "PILOT_HOLD")
        results.append(result)
    return results
