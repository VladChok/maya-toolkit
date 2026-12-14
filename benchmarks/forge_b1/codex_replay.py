"""Codex 0.177.1 app-server protocol adapter, offline transcript qualification only.

Does not spawn Codex, read credentials, submit turns or open a Maya session.
The caller supplies a research transcript and an isolated fixture double.
"""
import json
from pathlib import Path
from evidence import require
import oracle as O
from responses_replay import P, PROMPTS, tools_for

MODEL = P["astra"]["model"]
EFFORT = P["astra"]["effort"]


def handshake():
    return [("initialize", {"clientInfo":{"name":"forge_b1_review", "version":"1"},
                            "capabilities":{"experimentalApi":True}}),
            ("initialized", {}), ("account/read", {"refreshToken":False}),
            ("model/list", {"includeHidden":False, "limit":100})]


def dynamic_catalog(run):
    return [dict(type="function", name=t["name"], description=t["description"],
                 inputSchema=t["parameters"]) for t in tools_for(run)]


def thread_params(run, account, models, client, catalog_pin, cwd):
    require(O.sha(Path(client)) == P["codex_sha256"], "CLIENT_PIN")
    require(account.get("requiresOpenaiAuth") is True and
            (account.get("account") or {}).get("type") == "chatgpt", "CHATGPT_REQUIRED")
    require(any(m["id"] == MODEL and not m["hidden"] and
                any(e["reasoningEffort"] == EFFORT for e in m["supportedReasoningEfforts"])
                for m in models["data"]), "MODEL_UNAVAILABLE")
    tools = dynamic_catalog(run)
    require(O.digest(tools) == catalog_pin, "CATALOG_DRIFT")
    return dict(ephemeral=True, model=MODEL, modelProvider="openai", cwd=str(cwd),
                serviceTier=P['astra']['service_tier'], allowProviderModelFallback=False, approvalPolicy="never", sandbox="read-only",
                dynamicTools=tools, useSearchMcp=False,
                config={"forced_login_method":"chatgpt", "model_reasoning_effort":EFFORT,
                        "web_search":"disabled", "features.shell_tool":False,
                        "features.multi_agent":False},
                developerInstructions="Use only the supplied fixture functions. Return the requested JSON. "
                "Use status with the original request ID after response loss. Never repeat a write.")


def turn_params(case, started):
    require(started["model"] == MODEL and started["modelProvider"] == "openai" and
            started["approvalPolicy"] == "never" and started["sandbox"]["type"] == "readOnly"
            and not started["sandbox"].get("networkAccess",False)
            and started.get("reasoningEffort") == EFFORT
            and started.get("serviceTier") == P["astra"]["service_tier"]
            and started["thread"]["ephemeral"] is True, "SESSION_DRIFT")
    return dict(threadId=started["thread"]["id"], model=MODEL, effort=EFFORT, serviceTier=P['astra']['service_tier'],
                input=[dict(type="text", text=PROMPTS[case])])


def replay(run, thread, turn, messages):
    """Consume recorded server events. Keep only scoped tool responses and usage."""
    allowed = {t["name"] for t in dynamic_catalog(run)}
    seen, replies, usage, answer = set(), [], None, None
    complete = False
    for message in messages:
        method, p = message["method"], message["params"]
        require(not complete, "EVENT_AFTER_COMPLETION")
        if method in ("model/rerouted","account/updated","error","turn/aborted"):
            raise ValueError("ROUTE_HOLD")
        if "id" in message:
            require(method == "item/tool/call", "UNEXPECTED_SERVER_REQUEST")
        if method not in ("item/tool/call", "item/started", "item/completed",
                          "thread/tokenUsage/updated", "turn/completed"):
            continue
        require(p["threadId"] == thread, "WRONG_THREAD")
        if method == "turn/completed":
            require(p["turn"]["id"] == turn and p["turn"]["status"] == "completed", "TURN_HOLD")
            complete = True
            continue
        require(p["turnId"] == turn, "WRONG_TURN")
        if method == "item/tool/call":
            require(p["tool"] in allowed and not p.get("namespace") and p["callId"] not in seen
                    and isinstance(p["arguments"],dict), "UNEXPECTED_TOOL")
            require(len(seen) < P["max_turns"]-1, "TOOL_LIMIT")
            seen.add(p["callId"])
            result = run.call(p["tool"], p["arguments"])
            replies.append(dict(id=message["id"], result=dict(success=True,
                contentItems=[dict(type="inputText", text=O.canonical(result))])))
        elif method == "thread/tokenUsage/updated":
            raw = p["tokenUsage"]["total"]
            new = {k:raw[v] for k,v in (("input","inputTokens"),("output","outputTokens"),
                    ("cached","cachedInputTokens"),("reasoning","reasoningOutputTokens"))}
            require(all(type(v) is int and v >= (usage or {}).get(k,0) for k,v in new.items())
                    and new["cached"] <= new["input"] and new["reasoning"] <= new["output"], "USAGE")
            usage = new  # Cumulative totals in a fresh thread. Do not sum updates.
        else:
            item = p["item"]
            require(item["type"] in ("userMessage","agentMessage","reasoning","dynamicToolCall"),
                    "UNEXPECTED_ITEM")
            if method == "item/completed" and item["type"] == "agentMessage":
                if item.get("phase") in ("final_answer", None):
                    answer = item["text"]
    require(complete and answer is not None, "INCOMPLETE")
    return dict(answer=json.loads(answer), tokens=usage, replies=replies, route="codex-chatgpt")
