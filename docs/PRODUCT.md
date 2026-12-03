# Social Radar v0.2 — end-to-end MVP

One local product, one social data supplier. Reuse TrendRadar MCP, TikHub and OpenAI rather than building scraping or AI infrastructure.

1. Run the weekly dashboard: python -m streamlit run weekly_app.py
2. Enter topics manually or import the last seven calendar days of available TrendRadar news titles.
3. Review candidates and choose up to ten topics. Exact-title recurrence across available days is a simple heuristic, not a comprehensive trend ranking.
4. Collect bounded samples using the existing TikHub adapter. One shared request ceiling applies to the entire batch.
5. Review sample stats and the exact proposed redacted AI payload; explicitly opt in to request an evidence-linked draft.
6. Download a Markdown report or private JSON evidence bundle. Historic reports live under data/reports.

Demo mode is synthetic and makes no paid API calls. Live collection and external AI processing are independent opt-ins. Confirm applicable rights and review personal data before AI processing. Automatic redaction only covers some common patterns and is not comprehensive. The evidence sample is limited to 60 excerpts per topic and is not random. No population sentiment estimates. The model's references are checked for existence, not semantic entailment. Do not expose the dashboard publicly.

TrendRadar: deploy independently, enable its MCP service at localhost:3333/mcp, and accumulate real historical data. The client queries one explicit date per call because the upstream range function may use only the start date. Missing dates are shown. No automatic triggering of upstream crawls. Review imported headlines as search keywords.

OpenAI: set OPENAI_API_KEY and OPENAI_MODEL to a model supporting Chat Completions JSON mode. This is optional and incurs separate charges. Without AI, the report contains counts and evidence; demo has clearly labelled illustrative insights. The live model and TrendRadar server have not yet been smoke-tested. User data and credentials are not committed.

MVP exclusions: alternative providers, video processing, user profiles, sentiment percentages, automated scheduling, cross-platform entity resolution, production multi-user hosting. Add only after a live end-to-end test.
