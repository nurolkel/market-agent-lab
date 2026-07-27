"""Composition root: build the concrete dependencies and start the scheduler.

This is the only place that knows about every concrete implementation; it wires
them together behind the interfaces and hands control to the scheduler.
"""
import math
from dataclasses import replace

from rich.console import Console
from rich.progress import Progress
from rich.table import Table

from src.agent import ResearchAgent
from src.config import AppConfig
from src.indicators import to_float
from src.interfaces import MarketDataProvider, RSSProvider
from src.io_utils import load_json, normalize_tickers
from src.local_ai import OllamaClient
from src.market_data import YFinanceProvider
from src.menu import choose_mode
from src.metrics import compute_metrics
from src.ollama_check import OllamaLauncher
from src.portfolio import PortfolioAnalyzer
from src.prompt import PromptBuilder
from src.report import FileReportSink
from src.rss import GoogleNewsRSSProvider
from src.runner import Scheduler
from src.screening import ETFRanker, OpportunityScreener
from src.storage import MetricsStore
from src.universe import UniverseBuilder


def build_agent(
    config: AppConfig,
    *,
    provider: MarketDataProvider | None = None,
    progress: Progress | None = None,
    store: MetricsStore | None = None,
    rss_provider: RSSProvider | None = None,
) -> ResearchAgent:
    """Wire concrete implementations into a :class:`ResearchAgent`."""
    return ResearchAgent(
        config=config,
        provider=provider or YFinanceProvider(progress=progress),
        llm=OllamaClient(config),
        sink=FileReportSink(config.reports_dir),
        universe_builder=UniverseBuilder(config),
        screener=OpportunityScreener(max_results=config.max_opportunities),
        etf_ranker=ETFRanker(max_results=config.max_etfs),
        portfolio_analyzer=PortfolioAnalyzer(),
        prompt_builder=PromptBuilder(),
        store=store,
        rss_provider=rss_provider,
        progress=progress,
    )


def main() -> None:
    config = AppConfig.from_env()

    # Ensure the local LLM server is running before any mode that needs it.
    if not OllamaLauncher(config.ollama_host).ensure_running():
        return

    store = MetricsStore(db_path=f"{config.cache_dir}/market_agent.db")
    rss_provider = GoogleNewsRSSProvider(
        articles_limit=config.rss_articles_limit,
        blacklist=config.rss_blacklist,
    )

    # Environment-driven override: keep CI / one-shot usage working without a menu.
    if config.run_once:
        with Progress() as progress:
            provider = YFinanceProvider(progress=progress)
            agent = build_agent(
                config,
                provider=provider,
                progress=progress,
                store=store,
                rss_provider=rss_provider,
            )
            Scheduler(config, agent).run()
        return

    mode, interval_hours, custom_tickers = choose_mode()

    if mode == "exit":
        return

    if mode == "once":
        config = replace(config, run_once=True)
    elif mode == "continuous" and interval_hours is not None:
        config = replace(config, scan_interval_hours=interval_hours, run_once=False)

    with Progress() as progress:
        provider = YFinanceProvider(progress=progress)

        if mode == "portfolio":
            _review_portfolio(config, provider)
        else:
            agent = build_agent(
                config,
                provider=provider,
                progress=progress,
                store=store,
                rss_provider=rss_provider,
            )
            if mode == "custom":
                result = agent.run_cycle(tickers=custom_tickers, mode="custom")
                print(
                    f"[runner] Custom scan done -> {result.report_path} "
                    f"(priced={result.priced}, opps={result.opportunities}, etfs={result.top_etfs})"
                )
            else:
                Scheduler(config, agent).run()


def _review_portfolio(config: AppConfig, provider: MarketDataProvider) -> None:
    """Print a quick portfolio review with daily and total P&L."""
    holdings = load_json(config.portfolio_path)
    tickers = normalize_tickers([h.get("ticker", "") for h in holdings])
    if not tickers:
        print("[portfolio] No holdings found in portfolio.json")
        return

    history = provider.download_history(tickers)
    if not history:
        print("[portfolio] No price data returned for holdings")
        return

    metrics_by_ticker = {
        ticker: compute_metrics(ticker, frame["Close"])
        for ticker, frame in history.items()
    }
    report = PortfolioAnalyzer().enrich(holdings, metrics_by_ticker)

    console = Console()
    table = Table(title="Portfolio Review")
    table.add_column("Ticker")
    table.add_column("Shares", justify="right")
    table.add_column("AvgCost", justify="right")
    table.add_column("Price", justify="right")
    table.add_column("Daily P/L", justify="right")
    table.add_column("Daily P/L %", justify="right")
    table.add_column("Total P/L", justify="right")
    table.add_column("Total P/L %", justify="right")

    for p in report.positions:
        table.add_row(
            p.ticker,
            f"{p.shares:.0f}",
            f"{p.average_cost:.2f}",
            f"{p.price:.2f}",
            _fmt_pl(p.daily_pl),
            _fmt_pl_pct(p.daily_pl_pct),
            _fmt_pl(p.unrealized_pl),
            _fmt_pl_pct(p.unrealized_pl_pct),
        )

    console.print(table)
    console.print(
        f"[bold]Total value:[/bold] ${report.total_value:,.2f}  "
        f"[bold]Total cost:[/bold] ${report.total_cost:,.2f}  "
        f"[bold]Total P/L:[/bold] ${_fmt_pl(report.total_unrealized_pl)} "
        f"({_fmt_pl_pct(report.total_unrealized_pl_pct)})"
    )


def _fmt_pl(value: float) -> str:
    v = to_float(value)
    return f"{v:+.2f}" if not math.isnan(v) else "n/a"


def _fmt_pl_pct(value: float) -> str:
    v = to_float(value)
    return f"{v:+.2f}%" if not math.isnan(v) else "n/a"


if __name__ == "__main__":
    main()
