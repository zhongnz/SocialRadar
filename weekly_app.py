import json
import os
import streamlit as st
from dotenv import load_dotenv
from xhscrawler.provider import Demo, Douyin, TikHub
from xhscrawler.trends import DEMO_TOPICS, parse_topics
from xhscrawler.weekly import AnalysisInProgress, analyse_saved, history, markdown, report_dataset
from xhscrawler.analyst import openai_analysis, redact
from xhscrawler.discovery import discover, query
from xhscrawler.workflow import execute
from xhscrawler.domains import DOMAINS, preset, domain_discovery
from xhscrawler.classify import classify, payload

load_dotenv(".env", interpolate=False)
st.set_page_config(page_title="Social Radar", layout="wide")
st.title("SocialRadar · 每周热点")
domain=st.sidebar.selectbox("监测频道",list(DOMAINS),format_func=lambda d:preset(d)["name"])
config=preset(domain)
if st.session_state.get("active_domain") != domain:
    for k in ("topics","pending_topics","trend_result","discovery","discovery_今日热点","discovery_本周热点"):
        st.session_state.pop(k,None)
    st.session_state["active_domain"]=domain
providers = {"离线演示": Demo, "抖音实时采集": Douyin, "小红书实时采集": TikHub}
provider_type = providers[st.radio("模式", list(providers), horizontal=True)]
live = provider_type is not Demo
mode = provider_type.storage_mode
post_label = "笔记" if provider_type is TikHub else "作品"
db, folder = f"data/{mode}.sqlite", f"data/reports/{mode}"
if domain!="general":
    folder += "/"+domain
    st.caption(config["focus"])
if not live:
    st.warning("离线社媒数据为虚构演示；若查询 TrendRadar，热榜为独立真实来源，不会混入演示报告。")
page = st.sidebar.radio("导航", ["工作台 / 报告","今日热点","本周热点","系统设置"])
if page == "系统设置":
    st.write("TrendRadar MCP", os.getenv("TRENDRADAR_MCP_URL","http://127.0.0.1:3333/mcp"))
    st.write("TikHub Key", "已配置" if os.getenv("TIKHUB_API_KEY") else "未配置")
    st.write("OpenAI Key", "已配置" if os.getenv("OPENAI_API_KEY") else "未配置")
    st.write("模型", os.getenv("OPENAI_MODEL") or "未配置")
    st.caption("密钥使用本地环境变量或 .env；计划任务默认关闭。")
    if st.button("检查 TrendRadar 连接"):
        try:
            st.write("连接正常" if query([("status","get_system_status",{})])["status"].get("success") else "数据不可用")
        except Exception:
            st.error("连接失败")
    st.stop()
def load_candidates(days):
    if domain=="general":
        return discover(days)
    return domain_discovery(domain,days,data_dir="data")

