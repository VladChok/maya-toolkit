"""P02 layout atomicity, held cleanup and controller-crash isolation on Windows."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import forge_installation as install


@unittest.skipUnless(os.name=='nt','P02 Windows layout')
class InstallationTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)
        self.root=self.path/'FORGE-P02-QA/FORGE'
        install.initialize(self.root)

    def package(self,version):
        p=self.path/(version+'.zip')
        files={f'tools/{n}.py':version.encode() for n in ('forge_p02_session','forge_p02_native','forge_owner')}
        spec=dict(abi=1,scope=install.SCOPE,version=version,source='0'*40,profile=install.PROFILE,
                  maya_api=20260300,transport='forge-control/1',files={n:hashlib.sha256(b).hexdigest() for n,b in files.items()})
        with zipfile.ZipFile(p,'x') as z:
            for name,data in files.items(): z.writestr(name,data)
            z.writestr('manifest.json',json.dumps(spec))
        return p,install.sha(p)

    def test_interrupted_switch_reuses_verified_edition(self):
        a=self.package('2.0.0-rc.1')
        b=self.package('2.0.0-rc.2')
        first=install.update(self.root,*a)
        setting=self.root/'settings/operator.json'
        setting.write_bytes(b'preserve')
        with patch.object(install,'switch',side_effect=OSError('interrupted')):
            with self.assertRaises(OSError): install.update(self.root,*b)
        self.assertEqual(install.read(self.root/'state.json'),first)
        second=install.update(self.root,*b)
        self.assertEqual(install.update(self.root,*b),second)
        self.assertEqual(install.rollback(self.root)['active'],first['active'])
        self.assertEqual(setting.read_bytes(),b'preserve')

    def test_wrong_pin_drift_and_held_session_block_changes(self):
        a=self.package('2.0.0-rc.1')
        b=self.package('2.0.0-rc.2')
        first=install.update(self.root,*a)
        with self.assertRaisesRegex(ValueError,'SHA256_MISMATCH'): install.update(self.root,b[0],'f'*64)
        with self.assertRaisesRegex(ValueError,'ISOLATED_LAYOUT'): install.initialize(self.path/'FORGE')
        session=self.root/'sessions'/'example'
        session.mkdir()
        with self.assertRaisesRegex(ValueError,'ACTIVE_OR_HELD'): install.update(self.root,*b)
        install.write(session/'result.json',dict(state='CLOSED'))
        (self.root/'releases/2.0.0-rc.1/tools/forge_owner.py').write_text('changed')
        with self.assertRaisesRegex(ValueError,'PAYLOAD_CHANGED'): install.update(self.root,*b)
        self.assertEqual(install.read(self.root/'state.json'),first)

    def test_full_manifest_includes_long_windows_path(self):
        sys.path.insert(0,str(ROOT/'scripts'))
        from maya_toolkit.code_mode.v1.install import file_map
        base=self.path/'payload'
        old=base
        while len(str(old))<270:
            old=old/'private-session-components'
        old.mkdir(parents=True)
        sample=old/'expected.patch'
        sample.write_bytes(b'original')
        self.assertEqual(file_map(base),{sample.relative_to(base).as_posix():install.sha(sample)})

    def test_losing_sole_controller_handle_preserves_the_synthetic_child(self):
        # Both processes are created by this test. The child exits on our pipe EOF.
        script="""import json,os,subprocess,sys
sys.path.insert(0,sys.argv[1])
from forge_p02_supervision import SupervisedJob
from forge_process_witness import Process
p=subprocess.Popen([sys.executable,'-c','import sys; sys.stdin.buffer.read(1)'],stdin=sys.stdin.buffer,
                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.DETACHED_PROCESS)
tree=SupervisedJob(p,memory_limit=256*1024**2,process_limit=4)
w=Process(p.pid)
assert w.member(tree.handle)
print(json.dumps(w.identity()),flush=True)
os._exit(23)
"""
        from forge_process_witness import Process
        with subprocess.Popen([sys.executable,'-B','-c',script,str(ROOT/'tools')],stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=subprocess.DETACHED_PROCESS) as owner:
            ident=json.loads(owner.stdout.readline())
            proc=Process(ident['pid'])
            try:
                self.assertEqual(owner.wait(timeout=10),23)
                self.assertEqual(proc.identity(),ident)
                self.assertTrue(proc.alive())
                owner.stdin.close()
                self.assertFalse(proc.alive(5000))
            finally:
                proc.close()

    def test_ambiguous_job_publishes_hold_and_drops_only_its_handle(self):
        from forge_p02_supervision import Supervision,SupervisedJob
        from forge_process_witness import Witness
        with subprocess.Popen([sys.executable,'-c','import sys; sys.stdin.read(1)'],stdin=subprocess.PIPE,
                              creationflags=subprocess.DETACHED_PROCESS) as child:
            tree=SupervisedJob(child,memory_limit=256*1024**2,process_limit=4)
            witness=Witness(self.path,[])
            try:
                witness.begin(tree)
                policy=Supervision(self.path,{},[])
                with patch.object(witness,'verify_members',side_effect=RuntimeError('ACTIVE_JOB_IDENTITY_UNKNOWN')):
                    with self.assertRaisesRegex(RuntimeError,'IDENTITY_UNKNOWN'):
                        witness.cleanup(tree,on_hold=policy.hold)
                self.assertIsNone(tree.handle)
                self.assertIsNone(child.poll())
                self.assertEqual(install.read(self.path/'launcher-hold.json')['state'],'HOLD')
                child.stdin.close()
                self.assertEqual(child.wait(timeout=5),0)
            finally:
                if tree.handle: tree.release_handle()
                if not child.stdin.closed: child.stdin.close()
                witness.close()


if __name__=='__main__': unittest.main()
