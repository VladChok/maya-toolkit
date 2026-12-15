"""Model-independent receipt checking after R3. Keep original bytes separate from derived evidence."""
import copy
import oracle as O
from agent_r3 import persist, uid
from evidence import require

SUMMARY = {"counts","details","nonfinite_uvs","polygons","texture_status","unassigned_faces",
           "unchecked","unmapped_faces","vertices"}


def keep_answer(host, answer):
    # Before fixture.close, parsing the inspection payload or calling the quality oracle.
    persist(host/"answer.json", answer)


def scoring_trace(trace, queries):
    """Only a proven summary may omit section. Never infer ownership from it."""
    out = copy.deepcopy(trace)
    used = set()
    for e in out:
        if e["event"] != "tool_result" or e.get("tool") != "forge_inspect":
            continue
        row = e["result"]
        rid = e["request_id"]
        require(uid(rid) and rid == row.get("request_id") and rid in queries and rid not in used,
                "INSPECTION_BINDING")
        used.add(rid)
        section = queries[rid]["section"]
        payload = row["result"]
        require(row["state"] == "COMPLETED" and type(payload) is dict, "INSPECTION_RESULT")
        if section == "summary":
            require(set(payload) == SUMMARY and type(payload["counts"]) is dict
                    and type(payload["details"]) is list and set(payload["counts"]) == set(payload["details"])
                    and "hierarchy" in payload["details"], "SUMMARY_SHAPE")
            payload["section"] = section
            e["section_source"] = "bound_query"
        else:
            require(payload.get("section") == section and type(payload.get("rows")) is list,
                    "PAGE_SECTION")
    require(used == set(queries), "INSPECTION_COUNT")
    return out


def prepare(host, trace, metrics):
    persist(host/"raw-events.json",trace)
    results = {e["request_id"]: e["result"] for e in trace
               if e["event"] == "tool_result" and e.get("tool") == "forge_inspect"}
    queries = {}
    for t in metrics["tools"]:
        if t["name"] != "forge_inspect" or not t["dispatched"]:
            continue
        intent = O.load(host/"r3-intents"/(t["call_sha256"]+".json"))
        rid = intent["generated"]
        require(uid(rid) and intent["call"] == t["call_sha256"] and intent["tool"] == "forge_inspect",
                "CALL_BINDING")
        matches = list((host/"client-intents").glob("*/"+rid))
        require(len(matches)==1, "CLIENT_INTENT")
        req = O.load(matches[0])
        args = req["arguments"]
        require(req["operation"]=="scene.inspect" and req["request_id"]==rid and
                req["client_id"]==matches[0].parent.name and O.digest(args)==t["arguments_sha256"] and
                O.digest(["forge_inspect",args])==intent["fingerprint"], "QUERY_BINDING")
        require(rid not in queries and rid in results and
                O.digest(results[rid]) == t["response_sha256"], "RESPONSE_BINDING")
        queries[rid]=args
    return scoring_trace(trace,queries)
