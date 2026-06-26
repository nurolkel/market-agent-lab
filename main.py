"""Composition root: build the concrete dependencies and start the scheduler.

This is the only place that knows about every concrete implementation; it wires
them together behind the interfaces and hands control to the scheduler.
"""
from src.agent import ResearchAgent
from src.config import AppConfig
from src.local_ai import OllamaClient
from src.market_data import YFinanceProvider
from src.portfolio import PortfolioAnalyzer
from src.prompt import PromptBuilder
from src.report import FileReportSink
from src.runner import Scheduler
from src.screening import ETFRanker, OpportunityScreener
from src.universe import UniverseBuilder


def build_agent(config: AppConfig) -> ResearchAgent:
    """Wire concrete implementations into a :class:`ResearchAgent`."""
    return ResearchAgent(
        config=config,
        provider=YFinanceProvider(),
        llm=OllamaClient(config),
        sink=FileReportSink(config.reports_dir),
        universe_builder=UniverseBuilder(config),
        screener=OpportunityScreener(max_results=config.max_opportunities),
        etf_ranker=ETFRanker(max_results=config.max_etfs),
        portfolio_analyzer=PortfolioAnalyzer(),
        prompt_builder=PromptBuilder(),
    )


def main() -> None:
    config = AppConfig.from_env()
    agent = build_agent(config)
    Scheduler(config, agent).run()


if __name__ == "__main__":
    main()
