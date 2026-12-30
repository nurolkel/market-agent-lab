"""End-to-end ResearchAgent test using fakes (no network, no Ollama)."""
from __future__ import annotations

import json
from unittest.mock import Mock

import pytest

from src.agent import ResearchAgent
from src.config import AppConfig
from src.portfolio import PortfolioAnalyzer
from src.prompt import PromptBuilder
from src.report import FileReportSink
from src.screening import ETFRanker, OpportunityScreener
from src.storage import MetricsStore
from src.universe import UniverseBuilder
from tests.helpers import FakeLLMClient, FakeMarketDataProvider, FakeRSSProvider


def _build(tmp_path, store=None, rss_provider=None, progress=None):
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
        store=store,
        rss_provider=rss_provider,
        progress=progress,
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


def test_run_cycle_report_includes_raw_numbers(tmp_path):
    agent, _, _, _ = _build(tmp_path)
    result = agent.run_cycle()
    content = result.report_path.read_text()
    assert "# Raw technical metrics" in content
    assert "## NVDA" in content
    assert "Price:" in content
    assert "RSI(14):" in content


def test_run_cycle_fetches_bounded_fundamentals(tmp_path):
    agent, provider, _, _ = _build(tmp_path)
    agent.run_cycle()
    # Fundamentals are fetched only for the portfolio holdings, not the universe.
    assert provider.fundamentals_calls == ["NVDA"]


def test_run_cycle_custom_tickers_limits_universe(tmp_path):
    agent, provider, llm, _ = _build(tmp_path)
    result = agent.run_cycle(tickers=["NVDA"])

    # Only the requested ticker is priced and reported.
    assert result.priced == 1
    assert result.watchlist == 1
    assert provider.history_calls == [["NVDA"]]
    assert "NVDA" in llm.last_user_prompt
    assert "AAPL" not in llm.last_user_prompt
    assert "SPY" not in llm.last_user_prompt


def test_run_cycle_saves_metrics_to_store(tmp_path):
    store = MetricsStore(db_path=str(tmp_path / "test.db"))
    agent, _, _, _ = _build(tmp_path, store=store)
    result = agent.run_cycle()

    assert result.priced > 0
    runs = store.get_runs(limit=1)
    assert len(runs) == 1
    assert runs[0].report_path == str(result.report_path)
    assert runs[0].mode == "full"

    latest = store.get_latest_metrics("NVDA")
    assert latest is not None
    assert latest["ticker"] == "NVDA"


def test_run_cycle_fetches_news_and_includes_in_prompt(tmp_path):
    rss_provider = FakeRSSProvider(
        articles={
            "NVDA": [{"title": "NVDA earnings beat", "source": "Reuters"}],
            "AAPL": [{"title": "AAPL iPhone demand", "source": "Bloomberg"}],
        }
    )
    agent, _, llm, _ = _build(tmp_path, rss_provider=rss_provider)
    agent.run_cycle()

    # The provider should have been asked for news for portfolio + watchlist tickers
    # (plus any opportunities / top ETFs surfaced by the screeners).
    assert set(rss_provider.last_tickers) >= {"NVDA", "AAPL", "SPY"}
    assert "NVDA earnings beat" in llm.last_user_prompt
    assert "AAPL iPhone demand" in llm.last_user_prompt
    assert "## Market news" in llm.last_user_prompt


class _FakeProgress:
    """Records progress bar calls for analysis progress tests."""

    def __init__(self) -> None:
        self.tasks: list[dict] = []
        self.prints: list[str] = []
        self.advances: list[tuple[int, int]] = []
        self.removals: list[int] = []

    def add_task(self, description: str, total: int) -> int:
        task_id = len(self.tasks)
        self.tasks.append({"description": description, "total": total, "completed": 0})
        return task_id

    def print(self, message: str) -> None:
        self.prints.append(message)

    def advance(self, task_id: int, amount: int = 1) -> None:
        self.advances.append((task_id, amount))
        self.tasks[task_id]["completed"] += amount

    def remove_task(self, task_id: int) -> None:
        self.removals.append(task_id)


def test_run_cycle_shows_per_ticker_analysis_progress(tmp_path):
    progress = _FakeProgress()
    agent, _, _, _ = _build(tmp_path, progress=progress)
    agent.run_cycle()

    assert len(progress.tasks) == 1
    assert progress.tasks[0]["description"] == "Analyzing tickers"
    # Every downloaded ticker is analyzed, advanced, and printed.
    assert progress.tasks[0]["completed"] == len(progress.prints)
    assert progress.tasks[0]["completed"] == len(progress.advances)
    assert any("NVDA: price=" in line for line in progress.prints)
    assert len(progress.removals) == 1


def test_portfolio_cycle_uses_only_holdings_and_saves_analysis(tmp_path):
    store = MetricsStore(db_path=str(tmp_path / "test.db"))
    rss = FakeRSSProvider()
    agent, provider, llm, reports = _build(tmp_path, store=store, rss_provider=rss)
    original_holdings = (tmp_path / "portfolio.json").read_bytes()
    (tmp_path / "watchlist.json").unlink()
    agent._universe_builder.build = Mock(side_effect=AssertionError("Full universe used"))
    agent._screener.screen = Mock(side_effect=AssertionError("Screen used"))
    agent._etf_ranker.rank = Mock(side_effect=AssertionError("Ranker used"))

    result = agent.run_cycle(mode="portfolio")

    assert provider.history_calls == [["NVDA"]]
    assert provider.fundamentals_calls == ["NVDA"]
    assert rss.last_tickers == ["NVDA"]
    assert result.watchlist == result.opportunities == result.top_etfs == 0
    assert result.priced == result.universe_size == 1
    assert "EXACTLY 1 per-position" in llm.last_user_prompt
    assert "Portfolio Risks" in llm.last_user_prompt
    assert "Watchlist technicals" not in llm.last_user_prompt
    text = (reports / "latest.md").read_text()
    assert llm.response in text
    assert "Daily P/L" in text
    assert "Model: gemma4:e2b" in text
    assert store.get_runs(limit=1)[0].mode == "portfolio"
    assert (tmp_path / "portfolio.json").read_bytes() == original_holdings


def test_portfolio_cycle_keeps_unpriced_holdings_in_prompt(tmp_path):
    agent, provider, llm, _ = _build(tmp_path)
    (tmp_path / "portfolio.json").write_text(json.dumps([
        {"ticker": "NVDA", "shares": 9, "average_cost": 210.85},
        {"ticker": "MISSING", "shares": 1, "average_cost": 100},
    ]))
    history = provider.download_history(["NVDA"])
    provider.download_history = lambda _: history
    agent.run_cycle(mode="portfolio")
    assert "MISSING" in llm.last_user_prompt
    assert "EXACTLY 2 per-position" in llm.last_user_prompt
    assert "n/a" in llm.last_user_prompt


def test_portfolio_cycle_rejects_empty_holdings_before_data_or_llm(tmp_path):
    agent, provider, llm, _ = _build(tmp_path)
    (tmp_path / "portfolio.json").write_text("[]")
    with pytest.raises(ValueError, match="No holdings"):
        agent.run_cycle(mode="portfolio")
    assert provider.history_calls == []
    assert llm.last_user_prompt is None


def test_portfolio_cycle_rejects_missing_prices_before_llm(tmp_path):
    agent, provider, llm, _ = _build(tmp_path)
    provider.download_history = lambda _: {}
    with pytest.raises(ValueError, match="No price data"):
        agent.run_cycle(mode="portfolio")
    assert llm.last_user_prompt is None
