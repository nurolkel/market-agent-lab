"""Tests for the metrics bundle built on top of the indicators."""
from __future__ import annotations

import math

from src.metrics import compute_metrics
from tests.helpers import make_close


def test_compute_metrics_uptrend():
    metrics = compute_metrics("UP", make_close(n=260, start=100.0, step=0.5), is_etf=True)

    assert metrics.ticker == "UP"
    assert metrics.is_etf is True
    assert metrics.price > 0
    # Rising series -> short SMA above long SMA -> golden cross.
    assert metrics.sma20 > metrics.sma200
    assert metrics.golden_cross is True
    assert metrics.death_cross is False
    assert metrics.return_12m > 0
    assert metrics.momentum_score > 0
    assert 0.0 <= metrics.rsi14 <= 100.0
    # Steady climb -> price near the 52-week high.
    assert metrics.pct_from_high == 0.0


def test_compute_metrics_short_series_is_safe():
    metrics = compute_metrics("SHORT", make_close(n=5))

    assert metrics.price > 0
    assert math.isnan(metrics.sma200)
    assert math.isnan(metrics.return_1m)  # needs > 21 bars
    assert metrics.golden_cross is False


def test_compute_metrics_sets_prev_close():
    closes = make_close(n=260, start=100.0, step=0.5)
    metrics = compute_metrics("UP", closes)
    assert metrics.price == closes.iloc[-1]
    assert metrics.prev_close == closes.iloc[-2]


def test_compute_metrics_prev_close_nan_for_single_bar():
    metrics = compute_metrics("UP", make_close(n=1))
    assert metrics.price > 0
    assert math.isnan(metrics.prev_close)


def test_compute_metrics_trend_and_momentum_fields():
    metrics = compute_metrics("UP", make_close(n=300, start=100.0, step=0.5))

    assert metrics.trend_regime == "up"
    assert metrics.recent_cross is None
    assert metrics.sma50_slope > 0
    assert metrics.momentum_12_1 > 0
