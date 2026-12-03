# Domain Intelligence MVP

Reuse TrendRadar (NewsNow, historical aggregation), TikHub (Douyin creator boards and existing video/comments; Xiaohongshu optional), SQLite, Streamlit, existing scheduler and OpenAI. No additional infrastructure.

- Memes: Douyin platform feature overall/rising, music and challenge boards, Bilibili/Weibo/Tieba signals.
- Gaming: Douyin game overall/rising, Bilibili/Steam/Weibo signals.
- Both: exact normalized keyword dedup with source signals retained. Upstream aggregation handles similar headlines; optional reviewed-title LLM classification groups candidates. Human-reviewed selection in UI; CLI/scheduler chooses vertical board candidates only, never arbitrary mixed headlines.
- Board docs: https://docs.tikhub.io/346680201e0, https://docs.tikhub.io/346680204e0, https://docs.tikhub.io/346680205e0. Public schemas do not show full nested results; parser fails visibly on unknown shapes. Actual response mappings need live verification.
- Report context, evidence, budgets and saved analysis reuse existing code. Independent report directories by domain/provider, shared provider DBs, explicit AI payload approval.
- Scheduled weekly execution uses one shared request budget. Manual board and deep collection buttons have separate budgets. No automatic external AI transmission. Existing general scheduler remains default.
- No additional crawler, Redis, vector DB, agent framework or service. RSSHub, TapTap, Bilibili deep comments, media analysis, six-hour polling and notification remain optional extensions. First observed snapshots do not imply true origin or population statistics.
