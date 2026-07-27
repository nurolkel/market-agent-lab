"""Tests for portfolio enrichment and P&L math."""
from __future__ import annotations

import math

import pytest

from src.metrics import TickerMetrics
from src.portfolio import PortfolioAnalyzer


def test_enrich_computes_pl_and_weight():
    holdings = [{"ticker": "AAA", "shares": 10, "average_cost": 100.0}]
    metrics = {"AAA": TickerMetrics(ticker="AAA", price=110.0, rsi14=55, is_etf=True)}
    fundamentals = {"AAA": {"name": "Alpha", "sector": "Tech", "forward_pe": 18.0}}

    report = PortfolioAnalyzer().enrich(holdings, metrics, fundamentals)
    position = report.positions[0]

    assert position.market_value == pytest.approx(1100.0)
    assert position.cost_basis == pytest.approx(1000.0)
    assert position.unrealized_pl == pytest.approx(100.0)
    assert position.unrealized_pl_pct == pytest.approx(10.0)
    assert position.weight_pct == pytest.approx(100.0)
    assert position.name == "Alpha"
    assert position.forward_pe == 18.0
    assert position.is_etf is True

    assert report.total_value == pytest.approx(1100.0)
    assert report.total_cost == pytest.approx(1000.0)
    assert report.total_unrealized_pl == pytest.approx(100.0)
    assert report.total_unrealized_pl_pct == pytest.approx(10.0)


def test_enrich_handles_missing_price():
    holdings = [{"ticker": "NOPRICE", "shares": 5, "average_cost": 50.0}]
    report = PortfolioAnalyzer().enrich(holdings, metrics_by_ticker={})

    position = report.positions[0]
    assert math.isnan(position.market_value)
    assert math.isnan(position.weight_pct)
    assert report.total_cost == pytest.approx(250.0)


def test_enrich_computes_daily_pl():
    holdings = [{"ticker": "AAA", "shares": 10, "average_cost": 100.0}]
    metrics = {
        "AAA": TickerMetrics(ticker="AAA", price=110.0, prev_close=105.0, rsi14=55)
    }

    report = PortfolioAnalyzer().enrich(holdings, metrics)
    position = report.positions[0]

    assert position.daily_pl == pytest.approx(50.0)  # 10 * (110 - 105)
    assert position.daily_pl_pct == pytest.approx(4.76)  # rounded to 2 decimals
    assert position.unrealized_pl == pytest.approx(100.0)  # 10 * (110 - 100)


def test_enrich_daily_pl_is_nan_when_no_prev_close():
    holdings = [{"ticker": "AAA", "shares": 10, "average_cost": 100.0}]
    metrics = {"AAA": TickerMetrics(ticker="AAA", price=110.0, rsi14=55)}

    report = PortfolioAnalyzer().enrich(holdings, metrics)
    position = report.positions[0]

    assert math.isnan(position.daily_pl)
    assert math.isnan(position.daily_pl_pct)
