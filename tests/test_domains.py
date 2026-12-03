import tempfile
import unittest
from pathlib import Path
from xhscrawler.domains import board_rows, fetch_boards, merge_candidates, domain_discovery, board_topics
from xhscrawler.provider import Douyin, Demo, ProviderError
from xhscrawler.workflow import execute
from xhscrawler.weekly import markdown

class DomainTests(unittest.TestCase):
    def test_boards_budget_and_params(self):
        seen=[]
        def transport(endpoint,params):
            seen.append((endpoint,params))
            return {"code":200,"data":{"data":{"list":[{"word":"游戏A"}]}}}
        p=Douyin("fake",1,0,transport)
        result=fetch_boards(p,"gaming")
        self.assertEqual(p.calls,1)
        self.assertEqual(seen[0][1],{"billboard_tag":"12000,12001","hot_search_type":1})
        self.assertEqual(result["candidates"][0]["keyword"],"游戏A")
        self.assertTrue(result["unavailable"])
    def test_unknown_shape_is_not_empty_success(self):
        with self.assertRaises(ProviderError):
            board_rows({"unknown":[{"word":"A"}]})
    def test_merge_retains_signals(self):
        out=merge_candidates([{"keyword":"Ａ","candidate_source":"trendradar"}],
                             [{"keyword":"A","candidate_source":"tikhub_board"}])
        self.assertEqual(len(out),1)
        self.assertEqual(len(out[0]["signals"]),2)
        self.assertEqual(board_topics({"candidates":out}),["Ａ"])
    def test_domain_discovery_filtered(self):
        def client(calls):
            for _,tool,args in calls:
                if tool in {"get_latest_news","aggregate_news","get_news_by_date"}:
                    self.assertIn("steam",args["platforms"])
            return {"aggregate":{"success":True,"data":[{"representative_title":"A"}]}}
        with tempfile.TemporaryDirectory() as d:
            result=domain_discovery("gaming",client=client,data_dir=d)
            self.assertEqual(result["candidates"][0]["keyword"],"A")
            self.assertEqual(board_topics(result),[])
            self.assertEqual(len(list((Path(d)/"discovery/gaming").glob("*.json"))),1)
    def test_demo_separation(self):
        with tempfile.TemporaryDirectory() as d:
            report=execute(Demo(),domain="memes",data_dir=d)
            self.assertEqual(report["domain"],"memes")
            self.assertIn("网络热梗",markdown(report))
            self.assertEqual(len(list((Path(d)/"reports/demo/memes").glob("*.json"))),1)
            self.assertFalse((Path(d)/"reports/demo/gaming").exists())

if __name__=="__main__":
    unittest.main()
