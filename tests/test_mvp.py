import tempfile
import unittest
import io
from urllib.error import HTTPError
from unittest.mock import patch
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

    def test_detail_failure_keeps_all_search_hits(self):
        ids = [f"{i:024x}" for i in range(3)]

        def transport(endpoint, params):
            if endpoint == "search_notes":
                return envelope({"items": [{"note": {"id": nid}} for nid in ids]})
            raise ProviderError("detail failed")

        with tempfile.TemporaryDirectory() as d:
            result = collect(TikHub("fake", 3, 0, transport), "test", Path(d)/"a.sqlite", 3, 0)
        self.assertEqual(result["run"]["status"], "partial")
        self.assertEqual([note["note_id"] for note in result["notes"]], ids)

    def test_search_reuses_first_page_session(self):
        requests = []

        def transport(endpoint, params):
            requests.append(params)
            page = params["page"]
            data = {"items": [{"note": {"id": f"{page:024x}"}}]}
            if page == 1:
                data.update(search_id="initial", search_session_id="session")
            return envelope(data)

        self.assertEqual(len(list(TikHub("fake", 3, 0, transport).search("test", 3))), 3)
        for request in requests[1:]:
            self.assertEqual(request["search_id"], "initial")
            self.assertEqual(request["search_session_id"], "session")

    def test_http_error_reports_request_id_without_echoing_body(self):
        body = io.BytesIO(b'{"detail":{"request_id":"7ac562ad-d1f4-46f0-8955-a7b095fde0eb","message":"private"}}')
        error = HTTPError("https://api.tikhub.io", 400, "bad request", None, body)
        with patch("xhscrawler.provider.urlopen", side_effect=error):
            with self.assertRaises(ProviderError) as caught:
                list(TikHub("fake").search("test", 1))
        self.assertIn("HTTP 400 (request 7ac562ad-d1f4-46f0-8955-a7b095fde0eb)", str(caught.exception))
        self.assertNotIn("private", str(caught.exception))

    def test_invalid_response(self):
        with self.assertRaises(ProviderError):
            unwrap({"code":200,"data":None})


if __name__ == "__main__":
    unittest.main()
