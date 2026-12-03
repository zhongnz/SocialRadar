import tempfile
import unittest
from pathlib import Path
from xhscrawler.core import collect, dataset
from xhscrawler.provider import Demo, TikHub, ProviderError, unwrap

NID = "697c0eee000000000a03c308"


def envelope(data):
    return {"code": 200, "data": {"data": data}}


class Tests(unittest.TestCase):
    def test_demo(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.sqlite"
            result = collect(Demo(), "测试", path, 2, 2)
            self.assertEqual(result["run"]["source"], "synthetic_demo")
            self.assertEqual(len(result["notes"]), 2)
            self.assertEqual(len(result["comments"]), 4)
            self.assertEqual(dataset(path), result)

    def test_live_mock(self):
        calls = []
        def transport(endpoint, params):
            calls.append((endpoint, params))
            if endpoint == "search_notes":
                return envelope({"items": [{"note": {"id": NID, "title": "测试"}}], "has_more": False})
            if endpoint == "get_image_note_detail":
                return envelope({"note": {"id": NID, "desc": "正文", "liked_count": "0"}})
            return envelope({"comments": [{"id": "c1", "content": "评论", "like_count": 1}], "has_more": False})
        with tempfile.TemporaryDirectory() as d:
            result = collect(TikHub("fake", 3, 0, transport), "测试", Path(d)/"a.sqlite", 1, 1)
            self.assertEqual(result["run"]["status"], "completed")
            self.assertEqual(result["run"]["calls"], 3)
            self.assertEqual(result["notes"][0]["likes"], 0)
            self.assertEqual(result["notes"][0]["text"], "正文")
            self.assertEqual(len(result["comments"]), 1)
            self.assertEqual(calls[0][1]["time_filter"], "一周内")

    def test_budget_partial(self):
        def transport(endpoint, params):
            return envelope({"items": [{"note": {"id": NID}}]})
        with tempfile.TemporaryDirectory() as d:
            result = collect(TikHub("fake", 1, 0, transport), "测试", Path(d)/"a.sqlite", 1, 2)
            self.assertEqual(result["run"]["status"], "partial")
            self.assertEqual(result["run"]["calls"], 1)
            self.assertEqual(len(result["notes"]), 1)

    def test_comment_pagination_and_dedup(self):
        seen = []
        def transport(endpoint, params):
            seen.append(params)
            if len(seen) == 1:
                return envelope({"comments": [{"id":"a","content":"A"}], "cursor":"next", "index":2,
                                 "pageArea":"FOLDED", "has_more":True})
            return envelope({"comments": [{"id":"a","content":"A"},{"id":"b","content":"B"}], "has_more":False})
        rows = list(TikHub("fake", 3, 0, transport).comments(NID, 2))
        self.assertEqual([x["comment_id"] for x in rows], ["a","b"])
        self.assertEqual(seen[1]["cursor"], "next")
        self.assertEqual(seen[1]["index"], 2)
        self.assertEqual(seen[1]["pageArea"], "FOLDED")

    def test_invalid_response(self):
        with self.assertRaises(ProviderError):
            unwrap({"code":200,"data":None})


if __name__ == "__main__":
    unittest.main()
