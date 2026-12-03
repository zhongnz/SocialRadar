"""Optional weekly local scheduler; no unattended external AI transmission."""
import os
import time
import sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from .provider import Douyin
from .workflow import execute


def claim(path, week):
    path.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS scheduled (week TEXT PRIMARY KEY,status TEXT)")
        cur=db.execute("INSERT OR IGNORE INTO scheduled VALUES (?, 'started')",(week,))
        return cur.rowcount==1


def tick(now, root, key, budget):
    # Monday 09:00 Shanghai time; catch up later that day only.
    if now.weekday()!=0 or now.hour<9:
        return
    week=now.date().isoformat()
    path=root/"scheduler.sqlite"
    if not claim(path,week):
        return
    status="failed"
    try:
        result=execute(Douyin(key,budget),data_dir=root)
        status=result["status"]
    except Exception as exc:
        print("Weekly workflow failed:",type(exc).__name__,flush=True)
    finally:
        with sqlite3.connect(path) as db:
            db.execute("UPDATE scheduled SET status=? WHERE week=?",(status,week))


def main():
    if os.getenv("ENABLE_LIVE_SCHEDULE")!="true" or not os.getenv("TIKHUB_API_KEY"):
        print("Scheduler disabled. Explicit live authorisation and API key required.",flush=True)
        return
    budget=int(os.getenv("WEEKLY_MAX_CALLS","40"))
    if not 1<=budget<=100:
        raise ValueError("WEEKLY_MAX_CALLS must be 1–100")
    while True:
        tick(datetime.now(ZoneInfo("Asia/Shanghai")),Path("data"),os.environ["TIKHUB_API_KEY"],budget)
        time.sleep(60)


if __name__=="__main__":
    main()
