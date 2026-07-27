"""Build the ticker universe to scan: portfolio + watchlist + Dow + S&P + ETFs.

The S&P 500 constituent list is fetched from Wikipedia and cached to disk so we
do not re-scrape every cycle; if the fetch fails we fall back to the cached file
and finally to a built-in static list.
"""
from __future__ import annotations

import io
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import pandas as pd
import requests

from src.config import AppConfig
from src.io_utils import dump_json, load_json, normalize_tickers

WIKIPEDIA_SP500_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
_CACHE_MAX_AGE_SECONDS = 24 * 60 * 60  # refresh S&P list at most once per day


def dow30() -> list[str]:
    """Current Dow Jones Industrial Average constituents (static)."""
    return [
        "AAPL", "AMGN", "AMZN", "AXP", "BA", "CAT", "CRM", "CSCO", "CVX", "DIS",
        "GS", "HD", "HON", "IBM", "JNJ", "JPM", "KO", "MCD", "MMM", "MRK",
        "MSFT", "NKE", "NVDA", "PG", "SHW", "TRV", "UNH", "V", "VZ", "WMT",
    ]


def etf_universe() -> list[str]:
    """Curated list of large, liquid ETFs used for the top-ETF ranking."""
    return [
        # Broad market
        "SPY", "VOO", "IVV", "VTI", "QQQ", "DIA", "IWM", "RSP",
        # Factor / dividend
        "SPMO", "MTUM", "QUAL", "VLUE", "USMV", "VIG", "SCHD", "VYM",
        # Sector SPDRs
        "XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE", "XLC",
        # Tech / semis
        "SMH", "SOXX", "IGV", "VGT",
        # Thematic
        "ARKK", "ICLN", "TAN", "IBB", "XBI",
        # Bonds
        "AGG", "BND", "TLT", "IEF", "LQD", "HYG", "SHY",
        # International
        "VEA", "VWO", "EFA", "IEFA", "IEMG", "VXUS",
        # Commodities
        "GLD", "SLV", "IAU", "DBC",
        # Income
        "JEPI", "JEPQ",
    ]


# Static fallback if both the live fetch and the cache are unavailable.
_SP500_FALLBACK = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "GOOG", "META", "BRK-B", "LLY", "AVGO",
    "TSLA", "JPM", "V", "UNH", "XOM", "MA", "PG", "JNJ", "HD", "COST",
    "MRK", "ABBV", "CVX", "PEP", "ADBE", "KO", "WMT", "CRM", "BAC", "ACN",
    "MCD", "NFLX", "AMD", "LIN", "CSCO", "TMO", "ABT", "ORCL", "WFC", "DIS",
    "INTC", "QCOM", "TXN", "DHR", "VZ", "PM", "INTU", "AMGN", "IBM", "CAT",
    "NOW", "GE", "UNP", "SPGI", "HON", "LOW", "BA", "GS", "ISRG", "BKNG",
    "AXP", "PFE", "T", "BLK", "SYK", "ELV", "MDT", "TJX", "LMT", "C",
    "MS", "ADP", "GILD", "MDLZ", "REGN", "CB", "VRTX", "PGR", "SCHW", "MMC",
    "SHW", "ETN", "ZTS", "BSX", "CME", "SO", "DE", "MO", "DUK", "ITW",
]


# Wikipedia returns HTTP 403 for the default urllib User-Agent that pandas uses,
# so fetch the page with a browser-like header and hand the HTML to pandas.
_REQUEST_HEADERS = {"User-Agent": "Mozilla/5.0 (market-agent-lab market research)"}


def fetch_sp500_from_wikipedia() -> list[str]:
    """Scrape S&P 500 symbols from Wikipedia (requires ``lxml``)."""
    response = requests.get(WIKIPEDIA_SP500_URL, headers=_REQUEST_HEADERS, timeout=30)
    response.raise_for_status()
    tables = pd.read_html(io.StringIO(response.text))
    frame = tables[0]
    symbols = frame["Symbol"].astype(str).str.replace(".", "-", regex=False).tolist()
    return normalize_tickers(symbols)


@dataclass
class Universe:
    """The resolved set of tickers to analyze for one cycle."""

    tickers: list[str]
    etf_tickers: set[str] = field(default_factory=set)

    def is_etf(self, ticker: str) -> bool:
        return ticker.upper() in self.etf_tickers


class UniverseBuilder:
    """Assembles and de-duplicates the scan universe from configured sources."""

    def __init__(
        self,
        config: AppConfig,
        *,
        sp500_loader: Callable[[], list[str]] = fetch_sp500_from_wikipedia,
    ) -> None:
        self._config = config
        self._sp500_loader = sp500_loader

    @property
    def _cache_path(self) -> Path:
        return Path(self._config.cache_dir) / "sp500.json"

    def _load_sp500(self) -> list[str]:
        cache_path = self._cache_path

        # Fresh cache wins (avoids re-scraping every few hours).
        if cache_path.exists():
            age = time.time() - cache_path.stat().st_mtime
            if age < _CACHE_MAX_AGE_SECONDS:
                try:
                    return normalize_tickers(load_json(cache_path))
                except Exception:
                    pass

        # Try the live source.
        try:
            symbols = normalize_tickers(self._sp500_loader())
            if symbols:
                try:
                    dump_json(cache_path, symbols)
                except Exception:
                    pass
                return symbols
        except Exception as error:
            print(f"[universe] S&P 500 fetch failed, using fallback: {error}")

        # Stale cache, then static fallback.
        if cache_path.exists():
            try:
                return normalize_tickers(load_json(cache_path))
            except Exception:
                pass
        return normalize_tickers(_SP500_FALLBACK)

    def build(self, portfolio_tickers: list[str], watchlist_tickers: list[str]) -> Universe:
        """Return the deduped union of all configured sources."""
        tickers: list[str] = list(portfolio_tickers) + list(watchlist_tickers)
        if self._config.scan_dow:
            tickers += dow30()
        if self._config.scan_etfs:
            tickers += etf_universe()
        if self._config.scan_sp500:
            tickers += self._load_sp500()

        etf_tickers = set(normalize_tickers(etf_universe()))
        return Universe(tickers=normalize_tickers(tickers), etf_tickers=etf_tickers)

    def build_custom(self, tickers: list[str]) -> Universe:
        """Return a universe limited to the requested tickers, with ETF flags set."""
        normalized = normalize_tickers(tickers)
        known_etfs = set(normalize_tickers(etf_universe()))
        return Universe(tickers=normalized, etf_tickers=known_etfs & set(normalized))
