import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2] / 'scripts'))
from RizomBridge.link_worker import LinkWorker
class Client:
    def __init__(self, response):
        self.response=response
        self.calls=[]
    def Load(self,*a):
        self.calls.append("Load")
        if isinstance(self.response,Exception): raise self.response
        return self.response
    def Save(self,*a):
        self.calls.append("Save")
        return {"Data":{"PolySizes":[4]}}
    def Pack(self,*a):
        self.calls.append("Pack")
for reply in ({"Error":{"Msg":"Unrepairable","Topo3D":{"Errors":{"0":{"Fatal":True,"CustomMsg":"ERROR P1"}}}}},RuntimeError("Link down"),False):
    w=object.__new__(LinkWorker)
    client=Client(reply)
    w.client=client
    try: w.load("failed.fbx",[4],pack={"uv_set":"","options":{}})
    except RuntimeError as e: print(str(e))
    else: raise AssertionError("Failure accepted")
    assert client.calls==["Load"],client.calls
w=object.__new__(LinkWorker)
client=Client({})
w.client=client
w.pid=1
w.port=2
assert w.load("good.fbx",[4],pack={"uv_set":"","options":{}})["faces"]==1
assert client.calls==["Load","Save","Pack","Save"]
print("ZomLoad error/exception: no ZomSave and no Pack. Valid load: verified and packed.")
