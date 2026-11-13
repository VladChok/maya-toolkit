"""Measure emitted UTF-8 text with a pinned local tokenizer; no model call."""
import argparse
import hashlib
import json
from pathlib import Path
import statistics


def measure(folder):
    import tiktoken
    if tiktoken.__version__ != "0.12.0":
        raise RuntimeError("PINNED_TOKENIZER_REQUIRED")
    tokenizer = tiktoken.get_encoding("o200k_base")
    values=json.loads((folder/"wire-checks.json").read_text())["samples"]
    rows=[]
    for v in values:
        texts=v.pop("visible_text")
        raw=[s.encode("utf8") for s in texts]
        rows.append(dict(v, output_bytes=sum(map(len,raw)),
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
    return dict(scope="Owned Maya P04 native read for all modes, A raw read plus local reducers, "
                "B granular MCP content replay in-process, C actual P02 Gateway handler in-process",
                tokenizer="tiktoken/0.12.0 o200k_base", context="HIDDEN_MODEL_CONTEXT_NOT_MEASURED",
                samples_per_mode_per_size=1, model_api_calls=0, rows=rows, totals=totals)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    result=measure(args.folder)
    (args.folder/"benchmark.json").write_text(json.dumps(result,indent=2))
    print(json.dumps(result["totals"]))
