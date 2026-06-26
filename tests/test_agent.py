"""End-to-end ResearchAgent test using fakes (no network, no Ollama)."""
from __future__ import annotations

import json

from src.agent import ResearchAgent
from src.config import AppConfig
from src.portfolio import PortfolioAnalyzer
from src.prompt import PromptBuilder
from src.report import FileReportSink
from src.screening import ETFRanker, OpportunityScreener
from src.universe import UniverseBuilder
from tests.helpers import FakeLLMClient, FakeMarketDataProvider


def _build(tmp_path):
    (tmp_path / "portfolio.json").write_text(
        json.dumps([{"ticker": "NVDA", "shares": 9, "average_cost": 210.85}])
    )
    (tmp_path / "watchlist.json").write_text(json.dumps(["NVDA", "AAPL", "SPY"]))
    reports = tmp_path / "reports"

    cfg = AppConfig(
        portfolio_path=str(tmp_path / "portfolio.json"),
        watchlist_path=str(tmp_path / "watchlist.json"),
        reports_dir=str(reports),
        cache_dir=str(tmp_path),
        scan_dow=False,
        scan_sp500=False,
        scan_etfs=True,
        run_once=True,
        max_opportunities=5,
        max_etfs=5,
        max_fundamentals=10,
    )
    provider = FakeMarketDataProvider()
    llm = FakeLLMClient()
    agent = ResearchAgent(
        cfg,
        provider,
        llm,
        FileReportSink(cfg.reports_dir),
        UniverseBuilder(cfg, sp500_loader=lambda: []),
        OpportunityScreener(max_results=cfg.max_opportunities),
        ETFRanker(max_results=cfg.max_etfs),
        PortfolioAnalyzer(),
        PromptBuilder(),
    )
    return agent, provider, llm, reports


def test_run_cycle_writes_report_and_covers_watchlist(tmp_path):
    agent, provider, llm, reports = _build(tmp_path)

    result = agent.run_cycle()

    assert result.report_path.exists()
    assert (reports / "latest.md").exists()
    assert result.watchlist == 3
    assert result.priced > 0
    assert result.top_etfs > 0

    for ticker in ("NVDA", "AAPL", "SPY"):
        assert ticker in llm.last_user_prompt
    assert llm.last_system_prompt == PromptBuilder().system_prompt


def test_run_cycle_fetches_bounded_fundamentals(tmp_path):
    agent, provider, _, _ = _build(tmp_path)
    agent.run_cycle()
    # Fundamentals are fetched only for the portfolio holdings, not the universe.
    assert provider.fundamentals_calls == ["NVDA"]
