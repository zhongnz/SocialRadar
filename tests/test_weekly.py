import unittest
import tempfile
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from xhscrawler.core import collect
from xhscrawler.provider import Demo, TikHub
from xhscrawler.weekly import AnalysisInProgress, analyse_saved, history, markdown, report_dataset, weekly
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

    def test_report_rejects_missing_or_reused_run(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            db = root / "demo.sqlite"
            batch = weekly(Demo(), ["A"], db, root / "reports")
            topic = batch["topics"][0]
            self.assertEqual(report_dataset(db, batch, topic)["run"]["keyword"], "A")
            db.unlink()
            self.assertIsNone(report_dataset(db, batch, topic))
            self.assertFalse(db.exists())
            replacement = collect(Demo(), "A", db, 1)
            self.assertEqual(replacement["run"]["id"], topic["run_id"])
            self.assertIsNone(report_dataset(db, batch, topic))
            topic.pop("run_started_at")
            self.assertIsNone(report_dataset(db, batch, topic))
            self.assertTrue(topic["evidence"])

    def test_analysis_serializes_submissions_for_each_report(self):
        entered, release = Event(), Event()
        calls = []

        def ai(keyword, evidence):
            calls.append(keyword)
            entered.set()
            if not release.wait(timeout=5):
                raise TimeoutError("Test did not release the first submission")
            return []

        with tempfile.TemporaryDirectory() as d, ThreadPoolExecutor() as executor:
            path = Path(d) / "report.json"
            path.write_text(json.dumps({"source": "tikhub", "topics": [{
                "keyword": "A", "evidence": [{"id": "N1"}], "status": "completed"
            }]}))
            result = executor.submit(analyse_saved, path, ai)
            try:
                self.assertTrue(entered.wait(timeout=5))
                with self.assertRaises(AnalysisInProgress):
                    analyse_saved(path, ai)
            finally:
                release.set()
            self.assertEqual(result.result(timeout=5)["topics"][0]["analysis_status"], "ai_draft")
            analyse_saved(path, ai)
            self.assertEqual(calls, ["A"])

if __name__ == "__main__":
    unittest.main()
