"""Offline checks. No host, client or plug-in is started."""
import unittest
import weakref
from types import SimpleNamespace
from smoke_probe import sample, matches


class Work:
    state = 'APPLIED'


class Probe(unittest.TestCase):
    def test_three_shutdown_cases(self):
        for mode,delta in [('redo',1),('undo',0),('foreign',2)]:
            rows = []
            host = SimpleNamespace(ownership=SimpleNamespace(entries=[]),
                log=lambda event, **data: rows.append(dict(data,main_thread=True)))
            def info(**kw):
                return True if 'infinity' in kw or 'state' in kw else depth
            c = SimpleNamespace(undoInfo=info)
            depth = 4
            sample(host,c,'initial')
            work = Work()
            ref = weakref.ref(work)
            host.ownership.entries.append(SimpleNamespace(work=ref))
            if mode=='undo':
                work.state='UNDONE'
            depth += delta
            sample(host,c,'before_stop')
            if mode=='redo':
                depth -= 1
                work.state='UNDONE'
            sample(host,c,'after_stop')
            self.assertTrue(matches(rows,mode))
            del work
            self.assertIsNone(ref())
            for bad in [dict(depth=77),dict(unlimited=False),dict(alive=False),dict(enabled=False)]:
                self.assertFalse(matches([rows[0],dict(rows[1],**bad),rows[2]],mode))


if __name__=='__main__':
    unittest.main()
