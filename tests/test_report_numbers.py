"""Tests for the raw numbers report formatter."""
from __future__ import annotations

from src.metrics import TickerMetrics
from src.report_numbers import format_metrics_block


def test_format_metrics_block_includes_all_tickers():
    metrics = {
        "AAPL": TickerMetrics(ticker="AAPL", price=150.0, rsi14=42.0),
        "TSLA": TickerMetrics(ticker="TSLA", price=250.0, rsi14=35.0),
    }
    block = format_metrics_block(metrics)
    assert "# Raw technical metrics" in block
    assert "## AAPL" in block
    assert "## TSLA" in block
    assert "Price: 150.00" in block
    assert "RSI(14): 42.0" in block


def test_format_metrics_block_handles_missing_values():
    metrics = {"UNKNOWN": TickerMetrics(ticker="UNKNOWN")}
    block = format_metrics_block(metrics)
    assert "Price: n/a" in block
    assert "RSI(14): n/a" in block


def test_format_metrics_block_shows_trend_info():
    m = TickerMetrics(ticker="NVDA", trend_regime="up", recent_cross="golden", cross_age=3)
    block = format_metrics_block({"NVDA": m})
    assert "Trend: golden 3d ago" in block
