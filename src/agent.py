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
from src.interfaces import LLMClient, MarketDataProvider, ReportSink
from src.io_utils import load_json, normalize_tickers
from src.metrics import TickerMetrics, compute_metrics, metrics_to_frame
from src.portfolio import PortfolioAnalyzer
from src.prompt import PromptBuilder, PromptContext
from src.screening import ETFRanker, OpportunityScreener
from src.universe import UniverseBuilder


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

    def run_cycle(self) -> CycleResult:
        holdings = load_json(self._config.portfolio_path)
        watchlist = normalize_tickers(load_json(self._config.watchlist_path))
        portfolio_tickers = normalize_tickers([holding.get("ticker", "") for holding in holdings])

        universe = self._universe_builder.build(portfolio_tickers, watchlist)
        history = self._provider.download_history(universe.tickers)

        metrics_by_ticker: dict[str, TickerMetrics] = {}
        for ticker, frame in history.items():
            metrics_by_ticker[ticker] = compute_metrics(
                ticker, frame["Close"], is_etf=universe.is_etf(ticker)
            )

        metrics_frame = metrics_to_frame(list(metrics_by_ticker.values()))
        opportunities = self._screener.screen(metrics_frame)
        top_etfs = self._etf_ranker.rank(metrics_frame, universe.etf_tickers)

        fundamentals = self._fetch_fundamentals(portfolio_tickers)
        portfolio_report = self._portfolio_analyzer.enrich(
            holdings, metrics_by_ticker, fundamentals
        )

        watchlist_metrics = [
            metrics_by_ticker.get(ticker)
            or TickerMetrics(ticker=ticker, is_etf=universe.is_etf(ticker))
            for ticker in watchlist
        ]

        context = PromptContext(
            as_of=self._clock().strftime("%Y-%m-%d"),
            portfolio=portfolio_report,
            watchlist=watchlist_metrics,
            opportunities=opportunities,
            top_etfs=top_etfs,
        )
        user_prompt = self._prompt_builder.build(context)
        report_text = self._llm.generate(self._prompt_builder.system_prompt, user_prompt)
        report_path = self._sink.write(report_text)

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
