import json
import math
import time

from ..core import encoded
from ..p02.audit import AuditStore
from ..p02.engine import Engine
from ..p02.gateway import Gateway
from ..p02.reducers import Findings, apply
from ..p02.workloads import program
from ..p033.ui import WireHost, schedule
from ..p034.adapter import CodeSession


def workload(count):
    graph = program(count, "scene.topology")
    # Scale the actual filters to the manufactured topology distribution.
    for step in graph["steps"]:
        if step["op"] == "filter":
            step["spec"]["value"] //= 4
    return graph


class BenchHost(WireHost):
    def setup_plugin(self, cmds):
        super().setup_plugin(cmds)
        for index in range(5):
            cmds.polyPlane(name=f"benchPlane{index}", subdivisionsX=15+index, subdivisionsY=15+index)
        cmds.polyUVSet("benchPlane0",create=True,uvSet="unmapped")

    def native(self, operation):
        result = super().native(operation)
        if operation != "geometry.inspect":
            return result
        # Benchmark-only bounded extension on a generated fixture. Product RPC
        # never exposes this point table or takes arbitrary mesh selectors.
        import maya.api.OpenMaya as om
        metrics = self.reader_bridge("uv.metrics", {})
        geometry = []
        count = 0
        for topology in result["scene.topology"]:
            path = topology["path"]
            item = om.MSelectionList()
            item.add(path)
            fn = om.MFnMesh(item.getDagPath(0))
            count += fn.numVertices
            if count > 2400:
                raise RuntimeError("GEOMETRY_POINT_LIMIT")
            points = [[p.x,p.y,p.z] for p in fn.getPoints()]
            uv = [r for r in metrics if r["path"]==path]
            geometry.append(dict(**topology, points=points, errors=sorted({e for r in uv for e in r["errors"]}),
                                 unmapped_faces=sum(r["unmapped_faces"] for r in uv), overlap="NOT_CHECKED"))
        result["mesh.geometry"] = geometry
        return result

    def client_work(self):
        audit = AuditStore(self.out / "benchmark-audit")
        code = None
        try:
            client = self.clients[0]
            baseline = client.context()
            from ..p031.reconciliation import digest
            code = Engine(lambda tool,args:client.read("geometry.inspect", baseline)["mesh.geometry"],
                          audit,identity=lambda:(client.principal.client_id,digest(client.context().wire())),
                          allowed=("mesh.geometry",),timeout=30)
            gateway = Gateway(code,source="OWNED_NATIVE_GEOMETRY_BENCHMARK")
            samples = []
            for count in (20, 50):
                modes = ("A","B","C") if count == 20 else ("C","B","A")
                plan = workload(count)
                plan["steps"][0]["tool"]="mesh.geometry"
                for mode in modes:
                    visible = []
                    start = time.perf_counter_ns()
                    if mode == "C":
                        args = {"program":plan}
                        res = gateway.handle(dict(jsonrpc="2.0", id=1, method="tools/call",
                            params={"name":"forge_p02_execute","arguments":args}))["result"]
                        if res["isError"]:
                            raise RuntimeError(res["content"][0]["text"])
                        visible.append(res["content"][0]["text"])
                        answer = json.loads(visible[-1])["results"]["summary"]
                        missing = json.loads(visible[-1])["coverage"]["findings"].get("UNMAPPED_FACES")
                    else:
                        rows = client.read("geometry.inspect", baseline)["mesh.geometry"]
                        if "point_count" not in self.checks:
                            self.save("geometry-operations.json",{"mesh.geometry":rows})
                            self.checks["point_count"] = sum(len(row["points"]) for row in rows)
                        values = {}
                        ledger = Findings()
                        ledger.observe("mesh.geometry", rows)
                        missing = ledger.summary()["findings"].get("UNMAPPED_FACES")
                        for step in plan["steps"]:
                            value = rows if step["op"] == "read" else apply(step["op"],
                                [values[key] for key in step["inputs"]],step["spec"])
                            values[step["id"]] = value
                            if mode == "A" and step["op"] == "read":
                                visible.append(encoded(value).decode())
                            if mode == "B":
                                # Same granular content shape as bench_worker.
                                visible.append(encoded(dict(step=step["id"],value=value,coverage=ledger.summary())).decode())
                        answer = values["summary"]
                    elapsed = (time.perf_counter_ns()-start)/1e6
                    samples.append(dict(steps=count,mode=mode,latency_ms=elapsed,result=answer,
                        visible_text=visible,model_calls=0,tool_outputs=len(visible),native_reads=1,
                        unmapped_faces=missing))
            self.checks["samples"] = samples
        finally:
            if code:
                code.close()
            audit.close()

    def verify_work(self):
        all_faces = [len(m["topology"][0]) for m in self.initial["meshes"].values()]
        for sample in self.checks["samples"]:
            cutoff = (sample["steps"]-3)*5
            faces = [n for n in all_faces if n >= cutoff]
            result = sample["result"]
            if (result["sum"],result["count"],result["min"],result["max"]) != (
                    sum(faces),len(faces),min(faces,default=None),max(faces,default=None)):
                raise RuntimeError("BENCHMARK_ORACLE_MISMATCH")
            if sample["unmapped_faces"] != 225:
                raise RuntimeError("FILTERED_UV_FINDING_LOST")
        if len(self.native_calls) != 6:
            raise RuntimeError("BENCHMARK_NATIVE_COUNT")
        self.result.update(mesh_instances=len(all_faces), polygons=sum(all_faces), benchmark_samples=6)


def start(request):
    schedule(request, BenchHost)
