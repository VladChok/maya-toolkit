import json

from ..core import encoded
from ..p02.audit import AuditStore
from ..p033.ui import WireHost, schedule
from .adapter import CodeSession


class CodeHost(WireHost):
    def client_work(self):
        audit = AuditStore(self.out / "code-audit")
        code = None
        try:
            code = CodeSession(self.clients[0], audit)
            def call(name, args):
                response = code.gateway.handle(dict(jsonrpc="2.0", id=1, method="tools/call",
                    params=dict(name=name, arguments=args)))["result"]
                if response["isError"]:
                    raise RuntimeError(response["content"][0]["text"])
                return json.loads(response["content"][0]["text"])
            self.checks["schema"] = call("forge_p02_schema", {"name":"search"})
            runs = {}
            for label, program in inspector_programs().items():
                value = call("forge_p02_execute", {"program": program})
                ref = value["details"]["source"]["ref"]
                detail = call("forge_p02_details", {"ref":ref,"limit":1})
                runs[label] = dict(result=value, detail=detail, output_bytes=len(encoded(value)))
            self.checks["runs"] = runs
        finally:
            if code:
                code.close()
            audit.close()

    def verify_work(self):
        runs = self.checks["runs"]
        expected = sum(len(mesh["topology"][0]) for mesh in self.initial["meshes"].values())
        if runs["scene"]["result"]["results"]["summary"]["sum"] != expected:
            raise RuntimeError("POLYGON_COUNT_MISMATCH")
        shells = sum(values["shells"][0] for mesh in self.initial["meshes"].values()
                     for values in mesh["uv"].values())
        if runs["uv"]["result"]["results"]["summary"]["sum"] != shells:
            raise RuntimeError("UV_SHELL_COUNT_MISMATCH")
        material = runs["material"]["result"]
        if (material["coverage"]["findings"].get("STATUS_MISSING") != 1 or
            len(material["results"]["summary"]) != 1):
            raise RuntimeError("MISSING_TEXTURE_LOST")
        if len(self.native_calls) != 3 or any(not entry["detail"]["rows"] for entry in runs.values()):
            raise RuntimeError("DETAIL_OR_NATIVE_COUNT")


def inspector_programs():
    def aggregate(tool, field):
        return dict(version=2, steps=[dict(id="source", op="read", tool=tool),
            dict(id="summary", op="aggregate", inputs=["source"], spec={"field":field})], returns=["summary"])
    return {"scene":aggregate("scene.topology", "polygons"), "uv":aggregate("uv.metrics", "shells"),
            "material":dict(version=2, steps=[dict(id="source", op="read", tool="texture.status"),
                dict(id="present", op="filter", inputs=["source"],
                     spec=dict(field="status",predicate="eq",value="PRESENT")),
                dict(id="summary", op="select", inputs=["present"], spec={"fields":["node"]})], returns=["summary"])}


def start(request):
    schedule(request, CodeHost)
