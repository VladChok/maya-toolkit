import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from code_mode_p037_recovery import proof, RecoverableJournal, Denied
from maya_toolkit.code_mode.p031.reconciliation import Baseline, Executor, Principal, request_for, digest


class CrashTests(unittest.TestCase):
    def test_real_owner_death_whole_journal_and_no_replay(self):
        with tempfile.TemporaryDirectory() as folder:
            result = proof(Path(folder))
            self.assertEqual([r['observed'] for r in result.values()], ['UNKNOWN','UNKNOWN','COMPLETED'])

    def test_torn_tail_and_invalid_transition_fail_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'receipts'
            journal = RecoverableJournal(path)
            ctx = Baseline(str(uuid4()),str(uuid4()),0,str(uuid4()),'f'*64)
            principal = Principal(ctx.session_id,str(uuid4()))
            engine = Executor(journal, lambda:ctx, {'diagnostics.snapshot':lambda:7}, isolated=True)
            engine.submit(request_for(ctx,principal),principal)
            journal.close()
            lines = path.read_text().splitlines()
            entry = json.loads(lines[1])
            entry.pop('sha256')
            entry['record']['state'] = 'COMPLETED'
            entry['sha256'] = digest(entry)
            path.write_text(lines[0]+'\n'+json.dumps(entry)+'\n')
            with self.assertRaisesRegex(Denied,'JOURNAL_LINEAGE'):
                RecoverableJournal(path)
            path.write_bytes(path.read_bytes()+b'{')
            with self.assertRaisesRegex(Denied,'JOURNAL_INCOMPLETE'):
                RecoverableJournal(path)

    def test_invalid_recovery_preserves_both_dirty_owner_and_original_journal_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            case = proof(root)['RUNNING']
            path = root/'RUNNING'/'receipts'
            lease = path.with_suffix('.lease')
            inode = lease.stat().st_ino
            dirty = json.dumps(dict(owner=case['original_owner'],open=True),separators=(',',':')).encode()
            # Restore the exact previously open ownership metadata on this same
            # fixture inode. Repeated recovery must never replace it or the bytes.
            lease.write_bytes(dirty)
            valid = path.read_bytes()
            def pin():
                h = hashlib.sha256()
                with path.open('rb') as fp:
                    for part in iter(lambda:fp.read(65536),b''):
                        h.update(part)
                return h.hexdigest()
            for failure in ('torn','hash','oversize'):
                with self.subTest(failure=failure):
                    path.write_bytes(valid)
                    if failure=='oversize':
                        with path.open('ab') as fp:
                            fp.truncate(64*1024**2+1)
                    elif failure=='torn':
                        with path.open('ab') as fp:
                            fp.write(b'{')
                    else:
                        path.write_bytes(valid.replace(b'"previous":"0',b'"previous":"1',1))
                    old = pin()
                    for _ in range(2):
                        with self.assertRaises(Denied):
                            RecoverableJournal(path)
                    self.assertEqual(pin(),old)
                    self.assertEqual(lease.read_bytes(),dirty)
                    self.assertEqual(lease.stat().st_ino,inode)
