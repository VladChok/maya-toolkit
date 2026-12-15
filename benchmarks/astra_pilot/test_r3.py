"""Synthetic boundary tests. No Maya or model."""
import sys
from pathlib import Path
import tempfile
from unittest import TestCase,main
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pilot as p
import fixture as f
from agent_r3 import Interface, catalog, uid
from test_route import Fake,trace

READ=dict(section="hierarchy",offset=0,limit=16)
ITEM=dict(shape="cube",name="Forge_Test",xyz=[0,0,0])
EDIT=dict(edit=dict(kind="primitive.create",name="Forge_Test",shape="cube"))


class Boundary(TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=p.WORK/"temp")
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.calls=[]
        self.obj=str(uuid4())
        self.init(1)

    def init(self,i):
        with patch.object(f,"setup"):
            self.f=f.Fixture(i,{})
        self.f.send=self.send
        self.f.committed=lambda rid:True
        path=self.folder/str(uuid4())
        path.mkdir()
        self.driver=Interface(path,str(uuid4()),"turn",catalog(p.C.dynamic_catalog(self.f)),self.f)

    def send(self,name,args):
        self.calls.append((name,args))
        value=dict(state="COMPLETED")
        if "request_id" in args:
            value["request_id"]=args["request_id"]
        if name=="forge_preview":
            value["result"]=dict(dry_run=True,edit=args["edit"])
        if name=="forge_apply":
            value["result"]=dict(verified=True,object=self.obj)
        return value

    def call(self,name,args,cid=None):
        self.log={}
        return self.driver(name,args,cid or str(uuid4()),self.log)

    def test_scope(self):
        old=p.O.load(p.HERE/"block-01-r2.json")
        for a,b in zip(old["rows"],p.frozen()["rows"],strict=True):
            self.assertTrue(all(a[k]==b[k] for k in ("prompt_sha256","arm","case","tools","ordinal")))
            self.assertTrue(all(a["pins"][k]==b["pins"][k] for k in ("runtime","client","oracle")))
            self.assertNotEqual(a["pins"]["driver"],b["pins"]["driver"])

    def test_new_each_arm(self):
        for i in (1,2,3,4,5):
            self.init(i)
            name,args=("direct_batch",dict(operations=[ITEM])) if i==5 else ("forge_inspect",READ)
            r=self.call(name,args)
            self.assertTrue(uid(r["request_id"]))
            self.assertEqual(self.calls[-1][1]["request_id"],r["request_id"])
            self.assertEqual(len(list(self.driver.folder.glob("*.receipt"))),1)

    def test_malformed_and_omitted(self):
        bad=self.call("forge_inspect",dict(READ,request_id="bad"))
        self.assertFalse(bad["dispatched"])
        self.assertFalse(self.calls)
        self.assertTrue(uid(self.call("forge_inspect",READ)["request_id"]))
        with self.assertRaisesRegex(ValueError,"CORRECTION_LIMIT"):
            self.call("forge_inspect",dict(READ,limit=17))

    def test_duplicate_call(self):
        r=self.call("forge_inspect",READ,"x")
        self.assertEqual(r,self.call("forge_inspect",READ,"x"))
        self.assertTrue(self.log["reconciled"])
        with self.assertRaisesRegex(ValueError,"COLLISION"):
            self.call("forge_inspect",dict(READ,offset=2),"x")
        self.assertEqual(len(self.calls),1)

    def test_duplicate_write(self):
        self.init(5)
        data=dict(operations=[ITEM])
        r=self.call("direct_batch",data,"batch")
        self.assertEqual(r,self.call("direct_batch",data,"batch"))
        with self.assertRaisesRegex(ValueError,"REPLAY"):
            self.call("direct_batch",data)
        self.assertEqual(len(self.calls),1)

    def test_unknown_never_redispatched(self):
        self.init(5)
        self.f.send=lambda n,a:dict(state="UNKNOWN")
        with self.assertRaisesRegex(ValueError,"REQUEST_HOLD"):
            self.call("direct_batch",dict(operations=[ITEM]),"x")
        with self.assertRaisesRegex(ValueError,"UNRESOLVED"):
            self.call("direct_batch",dict(operations=[ITEM]),"x")

    def test_cross_session_and_stale(self):
        self.init(3)
        rid=self.call("forge_preview",EDIT)["request_id"]
        self.init(3)
        for name,args in (("forge_status",dict(request_id=rid)),("forge_apply",dict(preview=rid)),
                          ("forge_apply",dict(preview="bad")),("forge_status",{}),
                          ("forge_preview",dict(edit=dict(kind="transform.set",object=self.obj,xyz=[1,2,3])))):
            with self.assertRaises(ValueError):
                self.call(name,args)
        self.assertEqual(len(self.calls),1)

    def test_b0_real_references(self):
        self.init(3)
        rid=self.call("forge_preview",EDIT)["request_id"]
        r=self.call("forge_apply",dict(preview=rid))
        self.call("forge_preview",dict(edit=dict(kind="transform.set",object=r["result"]["object"],xyz=[1,2,3])))
        with self.assertRaisesRegex(ValueError,"STALE_PREVIEW"):
            self.call("forge_apply",dict(preview=rid))

    def test_id_collision(self):
        r=self.call("forge_inspect",READ)
        with patch("agent_r3.uuid4",return_value=r["request_id"]),self.assertRaisesRegex(ValueError,"ID_COLLISION"):
            self.call("forge_inspect",READ)

    def test_lost_ack_all_arms(self):
        for i in (6,7,8):
            self.init(i)
            if i==7:
                reply=self.call("direct_batch",dict(operations=[ITEM]))
            else:
                edit=dict(edit=dict(kind="assembly.create",items=[ITEM])) if i==6 else EDIT
                rid=self.call("forge_preview",edit)["request_id"]
                reply=self.call("forge_apply",dict(preview=rid))
            self.assertEqual(reply["state"],"UNKNOWN")
            status="direct_status" if i==7 else "forge_status"
            with self.assertRaisesRegex(ValueError,"RECOVERY_ONLY"):
                self.call(status,dict(request_id=str(uuid4())))
            r=self.call(status,dict(request_id=reply["request_id"]))
            self.assertEqual(r["request_id"],reply["request_id"])

    def test_budget_includes_rejected(self):
        events=trace()
        events[2]["params"]["arguments"]=dict(READ,request_id="malformed")
        events.insert(3,dict(events[2],params=dict(events[2]["params"],arguments=READ,callId="new")))
        met={}
        with self.assertRaisesRegex(ValueError,"TOOL_DENIED"):
            p.run_turn(Fake(events),dict(threadId="a"),{"forge_inspect"},None,met,limit=1,adapter=lambda *_:self.driver)
        self.assertEqual(len(met["tools"]),1)
        self.assertFalse(self.calls)


if __name__=="__main__":
    main()