if page in ("今日热点","本周热点"):
    st.subheader(page)
    if st.button("刷新热点"):
        try:
            with st.spinner("查询 TrendRadar"):
                st.session_state["discovery_"+page]=load_candidates(1 if page=="今日热点" else 7)
        except Exception:
            st.error("TrendRadar 不可用；检查服务和数据积累。")
    if domain!="general" and live:
        allowed=st.checkbox("确认付费榜单请求与数据权限",key="board_consent_"+page)
        if st.button("获取抖音专项榜单",disabled=not allowed):
            if not os.getenv("TIKHUB_API_KEY"):
                st.error("需要 TIKHUB_API_KEY")
            else:
                with st.spinner("读取垂直榜单…"):
                    st.session_state["discovery_"+page]=domain_discovery(domain,1 if page=="今日热点" else 7,Douyin(os.environ["TIKHUB_API_KEY"],len(config["boards"])),data_dir="data")
    current=st.session_state.get("discovery_"+page)
    if current:
        st.caption(f"日期范围：{current['period']}；缺失日期：{current['missing_dates']}")
        if current["unavailable"]:
            st.warning("部分工具或日期不可用："+ "；".join(current["unavailable"]))
        if domain!="general":
            st.caption("候选未经领域分类或核验；专项榜单是查询时的快照，不是历史一周全量。")
            st.write("专项榜单请求数",current.get("board_calls",0))
            if current.get("boards"):
                st.dataframe(current["boards"])
        if page=="今日热点":
            st.dataframe(current["daily_keywords"])
            st.dataframe(current["latest"])
        st.subheader("聚合事件候选")
        st.dataframe(current["candidates"])
        if current["summary"] and domain=="general":
            st.markdown(current["summary"])
        if domain!="general" and live and current["candidates"]:
            with st.expander("可选：AI 筛选及归并候选"):
                st.caption("以下是将发送至 OpenAI 的全部候选文本。脱敏不完整，需确认数据权限。")
                st.dataframe(payload(current))
                consent_classify=st.checkbox("确认候选外传与模型费用",key="classify_consent_"+page)
                if st.button("AI 筛选候选",disabled=not consent_classify):
                    try:
                        groups=classify(current,domain,os.getenv("OPENAI_API_KEY"),os.getenv("OPENAI_MODEL"))
                        current["classified"]=groups
                    except Exception:
                        st.error("AI 筛选失败；可以手动选题。")
                if "classified" in current:
                    st.dataframe(current["classified"])
                    if current["classified"] and st.button("将 AI 前3组加入工作台"):
                        st.session_state["pending_topics"]="\n".join(g["keyword"] for g in current["classified"][:3])
                        st.session_state["discovery"]=current
                        st.success("已加入，请在工作台审核搜索词。")
        if current["candidates"] and st.button("将前3个候选加入工作台"):
            st.session_state["pending_topics"]="\n".join(c["keyword"] for c in current["candidates"][:3])
            st.session_state["discovery"]=current
            st.success("已加入；请在左侧切换至工作台。")
    st.stop()
if st.button("从本地 TrendRadar 读取近7天热点"):
    try:
        with st.spinner("读取已有热榜…"):
            found = load_candidates(7)
        st.session_state["trend_result"] = found
        st.session_state["discovery"] = found
    except Exception:
        st.error("TrendRadar MCP 不可用，请检查本地 3333 端口、历史数据及 mcp 依赖。")
found = st.session_state.get("trend_result")
if found:
    st.caption(f"日期范围：{found['period']}；由 TrendRadar 聚合排序，非全网热度。")
    if found["missing_dates"]:
        st.write("缺少数据日期：", found["missing_dates"])
    if domain!="general" and found.get("unavailable"):
        st.warning("部分数据源不可用："+ "；".join(found["unavailable"]))
    st.dataframe(found["candidates"])
    if found["candidates"] and st.button("使用前3个候选"):
        st.session_state["pending_topics"] = "\n".join(x["keyword"] for x in found["candidates"][:3])
if "pending_topics" in st.session_state:
    st.session_state["topics"] = st.session_state.pop("pending_topics")
if "topics" not in st.session_state:
    st.session_state["topics"] = "\n".join(config["demo"]) if not live else ""
with st.form("weekly"):
    raw = st.text_area("本周主题（每行一个，可编辑）", key="topics")
    a,b,c = st.columns(3)
    posts = a.number_input(f"每话题最多{post_label}", 1, 30, 5)
    comments = b.number_input("每篇最多评论", 0, 50, 10)
    budget = c.number_input("整批 API 请求上限", 1, 100, 40)
    consent = st.checkbox("确认采集、保存权限及付费请求") if live else False
    submit = st.form_submit_button("生成周报")
if submit:
    try:
        topics = parse_topics(raw)
        if live and (not consent or not os.getenv("TIKHUB_API_KEY")):
            raise ValueError("真实模式需要授权及 TIKHUB_API_KEY")
        with st.spinner("采集和生成报告…"):
            execute(provider_type(os.environ["TIKHUB_API_KEY"], int(budget)) if live else Demo(),
                    topics, posts=int(posts), comments=int(comments), discovery=st.session_state.get("discovery") if live else None, domain=domain)
    except ValueError as exc:
        st.error(str(exc))
