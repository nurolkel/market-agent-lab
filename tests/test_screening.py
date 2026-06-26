"""Tests for the screening + ETF ranking strategies."""
from __future__ import annotations

from src.metrics import TickerMetrics, metrics_to_frame
from src.screening import ETFRanker, OpportunityScreener


def _frame(*metrics: TickerMetrics):
    return metrics_to_frame(list(metrics))


def test_opportunity_screener_selects_and_ranks():
    eligible_low_rsi = TickerMetrics(
        ticker="DDD", price=200, sma20=190, sma200=150,
        return_6m=20, rsi14=30, momentum_score=18,
    )
    eligible_below_sma20 = TickerMetrics(
        ticker="AAA", price=110, sma20=115, sma200=100,
        return_6m=12, rsi14=40, momentum_score=10,
    )
    downtrend = TickerMetrics(
        ticker="BBB", price=90, sma20=80, sma200=100,
        return_6m=5, rsi14=30, momentum_score=3,
    )
    no_pullback = TickerMetrics(
        ticker="CCC", price=120, sma20=110, sma200=100,
        return_6m=8, rsi14=70, momentum_score=8,
    )

    result = OpportunityScreener(max_results=10).screen(
        _frame(eligible_low_rsi, eligible_below_sma20, downtrend, no_pullback)
    )

    tickers = list(result["ticker"])
    assert tickers == ["DDD", "AAA"]  # ranked by opp_score, ineligibles dropped
    assert "BBB" not in tickers
    assert "CCC" not in tickers


def test_opportunity_screener_respects_exclude():
    eligible = TickerMetrics(
        ticker="AAA", price=110, sma20=115, sma200=100,
        return_6m=12, rsi14=40, momentum_score=10,
    )
    result = OpportunityScreener().screen(_frame(eligible), exclude={"aaa"})
    assert result.empty


def test_etf_ranker_orders_etfs_and_excludes_stocks():
    etf_strong = TickerMetrics(
        ticker="EEE", return_12m=30, return_6m=15, pct_vs_sma200=10,
        volatility=15, is_etf=True,
    )
    etf_weak = TickerMetrics(
        ticker="FFF", return_12m=5, return_6m=2, pct_vs_sma200=1,
        volatility=20, is_etf=True,
    )
    stock = TickerMetrics(
        ticker="GGG", return_12m=99, return_6m=99, pct_vs_sma200=99,
        volatility=10, is_etf=False,
    )

    ranked = ETFRanker(max_results=10).rank(_frame(etf_strong, etf_weak, stock))
    tickers = list(ranked["ticker"])
    assert tickers == ["EEE", "FFF"]
    assert "GGG" not in tickers


def test_etf_ranker_includes_known_etf_tickers():
    stock_but_known_etf = TickerMetrics(
        ticker="GGG", return_12m=40, return_6m=20, pct_vs_sma200=12,
        volatility=10, is_etf=False,
    )
    ranked = ETFRanker().rank(_frame(stock_but_known_etf), etf_tickers={"GGG"})
    assert list(ranked["ticker"]) == ["GGG"]


def test_opportunity_screener_excludes_recent_death_cross():
    death = TickerMetrics(
        ticker="DTH", price=110, sma20=115, sma200=100,
        return_6m=12, rsi14=40, momentum_score=10, recent_cross="death",
    )
    healthy = TickerMetrics(
        ticker="OK", price=110, sma20=115, sma200=100,
        return_6m=12, rsi14=40, momentum_score=10,
    )
    result = OpportunityScreener().screen(_frame(death, healthy))
    tickers = list(result["ticker"])
    assert "OK" in tickers
    assert "DTH" not in tickers
