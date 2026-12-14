"""Measure serialized S03 context using actual scripted replies, without a token-count request."""
from pathlib import Path
import json
import sys
import time
from types import SimpleNamespace

import oracle as O
from responses_replay import P, Responses
from evidence import require
from codex_replay import dynamic_catalog

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"scripts"))
from maya_toolkit.code_mode.v1.mcp import DEFINITIONS as B0
from maya_toolkit.code_mode.v1.b1.mcp import DEFINITIONS as B1


def measure(arm, trace):
    items = [e for e in trace if e["event"]=="tool_result"]
    turns, replies = [], []
    preview = None
    for event in items:
        tool, rid, result = event["tool"], event["request_id"], event["result"]
        args = dict(request_id=rid)
        if tool == "forge_preview":
            args["edit"] = result["result"]["edit"]
            preview = rid
        elif tool == "forge_apply":
            args["preview"] = preview
        elif tool == "direct_batch":
            args["operations"] = [dict(shape="cube" if m["faces"]==6 else "plane",
                                      name=m["name"], xyz=m["xyz"]) for m in result["objects"]]
        else:
            raise ValueError("S03_TOOL")
        turns.append(dict(type="function_call",name=tool,arguments=O.canonical(args),call_id=rid))
        replies.append(result)
    turns.append(dict(type="message",content=[dict(type="output_text",text="{}")]))
    sizes = []

    class Sizing(Responses):
        def request(self, suffix, body, timeout):
            if suffix.endswith("/input_tokens"):
                sizes.append(len(O.canonical(body).encode()))
                return {"input_tokens":0}  # No estimate of billable tokens.
            return dict(model=P["model"],usage=dict(input_tokens=0,output_tokens=0),
                        output=[turns[len(sizes)-1]])

    run = SimpleNamespace(arm=arm,case="S03",catalog=B1 if arm=="B1" else B0,started=time.monotonic(),
                          times={},call=lambda *a:replies.pop(0),event=lambda *a,**kw:None)
    Sizing([])(run)
    require(not replies and len(sizes)==len(turns), "REPLAY")
    return dict(serialized_input_bytes=sizes, dynamic_tools_sha256=O.digest(dynamic_catalog(run)),
                token_fit="UNMEASURED", inference=False)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent/"evidence"
    rows = O.load(root/"summary.json")["runs"]
    print(json.dumps({label:measure(row["arm"],O.load(root/"traces"/(label+".json")))
                      for label,row in rows.items() if row["case"]=="S03" and row["outcome"]=="COMPLETED"},
                     indent=2))
