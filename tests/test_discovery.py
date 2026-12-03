import tempfile
import unittest
from pathlib import Path
from xhscrawler.discovery import discover, event_context
from xhscrawler.workflow import execute
from xhscrawler.provider import Demo, TikHub
from xhscrawler.scheduler import claim

class DiscoveryTests(unittest.TestCase):
    def test_upstream_shapes(self):
        def client(calls):
            out={k:{"success":False} for k,_,_ in calls}
            out["aggregate"]={"success":True,"data":[{"representative_title":"事件A","platforms":["微博"],"sources":[{}]}]}
            out["keywords"]={"success":True,"topics":[{"keyword":"A","frequency":3}]}
            return out
        result=discover(client=client)
        self.assertEqual(result["candidates"][0]["keyword"],"事件A")
        self.assertEqual(len(result["missing_dates"]),7)
        self.assertEqual(result["daily_keywords"][0]["frequency"],3)
    def test_missing_dates_masked(self):
        def client(calls):
            return {"related":{"success":True,"data":[{"title":"标题","url":"javascript:bad"}]},
                    "trend":{"success":True,"data":[{"date":"2026-01-01","count":0}]}}
        result=event_context("A",{"start":"2026-01-01","end":"2026-01-01"},["2026-01-01"],client)
        self.assertIsNone(result["trend"][0]["count"])
        self.assertIsNone(result["related"][0]["url"])
    def test_workflow(self):
        with tempfile.TemporaryDirectory() as d:
            result=execute(Demo(),["A"],data_dir=d)
            self.assertEqual(result["status"],"completed")
            self.assertTrue(result["topics"][0]["event_id"])
    def test_auto_discovery_live_mock(self):
        with tempfile.TemporaryDirectory() as d:
            def transport(endpoint, params):
                return {"code":200,"data":{"data":{"items":[]}}}
            result=execute(TikHub("fake",2,0,transport),data_dir=d,
                discovery={"candidates":[{"keyword":"A"}],"period":{"start":"2026-01-01","end":"2026-01-07"}},
                context_loader=lambda *args:{"related":[{"title":"A"}],"trend":[]})
            self.assertEqual(result["topic_origin"],"trendradar_aggregate")
            self.assertEqual(result["topics"][0]["evidence"][0]["kind"],"trend_headline")
    def test_claim_once(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"schedule.sqlite"
            self.assertTrue(claim(path,"2026-01-05"))
            self.assertFalse(claim(path,"2026-01-05"))

if __name__=="__main__":
    unittest.main()
