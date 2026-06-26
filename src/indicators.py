"""Pure technical-indicator functions operating on pandas Series.

No I/O and no network: every function is deterministic and trivially
unit-testable. All public functions return plain Python ``float`` values (NaN
when there is not enough data) so they serialize cleanly into reports.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

TRADING_DAYS_PER_YEAR = 252


def to_float(value: Any) -> float:
    """Best-effort conversion of numpy/pandas scalars to a Python float."""
    if value is None:
        return float("nan")
    if hasattr(value, "item"):
        try:
            return float(value.item())
        except Exception:
            return float(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("nan")


def _clean(series: pd.Series) -> pd.Series:
    """Coerce to a float Series and drop NaNs."""
    return pd.Series(series, dtype="float64").dropna()


def sma(series: pd.Series, window: int) -> float:
    """Simple moving average of the last ``window`` observations."""
    closes = _clean(series)
    if len(closes) < window:
        return float("nan")
    return to_float(closes.iloc[-window:].mean())


def pct_return(series: pd.Series, periods: int) -> float:
    """Percent return over ``periods`` bars (21 ~ 1 trading month)."""
    closes = _clean(series)
    if periods <= 0 or len(closes) <= periods:
        return float("nan")
    latest = to_float(closes.iloc[-1])
    past = to_float(closes.iloc[-1 - periods])
    if past == 0:
        return float("nan")
    return (latest / past - 1.0) * 100.0


def rsi(series: pd.Series, window: int = 14) -> float:
    """Wilder's RSI for the most recent bar (classic SMA seed + smoothing)."""
    closes = _clean(series)
    if len(closes) <= window:
        return float("nan")
    deltas = closes.diff().dropna().to_numpy()
    gains = np.where(deltas > 0, deltas, 0.0)
    losses = np.where(deltas < 0, -deltas, 0.0)

    avg_gain = float(gains[:window].mean())
    avg_loss = float(losses[:window].mean())
    for i in range(window, len(deltas)):
        avg_gain = (avg_gain * (window - 1) + gains[i]) / window
        avg_loss = (avg_loss * (window - 1) + losses[i]) / window

    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def macd(
    series: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> tuple[float, float, float]:
    """Return ``(macd_line, signal_line, histogram)`` for the latest bar."""
    closes = _clean(series)
    if len(closes) < slow + signal:
        return float("nan"), float("nan"), float("nan")
    ema_fast = closes.ewm(span=fast, adjust=False).mean()
    ema_slow = closes.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    histogram = macd_line - signal_line
    return (
        to_float(macd_line.iloc[-1]),
        to_float(signal_line.iloc[-1]),
        to_float(histogram.iloc[-1]),
    )


def annualized_volatility(
    series: pd.Series,
    periods_per_year: int = TRADING_DAYS_PER_YEAR,
) -> float:
    """Annualized volatility (%) from daily simple returns."""
    closes = _clean(series)
    if len(closes) < 2:
        return float("nan")
    daily_returns = closes.pct_change().dropna()
    if daily_returns.empty:
        return float("nan")
    return to_float(daily_returns.std(ddof=1) * math.sqrt(periods_per_year) * 100.0)


def max_drawdown(series: pd.Series) -> float:
    """Maximum peak-to-trough drawdown (%) as a non-positive number."""
    closes = _clean(series)
    if closes.empty:
        return float("nan")
    running_max = closes.cummax()
    drawdowns = (closes / running_max - 1.0) * 100.0
    return to_float(drawdowns.min())


def rolling_high(series: pd.Series, window: int = TRADING_DAYS_PER_YEAR) -> float:
    """Highest close over the trailing ``window`` bars (52-week high by default)."""
    closes = _clean(series)
    if closes.empty:
        return float("nan")
    return to_float(closes.iloc[-window:].max())


def rolling_low(series: pd.Series, window: int = TRADING_DAYS_PER_YEAR) -> float:
    """Lowest close over the trailing ``window`` bars (52-week low by default)."""
    closes = _clean(series)
    if closes.empty:
        return float("nan")
    return to_float(closes.iloc[-window:].min())


def pct_distance(value: float, reference: float) -> float:
    """Percent distance of ``value`` above/below ``reference``."""
    value = to_float(value)
    reference = to_float(reference)
    if math.isnan(value) or math.isnan(reference) or reference == 0:
        return float("nan")
    return (value / reference - 1.0) * 100.0


def sma_slope(series: pd.Series, window: int, lookback: int = 21) -> float:
    """Percent change of the ``window``-day SMA over the last ``lookback`` bars.

    Positive means the moving-average trend is rising, negative means it is
    falling. This is what tells you "the 50-day trend is turning down",
    independent of where price sits relative to the average.
    """
    moving_average = _clean(series).rolling(window).mean().dropna()
    if len(moving_average) <= lookback:
        return float("nan")
    latest = to_float(moving_average.iloc[-1])
    past = to_float(moving_average.iloc[-1 - lookback])
    if past == 0:
        return float("nan")
    return (latest / past - 1.0) * 100.0


def sma_crossover(
    series: pd.Series,
    fast: int = 50,
    slow: int = 200,
    lookback: int = 21,
) -> tuple[str, str | None, int | None]:
    """Classify the fast-vs-slow SMA relationship and any *recent* crossover.

    Returns ``(regime, recent_cross, bars_ago)``:
    - ``regime``: ``"up"`` (fast above slow), ``"down"`` (fast below slow),
      ``"flat"``, or ``"unknown"`` when there isn't enough data.
    - ``recent_cross``: ``"golden"`` / ``"death"`` if the fast SMA crossed the
      slow SMA within ``lookback`` bars, else ``None``.
    - ``bars_ago``: how many bars ago that crossover happened, else ``None``.
    """
    closes = _clean(series)
    diff = (closes.rolling(fast).mean() - closes.rolling(slow).mean()).dropna()
    if diff.empty:
        return "unknown", None, None

    signs = diff.apply(lambda x: 1 if x > 0 else (-1 if x < 0 else 0)).to_numpy()
    current = int(signs[-1])
    regime = "up" if current > 0 else ("down" if current < 0 else "flat")

    recent_cross: str | None = None
    bars_ago: int | None = None
    if current != 0:
        for offset in range(1, min(lookback, len(signs) - 1) + 1):
            prior = int(signs[-1 - offset])
            if prior != 0 and prior != current:
                recent_cross = "golden" if current > 0 else "death"
                bars_ago = offset
                break
    return regime, recent_cross, bars_ago


def momentum_12_1(series: pd.Series) -> float:
    """Classic 12-1 momentum: return from ~12 months ago to ~1 month ago (%).

    Skips the most recent month (which tends to mean-revert) -- the standard
    momentum-factor construction.
    """
    closes = _clean(series)
    if len(closes) <= TRADING_DAYS_PER_YEAR:
        return float("nan")
    recent = to_float(closes.iloc[-21])
    year_ago = to_float(closes.iloc[-(TRADING_DAYS_PER_YEAR + 1)])
    if year_ago == 0:
        return float("nan")
    return (recent / year_ago - 1.0) * 100.0
