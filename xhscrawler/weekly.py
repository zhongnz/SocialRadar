"""Small batch workflow and persistent, evidence-linked weekly reports."""
import json
import hashlib
import sqlite3
import unicodedata
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from .core import collect, dataset
from .analyst import analyse, validate_insights
from .provider import Douyin, LIVE_PROVIDERS, TikHub
from .trends import parse_topics


def weekly(provider, topics, db, report_dir, posts=5, comments=10, ai=None, origin="manual", contexts=None, domain="general", discovery_calls=0):
    topics = parse_topics("\n".join(topics))
    batch = {"id": uuid4().hex, "created_at": datetime.now(timezone.utc).isoformat(),
             "source": provider.source, "domain":domain, "discovery_calls":discovery_calls, "topic_origin": origin, "topics": [], "calls": 0,
             "requested_topics": topics, "status": "running"}
    contexts = contexts or {}
    initial_calls = provider.calls
    for topic in topics:
        event_id = hashlib.sha256(unicodedata.normalize("NFKC",topic).casefold().encode()).hexdigest()[:16]
        context = contexts.get(topic, {})
        meta = {"event_id":event_id,"context":context}
        if getattr(provider, "max_calls", None) is not None and provider.calls >= provider.max_calls:
            batch["topics"].append({"keyword": topic, "status": "skipped_budget", **meta})
            continue
        before = provider.calls
        try:
            data = collect(provider, topic, db, posts, comments)
            run = data["run"]
            batch["topics"].append({"keyword": topic, "status": run["status"], "error": run["error"],
                                    "run_id": run["id"], "run_started_at": run["started_at"], "calls": run["calls"],
                                    **meta, **analyse(data, ai, context)})
        except Exception as exc:
            batch["topics"].append({"keyword": topic, "status": "failed", "error": type(exc).__name__,
                                    "calls": provider.calls-before, **meta})
    batch["calls"] = provider.calls - initial_calls
    batch["status"] = "completed" if all(t["status"] == "completed" and t.get("analysis_status") != "ai_failed"
                                         for t in batch["topics"]) else "partial"
    path = Path(report_dir)
    path.mkdir(parents=True, exist_ok=True)
    save_report(path / (batch["id"]+".json"), batch)
    return batch


def save_report(path, batch):
    temporary = path.with_suffix(".tmp")
    try:
        temporary.write_text(json.dumps(batch, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def history(directory):
    return sorted(Path(directory).glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)


def report_dataset(db, batch, topic):
    if "run_id" not in topic or "run_started_at" not in topic:
        return None
    try:
        data = dataset(db, topic["run_id"])
    except (ValueError, sqlite3.Error):
        return None
    run = data["run"]
    if (run["started_at"], run["keyword"], run["source"]) == (
        topic["run_started_at"], topic["keyword"], batch["source"]
    ):
        return data
    return None


def markdown(batch):
    from .domains import preset
    label = preset(batch.get("domain","general"))["name"]
    platform = {Douyin.source: "抖音", TikHub.source: "小红书"}.get(batch["source"], "")
    post_label = "笔记" if batch["source"] == TikHub.source else "作品"
    lines = [f"# {platform}{label}每周热点与舆情简报", "",
             f"生成时间：{batch['created_at']} | 来源：{batch['source']} | 状态：{batch['status']}",
             f"主题来源：{batch['topic_origin']} | API 请求：{batch['calls']}", "",
             f"范围：采集时请求最近一周{post_label}；评论可能早于该区间。非随机样本，不代表全体用户。",
             "AI 草稿仅供核查，引用 ID 有效不等于事实已验证。"]
    if batch.get("discovery_calls"):
        lines.append(f"另有本次自动发现 API 请求：{batch['discovery_calls']}")
    if batch["source"] == "synthetic_demo":
        lines += ["**当前报告使用虚构演示数据。**"]
    for i,t in enumerate(batch["topics"],1):
        lines += ["", f"## {i}. {t['keyword']}", f"采集状态：{t['status']}"]
        if t.get("error"):
            lines.append(f"采集错误：{t['error']}")
        ctx = t.get("context", {})
        if ctx.get("period"):
            lines.append(f"热榜日期：{ctx['period']['start']} 至 {ctx['period']['end']}；缺失日期：{ctx.get('missing_dates', [])}")
            lines.append("相关新闻标题（未经事实核验）：")
            for n in ctx.get("related", []):
                lines.append(f"- {n['title']} ({n.get('url') or '无链接'})")
        if ctx.get("discovery_signals"):
            lines.append("发现依据（来源榜单快照，非历史趋势）：")
            for signal in ctx["discovery_signals"]:
                lines.append(f"- {signal['keyword']} · {signal.get('board', signal.get('candidate_source', ''))}")
        if "stats" not in t:
            continue
        s=t["stats"]
        lines += [f"样本{post_label} {s['notes']} 条，评论 {s['comments']} 条；分析状态：{t['analysis_status']}。"]
        for insight in t["insights"]:
            lines.append(f"- {insight['category']}：{insight['claim']} [{', '.join(insight['evidence_ids'])}]")
        if t["insights"]:
            lines += ["", "证据（本话题内 ID）："]
            cited = {r for x in t["insights"] for r in x["evidence_ids"]}
            for e in t["evidence"]:
                if e["id"] in cited:
                    # Text only; no provider identifiers in exported narrative.
                    lines.append(f"- {e['id']}：{e['text'].replace(chr(10), ' ')}")
    return "\n".join(lines)+"\n"

class AnalysisInProgress(RuntimeError):
    pass


def analyse_saved(path, ai):
    """Serialize submissions for the same report across sessions and processes."""
    path = Path(path).resolve()
    # SQLite releases the lock on exit, including when the submitting process dies.
    with closing(sqlite3.connect(path.with_suffix(".analysis.sqlite"), timeout=0)) as lock:
        try:
            lock.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            if str(exc) != "database is locked":
                raise
            raise AnalysisInProgress("Report analysis is already running") from None
        return _analyse_saved(path, ai)


def _analyse_saved(path, ai):
    batch = json.loads(path.read_text(encoding="utf-8"))
    if batch["source"] not in {provider.source for provider in LIVE_PROVIDERS.values()}:
        raise ValueError("AI analysis is for reviewed live evidence only")
    for topic in batch["topics"]:
        evidence = topic.get("evidence", [])
        if not evidence or topic.get("analysis_status") == "ai_draft":
            continue
        try:
            topic["insights"] = validate_insights({"insights": ai(topic["keyword"], evidence)}, evidence)
            topic["analysis_status"] = "ai_draft"
        except Exception:
            topic["analysis_status"] = "ai_failed"
    batch["status"] = "completed" if all(t["status"] == "completed" and t.get("analysis_status") != "ai_failed"
                                         for t in batch["topics"]) else "partial"
    save_report(path, batch)
    return batch
