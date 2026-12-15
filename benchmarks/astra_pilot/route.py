"""Astra subscription via the pinned Codex stdio server. CLI here never submits a turn."""
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import tomllib
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
WORK = REPO.parent
FROZEN = HERE.parent/"forge_b1"
sys.path[:0] = [str(FROZEN),str(REPO/"scripts"),str(HERE)]
import codex_replay as C
import evidence as E
import oracle as O
import private_control as PC
from evidence import require
from agent_r3 import catalog, INSTRUCTIONS

# Do not bind maya_toolkit in the launcher before the arm has selected its source.
# install() copies the package containing its own __file__, even after a sys.path change.
def read_catalogs():
    code = """import json,sys
sys.path.insert(0,sys.argv[1])
from maya_toolkit.code_mode.v1.mcp import DEFINITIONS as b0
from maya_toolkit.code_mode.v1.b1.mcp import DEFINITIONS as b1
print(json.dumps([b0,b1]))
"""
    return json.loads(subprocess.check_output(
        [sys.executable,"-I","-B","-c",code,str(REPO/"scripts")],timeout=15))


B0,B1=read_catalogs()

EMPTY = WORK/"empty"
PIN = "c30054e1e11e6362f1f4f30ae50b0100cfc37fc5c5ff47a81ba541532fbbd8ef"
OFF = "apps computer_use hooks plugins remote_plugin shell_tool unified_exec multi_agent multi_agent_v2 memories image_generation view_image sleep_tool tool_suggest code_mode mcp_connection_sharing".split()
POLICY = {"features."+k:False for k in OFF}
POLICY.update({"web_search":"disabled","notify":[],"analytics.enabled":False,
               "feedback.enabled":False,"model_reasoning_effort":"high",
               "project_doc_max_bytes":0,"model_provider":"openai"})
LIMIT = 11
WALL = 240


def card(arm,case):
    return SimpleNamespace(arm=arm,case=case,catalog=B1 if arm=="B1" else B0)


def overrides():
    # Use Codex's own credential store. No copying auth files or retrieving token values.
    config = Path.home()/".codex/config.toml"
    cfg = tomllib.loads(config.read_text(encoding="utf-8-sig")) if config.exists() else {}
    require(not any(k in cfg for k in ("model_providers","openai_base_url","chatgpt_base_url",
                                      "profile","model_catalog_json")), "CUSTOM_PROVIDER_HOLD")
    flags = dict(POLICY)
    for name in cfg.get("mcp_servers",{}):
        require(name.replace("_","").replace("-","").isalnum(), "SERVER_NAME")
        flags["mcp_servers."+name+".enabled"] = False
    return [x for k,v in flags.items() for x in ("-c",k+"="+json.dumps(v))]


