"""Version-bound Live mode for a private Operator edition. No owned-process operations."""
import secrets
import sys
import time
from pathlib import Path
from uuid import uuid4

import forge_installation as base
from forge_pilot_setup import site_lock
from .authority import ABI, Refused, digest, require, uuid_text
from .client import send
from .windows import owns_socket,process_ended

TOOLS = Path(__file__).resolve().parents[1]
COHORT = Path(__file__).with_name("cohort.json")
CLOSED_REASON = {"MAYA_REVOKE":"Владелец отозвал доступ", "DOCUMENT_REPLACED":"Документ сменился",
                 "ABSOLUTE_EXPIRY":"Срок доступа истёк", "CONFIRMATION_EXPIRED":"Срок подтверждения истёк",
                 "HEARTBEAT_LOST":"Истёк срок связи с Operator", "PANEL_DETACH":"Operator отключён",
                 "EXTENSION_REMOVED":"Расширение отключено", "ORIGINAL_PROCESS_ENDED":"Выбранная Maya закрыта"}


def active(root):
    require(base.pilot_root(root) and base.permanent_kind(root) in (None,"PERMANENT_USER"), "INSTALLATION_SCOPE")
    target = base.read(root/"state.json")["active"]
    require(target and base.edition(root, target) == TOOLS.parent, "REOPEN_CURRENT_OPERATOR")
    return target


def peers(root):
    active(root)
    directory = base.plain(root/"settings/live-instances")
    result = []
    for folder in directory.glob("*"):
        if uuid_text(folder.name):
            try:
                result.append(instance(root, folder.name))
            except (OSError, ValueError, KeyError, TypeError):
                continue
    return result


def instance(root, epoch):
    require(uuid_text(epoch), "INSTANCE_ID")
    peer = base.read(root/"settings/live-instances"/epoch/"peer.json")
    target = peer["target"]
    state = base.read(root/"state.json")
    require(target["epoch"] == epoch and target["installation"] == base.identity(root)["id"]
            and target["abi"] == ABI and target["build"] == base.sha(COHORT)
            and target["edition"] == state["active"]["manifest"] and target["deployment"] == state["generation"]
            and allowed_ports(root,peer["receiver_port"],peer["port"])
            and all(owns_socket(target,p) for p in (peer["port"],peer["receiver_port"])), "INSTANCE_CHANGED")
    return peer


def allowed_ports(root, receiver, companion):
    if type(receiver) is not int or type(companion) is not int:
        return False
    kind=base.permanent_kind(root)
    if kind=="PERMANENT_USER":
        return (receiver,companion)==(17556,17557)
    return (kind is None and base.pilot_root(root) and receiver!=companion
            and all(1024<=port<=65535 and port not in (17556,17557,45000,50007) for port in (receiver,companion)))


def folder_for(root, pair):
    require(uuid_text(pair), "PAIR")
    # The old bootstrap's idle() enumerates every directory. Its owned-session
    # stop/recover parser accepts only a UUID and cannot seal this directory.
    return base.plain(root/"sessions"/("live-"+pair))


def publish(root, epoch):
    with base.lifecycle(root):
        edition = active(root)
        peer = instance(root, epoch)
        base.idle(root)
        pair = str(uuid4())
        folder = folder_for(root, pair)
        pending = base.plain(root/"settings"/("pending-live-"+pair))
        pending.mkdir()
        base.write(pending/"live.json",dict(pair=pair,peer=peer,edition=edition,created=time.time()))
        pending.rename(folder)
    return folder


def wire(root, meta, action, **fields):
    target = meta["peer"]["target"]
    registration = root/"settings/live-instances"/target["epoch"]
    key = base.plain(registration/"panel.private").read_text(encoding="ascii")
    return send(meta["peer"],"panel",key,dict(action=action,pair=meta["pair"],**fields))


def unknown(folder, reason):
    # The outcome is retained after later recovery. Never resubmit a read.
    if not (folder/"unknown.json").exists():
        base.write(folder/"unknown.json",dict(state="UNKNOWN",reason=reason,at=time.time()))
    base.plain(folder/"reader.private.json").unlink(missing_ok=True)


