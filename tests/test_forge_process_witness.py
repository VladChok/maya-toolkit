"""Windows-only closed fixtures. These tests use Python children and never start Maya."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
if os.name=='nt':
    from code_mode_p032b_run import Tree, registered_listeners
    from forge_process_witness import Witness, job_pids


@unittest.skipUnless(os.name=='nt','Windows Job Object')
class ProcessWitnessTests(unittest.TestCase):
    def process(self,source):
        proc=subprocess.Popen([sys.executable,'-I','-B','-c',source],stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,
                              creationflags=subprocess.CREATE_NO_WINDOW)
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

    def test_cleanup_only_owned_job_and_child(self):
        peer=self.process('input()')
        root=self.process("import sys,subprocess; input(); "
                          "p=subprocess.Popen([sys.executable,'-I','-c','import time;time.sleep(20)']); "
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
