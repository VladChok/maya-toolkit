from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import time
import unittest
from uuid import uuid4

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from forge_live.authority import ARGS,OP,Refused,digest
from forge_live.extension import RegisteredAuthority


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.host=RegisteredAuthority({"epoch":"fixture"},"a"*64,lambda:True)
        self.host.extension=type("Fixture",(),{"permit":lambda _,pair:None})()
        pair=str(uuid4())
        self.key="b"*64
        self.host.panel("a"*64,dict(action="select",client="codex",target=self.host.target,
                                    pair=pair,client_hash=digest(self.key)))
        self.host.confirm_in_maya(pair)
        self.req=dict(target=self.host.target,pair=pair,grant=self.host.grant,id=str(uuid4()))
        self.host.client(self.key,dict(self.req,action="submit",op=OP,args=ARGS))
        self.host.tick(lambda:1)

    def take(self):
        return self.host.client(self.key,dict(self.req,action="take"))

    def waiting(self):
        end=time.monotonic()+1
        while self.host.publication is None and time.monotonic()<end:time.sleep(.002)
        self.assertIsNotNone(self.host.publication)

    def test_doc_replaced_at_publication_discards_cached_payload(self):
        with ThreadPoolExecutor(1) as pool:
            result=pool.submit(self.take)
            self.waiting()
            self.host.publish_on_main_thread(lambda:self.host.replace_document(False))
            with self.assertRaises(Refused):result.result()
        self.assertEqual(self.host.rows,{})
        self.assertIsNone(self.host.grant)

    def test_confirmation_must_match_main_thread_publication(self):
        with ThreadPoolExecutor(1) as pool:
            result=pool.submit(self.take)
            self.waiting()
            with self.assertRaisesRegex(Refused,"PUBLICATION_PENDING"):self.take()
            self.host.publish_on_main_thread(lambda:True)
            self.assertEqual(result.result()["summary"],{"selection_count":1})
        self.assertEqual(self.take(),dict(state="DELIVERED",id=self.req["id"]))

    def test_timed_out_take_cannot_publish_later(self):
        with self.assertRaisesRegex(Refused,"PUBLICATION_TIMEOUT"):self.take()
        self.host.publish_on_main_thread(lambda:self.fail("timed out request ran"))
        self.assertEqual(self.host.rows[self.req["id"]]["state"],"READY")

    def test_queued_read_replaced_while_running_is_discarded(self):
        self.host.revoke_in_maya()
        with self.assertRaises(Refused):self.take()
        self.host.tick(lambda:self.fail("native read after revoke"))
