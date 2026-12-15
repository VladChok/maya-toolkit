"""Private fixture bridge for the nine scheduled runs. No credential or model code."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
from uuid import UUID, uuid4
from route import B0, B1, C, E, FROZEN, O, PC, REPO, WORK, require

SOURCE = O.load(FROZEN/"evidence/pins.json")
RESULTS = WORK/"results"
ROUTE = "codex-chatgpt"


def folder(index):
    pair,case,arm=list(E.schedule(1))[index]
    path=RESULTS/ROUTE/pair/arm
    require(path.resolve()==path and path.drive.upper()=="D:", "WORKSPACE")
    return path


def setup(arm):
    root=REPO if arm=="B1" else PC.BASE
    sys.path[:0]=[str(root/"tools"),str(root/"scripts")]
    from maya_toolkit.code_mode.v1 import install
    require(Path(install.__file__).resolve()==root/"scripts/maya_toolkit/code_mode/v1/install.py",
            "INSTALLER_SOURCE_DRIFT")
    PC.check_source(root,SOURCE["arms"][arm]["runtime"])
    return root


def launch_private(host,arm,pin):
    # Prevent physical input, including Redo, until this disposable process exits.
    from unittest.mock import patch
    root=setup(arm)
    write=Path.write_text
    def guarded(path,content,*args,**kw):
        if path==host/"bootstrap.mel":
            code=json.loads(content.rstrip()[7:-2])
            prefix,sep,tail=code.partition("; from maya_toolkit.code_mode.v1")
            require(sep and repr(str(PC.HOOK)) in prefix,"OBSERVER")
            hook=Path(__file__).with_name("probe_hook.py")
            prefix+="; _pilot_input_guard=runpy.run_path("+repr(str(hook))+")['block_input']()"
            content="python("+json.dumps(prefix+sep+tail)+");"+chr(10)
        return write(path,content,*args,**kw)
    with patch.object(Path,"write_text",guarded):
        return PC.launch(root,host,arm,pin,False)


class Fixture(PC.Card):
    def __init__(self,index,expected):
        self.index=index
        self.launch_args=[str(Path(__file__).with_name("pilot.py")),"--host",str(index)]
        self.host=folder(index)
        self.obs=self.host/"bench-control"
        self.expected=expected
        self.proc=self.client=None
        self.before=None
        self.disk=None
        self.ids=set()
        _,case,arm=list(E.schedule(1))[index]
        super().__init__(case,arm,self.transport,self.commit)
        self.catalog=B1 if arm=="B1" else B0
        self.root=setup(arm)
        if arm=="B1":
            from maya_toolkit.code_mode.v1.b1.owner import submit
        else:
            from maya_toolkit.code_mode.v1.operator import submit
        self.submit=submit

    def wait(self,path,seconds):
        deadline=time.monotonic()+seconds
        while not path.is_file():
            require(self.proc.poll() is None and time.monotonic()<deadline,"FIXTURE_TIMEOUT")
            time.sleep(.08)
        return O.load(path)

    def open(self):
        from maya_toolkit.code_mode.p039.client import CodexClient
        require(not self.host.exists() and shutil.disk_usage(WORK).free>42*1024**3
                and shutil.disk_usage("C:/").free>5*1024**3,"STORAGE_OR_REPEAT")
        self.host.parent.mkdir(parents=True,exist_ok=True)
        with (self.host.parent/(self.arm+".log")).open("xb") as log:
            self.proc=subprocess.Popen([sys.executable,"-I","-B",*self.launch_args],stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        self.before=self.wait(self.obs/"ready.json",120)
        require(self.expected["fixture"]==O.digest(O.closure(self.host))
                and self.expected["start"]==O.start_digest(self.before,self.host),"START_DRIFT")
        self.disk={n:O.sha(self.host/n) for n in E.FILES[-3:]}
        manifest=O.load(self.host/"installer.json")["reactivated"]["active"]["manifest"]
        require(manifest==SOURCE["arms"][self.arm]["manifest"],"PACKAGE_DRIFT")
        if self.arm=="A":
            return
        grant="grant-inspect" if self.case=="S01" else ("grant-assembly" if self.arm=="B1" else "grant-model")
        require(self.submit(self.host,grant)["state"]=="DONE","GRANT")
        rel=Path(PC.B1 if self.arm=="B1" else "scripts/maya_toolkit/code_mode/v1")/"mcp.py"
        entry=self.host/"profile/forge-v1/releases/1.0.0"/rel
        require(O.sha(entry)==O.sha(self.root/rel),"ENTRY")
        self.client=CodexClient(self.host,entry,build=(PC.CODEX,C.P["codex_sha256"]))
        definitions=B1 if self.arm=="B1" else B0
        inventory=self.client.connect(self.host,definitions)
        require({t["name"]:t for t in inventory}==definitions and
                O.digest(definitions)==SOURCE["arms"][self.arm]["catalog"],"CATALOG")

    def transport(self,name,args):
        if self.arm=="A":
            xid=str(uuid4())
            tmp=self.obs/(xid+".tmp")
            PC.save(tmp,dict(exchange=xid,id=args.get("request_id",xid),tool=name,args=args))
            tmp.rename(self.obs/"request.json")
            return self.wait(self.obs/("reply-"+xid+".json"),30)["value"]
        reply=self.client.rpc("mcpServer/tool/call",dict(threadId=self.client.thread,server="forge_qa",
                                                     tool=name,arguments=args))
        require(not reply.get("isError"),"MCP_REJECTED")
        return json.loads(reply["content"][0]["text"])

    def commit(self,rid):
        if self.arm=="A":
            receipt=O.load(self.obs/("committed-"+rid+".json"))
            PC.save(self.host/"commit.json",receipt)
            return receipt["result"]["request_id"]==rid and receipt["result"]["state"]=="COMPLETED"
        records=[json.loads(x)["record"] for x in (self.host/"request-audit.jsonl").read_bytes().splitlines()]
        return len([r for r in records if r["request"]["operation"]=="model.apply"
                    and r["request"]["request_id"]==rid and r["state"]=="COMPLETED"
                    and r["result"]["verified"] is True])==1

    def dispatch(self,name,args):
        # Enforce the dynamic catalog again at the native boundary. Never silently retry a write.
        catalog={t["name"]:t["inputSchema"] for t in C.dynamic_catalog(self)}
        require(name in catalog and set(args)==set(catalog[name]["required"]),"TOOL_SCOPE")
        rid=args.get("request_id")
        if "request_id" in args:
            require(isinstance(rid,str) and str(UUID(rid))==rid,"REQUEST_ID")
        status=name in ("forge_status","direct_status")
        if self.ack:
            require(status and rid==self.ack["id"],"RECOVERY_ONLY")
        if status:
            require(rid in self.ids,"STATUS_ID")
        elif rid:
            require(rid not in self.ids,"DUPLICATE_ID")
            self.ids.add(rid)
        if name=="forge_preview":
            require(args["edit"]["kind"] in ("primitive.create","transform.set","assembly.create"),"EDIT_SCOPE")
        if name in ("forge_plan","forge_details"):
            exchange=str(uuid4())
            self.event("external","tool_send",tool=name,request_id=exchange)
            value=self.send(name,args)
            self.event("external","tool_result",tool=name,request_id=exchange,result=value)
            return value
        value=self.call(name,**args)
        require(value.get("state")=="COMPLETED" or
                (self.ack and not status and value.get("reason")=="RESPONSE_LOST"),"REQUEST_HOLD")
        return value

    def close(self):
        if not self.proc:
            return
        try:
            if self.client:
                self.client.close()
                require(self.client.proc.returncode==0,"MCP_EXIT")
        finally:
            if self.proc.poll() is None:
                try:
                    if self.before is not None or (self.host/"p04-port.json").is_file():
                        require(self.submit(self.host,"stop")["state"]=="DONE","STOP_HOLD")
                finally:
                    self.proc.wait(timeout=90 if self.before is not None else 325)
        require(not (self.host/"codex-grant.private").exists(),"GRANT_REMAINS")
        if self.disk is None:
            return None
        launch=O.load(self.host/"launch.json")
        ui=O.load(self.host/"ui-result.json")
        require(self.proc.returncode==0 and launch["status"]==ui["status"]=="PASS"
                and ui["initial"]==ui["final"] and all(launch[k] is True for k in
                ("pins_preserved","peers_preserved","child_gone","peer_listeners_preserved")),"HOST")
        require(all(O.sha(self.host/k)==v for k,v in self.disk.items()),"FILE_DRIFT")
        for n in ("ready.json","final.json","after-undo.json"):
            with (self.host/n).open("xb") as f:
                f.write((self.obs/n).read_bytes())
        return ui["native_calls"]
