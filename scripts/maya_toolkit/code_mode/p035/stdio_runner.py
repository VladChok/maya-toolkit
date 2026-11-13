"""Disposable trusted-pipe handshake followed by unmodified MCP JSON-RPC messages."""
import json
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from maya_toolkit.code_mode.core import Fault, encoded
from maya_toolkit.code_mode.p02.audit import AuditStore
from maya_toolkit.code_mode.p02.bench_worker import GRANULAR_TOOL
from maya_toolkit.code_mode.p02.engine import Engine
from maya_toolkit.code_mode.p02.gateway import Gateway
from maya_toolkit.code_mode.p02.reducers import Findings, apply
from maya_toolkit.code_mode.p031.reconciliation import Baseline, Principal, digest
from maya_toolkit.code_mode.p033.client import OwnedClient
from maya_toolkit.code_mode.p035.ui import workload


class PipeClient(OwnedClient):
    """Only created by this operator's inherited stdin. No endpoint in MCP inputs."""
    def __init__(self, cfg, folder):
        # Host established this capability before creating the pipe worker. Both
        # independent credentials and the expected server baseline are required.
        self.origin,self.token,self.ticket = cfg["origin"],cfg["token"],cfg["ticket"]
        self.principal = Principal(**cfg["principal"])
        self.port = cfg["port"]
        if type(self.port) is not int or self.port in (17556,17557,45000,50007) or not 1024<=self.port<=65535:
            raise Fault("OWNED_ENDPOINT_REQUIRED")
        self.folder = folder
        self.pid = json.loads((folder/"GO.json").read_text())["child_pid"]
        if not self.available():
            raise Fault("P04_OWNERSHIP_RECEIPT_REQUIRED")
        self.expected = Baseline(**cfg["baseline"])
        if self.context()!=self.expected:
            raise Fault("BOOTSTRAP_CONTEXT_MISMATCH")

    def available(self):
        return json.loads((self.folder/"p04-port.json").read_text()) == {"pid":self.pid,"port":self.port}


def graph(count):
    plan=workload(count)
    plan["steps"][0]["tool"]="mesh.geometry"
    return plan


def server(cfg,out, *, client_cls=PipeClient):
    client=client_cls(cfg,out)
    audit=AuditStore(out/"stdio-audit")
    def read(tool,args):
        if tool!="mesh.geometry" or args:
            raise Fault("CAPABILITY_DENIED")
        return client.read("geometry.inspect",client.expected)[tool]
    engine=Engine(read,audit,identity=lambda:(client.principal.client_id,digest(client.context().wire())),
                  allowed=("mesh.geometry",),timeout=30)
    gateway=Gateway(engine,source="DISPOSABLE_MAYA_P04")
    state = None
    try:
        for line in sys.stdin.buffer:
            if len(line)>32768:
                raise Fault("MESSAGE_LIMIT")
            request=json.loads(line)
            params=request.get("params",{})
            if request.get("method")=="tools/call" and params.get("name")=="p02_qa_step":
                args=params["arguments"]
                idx,count=args["index"],args["case"]
                if set(args)!={"index","case"} or type(idx) is not int or type(count) is not int or count not in (20,50):
                    raise Fault("BOUNDED_STEP_REQUIRED")
                if idx==0:
                    state=(graph(count),{},Findings())
                plan,values,ledger=state
                if len(plan["steps"])!=count or idx!=len(values) or idx>=count:
                    raise Fault("DEPENDENCY_ORDER")
                step=plan["steps"][idx]
                if idx==0:
                    value=read("mesh.geometry",{})
                    ledger.observe("mesh.geometry",value)
                else:
                    value=apply(step["op"],[values[k] for k in step["inputs"]],step["spec"])
                values[step["id"]]=value
                data=dict(step=step["id"],value=value,coverage=ledger.summary())
                audit(dict(event="granular_step",step=step["id"],result=data))
                reply=dict(jsonrpc="2.0",id=request["id"],result=dict(isError=False,content=[
                    dict(type="text",text=encoded(data).decode())]))
            else:
                reply=gateway.handle(request)
                if request.get("method")=="tools/list":
                    reply["result"]["tools"].append(GRANULAR_TOOL)
            if reply is not None:
                sys.stdout.buffer.write(encoded(reply)+b"\n")
                sys.stdout.buffer.flush()
    finally:
        engine.close()
        audit.close()


