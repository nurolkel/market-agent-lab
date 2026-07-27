"""Enrich hand-maintained holdings with live metrics, fundamentals and P&L."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any

from src.indicators import to_float
from src.metrics import TickerMetrics


def _num(value: Any) -> float:
    return to_float(value)


@dataclass
class PortfolioPosition:
    ticker: str
    shares: float
    average_cost: float
    price: float = float("nan")
    market_value: float = float("nan")
    cost_basis: float = float("nan")
    unrealized_pl: float = float("nan")
    unrealized_pl_pct: float = float("nan")
    daily_pl: float = float("nan")
    daily_pl_pct: float = float("nan")
    weight_pct: float = float("nan")
    name: str | None = None
    sector: str | None = None
    is_etf: bool = False
    return_1m: float = float("nan")
    return_3m: float = float("nan")
    return_12m: float = float("nan")
    rsi14: float = float("nan")
    pct_vs_sma200: float = float("nan")
    pct_from_high: float = float("nan")
    momentum_score: float = float("nan")
    trend_regime: str = "unknown"
    recent_cross: str | None = None
    cross_age: int | None = None
    trailing_pe: float | None = None
    forward_pe: float | None = None
    dividend_yield: float | None = None
    beta: float | None = None
    target_mean_price: float | None = None

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class PortfolioReport:
    positions: list[PortfolioPosition] = field(default_factory=list)
    total_value: float = 0.0
    total_cost: float = 0.0
    total_unrealized_pl: float = 0.0
    total_unrealized_pl_pct: float = float("nan")


class PortfolioAnalyzer:
    """Combines holdings with metrics/fundamentals into a P&L-aware report."""

    def enrich(
        self,
        holdings: list[dict[str, Any]],
        metrics_by_ticker: dict[str, TickerMetrics],
        fundamentals_by_ticker: dict[str, dict[str, Any]] | None = None,
    ) -> PortfolioReport:
        fundamentals_by_ticker = fundamentals_by_ticker or {}
        positions: list[PortfolioPosition] = []

        for holding in holdings:
            ticker = str(holding.get("ticker", "")).strip().upper()
            if not ticker:
                continue
            shares = _num(holding.get("shares"))
            average_cost = _num(holding.get("average_cost"))

            metrics = metrics_by_ticker.get(ticker)
            fundamentals = fundamentals_by_ticker.get(ticker, {})
            price = metrics.price if metrics else float("nan")

            position = PortfolioPosition(
                ticker=ticker,
                shares=shares,
                average_cost=average_cost,
                price=price,
                cost_basis=round(shares * average_cost, 2) if not math.isnan(average_cost) else float("nan"),
            )

            if not math.isnan(price):
                position.market_value = round(shares * price, 2)
                position.unrealized_pl = round(shares * (price - average_cost), 2)
                if average_cost:
                    position.unrealized_pl_pct = round((price / average_cost - 1.0) * 100.0, 2)

                if metrics is not None and not math.isnan(metrics.prev_close) and metrics.prev_close:
                    position.daily_pl = round(shares * (price - metrics.prev_close), 2)
                    position.daily_pl_pct = round((price / metrics.prev_close - 1.0) * 100.0, 2)

            if metrics is not None:
                position.is_etf = metrics.is_etf
                position.return_1m = metrics.return_1m
                position.return_3m = metrics.return_3m
                position.return_12m = metrics.return_12m
                position.rsi14 = metrics.rsi14
                position.pct_vs_sma200 = metrics.pct_vs_sma200
                position.pct_from_high = metrics.pct_from_high
                position.momentum_score = metrics.momentum_score
                position.trend_regime = metrics.trend_regime
                position.recent_cross = metrics.recent_cross
                position.cross_age = metrics.cross_age

            position.name = fundamentals.get("name")
            position.sector = fundamentals.get("sector")
            position.trailing_pe = fundamentals.get("trailing_pe")
            position.forward_pe = fundamentals.get("forward_pe")
            position.dividend_yield = fundamentals.get("dividend_yield")
            position.beta = fundamentals.get("beta")
            position.target_mean_price = fundamentals.get("target_mean_price")

            positions.append(position)

        return self._finalize(positions)

    @staticmethod
    def _finalize(positions: list[PortfolioPosition]) -> PortfolioReport:
        total_value = sum(
            p.market_value for p in positions if not math.isnan(p.market_value)
        )
        total_cost = sum(
            p.cost_basis for p in positions if not math.isnan(p.cost_basis)
        )
        total_pl = round(total_value - total_cost, 2)
        total_pl_pct = round((total_value / total_cost - 1.0) * 100.0, 2) if total_cost else float("nan")

        if total_value:
            for position in positions:
                if not math.isnan(position.market_value):
                    position.weight_pct = round(position.market_value / total_value * 100.0, 2)

        return PortfolioReport(
            positions=positions,
            total_value=round(total_value, 2),
            total_cost=round(total_cost, 2),
            total_unrealized_pl=total_pl,
            total_unrealized_pl_pct=total_pl_pct,
        )
