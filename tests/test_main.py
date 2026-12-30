"""Tests for main.py composition-root helpers."""
from __future__ import annotations

import json

from src.config import AppConfig
from tests.helpers import FakeLLMClient, FakeMarketDataProvider


# main.py imports heavy concretes like OllamaClient; import only the helper.
from main import _review_portfolio, build_agent


def _write_portfolio(path, holdings):
    path.write_text(json.dumps(holdings), encoding="utf-8")


def test_review_portfolio_prints_holdings_table(tmp_path, capsys):
    portfolio_path = tmp_path / "portfolio.json"
    _write_portfolio(portfolio_path, [{"ticker": "AAA", "shares": 10, "average_cost": 100.0}])

    (tmp_path / "watchlist.json").write_text("[]", encoding="utf-8")

    config = AppConfig(
        portfolio_path=str(portfolio_path),
        watchlist_path=str(tmp_path / "watchlist.json"),
        cache_dir=str(tmp_path),
        reports_dir=str(tmp_path / "reports"),
    )
    provider = FakeMarketDataProvider()
    llm = FakeLLMClient("## Portfolio Review\n\nAAA: HOLD — RSI confirms the trend.")

    _review_portfolio(build_agent(config, provider=provider, llm=llm))

    captured = capsys.readouterr()
    assert "Portfolio Review" in llm.last_user_prompt
    assert "RSI confirms the trend" in captured.out
    assert "Portfolio analysis saved" in captured.out
    assert "AAA" in captured.out
    assert "Total P/L" in captured.out
    assert provider.history_calls == [["AAA"]]
    assert (tmp_path / "reports" / "latest.md").exists()


def test_review_portfolio_handles_empty_portfolio(tmp_path, capsys):
    portfolio_path = tmp_path / "portfolio.json"
    _write_portfolio(portfolio_path, [])
    (tmp_path / "watchlist.json").write_text("[]", encoding="utf-8")

    config = AppConfig(
        portfolio_path=str(portfolio_path),
        watchlist_path=str(tmp_path / "watchlist.json"),
        cache_dir=str(tmp_path),
    )
    provider = FakeMarketDataProvider()
    llm = FakeLLMClient()

    _review_portfolio(build_agent(config, provider=provider, llm=llm))

    captured = capsys.readouterr()
    assert "No holdings found" in captured.out
    assert provider.history_calls == []
    assert llm.last_user_prompt is None
