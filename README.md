# SocialRadar

A local weekly topic research tool for Douyin and Xiaohongshu. Python 3.10+, SQLite, Streamlit. Uses TrendRadar for discovery, TikHub for data and optional OpenAI for evidence-linked analysis.

## Quick start

```sh
git clone https://github.com/zhongnz/SocialRadar.git
cd SocialRadar
python -m pip install -r requirements.txt
python -m streamlit run weekly_app.py
```

Choose offline demo, enter topics, generate a weekly report and download it. All demo data is **synthetic**. The original single-keyword dashboard remains available with `python -m streamlit run app.py`.

## Live use

After verifying collection, storage, analysis and onward processing rights, copy `.env.example` to `.env` and fill in the keys, or set environment variables (PowerShell syntax):

```powershell
$env:TIKHUB_API_KEY = "your-key"
$env:OPENAI_API_KEY = "your-key"
$env:OPENAI_MODEL = "your-supported-model"
```

OpenAI variables are optional; select a model supporting Chat Completions JSON mode. Both providers may charge. Select live mode, confirm authorisation, set a shared request ceiling then review the proposed external AI payload in the saved report before opting into AI analysis. Automated redaction is incomplete. Keep reports private.

Choose **抖音实时采集** for Douyin. Douyin reports and SQLite data live under `data/reports/douyin` and `data/douyin.sqlite`. Existing Xiaohongshu reports remain available under **小红书实时采集**. The CLI and optional scheduler default to Douyin. Both CLI entry points accept `--platform xiaohongshu` for Xiaohongshu.

TrendRadar is optional: run the existing TrendRadar project and its MCP service at `http://127.0.0.1:3333/mcp`. After it has collected data, use the dashboard's import button to get up to ten aggregate candidate titles from available dates in the last seven days. Review and edit them before collection. This uses TrendRadar aggregation, not a comprehensive trend ranking.

## CLI and tests

```sh
python -m xhscrawler collect "AI智能眼镜" --demo
python -m xhscrawler export --db data/demo.sqlite --out data/demo.json
python -m unittest discover -s tests -v
```

Live CLI (requires authorisation and TIKHUB_API_KEY):

```sh
python -m xhscrawler collect "AI智能眼镜" --live --authorised --posts 5 --comments 10 --max-calls 15
```

Both providers request posts from the past week. Comments can be older. The dataset is a bounded sample, not representative of all users. API calls are sequential, capped, without automatic paid retries. Do not publish collected data or credentials. Enforce applicable retention and deletion requirements; local data is gitignored. The dashboard binds to localhost.

See [product scope](docs/PRODUCT.md) and [collector scope](docs/MVP.md). Live TikHub response mappings, TrendRadar MCP connection and OpenAI integration still require real end-to-end smoke tests; mocked tests are not proof of availability.

Douyin uses [video search](https://docs.tikhub.io/370212780e0) and [comments](https://docs.tikhub.io/186826225e0). Xiaohongshu uses [search](https://docs.tikhub.io/420136398e0), [detail](https://docs.tikhub.io/420136391e0), and [comments](https://docs.tikhub.io/420136394e0). [TrendRadar MCP](https://trendradar.sandev.cc/zh/docs/mcp/).

## Integrated Docker deployment (v0.3)

```sh
cp .env.example .env
docker compose up -d --build
```

Open http://127.0.0.1:8501. First start initializes upstream TrendRadar config and fetches current data; historical coverage accumulates over time. Only the dashboard is exposed on host loopback. The default application mode is demo. Configure real API keys and review data rights before enabling live collection. No paid social calls at startup. Upstream images and configuration currently use latest; validate compatibility before production.

Automatic candidate selection (local or via `docker compose exec app`):

```sh
python -m xhscrawler.workflow
```

Live: `python -m xhscrawler.workflow --live --authorised --limit 3 --max-calls 40`. The optional scheduler uses `ENABLE_LIVE_SCHEDULE=true` in .env and `docker compose --profile scheduled up -d --build`; it runs Monday from 09:00 China time, once per week, and only generates local evidence reports. External AI still requires review in the dashboard. To disable: `docker compose stop scheduler`. See [architecture](docs/ARCHITECTURE.md).

## Domain channels (v0.4)

Select 通用热点 / 网络热梗 / 游戏热点 in the sidebar. Today/weekly pages query TrendRadar sources for that channel. In live mode, explicitly approve optional paid Douyin vertical boards (memes: up to 4 calls, gaming: up to 2). Board response mapping is conservative and must be verified with real samples; unsupported responses are shown as unavailable. Board discovery and manual collection have separate request ceilings; CLI automatic discovery shares one provider request cap. Board snapshots are saved locally, not reconstructed for earlier dates. Imported candidates need review: source category does not prove domain relevance.

Domain demo: `python -m xhscrawler.workflow --domain memes`. Live automatic: `python -m xhscrawler.workflow --live --authorised --domain gaming --max-calls 40`. Only vertical board candidates are selected automatically. Manual keywords can use either existing provider. Reports are separated by channel and provider; reviewed AI analysis uses a channel-specific prompt. Existing general reports remain unchanged.

Optional scheduler: set `SCHEDULE_DOMAINS=memes,gaming` and explicitly enable live scheduling. The weekly request ceiling is shared across both domains. AI still requires manual review; no unattended model requests. On today/weekly pages, optional reviewed-title AI classification proposes grouped search terms before deep collection. Docker init extends compatible upstream configuration with Bilibili popular/ranking and Steam sources, preserving existing entries. Availability depends on the NewsNow instance. See [domain architecture](docs/DOMAINS.md).
