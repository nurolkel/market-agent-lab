"""The high-level research agent: one cycle = data -> metrics -> screen -> LLM.

``ResearchAgent`` depends only on the injected interfaces and strategy objects,
so it can be exercised end-to-end in tests with fakes and no network.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from src.config import AppConfig
from src.interfaces import LLMClient, MarketDataProvider, ReportSink, RSSProvider
from src.io_utils import load_json, normalize_tickers
from src.metrics import TickerMetrics, compute_metrics, metrics_to_frame
from src.portfolio import PortfolioAnalyzer
from src.prompt import PromptBuilder, PromptContext
from src.report_numbers import format_metrics_block, format_portfolio_block
from src.screening import ETFRanker, OpportunityScreener
from src.storage import MetricsStore
from src.universe import UniverseBuilder
from rich.progress import Progress


@dataclass
class CycleResult:
    report_path: Path
    universe_size: int
    priced: int
    watchlist: int
    opportunities: int
    top_etfs: int


class ResearchAgent:
    """Runs a single research cycle end-to-end."""

    def __init__(
        self,
        config: AppConfig,
        provider: MarketDataProvider,
        llm: LLMClient,
        sink: ReportSink,
        universe_builder: UniverseBuilder,
        screener: OpportunityScreener,
        etf_ranker: ETFRanker,
        portfolio_analyzer: PortfolioAnalyzer,
        prompt_builder: PromptBuilder,
        *,
        clock: Callable[[], datetime] = datetime.now,
        store: MetricsStore | None = None,
        rss_provider: RSSProvider | None = None,
        progress: Progress | None = None,
    ) -> None:
        self._config = config
        self._provider = provider
        self._llm = llm
        self._sink = sink
        self._universe_builder = universe_builder
        self._screener = screener
        self._etf_ranker = etf_ranker
        self._portfolio_analyzer = portfolio_analyzer
        self._prompt_builder = prompt_builder
        self._clock = clock
        self._store = store
        self._rss_provider = rss_provider
        self._progress = progress

    def run_cycle(self, tickers: list[str] | None = None, mode: str = "full") -> CycleResult:
        holdings = load_json(self._config.portfolio_path)
        watchlist = (
            [] if mode == "portfolio"
            else normalize_tickers(load_json(self._config.watchlist_path))
        )
        portfolio_tickers = normalize_tickers([holding.get("ticker", "") for holding in holdings])

        if mode == "portfolio":
            if not portfolio_tickers:
                raise ValueError("No holdings found in the configured portfolio file")
            universe = self._universe_builder.build_custom(portfolio_tickers)
        elif tickers is not None:
            custom_tickers = normalize_tickers(tickers)
            custom_set = set(custom_tickers)
            universe = self._universe_builder.build_custom(custom_tickers)
            holdings = [
                h
                for h in holdings
                if str(h.get("ticker", "")).strip().upper() in custom_set
            ]
            portfolio_tickers = normalize_tickers([h.get("ticker", "") for h in holdings])
            watchlist = custom_tickers
        else:
            universe = self._universe_builder.build(portfolio_tickers, watchlist)
        history = self._provider.download_history(universe.tickers)
        if mode == "portfolio" and not history:
            raise ValueError("No price data returned for holdings")

        analysis_task: int | None = None
        if self._progress is not None:
            analysis_task = self._progress.add_task(
                "Analyzing tickers", total=len(history)
            )

        metrics_by_ticker: dict[str, TickerMetrics] = {}
        for ticker, frame in history.items():
            metrics = compute_metrics(
                ticker, frame["Close"], is_etf=universe.is_etf(ticker)
            )
            metrics_by_ticker[ticker] = metrics
            if self._progress is not None and analysis_task is not None:
                self._progress.print(
                    f"{ticker}: price={metrics.price:.2f}, "
                    f"RSI={metrics.rsi14:.1f}, SMA50={metrics.sma50:.2f}, "
                    f"SMA200={metrics.sma200:.2f}, MACD={metrics.macd_hist:.3f}"
                )
                self._progress.advance(analysis_task, 1)

        if self._progress is not None and analysis_task is not None:
            self._progress.remove_task(analysis_task)

        metrics_frame = metrics_to_frame(list(metrics_by_ticker.values()))
        opportunities = (
            metrics_frame.iloc[:0] if mode == "portfolio"
            else self._screener.screen(metrics_frame)
        )
        top_etfs = (
            metrics_frame.iloc[:0] if mode == "portfolio"
            else self._etf_ranker.rank(metrics_frame, universe.etf_tickers)
        )

        fundamentals = self._fetch_fundamentals(portfolio_tickers)
        portfolio_report = self._portfolio_analyzer.enrich(
            holdings, metrics_by_ticker, fundamentals
        )

        watchlist_metrics = [
            metrics_by_ticker.get(ticker)
            or TickerMetrics(ticker=ticker, is_etf=universe.is_etf(ticker))
            for ticker in watchlist
        ]

        news_by_ticker = self._fetch_news(
            watchlist_metrics, opportunities, top_etfs, portfolio_report
        )

        context = PromptContext(
            as_of=self._clock().strftime("%Y-%m-%d"),
            portfolio=portfolio_report,
            watchlist=watchlist_metrics,
            opportunities=opportunities,
            top_etfs=top_etfs,
            news_by_ticker=news_by_ticker,
        )
        user_prompt = (
            self._prompt_builder.build_portfolio(context)
            if mode == "portfolio" else self._prompt_builder.build(context)
        )
        print(f"[agent] Generating {mode} analysis with {self._config.ollama_model}...")
        report_text = self._llm.generate(self._prompt_builder.system_prompt, user_prompt)

        numbers_section = format_metrics_block(metrics_by_ticker)
        portfolio_section = format_portfolio_block(portfolio_report)
        full_report = (
            f"{numbers_section}\n\n{portfolio_section}\n\n"
            f"# AI analysis\n\nModel: {self._config.ollama_model}\n\n{report_text}"
        )
        report_path = self._sink.write(full_report)

        if self._store is not None:
            self._store.save_run(
                as_of=context.as_of,
                mode=mode,
                report_path=str(report_path),
                metrics_by_ticker=metrics_by_ticker,
            )

        return CycleResult(
            report_path=report_path,
            universe_size=len(universe.tickers),
            priced=len(metrics_by_ticker),
            watchlist=len(watchlist_metrics),
            opportunities=len(opportunities),
            top_etfs=len(top_etfs),
        )

    def _fetch_fundamentals(self, tickers: list[str]) -> dict[str, dict]:
        """Fetch fundamentals for a bounded set of tickers (portfolio holdings)."""
        bounded = tickers[: self._config.max_fundamentals]
        result: dict[str, dict] = {}
        for ticker in bounded:
            result[ticker] = self._provider.get_fundamentals(ticker)
        return result

    def _fetch_news(
        self,
        watchlist: list[TickerMetrics],
        opportunities: pd.DataFrame,
        top_etfs: pd.DataFrame,
        portfolio_report: PortfolioReport,
    ) -> dict[str, list[dict]]:
        """Fetch news for a bounded set of relevant tickers."""
        if self._rss_provider is None:
            return {}

        selected: list[str] = []
        seen: set[str] = set()

        def add(ticker: str) -> None:
            t = ticker.upper()
            if t and t not in seen:
                seen.add(t)
                selected.append(t)

        for position in portfolio_report.positions:
            add(position.ticker)
        for metric in watchlist:
            add(metric.ticker)
        for _, row in opportunities.head(5).iterrows():
            add(str(row.get("ticker", "")))
        for _, row in top_etfs.head(5).iterrows():
            add(str(row.get("ticker", "")))

        return self._rss_provider.collect(selected)
