# Reading order & mental model

Read the files in this order to build an accurate mental model fast. The guiding
rule: **dependencies point toward the abstractions** (`interfaces.py`) and the
**pure core** (`indicators.py`); only the edges touch the outside world.

## Where side effects live (memorize this first)
- **Network** → `src/market_data.py` (yfinance), `src/universe.py` (Wikipedia fetch), and `src/rss.py` (Google News RSS).
- **LLM call** → `src/local_ai.py`.
- **Disk writes** → `src/report.py` (reports), `src/storage.py` (SQLite DB), and the S&P cache in `src/universe.py`.
- **Process management** → `src/ollama_check.py` (starts `ollama serve` if needed).
- **Terminal UI** → `src/menu.py` (interactive menu) and `src/market_data.py` (progress bar).
- Everything else is pure: it takes data in and returns data out.

## Recommended reading order
1. `AGENTS.md` — what the project is + conventions (1 min).
2. `README.md` — how to run it.
3. `src/config.py` — `AppConfig`: every knob and its default.
4. `src/interfaces.py` — the `Protocol`s (`MarketDataProvider`, `LLMClient`, `ReportSink`, `RSSProvider`). **These are the contracts the whole app is built around.**
5. `src/io_utils.py` — tiny JSON + `normalize_tickers` helpers.
6. `src/indicators.py` — pure math (SMA, RSI, MACD, returns…). The leaves of the tree.
7. `src/metrics.py` — `TickerMetrics` + `compute_metrics`: composes the indicators into one per-ticker bundle.
8. `src/market_data.py` — `YFinanceProvider` (implements `MarketDataProvider`).
9. `src/universe.py` — what gets scanned: Dow 30, ETF list, cached S&P 500, plus custom ticker mode.
10. `src/screening.py` — `OpportunityScreener` + `ETFRanker` (pure DataFrame strategies).
11. `src/portfolio.py` — `PortfolioAnalyzer`: holdings → P&L + enrichment.
12. `src/prompt.py` — `PromptBuilder` + `SYSTEM_PROMPT`: turns everything into the LLM prompt.
13. `src/local_ai.py` — `OllamaClient` (implements `LLMClient`).
14. `src/report.py` — `FileReportSink` (implements `ReportSink`).
15. `src/report_numbers.py` — formats raw metrics for the final report (pure).
16. `src/storage.py` — `MetricsStore`: SQLite persistence for runs and metrics.
17. `src/rss.py` — `GoogleNewsRSSProvider` (implements `RSSProvider`).
18. `src/ollama_check.py` — `OllamaLauncher`: health check + auto-start.
19. `src/menu.py` — interactive startup menu.
20. `src/agent.py` — `ResearchAgent.run_cycle()`: the orchestration that ties it together.
21. `src/runner.py` — `Scheduler`: run-once vs. indefinite loop.
22. `main.py` — composition root: builds the concretes and injects them.
23. `tests/helpers.py` then any `tests/test_*.py` — fakes + how each piece is verified.

## Dependency tree (who uses whom)
```mermaid
graph TD
  main["main.py (composition root)"] --> config["config.py"]
  main --> menu["menu.py"]
  main --> ollama_check["ollama_check.py"]
  main --> runner["runner.py (Scheduler)"]
  main --> agent["agent.py (ResearchAgent)"]
  main --> market["market_data.py"]
  main --> ai["local_ai.py"]
  main --> report["report.py"]
  main --> rss["rss.py"]
  main --> storage["storage.py"]

  runner --> agent
  agent --> interfaces["interfaces.py (Protocols)"]
  agent --> universe["universe.py"]
  agent --> metrics["metrics.py"]
  agent --> screening["screening.py"]
  agent --> portfolio["portfolio.py"]
  agent --> prompt["prompt.py"]
  agent --> report_numbers["report_numbers.py"]
  agent --> storage
  agent --> rss
  agent --> io["io_utils.py"]

  metrics --> indicators["indicators.py"]
  prompt --> metrics
  prompt --> portfolio
  universe --> config
  menu --> config
  ollama_check --> config

  market -. implements .-> interfaces
  ai -. implements .-> interfaces
  report -. implements .-> interfaces
  rss -. implements .-> interfaces
```

## One cycle, end to end (the data flow)
```
main.py
  └─ AppConfig.from_env()                      # read .env
  └─ OllamaLauncher.ensure_running()           # start Ollama if needed
  └─ show menu (or obey RUN_ONCE)              # menu.py
  └─ build concretes, inject into ResearchAgent
  └─ Scheduler.run() ── (loop or once) ──▶ ResearchAgent.run_cycle():
        load portfolio.json / watchlist.json   (io_utils)
        UniverseBuilder.build()                (universe)      → tickers to scan
        provider.download_history(tickers)     (market_data)   → price frames + progress bar
        compute_metrics(...) per ticker        (metrics→indicators)
        OpportunityScreener.screen() + ETFRanker.rank()        (screening)
        provider.get_fundamentals(portfolio)   (market_data)
        PortfolioAnalyzer.enrich()             (portfolio)     → P&L
        rss_provider.collect(news_tickers)     (rss)           → recent headlines
        PromptBuilder.build(context)           (prompt)
        OllamaClient.generate(system, user)    (local_ai)      → LLM text
        format_metrics_block(...)            (report_numbers)  → raw numbers
        combine numbers + LLM text
        FileReportSink.write(full_report)      (report)        → reports/latest.md
        MetricsStore.save_run(...)             (storage)       → data/market_agent.db
```

## How to extend (stay inside the boundaries)
- New indicator → pure function in `indicators.py`, surfaced via `metrics.py`.
- New screen/ranking → a new strategy class in `screening.py` (don't edit existing ones).
- New data source or LLM backend → a new class implementing the matching `Protocol`; wire it in `main.py` only.
- New persistent data → extend `storage.py` (or add a new store module) and call it from `agent.py`.
- New report formatting → keep it pure in `report_numbers.py` and have `agent.py` prepend/append it.