paths = history(folder)
if not paths:
    st.info("先生成一份周报。")
    st.stop()
selected = st.selectbox("历史报告", paths, format_func=lambda p: p.stem)
batch = json.loads(selected.read_text(encoding="utf-8"))
a,b,c = st.columns(3)
a.metric("主题",len(batch["topics"]))
b.metric(post_label,sum(t.get("stats",{}).get("notes",0) for t in batch["topics"]))
c.metric("评论",sum(t.get("stats",{}).get("comments",0) for t in batch["topics"]))
st.caption(f"数据来源：{batch['source']} · 状态：{batch['status']} · 生成时间：{batch['created_at']}")
if batch["status"] != "completed":
    st.warning("部分任务或分析未完成，请核查状态。")
for t in batch["topics"]:
    with st.expander(t["keyword"]+" · "+t["status"], expanded=True):
        if t.get("error"):
            st.warning(t["error"])
        if "stats" not in t:
            continue
        st.write(t["stats"])
        ctx=t.get("context",{})
        if ctx:
            st.caption(f"事件 ID：{t.get('event_id')} · 热榜日期：{ctx.get('period')}")
            if ctx.get("missing_dates") or ctx.get("unavailable"):
                st.warning("历史覆盖不足或部分查询失败，不能将缺失当作零。")
            if ctx.get("trend"):
                st.line_chart(ctx["trend"],x="date",y="count")
            if ctx.get("related"):
                st.caption("相关热榜标题（未经事实核验）")
                st.dataframe(ctx["related"])
        st.caption("分析状态："+t["analysis_status"])
        for insight in t["insights"]:
            st.write(insight["category"]+"："+insight["claim"])
            st.caption("证据："+", ".join(insight["evidence_ids"]))
        st.dataframe(t["evidence"])
        if "run_id" in t:
            data = report_dataset(db, batch, t)
            if data is None:
                st.info("原始采集记录无法核验，仍可查看报告中保存的证据。")
            else:
                st.dataframe(data["notes"])
                st.dataframe(data["comments"])
if live:
    with st.expander("可选：审核后生成 AI 分析"):
        st.warning("以下为拟发送至 OpenAI 的全部文本。自动脱敏不完整；发现个人信息或不允许外传的内容时不要提交。")
        for t in batch["topics"]:
            if t.get("evidence"):
                st.text(redact(t["keyword"]))
                st.dataframe([{"id":e["id"],"kind":e["kind"],"text":redact(e["text"])} for e in t["evidence"]])
        consent_ai = st.checkbox("已审核以上文本、确认外传和 AI 分析权限并接受费用", key="ai_"+batch["id"])
        if st.button("生成 AI 分析", disabled=not consent_ai, key="submit_"+batch["id"]):
            if not os.getenv("OPENAI_API_KEY") or not os.getenv("OPENAI_MODEL"):
                st.error("需要 OPENAI_API_KEY 和 OPENAI_MODEL")
            else:
                try:
                    with st.spinner("生成证据关联分析…"):
                        analyse_saved(selected, lambda k,e: openai_analysis(k,e,os.environ["OPENAI_API_KEY"],os.environ["OPENAI_MODEL"], domain=batch.get("domain","general")))
                except AnalysisInProgress:
                    st.info("此报告正在另一个会话中分析。")
                else:
                    st.rerun()
st.caption("非随机样本。AI 草稿及原始文本需人工核查；报告可能含个人信息，勿直接公开。")
st.download_button("下载周报 Markdown", markdown(batch), "weekly-report.md")
st.download_button("下载证据 JSON（私用）", json.dumps(batch,ensure_ascii=False,indent=2), "weekly-report.json")
