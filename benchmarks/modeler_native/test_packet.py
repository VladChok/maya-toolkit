"""Replay the sealed packet on synthetic trials only."""
import sys, unittest, zipfile
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modeler_lab import compare, plan, test_lab
from modeler_native import packet


class Packet(unittest.TestCase):
    def test_replay(self):
        original=compare.blind_packet
        seen=[]
        def intercept(root,dest):
            for arm in ('A','B'):
                p=root/arm/'Result.ma'
                p.write_text('test only')
                plan.save(p.parent/'export.json',dict(sha256=plan.pin(p)))
            packet.seal(root)
            folder=root/'blind'
            with zipfile.ZipFile(folder/'FlameCrest-XY.zip') as z:
                self.assertEqual(len(z.namelist()),35)
                self.assertTrue(all(p.endswith(('.png','.json')) and 'private' not in p for p in z.namelist()))
                self.assertEqual(len(set(i.date_time for i in z.infolist())),1)
            self.assertEqual(set(packet.read(folder/'private-key.json')),{'X','Y'})
            seen.append(True)
            return original(root,dest)
        case=test_lab.Offline('test_model_cycle')
        with patch.object(compare,'blind_packet',intercept):
            case.debug()
        self.assertEqual(seen,[True])


if __name__=='__main__':
    unittest.main()