class Server:
    def __init__(self):
        require(EMPTY.is_dir() and EMPTY.resolve()==EMPTY and not any(EMPTY.iterdir()), "EMPTY_WORKSPACE")
        require(O.sha(PC.CODEX)==C.P["codex_sha256"]==PIN, "CLIENT_PIN")
        env={k:v for k,v in os.environ.items() if k.upper() in
             ("SYSTEMROOT","WINDIR","SYSTEMDRIVE","PATH","PATHEXT","COMSPEC","LOCALAPPDATA",
              "APPDATA","USERPROFILE","HOMEDRIVE","HOMEPATH","TEMP","TMP")}
        exe=str(PC.CODEX)
        ver=subprocess.check_output([exe,"--version"],env=env,cwd=EMPTY,timeout=8).decode().strip()
        require(ver=="codex-cli 0.177.1","VERSION")
        self.proc=subprocess.Popen([exe,"app-server","--listen","stdio://",*overrides()],
            env=env,cwd=EMPTY,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW)
        self.inbox=queue.Queue()
        self.serial=0
        self.reader=threading.Thread(target=self._read,daemon=True)
        self.reader.start()

    def _read(self):
        try:
            for line in self.proc.stdout:
                self.inbox.put(json.loads(line))
        finally:
            self.inbox.put(None)

    def write(self,message):
        self.proc.stdin.write(O.canonical(message).encode()+b"\n")
        self.proc.stdin.flush()

    def get(self,end):
        require(time.monotonic()<end,"DEADLINE")
        try:
            msg=self.inbox.get(timeout=max(.01,end-time.monotonic()))
        except queue.Empty:
            raise TimeoutError("DEADLINE") from None
        require(msg is not None,"CLIENT_EOF")
        return msg

    def rpc(self,name,params,timeout=35):
        require(name in {"initialize","account/read","model/list","thread/start","mcpServerStatus/list",
                         "thread/unsubscribe","config/read","account/rateLimits/read"},"METHOD")
        self.serial+=1
        self.write(dict(id=self.serial,method=name,params=params))
        end=time.monotonic()+timeout
        while True:
            msg=self.get(end)
            if "method" in msg:
                require("id" not in msg and msg["method"] not in
                        ("error","model/rerouted","turn/started","item/tool/call"),"EARLY_EVENT")
                continue
            require(msg.get("id")==self.serial and "result" in msg,
                    "RPC "+name+" "+str(msg.get("error",{}).get("code")))
            return msg["result"]

    def start(self,run,record,expected,*,mock=False):
        init,ready,account,models=C.handshake()
        self.rpc(*init)
        self.write(dict(method=ready[0],params=ready[1]))
        a=self.rpc(*account)
        auth=(a.get("account") or {}).get("type")
        record.update(chatgpt=auth=="chatgpt",requires_auth=a.get("requiresOpenaiAuth"))
        require(auth=="chatgpt" and record["requires_auth"] is True,"CHATGPT_REQUIRED")
        m=self.rpc(*models)
        match=next((v for v in m["data"] if v["id"]==C.MODEL and v["model"]==C.MODEL and not v["hidden"]),None)
        record["advertised"]=bool(match)
        record["high"]=bool(match and any(e["reasoningEffort"]=="high" for e in match["supportedReasoningEfforts"]))
        require(record["high"],"MODEL_UNAVAILABLE")
        cfg=self.rpc("config/read",{"cwd":str(EMPTY),"includeLayers":False})["config"]
        flags=cfg.get("features") or {}
        record["features_disabled"]=[k for k in OFF if flags.get(k) is False]
        record["servers_enabled"]=sum(v.get("enabled",True) for v in (cfg.get("mcp_servers") or {}).values())
        require(not record["servers_enabled"] and not set(OFF)-set(record["features_disabled"]),"TOOL_CONFIG")
        quota=self.rpc("account/rateLimits/read",{})
        limits=quota["rateLimits"]
        windows=[limits.get(k) for k in ("primary","secondary") if limits.get(k)]
        require(quota.get("ordinaryUsageAllowed") is True and limits.get("limitId")=="codex"
                and not limits.get("rateLimitReachedType") and windows and
                all(0<=x["usedPercent"]<100 for x in windows) and
                (limits.get("credits") or {}).get("hasCredits") is False, "STANDARD_QUOTA_ONLY")
        record.update(ordinary_usage=True,extra_credits=False,used_percent=[x["usedPercent"] for x in windows])
        original=C.dynamic_catalog(run)
        tools=catalog(original) if not mock else original
        require(O.digest(tools)==expected,"CATALOG_DRIFT")
        params=C.thread_params(run,a,m,PC.CODEX,O.digest(original),EMPTY)
        params["dynamicTools"]=tools
        if not mock:
            params["developerInstructions"]=INSTRUCTIONS
        if mock:
            tools=tools[:1]
            require([t["name"] for t in tools]==["forge_inspect"],"MOCK_SCOPE")
            params["dynamicTools"]=tools
        params["config"]={"forced_login_method":"chatgpt","model_reasoning_effort":"high","web_search":"disabled"}
        params["baseInstructions"]="Use only the provided task tools. Never use other tools, external information or other agents."
        started=self.rpc("thread/start",params)
        record.update(model=started.get("model"),provider=started.get("modelProvider"),
                      tier=started.get("serviceTier"),effort=started.get("reasoningEffort"),
                      ephemeral=started["thread"]["ephemeral"],sandbox=started["sandbox"]["type"],
                      dynamic_tools=[t["name"] for t in tools],catalog_sha256=O.digest(tools),
                      history=len(started["thread"]["turns"]))
        require(not record["history"] and Path(started["cwd"])==EMPTY,"WORKSPACE")
        turn=C.turn_params(run.case,started)
        inventory=self.rpc("mcpServerStatus/list",dict(threadId=turn["threadId"],detail="full"))
        record["disabled_mcp_entries"]=len(inventory["data"])
        require(not inventory.get("nextCursor") and all(
            m["runtimeStatus"]=="disabled" and not m["tools"] and not m["resources"]
            and not m["resourceTemplates"] for m in inventory["data"]),"FOREIGN_MCP")
        record["enabled_mcp_tools"]=0
        return turn

    def close(self):
        try:
            self.proc.stdin.close()
        except BrokenPipeError:
            pass
        try:
            self.proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            self.proc.wait(timeout=8)
        self.reader.join(timeout=2)
        self.proc.stdout.close()
        return self.proc.returncode


def check():
    receipt=dict(status="HOLD",client=PIN,model_turns=0,maya=False)
    server=Server()
    try:
        run=card("B1","S01")
        turn=server.start(run,receipt,O.digest(C.dynamic_catalog(run)),mock=True)
        server.rpc("thread/unsubscribe",dict(threadId=turn["threadId"]))
        receipt["status"]="NO_TURN_PASS"
    except (ValueError,RuntimeError,TimeoutError) as exc:
        receipt["error"]=str(exc)[:90]
    finally:
        receipt["exit"]=server.close()
    print(O.canonical(receipt))
    return receipt


if __name__=="__main__":
    sys.exit(0 if check()["status"]=="NO_TURN_PASS" else 1)
