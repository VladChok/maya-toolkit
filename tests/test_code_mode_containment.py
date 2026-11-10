"""Actual Windows boundary tests on newly spawned synthetic children only."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'/'code_mode_vendor'))
from process_tree import Tree


@unittest.skipUnless(os.name == 'nt', 'Windows Job Object required')
class ContainmentTests(unittest.TestCase):
    def child(self, source):
        return subprocess.Popen([sys.executable, '-B', '-c', source], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW)

    def release(self, child):
        child.stdin.write(b'GO\n'); child.stdin.flush(); child.stdin.close(); child.stdin = None

    def test_memory_enforced_and_next_child_recovers(self):
        child = self.child("import sys; sys.stdin.readline(); chunks=[]\ntry:\n while True: chunks.append(bytearray(16*1024*1024))\nexcept MemoryError: print('MEMORY_LIMIT',flush=True)")
        tree = Tree(child, memory_limit=128*1024**2, process_limit=1)
        try:
            self.release(child)
            out, err = child.communicate(timeout=10)
            self.assertEqual(child.returncode, 0, err)
            self.assertIn(b'MEMORY_LIMIT', out)
        finally:
            tree.close()
            if child.poll() is None: child.kill(); child.wait()
        child = self.child("import sys; sys.stdin.readline(); print('RECOVERED',flush=True)")
        tree = Tree(child, memory_limit=128*1024**2, process_limit=1)
        try:
            self.release(child)
            out, err = child.communicate(timeout=10)
            self.assertEqual(child.returncode, 0, err)
            self.assertIn(b'RECOVERED', out)
        finally:
            tree.close()

    def test_deadline_kills_owned_child_before_late_write(self):
        with tempfile.TemporaryDirectory() as folder:
            marker = str(Path(folder)/'late.txt')
            source = "import sys,time,pathlib; sys.stdin.readline(); time.sleep(10); pathlib.Path(sys.argv[1]).write_text('LATE')"
            child = subprocess.Popen([sys.executable, '-B', '-c', source, marker], stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW)
            tree = Tree(child, memory_limit=128*1024**2, process_limit=1)
            try:
                self.release(child)
                with self.assertRaises(subprocess.TimeoutExpired): child.wait(timeout=.1)
            finally:
                tree.close()
                child.wait(timeout=5)
                child.stdout.close(); child.stderr.close()
            self.assertNotEqual(child.returncode, 0)
            self.assertFalse(Path(marker).exists())

    def test_extra_process_is_denied(self):
        source = "import sys,subprocess; sys.stdin.readline()\ntry: subprocess.run([sys.executable,'-c','pass'],check=True); print('ESCAPED')\nexcept OSError: print('CHILD_DENIED',flush=True)"
        child = self.child(source)
        tree = Tree(child, memory_limit=128*1024**2, process_limit=1)
        try:
            self.release(child)
            out, err = child.communicate(timeout=10)
            self.assertEqual(child.returncode, 0, err)
            self.assertIn(b'CHILD_DENIED', out)
            self.assertNotIn(b'ESCAPED', out)
        finally:
            tree.close()


if __name__ == '__main__': unittest.main()
