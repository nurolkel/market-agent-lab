"""Turn the computed context into the system + user prompts for the LLM.

The prompt is deliberately strict: it feeds the model concrete numbers and
*requires* per-ticker coverage and time-horizon tags, which is what makes the
output quantitative instead of generic.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from src.indicators import to_float
from src.metrics import TickerMetrics
from src.portfolio import PortfolioReport

SYSTEM_PROMPT = (
    "You are a disciplined quantitative market analyst. You are given pre-computed "
    "technical metrics (returns, RSI, MACD, moving-average distances and slopes, the "
    "50/200-day trend regime and any recent golden/death cross, 12-1 momentum, "
    "volatility and the 52-week range) plus fundamentals and recent news headlines. "
    "Base every statement on those numbers and cite the specific figures you use "
    "(e.g. 'RSI 38, +6% vs 200-day SMA, death cross 4d ago'). Use the news only as "
    "context: do not let headlines override the technical evidence, but note when a "
    "headline confirms or contradicts the trend. Treat a recent death cross (50-day "
    "crossing below the 200-day) as a bearish risk and a golden cross as bullish "
    "confirmation, and use the trend regime, SMA slopes and momentum to explain where "
    "each name looks headed. Do not invent data you were not given; if a figure is "
    "'n/a', say so. Be decisive and concise. Always classify each recommendation by "
    "time horizon. This is research for educational purposes only and is not financial advice."
)


def _f(value, decimals: int = 1) -> str:
    v = to_float(value)
    return "n/a" if math.isnan(v) else f"{v:.{decimals}f}"


def _pct(value, decimals: int = 1) -> str:
    v = to_float(value)
    return "n/a" if math.isnan(v) else f"{v:+.{decimals}f}%"


def _opt(value, decimals: int = 2) -> str:
    if value is None:
        return "n/a"
    v = to_float(value)
    return "n/a" if math.isnan(v) else f"{v:.{decimals}f}"


def _flag(value: bool) -> str:
    return "yes" if value else "no"


def _signed(value, decimals: int = 2) -> str:
    v = to_float(value)
    return "n/a" if math.isnan(v) else f"{v:+.{decimals}f}"


def _trend(regime, recent_cross, cross_age) -> str:
    """Compact trend cell: a recent cross wins, else the 50/200 regime."""
    if isinstance(recent_cross, str) and recent_cross:
        age = to_float(cross_age)
        suffix = f" {int(age)}d" if not math.isnan(age) else ""
        return f"{recent_cross}{suffix}"
    label = regime if isinstance(regime, str) else ""
    return {"up": "up 50>200", "down": "down 50<200", "flat": "flat"}.get(label, "n/a")


def _table(headers: list[str], rows: list[list[str]]) -> str:
    if not rows:
        return "(none)"
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


@dataclass
class PromptContext:
    as_of: str
    portfolio: PortfolioReport
    watchlist: list[TickerMetrics] = field(default_factory=list)
    opportunities: pd.DataFrame = field(default_factory=pd.DataFrame)
    top_etfs: pd.DataFrame = field(default_factory=pd.DataFrame)
    news_by_ticker: dict[str, list[dict[str, Any]]] = field(default_factory=dict)


class PromptBuilder:
    """Builds the user prompt from a :class:`PromptContext`."""

    system_prompt: str = SYSTEM_PROMPT

    def build_portfolio(self, context: PromptContext) -> str:
        """Keep the entire request focused on holdings rather than market screens."""
        return "\n\n".join([
            f"# Portfolio research request — {context.as_of}",
            self._portfolio_section(context.portfolio),
            self._news_section(context.news_by_ticker),
            self._portfolio_instructions(len(context.portfolio.positions)),
            "Finish with a prioritized monitoring plan for the existing holdings. "
            "Do not add watchlist, opportunity-screen, or new ETF-pick sections. "
            "End with: *Educational research only, not financial advice.*",
        ])

    def _portfolio_instructions(self, holding_count: int) -> str:
        return (
            f"## Portfolio Review — cover EVERY holding ({holding_count} positions)\n"
            f"Write EXACTLY {holding_count} per-position bullet lines, using each "
            "row's ticker. Do not merely repeat the holdings or P/L table. For each: "
            "give a HOLD / ADD / TRIM research stance, a [SHORT-TERM] and a "
            "[LONG-TERM] outlook, and explain how P/L%, portfolio weight, and "
            "RSI / %vs200 / momentum / trend support or conflict with that stance. "
            "Cite the supplied figures, flag death crosses, and give a specific "
            "observable condition that would change the outlook; do not invent "
            "price targets.\n"
            "Then write **Portfolio Risks**: assess concentration using Wt%, "
            "identify the largest exposures and weak trends, and distinguish "
            "a profitable holding from a technically strong one. State when data "
            "is missing (n/a); do not infer ETF overlap, sector diversification, "
            "correlations, or suitability from tickers alone. If any holding lacks "
            "a price, flag totals and weights as incomplete rather than treating "
            "the missing value as a loss."
        )

    def build(self, context: PromptContext) -> str:
        watchlist_count = len(context.watchlist)
        sections = [
            f"# Market research request — {context.as_of}",
            "",
            self._portfolio_section(context.portfolio),
            "",
            self._watchlist_section(context.watchlist),
            "",
            self._opportunities_section(context.opportunities),
            "",
            self._etf_section(context.top_etfs),
            "",
            self._news_section(context.news_by_ticker),
            "",
            self._portfolio_instructions(len(context.portfolio.positions)),
            "",
            self._instructions(watchlist_count),
        ]
        return "\n".join(sections)

    # --- data sections -------------------------------------------------------
    def _portfolio_section(self, report: PortfolioReport) -> str:
        headers = [
            "Ticker", "Shares", "AvgCost", "Price",
            "DailyP/L$", "DailyP/L%", "TotalP/L$", "TotalP/L%",
            "Wt%", "1M", "12M", "RSI", "%vs200", "Mom", "Trend", "ETF",
        ]
        rows = []
        for p in report.positions:
            rows.append([
                p.ticker, _f(p.shares, 0), _f(p.average_cost, 2), _f(p.price, 2),
                _signed(p.daily_pl, 2), _pct(p.daily_pl_pct),
                _signed(p.unrealized_pl, 2), _pct(p.unrealized_pl_pct),
                _f(p.weight_pct, 1),
                _pct(p.return_1m), _pct(p.return_12m), _f(p.rsi14, 0),
                _pct(p.pct_vs_sma200), _f(p.momentum_score, 1),
                _trend(p.trend_regime, p.recent_cross, p.cross_age), _flag(p.is_etf),
            ])
        totals = (
            f"Totals: market value {_f(report.total_value, 2)}, "
            f"cost {_f(report.total_cost, 2)}, "
            f"unrealized P/L {_f(report.total_unrealized_pl, 2)} "
            f"({_pct(report.total_unrealized_pl_pct)})."
        )
        return "## Your portfolio (with P&L + technicals)\n" + _table(headers, rows) + "\n" + totals

    def _watchlist_section(self, watchlist: list[TickerMetrics]) -> str:
        headers = [
            "Ticker", "Price", "1M", "3M", "6M", "12M", "12-1",
            "RSI", "MACD", "%vs200", "%offHigh", "Mom", "Trend", "ETF",
        ]
        rows = []
        for m in watchlist:
            rows.append([
                m.ticker, _f(m.price, 2), _pct(m.return_1m), _pct(m.return_3m),
                _pct(m.return_6m), _pct(m.return_12m), _pct(m.momentum_12_1),
                _f(m.rsi14, 0), _signed(m.macd_hist, 2), _pct(m.pct_vs_sma200),
                _pct(m.pct_from_high), _f(m.momentum_score, 1),
                _trend(m.trend_regime, m.recent_cross, m.cross_age), _flag(m.is_etf),
            ])
        return (
            f"## Watchlist technicals ({len(watchlist)} tickers — cover EVERY one)\n"
            + _table(headers, rows)
        )

    def _opportunities_section(self, opportunities: pd.DataFrame) -> str:
        headers = ["Ticker", "Price", "RSI", "6M", "12M", "%vs200", "%offHigh", "Mom", "Trend", "OppScore"]
        rows = []
        for _, r in opportunities.iterrows():
            rows.append([
                str(r.get("ticker", "")), _f(r.get("price"), 2), _f(r.get("rsi14"), 0),
                _pct(r.get("return_6m")), _pct(r.get("return_12m")),
                _pct(r.get("pct_vs_sma200")), _pct(r.get("pct_from_high")),
                _f(r.get("momentum_score"), 1),
                _trend(r.get("trend_regime"), r.get("recent_cross"), r.get("cross_age")),
                _f(r.get("opp_score"), 1),
            ])
        return (
            "## Dow + S&P 500 opportunity screen (uptrend + short-term pullback)\n"
            + _table(headers, rows)
        )

    def _etf_section(self, top_etfs: pd.DataFrame) -> str:
        headers = ["Ticker", "Price", "3M", "6M", "12M", "RSI", "%vs200", "Vol", "Trend", "Score"]
        rows = []
        for _, r in top_etfs.iterrows():
            rows.append([
                str(r.get("ticker", "")), _f(r.get("price"), 2), _pct(r.get("return_3m")),
                _pct(r.get("return_6m")), _pct(r.get("return_12m")), _f(r.get("rsi14"), 0),
                _pct(r.get("pct_vs_sma200")), _f(r.get("volatility"), 1),
                _trend(r.get("trend_regime"), r.get("recent_cross"), r.get("cross_age")),
                _f(r.get("etf_score"), 1),
            ])
        return "## Top ETFs in the market (ranked)\n" + _table(headers, rows)

    def _news_section(self, news_by_ticker: dict[str, list[dict[str, Any]]]) -> str:
        if not news_by_ticker:
            return "## Market news\nNo recent headlines were provided."
        lines = ["## Market news"]
        for ticker, articles in news_by_ticker.items():
            if not articles:
                continue
            lines.append(f"\n**{ticker}**")
            for article in articles:
                title = article.get("title", "")
                source = article.get("source", "")
                if source:
                    lines.append(f"- {title} ({source})")
                else:
                    lines.append(f"- {title}")
        return "\n".join(lines)

    # --- instructions --------------------------------------------------------
    def _instructions(self, watchlist_count: int) -> str:
        return (
            "## Write the report with these sections (use the numbers above):\n"
            "1. **Portfolio Review** — for EACH holding give a HOLD / ADD / TRIM call, "
            "tagged `[SHORT-TERM]` or `[LONG-TERM]`, with a one-line reason citing its "
            "P/L% and a trend/momentum signal (RSI, %vs200, MACD, 12-1 momentum, SMA "
            "slope, or a recent golden/death cross). Flag any death cross as a risk.\n"
            f"2. **Watchlist Coverage** — there are {watchlist_count} tickers in the "
            f"watchlist table; output EXACTLY {watchlist_count} bullet lines, one per "
            "ticker (skip none). Each: a Bullish/Neutral/Bearish verdict + the key "
            "signal driving it (trend regime/cross, momentum, MACD, or %vs200).\n"
            "3. **Opportunities (Dow/S&P)** — ONE concise line per candidate (no "
            "paragraphs); lead with the 8-10 strongest. Each line: the setup in a few "
            "words (trend + the dip) and the level/condition that would confirm it.\n"
            "4. **Top ETFs** — since the investor favors ETFs, highlight the best "
            "LONG-TERM ETF picks from the ranking, and flag any worth a SHORT-TERM trade. "
            "Justify with 12M return, %vs200 and volatility.\n"
            "5. **Recommended Positions** — a final ranked list. Tag every idea "
            "`[SHORT-TERM]` (weeks–months) or `[LONG-TERM]` (12 months+), with entry "
            "rationale citing the metrics and a one-line risk note.\n"
            "End with a single italic line: *Educational research only, not financial advice.*"
        )
