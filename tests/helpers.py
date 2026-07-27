"""Shared test doubles and synthetic-data builders (no network)."""
from __future__ import annotations

from typing import Any

import pandas as pd


def make_close(n: int = 260, start: float = 100.0, step: float = 0.3) -> pd.Series:
    """A deterministic, gently rising close-price series."""
    index = pd.date_range("2024-01-01", periods=n, freq="B")
    values = [start + step * i for i in range(n)]
    return pd.Series(values, index=index, name="Close")


def make_frame(n: int = 260, start: float = 100.0, step: float = 0.3) -> pd.DataFrame:
    return pd.DataFrame({"Close": make_close(n, start, step)})


class FakeMarketDataProvider:
    """In-memory ``MarketDataProvider`` returning synthetic data for any ticker."""

    def __init__(self, *, n: int = 260) -> None:
        self.n = n
        self.history_calls: list[list[str]] = []
        self.fundamentals_calls: list[str] = []

    def download_history(self, tickers: list[str]) -> dict[str, pd.DataFrame]:
        self.history_calls.append(list(tickers))
        return {ticker: make_frame(self.n) for ticker in tickers}

    def get_fundamentals(self, ticker: str) -> dict[str, Any]:
        self.fundamentals_calls.append(ticker)
        return {
            "ticker": ticker,
            "name": f"{ticker} Test Corp",
            "quote_type": "EQUITY",
            "sector": "Technology",
            "industry": "Software",
            "market_cap": 1_000_000_000,
            "trailing_pe": 25.0,
            "forward_pe": 20.0,
            "peg_ratio": 1.5,
            "profit_margin": 0.2,
            "dividend_yield": 0.01,
            "beta": 1.1,
            "target_mean_price": 999.0,
        }


class FakeLLMClient:
    """Records the prompts it receives and returns a canned response."""

    def __init__(self, response: str = "MOCK REPORT [SHORT-TERM] [LONG-TERM]") -> None:
        self.response = response
        self.last_system_prompt: str | None = None
        self.last_user_prompt: str | None = None

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        self.last_system_prompt = system_prompt
        self.last_user_prompt = user_prompt
        return self.response


class FakeRSSProvider:
    """In-memory RSS provider that returns canned headlines for requested tickers."""

    def __init__(self, articles: dict[str, list[dict[str, Any]]] | None = None) -> None:
        self.articles = articles or {}
        self.last_tickers: list[str] | None = None

    def collect(self, tickers: list[str]) -> dict[str, list[dict[str, Any]]]:
        self.last_tickers = list(tickers)
        return {ticker: self.articles.get(ticker, []) for ticker in tickers}
