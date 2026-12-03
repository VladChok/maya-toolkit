"""Windows-only closed fixtures. These tests use Python children and never start Maya."""
import json
import ctypes
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
if os.name=='nt':
    from code_mode_p032b_run import Tree, registered_listeners, spawn_worker
    from forge_process_witness import Witness, job_pids, exited_identity, image_name, Process


@unittest.skipUnless(os.name=='nt','Windows Job Object')
class ProcessWitnessTests(unittest.TestCase):
    def process(self,source):
        proc=subprocess.Popen([sys.executable,'-I','-B','-c',source],stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,
                              creationflags=subprocess.DETACHED_PROCESS)
        def finish():
            if not proc.stdin.closed:
                proc.stdin.close()
            try:
                proc.wait(10)
            finally:
                proc.stdout.close()
                proc.stderr.close()
        self.addCleanup(finish)
        return proc

    def observer(self,peers):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder=Path(tmp.name)
        scope=Witness(folder,peers)
        self.addCleanup(scope.close)
        return folder,scope

    def test_real_worker_is_sole_member_and_eof_does_not_launch(self):
        folder,scope=self.observer([])
        with (folder/'process.log').open('xb') as log:
            worker=spawn_worker(folder,folder,log)
            tree=Tree(worker)
            try:
                scope.begin(tree)
                self.assertEqual(job_pids(tree.handle),[worker.pid])
            finally:
                worker.stdin.close()
                worker.wait(8)
                scope.cleanup(tree)
        self.assertNotEqual(worker.returncode,0)
        self.assertFalse((folder/'GO.json').exists())

    def test_cleanup_only_owned_job_and_child(self):
        peer=self.process('input()')
        root=self.process("import sys,subprocess; input(); "
                          "p=subprocess.Popen([sys.executable,'-I','-c','import time;time.sleep(20)'],"
                          "creationflags=subprocess.DETACHED_PROCESS); "
                          "print(p.pid,flush=True); p.wait()")
        folder,scope=self.observer([peer.pid])
        tree=Tree(root)
        self.addCleanup(tree.close)
        scope.begin(tree)
        root.stdin.write('go\n')
        root.stdin.flush()
        child=int(root.stdout.readline())
        with self.assertRaisesRegex(RuntimeError,'HOST_OWNERSHIP_MISMATCH'):
            scope.identify_host(tree,peer.pid,Path(sys.executable))
        scope.identify_host(tree,child,Path(sys.executable))
        self.assertEqual(set(job_pids(tree.handle)),{root.pid,child})
        self.assertTrue(scope.sample(tree.handle))
        scope.cleanup(tree)
        self.assertFalse(scope.host.alive())
        self.assertTrue(scope.sample())
        trace=[json.loads(s) for s in (folder/'process-witness.jsonl').read_text().splitlines()]
        cleanup=next(row for row in trace if row['event']=='before_job_cleanup')
        self.assertEqual(set(cleanup['job_pids']),{root.pid,child})
        self.assertEqual(cleanup['peer_members'],[])
        self.assertIsNone(peer.poll())

    def test_observe_peer_natural_exit_with_handle(self):
        peer=self.process('import sys; input(); sys.exit(37)')
        folder,scope=self.observer([peer.pid])
        before=scope.peers[0].identity()
        peer.stdin.write('done\n')
        peer.stdin.flush()
        self.assertEqual(peer.wait(8),37)
        scope.observer.join(2)
        self.assertFalse(scope.observer.is_alive())
        trace=[json.loads(s) for s in (folder/'process-witness.jsonl').read_bytes().splitlines()]
        watched=[row for row in trace if row['event']=='peer_watch']
        self.assertEqual(watched[-1]['peers'][0]['exit_code'],37)
        self.assertFalse(scope.sample())
        after=scope.peers[0].state()
        self.assertEqual(after['created_filetime'],before['created_filetime'])
        self.assertEqual(after['exit_code'],37)
        self.assertGreaterEqual(after['exit_filetime'],before['created_filetime'])

    def test_peer_in_job_prevents_go_and_terminating_live_job(self):
        root=self.process('import sys; sys.stdin.read(); sys.exit(31)')
        folder,scope=self.observer([root.pid])
        tree=Tree(root)
        self.addCleanup(tree.close)
        with self.assertRaisesRegex(RuntimeError,'FOREIGN_PROCESS_IN_OWNED_JOB'):
            scope.begin(tree)
        # Only the synthetic root's own stdin controls its natural exit.
        import threading
        failures=[]
        def attempt():
            try:
                scope.cleanup(tree)
            except RuntimeError as exc:
                failures.append(str(exc))
        task=threading.Thread(target=attempt)
        task.start()
        import time
        try:
            end=time.monotonic()+4
            while 'cleanup_held' not in (folder/'process-witness.jsonl').read_text() and time.monotonic()<end:
                time.sleep(.02)
            self.assertTrue(task.is_alive())
            self.assertIsNone(root.poll())
        finally:
            root.stdin.close()
            task.join(5)
        self.assertEqual(root.wait(5),31)
        self.assertFalse(task.is_alive())
        self.assertTrue(failures)

    def test_listener_requires_exact_registration(self):
        lines=['TCP 127.0.0.1:62540 0.0.0.0:0 LISTENING 59036']
        self.assertTrue(registered_listeners(lines,59036,dict(port=62540,pid=59036)))
        for marker in (None,dict(port=62540,pid=123),dict(port=62541,pid=59036)):
            self.assertFalse(registered_listeners(lines,59036,marker))
        for address in ('0.0.0.0:62540','127.0.0.1:50007'):
            other=[lines[0].replace('127.0.0.1:62540',address)]
            self.assertFalse(registered_listeners(other,59036,dict(port=int(address.split(':')[1]),pid=59036)))

    def test_stale_job_list_requires_proof_of_exit(self):
        root=self.process('import sys; sys.stdin.read()')
        peer=self.process('import sys; sys.stdin.read(); sys.exit(37)')
        folder,scope=self.observer([peer.pid])
        tree=Tree(root)
        self.addCleanup(tree.close)
        scope.begin(tree)
        self.assertIsNone(exited_identity(peer.pid))
        with patch('forge_process_witness.job_pids',return_value=[root.pid,peer.pid]):
            with self.assertRaisesRegex(RuntimeError,'FOREIGN_JOB_LINEAGE'):
                scope.verify_members(tree.handle)
        peer.stdin.close()
        self.assertEqual(peer.wait(5),37)
        created=scope.peers[0].created
        self.assertEqual(exited_identity(peer.pid,created)['exit_code'],37)
        with self.assertRaisesRegex(RuntimeError,'EXIT_IDENTITY_MISMATCH'):
            exited_identity(peer.pid,created+1)
        with patch('forge_process_witness.job_pids',return_value=[root.pid,peer.pid]):
            self.assertEqual(scope.verify_members(tree.handle),[root.pid])
        events=[json.loads(l) for l in (folder/'process-witness.jsonl').read_bytes().splitlines()]
        self.assertTrue(any(row['event']=='job_member_already_exited' for row in events))
        scope.cleanup(tree)

    def test_image_query_retries_same_handle_or_holds(self):
        child=self.process('input()')
        folder,scope=self.observer([])
        handles=[]
        def early(handle,*args):
            handles.append(handle)
            if len(handles)==1:
                ctypes.set_last_error(5)
                return False
            return image_name(handle,*args)
        with patch('forge_process_witness.image_name',side_effect=early):
            proc=Process(child.pid,job_witness=scope.record)
        try:
            self.assertEqual(handles,[proc.handle,proc.handle])
            self.assertEqual(Path(proc.image),Path(sys.executable))
        finally:
            proc.close()
        def denied(*args):
            ctypes.set_last_error(5)
            return False
        with patch('forge_process_witness.image_name',side_effect=denied):
            with self.assertRaisesRegex(OSError,'QueryFullProcessImageName'):
                Process(child.pid,job_witness=scope.record)
        self.assertIsNone(child.poll())

    def test_unrelated_synthetic_sibling_blocked_by_lineage(self):
        root=self.process('import sys; sys.stdin.read()')
        sibling=self.process('import sys; sys.stdin.read(); sys.exit(23)')
        _,scope=self.observer([])
        tree=Tree(root)
        self.addCleanup(tree.close)
        scope.begin(tree)
        # Both are owned synthetic test fixtures. Simulate an erroneous assignment.
        self.assertTrue(tree.kernel.AssignProcessToJobObject(tree.handle,int(sibling._handle)))
        with self.assertRaisesRegex(RuntimeError,'FOREIGN_JOB_LINEAGE'):
            scope.sample(tree.handle)
        self.assertIsNone(sibling.poll())
        sibling.stdin.close()
        self.assertEqual(sibling.wait(5),23)
        scope.cleanup(tree)
