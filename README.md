# xhsCrawler

A small Xiaohongshu (RedNote) research collector for weekly topic monitoring. Python 3.10+, SQLite, optional Streamlit. No browser automation or large-scale scraping.

## Quick start

```sh
git clone https://github.com/zhongnz/xhsCrawler.git
cd xhsCrawler
python -m xhscrawler collect "AI智能眼镜" --demo
python -m xhscrawler export --db data/demo.sqlite --out data/demo.json
python -m unittest discover -s tests -v
```

The demo contains **synthetic data**, not actual Xiaohongshu records.

Optional local UI:

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Live collection

Use an authorised TikHub account only after confirming the intended collection, storage and analysis rights, including any export or onward processing. TikHub is a third-party provider, not the platform's official API. Requests may incur fees, even for upstream errors. Do not publish credentials or collected data.

Set the API key in your local environment (PowerShell: `$env:TIKHUB_API_KEY = "your-key"`; bash: `export TIKHUB_API_KEY="your-key"`). Then:

```sh
python -m xhscrawler collect "AI智能眼镜" --live --authorised --posts 5 --comments 10 --max-calls 15
python -m xhscrawler export --db data/live.sqlite --out data/live.json
```

The default live search filters to the past week. The comment sample is latest-first, not a representative survey, and can include older comments on eligible notes. The collector uses a hard request cap per run, sequential calls, no automatic paid retries, and does not download media or collect profile fields. A run can be partial; inspect its status and counts. Live response shapes have not yet been validated with a paid API key. Synthetic parser tests are not evidence of provider availability.

The dashboard is local-only by default. Export contains comment text that may include personal information; keep it private and review/redact it before external processing. Use a retention policy consistent with your authorisation; remove local databases and exports when no longer permitted.

## Design

See [MVP scope](docs/MVP.md). Start with keyword-driven collection; TrendRadar integration and AI summaries come after the live data contract is verified.

Provider documentation: [search](https://docs.tikhub.io/420136398e0), [detail](https://docs.tikhub.io/420136391e0), [comments](https://docs.tikhub.io/420136394e0).
