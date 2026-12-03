import argparse
import json
import os
from pathlib import Path
from dotenv import load_dotenv
from .core import collect, dataset
from .provider import Demo, LIVE_PROVIDERS


def main():
    parser = argparse.ArgumentParser(description="Social Radar topic collector")
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("collect")
    c.add_argument("keyword")
    mode = c.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true")
    mode.add_argument("--live", action="store_true")
    c.add_argument("--authorised", action="store_true", help="Confirm rights and accept paid calls")
    c.add_argument("--platform", choices=LIVE_PROVIDERS, default="douyin")
    c.add_argument("--posts", type=int, default=5)
    c.add_argument("--comments", type=int, default=10)
    c.add_argument("--max-calls", type=int, default=20)
    c.add_argument("--db")
    e = sub.add_parser("export")
    e.add_argument("--db", required=True)
    e.add_argument("--out", required=True)
    e.add_argument("--run-id", type=int)
    args = parser.parse_args()
    if args.command == "collect":
        if not 1 <= args.max_calls <= 100:
            parser.error("max-calls must be 1–100")
        if args.live:
            load_dotenv(".env", interpolate=False)
            key = os.environ.get("TIKHUB_API_KEY")
            if not args.authorised or not key:
                parser.error("Live calls require TIKHUB_API_KEY and --authorised")
            provider = LIVE_PROVIDERS[args.platform](key, args.max_calls)
        else:
            provider = Demo()
        result = collect(provider, args.keyword, args.db or f"data/{provider.storage_mode}.sqlite",
                         args.posts, args.comments)
        print(json.dumps(dict(result["run"], notes=len(result["notes"]), comments=len(result["comments"])), ensure_ascii=False))
        return 0 if result["run"]["status"] == "completed" else 2
    result = dataset(args.db, args.run_id)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Exported run {result['run']['id']} to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
