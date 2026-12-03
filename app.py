import os
import streamlit as st
from dotenv import load_dotenv
from xhscrawler.core import collect, dataset
from xhscrawler.provider import Demo, Douyin, TikHub

load_dotenv(".env", interpolate=False)
st.set_page_config(page_title="xhsCrawler", layout="wide")
st.title("话题研究")
st.caption("样本不代表全体公众。")
providers = {"离线演示（虚构数据）": Demo, "抖音实时采集": Douyin, "小红书实时采集": TikHub}
provider_type = providers[st.radio("数据来源", list(providers))]
live = provider_type is not Demo
db = f"data/{provider_type.storage_mode}.sqlite"
post_label = "笔记" if provider_type is TikHub else "作品"
with st.form("collect"):
    keyword = st.text_input("关键词", "AI智能眼镜")
    posts = st.slider(f"最多{post_label}", 1, 30, 5)
    comments = st.slider("每篇最多评论", 0, 50, 10)
    budget = st.number_input("最多 API 请求", 1, 100, 15)
    authorised = st.checkbox("我确认具备数据使用权限并接受付费请求") if live else False
    submitted = st.form_submit_button("开始采集")
if submitted:
    if live and (not authorised or not os.getenv("TIKHUB_API_KEY")):
        st.error("实时模式需要数据授权确认及本地 TIKHUB_API_KEY 环境变量。")
    else:
        try:
            with st.spinner("采集中"):
                collect(provider_type(os.environ["TIKHUB_API_KEY"], budget) if live else Demo(),
                        keyword, db, posts, comments)
        except (ValueError, RuntimeError) as exc:
            st.error(str(exc))
try:
    result = dataset(db)
except ValueError:
    st.info("暂无数据。请先运行一次采集。")
    st.stop()
run = result["run"]
st.subheader(run["keyword"])
if run["source"] == "synthetic_demo":
    st.warning("当前显示虚构演示数据。")
if run["status"] != "completed":
    st.warning(f"采集状态：{run['status']} — {run['error'] or '尚未完成'}")
a,b,c = st.columns(3)
a.metric(post_label, len(result["notes"]))
b.metric("评论样本", len(result["comments"]))
c.metric("API 请求", run["calls"])
st.caption(f"来源：{run['source']} | 采集时间：{run['started_at']} | Run #{run['id']}")
st.subheader(post_label)
st.dataframe(result["notes"], use_container_width=True)
st.subheader("评论")
st.dataframe(result["comments"], use_container_width=True)
import json
st.download_button("导出 JSON（注意隐私）", json.dumps(result, ensure_ascii=False, indent=2),
                   file_name=f"run-{run['id']}.json", mime="application/json")
