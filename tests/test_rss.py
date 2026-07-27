"""Tests for the RSS provider (offline, no network)."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

from src.rss import GoogleNewsRSSProvider


class FakeEntry(dict):
    """Dict-like feed entry that also supports attribute access."""

    def __getattr__(self, name: str):
        if name in self:
            return self[name]
        raise AttributeError(name)


def _make_entry(title: str, source: str | None = None, link: str = "") -> FakeEntry:
    entry = FakeEntry(
        title=title,
        link=link,
        summary="",
        published="",
    )
    if source is not None:
        entry["source"] = {"title": source}
    return entry


def test_rss_url_contains_ticker():
    provider = GoogleNewsRSSProvider()
    url = provider.rss_url("AAPL")
    assert url.startswith("https://news.google.com/rss/search")
    assert "AAPL" in url


def test_fetch_rss_returns_cleaned_articles_per_ticker():
    provider = GoogleNewsRSSProvider(articles_limit=2)
    feed_a = SimpleNamespace(
        entries=[
            _make_entry("AAPL earnings beat", "Reuters", "http://example.com/a1"),
            _make_entry("AAPL stock rises", link="http://example.com/a2"),
        ]
    )
    feed_b = SimpleNamespace(
        entries=[_make_entry("TSLA delivers record", "CNBC", "http://example.com/b1")]
    )

    def fake_parse(url: str):
        if "AAPL" in url:
            return feed_a
        return feed_b

    with patch("feedparser.parse", side_effect=fake_parse):
        result = provider.fetch_rss(["AAPL", "TSLA"])

    assert set(result.keys()) == {"AAPL", "TSLA"}
    assert len(result["AAPL"]) == 2
    assert result["AAPL"][0]["title"] == "AAPL earnings beat"
    assert result["AAPL"][0]["source"] == "Reuters"
    assert result["AAPL"][1]["source"] == ""
    assert result["TSLA"][0]["ticker"] == "TSLA"


def test_filter_blacklist_removes_blocked_articles():
    provider = GoogleNewsRSSProvider(blacklist=["motley fool"])
    articles = [
        {"title": "Good article", "source": "Reuters"},
        {"title": "Bad article", "source": "The Motley Fool"},
    ]
    filtered = provider.filter_blacklist(articles, provider.blacklist)
    assert len(filtered) == 1
    assert filtered[0]["title"] == "Good article"


def test_collect_filters_blacklist_for_each_ticker():
    provider = GoogleNewsRSSProvider(blacklist=["seeking alpha"])
    feed = SimpleNamespace(entries=[
        _make_entry("Clean article", "Reuters", "http://example.com/1"),
        _make_entry("Seeking Alpha: buy now", "Seeking Alpha", "http://example.com/2"),
    ])

    with patch("feedparser.parse", return_value=feed):
        result = provider.collect(["NVDA"])

    assert len(result["NVDA"]) == 1
    assert result["NVDA"][0]["title"] == "Clean article"
