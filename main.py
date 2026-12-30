"""Composition root: build the concrete dependencies and start the scheduler.

This is the only place that knows about every concrete implementation; it wires
them together behind the interfaces and hands control to the scheduler.
"""
from dataclasses import replace

from rich.console import Console
from rich.markdown import Markdown
from rich.progress import Progress

from src.agent import ResearchAgent
from src.config import AppConfig, OLLAMA_MODEL_PRESETS
from src.interfaces import LLMClient, MarketDataProvider, RSSProvider
from src.local_ai import OllamaClient
from src.market_data import YFinanceProvider
from src.menu import choose_mode, choose_model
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
    llm: LLMClient | None = None,
) -> ResearchAgent:
    """Wire concrete implementations into a :class:`ResearchAgent`."""
    return ResearchAgent(
        config=config,
        provider=provider or YFinanceProvider(progress=progress),
        llm=llm if llm is not None else OllamaClient(config),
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

    mode, interval_hours, custom_tickers = "once", None, None
    if not config.run_once:
        mode, interval_hours, custom_tickers = choose_mode()
        if mode == "exit":
            return
        config = replace(
            config,
            ollama_model=choose_model(config.ollama_model, OLLAMA_MODEL_PRESETS),
        )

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

    if mode == "once":
        config = replace(config, run_once=True)
    elif mode == "continuous" and interval_hours is not None:
        config = replace(config, scan_interval_hours=interval_hours, run_once=False)

    with Progress() as progress:
        provider = YFinanceProvider(progress=progress)

        agent = build_agent(
            config,
            provider=provider,
            progress=progress,
            store=store,
            rss_provider=rss_provider,
        )
        if mode == "portfolio":
            _review_portfolio(agent)
        elif mode == "custom":
            result = agent.run_cycle(tickers=custom_tickers, mode="custom")
            print(
                f"[runner] Custom scan done -> {result.report_path} "
                f"(priced={result.priced}, opps={result.opportunities}, etfs={result.top_etfs})"
            )
        else:
            Scheduler(config, agent).run()


def _review_portfolio(agent: ResearchAgent) -> None:
    """Generate, save, and display a holdings-only AI research report."""
    try:
        result = agent.run_cycle(mode="portfolio")
    except ValueError as error:
        print(f"[portfolio] {error}")
        return
    console = Console()
    console.print(Markdown(result.report_path.read_text(encoding="utf-8")))
    console.print(f"Portfolio analysis saved to {result.report_path}", markup=False)


if __name__ == "__main__":
    main()
