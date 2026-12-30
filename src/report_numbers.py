"""Format raw TickerMetrics as a readable markdown block for the report."""
from __future__ import annotations

import math

from src.indicators import to_float
from src.metrics import TickerMetrics
from src.portfolio import PortfolioReport


def _fmt(value, decimals: int = 2) -> str:
    v = to_float(value)
    return "n/a" if math.isnan(v) else f"{v:.{decimals}f}"


def _pct(value) -> str:
    v = to_float(value)
    return "n/a" if math.isnan(v) else f"{v:+.1f}%"


def _trend_line(metrics: TickerMetrics) -> str:
    if metrics.recent_cross:
        age = metrics.cross_age
        suffix = f" {age}d ago" if age is not None else ""
        return f"{metrics.recent_cross}{suffix}"
    return metrics.trend_regime


def format_portfolio_block(report: PortfolioReport) -> str:
    """Preserve computed P/L independently of what the model chooses to write."""
    lines = [
        "# Portfolio numbers",
        "",
        "| Ticker | Shares | Avg cost | Price | Daily P/L | Daily % | Total P/L | Total % | Wt% |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for position in report.positions:
        cells = [
            position.ticker,
            _fmt(position.shares, 4),
            _fmt(position.average_cost),
            _fmt(position.price),
            _fmt(position.daily_pl),
            _pct(position.daily_pl_pct),
            _fmt(position.unrealized_pl),
            _pct(position.unrealized_pl_pct),
            _fmt(position.weight_pct),
        ]
        lines.append("| " + " | ".join(cells) + " |")

    if any(math.isnan(position.price) for position in report.positions):
        lines.extend(["", "Some prices are unavailable; totals and weights are incomplete."])
    else:
        lines.extend([
            "",
            f"Total value: {_fmt(report.total_value)}; cost: {_fmt(report.total_cost)}; "
            f"Total P/L: {_fmt(report.total_unrealized_pl)} "
            f"({_pct(report.total_unrealized_pl_pct)}).",
        ])
    return "\n".join(lines)


def format_metrics_block(metrics_by_ticker: dict[str, TickerMetrics]) -> str:
    """Return a markdown block of key metrics for each ticker."""
    lines = ["# Raw technical metrics", ""]
    for ticker in sorted(metrics_by_ticker.keys()):
        m = metrics_by_ticker[ticker]
        lines.extend(
            [
                f"## {ticker}",
                f"- Price: {_fmt(m.price, 2)}",
                f"- RSI(14): {_fmt(m.rsi14, 1)}",
                f"- SMA20: {_fmt(m.sma20, 2)}",
                f"- SMA50: {_fmt(m.sma50, 2)}",
                f"- SMA200: {_fmt(m.sma200, 2)}",
                f"- % vs SMA200: {_pct(m.pct_vs_sma200)}",
                f"- % off 52W high: {_pct(m.pct_from_high)}",
                f"- 1M return: {_pct(m.return_1m)}",
                f"- 3M return: {_pct(m.return_3m)}",
                f"- 6M return: {_pct(m.return_6m)}",
                f"- 12M return: {_pct(m.return_12m)}",
                f"- MACD hist: {_fmt(m.macd_hist, 3)}",
                f"- Momentum score: {_fmt(m.momentum_score, 1)}",
                f"- Trend: {_trend_line(m)}",
                "",
            ]
        )
    return "\n".join(lines)
