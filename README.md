# xhsCrawler / Social Radar

A local Xiaohongshu weekly topic research MVP. Python 3.10+, SQLite, Streamlit. Reuses TrendRadar for discovery, TikHub for data and optional OpenAI for evidence-linked analysis.

## Quick start

```sh
git clone https://github.com/zhongnz/xhsCrawler.git
cd xhsCrawler
python -m pip install -r requirements.txt
python -m streamlit run weekly_app.py
```

Choose offline demo, enter topics, generate a weekly report and download it. All demo data is **synthetic**. The original single-keyword dashboard remains available with `python -m streamlit run app.py`.

## Live use

After verifying collection, storage, analysis and onward processing rights, set local environment variables (PowerShell syntax):

```powershell
$env:TIKHUB_API_KEY = "your-key"
$env:OPENAI_API_KEY = "your-key"
$env:OPENAI_MODEL = "your-supported-model"
```

OpenAI variables are optional; select a model supporting Chat Completions JSON mode. Both providers may charge. Select live mode, confirm authorisation, set a shared request ceiling then review the proposed external AI payload in the saved report before opting into AI analysis. Automated redaction is incomplete. Keep reports private.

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

The provider requests notes from the past week; comments can be older. The dataset is a bounded sample, not representative of all users. API calls are sequential, capped, without automatic paid retries. Do not publish collected data or credentials. Enforce applicable retention and deletion requirements; local data is gitignored. The dashboard binds to localhost.

See [product scope](docs/PRODUCT.md) and [collector scope](docs/MVP.md). Live TikHub response mappings, TrendRadar MCP connection and OpenAI integration still require real end-to-end smoke tests; mocked tests are not proof of availability.

Provider docs: [search](https://docs.tikhub.io/420136398e0), [detail](https://docs.tikhub.io/420136391e0), [comments](https://docs.tikhub.io/420136394e0). [TrendRadar MCP](https://trendradar.sandev.cc/zh/docs/mcp/).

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
