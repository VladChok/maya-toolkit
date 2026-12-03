"""Measure emitted UTF-8 text with a pinned local tokenizer; no model call."""
import argparse
import hashlib
import json
from pathlib import Path
import sys


def measure(folder):
    import tiktoken
    if tiktoken.__version__ != "0.12.0":
        raise RuntimeError("PINNED_TOKENIZER_REQUIRED")
    tokenizer = tiktoken.get_encoding("o200k_base")
    document=json.loads((folder/"wire-checks.json").read_text())
    values=document["samples"]
    rows=[]
    for v in values:
        texts=v.pop("visible_text")
        raw=[s.encode("utf8") for s in texts]
        calls=v.pop("visible_calls",None)
        context_tokens=None
        if calls is not None:
            sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
            from maya_toolkit.code_mode.p035.stdio_runner import graph
            from maya_toolkit.code_mode.core import encoded
            mode=v["mode"]
            definitions=([dict(operation="geometry.inspect",arguments={})] if mode=="A" else [
                d for d in document["definitions"] if (d["name"]=="p02_qa_step")==(mode=="B")])
            transcript=[dict(role="system",content="Inspect the bound fixture and preserve all source findings."),
                        dict(role="user",content=encoded(graph(v["steps"])).decode()),
                        dict(role="tool_definitions",content=encoded(definitions).decode())]
            for call,text in zip(calls,texts):
                transcript.extend([dict(role="assistant",tool_call=call),dict(role="tool",content=text)])
            context_tokens=len(tokenizer.encode(encoded(transcript).decode(),disallowed_special=()))
        rows.append(dict(v, output_bytes=sum(map(len,raw)),visible_transcript_tokens=context_tokens,
                         tool_output_tokens=sum(len(tokenizer.encode(s,disallowed_special=())) for s in texts),
                         output_sha256=[hashlib.sha256(r).hexdigest() for r in raw]))
    totals={}
    for count in (20,50):
        results={r["mode"]:r for r in rows if r["steps"]==count}
        if set(results)!={"A","B","C"} or any(r["result"]!=results["A"]["result"] for r in results.values()):
            raise RuntimeError("UNEQUAL_NATIVE_RESULTS")
        totals[count]={mode:dict(tokens=r["tool_output_tokens"],ms=r["latency_ms"],
                                 bytes=r["output_bytes"],tool_outputs=r["tool_outputs"])
                       for mode,r in results.items()}
    stdio = "definitions" in document
    result = dict(scope=("Owned native Maya P04 for every arm, B and C actual standard MCP stdio processes"
                       if stdio else "Owned native P04, B granular content replay and C P02 handler in-process"),
                tokenizer="tiktoken/0.12.0 o200k_base", context="HIDDEN_MODEL_CONTEXT_NOT_MEASURED",
                samples_per_mode_per_size=1, model_api_calls=0, rows=rows, totals=totals)
    if "codex_version" in document:
        result.update(scope="Owned native Maya P04 for A/B/C; B and C via the installed Codex app-server MCP client",
                      codex_version=document["codex_version"], codex_sha256=document["codex_sha256"],
                      app_server_requests=document["app_server_requests"], model_turns=0,
                      remaining_model_context=document["remaining_model_context"],
                      visible_context_method="Reconstructed declared prompt, selected tool definitions, calls and actual replies")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    result=measure(args.folder)
    (args.folder/"benchmark.json").write_text(json.dumps(result,indent=2))
    print(json.dumps(result["totals"]))