def seal(folder, reason):
    base.plain(folder/"reader.private.json").unlink(missing_ok=True)
    base.write(folder/"result.json",dict(state="CLOSED",reason=reason,at=time.time()))


def seal_host_closure(folder, meta):
    proof_path = folder/"host-closed.json"
    if not proof_path.is_file():
        return False
    proof = base.read(proof_path)
    require(proof["pair"] == meta["pair"] and proof["target"] == meta["peer"]["target"], "CLOSURE_BINDING")
    seal(folder,proof["reason"])
    return True


def detach(root, pair):
    folder = folder_for(root,pair)
    with site_lock(folder):
        if (folder/"result.json").is_file():
            return base.read(folder/"result.json")
        meta = base.read(folder/"live.json")
        require(meta["pair"] == pair, "SESSION_BINDING")
        base.write(folder/"closing.json",dict(at=time.time()))
        if process_ended(meta["peer"]["target"]):
            seal(folder,"ORIGINAL_PROCESS_ENDED")
            return base.read(folder/"result.json")
        if seal_host_closure(folder,meta):
            return base.read(folder/"result.json")
        # The host checks the durable closing marker under its authority lock
        # before every select. A delayed select cannot revive a fenced pair.
        try:
            reply = wire(root,meta,"detach")
            require(reply["state"] == "DISCONNECTED", "DETACH_ACK")
            reason = "HOST_DETACHED"
        except Refused as exc:
            if str(exc) != "STALE_PAIR":
                unknown(folder,str(exc))
                raise
            reason = "HOST_PAIR_CLOSED"
        except (OSError, ValueError, KeyError):
            unknown(folder,"HOST_UNCONFIRMED")
            raise
        seal(folder,reason)
        return base.read(folder/"result.json")


class Connection:
    def __init__(self, root, epoch):
        self.root = root
        self.folder = publish(root,epoch)
        self.meta = base.read(self.folder/"live.json")
        self.pair = self.meta["pair"]
        self.secret = secrets.token_hex(32)
        with site_lock(self.folder):
            try:
                reply = wire(root,self.meta,"select",client="codex",client_hash=digest(self.secret))
                require(reply["state"] == "CONFIRM_IN_MAYA", "SELECT_ACK")
            except Exception:
                unknown(self.folder,"SELECT_UNCONFIRMED")
                raise

    def heartbeat(self):
        with site_lock(self.folder):
            for name,state in (("result.json","CLOSED"),("closing.json","UNKNOWN"),("unknown.json","UNKNOWN")):
                if (self.folder/name).is_file():
                    return state
            try:
                if seal_host_closure(self.folder,self.meta):
                    return "CLOSED"
                reply = wire(self.root,self.meta,"heartbeat")
                require(reply["pair"] == self.pair, "PAIR")
                if reply["state"] == "READ_ONLY" and not (self.folder/"reader.private.json").exists():
                    base.write(self.folder/"reader.private.json",dict(peer=self.meta["peer"],secret=self.secret,
                               grant=reply["grant"],pair=self.pair))
                    if seal_host_closure(self.folder,self.meta):
                        return "CLOSED"
                return reply["state"]
            except Refused as exc:
                if str(exc) == "STALE_PAIR":
                    base.write(self.folder/"closing.json",dict(at=time.time()))
                    seal(self.folder,"HOST_PAIR_CLOSED")
                    return "CLOSED"
                unknown(self.folder,str(exc))
            except (ValueError,OSError,KeyError):
                unknown(self.folder,"HEARTBEAT_UNCONFIRMED")
            if seal_host_closure(self.folder,self.meta):
                return "CLOSED"
            return "UNKNOWN"

    def profile(self):
        cfg = base.plain(self.folder/"reader.private.json")
        require(cfg.is_file() and not (self.folder/"closing.json").exists(), "DISCONNECTED")
        return dict(command=str(Path(sys.executable).with_name("python.exe")),
                    args=["-I","-B",str(TOOLS/"forge_live/mcp_entry.py"),str(cfg)])
