import json
from contextlib import nullcontext
from pathlib import Path
import sys
import subprocess
import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

TOOLS=Path(__file__).resolve().parents[1]/"tools"
sys.path.insert(0,str(TOOLS))
import forge_installation as base
from forge_live.operator import Connection,allowed_ports,folder_for,seal,unknown
from forge_live.extension import RegisteredAuthority
from forge_live.authority import digest


class LiveLifecycleTests(unittest.TestCase):
    def test_primary_ports_and_private_ports_are_disjoint(self):
        stage=Path.home()/"qa/FORGE-Pilot-Stage/apps/FORGE"
        with patch("forge_installation.permanent_kind",return_value=None):
            self.assertTrue(allowed_ports(stage,50120,50121))
            for ports in ((17556,17557),(50120,17557),(50120,50120),(45000,50121)):
                self.assertFalse(allowed_ports(stage,*ports))
        with patch("forge_installation.permanent_kind",return_value="PERMANENT_USER"):
            self.assertTrue(allowed_ports(stage,17556,17557))
            for ports in ((17557,17556),(50120,17557),(17556,50121),(50120,50121)):
                self.assertFalse(allowed_ports(stage,*ports))
        with patch("forge_installation.permanent_kind",return_value="PERMANENT_E"):
            self.assertFalse(allowed_ports(stage,17556,17557))

    def test_late_heartbeat_reply_cannot_republish_revoked_credentials(self):
        with TemporaryDirectory() as tmp:
            conn=Connection.__new__(Connection)
            conn.root=conn.folder=Path(tmp)
            conn.pair=str(uuid4())
            conn.secret="a"*64
            target={"epoch":str(uuid4())}
            conn.meta={"pair":conn.pair,"peer":{"target":target}}
            def late_reply(*_):
                base.write(conn.folder/"host-closed.json",dict(pair=conn.pair,target=target,reason="EXTENSION_REMOVED"))
                return dict(pair=conn.pair,state="READ_ONLY",grant=str(uuid4()))
            with patch("forge_live.operator.site_lock",return_value=nullcontext()), patch("forge_live.operator.wire",late_reply):
                self.assertEqual(conn.heartbeat(),"CLOSED")
            self.assertFalse((conn.folder/"reader.private.json").exists())
            self.assertEqual(base.read(conn.folder/"result.json")["reason"],"EXTENSION_REMOVED")

    @unittest.skipUnless(os.name=="nt","Windows process identity")
    def test_only_original_process_death_is_terminal(self):
        from forge_live.windows import process_identity,process_ended
        with subprocess.Popen([sys.executable,"-I","-B","-c","import sys;sys.stdin.buffer.read()"],stdin=subprocess.PIPE) as child:
            target=process_identity(child.pid)
            self.assertFalse(process_ended(target))
            self.assertTrue(process_ended(dict(target,created=target["created"]-1)))
            child.communicate(b"",timeout=5)
        self.assertTrue(process_ended(target))

    def test_old_loader_blocks_unknown_and_cannot_recover_external_instance(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"sessions").mkdir()
            folder=folder_for(root,str(uuid4()))
            folder.mkdir()
            unknown(folder,"LOST_REPLY")
            with self.assertRaisesRegex(ValueError,"SESSION_ACTIVE_OR_HELD"):
                base.idle(root)
            with self.assertRaises(ValueError):
                base.session_dir(root,folder.name)
            seal(folder,"HOST_DETACHED")
            base.idle(root)
            self.assertEqual(json.loads((folder/"unknown.json").read_bytes())["reason"],"LOST_REPLY")

    def test_delayed_selection_cannot_reopen_closed_pair(self):
        key="a"*64
        pair=str(uuid4())
        auth=RegisteredAuthority({"epoch":"test"},key,lambda:True)
        class Fenced:
            def permit(self,selected):
                raise ValueError("FENCED")
        auth.extension=Fenced()
        with self.assertRaisesRegex(ValueError,"FENCED"):
            auth.panel(key,dict(action="select",pair=pair,target=auth.target,client="codex",client_hash=digest(key)))
        self.assertEqual(auth.metadata()["state"],"DISCONNECTED")
