# Reading order & mental model

Read the files in this order to build an accurate mental model fast. The guiding
rule: **dependencies point toward the abstractions** (`interfaces.py`) and the
**pure core** (`indicators.py`); only the edges touch the outside world.

## Where side effects live (memorize this first)
- **Network** → only `src/market_data.py` (yfinance) and `src/universe.py` (Wikipedia fetch).
- **LLM call** → only `src/local_ai.py`.
- **Disk writes** → only `src/report.py` (reports) and the S&P cache in `src/universe.py`.
- Everything else is pure: it takes data in and returns data out.

## Recommended reading order
1. `AGENTS.md` — what the project is + conventions (1 min).
2. `README.md` — how to run it.
3. `src/config.py` — `AppConfig`: every knob and its default.
4. `src/interfaces.py` — the three `Protocol`s (`MarketDataProvider`, `LLMClient`, `ReportSink`). **These are the contracts the whole app is built around.**
5. `src/io_utils.py` — tiny JSON + `normalize_tickers` helpers.
6. `src/indicators.py` — pure math (SMA, RSI, MACD, returns…). The leaves of the tree.
7. `src/metrics.py` — `TickerMetrics` + `compute_metrics`: composes the indicators into one per-ticker bundle.
8. `src/market_data.py` — `YFinanceProvider` (implements `MarketDataProvider`).
9. `src/universe.py` — what gets scanned: Dow 30, ETF list, cached S&P 500.
10. `src/screening.py` — `OpportunityScreener` + `ETFRanker` (pure DataFrame strategies).
11. `src/portfolio.py` — `PortfolioAnalyzer`: holdings → P&L + enrichment.
12. `src/prompt.py` — `PromptBuilder` + `SYSTEM_PROMPT`: turns everything into the LLM prompt.
13. `src/local_ai.py` — `OllamaClient` (implements `LLMClient`).
14. `src/report.py` — `FileReportSink` (implements `ReportSink`).
15. `src/agent.py` — `ResearchAgent.run_cycle()`: the orchestration that ties it together.
16. `src/runner.py` — `Scheduler`: run-once vs. indefinite loop.
17. `main.py` — composition root: builds the concretes and injects them.
18. `tests/helpers.py` then any `tests/test_*.py` — fakes + how each piece is verified.

## Dependency tree (who uses whom)
```mermaid
graph TD
  main["main.py (composition root)"] --> config["config.py"]
  main --> runner["runner.py (Scheduler)"]
  main --> agent["agent.py (ResearchAgent)"]
  main --> market["market_data.py"]
  main --> ai["local_ai.py"]
  main --> report["report.py"]

  runner --> agent
  agent --> interfaces["interfaces.py (Protocols)"]
  agent --> universe["universe.py"]
  agent --> metrics["metrics.py"]
  agent --> screening["screening.py"]
  agent --> portfolio["portfolio.py"]
  agent --> prompt["prompt.py"]
  agent --> io["io_utils.py"]

  metrics --> indicators["indicators.py"]
  prompt --> metrics
  prompt --> portfolio
  universe --> config

  market -. implements .-> interfaces
  ai -. implements .-> interfaces
  report -. implements .-> interfaces
```

## One cycle, end to end (the data flow)
```
main.py
  └─ AppConfig.from_env()                      # read .env
  └─ build concretes, inject into ResearchAgent
  └─ Scheduler.run() ── (loop or once) ──▶ ResearchAgent.run_cycle():
        load portfolio.json / watchlist.json   (io_utils)
        UniverseBuilder.build()                (universe)      → tickers to scan
        provider.download_history(tickers)     (market_data)   → price frames
        compute_metrics(...) per ticker        (metrics→indicators)
        OpportunityScreener.screen() + ETFRanker.rank()        (screening)
        provider.get_fundamentals(portfolio)   (market_data)
        PortfolioAnalyzer.enrich()             (portfolio)     → P&L
        PromptBuilder.build(context)           (prompt)
        OllamaClient.generate(system, user)    (local_ai)      → report text
        FileReportSink.write(text)             (report)        → reports/latest.md
```

## How to extend (stay inside the boundaries)
- New indicator → pure function in `indicators.py`, surfaced via `metrics.py`.
- New screen/ranking → a new strategy class in `screening.py` (don't edit existing ones).
- New data source or LLM backend → a new class implementing the matching `Protocol`; wire it in `main.py` only.
