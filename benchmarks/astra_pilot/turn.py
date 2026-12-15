"""One app-server turn. Owner-controlled scoped tool callback, no retry or provider fallback."""
import json
import time
from route import O, require, WALL, LIMIT


def usage(total, prior):
    keys = dict(input="inputTokens",output="outputTokens",cached="cachedInputTokens",
                reasoning="reasoningOutputTokens",total="totalTokens")
    value = {k:total.get(src) for k,src in keys.items()}
    require(all(type(n) is int and n >= (prior or {}).get(k,0) for k,n in value.items())
            and value["cached"] <= value["input"] and value["reasoning"] <= value["output"],"INVALID_USAGE")
    return value


def run_turn(server, params, allowed, callback, metrics, *, limit=LIMIT, seconds=WALL, adapter=None):
    require(0<limit<=LIMIT and 0<seconds<=WALL,"CAP")
    start=time.monotonic()
    end=start+seconds
    tid=params["threadId"]
    turn_id=None
    interface=None
    answer=None
    completed=False
    metrics.update(tokens=None,tools=[],usage_updates=0,turns_sent=1)
    server.serial+=1
    rpc_id=server.serial
    try:
        server.write(dict(id=rpc_id,method="turn/start",params=params))
        while True:
            msg=server.get(end)
            if "method" not in msg:
                require(msg.get("id")==rpc_id and not turn_id and "result" in msg, "TURN_START_HOLD")
                turn_id=msg["result"]["turn"]["id"]
                continue
            name=msg["method"]
            body=msg.get("params") or {}
            require(name not in ("account/updated","model/rerouted","error","turn/aborted"),"ROUTE_HOLD")
            if "id" in msg:
                require(name=="item/tool/call","SERVER_REQUEST_DENIED")
            if name not in ("item/tool/call","item/started","item/completed","thread/tokenUsage/updated",
                            "turn/started","turn/completed"):
                continue
            require(body["threadId"]==tid and turn_id,"THREAD_ID")
            if name in ("turn/started","turn/completed"):
                require(body["turn"]["id"]==turn_id,"TURN_ID")
                if name=="turn/completed":
                    completed=True
                    require(body["turn"]["status"]=="completed" and not body["turn"].get("error"),"TURN_FAILED")
                    break
                continue
            require(body["turnId"]==turn_id,"TURN_ID")
            if name=="item/tool/call":
                key=body["tool"]
                require(key in allowed and "id" in msg and not body.get("namespace")
                        and isinstance(body["arguments"],dict) and type(body["callId"]) is str
                        and len(metrics["tools"])<limit,"TOOL_DENIED")
                t=time.monotonic()
                row=dict(name=key,start_ms=round(1000*(t-start)),arguments_sha256=O.digest(body["arguments"]))
                metrics["tools"].append(row)
                if adapter is None:
                    result=callback(key,body["arguments"])
                else:
                    if interface is None:
                        interface=adapter(tid,turn_id)
                    result=interface(key,body["arguments"],body["callId"],row)
                row.update(ms=round(1000*(time.monotonic()-t)),response_sha256=O.digest(result))
                require(time.monotonic()<end,"DEADLINE")
                if body.get("supportedResultFormat")=="structuredContent":
                    reply=dict(success=True,structuredContent=result)
                else:
                    reply=dict(success=True,contentItems=[dict(type="inputText",text=O.canonical(result))])
                server.write(dict(id=msg["id"], result=reply))
            elif name=="thread/tokenUsage/updated":
                metrics["tokens"]=usage(body["tokenUsage"]["total"],metrics["tokens"])
                metrics["usage_updates"]+=1
            else:
                item=body["item"]
                require(item["type"] in {"userMessage","agentMessage","reasoning","dynamicToolCall"},"FOREIGN_ITEM")
                if name=="item/completed" and item["type"]=="agentMessage" and item.get("phase") in (None,"final_answer"):
                    answer=item["text"]
        require(metrics["tokens"] and metrics["tokens"]["input"] and metrics["tokens"]["output"],"USAGE_MISSING")
        require(answer is not None,"ANSWER_MISSING")
        obj=json.loads(answer)
        require(isinstance(obj,dict),"ANSWER_TYPE")
        return obj
    finally:
        metrics["elapsed_ms"]=round(1000*(time.monotonic()-start))
        if turn_id and not completed:
            try:
                server.write(dict(id=rpc_id+1,method="turn/interrupt",params=dict(threadId=tid,turnId=turn_id)))
                metrics["interrupt_requested"]=True
            except OSError:
                metrics["interrupt_requested"]=False
