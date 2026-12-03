"""Shared manual and scheduled product workflow; opt-in live requests only."""
import argparse
import json
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from .discovery import discover, event_context, period
from .provider import Demo, LIVE_PROVIDERS
from .trends import DEMO_TOPICS, parse_topics
from .weekly import weekly


def execute(provider, topics=None, days=7, limit=3, posts=5, comments=10,
            data_dir="data", discovery=None, context_loader=event_context):
    if not 1<=limit<=10:
        raise ValueError("Topic limit must be 1–10")
    mode=provider.storage_mode
    root=Path(data_dir)
    contexts={}
    origin="manual"
    if mode=="demo":
        topics=topics or DEMO_TOPICS[:limit]
    else:
        if topics is None:
            discovery=discovery or discover(days,limit)
            topics=[c["keyword"] for c in discovery["candidates"][:limit]]
            if not topics:
                raise ValueError("No available TrendRadar candidates; no paid collection started")
            origin="trendradar_aggregate"
        if discovery is not None and origin=="manual":
            candidates={c["keyword"] for c in discovery.get("candidates",[])}
            if any(t in candidates for t in topics):
                origin="trendradar_reviewed_candidates"
        dates=(discovery or {}).get("period") or period(days)
        missing=(discovery or {}).get("missing_dates",[])
        topics=parse_topics("\n".join(topics))
        for topic in topics:
            if discovery is None:
                continue
            try:
                contexts[topic]=context_loader(topic,dates,missing)
            except Exception:
                contexts[topic]={"period":dates,"missing_dates":missing,"related":[],"trend":[],"unavailable":["context"]}
    return weekly(provider,parse_topics("\n".join(topics)),root/(mode+".sqlite"),
                  root/"reports"/mode,posts,comments,origin=origin,contexts=contexts)


def main():
    p=argparse.ArgumentParser(description="Generate a bounded weekly report")
    p.add_argument("--live",action="store_true")
    p.add_argument("--authorised",action="store_true")
    p.add_argument("--platform", choices=LIVE_PROVIDERS, default="douyin")
    p.add_argument("--topics",nargs="+")
    p.add_argument("--limit",type=int,default=3)
    p.add_argument("--posts",type=int,default=5)
    p.add_argument("--comments",type=int,default=10)
    p.add_argument("--max-calls",type=int,default=40)
    p.add_argument("--data-dir",default="data")
    args=p.parse_args()
    if not 1<=args.max_calls<=100 or not 1<=args.posts<=30 or not 0<=args.comments<=50:
        p.error("Invalid collection bounds")
    if args.live:
        load_dotenv(".env", interpolate=False)
        if not args.authorised or not os.getenv("TIKHUB_API_KEY"):
            p.error("Live collection requires --authorised and TIKHUB_API_KEY")
    provider=LIVE_PROVIDERS[args.platform](os.environ["TIKHUB_API_KEY"],args.max_calls) if args.live else Demo()
    batch=execute(provider,args.topics,limit=args.limit,posts=args.posts,comments=args.comments,data_dir=args.data_dir)
    print(json.dumps({"id":batch["id"],"status":batch["status"],"calls":batch["calls"]}))
    for topic in batch["topics"]:
        if topic.get("error"):
            print(f"{topic['keyword']}: {topic['error']}", file=sys.stderr)
    return 0 if batch["status"]=="completed" else 2


if __name__=="__main__":
    raise SystemExit(main())