def drive(cfg,out):
    client=PipeClient(cfg,out)
    proc=subprocess.Popen([sys.executable,"-I","-B",__file__,str(out),"server"],
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW)
    serial=0
    samples=[]
    def rpc(method,params):
        nonlocal serial
        serial+=1
        msg=dict(jsonrpc="2.0",id=serial,method=method,params=params)
        raw=encoded(msg)+b"\n"
        proc.stdin.write(raw)
        proc.stdin.flush()
        data=proc.stdout.readline(2*1024*1024)
        if not data.endswith(b"\n"):
            raise RuntimeError("INCOMPLETE_MCP_REPLY")
        reply=json.loads(data)
        if reply.get("id")!=serial or "error" in reply:
            raise RuntimeError("MCP_RESPONSE_BINDING")
        return reply["result"],len(raw),len(data)
    try:
        proc.stdin.write(encoded(cfg)+b"\n")
        proc.stdin.flush()
        rpc("initialize",dict(protocolVersion="2025-06-18",capabilities={},clientInfo=dict(name="native-qa",version="1")))
        proc.stdin.write(encoded(dict(jsonrpc="2.0",method="notifications/initialized"))+b"\n")
        proc.stdin.flush()
        definitions=rpc("tools/list",{})[0]["tools"]
        for count in (20,50):
            plan=graph(count)
            for mode in (("A","B","C") if count==20 else ("C","B","A")):
                texts,calls=[],[]
                sent=received=0
                start=time.perf_counter_ns()
                if mode=="A":
                    rows=client.read("geometry.inspect",client.expected)["mesh.geometry"]
                    texts.append(encoded(rows).decode())
                    calls.append(dict(operation="geometry.inspect"))
                    ledger=Findings()
                    ledger.observe("mesh.geometry",rows)
                    missing=ledger.summary()["findings"]["UNMAPPED_FACES"]
                    values={"source":rows}
                    for step in plan["steps"][1:]:
                        values[step["id"]]=apply(step["op"],[values[k] for k in step["inputs"]],step["spec"])
                    result=values["summary"]
                    (out/"geometry-operations.json").write_bytes(encoded({"mesh.geometry":rows}))
                else:
                    for idx in range(count if mode=="B" else 1):
                        args=(dict(name="p02_qa_step",arguments=dict(case=count,index=idx)) if mode=="B" else
                              dict(name="forge_p02_execute",arguments={"program":plan}))
                        reply,up,down=rpc("tools/call",args)
                        if reply["isError"]:
                            raise RuntimeError("MCP_TOOL_FAILED")
                        sent+=up
                        received+=down
                        calls.append(args)
                        texts.append(reply["content"][0]["text"])
                    data=json.loads(texts[-1])
                    result=data["value"] if mode=="B" else data["results"]["summary"]
                    missing=data["coverage"]["findings"]["UNMAPPED_FACES"]
                samples.append(dict(steps=count,mode=mode,latency_ms=(time.perf_counter_ns()-start)/1e6,
                    result=result,visible_text=texts,visible_calls=calls,request_wire_bytes=sent,response_wire_bytes=received,
                    unmapped_faces=missing,native_reads=1,model_calls=0,tool_outputs=len(texts)))
        proc.stdin.close()
        if proc.wait(timeout=5)!=0:
            raise RuntimeError("MCP_SERVER_EXIT")
        (out/"stdio-samples.json").write_bytes(encoded(dict(samples=samples,definitions=definitions)))
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
        proc.stdout.close()
        if not proc.stdin.closed:
            proc.stdin.close()


if __name__=="__main__":
    private=json.loads(sys.stdin.buffer.readline(8193))
    directory=Path(sys.argv[1]).resolve()
    if len(sys.argv)>2:
        server(private,directory)
    else:
        drive(private,directory)
        print("STDIO_NATIVE_PASS")
