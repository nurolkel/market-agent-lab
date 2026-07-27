# AGENTS.md

Project context for AI agents working in this repo. Warp applies this file
automatically; keep it short and high-signal.

## What this project is
A continuously-running **local** market-research agent. Each cycle:
yfinance price history → technical metrics → screen Dow 30 + S&P 500 for
pullback opportunities → rank top ETFs → fetch recent RSS news → ask a local
**Ollama** model to write a quantitative report tagged with time horizons. Every
run also stores metrics in `data/market_agent.db` and the report itself starts
with a raw-numbers appendix before the LLM summary. Output is markdown in
`reports/` (`latest.md` is always the newest).

> Research/educational only — **not financial advice**. Never add order
> execution or brokerage integration.

## Commands
- Interactive menu: `uv run python main.py` (choose run once, continuous, or
  custom ticker scan).
- Run once without the menu: `RUN_ONCE=true uv run python main.py`
- Continuous mode (uses `SCAN_INTERVAL_HOURS`): `uv run python main.py` → pick
  interval `2`–`4` from the menu.
- Custom ticker scan (e.g. just `AAPL, TSLA`): `uv run python main.py` → `3`.
- Review portfolio (daily + total P/L): `uv run python main.py` → `5`.
- Tests (offline): `uv run pytest`
- Add deps with uv: `uv add <pkg>` / `uv add --dev <pkg>` (keep `uv.lock` in sync).

## Architecture (SOLID) — respect these boundaries
Composition root is `main.py`; it constructs concretes and injects them. High-level
code depends on the `Protocol`s in `src/interfaces.py`, never on concretes.
New here? `READING_ORDER.md` has the recommended reading order and a dependency map.
- `src/config.py` — `AppConfig`, env-driven (`AppConfig.from_env()` loads `.env`). Defaults live here.
- `src/io_utils.py` — JSON load/dump + `normalize_tickers` (uppercases & de-dupes).
- `src/market_data.py` — `YFinanceProvider`. **Allowed to do network I/O.**
- `src/rss.py` — `GoogleNewsRSSProvider`. **Allowed to do network I/O** (RSS feeds).
- `src/universe.py` — Dow 30, curated ETF list, cached S&P 500 (+ static fallback), and custom-ticker mode. **Allowed to do network I/O** (Wikipedia fetch).
- `src/indicators.py` — pure functions on pandas Series. **No I/O, no side effects.**
- `src/metrics.py` — `TickerMetrics` + `compute_metrics` (composes indicators).
- `src/screening.py` — `OpportunityScreener`, `ETFRanker` (pure DataFrame strategies).
- `src/portfolio.py` — `PortfolioAnalyzer` (enrichment + P&L).
- `src/prompt.py` — `PromptBuilder` + `SYSTEM_PROMPT`.
- `src/report_numbers.py` — pure formatter for the raw-numbers appendix in the report.
- `src/local_ai.py` — `OllamaClient` (implements `LLMClient`).
- `src/report.py` — `FileReportSink` (writes dated file + `latest.md`).
- `src/storage.py` — `MetricsStore` (SQLite persistence for runs and metrics).
- `src/ollama_check.py` — `OllamaLauncher` (health check + auto-start `ollama serve`).
- `src/menu.py` — interactive startup menu.
- `src/agent.py` / `src/runner.py` — one cycle, and the run-once/loop scheduler.

## Conventions
- New indicators go in `indicators.py` as pure functions; surface them via `metrics.py`.
- New screens/rankers are new strategy classes in `screening.py` (Open/Closed — don't edit existing ones).
- Keep network strictly inside `market_data.py`, `src/rss.py`, and `src/universe.py`; everything else takes data as arguments.
- New persistent state → `src/storage.py` (or a new store module), called from `src/agent.py`.
- New report formatting → keep it pure in `src/report_numbers.py` and have `src/agent.py` prepend/append it.
- Tests must run **offline**: inject `FakeMarketDataProvider` / `FakeLLMClient` / `FakeRSSProvider` from `tests/helpers.py`. No real network or Ollama in tests.
- The LLM is small (default `gemma4:e2b`). Keep prompt tables compact; the prompt must require per-ticker watchlist coverage and `[SHORT-TERM]`/`[LONG-TERM]` tags.
- Prefer plain Python floats out of indicators; use NaN for "not enough data".

## Configuration
All runtime settings come from environment variables (see `.env` / `.env.example`);
`src/config.py` holds the defaults and is the single source of truth for option names.
To run against Ollama on another machine, set `OLLAMA_HOST`.

## Data files (user-maintained)
`portfolio.json` and `watchlist.json` are edited by hand. **Do not rewrite them.**
De-duplicate in code (`normalize_tickers`) instead.
