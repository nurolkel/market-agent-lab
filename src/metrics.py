"""Compose the pure indicators into a single per-ticker metrics bundle."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import pandas as pd

from src import indicators
from src.indicators import TRADING_DAYS_PER_YEAR, to_float


def _round(value: float, ndigits: int = 2) -> float:
    value = to_float(value)
    if math.isnan(value):
        return float("nan")
    return round(value, ndigits)


@dataclass
class TickerMetrics:
    """Technical snapshot for one symbol. NaN fields mean "not enough data"."""

    ticker: str
    price: float = float("nan")
    prev_close: float = float("nan")
    return_1m: float = float("nan")
    return_3m: float = float("nan")
    return_6m: float = float("nan")
    return_12m: float = float("nan")
    sma20: float = float("nan")
    sma50: float = float("nan")
    sma200: float = float("nan")
    pct_vs_sma50: float = float("nan")
    pct_vs_sma200: float = float("nan")
    rsi14: float = float("nan")
    volatility: float = float("nan")
    high_52w: float = float("nan")
    low_52w: float = float("nan")
    pct_from_high: float = float("nan")
    pct_from_low: float = float("nan")
    macd_hist: float = float("nan")
    golden_cross: bool = False
    death_cross: bool = False
    max_drawdown: float = float("nan")
    momentum_score: float = float("nan")
    momentum_12_1: float = float("nan")
    sma50_slope: float = float("nan")
    sma200_slope: float = float("nan")
    trend_regime: str = "unknown"
    recent_cross: str | None = None
    cross_age: int | None = None
    is_etf: bool = False

    def as_dict(self) -> dict:
        return asdict(self)


def _momentum_score(r1: float, r3: float, r6: float, r12: float) -> float:
    """Weighted average of available returns (longer horizons weigh more)."""
    pairs = ((r1, 0.10), (r3, 0.25), (r6, 0.30), (r12, 0.35))
    total = 0.0
    weight_sum = 0.0
    for value, weight in pairs:
        if value is None or math.isnan(value):
            continue
        total += value * weight
        weight_sum += weight
    if weight_sum == 0:
        return float("nan")
    return total / weight_sum


def _twelve_month_return(closes: pd.Series) -> float:
    """12m return, clamping the lookback to the oldest bar when <1y of data."""
    n = len(closes)
    if n < 2:
        return float("nan")
    lookback = min(TRADING_DAYS_PER_YEAR, n - 1)
    return indicators.pct_return(closes, lookback)


def compute_metrics(ticker: str, close: pd.Series, *, is_etf: bool = False) -> TickerMetrics:
    """Build a :class:`TickerMetrics` from a close-price series."""
    closes = pd.Series(close, dtype="float64").dropna()
    metrics = TickerMetrics(ticker=ticker, is_etf=is_etf)
    if closes.empty:
        return metrics

    metrics.price = _round(closes.iloc[-1])
    if len(closes) >= 2:
        metrics.prev_close = _round(closes.iloc[-2])
    metrics.return_1m = _round(indicators.pct_return(closes, 21))
    metrics.return_3m = _round(indicators.pct_return(closes, 63))
    metrics.return_6m = _round(indicators.pct_return(closes, 126))
    metrics.return_12m = _round(_twelve_month_return(closes))

    metrics.sma20 = _round(indicators.sma(closes, 20))
    metrics.sma50 = _round(indicators.sma(closes, 50))
    metrics.sma200 = _round(indicators.sma(closes, 200))
    metrics.pct_vs_sma50 = _round(indicators.pct_distance(metrics.price, metrics.sma50))
    metrics.pct_vs_sma200 = _round(indicators.pct_distance(metrics.price, metrics.sma200))

    metrics.rsi14 = _round(indicators.rsi(closes, 14))
    metrics.volatility = _round(indicators.annualized_volatility(closes))

    metrics.high_52w = _round(indicators.rolling_high(closes))
    metrics.low_52w = _round(indicators.rolling_low(closes))
    metrics.pct_from_high = _round(indicators.pct_distance(metrics.price, metrics.high_52w))
    metrics.pct_from_low = _round(indicators.pct_distance(metrics.price, metrics.low_52w))

    _, _, macd_hist = indicators.macd(closes)
    metrics.macd_hist = _round(macd_hist)

    if not math.isnan(metrics.sma50) and not math.isnan(metrics.sma200):
        metrics.golden_cross = metrics.sma50 > metrics.sma200
        metrics.death_cross = metrics.sma50 < metrics.sma200

    metrics.max_drawdown = _round(indicators.max_drawdown(closes))
    metrics.momentum_score = _round(
        _momentum_score(
            metrics.return_1m,
            metrics.return_3m,
            metrics.return_6m,
            metrics.return_12m,
        )
    )
    metrics.momentum_12_1 = _round(indicators.momentum_12_1(closes))
    metrics.sma50_slope = _round(indicators.sma_slope(closes, 50))
    metrics.sma200_slope = _round(indicators.sma_slope(closes, 200))
    regime, recent_cross, cross_age = indicators.sma_crossover(closes, 50, 200)
    metrics.trend_regime = regime
    metrics.recent_cross = recent_cross
    metrics.cross_age = cross_age
    return metrics


def metrics_to_frame(metrics: list[TickerMetrics]) -> pd.DataFrame:
    """Convert a list of metrics into a DataFrame indexed by ticker."""
    if not metrics:
        return pd.DataFrame()
    frame = pd.DataFrame([m.as_dict() for m in metrics])
    return frame.set_index("ticker", drop=False)
