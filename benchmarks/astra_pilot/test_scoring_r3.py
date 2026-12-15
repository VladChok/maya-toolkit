"""Use recorded R3 receipts. No inferred answer or outcome is assigned to B0."""
import copy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pilot as p
import scoring_r3 as scoring

D=p.HERE/"r3"
TRACE=p.O.load(D/"1-trace.json")
QUERIES=p.O.load(D/"1-queries.json")
SUMMARY=next(k for k,v in QUERIES.items() if v["section"]=="summary")


class Scoring(unittest.TestCase):
    def test_original_failed_after_six_replies(self):
        with self.assertRaisesRegex(KeyError,"section"):
            p.E.read_evidence(TRACE,"B0")
        scored=scoring.scoring_trace(TRACE,QUERIES)
        facts=p.E.read_evidence(scored,"B0")
        self.assertEqual(len(facts),14)
        self.assertEqual(set(facts.values()),{None})
        self.assertEqual(len(scored),len(TRACE))
        self.assertEqual(TRACE,p.O.load(D/"1-trace.json"))
        self.assertEqual([e["seq"] for e in scored if "section_source" in e],[6])

    def test_wrong_section_or_unknown_id(self):
        for v in ({},dict(QUERIES,**{SUMMARY:dict(section="hierarchy")})):
            with self.assertRaises(ValueError):
                scoring.scoring_trace(TRACE,v)

    def test_swapped_receipt(self):
        bad=copy.deepcopy(TRACE)
        bad[1]["result"]["request_id"]=SUMMARY
        with self.assertRaisesRegex(ValueError,"INSPECTION_BINDING"):
            scoring.scoring_trace(bad,QUERIES)

    def test_incomplete_page_and_broken_summary(self):
        for i,k in ((1,"section"),(5,"counts")):
            bad=copy.deepcopy(TRACE)
            del bad[i]["result"]["result"][k]
            with self.assertRaises(ValueError):
                scoring.scoring_trace(bad,QUERIES)

    def test_raw_answer_survives_scoring_failure(self):
        with tempfile.TemporaryDirectory(dir=p.WORK/"temp") as tmp:
            base=Path(tmp)
            fake=dict(synthetic=True)
            scoring.keep_answer(base,fake)
            with self.assertRaises(ValueError):
                scoring.prepare(base,TRACE,dict(tools=[]))
            self.assertEqual(p.O.load(base/"answer.json"),fake)
            self.assertEqual(p.O.load(base/"raw-events.json"),TRACE)
            with self.assertRaises(FileExistsError):
                scoring.keep_answer(base,{})

    def test_archived_bindings(self):
        metrics=p.O.load(D/"1-attempt.json")["metrics"]
        with tempfile.TemporaryDirectory(dir=p.WORK/"temp") as tmp:
            base=Path(tmp)
            calls=base/"r3-intents"
            calls.mkdir()
            client=base/"client-intents"/"fake-client"
            client.mkdir(parents=True)
            for r in p.O.load(D/"1-intents.json"):
                scoring.persist(calls/(r["call"]+".json"),r)
            for rid,args in QUERIES.items():
                scoring.persist(client/rid,dict(operation="scene.inspect",client_id=client.name,request_id=rid,arguments=args))
            self.assertEqual(scoring.prepare(base,TRACE,metrics),scoring.scoring_trace(TRACE,QUERIES))
            bad=copy.deepcopy(metrics)
            bad["tools"][1]["arguments_sha256"]="0"*64
            with patch.object(scoring,"persist"),self.assertRaisesRegex(ValueError,"QUERY_BINDING"):
                scoring.prepare(base,TRACE,bad)

            tampered=copy.deepcopy(TRACE)
            tampered[5]["result"]["result"]["vertices"]=999999
            with patch.object(scoring,"persist"),self.assertRaisesRegex(ValueError,"RESPONSE_BINDING"):
                scoring.prepare(base,tampered,metrics)

    def test_offline_only(self):
        self.assertEqual(p.frozen()["status"],"OFFLINE_ONLY")
        with self.assertRaisesRegex(ValueError,"OFFLINE_ONLY"):
            p.require_lease(2)


if __name__=="__main__":
    unittest.main()
