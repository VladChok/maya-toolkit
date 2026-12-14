"""Check the recorded Codex app-server API surface from a local schema dump."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import codex_replay as C
from evidence import require
import oracle as O

FILES = ("v2/ThreadStartParams", "v2/ThreadStartResponse", "v2/TurnStartParams",
         "DynamicToolCallParams", "DynamicToolCallResponse", "v2/ThreadTokenUsageUpdatedNotification",
         "v2/GetAccountResponse", "v2/ModelListResponse")


def inspect(folder):
    files = {k: folder/(k+".json") for k in FILES}
    docs = {k: O.load(path) for k,path in files.items()}
    spec = docs["v2/ThreadStartParams"]
    require({"model", "modelProvider", "serviceTier", "allowProviderModelFallback", "sandbox",
             "dynamicTools", "ephemeral", "approvalPolicy", "useSearchMcp"} <= set(spec["properties"]),
            "THREAD_START")
    variants = spec["definitions"]["DynamicToolSpec"]["oneOf"]
    fn = next(v for v in variants if v["title"] == "FunctionDynamicToolSpec")
    tools = C.dynamic_catalog(SimpleNamespace(case="S03",arm="A"))
    for t in tools:
        require(set(fn["required"]) <= set(t) <= set(fn["properties"]), "TOOL_SCHEMA")
    require({"threadId", "turnId", "callId", "tool", "arguments"} ==
            set(docs["DynamicToolCallParams"]["required"]), "SERVER_CALL")
    require({"threadId","tokenUsage","turnId"} ==
            set(docs["v2/ThreadTokenUsageUpdatedNotification"]["required"]), "TOKEN_USAGE")
    require({"model","effort","input","threadId","serviceTier"} <=
            set(docs["v2/TurnStartParams"]["properties"]), "TURN_START")
    return dict(mode="experimental_schema_only",client_sha256=C.P["codex_sha256"],
                schema_sha256={k:O.sha(f) for k,f in files.items()}, live_qualification="HOLD")


if __name__ == "__main__":
    print(json.dumps(inspect(Path(sys.argv[1])),indent=2))
