import tempfile
import unittest
from pathlib import Path

from xhscrawler.provider import Douyin
from xhscrawler.workflow import execute


def video(aweme_id):
    return {"data": {"aweme_info": {
        "aweme_id": aweme_id, "desc": "测试作品", "create_time": 1796000000,
        "statistics": {"digg_count": 10, "collect_count": 4, "comment_count": 1},
    }}}


class DouyinTests(unittest.TestCase):
    def test_live_report_budget_and_storage(self):
        calls = []

        def transport(endpoint, params):
            calls.append((endpoint, params))
            if endpoint == Douyin.search_endpoint:
                return {"code": 200, "data": {
                    "business_data": [video("123")], "business_config": {"has_more": 0},
                }}
            return {"code": 200, "data": {"data": {
                "status_code": 0, "has_more": 0, "comments": [
                    {"cid": "456", "text": "测试评论", "digg_count": 0, "create_time": 1796000300}
                ],
            }}}

        with tempfile.TemporaryDirectory() as directory:
            batch = execute(Douyin("fake", 2, 0, transport), ["测试"], posts=1, comments=1, data_dir=directory)
            self.assertTrue((Path(directory) / "douyin.sqlite").exists())
            self.assertTrue((Path(directory) / "reports/douyin" / (batch["id"] + ".json")).exists())
        self.assertEqual(batch["source"], "tikhub_douyin")
        self.assertEqual(batch["status"], "completed")
        self.assertEqual(batch["calls"], 2)
        self.assertEqual(batch["topics"][0]["stats"]["comments"], 1)
        self.assertEqual(calls[0][1]["publish_time"], "7")
        self.assertEqual(calls[1], ("app/v3/fetch_video_comments", {"aweme_id": "123", "cursor": 0}))

    def test_search_uses_douyin_continuation_and_deduplicates(self):
        def transport(endpoint, params):
            if params["cursor"] == 0:
                data = {"business_data": [video("123")], "business_config": {
                    "has_more": 1, "next_page": {"cursor": 8, "search_id": "next"}, "backtrace": "trace",
                }}
            else:
                self.assertEqual((params["cursor"], params["search_id"], params["backtrace"]), (8, "next", "trace"))
                data = {"business_data": [video("123"), video("456")], "business_config": {"has_more": 0}}
            return {"code": 200, "data": data}

        provider = Douyin("fake", 2, 0, transport)
        self.assertEqual([item["note_id"] for item in provider.search("测试", 3)], ["123", "456"])
