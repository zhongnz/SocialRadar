"""Bounded provider adapter. Live response shape needs a credentialed smoke test."""
import json
import re
import time
from datetime import datetime, timezone, timedelta
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

BASE = "https://api.tikhub.io/api/v1/xiaohongshu/app_v2/"
NOTE_ID = re.compile(r"^[a-fA-F0-9]{24}$")


class ProviderError(RuntimeError):
    pass


class BudgetExceeded(ProviderError):
    pass


def pick(obj, *keys):
    for key in keys:
        if key in obj and obj[key] is not None:
            return obj[key]
    return None


def count(value):
    if isinstance(value, bool):
        return None
    try:
        return max(0, int(value))
    except (ValueError, TypeError, OverflowError):
        return None


def timestamp(value):
    try:
        if isinstance(value, bool) or value is None:
            return None
        if isinstance(value, str) and not value.isdigit():
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return dt.astimezone(timezone.utc).isoformat() if dt.tzinfo else None
        n = float(value)
        return datetime.fromtimestamp(n / 1000 if n > 1e11 else n, timezone.utc).isoformat()
    except (ValueError, TypeError, OverflowError, OSError):
        return None


def unwrap(payload):
    if not isinstance(payload, dict) or payload.get("code") != 200:
        raise ProviderError("Unexpected provider status")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise ProviderError("Missing provider data")
    if data.get("success") is False or data.get("code") not in (None, 0, 200):
        raise ProviderError("Upstream service error")
    result = data.get("data", data)
    if not isinstance(result, dict):
        raise ProviderError("Unexpected upstream data shape")
    if result.get("success") is False or result.get("code") not in (None, 0, 200):
        raise ProviderError("Upstream service error")
    return result


def records(data, *keys):
    result = pick(data, *keys)
    if not isinstance(result, list):
        raise ProviderError("Unrecognised list response: " + "/".join(keys))
    if any(not isinstance(item, dict) for item in result):
        raise ProviderError("Invalid list item")
    return result


def note_record(obj):
    obj = obj.get("note", obj.get("note_card", obj))
    if not isinstance(obj, dict):
        raise ProviderError("Invalid note object")
    nid = pick(obj, "id", "note_id")
    if not isinstance(nid, str) or not NOTE_ID.fullmatch(nid):
        raise ProviderError("Missing or invalid note ID")
    metrics = obj.get("interact_info") or {}
    def metric(*keys):
        value = pick(obj, *keys)
        return count(value if value is not None else pick(metrics, *keys))
    return dict(note_id=nid, title=pick(obj, "title", "display_title"),
                text=pick(obj, "desc", "content"), published_at=timestamp(pick(obj, "time", "publish_time", "create_time")),
                likes=metric("liked_count", "like_count"), collects=metric("collected_count", "collect_count"),
                comments_count=metric("comments_count", "comment_count"),
                url="https://www.xiaohongshu.com/explore/" + nid)


def comment_record(obj, note_id):
    cid = pick(obj, "id", "comment_id")
    content = pick(obj, "content", "text")
    if not isinstance(cid, str) or not cid or not isinstance(content, str):
        raise ProviderError("Missing comment ID or text")
    return dict(comment_id=cid, note_id=note_id, text=content,
                likes=count(pick(obj, "like_count", "liked_count")),
                published_at=timestamp(pick(obj, "create_time", "time")))


class TikHub:
    source = "tikhub"

    def __init__(self, key, max_calls=20, delay=0.5, transport=None):
        if not key or max_calls < 1 or delay < 0:
            raise ValueError("API key, positive request budget and nonnegative delay required")
        self.key, self.max_calls, self.delay = key, max_calls, delay
        self.calls = 0
        self.transport = transport or self._http

    def _http(self, endpoint, params):
        req = Request(BASE + endpoint + "?" + urlencode(params),
                      headers={"Authorization": "Bearer " + self.key, "Accept": "application/json",
                               "User-Agent": "xhsCrawler/0.1"})
        try:
            with urlopen(req, timeout=30) as response:
                return json.load(response)
        except HTTPError as exc:
            raise ProviderError(f"HTTP {exc.code}; no automatic retry") from None
        except (URLError, TimeoutError, ValueError):
            raise ProviderError("Network or invalid JSON response; no automatic retry") from None

    def get(self, endpoint, params):
        if self.calls >= self.max_calls:
            raise BudgetExceeded("Request budget reached")
        if self.calls:
            time.sleep(self.delay)
        self.calls += 1
        return unwrap(self.transport(endpoint, params))

    def search(self, keyword, limit):
        seen = set()
        session = {}
        for page in range(1, 11):
            data = self.get("search_notes", dict(keyword=keyword, page=page, sort_type="time_descending",
                            note_type="普通笔记", time_filter="一周内", **session))
            items = records(data, "items", "notes")
            if not items:
                return
            for item in items:
                if "model_type" in item and item["model_type"] not in ("note", "note_card"):
                    continue
                note = note_record(item)
                if note["note_id"] not in seen:
                    seen.add(note["note_id"])
                    yield note
                    if len(seen) >= limit:
                        return
            if data.get("has_more") is False:
                return
            session = {k: data[k] for k in ("search_id", "search_session_id") if data.get(k)}
            if len(session) != 2:
                raise ProviderError("Search continuation IDs missing; sample may be incomplete")
        raise ProviderError("Search page cap reached")

    def detail(self, nid):
        data = self.get("get_image_note_detail", {"note_id": nid})
        if isinstance(data.get("items"), list) and data["items"]:
            data = data["items"][0]
        result = note_record(data)
        if result["note_id"] != nid:
            raise ProviderError("Detail ID mismatch")
        return result

    def comments(self, nid, limit):
        cursor, index, area = "", 0, "UNFOLDED"
        seen, states = set(), set()
        for _ in range(10):
            state = (str(cursor), str(index), str(area))
            if state in states:
                raise ProviderError("Repeated comment cursor")
            states.add(state)
            data = self.get("get_note_comments", dict(note_id=nid, cursor=cursor, index=index,
                            pageArea=area, sort_strategy="latest_v2"))
            items = records(data, "comments")
            for item in items:
                comment = comment_record(item, nid)
                if comment["comment_id"] not in seen:
                    seen.add(comment["comment_id"])
                    yield comment
                    if len(seen) >= limit:
                        return
            if data.get("has_more") is False or not items:
                return
            next_cursor = data.get("cursor")
            if next_cursor is None or next_cursor == "":
                if data.get("has_more"):
                    raise ProviderError("Comment continuation cursor missing")
                return
            cursor, index, area = next_cursor, data.get("index", index), data.get("pageArea", area)
        raise ProviderError("Comment page cap reached")


class Demo:
    source = "synthetic_demo"
    calls = 0

    def search(self, keyword, limit):
        for i in range(min(limit, 3)):
            yield dict(note_id=f"demo-{i}", title=f"[演示] {keyword} - 样本 {i+1}",
                       text="虚构笔记，仅测试数据流程。", published_at=(datetime.now(timezone.utc)-timedelta(days=i)).isoformat(),
                       likes=10+i, collects=2+i, comments_count=3, url=None)

    def detail(self, nid):
        return {}

    def comments(self, nid, limit):
        for i, text in enumerate(["[演示] 想了解实际体验", "[演示] 价格是考虑因素", "[演示] 希望有更多测评"][:limit]):
            yield dict(comment_id=f"{nid}-{i}", note_id=nid, text=text, likes=i,
                       published_at=datetime.now(timezone.utc).isoformat())
