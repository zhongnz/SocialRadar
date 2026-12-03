"""Read existing TrendRadar data; no scraping or triggering upstream jobs."""
import asyncio
import json
import os
from collections import Counter
from datetime import date, timedelta

DEMO_TOPICS = ["AI智能眼镜", "冬季旅游", "AI办公工具"]
URL = "http://127.0.0.1:3333/mcp"


def parse_topics(text):
    topics = list(dict.fromkeys(x.strip() for x in text.splitlines() if x.strip()))
    if not topics or len(topics) > 10 or any(len(x) > 120 for x in topics):
        raise ValueError("Enter 1–10 keywords, at most 120 characters each")
    return topics


def rank_titles(payloads, limit=10):
    counts = Counter()
    for payload in payloads:
        if not isinstance(payload, dict) or payload.get("success") is not True:
            continue
        items = payload.get("data")
        if not isinstance(items, list):
            continue
        titles = {x["title"].strip() for x in items if isinstance(x, dict)
                  and isinstance(x.get("title"), str) and 0 < len(x["title"].strip()) <= 120}
        counts.update(titles)
    return [{"keyword": title, "days_seen": n} for title, n in counts.most_common(limit)]


async def _load(days, limit, end):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client
    rows, missing = [], []
    async with streamablehttp_client(os.getenv('TRENDRADAR_MCP_URL', URL)) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            for offset in range(days):
                day = (end - timedelta(days=offset)).isoformat()
                try:
                    result = await session.call_tool("get_news_by_date", {
                        "date_range": day, "limit": 100, "include_url": False})
                    if result.isError:
                        raise ValueError("MCP tool error")
                    payload = getattr(result, "structuredContent", None)
                    if not isinstance(payload, dict) or "success" not in payload:
                        payload = json.loads(next((c.text for c in result.content if c.type == "text"), "{}"))
                    if payload.get("success") is not True or not isinstance(payload.get("data"), list) or not payload["data"]:
                        raise ValueError("No usable records")
                    rows.append(payload)
                except (ValueError, TypeError, AttributeError):
                    missing.append(day)
    return {"topics": rank_titles(rows, limit), "days_requested": days,
            "days_available": len(rows), "missing_dates": missing,
            "end_date": end.isoformat()}


def trendradar_topics(days=7, limit=10, end=None):
    if not 1 <= days <= 7 or not 1 <= limit <= 10:
        raise ValueError("Days 1–7; topics 1–10")
    return asyncio.run(_load(days, limit, end or date.today()))
