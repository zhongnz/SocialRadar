import unittest
import tempfile
from pathlib import Path
from xhscrawler.provider import Demo, TikHub
from xhscrawler.weekly import weekly, history, markdown
from xhscrawler.trends import parse_topics, rank_titles
from xhscrawler.analyst import validate_insights, analyse, evidence_for

class WeeklyTests(unittest.TestCase):
    def test_topics(self):
        self.assertEqual(parse_topics(" A\nB\nA "), ["A","B"])
        self.assertEqual(rank_titles([{"success":True,"data":[{"title":"A"},{"title":"A"},{"title":"B"}]},
                                      {"success":True,"data":[{"title":"A"}]}])[0],
                         {"keyword":"A","days_seen":2})
    def test_end_to_end_demo(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            r=weekly(Demo(),["A","B"],p/"demo.sqlite",p/"reports",2,2)
            self.assertEqual(r["status"],"completed")
            self.assertEqual(r["topics"][0]["stats"]["comments"],4)
            self.assertEqual(r["topics"][1]["analysis_status"],"synthetic_example")
            self.assertEqual(len(history(p/"reports")),1)
            self.assertIn("虚构演示",markdown(r))
            self.assertIn("C",markdown(r))
    def test_shared_budget(self):
        def transport(endpoint, params):
            return {"code":200,"data":{"data":{"items":[]}}}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            r=weekly(TikHub("fake",1,0,transport),["A","B"],p/"a.sqlite",p/"r")
            self.assertEqual(r["calls"],1)
            self.assertEqual(r["topics"][1]["status"],"skipped_budget")
            self.assertEqual(r["status"],"partial")
    def test_invalid_evidence(self):
        with self.assertRaises(ValueError):
            validate_insights({"insights":[{"category":"观点","claim":"x","evidence_ids":["fake"]}]},
                              [{"id":"N1"}])
    def test_ai_failure(self):
        data={"run":{"source":"tikhub","keyword":"A"},"notes":[{"note_id":"1","title":"A","text":"B",
              "published_at":None,"comments_count":None}],"comments":[]}
        def fake(k,e):
            raise RuntimeError("test")
        self.assertEqual(analyse(data,fake)["analysis_status"],"ai_failed")

if __name__ == "__main__":
    unittest.main()
