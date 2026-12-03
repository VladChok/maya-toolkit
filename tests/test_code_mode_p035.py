"""Independent crash and recovery tests. No Maya, sockets or production files."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"tools")]
from maya_toolkit.code_mode.p031.reconciliation import Baseline, Executor, Journal, Principal, request_for
from maya_toolkit.code_mode.p031.registry import Denied
from maya_toolkit.code_mode.p033.client import OwnedClient
from maya_toolkit.code_mode.core import Fault


class CrashAndClientTests(unittest.TestCase):
    def test_actual_process_death_after_running_leaves_no_replay_authority(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            result=subprocess.run([sys.executable,"-I","-B",__file__,"crash",tmp],timeout=10)
            self.assertEqual(37,result.returncode)
            path=folder/"audit.jsonl"
            states=[json.loads(line)["record"]["state"] for line in path.read_bytes().splitlines()]
            self.assertEqual(["ACCEPTED","QUEUED","RUNNING"],states)
            self.assertEqual(b"1",(folder/"invocations").read_bytes())
            # A stale owner lock is fail-closed. Never delete or steal it. Forensic
            # recovery uses an isolated COPY of only the durable journal bytes.
            with self.assertRaises(FileExistsError):
                Journal(path)
            copy=folder/"forensic.jsonl"
            copy.write_bytes(path.read_bytes())
            journal=Journal(copy)
            try:
                executor=Executor(journal,lambda:None,{"scene.inspect":lambda:self.fail("replay")},isolated=True)
                request=json.loads((folder/"request.json").read_bytes())
                principal=Principal(request["session_id"],request["client_id"])
                self.assertEqual("UNKNOWN",executor.status(request["request_id"],principal)["state"])
                with self.assertRaisesRegex(Denied,"HELD"):
                    executor.submit(request,principal)
                with self.assertRaisesRegex(Denied,"HELD"):
                    executor.run_next()
            finally:
                journal.close()
            self.assertTrue(Path(str(path)+".owner").is_file())

    def test_lost_submit_response_only_queries_original_id(self):
        baseline=Baseline(str(uuid.uuid4()),str(uuid.uuid4()),1,str(uuid.uuid4()),"b"*64)
        client=object.__new__(OwnedClient)
        client.principal=Principal(baseline.session_id,str(uuid.uuid4()))
        calls=[]
        def receipt(operation, request):
            calls.append((operation,request["request_id"]))
            if operation=="submit":
                raise Fault("RPC_TRANSPORT_UNCONFIRMED")
            return dict(state="COMPLETED",checks="COMPLETE",preservation="PASS",result=7)
        client.receipt=receipt
        self.assertEqual(7,client.read("scene.inspect",baseline))
        self.assertEqual(["submit","status"],[op for op,_ in calls])
        self.assertEqual(calls[0][1],calls[1][1])

    def test_unknown_receipt_refuses_second_submission(self):
        base=Baseline(str(uuid.uuid4()),str(uuid.uuid4()),1,str(uuid.uuid4()),"c"*64)
        client=object.__new__(OwnedClient)
        client.principal=Principal(base.session_id,str(uuid.uuid4()))
        calls=[]
        def receipt(operation,request):
            calls.append(operation)
            return dict(state="UNKNOWN")
        client.receipt=receipt
        with self.assertRaisesRegex(Fault,"UNCONFIRMED"):
            client.read("scene.inspect",base)
        self.assertEqual(["submit"],calls)


def terminate_during_dispatch(folder):
    baseline=Baseline(str(uuid.uuid4()),str(uuid.uuid4()),1,str(uuid.uuid4()),"a"*64)
    principal=Principal(baseline.session_id,str(uuid.uuid4()))
    request=request_for(baseline,principal,"scene.inspect")
    (folder/"request.json").write_text(json.dumps(request))
    def abrupt_exit():
        with (folder/"invocations").open("xb") as stream:
            stream.write(b"1")
            stream.flush()
            os.fsync(stream.fileno())
        os._exit(37)
    executor=Executor(Journal(folder/"audit.jsonl"),lambda:baseline,{"scene.inspect":abrupt_exit},isolated=True)
    executor.submit(request,principal)
    executor.run_next()


if __name__=="__main__" and len(sys.argv)==3 and sys.argv[1]=="crash":
    terminate_during_dispatch(Path(sys.argv[2]))
