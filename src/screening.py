"""Screening strategies that turn a metrics table into a short, ranked shortlist.

Both classes are pure functions of their input DataFrame (no I/O), which keeps
them deterministic and easy to unit-test. They are separate objects so new
ranking rules can be added without modifying existing ones (Open/Closed).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


class OpportunityScreener:
    """Finds "low-hanging-fruit": quality uptrends that are temporarily on sale.

    Eligibility for a candidate:
      * long-term uptrend       -> price > 200-day SMA
      * positive medium momentum-> 6-month return > 0
      * short-term pullback     -> RSI(14) < ``rsi_pullback`` OR price < 20-day SMA
      * no recent death cross   -> the 50-day SMA hasn't just crossed below the 200-day

    Eligible names are ranked by overall momentum plus an oversold bonus, so the
    strongest trends that have dipped the most rise to the top.
    """

    def __init__(self, *, max_results: int = 20, rsi_pullback: float = 45.0) -> None:
        self.max_results = max_results
        self.rsi_pullback = rsi_pullback

    def screen(self, metrics: pd.DataFrame, *, exclude: set[str] | None = None) -> pd.DataFrame:
        if metrics.empty:
            return metrics.copy()

        df = metrics.copy()
        excluded = {t.upper() for t in (exclude or set())}

        uptrend = df["price"] > df["sma200"]
        momentum_ok = df["return_6m"] > 0
        pulled_back = (df["rsi14"] < self.rsi_pullback) | (df["price"] < df["sma20"])
        # A fresh death cross means the trend just rolled over -> not a pullback buy.
        no_recent_death = (
            df["recent_cross"] != "death" if "recent_cross" in df.columns else True
        )
        eligible = uptrend & momentum_ok & pulled_back & no_recent_death

        df = df[eligible & ~df["ticker"].str.upper().isin(excluded)].copy()
        if df.empty:
            return df

        oversold_bonus = (50.0 - df["rsi14"].fillna(50.0)) * 0.5
        df["opp_score"] = df["momentum_score"].fillna(0.0) + oversold_bonus
        df = df.sort_values("opp_score", ascending=False)
        return df.head(self.max_results)


class ETFRanker:
    """Ranks the ETF subset of the universe to surface the top ETFs.

    Blends trend, momentum and a risk-adjusted (return-per-unit-volatility) term.
    Long-term-leaning by weighting the 12-month figures most heavily, while still
    rewarding shorter-term strength via the 6-month term.
    """

    def __init__(self, *, max_results: int = 15) -> None:
        self.max_results = max_results

    def rank(self, metrics: pd.DataFrame, etf_tickers: set[str] | None = None) -> pd.DataFrame:
        if metrics.empty:
            return metrics.copy()

        df = metrics.copy()
        known = {t.upper() for t in (etf_tickers or set())}

        mask = df["is_etf"].fillna(False)
        if known:
            mask = mask | df["ticker"].str.upper().isin(known)
        df = df[mask].copy()
        if df.empty:
            return df

        volatility = df["volatility"].replace(0, np.nan)
        risk_adjusted = (df["return_12m"] / volatility).fillna(0.0)

        df["etf_score"] = (
            0.40 * df["return_12m"].fillna(0.0)
            + 0.30 * df["return_6m"].fillna(0.0)
            + 0.20 * df["pct_vs_sma200"].fillna(0.0)
            + 10.0 * risk_adjusted
        )
        df = df.sort_values("etf_score", ascending=False)
        return df.head(self.max_results)
