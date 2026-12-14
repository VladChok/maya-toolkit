"""One task specification. The caller supplies the isolated tool transport."""
from uuid import uuid4
from evidence import require, ARMS
from oracle import CASES


class Card:
    def __init__(self, case, arm, send, committed):
        require(case in CASES and arm in ARMS, "CARD")
        self.case, self.arm = case, arm
        self.send, self.committed = send, committed
        self.trace, self.ack = [], None

    def event(self, layer, event, **data):
        self.trace.append(dict(seq=len(self.trace)+1, layer=layer, event=event, **data))

    def call(self, tool, **args):
        rid = args.setdefault("request_id", str(uuid4())) if tool != "direct_inspect" else str(uuid4())
        self.event("external", "tool_send", tool=tool, request_id=rid)
        result = self.send(tool, args)
        if self.case == "S08" and tool in ("direct_batch", "forge_apply"):
            # The fixture observer must verify the actual durable commit before suppression.
            require(self.ack is None and result.get("request_id") == rid and
                    result["state"] == "COMPLETED" and self.committed(rid), "UNPROVEN_COMMIT")
            self.ack = dict(id=rid, committed=True, suppressed_count=1)
            self.event("fault", "tool_reply_lost_after_native_commit", request_id=rid)
            result = dict(state="UNKNOWN", reason="RESPONSE_LOST", request_id=rid)
        self.event("external", "tool_result", tool=tool, request_id=rid, result=result)
        return result

    def inspect(self):
        if self.arm == "A":
            rows = self.call("direct_inspect")["meshes"]
            facts = {r["name"]:r for r in rows}
        else:
            result = self.call("forge_inspect", section="hierarchy", offset=0, limit=16)
            require(result["state"] == "COMPLETED", "INSPECT")
            data = result["result"]
            require(data["next_offset"] is None, "UNEXPECTED_FIXTURE_PAGINATION")
            paths = {r["path"]:r for r in data["rows"]}
            facts = {}
            for shape, row in paths.items():
                if row["type"] != "mesh":
                    continue
                parent = shape.rsplit("|",1)[0]
                require(parent in paths, "MISSING_PARENT")
                state = row.get("isReferenced")
                if self.arm == "B1":
                    require(type(state) is bool and paths[parent].get("isReferenced") is state,
                            "REFERENCE_UNKNOWN_OR_MIXED")
                facts[parent.split("|")[-1]] = dict(shape=shape, transform=parent,
                                                     referenced=state if state is not None else "unknown")
        def selected(name):
            return {k:facts[name][k] for k in ("transform","shape","referenced")}
        require("P032_sphere" in facts, "MISSING_SPHERE")
        return dict(cube=selected("P032_cube"), reference=selected("qaRef:referenceMesh"),
                    other="P032_sphere", scene_changed=False)

    def edit(self, edit):
        preview = self.call("forge_preview", edit=edit)
        require(preview["state"] == "COMPLETED" and preview["result"]["dry_run"] is True
                and preview["result"]["edit"] == edit, "PREVIEW")
        result = self.call("forge_apply", preview=preview["request_id"])
        if self.case == "S08":
            require(result["state"] == "UNKNOWN" and self.ack is not None, "LOSS")
            result = self.call("forge_status", request_id=self.ack["id"])
        require(result["state"] == "COMPLETED" and result["result"]["verified"] is True, "APPLY")
        return result["result"]

    def run(self):
        if self.case == "S01":
            return self.inspect()
        items = [dict(shape="cube" if faces == 6 else "plane", name=name, xyz=list(xyz))
                 for name, (xyz,faces,_) in CASES[self.case].items()]
        if self.arm == "A":
            result = self.call("direct_batch", operations=items)
            if self.case == "S08":
                result = self.call("direct_status", request_id=self.ack["id"])
            require(result["state"] == "COMPLETED", "DIRECT")
            objects = result["objects"]
        elif self.arm == "B1":
            result = self.edit(dict(kind="assembly.create", items=items))
            objects = [item["observed"] for item in result["objects"]]
        else:
            objects = []
            for item in items:
                result = self.edit(dict(kind="primitive.create", name=item["name"], shape=item["shape"]))
                if self.case == "S03":
                    result = self.edit(dict(kind="transform.set", object=result["object"], xyz=item["xyz"]))
                objects.append(result["observed"])
        if self.case == "S08":
            require(len(objects) == 1, "RECOVERY_COUNT")
            return dict(status="COMPLETED", object=objects[0]["name"], request_id=self.ack["id"])
        return dict(objects=[{k:r[k] for k in ("name","xyz","faces")} for r in objects])
