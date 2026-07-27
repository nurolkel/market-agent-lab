"""Concrete RSSProvider backed by Google News RSS feeds.

This module is network-I/O only (RSS fetching). It can be faked in tests by
injecting a different RSSProvider implementation.
"""
from __future__ import annotations

from typing import Any
from urllib.parse import quote_plus

import feedparser

from src.interfaces import RSSProvider


class GoogleNewsRSSProvider(RSSProvider):
    """Fetch recent news articles for tickers via Google News RSS."""

    def __init__(
        self,
        articles_limit: int = 10,
        blacklist: list[str] | None = None,
    ) -> None:
        self.articles_limit = articles_limit
        self.blacklist = blacklist or []

    def rss_url(self, ticker: str) -> str:
        query = quote_plus(f"{ticker} stock news")
        return f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"

    def fetch_rss(self, tickers: list[str]) -> dict[str, list[dict[str, Any]]]:
        """Return ``{ticker: [article_dicts]}`` for the given tickers."""
        result: dict[str, list[dict[str, Any]]] = {}
        for ticker in tickers:
            feed = feedparser.parse(self.rss_url(ticker))
            result[ticker] = self._clean_feed(ticker, feed.entries[: self.articles_limit])
        return result

    def _clean_feed(
        self, ticker: str, entries: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        cleaned: list[dict[str, Any]] = []
        for entry in entries:
            source = ""
            if hasattr(entry, "source"):
                source = entry.source.get("title", "")
            cleaned.append(
                {
                    "ticker": ticker,
                    "title": entry.get("title", ""),
                    "source": source,
                    "summary": entry.get("summary", ""),
                    "url": entry.get("link", ""),
                    "published_at": entry.get("published", ""),
                }
            )
        return cleaned

    def filter_blacklist(
        self, articles: list[dict[str, Any]], blacklist: list[str]
    ) -> list[dict[str, Any]]:
        """Return articles whose titles/sources do not contain blacklisted words."""
        filtered: list[dict[str, Any]] = []
        for article in articles:
            title = article.get("title", "").lower()
            source = article.get("source", "").lower()
            if not any(
                word.lower() in title or word.lower() in source for word in blacklist
            ):
                filtered.append(article)
        return filtered

    def collect(self, tickers: list[str]) -> dict[str, list[dict[str, Any]]]:
        """Fetch, clean, and filter RSS articles for the given tickers."""
        raw = self.fetch_rss(tickers)
        return {
            ticker: self.filter_blacklist(articles, self.blacklist)
            for ticker, articles in raw.items()
        }
