"""Abstract interfaces (typing ``Protocol``s) used for dependency inversion.

High-level components (``ResearchAgent``) depend only on these abstractions, so
concrete implementations (yfinance, Ollama, the filesystem) can be swapped or
faked in tests without touching business logic.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable

import pandas as pd


@runtime_checkable
class MarketDataProvider(Protocol):
    """Source of price history and fundamentals."""

    def download_history(self, tickers: list[str]) -> dict[str, pd.DataFrame]:
        """Return ``{ticker: OHLCV DataFrame}`` for the given tickers.

        Missing/failed tickers are simply omitted from the result.
        """
        ...

    def get_fundamentals(self, ticker: str) -> dict[str, Any]:
        """Return a dict of fundamental fields for a single ticker."""
        ...


@runtime_checkable
class LLMClient(Protocol):
    """A chat-completion style language model."""

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Return the model's text response."""
        ...


@runtime_checkable
class ReportSink(Protocol):
    """Destination for generated reports."""

    def write(self, content: str) -> Path:
        """Persist ``content`` and return the path of the timestamped report."""
        ...

@runtime_checkable
class NewsProvider(Protocol):
    """Source of news articles."""

    def fetch_news(self, tickers: list[str]) -> dict[str, list[dict[str, Any]]]:
        """Return ``{ticker: [article_dicts]}`` for the given tickers.

        Each article dict should contain at least ``title`` and ``url`` keys.
        Missing/failed tickers are simply omitted from the result.
        """
        ...

@runtime_checkable
class RSSProvider(Protocol):
    """Source of RSS feeds."""
    def rss_url(self, ticker: str) -> str:
        """Return the RSS feed URL for a given ticker."""
        ...

    def fetch_rss(self, tickers: list[str]) -> dict[str, list[dict[str, Any]]]:
        """Return ``{ticker: [article_dicts]}`` for the given tickers.

        Each article dict should contain at least ``title`` and ``url`` keys.
        Missing/failed tickers are simply omitted from the result.
        """
        ...
    def filter_blacklist(self, articles: list[dict[str, Any]], blacklist: list[str]) -> list[dict[str, Any]]:
        """Filter out articles whose titles contain any blacklisted words."""
        ...

    def collect(self, tickers: list[str]) -> dict[str, list[dict[str, Any]]]:
        """Fetch, clean, and filter RSS articles for the given tickers."""
        ...
