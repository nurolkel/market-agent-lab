"""Tests asserting the prompt enforces coverage, ETFs and time horizons."""
from __future__ import annotations

import pandas as pd

from src.metrics import TickerMetrics
from src.portfolio import PortfolioAnalyzer
from src.prompt import PromptBuilder, PromptContext


def _context() -> PromptContext:
    holdings = [{"ticker": "NVDA", "shares": 9, "average_cost": 210.85}]
    metrics = {"NVDA": TickerMetrics(ticker="NVDA", price=250.0)}
    report = PortfolioAnalyzer().enrich(holdings, metrics, {"NVDA": {"name": "NVIDIA"}})

    watchlist = [TickerMetrics(ticker=t) for t in ("AAA", "BBB", "CCC")]
    top_etfs = pd.DataFrame([
        {
            "ticker": "SPY", "price": 500.0, "return_3m": 3.0, "return_6m": 6.0,
            "return_12m": 12.0, "rsi14": 55.0, "pct_vs_sma200": 4.0,
            "volatility": 12.0, "etf_score": 30.0,
        }
    ])
    return PromptContext(
        as_of="2026-06-19",
        portfolio=report,
        watchlist=watchlist,
        opportunities=pd.DataFrame(),
        top_etfs=top_etfs,
    )


def test_prompt_contains_every_watchlist_ticker():
    prompt = PromptBuilder().build(_context())
    for ticker in ("AAA", "BBB", "CCC"):
        assert ticker in prompt
    assert "NVDA" in prompt


def test_prompt_has_etf_section_and_horizons():
    prompt = PromptBuilder().build(_context())
    assert "Top ETFs" in prompt
    assert "SPY" in prompt
    assert "[SHORT-TERM]" in prompt
    assert "[LONG-TERM]" in prompt


def test_prompt_requires_full_coverage_and_disclaimer():
    prompt = PromptBuilder().build(_context())
    assert "EXACTLY 3" in prompt  # one line per watchlist ticker
    assert "not financial advice" in prompt.lower()
    assert "(none)" in prompt  # empty opportunities render safely


def test_system_prompt_is_non_empty():
    assert PromptBuilder().system_prompt.strip()


def test_prompt_shows_trend_and_recent_cross():
    context = _context()
    context.watchlist[0].trend_regime = "down"
    context.watchlist[0].recent_cross = "death"
    context.watchlist[0].cross_age = 4
    prompt = PromptBuilder().build(context)
    assert "Trend" in prompt
    assert "death 4d" in prompt


def test_prompt_renders_news_section():
    context = _context()
    context.news_by_ticker = {
        "NVDA": [{"title": "NVDA beats earnings", "source": "Reuters"}],
        "AAPL": [{"title": "AAPL demand strong"}],
    }
    prompt = PromptBuilder().build(context)
    assert "## Market news" in prompt
    assert "NVDA beats earnings" in prompt
    assert "Reuters" in prompt
    assert "AAPL demand strong" in prompt


def test_prompt_news_section_empty_when_no_news():
    context = _context()
    context.news_by_ticker = {}
    prompt = PromptBuilder().build(context)
    assert "## Market news" in prompt
    assert "No recent headlines" in prompt


def test_portfolio_prompt_requires_analysis_without_unrelated_sections():
    prompt = PromptBuilder().build_portfolio(_context())
    assert "NVDA" in prompt
    assert "AAA" not in prompt
    assert "SPY" not in prompt
    assert "EXACTLY 1 per-position" in prompt
    assert "Do not merely repeat" in prompt
    assert "Portfolio Risks" in prompt
    assert "[SHORT-TERM]" in prompt and "[LONG-TERM]" in prompt
    assert "not financial advice" in prompt
    assert "Watchlist technicals" not in prompt
