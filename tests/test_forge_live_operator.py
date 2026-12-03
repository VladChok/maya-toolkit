import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

TOOLS=Path(__file__).resolve().parents[1]/"tools"
sys.path.insert(0,str(TOOLS))
import forge_installation as base
from forge_live.operator import folder_for,seal,unknown
from forge_live.extension import RegisteredAuthority
from forge_live.authority import digest


class LiveLifecycleTests(unittest.TestCase):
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
