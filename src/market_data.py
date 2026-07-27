"""Concrete :class:`MarketDataProvider` backed by yfinance.

Network access lives only here, behind the ``MarketDataProvider`` interface, so
the rest of the app (and the tests) never touch yfinance directly.
"""
from __future__ import annotations

from typing import Any

import pandas as pd
import yfinance as yf
from rich.progress import Progress

# Fundamental fields we care about, mapped to friendly names.
_FUNDAMENTAL_FIELDS = {
    "longName": "name",
    "quoteType": "quote_type",
    "sector": "sector",
    "industry": "industry",
    "marketCap": "market_cap",
    "trailingPE": "trailing_pe",
    "forwardPE": "forward_pe",
    "pegRatio": "peg_ratio",
    "profitMargins": "profit_margin",
    "dividendYield": "dividend_yield",
    "beta": "beta",
    "targetMeanPrice": "target_mean_price",
}


def _chunked(items: list[str], size: int) -> list[list[str]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


class YFinanceProvider:
    """Downloads batched price history and per-ticker fundamentals."""

    def __init__(
        self,
        *,
        period: str = "1y",
        interval: str = "1d",
        chunk_size: int = 75,
        progress: Progress | None = None,
    ) -> None:
        self.period = period
        self.interval = interval
        self.chunk_size = chunk_size
        self._progress = progress

    def download_history(self, tickers: list[str]) -> dict[str, pd.DataFrame]:
        """Batch-download history for ``tickers`` in chunks.

        Returns ``{ticker: DataFrame}`` containing only tickers that returned
        usable data; failures are skipped rather than raising.
        """
        result: dict[str, pd.DataFrame] = {}
        task_id: int | None = None
        if self._progress is not None and tickers:
            task_id = self._progress.add_task(
                "Downloading price history", total=len(tickers)
            )
        for chunk in _chunked(tickers, self.chunk_size):
            try:
                frame = yf.download(
                    chunk,
                    period=self.period,
                    interval=self.interval,
                    auto_adjust=True,
                    progress=False,
                    group_by="ticker",
                    threads=True,
                )
            except Exception as error:  # network / parsing issues
                print(f"[market_data] chunk download failed ({len(chunk)} tickers): {error}")
                continue
            extracted = self._extract(frame, chunk)
            result.update(extracted)
            if task_id is not None and self._progress is not None and extracted:
                self._progress.advance(task_id, len(extracted))
        return result

    @staticmethod
    def _extract(frame: pd.DataFrame | None, tickers: list[str]) -> dict[str, pd.DataFrame]:
        out: dict[str, pd.DataFrame] = {}
        if frame is None or frame.empty:
            return out

        if isinstance(frame.columns, pd.MultiIndex):
            available = set(frame.columns.get_level_values(0))
            for ticker in tickers:
                if ticker not in available:
                    continue
                sub = frame[ticker].dropna(how="all")
                if not sub.empty and "Close" in sub.columns:
                    out[ticker] = sub
        elif len(tickers) == 1:
            sub = frame.dropna(how="all")
            if not sub.empty and "Close" in sub.columns:
                out[tickers[0]] = sub
        return out

    def get_fundamentals(self, ticker: str) -> dict[str, Any]:
        """Fetch a small subset of fundamentals for ``ticker`` (never raises)."""
        try:
            raw = yf.Ticker(ticker).info or {}
        except Exception as error:
            print(f"[market_data] fundamentals failed for {ticker}: {error}")
            return {"ticker": ticker}

        data: dict[str, Any] = {"ticker": ticker}
        for source_key, friendly in _FUNDAMENTAL_FIELDS.items():
            data[friendly] = raw.get(source_key)
        return data
