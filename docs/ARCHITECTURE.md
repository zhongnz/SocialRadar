# Integrated MVP architecture

TrendRadar collector and MCP use upstream containers with shared configuration/output. Social Radar uses one local Python application, SQLite and JSON reports. TikHub is the only social supplier. OpenAI analysis is optional and requires reviewed evidence. No new crawler, vector store, event graph or message broker.

Discovery calls upstream get_latest_news, get_trending_topics (today only), aggregate_news (weekly range), generate_summary_report and get_news_by_date (coverage probes). Event context calls find_related_news and analyze_topic_trend. Aggregate representative titles are candidate search terms, not verified event identities. Edit search terms before spending. Event IDs hash normalized exact keywords; semantic merging across batches remains limited. Missing daily coverage masks upstream zeroes; successful day probes do not prove complete coverage.

Dashboard: today, weekly, workspace/report, settings. Workflow supports manual keywords and automatic candidate selection via CLI; optional weekly scheduler is opt-in, capped, and claims at most one attempt each Monday in Asia/Shanghai. It creates a local evidence report, never sends unattended comments to an external LLM. AI analysis remains a separate reviewed step. Failed scheduled attempts need manual review, not automatic paid retries.

Docker Compose initializes upstream configuration on first start, then runs collector, MCP and dashboard. Only dashboard binds host loopback. Optional scheduler profile uses the same app image and data folder. Upstream latest tags/config can drift: pin matching tested versions before deployment. No real service or Docker runtime test has been performed by this development session. CI covers synthetic data, mocked MCP response shapes and dashboard. Real credentials and upstream collection rights are required for live acceptance.

Remaining: live TikHub and MCP smoke tests, verified news content rather than headlines, better semantic event grouping, notification, reliable scheduled AI only with appropriate reviewed/approved processing, budget monitoring across manual and scheduled runs, deployment/version validation.
