"""Small batch workflow and persistent, evidence-linked weekly reports."""
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from .core import collect
from .analyst import analyse
from .trends import parse_topics


def weekly(provider, topics, db, report_dir, posts=5, comments=10, ai=None, origin="manual"):
    topics = parse_topics("\n".join(topics))
    batch = {"id": uuid4().hex, "created_at": datetime.now(timezone.utc).isoformat(),
             "source": provider.source, "topic_origin": origin, "topics": [], "calls": 0,
             "requested_topics": topics, "status": "running"}
    for topic in topics:
        if getattr(provider, "max_calls", None) is not None and provider.calls >= provider.max_calls:
            batch["topics"].append({"keyword": topic, "status": "skipped_budget"})
            continue
        before = provider.calls
        try:
            data = collect(provider, topic, db, posts, comments)
            batch["topics"].append({"keyword": topic, "status": data["run"]["status"],
                                    "run_id": data["run"]["id"], "calls": provider.calls-before,
                                    **analyse(data, ai)})
        except Exception as exc:
            batch["topics"].append({"keyword": topic, "status": "failed", "error": type(exc).__name__,
                                    "calls": provider.calls-before})
    batch["calls"] = provider.calls
    batch["status"] = "completed" if all(t["status"] == "completed" and t.get("analysis_status") != "ai_failed"
                                         for t in batch["topics"]) else "partial"
    path = Path(report_dir)
    path.mkdir(parents=True, exist_ok=True)
    (path / (batch["id"]+".json")).write_text(json.dumps(batch, ensure_ascii=False, indent=2), encoding="utf-8")
    return batch


def history(directory):
    return sorted(Path(directory).glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)


def markdown(batch):
    lines = ["# 小红书每周热点与舆情简报", "",
             f"生成时间：{batch['created_at']} | 来源：{batch['source']} | 状态：{batch['status']}",
             f"主题来源：{batch['topic_origin']} | API 请求：{batch['calls']}", "",
             "范围：采集时请求最近一周笔记；评论可能早于该区间。非随机样本，不代表全体用户。",
             "AI 草稿仅供核查，引用 ID 有效不等于事实已验证。"]
    if batch["source"] == "synthetic_demo":
        lines += ["**虚构演示：不是实际小红书数据。**"]
    for i,t in enumerate(batch["topics"],1):
        lines += ["", f"## {i}. {t['keyword']}", f"采集状态：{t['status']}"]
        if "stats" not in t:
            continue
        s=t["stats"]
        lines += [f"样本笔记 {s['notes']} 篇，评论 {s['comments']} 条；分析状态：{t['analysis_status']}。"]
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

def analyse_saved(path, ai):
    """Analyse exactly the saved evidence reviewed by the operator; no new collection."""
    from .analyst import validate_insights
    path = Path(path)
    batch = json.loads(path.read_text(encoding="utf-8"))
    if batch["source"] != "tikhub":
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
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(batch, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)
    return batch
