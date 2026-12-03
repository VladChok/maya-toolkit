"""Coordinate consent and deterministic manual selection QA on two existing private Maya."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import threading
import time
from uuid import uuid4

QA=Path(__file__).resolve().parent
sys.path[:0]=[str(QA),str(QA.parent),str(QA.parents[1]/"scripts")]
from forge_live.authority import ARGS, OP, Refused
from forge_live.client import send
from forge_live.panel import run as panel, select
from forge_live_read_check import codex_read, legacy_job


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    pending=path.with_suffix(".tmp")
    pending.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding="utf-8")
    pending.replace(path)


def step(folder, name, text, **fields):
    save(folder/"step.json",dict(id=name,text=text,**fields))


def wait_for(path, timeout, session=None):
    until=time.monotonic()+timeout
    while time.monotonic()<until:
        if path.is_file():
            return read(path)
        if session and (session/"closed.json").is_file():
            raise RuntimeError("GRANT_CLOSED")
        time.sleep(.12)
    raise TimeoutError(path.stem)


class Room:
    def __init__(self, run, label):
        self.room=run.parent/label
        self.folder=run/label
        self.peer=read(run/"session.json")["peers"][label]
        assert select(self.room,self.peer["target"]["pid"])==self.peer
        self.connection=None
        self.cfg=None

    def connect(self):
        wait_for(self.folder/"owner-start.json",2700)
        old=set(self.room.glob("connection-*"))
        self.worker=threading.Thread(target=panel,args=(self.room,self.peer["target"]["pid"]),daemon=True)
        self.worker.start()
        until=time.monotonic()+12
        while time.monotonic()<until:
            new=[p for p in set(self.room.glob("connection-*"))-old if (p/"challenge.json").is_file()]
            if len(new)==1:break
            time.sleep(.1)
        else:raise RuntimeError("CHALLENGE_UNAVAILABLE")
        self.connection,=new
        self.code=read(self.connection/"challenge.json")["code"]
        step(self.folder,"confirm","Сверьте код "+self.code+" в маленьком окне FORGE P04 · "+self.room.name+
             ". При совпадении нажмите в нём «Подтвердить чтение для Codex».",code=self.code)
        self.config=self.connection/"reader.private.json"
        self.cfg=wait_for(self.config,66,self.connection)
        assert self.cfg["peer"]==self.peer

    def wire(self,action,rid,peer=None,**extra):
        return send(peer or self.peer,"client",self.cfg["secret"],dict(action=action,id=rid,grant=self.cfg["grant"],pair=self.cfg["pair"],**extra))

    def read_phase(self,name,instruction,expected):
        step(self.folder,name,instruction+" Затем нажмите «Сверить шаг».",code=self.code,expected=expected)
        observation=wait_for(self.folder/("observe-"+name+".json"),602,self.connection)
        rid=str(uuid4())
        job=self.folder/name
        job.mkdir()
        save(job/"intent.json",dict(request_id=rid,started_ns=time.monotonic_ns()))
        old=set(self.room.glob("snapshot-*.json"))
        result=codex_read(job,self.config,request_id=rid)
        new=set(self.room.glob("snapshot-*.json"))-old
        assert len(new)==1,"MISSING_OR_AMBIGUOUS_WITNESS"
        witness=read(new.pop())
        assert witness["main_thread"] and witness["equal"] and witness["before"]==witness["after"],"PRESERVATION"
        independently_observed=observation["selection_sha256"]
        assert witness["before"]["selection"]==independently_observed,"SELECTION_CHANGED_BETWEEN_OBSERVATIONS"
        assert result["state"]=="DELIVERED" and result["selection_count"]==observation["count"]==len(expected),"COUNT"
        assert self.wire("take",rid)==dict(state="DELIVERED",id=rid),"SECOND_CONSUMPTION"
        duplicate=refusal(lambda:self.wire("submit",rid,op=OP,args=ARGS))
        assert duplicate=="DUPLICATE_ID"
        save(job/"receipt.json",dict(request_id=rid,completed_ns=time.monotonic_ns(),result=result,
                                      witness=witness,observation=observation,duplicate=duplicate))
        return rid,witness["after"]

    def closed(self,rid):
        closure=wait_for(self.connection/"closed.json",15)
        assert not self.config.exists()
        denials={op:refusal(lambda:self.wire(op,rid)) for op in ("status","take")}
        assert set(denials.values())=={"CLIENT_AUTH"}
        key=read(self.room/"legacy.private.json")
        assert select(self.room,self.peer["target"]["pid"])==self.peer
        save(self.folder/"closure.json",dict(closure=closure,denials=denials,
                      legacy=legacy_job(self.peer,key["origin"],key["token"]),same_process_and_socket=True))

    def detach(self):
        if self.connection and not (self.connection/"closed.json").exists():
            (self.connection/"detach").touch(exist_ok=True)


def refusal(call):
    try:call()
    except Refused as exc:return str(exc)
    raise AssertionError("EXPECTED_REFUSAL")


def prepare(arena):
    peers={}
    for label in ("A","B"):
        room=arena/label
        peers[label]=select(room,read(room/"opened.json")["pid"])
        spec=read(room/"manifest.json")
        accepted="4bce550e10fb22fd5cb72d23b11b829d900ee22a4bae8d3ad6dfa2b7119a93be"
        assert spec["build"]==hashlib.sha256(json.dumps(spec["modules"],sort_keys=True).encode()).hexdigest()
        if spec["build"]!=accepted:
            # The only changed loaded module in P04.2 is the bounded close journal.
            normalized=dict(spec["modules"])
            current=(QA.parent/"forge_live/authority.py").read_bytes()
            assert normalized["forge_live.authority"]==hashlib.sha256(current).hexdigest()
            normalized["forge_live.authority"]="854669fb31c6b6596f4ba69bf9c47e86829e633af9ce245780fd91f71fc769e6"
            assert hashlib.sha256(json.dumps(normalized,sort_keys=True).encode()).hexdigest()==accepted
        assert all(hashlib.sha256((room/"vendor"/(n.rsplit(".",1)[-1]+".py")).read_bytes()).hexdigest()==v for n,v in spec["modules"].items())
    run=arena/("P042-"+uuid4().hex)
    run.mkdir()
    for label in peers:(run/label).mkdir()
    guide=run/"FORGE_P042.py"
    shutil.copyfile(QA/"p042_maya_guide.py",guide)
    save(run/"session.json",dict(peers=peers,guide=hashlib.sha256(guide.read_bytes()).hexdigest()))
    step(run/"B","start","Начните здесь. В B сверим независимое выделение. Кнопку разрешения нажимает владелец в исходном окне Maya.")
    step(run/"A","start","Нажмите «Начать проверку». После проверки B здесь появится ваш код для Maya A.")
    return run


def exercise(run):
    a,b=Room(run,"A"),Room(run,"B")
    try:
        b.connect()
        bset=["|top","|front","|P041_Test"]
        _,b_before=b.read_phase("b3","В Outliner окна B выделите с Ctrl три строки: top, front и P041_Test.",bset)
        step(b.folder,"wait","Оставьте выделение B как есть. Теперь перейдите в Maya A и начните проверку.")
        a.connect()
        a.read_phase("a0","В Maya A щёлкните по пустому месту в окне вида, чтобы снять выделение.",[])
        first,_=a.read_phase("a1","Выделите pCube1. Слегка передвиньте куб, поверните вид (Alt + левая кнопка мыши) и сохраните Test.ma (Ctrl+S).",["|pCube1"])
        assert refusal(lambda:a.wire("status",first,peer=b.peer))=="CLIENT_AUTH"
        a.read_phase("a2","В Outliner добавьте P041_Test к уже выделенному pCube1, удерживая Ctrl.",["|pCube1","|P041_Test"])
        last,_=a.read_phase("a_clear","Снимите выделение щелчком по пустому месту в окне вида.",[])
        step(a.folder,"revoke","В исходном окне FORGE P04 · A нажмите «Отозвать доступ».")
        click=wait_for(a.folder/"owner-revoke-click.json",602)
        a.closed(last)
        step(a.folder,"after","Доступ закрыт. Передвиньте куб и сохраните тот же файл (Ctrl+S). Затем нажмите «Сверить шаг».")
        final,b_after=b.read_phase("b_final","В B оставьте прежние три строки выделенными.",bset)
        assert b_before==b_after,"B_CHANGED_ACROSS_A_SESSION"
        b.detach()
        b.closed(final)
        step(b.folder,"done","Проверка B завершена. Доступ закрыт.")
        saved=wait_for(a.folder/"after.json",1800)
        assert saved["t_ns"]>click["t_ns"]
        step(a.folder,"done","Проверка A завершена. Доступ закрыт.")
        save(run/"outcome.json",dict(state="MANUAL_PASS",A=[0,1,2,0],B=[3,3],wrong_target="CLIENT_AUTH"))
    except Exception as exc:
        reason=str(exc) if isinstance(exc,(RuntimeError,AssertionError,TimeoutError)) else type(exc).__name__
        save(run/"outcome.json",dict(state="HOLD",reason=reason[:96]))
        for room in (a,b):
            step(room.folder,"hold","Проверка остановлена. Сохранённые результаты доступны организатору. Можно вернуться в чат.")
        raise
    finally:
        for room in (a,b):room.detach()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("prepare","run"))
    parser.add_argument("directory",type=Path)
    args=parser.parse_args()
    if args.action=="prepare":print(prepare(args.directory.resolve()))
    else:exercise(args.directory.resolve())
