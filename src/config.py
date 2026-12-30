"""Application configuration loaded from environment variables.

Centralizing config here keeps the agent portable: to run on another machine you
only set environment variables (or a ``.env`` file), never edit code.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv


def _get_str(name: str, default: str) -> str:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip()


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _get_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _get_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _get_list(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return [item.strip() for item in raw.split(",") if item.strip()]


_DEFAULT_RSS_BLACKLIST = ["seeking alpha", "the motley fool"]
OLLAMA_MODEL_PRESETS = (
    "gemma4:e2b",
    "gemma4:e4b",
    "FableForge-AI/nexus-finance:latest",
)


@dataclass(frozen=True)
class AppConfig:
    """Immutable, fully-defaulted configuration object."""

    # Ollama / LLM
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "gemma4:e2b"
    ollama_num_ctx: int = 12288
    ollama_num_predict: int = 4096
    ollama_timeout: int = 600
    ollama_temperature: float = 0.4

    # Scheduling
    scan_interval_hours: float = 4.0
    run_once: bool = False

    # Data files / output
    portfolio_path: str = "portfolio.json"
    watchlist_path: str = "watchlist.json"
    reports_dir: str = "reports"
    cache_dir: str = "data"

    # Universe / screening
    scan_dow: bool = True
    scan_sp500: bool = True
    scan_etfs: bool = True
    max_opportunities: int = 20
    max_etfs: int = 15
    max_fundamentals: int = 60

    # RSS / news
    rss_articles_limit: int = 5
    rss_blacklist: list[str] = field(default_factory=lambda: list(_DEFAULT_RSS_BLACKLIST))

    @classmethod
    def from_env(cls, *, load_dotenv_file: bool = True) -> "AppConfig":
        """Build a config from environment variables, falling back to defaults."""
        if load_dotenv_file:
            load_dotenv()
        return cls(
            ollama_host=_get_str("OLLAMA_HOST", cls.ollama_host),
            ollama_model=_get_str("OLLAMA_MODEL", cls.ollama_model),
            ollama_num_ctx=_get_int("OLLAMA_NUM_CTX", cls.ollama_num_ctx),
            ollama_num_predict=_get_int("OLLAMA_NUM_PREDICT", cls.ollama_num_predict),
            ollama_timeout=_get_int("OLLAMA_TIMEOUT", cls.ollama_timeout),
            ollama_temperature=_get_float("OLLAMA_TEMPERATURE", cls.ollama_temperature),
            scan_interval_hours=_get_float("SCAN_INTERVAL_HOURS", cls.scan_interval_hours),
            run_once=_get_bool("RUN_ONCE", cls.run_once),
            portfolio_path=_get_str("PORTFOLIO_PATH", cls.portfolio_path),
            watchlist_path=_get_str("WATCHLIST_PATH", cls.watchlist_path),
            reports_dir=_get_str("REPORTS_DIR", cls.reports_dir),
            cache_dir=_get_str("CACHE_DIR", cls.cache_dir),
            scan_dow=_get_bool("SCAN_DOW", cls.scan_dow),
            scan_sp500=_get_bool("SCAN_SP500", cls.scan_sp500),
            scan_etfs=_get_bool("SCAN_ETFS", cls.scan_etfs),
            max_opportunities=_get_int("MAX_OPPORTUNITIES", cls.max_opportunities),
            max_etfs=_get_int("MAX_ETFS", cls.max_etfs),
            max_fundamentals=_get_int("MAX_FUNDAMENTALS", cls.max_fundamentals),
            rss_articles_limit=_get_int("RSS_ARTICLES_LIMIT", cls.rss_articles_limit),
            rss_blacklist=_get_list("RSS_BLACKLIST", _DEFAULT_RSS_BLACKLIST),
        )
