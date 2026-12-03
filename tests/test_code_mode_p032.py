"""Independent queue-hook tests; these do not establish native UI evidence."""
import concurrent.futures
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from maya_toolkit.code_mode.p032.hook import ReadQueueHook
from maya_toolkit.code_mode.p032.ui_qa import HostQA


class HookTests(unittest.TestCase):
    def test_original_tick_precedes_one_read(self):
        calls=[]
        class Engine:
            def run_next(self): calls.append('read'); return 'receipt'
        hook=ReadQueueHook(lambda *args:calls.append('original'),Engine())
        self.assertEqual('receipt',hook(.4,.4))
        self.assertEqual(['original','read'],calls)

    def test_original_failure_prevents_read(self):
        calls=[]
        class Engine:
            def run_next(self): calls.append('read')
        def broken(*args): raise RuntimeError('original error')
        with self.assertRaises(RuntimeError): ReadQueueHook(broken,Engine())(.4,.4)
        self.assertEqual([],calls)

    def test_closed_hook_preserves_original_without_read(self):
        calls=[]
        class Engine:
            def run_next(self): calls.append('read')
        hook=ReadQueueHook(lambda *args:calls.append('original'),Engine()); hook.close()
        hook(.4,.4)
        self.assertEqual(['original'],calls)

    def test_thread_rejected_before_native_tick(self):
        calls=[]
        hook=ReadQueueHook(lambda *args:calls.append('original'),None)
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            with self.assertRaisesRegex(RuntimeError,'MAIN_THREAD_REQUIRED'):
                pool.submit(hook,.4,.4).result()
        self.assertEqual([],calls)

    def test_client_thread_baseline_uses_cache_without_maya_api(self):
        host=HostQA.__new__(HostQA)
        cached=object(); host.cached_baseline=cached
        host.oracle=lambda: (_ for _ in ()).throw(AssertionError('Maya must not be queried'))
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            self.assertIs(cached,pool.submit(host.baseline).result())

    def test_oracle_wrong_thread_denied_before_maya_import(self):
        host=HostQA.__new__(HostQA)
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            with self.assertRaisesRegex(RuntimeError,'MAYA_API_MAIN_THREAD_REQUIRED'):
                pool.submit(host.oracle).result()


if __name__=='__main__': unittest.main()
