"""Thin, read-only adapter for TrendRadar upstream MCP tools."""
import asyncio
import json
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit

ALLOWED = {"get_latest_news","get_news_by_date","get_trending_topics","aggregate_news",
           "analyze_topic_trend","find_related_news","generate_summary_report","get_system_status"}


def period(days=7):
    if not 1 <= days <= 7:
        raise ValueError("days must be 1–7")
    end = datetime.now(ZoneInfo("Asia/Shanghai")).date()
    return {"start": (end-timedelta(days=days-1)).isoformat(), "end":end.isoformat()}


def decode(result):
    if result.isError:
        raise ValueError("TrendRadar tool error")
    payload = getattr(result,"structuredContent",None)
    if not isinstance(payload,dict) or "success" not in payload:
        payload = json.loads(next((c.text for c in result.content if c.type=="text"),"{}"))
    if not isinstance(payload,dict) or payload.get("success") is not True:
        raise ValueError("TrendRadar returned unavailable data")
    return payload


async def _query(calls):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client
    url = os.getenv("TRENDRADAR_MCP_URL","http://127.0.0.1:3333/mcp")
    answers = {}
    async with streamablehttp_client(url, timeout=20) as (read,write,_):
        async with ClientSession(read,write,read_timeout_seconds=timedelta(seconds=40)) as session:
            await session.initialize()
            for key,tool,args in calls:
                try:
                    answers[key] = decode(await session.call_tool(tool,args))
                except Exception:
                    answers[key] = {"success":False,"error":"TrendRadar tool unavailable"}
    return answers


def query(calls):
    if any(tool not in ALLOWED for _,tool,_ in calls):
        raise ValueError("Only read-only TrendRadar tools are permitted")
    return asyncio.run(_query(calls))


def rows(payload,key="data"):
    values=payload.get(key,[]) if payload.get("success") is True else []
    return [v for v in values if isinstance(v,dict)] if isinstance(values,list) else []


def clean_url(value):
    if not isinstance(value,str):
        return None
    try:
        u=urlsplit(value)
        return value if u.scheme in ("http","https") and u.hostname and not u.username and not u.password else None
    except ValueError:
        return None


def candidate_rows(payload,limit=10):
    """Use upstream aggregation order; no synthetic trend scores."""
    out,seen=[],set()
    for r in rows(payload):
        title=r.get("representative_title")
        if not isinstance(title,str) or not 0<len(title.strip())<=120:
            continue
        title=title.strip()
        if title in seen:
            continue
        seen.add(title)
        out.append({"keyword":title,"title":title,"platforms":r.get("platforms",[]),
                    "dates":r.get("dates",[]),"best_rank":r.get("best_rank"),
                    "aggregate_weight":r.get("aggregate_weight"),
                    "source_count":len(r.get("sources") or [])})
        if len(out)>=limit:
            break
    return out


def discover(days=7,limit=10,client=query,platforms=None):
    dates=period(days)
    end=datetime.fromisoformat(dates["end"]).date()
    calls=[("latest","get_latest_news",{"limit":50,"include_url":True}),
           ("keywords","get_trending_topics",{"top_n":10,"mode":"daily","extract_mode":"auto_extract"}),
           ("aggregate","aggregate_news",{"date_range":dates,"limit":limit,"include_url":True}),
           ("summary","generate_summary_report",{"report_type":"weekly" if days>1 else "daily","date_range":dates})]
    for offset in range(days):
        day=(end-timedelta(days=offset)).isoformat()
        calls.append((day,"get_news_by_date",{"date_range":day,"limit":1,"include_url":False}))
    if platforms:
        for _,tool,args in calls:
            if tool in {"get_latest_news","aggregate_news","get_news_by_date"}:
                args["platforms"]=platforms
    result=client(calls)
    missing=[key for key,_,_ in calls[4:] if not rows(result.get(key,{}))]
    return {"period":dates,"missing_dates":missing,"latest":rows(result.get("latest",{})),
            "daily_keywords":rows(result.get("keywords",{}),"topics"),
            "candidates":candidate_rows(result.get("aggregate",{}),limit),
            "summary":result.get("summary",{}).get("markdown_report","") if result.get("summary",{}).get("success") is True else "",
            "unavailable":[k for k,_,_ in calls if result.get(k,{}).get("success") is not True]}


def event_context(keyword, dates, missing_dates=(), client=query):
    """Related titles are context signals, not verified factual news."""
    result=client([("related","find_related_news",{"reference_title":keyword,"date_range":dates,"limit":12,"include_url":True}),
                   ("trend","analyze_topic_trend",{"topic":keyword,"date_range":dates,"granularity":"day"})])
    news=[]
    for n in rows(result.get("related",{})):
        if isinstance(n.get("title"),str):
            news.append({"title":n["title"][:500],"url":clean_url(n.get("url")),
                         "platform":n.get("platform_name") or n.get("platform"),
                         "date":n.get("date")})
    trend=[]
    for t in rows(result.get("trend",{})):
        if isinstance(t.get("date"),str):
            # Upstream inserts zeros for missing dates: mask known gaps.
            trend.append({"date":t["date"],"count":None if missing_dates is None or t["date"] in missing_dates else t.get("count")})
    return {"period":dates,"missing_dates":None if missing_dates is None else list(missing_dates),"related":news,"trend":trend,
            "unavailable":[k for k in ("related","trend") if result.get(k,{}).get("success") is not True]}
