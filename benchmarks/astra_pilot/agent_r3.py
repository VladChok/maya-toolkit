"""R3 model boundary. One session, one turn, no redispatch on duplicate delivery."""
import copy
import math
import os
import re
from uuid import UUID, uuid4

import oracle as O
from evidence import require

NEW = {"forge_inspect", "forge_preview", "forge_apply", "direct_batch"}
STATUS = {"direct_status", "forge_status"}
WRITE = {"direct_batch", "forge_apply"}
INSTRUCTIONS = (
    "Use only the supplied fixture tools. Return only the requested JSON. "
    "New request IDs are assigned automatically. Never supply them on new requests. "
    "Copy opaque object and preview references exactly from results. "
    "When using FORGE, inspect hierarchy for DAG paths and reference evidence. "
    "Only report referenced when supported by explicit evidence, otherwise use unknown. "
    "Use the most compact supported edit. After RESPONSE_LOST use only status with the returned "
    "request_id. Never repeat a write. Only INVALID_ARGUMENT with dispatched=false allows a correction."
)


def catalog(tools):
    visible = copy.deepcopy(tools)
    for t in visible:
        name, s = t["name"], t["inputSchema"]
        if name in NEW:
            del s["properties"]["request_id"]
            s["required"].remove("request_id")
            if name == "direct_batch":
                t["description"] = t["description"].split(" Supply")[0]
            t["description"] += " The driver assigns request_id and returns it in the receipt."
        if name == "forge_preview":
            s["properties"]["edit"]["oneOf"] = [v for v in s["properties"]["edit"]["oneOf"]
                if v["properties"]["kind"]["const"] in ("primitive.create","transform.set","assembly.create")]
        if name == "forge_apply":
            t["description"] += " Pass preview equal to the preview receipt's request_id."
    return visible


def uid(value):
    try:
        return type(value) is str and str(UUID(value)) == value
    except ValueError:
        return False


def valid(s, x):
    """Only the schema vocabulary of the frozen tools. References get separate authority checks."""
    if "oneOf" in s:
        return sum(valid(v, x) for v in s["oneOf"]) == 1
    if "const" in s:
        return x == s["const"]
    if "enum" in s:
        return x in s["enum"]
    kind = s.get("type")
    if kind == "object":
        return type(x) is dict and ("properties" not in s or
            (set(x) == set(s["required"]) and all(valid(s["properties"][k], v) for k,v in x.items())))
    if kind == "array":
        return type(x) is list and s["minItems"] <= len(x) <= s["maxItems"] and all(valid(s["items"],v) for v in x)
    if kind == "string":
        return type(x) is str and bool(re.fullmatch(s.get("pattern",".+"),x)) and (s.get("format") != "uuid" or uid(x))
    if kind in ("integer","number"):
        return (type(x) is int or kind == "number" and type(x) is float and math.isfinite(x)) and (
            s.get("minimum",-math.inf) <= x <= s.get("maximum",math.inf))
    return False


def persist(path, value):
    with path.open("xb") as fp:
        fp.write(O.canonical(value).encode())
        fp.flush()
        os.fsync(fp.fileno())


class Interface:
    def __init__(self, folder, thread, turn, tools, fixture):
        self.binding = O.digest([thread,turn,fixture.arm,fixture.case])
        self.folder = folder / "r3-intents"
        self.folder.mkdir(exist_ok=False)  # sessions are never resumed or reused
        self.schemas = {t["name"]: t["inputSchema"] for t in tools}
        self.fixture = fixture
        self.previews, self.objects, self.details, self.issued = set(), set(), set(), set()
        self.writes = set()
        self.corrections = 0

    def __call__(self, name, args, call, log):
        require(type(call) is str and call and name in self.schemas, "CALL_SCOPE")
        key = O.digest([self.binding,call])
        log.update(call_sha256=key, dispatched=False)
        intent = self.folder / (key+".json")
        result = self.folder / (key+".receipt")
        fingerprint = O.digest([name,args])
        if intent.exists():
            saved = O.load(intent)
            require(saved["fingerprint"] == fingerprint and saved["session"] == self.binding, "CALL_COLLISION")
            require(result.is_file(), "UNRESOLVED_INTENT")
            receipt = O.load(result)
            require(receipt["intent"] == O.digest(saved), "RECEIPT_BINDING")
            log["reconciled"] = True
            return receipt["value"]

        f = self.fixture
        if f.ack:
            require(name in STATUS and args == {"request_id":f.ack["id"]}, "RECOVERY_ONLY")
        if name in STATUS:
            require(uid(args.get("request_id")) and args["request_id"] in self.issued, "STATUS_ID")
        if name == "forge_apply":
            require(uid(args.get("preview")) and args["preview"] in self.previews, "STALE_PREVIEW")
        if name == "forge_details":
            require(type(args.get("ref")) is str and args["ref"] in self.details, "STALE_DETAIL")
        if name == "forge_preview" and type(args.get("edit")) is dict:
            edit = args["edit"]
            if "object" in edit or edit.get("kind") == "transform.set":
                require(uid(edit.get("object")) and edit["object"] in self.objects, "STALE_OBJECT")
            require(edit.get("kind") in [s["properties"]["kind"]["const"] for s in
                    self.schemas[name]["properties"]["edit"]["oneOf"]], "EDIT_SCOPE")

        ok = valid(self.schemas[name],args)
        if ok and name in WRITE:
            require(fingerprint not in self.writes, "WRITE_REPLAY")
        new = ok and name in NEW
        rid = str(uuid4()) if new else None
        if new:
            require(rid not in self.issued | self.objects and uid(rid), "ID_COLLISION")
        entry = dict(session=self.binding, call=key, tool=name, fingerprint=fingerprint,
                     generated=rid, accepted=ok)
        persist(intent, entry)
        if not ok:
            require(not f.ack and self.corrections == 0, "CORRECTION_LIMIT")
            self.corrections += 1
            value = dict(error="INVALID_ARGUMENT",dispatched=False,
                         expected=sorted(self.schemas[name]["required"]),corrections_left=0)
            log["rejection"] = "INVALID_ARGUMENT"
        else:
            if new:
                self.issued.add(rid)
                args = dict(args,request_id=rid)
            if name in WRITE:
                self.writes.add(fingerprint)
            log["dispatched"] = True
            value = f.dispatch(name,args)
            if new or name in STATUS:
                require(value.get("request_id") == args["request_id"], "RECEIPT_ID")
            if name == "forge_preview":
                require(value["result"]["dry_run"] is True and value["result"]["edit"] == args["edit"], "PREVIEW")
                self.previews.add(rid)
            elif name == "forge_plan":
                self.details.update(x["ref"] for x in value.get("details",{}).values())
            elif name in WRITE:
                self.previews.clear()
                self.details.clear()
                if name == "forge_apply" and not f.ack:
                    payload = value["result"]
                    require(payload.get("verified") is True, "UNVERIFIED")
                    for item in payload.get("objects",[payload]):
                        obj = item["object"]
                        require(uid(obj) and obj not in self.issued, "OBJECT_ID")
                        self.objects.add(obj)
        persist(result,dict(intent=O.digest(entry),value=value))
        return value
