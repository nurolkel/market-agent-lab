"""Tests for the pure indicator functions (hand-computed expectations)."""
from __future__ import annotations

import math

import pandas as pd
import pytest

from src import indicators


def test_sma_last_window():
    series = pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
    assert indicators.sma(series, 3) == pytest.approx(9.0)  # mean(8, 9, 10)


def test_sma_insufficient_data_is_nan():
    assert math.isnan(indicators.sma(pd.Series([1, 2]), 5))


def test_pct_return_simple():
    series = pd.Series([100.0, 105.0, 110.0])
    assert indicators.pct_return(series, 1) == pytest.approx(110.0 / 105.0 * 100 - 100)
    assert indicators.pct_return(series, 2) == pytest.approx(10.0)


def test_rsi_all_gains_is_100():
    series = pd.Series([float(i) for i in range(1, 40)])  # strictly increasing
    assert indicators.rsi(series, 14) == pytest.approx(100.0)


def test_rsi_all_losses_is_0():
    series = pd.Series([float(i) for i in range(40, 1, -1)])  # strictly decreasing
    assert indicators.rsi(series, 14) == pytest.approx(0.0)


def test_macd_constant_series_is_zero():
    series = pd.Series([50.0] * 60)
    line, signal, hist = indicators.macd(series)
    assert line == pytest.approx(0.0)
    assert signal == pytest.approx(0.0)
    assert hist == pytest.approx(0.0)


def test_annualized_volatility_constant_is_zero():
    assert indicators.annualized_volatility(pd.Series([10.0] * 30)) == pytest.approx(0.0)


def test_max_drawdown():
    series = pd.Series([100.0, 120.0, 60.0, 80.0])
    assert indicators.max_drawdown(series) == pytest.approx(-50.0)


def test_rolling_high_low():
    series = pd.Series([10.0, 30.0, 20.0, 5.0, 25.0])
    assert indicators.rolling_high(series, window=5) == pytest.approx(30.0)
    assert indicators.rolling_low(series, window=5) == pytest.approx(5.0)


def test_pct_distance_and_zero_reference():
    assert indicators.pct_distance(110, 100) == pytest.approx(10.0)
    assert math.isnan(indicators.pct_distance(110, 0))


def test_to_float_handles_none_and_numpy():
    import numpy as np

    assert math.isnan(indicators.to_float(None))
    assert indicators.to_float(np.float64(3.5)) == pytest.approx(3.5)


def test_sma_crossover_detects_death():
    rise = [100.0 + i for i in range(210)]
    fall = [rise[-1] - 3.0 * (i + 1) for i in range(80)]
    regime, recent, bars = indicators.sma_crossover(pd.Series(rise + fall), 50, 200, lookback=80)
    assert regime == "down"
    assert recent == "death"
    assert bars is not None and bars >= 1


def test_sma_crossover_detects_golden():
    fall = [300.0 - i for i in range(210)]
    rise = [fall[-1] + 3.0 * (i + 1) for i in range(80)]
    regime, recent, _ = indicators.sma_crossover(pd.Series(fall + rise), 50, 200, lookback=80)
    assert regime == "up"
    assert recent == "golden"


def test_sma_crossover_steady_uptrend_has_no_recent_cross():
    series = pd.Series([100.0 + i for i in range(300)])
    regime, recent, _ = indicators.sma_crossover(series, 50, 200, lookback=21)
    assert regime == "up"
    assert recent is None


def test_sma_slope_sign():
    up = pd.Series([100.0 + i for i in range(120)])
    down = pd.Series([300.0 - i for i in range(120)])
    assert indicators.sma_slope(up, 50) > 0
    assert indicators.sma_slope(down, 50) < 0


def test_momentum_12_1_flat_and_short():
    flat = pd.Series([100.0] * 260)
    assert indicators.momentum_12_1(flat) == pytest.approx(0.0)
    assert math.isnan(indicators.momentum_12_1(pd.Series([100.0] * 100)))
